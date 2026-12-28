"""Kiểm tra các sản phẩm được chọn trước khi tạo Ticket (T02.2, Python thuần)."""

from collections.abc import Sequence
from dataclasses import dataclass

from .contracts import OrderLineData, OrderLineRef, ValidationError


@dataclass(frozen=True)
class ReturnChoice:
    """Một dòng sản phẩm nhân viên đã tick chọn. Mỗi dòng sẽ thành một Ticket."""

    line_ref: OrderLineRef
    quantity: int
    reason_code: str | None
    note: str = ""


def available_quantity(line: OrderLineData, own: int = 0) -> int:
    """Chỉ nhận hàng đã giao, trừ số đã trả và đang giữ.

    ``own`` là số chiếc Ticket đang xét tự giữ. Cộng lại trước khi chặn dưới ở 0,
    để hai Ticket giữ chồng nhau không cùng qua được.
    """
    delivered = min(line.ordered_qty, line.delivered_qty or 0)
    return max(delivered - line.returned_qty - line.held_qty + own, 0)


def check_choices(lines: Sequence[OrderLineData], choices: Sequence[ReturnChoice]) -> None:
    """Báo lỗi nếu có lựa chọn sai. ``lines`` phải là dữ liệu vừa đọc lại từ đơn."""
    if not choices:
        raise ValidationError("Cần chọn ít nhất một sản phẩm.")
    # Tìm theo cả nguồn, đơn và ID dòng, nên hai dòng cùng sản phẩm không bị lẫn.
    by_ref = {line.line_ref: line for line in lines}
    seen: set[OrderLineRef] = set()
    for choice in choices:
        line = by_ref.get(choice.line_ref)
        if line is None:
            raise ValidationError("Sản phẩm đã chọn không còn trong đơn. Hãy chọn lại đơn.")
        if choice.line_ref in seen:
            raise ValidationError(f"{line.product_name}: một dòng chỉ được chọn một lần.")
        seen.add(choice.line_ref)
        if line.delivered_qty == 0:
            raise ValidationError(
                f"{line.product_name}: chưa giao cho khách nên không thể trả. Hãy hướng dẫn khách hủy đơn."
            )
        if line.delivered_qty is None:
            raise ValidationError(f"{line.product_name}: chưa xác nhận giao hàng.")
        available = available_quantity(line)
        if available == 0:
            raise ValidationError(f"{line.product_name}: không còn số lượng để trả.")
        if not 1 <= choice.quantity <= available:
            raise ValidationError(f"{line.product_name}: số lượng trả phải từ 1 đến {available}.")
        if not choice.reason_code:
            raise ValidationError(f"{line.product_name}: cần chọn lý do trả.")
