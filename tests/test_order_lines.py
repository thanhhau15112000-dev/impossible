from typing import Any

import pytest

from refund_agent.services import OrderLineData, OrderLineRef, ValidationError
from refund_agent.services.order_lines import build_order_line


def make_line(**changes: Any) -> OrderLineData:
    values: dict[str, Any] = dict(
        line_ref=OrderLineRef("sales", 1, 1),
        order_name="SO001",
        product_code="M01",
        product_name="Chuột",
        ordered_qty=3.0,
        delivered_qty=None,
        returned_qty=1.0,
        held_qty=1,
        discounted_line_amount=450_000.0,
    )
    return build_order_line(**(values | changes))


def test_distinct_lines_and_unverified_payment() -> None:
    first = make_line()
    second = make_line(line_ref=OrderLineRef("sales", 1, 2), discounted_line_amount=0)
    pos = make_line(line_ref=OrderLineRef("pos", 1, 1), order_name="POS001")
    assert len({first.line_ref, second.line_ref, pos.line_ref}) == 3
    assert first.discounted_line_amount == 450_000
    assert second.discounted_line_amount == 0
    assert first.delivered_qty is None
    assert first.ordered_qty - first.returned_qty - first.held_qty == 1
    for line in (first, second, pos):
        assert line.net_paid_amount is None
        assert line.amount_status == "unknown"


@pytest.mark.parametrize("changes", [
    {"ordered_qty": 0}, {"ordered_qty": 1.5}, {"held_qty": True},
    {"returned_qty": -1}, {"held_qty": 3}, {"delivered_qty": -1},
    {"discounted_line_amount": 1.5}, {"discounted_line_amount": -1},
    {"returned_qty": None},
])
def test_invalid_line(changes: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        make_line(**changes)
