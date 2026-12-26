"""Xử lý tra cứu đơn theo mã đơn, hóa đơn hoặc SĐT (T02, Python thuần).

Module này không biết dữ liệu đến từ đâu. Nơi gọi truyền vào một ``OrderReader``,
là bản đọc Odoo khi chạy thật hoặc dữ liệu giả khi kiểm thử.
"""

import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Protocol, get_args

from .contracts import (
    InvoiceInfo,
    OrderLookupMatchBy,
    OrderLookupResult,
    OrderSource,
    PermissionDeniedError,
    SessionContext,
    ValidationError,
)

# Ký tự không nhìn thấy, hay dính theo khi dán từ danh bạ, web hoặc tin nhắn.
_INVISIBLE = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060-\u2069\ufeff]")
# Ký tự người dùng hay gõ xen giữa SĐT: dấu cách, chấm, ngoặc và các loại gạch ngang.
_PHONE_SEPARATORS = re.compile(r"[\s.\-()\u2010-\u2015\u2212]")
# Ký tự hay bị gõ thay cho dấu "/" trong mã hóa đơn.
_SLASH_LOOKALIKES = re.compile(r"[\\-]")
# Mã quốc gia Việt Nam ở đầu số: +84, 0084 hoặc 84.
_COUNTRY_CODE = re.compile(r"^(?:\+84|0084|84)")
# SĐT hợp lệ: số 0, theo sau là 9 hoặc 10 chữ số.
_LOCAL_PHONE = re.compile(r"0[0-9]{9,10}")
# Phần cuối SĐT: từ 4 đến 8 chữ số.
_PHONE_TAIL = re.compile(r"[0-9]{4,8}")
# Mã đơn, mã hóa đơn: phần cuối cần ít nhất 3 ký tự để không ra quá nhiều đơn.
MIN_CODE_TAIL = 3
# Số đơn tối đa trả về trong một lần tìm.
MAX_RESULTS = 50
# Số đơn ở mục Gần đây.
RECENT_RESULTS = 5


@dataclass(frozen=True)
class OrderRecord:
    """Thông tin đầu đơn đọc từ nguồn, chưa che. Không trả thẳng ra giao diện."""

    source: OrderSource
    order_id: int
    order_name: str
    company_id: int
    purchased_at: datetime | None
    # repr=False: không in tên và SĐT thật ra log.
    customer_name: str | None = field(repr=False)
    phone: str | None = field(repr=False)
    invoices: tuple[InvoiceInfo, ...] = ()


@dataclass(frozen=True)
class ProductMatch:
    """Một sản phẩm đã từng bán, kèm số đơn có sản phẩm đó."""

    product_id: int
    code: str
    name: str
    order_count: int


class OrderReader(Protocol):
    """Nguồn đọc đơn.

    Khi tìm theo SĐT, ``value`` là số đầy đủ dạng ``0xxxxxxxxx``, hoặc chỉ các số
    cuối nếu ``by_tail`` bật.
    """

    def find_orders(
        self, company_id: int, value: str, matched_by: OrderLookupMatchBy, by_tail: bool
    ) -> tuple[OrderRecord, ...]:
        """Trả mọi đơn Sales và POS trong công ty khớp y nguyên, hoặc khớp phần cuối."""
        ...

    def latest_orders(
        self, company_id: int, matched_by: OrderLookupMatchBy | None, limit: int
    ) -> tuple[OrderRecord, ...]:
        """Trả ít nhất ``limit`` đơn mới nhất nếu có. Chỉ lấy đơn tìm được theo ``matched_by``."""
        ...

    def find_products(self, company_id: int, text: str, limit: int) -> tuple[ProductMatch, ...]:
        """Trả sản phẩm đã bán có tên hoặc mã chứa ``text``, trống thì trả tất cả."""
        ...

    def orders_of_product(self, company_id: int, product_id: int) -> tuple[OrderRecord, ...]:
        """Trả mọi đơn đã bán có sản phẩm này."""
        ...


@dataclass(frozen=True, kw_only=True)
class OrderLookupSession(SessionContext):
    """Phiên do Odoo tạo, kèm nguồn đọc đơn của chính người đang thao tác."""

    order_reader: OrderReader = field(repr=False, compare=False)


