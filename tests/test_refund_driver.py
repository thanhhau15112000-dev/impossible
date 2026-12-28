"""Test the driver only. No refund rules or expected business results."""

from collections.abc import Iterator
from contextlib import contextmanager

import pytest

import refund_driver
from refund_driver import Handlers, Record, run_case


def test_dispatch_and_snapshot_isolation(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[Record] = []

    @contextmanager
    def open_case(initial: Record) -> Iterator[Handlers]:
        assert initial == {"owner": "alice"}

        def record(params: Record) -> Record:
            calls.append(params)
            return {"calls": calls}

        yield {"lookup_phone": record, "quote": record}
        calls.clear()

    monkeypatch.setattr(refund_driver, "_open_case", open_case)
    actions: list[Record] = [
        {"do": "lookup_phone", "as": "guest"},
        {"do": "quote", "source": "pos", "line": 2},
    ]
    assert run_case({"owner": "alice"}, actions) == [
        {"calls": [{"as": "guest"}]},
        {"calls": [{"as": "guest"}, {"source": "pos", "line": 2}]},
    ]
    assert actions[0]["do"] == "lookup_phone"
    assert not calls


def test_failure_stops_case_and_cleans_up(monkeypatch: pytest.MonkeyPatch) -> None:
    events: list[str] = []

    def fail(params: Record) -> Record:
        events.append("called")
        raise RuntimeError("service unavailable")

    @contextmanager
    def open_case(initial: Record) -> Iterator[Handlers]:
        try:
            yield {"request_help": fail}
        finally:
            events.append("closed")

    monkeypatch.setattr(refund_driver, "_open_case", open_case)
    with pytest.raises(RuntimeError, match="service unavailable") as error:
        run_case({}, [{"do": "request_help"}, {"do": "request_help"}])
    assert error.value.__notes__ == ["Refund step 1: request_help"]
    assert events == ["called", "closed"]
    with pytest.raises(ValueError, match="Step 1"):
        run_case({}, [{"do": "unknown"}])
