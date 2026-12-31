"""Model nhật ký sự kiện bất biến (refund.event) của refund_agent."""

import json

from odoo import api, fields, models
from odoo.exceptions import UserError


CHANGE_EVENT_TYPES = frozenset(
    {"data_updated", "line_updated", "note_updated", "evidence_updated"}
)

ACTOR_ROLE_SELECTION = [
    ("intake", "Tiếp nhận"),
    ("inspection", "Kho"),
    ("approval", "Người duyệt"),
    ("manager", "Quản lý"),
    ("payout", "Kế toán chi"),
    ("admin", "Quản trị"),
]

EVENT_TYPE_ROLES = {
    "created": "intake",
    "data_updated": "intake",
    "note_updated": "intake",
    "ghn_booking": "intake",
    "ghn_status": "intake",
    "assessment": "intake",
    "inspection_resolution": "intake",
    "return_picking": "inspection",
    "inspection_policy": "inspection",
    "evidence_updated": "inspection",
    "serial_report": "inspection",
    "serial_decision": "manager",
    "cancel_release": "manager",
    "cancel_reconcile": "manager",
}

STATE_TARGET_ROLES = {
    "verified": "intake",
    "waiting_return": "intake",
    "received": "inspection",
    "inspected": "inspection",
    "waiting_confirm": "intake",
    "waiting_approval": "intake",
    "approved": "approval",
    "paid": "payout",
    "closed": "intake",
    "reopened": "manager",
}


