"""Khung chữ ký hàm cho các dịch vụ hoàn tiền (H01).

Các điểm tích hợp chưa triển khai báo ``NotImplementedError``.
Chi tiết chủ sở hữu, quyền đọc/ghi và xử lý lỗi xem tại ``docs/contracts.md``.
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime

from .contracts import (
    EligibilityResult,
    OrderLineData,
    OrderLineRef,
    OrderLookupMatchBy,
    OrderLookupResult,
    OrderSnapshot,
    OrderSource,
    PayoutResult,
    PolicySnapshot,
    RefundCalculation,
    RefundMethod,
    ReservationResult,
    SessionContext,
    PermissionDeniedError,
    TicketSnapshot,
)
from .order_lookup import OrderLookupSession, search_orders


@dataclass(frozen=True, kw_only=True)
class OrderReadSession(SessionContext):
    """Phiên do Odoo tạo, gắn với hàm đọc của chính người đang đăng nhập."""

    reader: Callable[[SessionContext, OrderSource, int], tuple[OrderLineData, ...]] = field(
        repr=False, compare=False
    )
    snapshot_reader: Callable[[SessionContext, OrderSource, int], OrderSnapshot] | None = field(
        default=None, repr=False, compare=False
    )


def read_order_lines(
    session: SessionContext,
    source: OrderSource,
    order_id: int,
) -> tuple[OrderLineData, ...]:
    """Đọc các dòng bán của đơn theo nguồn và mã đơn (Hậu · H05-A).

    Quyền: chỉ đọc. Kiểm tra công ty và quyền trên phiên Odoo trước khi trả dữ liệu.
    """
    if not isinstance(session, OrderReadSession) or not session.is_authenticated:
        raise PermissionDeniedError("Cần phiên Odoo có quyền đọc đơn hàng.")
    return session.reader(session, source, order_id)


def read_order_snapshot(
    session: SessionContext,
    source: OrderSource,
    order_id: int,
) -> OrderSnapshot:
    """Đọc ảnh chụp đơn hàng đầy đủ kèm căn cứ thanh toán (Hậu · H05).

    Quyền: chỉ đọc. Phân biệt tiền chưa rõ (``None``) với ``0`` đồng đã xác minh.
    """
    if (source not in ("sales", "pos") or not isinstance(session, OrderReadSession)
            or not session.is_authenticated or session.snapshot_reader is None):
        raise PermissionDeniedError("Cần phiên Odoo có quyền đọc đơn hàng.")
    return session.snapshot_reader(session, source, order_id)


def lookup_order(
    session: SessionContext,
    query: str,
    matched_by: OrderLookupMatchBy,
) -> tuple[OrderLookupResult, ...]:
    """Tra cứu đơn theo mã đơn, hóa đơn hoặc SĐT (Tân · T02).

    Quyền: chỉ đọc. Che dữ liệu riêng khi chưa xác minh theo D05 và không tự chọn
    nếu có nhiều kết quả khớp. Phiên lấy từ ``refund.order.lookup._lookup_session()``
    trên Odoo, vì phiên tự dựng không có quyền đọc đơn.
    """
    if not isinstance(session, OrderLookupSession):
        raise PermissionDeniedError("Cần phiên Odoo có quyền tra cứu đơn hàng.")
    return search_orders(session.order_reader, session, query, matched_by)


def get_policy(
    session: SessionContext,
    line_ref: OrderLineRef,
    reason_code: str,
    purchased_at: datetime | None = None,
) -> PolicySnapshot:
    """Tra phiên bản chính sách áp dụng tại thời điểm mua (Quỳnh · Q02).

    Quyền: chỉ đọc. Báo thiếu dữ liệu trong kết quả khi không xác định được
    phiên bản lúc mua; không tự dùng chính sách hiện hành thay thế.
    """
    from .policy import lookup

    return lookup(session, line_ref, reason_code, purchased_at)


def check_eligibility(
    ticket: TicketSnapshot,
    order: OrderSnapshot,
    policy: PolicySnapshot,
    evaluated_at: datetime,
) -> EligibilityResult:
    """Kiểm tra điều kiện hoàn tiền bằng Python thuần (Quỳnh · Q03).

    Không truy cập ORM. Tách trạng thái thiếu dữ liệu khỏi không đủ điều kiện.
    """
    from .eligibility import evaluate

    return evaluate(ticket, order, policy, evaluated_at)


def calculate_refund(
    ticket: TicketSnapshot,
    order: OrderSnapshot,
    policy: PolicySnapshot,
    eligibility: EligibilityResult,
) -> RefundCalculation:
    """Tính đề xuất hoàn tiền bằng Python thuần, chỉ đọc và tính (Quỳnh · Q05).

    Tách ``extra_refund`` khỏi trần hoàn hàng. Không tự làm tròn nghìn hoặc
    tự suy ra ``0`` đồng khi thiếu căn cứ thanh toán.
    """
    from .refund_calc import calculate

    return calculate(ticket, order, policy, eligibility)


def reserve_quantity(
    session: SessionContext,
    ticket_id: int,
    expected_version: int,
    line_ref: OrderLineRef,
    quantity: int,
) -> ReservationResult:
    """Giữ số lượng hoàn trên dòng bán gốc theo giao dịch (Tân · T05).

    Quyền: ghi. Khóa dòng bán theo D31, kiểm tra quyền và phiên bản Ticket.
    Khi phiên bản cũ phải báo ``StaleVersionError``.
    """
    raise NotImplementedError("T05 chưa triển khai reserve_quantity.")


def create_payout(
    session: SessionContext,
    ticket_id: int,
    expected_version: int,
    assessment_id: int,
    request_key: str,
    refund_method: RefundMethod,
    extra_refund: int = 0,
) -> PayoutResult:
    """Tạo hoặc tra cứu chứng từ chi mô phỏng theo mã yêu cầu (Tân · T09).

    Quyền: ghi. Chỉ tạo tối đa một chứng từ cho mỗi đề xuất đã duyệt. Khi lần chi
    trước chưa rõ kết quả phải báo ``ReconciliationRequiredError`` hoặc giữ
    trạng thái đối soát, không tạo khoản chi thứ hai.
    """
    raise NotImplementedError("T09 chưa triển khai create_payout.")
