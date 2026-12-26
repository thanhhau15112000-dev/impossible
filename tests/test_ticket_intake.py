"""Kiểm thử bước chọn sản phẩm trước khi tạo Ticket (Python thuần, dữ liệu giả)."""

import pytest

from refund_agent.services.contracts import OrderLineData, OrderLineRef, ValidationError
from refund_agent.services.ticket_intake import ReturnChoice, available_quantity, check_choices


def _line(
    line_id: int, ordered: int = 2, returned: int = 0, held: int = 0, delivered: int | None = None
) -> OrderLineData:
    ref = OrderLineRef("sales", 1, line_id)
    return OrderLineData(
        ref, "SO001", "SP25", "Chuột", ordered, delivered, returned, held, None, "unknown"
    )


def _choice(line_id: int, quantity: int = 1, reason: str | None = "damaged") -> ReturnChoice:
    return ReturnChoice(OrderLineRef("sales", 1, line_id), quantity, reason)


@pytest.mark.parametrize(
    ("ordered", "delivered", "returned", "held", "available"),
    [
        (3, 3, 0, 0, 3),
        (3, 3, 1, 1, 1),
        (3, 2, 0, 0, 2),  # Mới giao một phần
        (3, 2, 1, 1, 0),
        (3, 0, 0, 0, 0),  # Chưa giao
        (2, 3, 0, 0, 2),  # Giao dư vẫn không vượt số mua
        (1, 1, 1, 1, 0),
        (3, None, 1, 0, 2),  # Chưa rõ số đã giao
    ],
)
def test_available_quantity(
    ordered: int, delivered: int | None, returned: int, held: int, available: int
) -> None:
    """Còn trả được = đã giao trừ đã trả và đang giữ, không vượt số mua, không âm."""
    assert available_quantity(_line(7, ordered, returned, held, delivered)) == available


def test_only_delivered_quantity_can_be_returned() -> None:
    """Mua 3 mới giao 2 thì trả được tối đa 2, chưa giao thì hướng dẫn hủy đơn."""
    check_choices([_line(7, 3, delivered=2)], [_choice(7, 2)])
    with pytest.raises(ValidationError, match="từ 1 đến 2"):
        check_choices([_line(7, 3, delivered=2)], [_choice(7, 3)])
    with pytest.raises(ValidationError, match="hủy đơn"):
        check_choices([_line(7, 3, delivered=0)], [_choice(7)])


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
