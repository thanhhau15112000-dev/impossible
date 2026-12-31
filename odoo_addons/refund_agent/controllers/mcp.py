"""Điểm vào MCP (Streamable HTTP, không trạng thái, không SSE).

Xác thực bằng key MCP của từng người dùng (xem ``models/ir_http.py``), nên công cụ chạy
đúng quyền của người đó.
"""

import json
from typing import Any
from urllib.parse import urlsplit

from odoo import http
from odoo.http import request

from ..services.mcp import error, handle


class RefundMcpController(http.Controller):
    @http.route("/refund_agent/mcp", type="http", auth="refund_mcp", methods=["POST"], csrf=False,
                max_content_length=64 * 1024)
    def mcp(self) -> Any:
        origin = request.httprequest.headers.get("Origin")
        if origin and urlsplit(origin).netloc != request.httprequest.host:
            return request.make_json_response(error(None, -32600, "Origin not allowed"), status=403)
        tools = request.env["refund.agent.tools"]
        if not tools._allowed():
            return request.make_json_response(error(None, -32600, "Forbidden"), status=403)
        try:
            message = json.loads(request.httprequest.get_data())
        except ValueError:
            return request.make_json_response(error(None, -32700, "Parse error"), status=400)
        reply = handle(message, tools._specs(), tools._call)
        if reply is None:
            return request.make_response("", status=202)
        return request.make_json_response(reply)
