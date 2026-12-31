"""Màn hình để nhân viên tự tạo key và nối ứng dụng AI vào MCP."""

import json
from typing import Any
from urllib.parse import urlsplit

from odoo import api, fields, models
from odoo.addons.base.models.res_users import check_identity
from odoo.exceptions import AccessError
from odoo.http import request

from ..models.ir_http import MCP_SCOPE

DURATIONS = [("1", "1 ngày"), ("7", "1 tuần"), ("30", "1 tháng"), ("90", "3 tháng")]
SERVER_NAME = "odoo-hoan-tien"


class RefundMcpConnect(models.TransientModel):
    _name = "refund.mcp.connect"
    _description = "Kết nối MCP"

    name = fields.Char(string="Tên ứng dụng", required=True, default="Claude Code", size=60)
    duration = fields.Selection("_selection_duration", string="Key dùng trong", required=True,
                                default=lambda self: self._selection_duration()[:3][-1][0])

    prompt = fields.Char(string="Dán vào ô chat", readonly=True, default=lambda self: self._default_prompt())

    def _default_prompt(self) -> str:
        base = request.httprequest.host_url if request else self.get_base_url() + "/"
        entry = json.dumps({"type": "http", "url": base + "refund_agent/mcp"})
        return (f'Thêm MCP server "{SERVER_NAME}" vào cấu hình cấp người dùng của Claude Code '
                f"(~/.claude.json, khóa mcpServers): {entry}. Giữ nguyên server khác, thay mục cùng tên nếu có, "
                "không thêm header Authorization. Xong thì nhắc mình mở session mới, chạy /mcp để đăng nhập "
                'trên trình duyệt, rồi thử hỏi "việc đang chờ mình là gì".')

    def _selection_duration(self) -> list[tuple[str, str]]:
        # Không vượt hạn tối đa mà quản trị Odoo đặt cho nhóm của người dùng.
        limit = max(self.env.user.all_group_ids.mapped("api_key_duration"), default=0) or 1
        return [item for item in DURATIONS if int(item[0]) <= limit]

    def _check_user(self) -> None:
        if not (self.env.user._is_internal() and self.env["refund.agent.tools"]._allowed()):
            raise AccessError("Chỉ nhân viên thuộc nhóm hoàn tiền được kết nối MCP.")

    @api.model
    def default_get(self, fields_list: list[str]) -> dict[str, Any]:
        self._check_user()
        return super().default_get(fields_list)

    @api.depends("name")
    def _compute_display_name(self) -> None:
        self.display_name = "Kết nối MCP"

    @check_identity
    def action_create_key(self) -> dict[str, Any]:
        self.ensure_one()
        self._check_user()
        # Không sudo: Odoo tự chặn hạn vượt quyền.
        key = self.env["res.users.apikeys"]._generate(
            MCP_SCOPE, f"MCP: {self.name}", fields.Datetime.add(fields.Datetime.now(), days=int(self.duration)))
        # Lấy địa chỉ người dùng đang mở, web.base.url có thể trỏ nơi khác.
        url = request.httprequest.host_url + "refund_agent/mcp"
        parsed = urlsplit(url)
        header = f"Bearer {key}"
        return {
            "type": "ir.actions.act_window", "name": "Sao chép ngay, key chỉ hiện một lần",
            "res_model": "refund.mcp.key", "views": [(False, "form")], "target": "new",
            "context": {
                "default_url": url,
                "default_key": key,
                "default_command": f'claude mcp add --transport http {SERVER_NAME} {url} '
                                   f'--header "Authorization: {header}"',
                "default_config": json.dumps({"mcpServers": {SERVER_NAME: {
                    "type": "http", "url": url, "headers": {"Authorization": header}}}}),
                "default_insecure": parsed.scheme == "http" and parsed.hostname not in ("localhost", "127.0.0.1"),
            },
        }


class RefundMcpKey(models.AbstractModel):
    """Chỉ để hiện key. Model trừu tượng nên key không nằm lại trong database."""

    _name = "refund.mcp.key"
    _description = "Key MCP vừa tạo"

    id = fields.Id()
    url = fields.Char(string="Địa chỉ", readonly=True)
    key = fields.Char(string="Key", readonly=True)
    command = fields.Char(readonly=True)
    config = fields.Char(readonly=True)
    insecure = fields.Boolean(readonly=True)
