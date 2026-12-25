"""Model nhật ký sự kiện bất biến (refund.event) của refund_agent."""

import json
from typing import Any

from odoo import api, fields, models
from odoo.exceptions import UserError


EVENT_LABELS: dict[str, str] = {
    "created": "Tạo Ticket",
    "state_changed": "Chuyển trạng thái",
    "data_updated": "Sửa thông tin",
    "line_updated": "Sửa dòng yêu cầu",
    "note_updated": "Sửa mô tả của khách",
    "evidence_updated": "Cập nhật bằng chứng",
    # Phương án hoàn tiền và yêu cầu hủy (Q07).
    "assessment_attached": "Tính tiền hoàn",
    "assessment_approved": "Duyệt phương án",
    "cancel_request": "Khách xin hủy",
    "cancel_withdraw": "Rút yêu cầu hủy",
    "cancel_release": "Gỡ giữ chi",
    "cancel_reconcile": "Đối soát yêu cầu hủy",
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
    rule_code = fields.Char(string="Mã quy tắc")
    occurred_at = fields.Datetime(
        string="Thời điểm (UTC)",
        required=True,
        default=fields.Datetime.now,
        index=True,
    )
    changes = fields.Text(string="Thay đổi (JSON)")
    reason = fields.Text(string="Lý do")
    # Bản dễ đọc của event_type và changes, để nhân viên không phải đọc JSON.
    event_label = fields.Char(string="Sự kiện", compute="_compute_summary")
    summary = fields.Text(string="Nội dung thay đổi", compute="_compute_summary")

    @api.depends(
        "event_type", "changes", "case_id.partner_id", "case_id.verified_at",
        "case_id.verified_by_id", "case_id.verification_method",
    )
    def _compute_summary(self) -> None:
        for event in self:
            event.event_label = EVENT_LABELS.get(event.event_type, event.event_type)
            changes = json.loads(event.changes or "{}")
            event.summary = "\n".join(
                event._describe(name, change) for name, change in sorted(changes.items())
            )

    def _describe(self, name: str, change: dict[str, Any]) -> str:
        """Một dòng kiểu ``Trạng thái: Nháp tiếp nhận → Đã xác minh``."""
        field = self.env["refund.case"]._fields.get(name)
        field = self.env["refund.case.line"]._fields.get(name) or field
        labels = dict(field.selection) if field and field.type == "selection" else {}

        def show(value: Any) -> str:
            if isinstance(value, (list, tuple)):
                return ", ".join(show(item) for item in value) or "trống"
            if isinstance(value, dict):
                if name == "partner_id" and (
                    not self.case_id._has_customer_verification()
                    or value.get("id") != self.case_id.partner_id.id
                ):
                    # D05: chỉ hiện tên khách đang gắn với Ticket, giống ô Khách.
                    return "đã che"
                if name in ("sale_line_id", "pos_line_id"):
                    # Tên dòng bán của Odoo có thể kèm tên khách.
                    return f"dòng số {value.get('id')}"
                value = value.get("name") or value.get("id")
            if isinstance(value, bool) and field and field.type == "boolean":
                return "Có" if value else "Không"
            if value is None or value is False or value == "":
                return "trống"
            return str(labels.get(value, value))

        label = field.string if field else name
        if change.get("old") is None:
            return f"{label}: {show(change.get('new'))}"
        return f"{label}: {show(change['old'])} → {show(change.get('new'))}"

    def write(self, vals: dict) -> bool:
        if not self.env.is_superuser():
            raise UserError("Lịch sử refund.event chỉ được ghi thêm, không được sửa.")
        return bool(super().write(vals))

    def unlink(self) -> bool:
        if not self.env.is_superuser():
            raise UserError("Lịch sử refund.event chỉ được ghi thêm, không được xóa.")
        return bool(super().unlink())