class RefundEvent(models.Model):
    """Lịch sử thay đổi Ticket — chỉ ghi thêm, chặn sửa và xóa từ người dùng thường."""

    _name = "refund.event"
    _description = "Lịch sử sự kiện Ticket hoàn tiền"
    _order = "occurred_at desc, id desc"

    case_id = fields.Many2one(
        "refund.case",
        string="Ticket",
        required=True,
        ondelete="restrict",
        index=True,
    )
    company_id = fields.Many2one(
        "res.company",
        string="Công ty",
        related="case_id.company_id",
        store=True,
        index=True,
    )
    version = fields.Integer(string="Phiên bản", required=True)
    event_type = fields.Char(string="Loại sự kiện", required=True, index=True)
    actor_id = fields.Many2one(
        "res.users",
        string="Người thực hiện",
        required=True,
        default=lambda self: self.env.user,
    )
    actor_role = fields.Selection(
        ACTOR_ROLE_SELECTION,
        string="Vai trò thao tác",
        readonly=True,
    )
    rule_code = fields.Char(string="Mã quy tắc")
    occurred_at = fields.Datetime(
        string="Thời điểm",
        required=True,
        default=fields.Datetime.now,
        index=True,
    )
    changes = fields.Text(string="Thay đổi (JSON)")
    reason = fields.Text(string="Lý do")

    audit_title = fields.Char(string="Thao tác", compute="_compute_audit")
    audit_detail = fields.Text(string="Thay đổi", compute="_compute_audit")
    audit_changes = fields.Json(string="Chi tiết thay đổi", compute="_compute_audit")
    audit_stage = fields.Integer(compute="_compute_audit")
    log_category = fields.Selection(
        [("change", "Thay đổi dữ liệu"), ("activity", "Hoạt động")],
        string="Nhóm log",
        compute="_compute_audit",
    )

    @api.depends("event_type", "changes", "case_id.partner_id", "case_id.customer_display")
    def _compute_audit(self) -> None:
        from ..wizard.return_flow import CONDITIONS

        titles = {
            "correction": "Ghi nhận điều chỉnh", "created": "Tạo ticket", "data_updated": "Cập nhật ticket",
            "state_changed": "Chuyển trạng thái", "return_picking": "Tạo phiếu nhận hàng",
            "ghn_booking": "Đặt đơn vị vận chuyển lấy hàng", "ghn_status": "Cập nhật vận đơn",
            "line_updated": "Cập nhật sản phẩm", "note_updated": "Sửa ghi chú",
            "evidence_updated": "Cập nhật bằng chứng", "assessment": "Đánh giá chính sách",
            "inspection_policy": "Đối chiếu chính sách khi kiểm hàng",
            "inspection_resolution": "Xử lý chênh lệch",
            "serial_report": "Báo không đối chiếu được sê-ri", "serial_decision": "Quản lý xác minh sê-ri",
            "cancel_request": "Khách yêu cầu hủy", "cancel_withdraw": "Rút yêu cầu hủy",
            "cancel_release": "Gỡ tạm giữ chi", "cancel_reconcile": "Đối soát yêu cầu hủy",
        }
        stages = {"draft": 0, "verified": 0, "waiting_return": 1, "received": 1,
                  "inspected": 2, "waiting_confirm": 3, "waiting_approval": 3,
                  "approved": 3, "paid": 4, "closed": 4}
        for event in self:
            try:
                data = json.loads(event.changes or "{}")
            except ValueError:
                data = {}
            if not isinstance(data, dict):
                data = {}
            kind = event.event_type
            stage = 0
            if kind in ("return_picking", "ghn_booking", "ghn_status", "serial_report",
                        "serial_decision") or {"received_qty", "serial_status", "return_method"} & set(data):
                stage = 1
            if kind in ("inspection_policy", "inspection_resolution", "assessment", "evidence_updated") or (
                kind == "line_updated" and set(data) - {"received_qty", "return_move_id", "serial_ids", "serial_status"}
            ):
                stage = 2
            if kind in ("cancel_request", "cancel_withdraw", "cancel_release", "cancel_reconcile"):
                stage = 3
            details = []
            rows = []
            for key, change in data.items():
                if not isinstance(change, dict) or "new" not in change:
                    continue
                if key == "state":
                    stage = stages.get(str(change["new"]), stage)
                model = "refund.case.line" if kind in ("line_updated", "note_updated") else "refund.case"
                field = self.env[model]._fields.get(key)
                if any(x in key for x in ("otp", "token", "password")):
                    continue
                # T08 ghi thay đổi ảnh bằng khóa riêng, không phải trường của Ticket.
                if not field and kind != "evidence_updated":
                    continue
                name = field.string if field else ("Ảnh kiểm hàng" if key == "inspection_photo" else "Bằng chứng")
                labels = {}
                is_bool = bool(field and field.type == "boolean")
                if field and field.type == "selection":
                    labels = dict(field._description_selection(self.env))
                elif key == "condition_code":
                    labels = dict(CONDITIONS)

                def display(value, key=key, labels=labels, is_bool=is_bool):
                    if isinstance(value, (list, tuple)):
                        return ", ".join(display(item) for item in value) or "—"
                    if is_bool and isinstance(value, bool):
                        return "Có" if value else "Không"
                    if value is None or value is False or value == "":
                        return "—"
                    if isinstance(value, dict):
                        # D05: chỉ hiện tên khách đang gắn với Ticket và đã xác minh.
                        if key == "partner_id" and (
                            not event.case_id._has_customer_verification()
                            or value.get("id") != event.case_id.partner_id.id
                        ):
                            return "đã che"
                        if key in ("sale_line_id", "pos_line_id"):
                            # Tên dòng bán của Odoo có thể kèm tên khách.
                            return f"dòng số {value.get('id')}"
                        return value.get("name") or str(value.get("id") or "—")
                    return labels.get(str(value), str(value))

                old_disp = display(change.get("old"))
                new_disp = display(change["new"])
                details.append(f"{name} · {old_disp} → {new_disp}")
                rows.append({"key": key, "label": name, "old": old_disp, "new": new_disp})
            event.audit_title = titles.get(kind, kind)
            event.audit_detail = "\n".join(details)
            event.audit_changes = rows
            event.audit_stage = stage
            event.log_category = "change" if kind in CHANGE_EVENT_TYPES else "activity"

    def _infer_actor_role(self, vals: dict) -> str | bool:
        """Suy luận vai trò nghiệp vụ phía server — không tin giá trị từ client."""
        actor = self.env["res.users"].sudo().browse(vals.get("actor_id") or self.env.uid)
        user_roles = [
            role for role in ("intake", "inspection", "approval", "manager", "payout")
            if actor.has_group(f"refund_agent.group_refund_{role}")
        ]
        if "manager" in user_roles and "approval" in user_roles:
            user_roles = [r for r in user_roles if r != "approval"]
        if len(user_roles) == 1:
            return user_roles[0]
        event_type = vals.get("event_type") or ""
        if event_type in EVENT_TYPE_ROLES:
            return EVENT_TYPE_ROLES[event_type]
        if event_type == "state_changed":
            try:
                data = json.loads(vals.get("changes") or "{}")
            except ValueError:
                data = {}
            new_state = (data.get("state") or {}).get("new") if isinstance(data, dict) else None
            if new_state in STATE_TARGET_ROLES:
                return STATE_TARGET_ROLES[str(new_state)]
        if event_type == "line_updated":
            return "inspection"
        if actor.has_group("refund_agent.group_refund_admin"):
            return "admin"
        return False

    @api.model_create_multi
    def create(self, vals_list: list[dict]):
        for vals in vals_list:
            vals["actor_role"] = self._infer_actor_role(vals)
        return super().create(vals_list)

    def write(self, vals: dict) -> bool:
        if not self.env.is_superuser():
            raise UserError("Lịch sử refund.event chỉ được ghi thêm, không được sửa.")
        return bool(super().write(vals))

    def unlink(self) -> bool:
        if not self.env.is_superuser():
            raise UserError("Lịch sử refund.event chỉ được ghi thêm, không được xóa.")
        return bool(super().unlink())
