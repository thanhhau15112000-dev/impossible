"""Gọi Claude hoặc OpenAI qua HTTP. Image Odoo không có SDK của hai nhà cung cấp."""

import json
from collections.abc import Callable
from typing import Any

from .agent import AgentError, Step, ToolCall, ToolResult

# post(url, headers, body, timeout) -> (status, body JSON)
Post = Callable[[str, dict[str, str], dict[str, Any], float], tuple[int, Any]]

PROVIDERS = ("anthropic", "openai")
DEFAULT_ANTHROPIC_MODEL = "claude-opus-5-6"
MAX_TOKENS = 4000
# Các model nhận output_config.effort và fallbacks="default".
_TUNABLE = ("claude-opus-5-6", "claude-sonnet-5-6", "claude-fable-5-2")


def _request(post: Post, url: str, headers: dict[str, str], body: dict[str, Any], timeout: float) -> dict[str, Any]:
    status, data = post(url, headers, body, timeout)
    if status in (401, 403):
        raise AgentError("auth")
    if status == 429:
        raise AgentError("rate_limit")
    if status != 200 or not isinstance(data, dict):
        raise AgentError("provider", f"HTTP {status}")
    return data


class AnthropicConversation:
    URL = "https://api.anthropic.com/v1/messages"

    def __init__(self, post: Post, api_key: str, model: str, system: str,
                 tools: list[dict[str, Any]], question: str) -> None:
        self._post = post
        self._headers = {"x-api-key": api_key, "anthropic-version": "2026-10-21"}
        self._body: dict[str, Any] = {
            "model": model, "max_tokens": MAX_TOKENS, "system": system, "tools": tools,
        }
        if model in _TUNABLE:
            self._headers["anthropic-beta"] = "server-side-fallback-2026-07-01"
            self._body.update(fallbacks="default", output_config={"effort": "low"})
        self._messages: list[dict[str, Any]] = [{"role": "user", "content": question}]

    def step(self, results: tuple[ToolResult, ...], timeout: float) -> Step:
        if results:
            self._messages.append({"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": item.call.id,
                 "content": item.as_text(), "is_error": item.failed}
                for item in results
            ]})
        data = _request(self._post, self.URL, self._headers,
                        {**self._body, "messages": self._messages}, timeout)
        content = data.get("content")
        stop = data.get("stop_reason")
        if stop == "refusal":
            raise AgentError("refusal")
        if stop not in ("end_turn", "tool_use") or not isinstance(content, list):
            raise AgentError("bad_response", f"stop_reason={stop}")
        # Gửi lại nguyên các khối, kể cả thinking, để lượt sau hợp lệ.
        self._messages.append({"role": "assistant", "content": content})
        calls = tuple(
            ToolCall(block["id"], block["name"], block.get("input"))
            for block in content if block.get("type") == "tool_use"
        ) if stop == "tool_use" else ()
        text = "".join(block.get("text", "") for block in content if block.get("type") == "text")
        return Step(text, calls)


class OpenAIConversation:
    URL = "https://api.openai.com/v1/chat/completions"

    def __init__(self, post: Post, api_key: str, model: str, system: str,
                 tools: list[dict[str, Any]], question: str) -> None:
        self._post = post
        self._headers = {"Authorization": f"Bearer {api_key}"}
        self._body = {
            "model": model,
            "max_completion_tokens": MAX_TOKENS,
            "tools": [{"type": "function", "function": {
                "name": tool["name"], "description": tool["description"],
                "parameters": tool["input_schema"],
            }} for tool in tools],
        }
        self._messages: list[dict[str, Any]] = [
            {"role": "system", "content": system}, {"role": "user", "content": question},
        ]

    def step(self, results: tuple[ToolResult, ...], timeout: float) -> Step:
        self._messages.extend(
            {"role": "tool", "tool_call_id": item.call.id, "content": item.as_text()}
            for item in results
        )
        data = _request(self._post, self.URL, self._headers,
                        {**self._body, "messages": self._messages}, timeout)
        try:
            choice = data["choices"][0]
            message = choice["message"]
            if choice["finish_reason"] not in ("stop", "tool_calls"):
                raise AgentError("bad_response", f"finish_reason={choice['finish_reason']}")
            calls = tuple(
                ToolCall(call["id"], call["function"]["name"], _arguments(call["function"]["arguments"]))
                for call in message.get("tool_calls") or ()
            )
        except (KeyError, IndexError, TypeError) as exc:
            raise AgentError("bad_response") from exc
        self._messages.append(message)
        return Step(message.get("content") or "", calls)


def _arguments(raw: str) -> Any:
    try:
        return json.loads(raw)
    except ValueError as exc:
        raise AgentError("bad_response", "Tham số công cụ không phải JSON.") from exc


def open_conversation(provider: str, post: Post, api_key: str, model: str, system: str,
                      tools: list[dict[str, Any]], question: str) -> AnthropicConversation | OpenAIConversation:
    if provider == "anthropic":
        return AnthropicConversation(post, api_key, model or DEFAULT_ANTHROPIC_MODEL, system, tools, question)
    if provider == "openai" and model:
        return OpenAIConversation(post, api_key, model, system, tools, question)
    raise AgentError("not_configured")
