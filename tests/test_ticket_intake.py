"""Kiểm thử bước chọn sản phẩm trước khi tạo Ticket (Python thuần, dữ liệu giả)."""

from dataclasses import replace

import pytest

from refund_agent.services.contracts import OrderLineData, OrderLineRef, ValidationError
from refund_agent.services.ticket_intake import ReturnChoice, available_quantity, check_choices


def _line(line_id: int, ordered: int = 2, returned: int = 0, held: int = 0) -> OrderLineData:
    ref = OrderLineRef("sales", 1, line_id)
    return OrderLineData(ref, "SO001", "SP25", "Chuột", ordered, ordered, returned, held, None, "unknown")


def _choice(line_id: int, quantity: int = 1, reason: str | None = "damaged") -> ReturnChoice:
    return ReturnChoice(OrderLineRef("sales", 1, line_id), quantity, reason)


@pytest.mark.parametrize(
    ("ordered", "returned", "held", "available"),
    [(3, 0, 0, 3), (3, 1, 1, 1), (2, 2, 0, 0), (1, 1, 1, 0)],
)
def test_available_quantity(ordered: int, returned: int, held: int, available: int) -> None:
    """Còn trả được = đã mua trừ đã trả và đang giữ, không bao giờ âm."""
    assert available_quantity(_line(7, ordered, returned, held)) == available


def test_same_product_on_two_lines_is_accepted() -> None:
    """Hai dòng cùng sản phẩm là hai lựa chọn riêng."""
    check_choices([_line(7), _line(8)], [_choice(7), _choice(8, 2)])


@pytest.mark.parametrize(
    ("choices", "message"),
    [
        ([], "ít nhất một sản phẩm"),
        ([_choice(99)], "không còn trong đơn"),
        ([_choice(7), _choice(7)], "chỉ được chọn một lần"),
        ([_choice(7, 0)], "từ 1 đến 2"),
        ([_choice(7, -1)], "từ 1 đến 2"),
        ([_choice(7, 3)], "từ 1 đến 2"),
        ([_choice(7, reason=None)], "lý do"),
        ([_choice(9)], "không còn số lượng"),
    ],
)
def test_wrong_choices_are_rejected(choices: list[ReturnChoice], message: str) -> None:
    """Chọn sai thì báo lỗi rõ ràng."""
    with pytest.raises(ValidationError, match=message):
        check_choices([_line(7), _line(9, 1, 1)], choices)


def test_same_line_id_from_other_source_is_rejected() -> None:
    """Dòng POS trùng ID với dòng Sales không được coi là một."""
    choice = ReturnChoice(OrderLineRef("pos", 1, 7), 1, "damaged")
    with pytest.raises(ValidationError, match="không còn trong đơn"):
        check_choices([_line(7)], [choice])


@pytest.mark.parametrize("delivered", [None, 0])
def test_missing_delivery_cannot_be_selected(delivered: int | None) -> None:
    line = replace(_line(7), delivered_qty=delivered)
    assert available_quantity(line) == 0
    with pytest.raises(ValidationError, match="chưa xác nhận giao hàng"):
        check_choices([line], [_choice(7)])


def test_partial_delivery_and_holds() -> None:
    line = replace(_line(7, 5, 1, 1), delivered_qty=3)
    assert available_quantity(line) == 1
    check_choices([line], [_choice(7)])
    with pytest.raises(ValidationError):
        check_choices([line], [_choice(7, 2)])


def test_own_hold_does_not_release_another_ticket() -> None:
    from types import SimpleNamespace

    from odoo_addons.refund_agent.services.ticket_intake import available_quantity

    one = SimpleNamespace(ordered_qty=1, delivered_qty=1, returned_qty=0, held_qty=2)
    assert available_quantity(one, own=1) == 0
    one.held_qty = 1
    assert available_quantity(one, own=1) == 1
