"""Phân luồng công việc theo vai trò (turn_role, task_exception) và action Việc của tôi."""

import ast

from odoo import api, fields, models
from odoo.exceptions import AccessError


TURN_ROLE_SELECTION = [
    ("intake", "Tiếp nhận"),
    ("inspection", "Kho"),
    ("approval", "Người duyệt"),
    ("manager", "Quản lý"),
    ("payout", "Kế toán chi"),
    ("customer", "Khách hàng"),
    ("none", "Đã xong"),
]

ROLE_VIEW_LABELS = (
    ("intake", "Tiếp nhận"),
    ("inspection", "Kho"),
    ("approval", "Người duyệt"),
    ("manager", "Quản lý"),
    ("payout", "Kế toán chi"),
)

ROLE_VIEW_TITLES = {
    "intake": "Việc tiếp nhận",
    "inspection": "Hàng chờ nhận & kiểm",
    "approval": "Chờ phê duyệt",
    "manager": "Cần quyết định & Ngoại lệ",
    "payout": "Chờ hoàn tiền",
}

TASK_EXCEPTION_SELECTION = [
    ("none", "Bình thường"),
    ("shipping_issue", "Sự cố vận chuyển"),
    ("serial_pending", "Chờ xác minh sê-ri"),
    ("mismatch", "Chênh lệch kiểm hàng"),
    ("fault_not_reproduced", "Chưa tái hiện lỗi"),
    ("cancel_hold", "Chờ xét hủy / gỡ giữ chi"),
    ("reopened", "Khiếu nại mở lại"),
]


