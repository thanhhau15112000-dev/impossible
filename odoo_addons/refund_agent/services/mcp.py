"""Máy chủ MCP không trạng thái: xử lý một thông điệp JSON-RPC (Python thuần)."""

import json
from collections.abc import Callable
from typing import Any

PROTOCOL_VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26")
SERVER_INFO = {"name": "refund_agent", "version": "1.0.0"}


def error(request_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}}


def handle(
    message: Any,
    tools: list[dict[str, Any]],
    call_tool: Callable[[str, Any], dict[str, Any]],
) -> dict[str, Any] | None:
    """Trả phản hồi JSON-RPC, hoặc None nếu thông điệp là notification."""
    if (not isinstance(message, dict) or message.get("jsonrpc") != "2.0"
            or not isinstance(message.get("method"), str)):
        return error(None, -32600, "Invalid Request")
    if "id" not in message:
        return None
    request_id, method = message["id"], message["method"]
    params = message.get("params") or {}
    if not isinstance(params, dict):
        return error(request_id, -32602, "Invalid params")
    result: dict[str, Any]
    if method == "initialize":
        asked = params.get("protocolVersion")
        result = {
            "protocolVersion": asked if asked in PROTOCOL_VERSIONS else PROTOCOL_VERSIONS[0],
            "capabilities": {"tools": {}},
            "serverInfo": SERVER_INFO,
        }
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": [
            {"name": tool["name"], "description": tool["description"],
             "inputSchema": tool["input_schema"], "annotations": {"readOnlyHint": True}}
            for tool in tools
        ]}
    elif method == "tools/call":
        name = params.get("name")
        if not isinstance(name, str) or name not in [tool["name"] for tool in tools]:
            return error(request_id, -32602, "Unknown tool")
        data = call_tool(name, params.get("arguments") or {})
        result = {
            "content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False, default=str)}],
            "isError": "error" in data,
        }
    else:
        return error(request_id, -32601, "Method not found")
    return {"jsonrpc": "2.0", "id": request_id, "result": result}
