"""Thời hạn theo phiên bản khi mua. Gia hạn chỉ có giá trị trong lần chờ hiện tại."""
import json
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from .policy import OPTION_DEFAULTS


def _handover_end(start, days):
    # Odoo lưu UTC. C2 tính ngày 0 và hết ngày cuối theo giờ Việt Nam.
    offset = timedelta(hours=7)
    midnight = (start + offset).replace(hour=0, minute=0, second=0, microsecond=0)
    return midnight + timedelta(days=days + 1, seconds=-1) - offset


class RefundDeadlines(models.Model):
    _inherit = "refund.case"

    step_deadline = fields.Datetime("Hạn xử lý", compute="_compute_deadline")
    is_overdue = fields.Boolean("Quá hạn", compute="_compute_deadline", search="_search_overdue")
    late_handover = fields.Boolean(compute="_compute_deadline", search="_search_late_handover")
    frequency_warning = fields.Boolean(compute="_compute_frequency_warning")

    @api.depends("current_assessment_id")
    def _compute_frequency_warning(self):
        for case in self:
            facts = case.sudo().current_assessment_id.evidence or {}
            case.frequency_warning = facts.get("settlement", {}).get("warning") == "frequency"

    def _refund_number(self, window):
        """Mỗi Ticket đã chi chỉ tính một lần, kể cả sau khi đóng."""
        self.ensure_one()
        if not self.partner_id:
            return 0
        now = fields.Datetime.now()
        events = self.env["refund.event"].search([
            ("case_id.company_id", "=", self.company_id.id),
            ("case_id.partner_id", "=", self.partner_id.id),
            ("case_id", "!=", self.id),
            ("occurred_at", ">=", now - timedelta(days=window)),
            ("occurred_at", "<=", now),
            ("changes", "like", "paid"),
        ])
        return 1 + len({event.case_id.id for event in events
                        if json.loads(event.changes).get("state", {}).get("new") == "paid"})

    def _step_due(self):
        self.ensure_one()
        key = "return_handover_days" if self.state == "waiting_return" else "days_" + self.state
        if key not in OPTION_DEFAULTS:
            return False
        entry = self._events_entering(self.state)[:1]
        start = entry.occurred_at or self.requested_at
        if not start:
            return False
        if self.state == "waiting_return":
            for event in self.event_ids.sorted("id", reverse=True):
                if entry and event.id <= entry.id:
                    break
                if event.event_type == "handover_extended":
                    return fields.Datetime.to_datetime(json.loads(event.changes)["deadline"]["new"])
        durations = []
        for line in self.line_ids:
            source = line.sale_line_id or line.pos_line_id
            if not source or source.order_id.company_id != self.company_id:
                continue
            policy = self.env["refund.policy"].with_company(self.company_id)._policy_at_purchase(
                source, "sales" if line.sale_line_id else "pos", source.order_id.date_order)
            if policy.policy_id:
                durations.append(policy.parameters.get(key, OPTION_DEFAULTS[key]))
        if not durations:
            return False
        if self.state == "waiting_return":
            return _handover_end(start, min(durations))
        return start + timedelta(days=min(durations))

    @api.depends("state", "event_ids", "requested_at", "line_ids", "shipping_status",
                 "line_ids.received_qty", "line_ids.serial_status")
    def _compute_deadline(self):
        now = fields.Datetime.now()
        for case in self:
            due = case.sudo()._step_due()
            if case.state == "waiting_return" and (
                case.shipping_status in ("picked", "transit", "delivered") or case.sudo()._is_holding_goods()
            ):
                due = False
            case.step_deadline = due
            case.is_overdue = bool(due and now > due)
            case.late_handover = (case.is_overdue and case.state == "waiting_return"
                                  and case.shipping_status in (False, "cancelled"))

    def _search_overdue(self, operator, value):
        return self._search_flag("is_overdue", operator, value)

    def _search_late_handover(self, operator, value):
        return self._search_flag("late_handover", operator, value)

    def _search_flag(self, field, operator, value):
        if operator not in ("in", "not in", "=", "!="):
            return NotImplemented
        flags = set(value) if operator in ("in", "not in") else {value}
        if operator in ("not in", "!="):
            flags = {True, False} - flags
        if len(flags) != 1:
            return [] if flags else [("id", "=", False)]
        domain = [("state", "=", "waiting_return")] if field == "late_handover" else [
            ("state", "not in", ["closed", "cancelled"])]
        active = self.search(domain)
        return [("id", "in" if True in flags else "not in", active.filtered(field).ids)]

    def action_late_return(self):
        self.ensure_one()
        self.check_access("read")
        if not self.env.user.has_group("refund_agent.group_refund_manager") or not self.late_handover:
            raise AccessError("Chỉ Quản lý xử lý yêu cầu gửi hàng trễ.")
        return {"type": "ir.actions.act_window", "res_model": "refund.late.return",
                "name": "Xử lý gửi hàng trễ", "target": "new", "view_mode": "form",
                "context": {"default_case_id": self.id}}


class LateReturn(models.TransientModel):
    _name = "refund.late.return"
    _description = "Xử lý gửi hàng trễ"

    case_id = fields.Many2one("refund.case", required=True, string="Ticket")
    decision = fields.Selection([("extend", "Gia hạn"), ("cancel", "Hủy Ticket")],
                                required=True, default="extend", string="Quyết định")
    days = fields.Integer("Số ngày gia hạn từ hôm nay", default=1)
    reason = fields.Text("Lý do", required=True)

    def action_apply(self):
        self.ensure_one()
        self.check_access("read")
        case = self.case_id
        case._lock_decision()
        case.action_late_return()
        reason = (self.reason or "").strip()
        if not reason:
            raise UserError("Cần nhập lý do gia hạn hoặc hủy.")
        if self.decision == "cancel":
            case._transition_state("waiting_return", "cancelled", reason=reason, rule_code="ITCP-211")
        else:
            if not 1 <= self.days <= 3650:
                raise UserError("Số ngày gia hạn phải từ 1 đến 3650.")
            until = _handover_end(fields.Datetime.now(), self.days)
            case._log_event("handover_extended", {"deadline": {
                "old": fields.Datetime.to_string(case.step_deadline),
                "new": fields.Datetime.to_string(until)}}, reason, "ITCP-211")
            case.invalidate_recordset()
        return {"type": "ir.actions.client", "tag": "reload"}
