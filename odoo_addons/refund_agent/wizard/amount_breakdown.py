"""Bảng giải thích số tiền hoàn trên Ticket, mỗi khâu bấm để xem cách tính."""
from markupsafe import Markup

from odoo import api, fields, models

from ..services.breakdown import approval_stage, money, stages
from .return_flow import CONDITIONS, clean_reasons


# Chú thích cho các dòng người dùng hay không hiểu.
STAGE_HELP = {
    "Thời hạn trả": "Khách có gửi yêu cầu trong số ngày chính sách cho phép hay không.",
    "Kiểm hàng": "Kết luận của kho sau khi xem hàng thật.",
    "Giá trị phần trả": "Số tiền khách đã trả cho đúng món và số lượng trả lại, sau giảm giá.",
    "Khoản trừ": "Phần bị trừ theo chính sách, ví dụ thiếu phụ kiện hoặc thiếu hộp.",
    "Giới hạn được hoàn": "Mức cao nhất được hoàn: không vượt số tiền đơn đã thu, trừ phần đã hoàn trước.",
    "Cấp duyệt": "Ai cần duyệt khoản này, tùy theo số tiền.",
}


def _stage_html(stage):
    rows = Markup("").join(
        Markup('<div class="rf_line"><span>%s</span><span>%s</span></div>') % row for row in stage.details)
    hint = Markup('<sup class="text-info px-1" data-tooltip="%s" data-tooltip-touch-tap-to-show="true">?</sup>')
    hint = hint % STAGE_HELP[stage.name] if stage.name in STAGE_HELP else ""
    return Markup('<details><summary><span>%s%s</span><span class="%s">%s</span></summary>'
                  '<div class="rf_detail">%s</div></details>') % (
        stage.name, hint, "" if stage.passed else "text-danger", stage.value, rows)


class AmountBreakdown(models.Model):
    _inherit = "refund.case"

    # Mọi giá trị đi qua Markup; không lọc HTML để giữ được thẻ details.
    amount_breakdown = fields.Html(compute="_amount_breakdown", sanitize=False)

    @api.depends("current_assessment_id", "version", "state")
    @api.depends_context("uid", "company")
    def _amount_breakdown(self):
        for case in self:
            case.amount_breakdown = False
            # flow_amount đã tính đến quyền xem, bản đánh giá còn hiệu lực và yêu cầu bị từ chối.
            if not case.flow_amount or case.no_collection or case.flow_step == "resolve":
                continue
            facts = case._assessment_facts()
            blocks = [case._line_breakdown(line, facts.get(line.id)) for line in case.line_ids]
            if not all(blocks):
                continue
            row = case.current_assessment_id.sudo()
            plan = row.evidence["settlement"]
            limits = [facts[line.id]["policy"]["parameters"].get("shift_lead_max_amount_vnd") for line in case.line_ids]
            approval = approval_stage(plan["approver"], plan["total"] or 0,
                                      min(limits) if all(type(x) is int for x in limits) else None)
            case.amount_breakdown = Markup(
                '<div class="rf_calc">%s%s<div class="rf_total"><span>%s</span><span>%s</span></div></div>') % (
                Markup("").join(blocks), _stage_html(approval) if approval else "",
                case.amount_label, case.flow_amount)

    def _line_breakdown(self, line, evidence):
        if not evidence or "eligibility" not in evidence:
            return False
        source = line.sale_line_id or line.pos_line_id
        condition = (evidence.get("inspection") or {}).get("condition_code")
        rows = stages(
            evidence,
            unit_price=round(source.price_unit),
            bought=int(source.product_uom_qty if line.sale_line_id else source.qty),
            reason=dict(line._fields["reason_code"]._description_selection(self.env)).get(evidence["reason"], ""),
            condition=dict(CONDITIONS).get(condition, ""),
        )
        title = Markup('<div class="rf_product">%s</div>') % line.return_product if len(self.line_ids) > 1 else ""
        row = self.current_assessment_id.sudo()
        for part in (row.evidence or {}).get("parts", []):
            if part["line"] == line.id and part["route"] == "reject":
                # Từ chối một phần: khối của món này phải nói rõ là không nằm trong số tiền hoàn.
                title += Markup('<div class="text-danger fw-bold px-2">Không được hoàn tiền. %s</div>') % (
                    " ".join(clean_reasons(row.browse(part["assessment"]).explanation or "")))
        return Markup("%s%s") % (title, Markup("").join(_stage_html(stage) for stage in rows))
