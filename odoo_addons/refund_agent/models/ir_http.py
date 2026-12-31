import re

from werkzeug.datastructures import WWWAuthenticate
from werkzeug.exceptions import Unauthorized

from odoo import models
from odoo.exceptions import AccessDenied
from odoo.http import request

# Key mang scope này chỉ mở được MCP. XML-RPC và các route bearer khác đòi scope "rpc"
# nên không nhận, người cầm key không ghi được dữ liệu Odoo.
MCP_SCOPE = "refund_agent.mcp"


class IrHttp(models.AbstractModel):
    _inherit = "ir.http"

    @classmethod
    def _auth_method_refund_mcp(cls) -> None:
        header = request.httprequest.headers.get("Authorization", "")
        match = re.match(r"^bearer\s+(.+)$", header, re.IGNORECASE)
        uid = match and request.env["res.users.apikeys"]._check_credentials(
            scope=MCP_SCOPE, key=match.group(1))
        if not uid:
            metadata = request.httprequest.host_url + ".well-known/oauth-protected-resource/refund_agent/mcp"
            # Ứng dụng đọc địa chỉ này để tự mở màn hình đăng nhập.
            raise Unauthorized("Invalid apikey", www_authenticate=WWWAuthenticate(
                "bearer", {"resource_metadata": metadata}))
        if request.env.uid and request.env.uid != uid:
            raise AccessDenied("Session user does not match the used apikey.")
        request.update_env(user=uid)
        request.session.can_save = False  # Không giữ phiên.
