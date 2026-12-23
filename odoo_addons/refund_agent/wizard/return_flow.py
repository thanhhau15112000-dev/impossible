from datetime import UTC

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from ..services import read_order_snapshot
from ..services.contracts import InspectionResult, RefundServiceError, TicketSnapshot


CONDITIONS = [
    ("giao_sai", "Giao sai sản phẩm"),
    ("loi_nsx", "Lỗi nhà sản xuất"),
    ("khong_loi", "Không phát hiện lỗi"),
]
SEALS = [("intact", "Còn nguyên"), ("broken", "Đã mở"), ("not_applicable", "Không có niêm phong")]
STEPS = {
    "reserve": ("Tiếp nhận trả hàng", "intake"),
    "receive": ("Nhận hàng trả", "inspection"),
    "inspect": ("Kiểm hàng", "inspection"),
    "calculate": ("Tính tiền hoàn", "intake"),
}


class ReturnLine(models.Model):
    _inherit = "refund.case.line"

    return_seal = fields.Selection(SEALS, string="Niêm phong", copy=False)


class ReturnCase(models.Model):
    _inherit = "refund.case"

    flow_step = fields.Char(compute="_flow_display")
    flow_product = fields.Char(compute="_flow_display")
    flow_order = fields.Char(compute="_flow_display")
    flow_amount = fields.Char(compute="_flow_display")
    flow_message = fields.Text(compute="_flow_display")
    received_count = fields.Integer(compute="_flow_display")
    finding = fields.Char(compute="_flow_display")
    request_note = fields.Text(compute="_flow_display")

    def _next_step(self):
        if self.state == "waiting_return":
            return "inspect" if self.line_id.received_qty else "receive"
        return {"draft": "verify", "verified": "reserve", "inspected": "calculate"}.get(self.state)

    @api.depends("state", "version", "current_assessment_id", "line_ids.received_qty",
                 "line_ids.condition_code", "line_ids.customer_note")
    def _flow_display(self):
        for case in self:
            line = case.line_id
            source = line.sale_line_id or line.pos_line_id
            case.received_count = line.received_qty
            case.flow_step = case._next_step() if line else False
            case.flow_product = source.product_id.display_name if source else False
            case.flow_order = source.order_id.name if source else False
            case.request_note = line.customer_note
            case.finding = dict(CONDITIONS).get(line.condition_code)
            case.flow_amount = case.flow_message = False
            row = case.current_assessment_id
            if not row or not row.has_access("read"):
                continue
            if row.case_version != case.version:
                case.flow_message = "Thông tin đã thay đổi. Cần tính lại."
                continue
            if row.amount_status == "known":
                case.flow_amount = row.amount_display.replace(",", ".")
            reasons = []
            for entry in row.explanation.splitlines():
                if entry.startswith("D11a · Nhóm hàng:"):
                    continue
                if entry.startswith("D19 · Khách khai"):
                    reasons = [entry.split(" · ", 1)[1]]
                    break
                if entry.startswith(("D", "CS-")) and " · " in entry:
                    entry = entry.split(" · ", 1)[1]
                if entry.startswith("Tình trạng niêm phong:"):
                    entry = "Niêm phong · " + dict(SEALS).get(line.return_seal, "Chưa rõ")
                if entry.startswith("Trừ "):
                    entry = entry.replace(",", ".")
                reasons.append(entry)
            case.flow_message = "\n".join(reasons)

    def action_flow(self) -> dict:
        self.ensure_one()
        self.check_access("read")
        step = self._next_step()
        if step not in STEPS or len(self.line_ids) != 1:
            raise UserError("Cần một dòng yêu cầu hợp lệ.")
        return {
            "type": "ir.actions.act_window", "res_model": "refund.flow",
            "view_mode": "form", "target": "new", "name": STEPS[step][0],
            "context": {"default_case_id": self.id, "default_step": step,
                        "default_revision": self.version, "dialog_size": "medium"},
        }


