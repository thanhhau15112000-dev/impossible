"""Kiểu dữ liệu và lỗi dùng chung cho dịch vụ hoàn tiền (Python thuần).

Quy ước xuyên suốt:
- Tiền tệ: số nguyên VND (``int``), không dùng ``float`` hoặc ``bool``.
- Thời gian: ``datetime`` có múi giờ UTC (``utcoffset() == 0``).
- Phân biệt chưa biết (``None`` / ``"unknown"``) với ``0`` đồng đã xác minh.
- Phân biệt thiếu dữ liệu (``status="missing_data"``, ``eligible=None``) với
  không đủ điều kiện (``status="ineligible"``, ``eligible=False``).
- Nhận diện dòng đơn hàng bằng ``OrderLineRef(source, order_id, line_id)`` để
  tránh nhầm giữa Sales và POS khi trùng ID số.
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Literal

OrderSource = Literal["sales", "pos"]
OrderLookupMatchBy = Literal["order_code", "invoice", "phone", "product_name"]
InvoiceStatus = Literal["draft", "posted", "cancelled"]
AmountStatus = Literal["known", "unknown", "not_applicable"]
SealStatus = Literal["intact", "broken", "not_applicable", "unknown"]
InspectionState = Literal["not_inspected", "inspected", "fault_not_reproduced"]
RefundHistoryStatus = Literal["refunded", "pending", "reconciling"]
EligibilityStatus = Literal["eligible", "ineligible", "needs_review", "missing_data"]
PayoutStatus = Literal["pending", "reconciling", "succeeded", "failed"]
RefundMethod = Literal["cash", "bank_transfer", "store_credit", "other"]
CriterionImpact = Literal["mandatory", "important", "reference"]
CriterionColor = Literal["green", "yellow", "red", "gray"]


class RefundServiceError(Exception):
    """Lỗi gốc cho các dịch vụ hoàn tiền."""


class PermissionDeniedError(RefundServiceError):
    """Thiếu quyền, sai công ty hoặc sai chủ đơn; không lộ dữ liệu ngoài quyền."""


class NotFoundError(RefundServiceError):
    """Không tìm thấy bản ghi trong phạm vi được phép xem."""


class ValidationError(RefundServiceError):
    """Đầu vào sai quy ước hoặc thiếu dữ kiện bắt buộc khi gọi thao tác."""


class StaleVersionError(RefundServiceError):
    """Phiên bản đầu vào của Ticket đã cũ; cần đọc và tính lại trước khi ghi."""


class ReconciliationRequiredError(RefundServiceError):
    """Lần chi trước chưa rõ kết quả hoặc đang đối soát; không tạo khoản chi thứ hai."""


def _require_vnd_int(field_name: str, value: int | None) -> None:
    if value is None:
        return
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValidationError(f"{field_name} phải là số nguyên VND hoặc None.")


def _require_utc(field_name: str, value: datetime | None) -> None:
    if value is None:
        return
    if value.tzinfo is None or value.utcoffset() != timedelta(0):
        raise ValidationError(f"{field_name} phải là datetime ở múi giờ UTC.")


def _require_amount_status_match(
    status: AmountStatus,
    amount_field: str,
    amount: int | None,
) -> None:
    _require_vnd_int(amount_field, amount)
    if status == "known" and amount is None:
        raise ValidationError(f"{amount_field} không được None khi amount_status='known'.")
    if status != "known" and amount is not None:
        raise ValidationError(
            f"{amount_field} phải là None khi amount_status='{status}'."
        )


@dataclass(frozen=True)
class SessionContext:
    """Thông tin danh tính, công ty và quyền lấy từ phiên Odoo.

    Không chấp nhận giá trị danh tính hoặc công ty do prompt AI tự truyền.
    """

    user_id: int | None
    company_id: int
    is_authenticated: bool
    permissions: frozenset[str] = frozenset()
    policy_reader: Callable[["OrderLineRef", str, datetime | None], "PolicySnapshot"] | None = None


@dataclass(frozen=True)
class OrderLineRef:
    """Khóa nhận diện dòng đơn hàng gốc theo nguồn và ID dòng."""

    source: OrderSource
    order_id: int
    line_id: int


@dataclass(frozen=True)
class OrderLineData:
    """Dữ liệu một dòng đơn hàng phục vụ kiểm tra điều kiện, số lượng và tính tiền."""

    line_ref: OrderLineRef
    order_name: str
    product_code: str
    product_name: str
    ordered_qty: int
    delivered_qty: int | None
    returned_qty: int
    # Đang xử lý. Không thể yêu cầu trả lại cùng số lượng này.
    held_qty: int
    net_paid_amount: int | None
    amount_status: AmountStatus
    product_category: str | None = None
    serial_numbers: tuple[str, ...] = ()
    promo_group_id: str | None = None
    policy_version: str | None = None
    # Tổng cả dòng sau giảm, gồm thuế. Không chứng minh khách đã trả tiền.
    discounted_line_amount: int | None = None

    def __post_init__(self) -> None:
        _require_vnd_int("discounted_line_amount", self.discounted_line_amount)
        _require_amount_status_match(
            self.amount_status,
            "net_paid_amount",
            self.net_paid_amount,
        )


@dataclass(frozen=True)
class PaymentEvidence:
    """Căn cứ thu tiền và phần phân bổ cho từng dòng đơn hàng gốc."""

    source_key: str
    collected_amount: int | None
    amount_status: AmountStatus
    allocated_to_line: int | None
    verified: bool
    line_ref: OrderLineRef | None = None

    def __post_init__(self) -> None:
        _require_amount_status_match(
            self.amount_status,
            "collected_amount",
            self.collected_amount,
        )
        _require_vnd_int("allocated_to_line", self.allocated_to_line)


@dataclass(frozen=True)
class RefundHistoryEntry:
    """Khoản hoàn đã chi hoặc đang giữ/chờ đối soát theo nguồn thu và dòng đơn hàng.

    Tách tiền hoàn hàng (``refund_amount``) khỏi bồi thường thêm (``extra_refund``)
    theo D24. Chỉ ghi các khoản tiêu thụ trần hoàn hoặc đang giữ đối soát.
    """

    reference_key: str
    payment_source_key: str
    line_ref: OrderLineRef
    status: RefundHistoryStatus
    refund_amount: int | None
    amount_status: AmountStatus = "known"
    extra_refund: int | None = None

    def __post_init__(self) -> None:
        _require_amount_status_match(
            self.amount_status,
            "refund_amount",
            self.refund_amount,
        )
        _require_vnd_int("extra_refund", self.extra_refund)


@dataclass(frozen=True)
class OrderSnapshot:
    """Ảnh chụp đơn hàng đầy đủ gồm dòng đơn hàng, thanh toán và lịch sử hoàn.

    Quy ước mốc thời gian (UTC): ``purchased_at`` là mốc mua (dùng cho POS),
    ``received_at`` là mốc giao/nhận hàng (dùng cho Sales). Hai mốc này tách
    riêng khỏi ``TicketSnapshot.requested_at`` và ``evaluated_at``.
    """

    source: OrderSource
    order_id: int
    order_name: str
    company_id: int
    partner_id: int | None
    purchased_at: datetime | None
    received_at: datetime | None
    lines: tuple[OrderLineData, ...]
    payments: tuple[PaymentEvidence, ...] = ()
    total_collected_amount: int | None = None
    collected_status: AmountStatus = "unknown"
    refund_history: tuple[RefundHistoryEntry, ...] = ()
    refund_history_status: AmountStatus = "unknown"
    already_refunded_amount: int | None = None
    pending_refund_amount: int | None = None
    missing_data: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        _require_utc("purchased_at", self.purchased_at)
        _require_utc("received_at", self.received_at)
        _require_amount_status_match(
            self.collected_status,
            "total_collected_amount",
            self.total_collected_amount,
        )
        _require_amount_status_match(
            self.refund_history_status,
            "already_refunded_amount",
            self.already_refunded_amount,
        )
        _require_amount_status_match(
            self.refund_history_status,
            "pending_refund_amount",
            self.pending_refund_amount,
        )
        if self.refund_history_status == "known" and any(
            entry.amount_status == "unknown" for entry in self.refund_history
        ):
            raise ValidationError(
                "refund_history_status không được 'known' khi có dòng lịch sử hoàn chưa rõ số tiền."
            )


@dataclass(frozen=True)
class InvoiceInfo:
    """Một chứng từ kế toán của đơn. Hóa đơn đã hủy và phiếu hoàn tiền vẫn dẫn về đơn gốc."""

    name: str
    status: InvoiceStatus = "posted"
    is_credit_note: bool = False


@dataclass(frozen=True)
class OrderLookupResult:
    """Một kết quả tra cứu đơn theo quyền phiên hiện tại."""

    source: OrderSource
    order_id: int
    order_name: str
    purchased_at: datetime | None
    masked_customer: str | None
    matched_by: OrderLookupMatchBy
    is_masked: bool
    # Hóa đơn và phiếu hoàn tiền của đơn, để người dùng đối chiếu. Trống nếu chưa có.
    invoices: tuple[InvoiceInfo, ...] = ()

    def __post_init__(self) -> None:
        _require_utc("purchased_at", self.purchased_at)


@dataclass(frozen=True)
class InspectionResult:
    """Kết quả kho xác minh thực tế, tách khỏi tình trạng khách khai (D11c, D17)."""

    state: InspectionState
    condition_code: str | None = None
    seal_status: SealStatus = "unknown"
    warranty_seal_status: SealStatus = "unknown"
    misuse_detected: bool | None = None
    inspected_at: datetime | None = None

    def __post_init__(self) -> None:
        _require_utc("inspected_at", self.inspected_at)


@dataclass(frozen=True)
class TicketSnapshot:
    """Ảnh chụp Ticket và phiên bản dữ liệu đầu vào tại thời điểm xét.

    ``requested_at`` (UTC) là thời điểm khách gửi yêu cầu, tách riêng khỏi
    ``evaluated_at`` khi xét duyệt. ``inspection`` là ``None`` khi kho chưa kiểm;
    khi đó ``claimed_condition`` và ``claimed_seal_status`` vẫn được giữ nguyên.
    """

    ticket_id: int
    ticket_name: str
    company_id: int
    partner_id: int | None
    version: int
    line_ref: OrderLineRef
    requested_qty: int
    received_qty: int | None
    eligible_qty: int | None
    reason_code: str
    state: str
    refund_method: RefundMethod | None = None
    serial_number: str | None = None
    customer_confirmed_version: int | None = None
    requested_at: datetime | None = None
    claimed_condition: str | None = None
    claimed_seal_status: SealStatus = "unknown"
    inspection: InspectionResult | None = None
    held_by_ticket: int = 0
    unit_indices: tuple[int, ...] = ()
    wants_exchange: bool = False
    warranty_valid: bool | None = None
    activated: bool | None = None
    logged_out: bool | None = None
    missing_box: bool = False
    missing_accessories: int = 0
    retained_gift_value: int | None = 0
    extra_refund: int = 0
    recent_refunds: int = 0
    promotion: "Promotion | None" = None
    inspection_rule_ids: tuple[int, ...] = ()

    def __post_init__(self) -> None:
        _require_utc("requested_at", self.requested_at)


@dataclass(frozen=True)
class Promotion:
    """Verified group balances before this return, after earlier reservations."""

    group_id: str
    remaining_before_discount: int
    threshold: int
    discount_on_kept_items: int
    recovered: int
    group_paid: int
    group_used: int
    prior_deductions: int
    kept_lines: tuple[OrderLineRef, ...]
    combo: bool = False
    adjustment: int | None = None  # Signed share of the group's D21a adjustment.


@dataclass(frozen=True)
class PolicySnapshot:
    """Phiên bản chính sách áp dụng tại thời điểm mua."""

    policy_id: int
    company_id: int
    policy_code: str
    version: str
    effective_from: datetime
    effective_to: datetime | None
    return_window_days: int | None
    voucher_rule: str | None
    clause_refs: tuple[str, ...] = ()
    missing_data: tuple[str, ...] = ()
    parameters: dict[str, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        _require_utc("effective_from", self.effective_from)
        _require_utc("effective_to", self.effective_to)


@dataclass(frozen=True)
class CriterionResult:
    """Kết quả từng tiêu chí đối chiếu theo D27."""

    code: str
    impact: CriterionImpact
    color: CriterionColor
    passed: bool | None
    reason: str
    clause_ref: str | None = None
    source_ref: str | None = None


@dataclass(frozen=True)
class EligibilityResult:
    """Kết quả kiểm tra điều kiện trả hàng, tách thiếu dữ liệu khỏi từ chối."""

    status: EligibilityStatus
    eligible: bool | None
    policy_version: str | None
    criteria: tuple[CriterionResult, ...] = ()
    missing_data: tuple[str, ...] = ()
    blocked_reason: str | None = None
    route: str = "review"
    ticket_id: int | None = None
    ticket_version: int | None = None
    policy_id: int | None = None
    line_ref: OrderLineRef | None = None


@dataclass(frozen=True)
class RefundCalculation:
    """Kết quả tính đề xuất hoàn tiền, tách bồi thường riêng theo D24.

    Q05 ghi lại Ticket, dòng bán và chính sách cùng phiên bản Ticket và chính sách.
    Giá trị mặc định None cho phép đọc kết quả cũ. Q09 chỉ lập phương án chi
    khi cả năm trường khớp với dữ liệu đang xét.
    """

    amount_status: AmountStatus
    refund_amount: int | None
    extra_refund: int | None = None
    deductions: tuple[tuple[str, int], ...] = ()
    cap_amount: int | None = None
    already_refunded_amount: int | None = None
    policy_version: str | None = None
    basis_refs: tuple[str, ...] = ()
    missing_items: tuple[OrderLineRef, ...] = ()
    missing_data: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()
    blocked_reason: str | None = None
    ticket_id: int | None = None
    ticket_version: int | None = None
    policy_id: int | None = None
    line_ref: OrderLineRef | None = None

    def __post_init__(self) -> None:
        _require_amount_status_match(
            self.amount_status,
            "refund_amount",
            self.refund_amount,
        )
        _require_vnd_int("extra_refund", self.extra_refund)
        _require_vnd_int("cap_amount", self.cap_amount)
        _require_vnd_int("already_refunded_amount", self.already_refunded_amount)
        for label, amount in self.deductions:
            _require_vnd_int(f"deductions[{label}]", amount)


@dataclass(frozen=True)
class ReservationResult:
    """Kết quả giữ số lượng trên dòng đơn hàng gốc theo D31."""

    ticket_id: int
    ticket_version: int
    line_ref: OrderLineRef
    reserved_qty: int
    available_after: int
    accepted: bool
    blocked_reason: str | None = None


@dataclass(frozen=True)
class PayoutResult:
    """Trạng thái chứng từ chi mô phỏng và chống hoàn trùng theo D32.

    Chỉ dùng ``status`` làm nguồn sự thật duy nhất (nhận biết giao dịch cần đối
    soát bằng ``status == "reconciling"``).
    """

    request_key: str
    ticket_id: int
    assessment_id: int
    status: PayoutStatus
    payout_ref: str | None
    refund_amount: int
    extra_refund: int
    simulated: bool = True
    message: str | None = None

    def __post_init__(self) -> None:
        _require_vnd_int("refund_amount", self.refund_amount)
        _require_vnd_int("extra_refund", self.extra_refund)