class RefundRoleTasks(models.Model):
    _inherit = "refund.case"

    turn_role = fields.Selection(
        TURN_ROLE_SELECTION,
        string="Vai đang giữ việc",
        compute="_compute_task_routing",
        store=True,
        index=True,
    )
    task_exception = fields.Selection(
        TASK_EXCEPTION_SELECTION,
        string="Ngoại lệ",
        compute="_compute_task_routing",
        store=True,
        index=True,
    )

    @api.depends(
        "state",
        "version",
        "cancel_hold",
        "return_method",
        "shipping_status",
        "current_assessment_id",
        "approved_assessment_id",
        "line_ids.received_qty",
        "line_ids.inspection_state",
        "line_ids.serial_status",
        "line_ids.condition_code",
    )
    def _compute_task_routing(self) -> None:
        from ..wizard.return_flow import STATE_ROLES, STEP_ROLES

        for case in self:
            if case.state in ("closed", "cancelled"):
                case.turn_role = "none"
                case.task_exception = "none"
                continue

            exc = "none"
            if case.cancel_hold != "none":
                exc = "cancel_hold"
            elif case.state == "reopened":
                exc = "reopened"
            elif case._serial_pending():
                exc = "serial_pending"
            elif (
                case.state == "waiting_return"
                and case.return_method == "ghn"
                and case.shipping_status in ("failed", "issue", "unknown")
            ):
                exc = "shipping_issue"
            elif any(line.inspection_state == "fault_not_reproduced" for line in case.line_ids):
                exc = "fault_not_reproduced"
            elif (
                case.state == "inspected"
                and case.current_assessment_id
                and case.current_assessment_id.sudo().case_version == case.version
                and case._mismatch_ids()
            ):
                exc = "mismatch"
            case.task_exception = exc

            if case.cancel_hold in ("requested", "withdrawn_hold") or case.state == "reopened":
                case.turn_role = "manager"
                continue
            step = case._next_step() if case.line_ids else False
            if step:
                case.turn_role = STEP_ROLES.get(step, "none")
                continue
            if case.state == "waiting_approval":
                settlement = (case.current_assessment_id.sudo().evidence or {}).get("settlement", {})
                case.turn_role = "manager" if settlement.get("approver") == "manager" else "approval"
                continue
            if case.state in ("inspected", "paid"):
                case.turn_role = "intake"
                continue
            case.turn_role = STATE_ROLES.get(case.state, "none")

    @api.model
    def get_available_role_views(self) -> list[dict[str, str]]:
        """Trả danh sách góc nhìn hàng chờ mà user hiện tại được phép lọc (không cấp thêm quyền)."""
        user = self.env.user
        is_admin_or_report = (
            user.has_group("refund_agent.group_refund_admin")
            or user.has_group("refund_agent.group_refund_report")
        )
        items: list[dict[str, str]] = []
        for role, label in ROLE_VIEW_LABELS:
            if is_admin_or_report or user.has_group(f"refund_agent.group_refund_{role}"):
                items.append({"key": role, "label": label})
        return items

    @api.model
    def action_open_role_home(self, view_role: str | bool = False) -> dict:
        """Mở màn hình mặc định phù hợp với nhóm quyền hoặc góc nhìn lọc theo vai trò."""
        user = self.env.user
        roles = [
            role for role in ("intake", "inspection", "approval", "manager", "payout")
            if user.has_group(f"refund_agent.group_refund_{role}")
        ]
        # group_refund_manager kế thừa group_refund_approval nên bỏ trùng để mở đúng màn hình Quản lý.
        if "manager" in roles and "approval" in roles:
            roles = [role for role in roles if role != "approval"]
        is_admin = user.has_group("refund_agent.group_refund_admin")
        is_report = user.has_group("refund_agent.group_refund_report")

        if not view_role and not roles:
            if is_admin:
                return self.env["ir.actions.actions"]._for_xml_id("refund_agent.policy_action")
            action = self.env["ir.actions.actions"]._for_xml_id("refund_agent.action_refund_case")
            if is_report:
                action["name"] = "Tổng quan Ticket (chỉ đọc)"
            return action

        base_action = self.env["ir.actions.actions"]._for_xml_id("refund_agent.action_refund_case")
        raw_ctx = base_action.get("context") or {}
        if isinstance(raw_ctx, str):
            parsed = ast.literal_eval(raw_ctx) if raw_ctx.strip() else {}
            ctx = dict(parsed) if isinstance(parsed, dict) else {}
        else:
            ctx = dict(raw_ctx)

        domain: list = []
        selected_role = ""
        if view_role and view_role != "all":
            allowed_keys = {item["key"] for item in self.get_available_role_views()}
            if view_role not in allowed_keys:
                raise AccessError("Bạn không có quyền mở góc nhìn vai trò này.")
            selected_role = str(view_role)
            title = ROLE_VIEW_TITLES[selected_role]
            if selected_role == "payout":
                domain = [
                    ("turn_role", "=", "payout"),
                    ("cancel_hold", "=", "none"),
                    ("refund_approver_id", "!=", user.id),
                ]
                ctx["search_default_task_todo_payout"] = 1
            elif selected_role == "manager":
                domain = [
                    "|",
                    ("turn_role", "in", ("manager", "approval")),
                    ("task_exception", "!=", "none"),
                    ("state", "not in", ("closed", "cancelled")),
                ]
            else:
                domain = [
                    ("turn_role", "=", selected_role),
                    ("state", "not in", ("closed", "cancelled")),
                ]
            ctx["rf_view_role"] = selected_role
        elif len(roles) == 1:
            role = roles[0]
            title = ROLE_VIEW_TITLES[role]
            if role == "payout":
                domain = [
                    ("turn_role", "=", "payout"),
                    ("cancel_hold", "=", "none"),
                    ("refund_approver_id", "!=", user.id),
                ]
                ctx["search_default_task_todo_payout"] = 1
            elif role == "manager":
                ctx["search_default_task_todo_manager"] = 1
            else:
                ctx[f"search_default_task_todo_{role}"] = 1
            ctx["rf_view_role"] = role
        else:
            # Người kiêm nhiều vai trò (gồm cả admin kiêm nhiều nhóm nghiệp vụ) mặc định gom nhóm
            # theo vai đang giữ việc để nhìn rõ từng ngăn, không bị lẫn thành 1 bảng phẳng rối mắt.
            title = "Việc của tôi"
            ctx["search_default_group_turn_role"] = 1
            ctx["rf_view_role"] = "all"
            allowed_roles = set(roles)
            if "manager" in allowed_roles:
                allowed_roles.add("approval")
            domain = [("turn_role", "in", sorted(allowed_roles))]
            if "payout" in allowed_roles:
                domain = [
                    "|",
                    "&", ("turn_role", "in", sorted(allowed_roles - {"payout"})), ("state", "not in", ("closed", "cancelled")),
                    "&", "&", ("turn_role", "=", "payout"), ("cancel_hold", "=", "none"), ("refund_approver_id", "!=", user.id),
                ]

        # Trả dict act_window mới (không mang id/xml_id của action_refund_case) để Odoo 19
        # hiển thị đúng tiêu đề, domain và bộ lọc mặc định theo role thay vì dùng cache action cũ.
        return {
            "type": "ir.actions.act_window",
            "name": title,
            "res_model": "refund.case",
            "view_mode": "list,form",
            "views": [(False, "list"), (False, "form")],
            "domain": domain,
            "context": ctx,
            "help": base_action.get("help"),
            "target": "current",
        }