def normalize_phone(phone: str) -> str:
    """Đưa SĐT Việt Nam về dạng bắt đầu bằng 0, gồm 10 hoặc 11 chữ số."""
    # Bỏ ký tự ngăn cách, rồi đổi +84/0084/84 thành 0.
    compact = _PHONE_SEPARATORS.sub("", _INVISIBLE.sub("", phone))
    local = _COUNTRY_CODE.sub("0", compact)
    if not _LOCAL_PHONE.fullmatch(local):
        raise ValidationError("Số điện thoại không hợp lệ. Hãy nhập ít nhất 4 số cuối hoặc đủ số.")
    return local


def mask_name(name: str | None) -> str | None:
    """Chỉ giữ chữ cái đầu của mỗi từ, ví dụ ``Trần Bình`` thành ``T*** B***``."""
    # Tên trống hoặc chỉ có dấu cách thì trả None.
    words = (name or "").split()
    return " ".join(f"{word[0]}***" for word in words) or None


def search_orders(
    reader: OrderReader,
    session: SessionContext,
    query: str,
    matched_by: OrderLookupMatchBy,
    limit: int = MAX_RESULTS,
) -> tuple[OrderLookupResult, ...]:
    """Tìm đơn trong công ty của phiên, đơn mới nhất đứng trước.

    Nhập đầy đủ hoặc chỉ phần cuối của mã, SĐT. Phần cuối chỉ dành cho người đã
    đăng nhập, để người lạ không dò được đơn của người khác.
    Trả các đơn khớp (tối đa ``limit``) để người dùng chọn, không khớp thì trả rỗng.
    Tên khách luôn được che vì tra cứu diễn ra trước bước xác minh (D05).
    """
    # Bước 1: kiểm tra đầu vào, sai thì dừng trước khi đọc dữ liệu.
    if matched_by not in get_args(OrderLookupMatchBy):
        raise ValidationError("Kiểu tra cứu không được hỗ trợ.")
    value = _INVISIBLE.sub("", query).strip()
    if not value:
        raise ValidationError("Cần nhập mã đơn, mã hóa đơn hoặc số điện thoại.")

    # Bước 2: đọc đơn theo cách nhập đầy đủ hoặc phần cuối.
    if matched_by == "phone":
        orders = _find_by_phone(reader, session, value)
    else:
        orders = _find_by_code(reader, session, value, matched_by)
    # Bước 3: lọc công ty, sắp xếp và che dữ liệu.
    return _to_results(orders, session, limit, matched_by, value)


def list_latest_orders(
    reader: OrderReader,
    session: SessionContext,
    matched_by: OrderLookupMatchBy | None = None,
    limit: int = RECENT_RESULTS,
) -> tuple[OrderLookupResult, ...]:
    """Các đơn mới nhất, để hiện sẵn khi nhân viên chưa gõ gì.

    Có ``matched_by`` thì chỉ lấy đơn tìm được theo kiểu đó, ví dụ ``invoice`` chỉ
    lấy đơn đã có hóa đơn.
    """
    _require_login(session)
    orders = reader.latest_orders(session.company_id, matched_by, limit)
    return _to_results(orders, session, limit)


def search_products(
    reader: OrderReader, session: SessionContext, text: str, limit: int = MAX_RESULTS
) -> tuple[ProductMatch, ...]:
    """Tìm sản phẩm đã từng bán theo một phần tên hoặc mã."""
    _require_login(session)
    cleaned = " ".join(_INVISIBLE.sub("", text).split())
    return reader.find_products(session.company_id, cleaned, limit)


def list_orders_of_product(
    reader: OrderReader, session: SessionContext, product_id: int, limit: int = MAX_RESULTS
) -> tuple[OrderLookupResult, ...]:
    """Các đơn có một sản phẩm, đơn mới nhất đứng trước."""
    _require_login(session)
    return _to_results(reader.orders_of_product(session.company_id, product_id), session, limit)


def _require_login(session: SessionContext) -> None:
    """Danh sách có sẵn chỉ dành cho người đã đăng nhập, người lạ không được xem lướt."""
    if not session.is_authenticated:
        raise PermissionDeniedError("Cần đăng nhập để xem danh sách đơn.")


