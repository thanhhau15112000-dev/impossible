"""Model nhật ký sự kiện bất biến (refund.event) của refund_agent."""

from odoo import fields, models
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
        string="Thời điểm (UTC)",
        required=True,
        default=fields.Datetime.now,
        index=True,
    )
    changes = fields.Text(string="Thay đổi (JSON)")
    reason = fields.Text(string="Lý do")

    def write(self, vals: dict) -> bool:
        if not self.env.is_superuser():
            raise UserError("Lịch sử refund.event chỉ được ghi thêm, không được sửa.")
        return bool(super().write(vals))

    def unlink(self) -> bool:
        if not self.env.is_superuser():
            raise UserError("Lịch sử refund.event chỉ được ghi thêm, không được xóa.")
        return bool(super().unlink())
