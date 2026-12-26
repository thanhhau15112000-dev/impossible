"""Đối chiếu giao dịch trên đơn bán tại quầy, trước khi trừ phiếu hoàn."""

from dataclasses import dataclass

from .contracts import AmountStatus, ValidationError


@dataclass(frozen=True)
class PosPayment:
    payment_id: int
    amount: int
    is_change: bool = False
    is_deferred: bool = False


@dataclass(frozen=True)
class PosCollection:
    collected_status: AmountStatus
    total_collected_amount: int | None


def reconcile_pos_collection(
    *,
    order_total: int,
    amount_paid: int,
    payments: tuple[PosPayment, ...],
    evidence_complete: bool,
) -> PosCollection:
    """amount_paid đã gồm tiền thừa âm. Khoản ghi nợ chưa phải tiền đã thu."""
    unknown = PosCollection("unknown", None)
    if not evidence_complete:
        return unknown
    if any(type(value) is not int for value in (order_total, amount_paid)):
        raise ValidationError("Số tiền POS phải là số nguyên VND.")
    if order_total < 0 or amount_paid < 0 or amount_paid > order_total:
        return unknown
    seen = set()
    total = collected = 0
    for payment in payments:
        if type(payment.amount) is not int:
            raise ValidationError("Số tiền giao dịch phải là số nguyên VND.")
        if (type(payment.payment_id) is not int or payment.payment_id <= 0
                or payment.payment_id in seen):
            return unknown
        seen.add(payment.payment_id)
        if payment.is_change:
            if payment.amount >= 0 or payment.is_deferred:
                return unknown
        elif payment.amount < 0:
            return unknown
        total += payment.amount
        if not payment.is_deferred:
            collected += payment.amount
    if total != amount_paid or collected < 0:
        return unknown
    return PosCollection("known", collected)
