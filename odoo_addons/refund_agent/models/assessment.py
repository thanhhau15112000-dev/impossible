"""Q07. Append-only evidence with links maintained by trusted Ticket services."""

import json
from dataclasses import asdict
from datetime import UTC, datetime

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from ..services import calculate_refund, check_eligibility, get_policy
from ..services.settlement import approval_block, plan


class RefundAssessment(models.Model):
    _name = "refund.assessment"
    _description = "Đánh giá hoàn tiền"
    _rec_name = "case_name"
    _order = "id desc"

    company_id = fields.Many2one("res.company", required=True, index=True)
    case_id = fields.Integer(required=True, index=True)
    case_name = fields.Char(required=True, string="Hồ sơ")
    case_version = fields.Integer(required=True, string="Phiên bản hồ sơ")
    policy_id = fields.Many2one("refund.policy", ondelete="restrict", string="Chính sách")
    evaluated_at = fields.Datetime(required=True, string="Lúc đánh giá")
    route = fields.Selection(
        [
            ("review", "Chờ xác minh"),
            ("refund", "Xét hoàn"),
            ("exchange", "Đổi hàng"),
            ("repair", "Bảo hành"),
            ("paid_repair", "Báo giá sửa"),
            ("consult", "Tư vấn"),
            ("reject", "Từ chối"),
            ("blocked", "Tạm dừng"),
            ("unpaid", "Chưa thu"),
        ],
        required=True,
        string="Hướng xử lý",
    )
    amount_status = fields.Selection(
        [
            ("known", "Đã xác định"),
            ("unknown", "Thiếu căn cứ"),
            ("not_applicable", "Không áp dụng"),
        ],
        required=True,
        string="Tình trạng tiền",
    )
    amount_display = fields.Char(string="Hoàn hàng")
    compensation_display = fields.Char(string="Bồi thường")
    explanation = fields.Text(string="Căn cứ và hướng xử lý", required=True)
    evidence = fields.Json(required=True, groups="refund_agent.group_refund_approval")

    @api.model
    def _record_from_snapshots(self, ticket, order, cash_balance=None, *, extra_reason=None):
        """Caller checks case access and locks the current Ticket before passing snapshots."""
        self.check_access("read")
        if not any(
            self.env.user.has_group("refund_agent.group_refund_" + role)
            for role in ("intake", "inspection", "approval")
        ):
            raise AccessError("Thiếu quyền đánh giá.")
        if ticket.company_id != self.env.company.id or ticket.ticket_id <= 0 or ticket.version <= 0:
            raise UserError("Hồ sơ không hợp lệ.")
        policy = get_policy(
            self.env["refund.policy"]._session(),
            ticket.line_ref,
            ticket.reason_code,
            order.purchased_at,
        )
        now = datetime.now(UTC)
        eligibility = check_eligibility(ticket, order, policy, now)
        result = calculate_refund(ticket, order, policy, eligibility)
        settlement = plan(ticket, policy, result, cash_balance)
        source = {
            "line": asdict(ticket.line_ref),
            "quantity": ticket.requested_qty,
            "received_qty": ticket.received_qty,
            "reason": ticket.reason_code,
            "inspection": asdict(ticket.inspection) if ticket.inspection else None,
            "requested_at": ticket.requested_at,
            "purchased_at": order.purchased_at,
            "received_at": order.received_at,
            "collected": order.total_collected_amount,
            "unit_indices": ticket.unit_indices,
            "policy": asdict(policy),
            "promotion": asdict(ticket.promotion) if ticket.promotion else None,
            "net_paid": next(
                line.net_paid_amount for line in order.lines if line.line_ref == ticket.line_ref
            ),
            "eligibility": asdict(eligibility),
            "calculation": asdict(result),
            "settlement": asdict(settlement),
            "extra_reason": extra_reason,
            "user_id": self.env.uid,
        }
        details = [f"{item.clause_ref} · {item.reason}" for item in eligibility.criteria]
        if result.refund_amount is not None:
            base = result.refund_amount + sum(value for _, value in result.deductions)
            details.insert(0, f"Tiền hàng sau ưu đãi trước khấu trừ: {base:,}đ")
        details += [f"{code} · Trừ {value:,}đ" for code, value in result.deductions]
        if result.refund_amount is not None:
            details.append(f"Hoàn hàng: {result.refund_amount:,}đ")
        if ticket.extra_refund:
            details.append(f"Bồi thường đề nghị: +{ticket.extra_refund:,}đ · {extra_reason or '—'}")
        if settlement.total is not None:
            details.append(f"Tổng khách nhận: {settlement.total:,}đ")
        details += list(result.warnings)
        if result.blocked_reason:
            details.append(f"Dừng · {result.blocked_reason}")
        if settlement.approver:
            details.append(
                "Trình quản lý" if settlement.approver == "manager" else "Trình trưởng ca"
            )
        if settlement.warning == "frequency":
            details.append("Cảnh báo tần suất hoàn")
        # No group has public create/write access. Only server-computed amounts enter this row.
        row = self.sudo().create(
            {
                "company_id": ticket.company_id,
                "case_id": ticket.ticket_id,
                "case_name": ticket.ticket_name,
                "case_version": ticket.version,
                "policy_id": policy.policy_id or False,
                "evaluated_at": now.replace(tzinfo=None),
                "route": "unpaid" if result.blocked_reason == "unpaid" else eligibility.route,
                "amount_status": result.amount_status,
                "amount_display": f"{result.refund_amount:,}đ"
                if result.refund_amount is not None
                else "—",
                "compensation_display": f"{result.extra_refund:,}đ" if result.extra_refund else "—",
                "explanation": "\n".join(details),
                "evidence": json.loads(json.dumps(source, default=str)),
            }
        )
        return self.browse(row.id)

    def _attach_to_case(self, case, *, approved=False):
        """Called from H04/T07 only after locking and checking authority on refund.case."""
        self.ensure_one()
        case.ensure_one()
        self.check_access("read")
        if case._name != "refund.case":
            raise UserError("Sai loại hồ sơ.")
        # Use the actor's environment even when the caller passed a privileged record.
        case = case.with_env(self.env)
        if approved and not self.env.user.has_group("refund_agent.group_refund_approval"):
            raise AccessError("Thiếu quyền duyệt.")
        case.check_access("read" if approved else "write")
        case._lock_decision()
        if (
            case.company_id != self.company_id
            or case.id != self.case_id
            or case.version != self.case_version
        ):
            raise UserError("Sai hồ sơ hoặc phiên bản.")
        latest = self.search(
            [("case_id", "=", self.case_id), ("company_id", "=", self.company_id.id)], limit=1
        )
        if latest != self:
            raise UserError("Đã có đánh giá mới.")
        if approved:
            if approval_block(case.cancel_hold, case.cancel_version, self.case_version):
                raise UserError("Đang xét hủy hoặc phương án chưa được lập lại.")
            if case.current_assessment_id != self or not self.evidence["settlement"]["total"]:
                raise UserError("Phương án không còn hiệu lực.")
            level = self.evidence["settlement"].get("approver")
            if level != "shift_lead" and (
                level != "manager" or not self.env.user.has_group("refund_agent.group_refund_manager")
            ):
                raise AccessError("Cần quản lý nghiệp vụ duyệt ngoại lệ hoặc khoản vượt hạn mức.")
            if case.approved_assessment_id == self:
                return
            values = {"approved_assessment_id": self.id, "refund_approver_id": self.env.uid,
                      "previously_approved": True}
        else:
            if case.current_assessment_id == self:
                return
            values = {"current_assessment_id": self.id, "approved_assessment_id": False,
                      "refund_approver_id": False}
        changes = {
            key: {"old": case[key].id, "new": value}
            for key, value in values.items() if key != "previously_approved"
        }
        case.sudo().write(values)
        case._log_event("assessment_approved" if approved else "assessment_attached",
                        changes, rule_code="D28" if approved else "Q07")

    def write(self, vals):
        raise AccessError("Không sửa bản đánh giá. Hãy đánh giá lại.")

    @api.ondelete(at_uninstall=False)
    def _prevent_delete(self):
        raise AccessError("Không xóa lịch sử đánh giá.")
