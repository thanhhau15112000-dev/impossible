"""Chuẩn hóa dòng đơn hàng Sales/POS trước khi đối chiếu chứng từ thu tiền."""

from .contracts import OrderLineData, OrderLineRef, ValidationError


def _whole_number(value: float) -> int:
    if type(value) not in (int, float) or not value.is_integer():
        raise ValidationError("Số lượng và tiền VND phải là số nguyên.")
    return int(value)


def build_order_line(
    *,
    line_ref: OrderLineRef,
    order_name: str,
    product_code: str,
    product_name: str,
    ordered_qty: float,
    delivered_qty: float | None,
    returned_qty: float,
    held_qty: float,
    discounted_line_amount: float,
    product_category: str | None = None,
) -> OrderLineData:
    """Nhận tổng dòng bằng VND và số lượng theo cùng đơn vị bán."""
    ordered = _whole_number(ordered_qty)
    delivered = None if delivered_qty is None else _whole_number(delivered_qty)
    returned = _whole_number(returned_qty)
    held = _whole_number(held_qty)
    total = _whole_number(discounted_line_amount)
    if ordered <= 0 or returned < 0 or held < 0 or (delivered is not None and delivered < 0):
        raise ValidationError("Số lượng dòng đơn hàng không hợp lệ.")
    if returned + held > ordered:
        raise ValidationError("Tổng số sản phẩm đã trả và đang xử lý vượt quá số đã mua.")
    if total < 0:
        raise ValidationError("Thành tiền của dòng đơn hàng không được âm.")
    return OrderLineData(
        line_ref=line_ref,
        order_name=order_name,
        product_code=product_code,
        product_name=product_name,
        product_category=product_category,
        ordered_qty=ordered,
        delivered_qty=delivered,
        returned_qty=returned,
        held_qty=held,
        discounted_line_amount=total,
        net_paid_amount=None,
        amount_status="unknown",
    )