def _to_results(
    orders: Iterable[OrderRecord],
    session: SessionContext,
    limit: int,
    matched_by: OrderLookupMatchBy | None = None,
    value: str = "",
) -> tuple[OrderLookupResult, ...]:
    """Chỉ giữ đơn của công ty trong phiên, mới nhất trước, che tên và không kèm SĐT."""
    # Lọc lại công ty phòng khi nguồn trả nhầm.
    own = sorted((o for o in orders if o.company_id == session.company_id), key=_newest_first)
    return tuple(
        OrderLookupResult(
            source=order.source,
            order_id=order.order_id,
            order_name=order.order_name,
            purchased_at=order.purchased_at,
            masked_customer=mask_name(order.customer_name),
            matched_by=matched_by,
            is_masked=True,
            invoices=_matched_invoices_first(order.invoices, value, matched_by),
        )
        for order in own[:limit]
    )


def _matched_invoices_first(
    invoices: tuple[InvoiceInfo, ...], value: str, matched_by: OrderLookupMatchBy | None
) -> tuple[InvoiceInfo, ...]:
    """Đơn có nhiều hóa đơn thì đưa hóa đơn khớp nội dung tìm lên đầu."""
    if matched_by != "invoice":
        return invoices
    forms = tuple(form.casefold() for form in _code_forms(value, matched_by))
    # Khớp y nguyên đứng trước, rồi đến khớp phần cuối, rồi các mã còn lại.
    def rank(invoice: InvoiceInfo) -> tuple[bool, bool]:
        name = invoice.name.casefold()
        return (name not in forms, not name.endswith(forms))

    return tuple(sorted(invoices, key=rank))


def _code_forms(value: str, matched_by: OrderLookupMatchBy) -> list[str]:
    """Các cách hiểu mã vừa gõ, đúng như đã gõ đứng trước."""
    # Bản bỏ dấu cách: "SO 011" thành "SO011". Không bỏ ngay vì mã trên hóa đơn
    # POS có thể chứa dấu cách.
    compact = "".join(value.split())
    forms = [value, compact]
    if matched_by == "invoice":
        # "INV\2026\00001" hoặc "INV-2026-00001" thành "INV/2026/00001".
        forms.append(_SLASH_LOOKALIKES.sub("/", compact))
    # Bỏ bản trùng, giữ thứ tự.
    return list(dict.fromkeys(forms))


def _find_by_phone(
    reader: OrderReader, session: SessionContext, value: str
) -> list[OrderRecord]:
    """Số ngắn là phần cuối SĐT, còn lại phải là SĐT đầy đủ."""
    tail = _PHONE_SEPARATORS.sub("", value)
    if _PHONE_TAIL.fullmatch(tail):
        if not session.is_authenticated:
            raise ValidationError("Cần đăng nhập để tìm bằng các số cuối. Hãy nhập đủ số điện thoại.")
        return list(reader.find_orders(session.company_id, tail, "phone", True))
    return list(reader.find_orders(session.company_id, normalize_phone(value), "phone", False))


def _find_by_code(
    reader: OrderReader, session: SessionContext, value: str, matched_by: OrderLookupMatchBy
) -> list[OrderRecord]:
    """Tìm mã y nguyên trước, không có mới tìm theo phần cuối.

    Nhờ vậy gõ đủ ``INV/2026/00001`` không dính thêm ``RINV/2026/00001``.
    """
    forms = _code_forms(value, matched_by)
    for text in forms:
        if exact := reader.find_orders(session.company_id, text, matched_by, False):
            return list(exact)
    if not session.is_authenticated:
        return []
    # Dấu cách không tính vào số ký tự tối thiểu.
    if len("".join(value.split())) < MIN_CODE_TAIL:
        raise ValidationError(f"Cần nhập ít nhất {MIN_CODE_TAIL} ký tự cuối của mã.")
    for text in forms:
        if found := reader.find_orders(session.company_id, text, matched_by, True):
            return list(found)
    return []


def _newest_first(order: OrderRecord) -> tuple[bool, float, str, int]:
    """Đơn thiếu ngày mua đứng cuối. Nguồn và ID giữ thứ tự ổn định khi trùng ngày."""
    if order.purchased_at is None:
        return (True, 0.0, order.source, order.order_id)
    # Dấu trừ để ngày lớn hơn (mới hơn) đứng trước.
    return (False, -order.purchased_at.timestamp(), order.source, order.order_id)
