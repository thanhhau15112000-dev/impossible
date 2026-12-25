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


def available_quantity(line: OrderLineData) -> int:
    """Số lượng còn trả được: đã giao trừ đã trả và đang giữ (D31).

    Chưa rõ số đã giao thì tạm tính theo số mua, bước xét điều kiện hoàn sẽ kiểm lại.
    """
    limit = line.ordered_qty
    if line.delivered_qty is not None:
        limit = min(limit, line.delivered_qty)
    return max(limit - line.returned_qty - line.held_qty, 0)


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
        available = available_quantity(line)
        if available == 0:
            raise ValidationError(f"{line.product_name}: không còn số lượng để trả.")
        if not 1 <= choice.quantity <= available:
            raise ValidationError(f"{line.product_name}: số lượng trả phải từ 1 đến {available}.")
        if not choice.reason_code:
            raise ValidationError(f"{line.product_name}: cần chọn lý do trả.")
