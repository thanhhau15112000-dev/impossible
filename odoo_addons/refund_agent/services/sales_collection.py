"""Đối chiếu tiền thu Sales với các phiếu thu đã xác nhận bằng VND."""

from dataclasses import dataclass

from .contracts import AmountStatus, ValidationError


@dataclass(frozen=True)
class SalesCollection:
    collected_status: AmountStatus
    total_collected_amount: int | None


def reconcile_sales_collection(
    *,
    invoice_total: int,
    outstanding: int,
    receipts: tuple[tuple[int, int], ...],
    evidence_complete: bool,
) -> SalesCollection:
    """Mỗi cặp gồm ID phiếu thu và số tiền đã phân bổ cho đơn.

    Chỉ nhận hóa đơn bán đã ghi sổ. Loại phiếu chi hoàn trước khi gọi.
    Khi thiếu chứng từ hoặc chưa rõ giao dịch, đặt evidence_complete=False.
    """
    unknown = SalesCollection("unknown", None)
    if not evidence_complete:
        return unknown
    for amount in (invoice_total, outstanding):
        if type(amount) is not int or amount < 0:
            raise ValidationError("Tiền hóa đơn và số còn phải thu phải là số nguyên VND không âm.")
    if invoice_total == 0 or outstanding > invoice_total:
        return unknown

    seen = set()
    collected = 0
    for payment_id, amount in receipts:
        if type(payment_id) is not int or payment_id <= 0 or payment_id in seen:
            return unknown
        if type(amount) is not int or amount <= 0:
            raise ValidationError("Số tiền thu phải là số nguyên VND dương.")
        seen.add(payment_id)
        collected += amount
    if collected != invoice_total - outstanding:
        return unknown
    return SalesCollection("known", collected)
