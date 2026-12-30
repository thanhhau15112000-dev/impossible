"""Model nhật ký sự kiện bất biến (refund.event) của refund_agent."""

import json

from odoo import api, fields, models
from odoo.exceptions import UserError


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
    audit_stage = fields.Integer(compute="_compute_audit")

    @api.depends("event_type", "changes", "case_id.partner_id", "case_id.customer_display")
    def _compute_audit(self) -> None:
        from ..wizard.return_flow import CONDITIONS

        titles = {
            "correction": "Điều chỉnh sản phẩm", "created": "Tạo ticket", "data_updated": "Cập nhật ticket",
            "state_changed": "Chuyển trạng thái", "return_picking": "Tạo phiếu nhận hàng",
            "ghn_booking": "Đặt đơn vị vận chuyển lấy hàng", "ghn_status": "Cập nhật vận đơn",
            "line_updated": "Cập nhật sản phẩm", "note_updated": "Sửa ghi chú",
            "evidence_updated": "Cập nhật bằng chứng", "assessment": "Đánh giá chính sách",
            "inspection_policy": "Đối chiếu chính sách khi kiểm hàng",
            "inspection_resolution": "Xử lý chênh lệch",
            "serial_report": "Báo không đối chiếu được sê-ri", "serial_decision": "Quản lý xác minh sê-ri",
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
                        "serial_decision") or {"received_qty", "serial_status"} & set(data):
                stage = 1
            if kind in ("inspection_policy", "inspection_resolution", "assessment", "evidence_updated") or (
                kind == "line_updated" and set(data) - {"received_qty", "return_move_id", "serial_ids", "serial_status"}
            ):
                stage = 2
            details = []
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
                name = field.string if field else "Bằng chứng"
                labels = {}
                if field and field.type == "selection":
                    labels = dict(field._description_selection(self.env))
                elif key == "condition_code":
                    labels = dict(CONDITIONS)

                def display(value, key=key, labels=labels):
                    if isinstance(value, (list, tuple)):
                        return ", ".join(display(item) for item in value) or "—"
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

                details.append(f"{name} · {display(change.get('old'))} → {display(change['new'])}")
            event.audit_title = titles.get(kind, kind)
            event.audit_detail = "\n".join(details)
            event.audit_stage = stage

    def write(self, vals: dict) -> bool:
        if not self.env.is_superuser():
            raise UserError("Lịch sử refund.event chỉ được ghi thêm, không được sửa.")
        return bool(super().write(vals))

    def unlink(self) -> bool:
        if not self.env.is_superuser():
            raise UserError("Lịch sử refund.event chỉ được ghi thêm, không được xóa.")
        return bool(super().unlink())
