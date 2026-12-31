"""Kiểm thử phần Python thuần của agent: vòng lặp, kiểm tra số tiền, che dữ liệu, MCP, gọi mô hình."""

import json
from typing import Any

import pytest

from refund_agent.services.agent import AgentError, Step, ToolCall, ToolResult, amounts, redact, run_agent
from refund_agent.services.llm import open_conversation
from refund_agent.services.mcp import handle

TOOL = {"name": "doc_de_xuat", "description": "Đọc số tiền", "input_schema": {"type": "object"}}


class Scripted:
    def __init__(self, *steps: Step) -> None:
        self.steps = list(steps)
        self.seen: list[tuple[ToolResult, ...]] = []

    def step(self, results: tuple[ToolResult, ...], timeout: float) -> Step:
        self.seen.append(results)
        return self.steps.pop(0)


def _read(name: str, arguments: Any) -> dict[str, Any]:
    return {"so_tien": "400.000đ"}


def _ask(*steps: Step, **kwargs: Any) -> str:
    return run_agent(Scripted(*steps), _read, **kwargs).text


CALL = Step("", (ToolCall("1", "doc_de_xuat", {}),))


def test_answer_may_only_repeat_amounts_from_tools() -> None:
    assert _ask(CALL, Step("Đề xuất hoàn 400.000đ.")) == "Đề xuất hoàn 400.000đ."
    assert _ask(CALL, Step("Đề xuất hoàn 400k.")) == "Đề xuất hoàn 400k."
    for invented in ("Hoàn 450.000đ.", "Hoàn 450k.", "Hoàn 1,5 triệu.", "Hoàn 450000 đồng.", "Hoàn 0đ."):
        with pytest.raises(AgentError) as raised:
            _ask(CALL, Step(invented))
        assert raised.value.code == "unverified_amount", invented


def test_amounts_ignore_codes_dates_and_counts() -> None:
    assert amounts("Ticket RF/2026/00514 ngày 31/12/2026, trả 1 trong 2 đơn, hạn 7 ngày") == set()


def test_loop_stops_on_timeout_and_step_limit() -> None:
    times = iter([0.0, 0.0, 31.0])
    with pytest.raises(AgentError) as raised:
        _ask(CALL, Step("xong"), clock=lambda: next(times))
    assert raised.value.code == "timeout"
    with pytest.raises(AgentError) as raised:
        _ask(*[CALL] * 5)
    assert raised.value.code == "too_many_steps"
    with pytest.raises(AgentError):
        _ask(Step("  "))


def test_redact_hides_contacts_but_keeps_money_and_codes() -> None:
    text = redact("Gọi 0901 234 567, mail an@x.vn, STK 0123456789012. Hoàn 1.250.000đ, INV/2026/00001")
    assert "0901" not in text and "an@x.vn" not in text and "0123456789012" not in text
    assert "1.250.000đ" in text and "INV/2026/00001" in text


def test_mcp_protocol() -> None:
    def ask(method: str, params: Any = None) -> Any:
        return handle({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}, [TOOL], _read)

    assert ask("initialize", {"protocolVersion": "2025-06-18"})["result"]["protocolVersion"] == "2025-06-18"
    assert ask("initialize", {"protocolVersion": "1999-01-01"})["result"]["protocolVersion"] == "2025-11-25"
    assert ask("tools/list")["result"]["tools"][0]["inputSchema"] == {"type": "object"}
    content = ask("tools/call", {"name": "doc_de_xuat"})["result"]
    assert ask("tools/call", {"name": ["x"]})["error"]["code"] == -32602
    assert json.loads(content["content"][0]["text"]) == {"so_tien": "400.000đ"}
    assert content["isError"] is False
    assert ask("tools/call", {"name": "duyet_ho_so"})["error"]["code"] == -32602
    assert ask("resources/list")["error"]["code"] == -32601
    assert handle({"jsonrpc": "2.0", "method": "notifications/initialized"}, [TOOL], _read) is None
    batch = handle([], [TOOL], _read)
    assert batch is not None and batch["error"]["code"] == -32600


def test_claude_loop_replays_blocks_and_returns_tool_results() -> None:
    blocks = [{"type": "thinking", "thinking": "", "signature": "s"},
              {"type": "tool_use", "id": "t1", "name": "doc_de_xuat", "input": {}}]
    replies = [(200, {"stop_reason": "tool_use", "content": blocks}),
               (200, {"stop_reason": "end_turn", "content": [{"type": "text", "text": "Hoàn 400.000đ."}]})]
    sent: list[dict[str, Any]] = []

    def post(url: str, headers: dict[str, str], body: dict[str, Any], timeout: float) -> tuple[int, Any]:
        sent.append(json.loads(json.dumps(body)))
        return replies.pop(0)

    conversation = open_conversation("anthropic", post, "k", "", "s", [TOOL], "Hỏi")
    assert run_agent(conversation, _read).text == "Hoàn 400.000đ."
    assert sent[0]["model"] == "claude-opus-5-6"
    assert sent[1]["messages"][1] == {"role": "assistant", "content": blocks}
    assert sent[1]["messages"][2]["content"][0]["tool_use_id"] == "t1"


def test_openai_loop() -> None:
    call = {"id": "c1", "type": "function", "function": {"name": "doc_de_xuat", "arguments": "{}"}}
    replies = [
        (200, {"choices": [{"finish_reason": "tool_calls", "message": {"role": "assistant", "tool_calls": [call]}}]}),
        (200, {"choices": [{"finish_reason": "stop", "message": {"role": "assistant", "content": "400.000đ"}}]}),
    ]
    conversation = open_conversation("openai", lambda *a: replies.pop(0), "k", "m", "s", [TOOL], "Hỏi")
    assert run_agent(conversation, _read).text == "400.000đ"


@pytest.mark.parametrize(("status", "body", "code"), [
    (401, {}, "auth"), (429, {}, "rate_limit"), (500, {}, "provider"),
    (200, {"stop_reason": "refusal", "content": []}, "refusal"),
    (200, {"stop_reason": "max_tokens", "content": []}, "bad_response"),
])
def test_provider_errors(status: int, body: dict[str, Any], code: str) -> None:
    conversation = open_conversation("anthropic", lambda *a: (status, body), "k", "", "s", [TOOL], "Hỏi")
    with pytest.raises(AgentError) as raised:
        run_agent(conversation, _read)
    assert raised.value.code == code


@pytest.mark.parametrize(("provider", "model"), [("", ""), ("openai", ""), ("gemini", "x")])
def test_incomplete_configuration(provider: str, model: str) -> None:
    with pytest.raises(AgentError) as raised:
        open_conversation(provider, lambda *a: (200, {}), "k", model, "s", [TOOL], "Hỏi")
    assert raised.value.code == "not_configured"
