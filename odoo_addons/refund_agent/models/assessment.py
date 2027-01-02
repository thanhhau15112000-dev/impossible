"""Q07. Append-only evidence with links maintained by trusted Ticket services."""

import json
from dataclasses import asdict, replace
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
    evidence = fields.Json(required=True, groups="refund_agent.group_refund_manager")

    @api.model
    def _record_from_snapshots(self, ticket, order, cash_balance=None, *, compensation_reason=None):
        """Caller checks case access and locks the current Ticket before passing snapshots."""
        self.check_access("read")
        if not any(
            self.env.user.has_group("refund_agent.group_refund_" + role)
            for role in ("intake", "inspection", "manager")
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
        case = self.env["refund.case"].browse(ticket.ticket_id).exists()
        if case and case.partner_id and case.partner_id.id == ticket.partner_id and case.company_id == self.env.company:
            count = case._refund_number(policy.parameters.get("frequency_alert_window_days", 30))
            ticket = replace(ticket, recent_refunds=count)
        now = datetime.now(UTC)
        eligibility = check_eligibility(ticket, order, policy, now)
        result = calculate_refund(ticket, order, policy, eligibility)
        settlement = plan(ticket, policy, result, cash_balance)
        source = {
            "line": asdict(ticket.line_ref),
            "recent_refunds": ticket.recent_refunds,
            "quantity": ticket.requested_qty,
            "received_qty": ticket.received_qty,
            "reason": ticket.reason_code,
            "missing_box": ticket.missing_box,
            "inspection_rule_ids": ticket.inspection_rule_ids,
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
            "compensation_reason": compensation_reason,
            "settlement": asdict(settlement),
            "user_id": self.env.uid,
        }
        details = [f"{item.clause_ref} · {item.reason}" for item in eligibility.criteria]
        details += [f"{code} · Trừ {value:,}đ" for code, value in result.deductions]
        if result.missing_items:
            names = [x.product_name for x in order.lines if x.line_ref in result.missing_items]
            details.append("Cần trả thêm: " + ", ".join(names))
        if ticket.promotion and (ticket.promotion.adjustment or 0) < 0 and result.refund_amount:
            details.append(f"Hoàn lại ưu đãi đã thu hồi: {-ticket.promotion.adjustment:,}đ")
        if result.refund_amount is not None:
            details.append(f"Hoàn hàng sau khấu trừ: {result.refund_amount:,}đ")
        if result.extra_refund:
            details.append(f"Bồi thường: +{result.extra_refund:,}đ")
            if compensation_reason:
                details.append(f"Lý do bồi thường: {compensation_reason}")
        if settlement.total is not None:
            details.append(f"Tổng khách nhận: {settlement.total:,}đ")
        details += list(result.warnings)
        if result.blocked_reason:
            messages = {
                "inspection_rule_review": "Kho ghi nhận điều khoản cần xác minh. Chưa đề xuất tiền hoàn.",
                "deduction_policy": "Cần đối chiếu lại điều khoản và kết quả kiểm hàng.",
                "inspection_mismatch": "Cần xác minh lại với khách trước khi tính tiền.",
                "inspection": "Cần xác minh lại kết quả kiểm hàng.",
                "activated": "Từ chối hoàn vì mã phần mềm đã kích hoạt.",
                "hygiene": "Từ chối hoàn theo quy định vệ sinh cá nhân.",
                "activation": "Cần xác minh trạng thái kích hoạt phần mềm.",
                "logout": "Cần xác nhận đã đăng xuất tài khoản.",
                "unpaid": "Đơn chưa thu tiền.",
                "expired": "Đã quá thời hạn trả hàng.",
                "exchange": "Chuyển sang xét đổi hàng, không đề xuất hoàn tiền.",
                "received_at": "Cần bổ sung ngày nhận hàng để kiểm tra thời hạn.",
                "full_group": "Cần trả cả nhóm sản phẩm để áp dụng đúng ưu đãi.",
                "category": "Chưa xác định được nhóm sản phẩm.",
                "delivered_qty": "Chưa rõ số lượng đã giao.",
                "unknown_payment": "Chưa xác định được tiền đã thu.",
            }
            details.append(messages.get(result.blocked_reason, f"Dừng · {result.blocked_reason}"))
        if settlement.approver:
            details.append(
                "Trình quản lý"
            )
        if settlement.warning == "frequency":
            details.append(f"Cảnh báo tần suất hoàn · Lần {ticket.recent_refunds} "
                           f"trong {policy.parameters['frequency_alert_window_days']} ngày (tính cả lần này)")
        # No group has public create/write access. Only server-computed amounts enter this row.
        route = eligibility.route
        if result.blocked_reason == "unpaid":
            route = "unpaid"
        elif result.blocked_reason in ("inspection_rule_review", "deduction_policy"):
            route = "review"
        elif result.blocked_reason == "full_group":
            route = "blocked"
        row = self.sudo().create(
            {
                "company_id": ticket.company_id,
                "case_id": ticket.ticket_id,
                "case_name": ticket.ticket_name,
                "case_version": ticket.version,
                "policy_id": policy.policy_id or False,
                "evaluated_at": now.replace(tzinfo=None),
                "route": route,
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

    def _customer_total_display(self) -> str:
        """Tiền hàng và bồi thường cùng được hiển thị cho khách trước khi xác nhận."""
        self.ensure_one()
        self.check_access("read")
        total = self.sudo().evidence.get("settlement", {}).get("total")
        if self.route == "refund" and type(total) is int and total > 0:
            return f"{total:,}đ".replace(",", ".")
        return self.amount_display.replace(",", ".")

    def _combine(self, case, rows):
        parts, notes = [], []
        methods = None
        total = 0
        blocked = False
        warning = None
        for line, row in rows:
            if row.sudo().evidence.get("promotion") and row.route != "refund":
                blocked = True
            plan = row.sudo().evidence["settlement"]
            warning = plan.get("warning") or warning
            amount = plan["total"] or 0
            if row.route == "refund" and row.amount_status == "known" and amount > 0 and plan["approver"]:
                total += amount
                options = set(plan["methods"])
                methods = options if methods is None else methods & options
            elif row.route not in ("reject", "unpaid"):
                blocked = True
            parts.append({"line": line.id, "assessment": row.id, "route": row.route,
                          "amount": amount if row.route == "refund" else 0})
            label = dict(self._fields["route"].selection)[row.route]
            notes.append(f"{line.return_product} · {label} · {row.amount_display}\n{row.explanation}")
        routes = {x["route"] for x in parts}
        route = "unpaid" if routes == {"unpaid"} else "reject" if routes == {"reject"} else "refund"
        if blocked or (total and ("bank_transfer" not in methods or "unpaid" in routes)):
            route = "review"
        approver = None
        if total and not blocked:
            approver = "manager"
        values = {
            "company_id": case.company_id.id, "case_id": case.id, "case_name": case.name,
            "case_version": case.version, "evaluated_at": fields.Datetime.now(), "route": route,
            "amount_status": "unknown" if route == "review" else "known",
            "amount_display": "—" if route == "review" else f"{total:,}đ",
            "explanation": "\n".join(notes),
            "evidence": {"parts": parts, "settlement": {"total": total, "methods": sorted(methods or []),
                                                       "approver": approver, "warning": warning}},
        }
        return self.browse(self.sudo().create(values).id)

    def _attach_to_case(self, case, *, approved=False):
        """Called from H04/T07 only after locking and checking authority on refund.case."""
        self.ensure_one()
        case.ensure_one()
        self.check_access("read")
        if case._name != "refund.case":
            raise UserError("Sai loại hồ sơ.")
        # Use the actor's environment even when the caller passed a privileged record.
        case = case.with_env(self.env)
        if approved and not self.env.user.has_group("refund_agent.group_refund_manager"):
            raise AccessError("Thiếu quyền duyệt.")
        manager_reject = (
            self.route == "reject"
            and self.env.user.has_group("refund_agent.group_refund_manager")
        )
        case.check_access("read" if (approved or manager_reject) else "write")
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
            case._verify_vouchers()
            if approval_block(case.cancel_hold, case.cancel_version, self.case_version):
                raise UserError("Đang xét hủy hoặc phương án chưa được lập lại.")
            if case.current_assessment_id != self or not self.evidence["settlement"]["total"]:
                raise UserError("Phương án không còn hiệu lực.")
            if (not self.evidence["settlement"].get("approver")
                    or not self.env.user.has_group("refund_agent.group_refund_manager")):
                raise AccessError("Chỉ Quản lý nghiệp vụ được duyệt.")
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