class ReturnFlow(models.TransientModel):
    _name = "refund.flow"
    _description = "Xử lý yêu cầu trả hàng"

    case_id = fields.Many2one("refund.case", required=True, ondelete="cascade")
    step = fields.Selection([(key, item[0]) for key, item in STEPS.items()], required=True)
    revision = fields.Integer(required=True)
    product = fields.Char(related="case_id.flow_product")
    order_code = fields.Char(related="case_id.flow_order")
    requested = fields.Integer(related="case_id.requested_qty")
    reason = fields.Selection(related="case_id.reason_code")
    quantity = fields.Integer(string="Số lượng thực nhận")
    condition = fields.Selection(CONDITIONS, string="Kết quả kiểm hàng")
    seal = fields.Selection(SEALS, string="Niêm phong")
    missing_box = fields.Boolean(string="Thiếu hộp")
    complete = fields.Boolean(string="Đã đối chiếu phụ kiện, quà tặng và số sê-ri, không có sai lệch")

    def action_apply(self) -> dict:
        self.ensure_one()
        self.check_access("read")
        case = self.case_id
        case.check_access("read")
        if not self.env.user.has_group("refund_agent.group_refund_" + STEPS[self.step][1]):
            raise AccessError("Thiếu quyền thực hiện bước này.")
        self.env.cr.execute("SELECT id FROM refund_case WHERE id=%s FOR UPDATE", [case.id])
        case.invalidate_recordset()
        if (case.company_id != self.env.company or case.cancel_hold != "none"
                or case.version != self.revision or case._next_step() != self.step
                or len(case.line_ids) != 1):
            raise UserError("Hồ sơ đã thay đổi hoặc đang chờ hủy. Hãy tải lại Ticket.")
        line = case.line_id
        line.check_access("read")
        source = line.sale_line_id or line.pos_line_id
        source.check_access("read")
        order = source.order_id
        order.check_access("read")
        if order.company_id != case.company_id or (case.partner_id and case.partner_id != order.partner_id):
            raise UserError("Khách hàng hoặc công ty không khớp với đơn gốc.")
        if self.step in ("reserve", "calculate"):
            case.check_access("write")
        if (not case.verified_by_id or not case.verified_at
                or case.verification_ref != order.name):
            raise UserError("Cần đối chiếu lại đơn gốc và thông tin xác minh.")
        if self.step == "receive":
            if self.quantity != line.requested_qty or self.quantity <= 0:
                raise UserError("Số lượng thực nhận khác yêu cầu. Cần đối chiếu trước khi nhận.")
            line.write({"received_qty": self.quantity})
        elif self.step == "inspect":
            if not self.condition or not self.seal or not self.complete or line.received_qty != line.requested_qty:
                raise UserError("Cần kiểm đủ hàng, niêm phong và đối chiếu phụ kiện trước khi tiếp tục.")
            line.write({"condition_code": self.condition, "return_seal": self.seal,
                        "box_missing": self.missing_box, "inspected_by_id": self.env.uid,
                        "inspected_at": fields.Datetime.now(), "inspection_state": "inspected",
                        "eligible_qty": line.received_qty})
            # Inspection has write access to the line only. Limit elevation to the fixed transition.
            case.sudo()._transition_state("waiting_return", "inspected", rule_code="D18")
        else:
            try:
                self._evaluate(case, line, source)
            except RefundServiceError as error:
                raise UserError(str(error)) from error
        return {"type": "ir.actions.client", "tag": "reload"}

    def _evaluate(self, case, line, source):
        if line.sale_line_id:
            self.env.cr.execute("SELECT id FROM sale_order_line WHERE id=%s FOR UPDATE", [source.id])
        else:
            self.env.cr.execute("SELECT id FROM pos_order_line WHERE id=%s FOR UPDATE", [source.id])
        session = self.env["refund.order.source"]._session()
        order = read_order_snapshot(session, "sales" if line.sale_line_id else "pos", source.order_id.id)
        item = next((x for x in order.lines if x.line_ref.line_id == source.id), None)
        if not item or not item.delivered_qty:
            raise UserError("Chưa có xác nhận giao hàng. Hãy kiểm tra phiếu giao của đơn gốc.")
        if self.step == "reserve":
            available = min(item.ordered_qty, item.delivered_qty) - item.returned_qty - item.held_qty
            if not 0 < line.requested_qty <= available:
                raise UserError("Số lượng còn lại không đủ cho yêu cầu này.")
            if item.returned_qty:
                raise UserError("Dòng này đã có phiếu trả. Cần đối chiếu để tránh tính trùng.")
            case._transition_state("verified", "waiting_return", rule_code="D31")
            return
        if (not line.inspected_at or not line.return_seal or line.missing_accessories
                or line.serial_status == "mismatched" or line.gift_evidence
                or line.inspection_state != "inspected" or item.held_qty < line.requested_qty):
            raise UserError("Cần đối chiếu kết quả kiểm hàng và số lượng trước khi tính.")
        ticket = TicketSnapshot(
            ticket_id=case.id, ticket_name=case.name, company_id=case.company_id.id,
            partner_id=order.partner_id, version=case.version, line_ref=item.line_ref,
            requested_qty=line.requested_qty, received_qty=line.received_qty,
            eligible_qty=line.eligible_qty, reason_code=line.reason_code, state=case.state,
            requested_at=case.requested_at.replace(tzinfo=UTC), held_by_ticket=line.requested_qty,
            missing_box=line.box_missing,
            inspection=InspectionResult("inspected", line.condition_code, line.return_seal,
                                        inspected_at=line.inspected_at.replace(tzinfo=UTC)),
        )
        result = self.env["refund.assessment"]._record_from_snapshots(ticket, order)
        result._attach_to_case(case)
