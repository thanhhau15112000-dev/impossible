from odoo import api, fields, models


class RefundMcpOauthCode(models.Model):
    """Mã đổi token, dùng một lần. Chỉ controller đọc ghi, mã chỉ lưu dạng băm."""

    _name = "refund.mcp.oauth.code"
    _description = "Mã đăng nhập MCP chờ đổi token"

    name = fields.Char(string="Mã băm", required=True, index=True)
    user_id = fields.Many2one("res.users", required=True, ondelete="cascade")
    client_id = fields.Char(required=True)
    client_name = fields.Char(required=True)
    redirect_uri = fields.Char(required=True)
    challenge = fields.Char(required=True)
    expires_at = fields.Datetime(required=True)

    @api.autovacuum
    def _gc_expired(self) -> None:
        self.search([("expires_at", "<", fields.Datetime.now())]).unlink()
