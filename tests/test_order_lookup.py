"""Kiểm thử tra cứu đơn T02 (Python thuần, dữ liệu giả, không cần Odoo)."""

from datetime import UTC, datetime
from typing import Any

import pytest

from refund_agent.services.contracts import (
    InvoiceInfo,
    OrderLookupMatchBy,
    PermissionDeniedError,
    SessionContext,
    ValidationError,
)
from refund_agent.services.order_lookup import (
    MAX_RESULTS,
    OrderLookupSession,
    OrderRecord,
    ProductMatch,
    list_latest_orders,
    list_orders_of_product,
    mask_name,
    normalize_phone,
    search_orders,
    search_products,
)
from refund_agent.services.refund_services import lookup_order

OLDER = datetime(2026, 12, 10, 8, 0, tzinfo=UTC)
NEWER = datetime(2026, 12, 15, 8, 0, tzinfo=UTC)


def _invoices(*names: str) -> tuple[InvoiceInfo, ...]:
    return tuple(InvoiceInfo(name) for name in names)


# Dữ liệu giả: SALES và POS cùng ID 1, cùng SĐT nhưng khác nguồn.
SALES = OrderRecord("sales", 1, "SO001", 1, OLDER, "Nguyễn Văn An", "0901 234 567", _invoices("INV/001"))
POS = OrderRecord("pos", 1, "POS001", 1, NEWER, "Nguyễn Văn An", "+84901234567")
# Đơn POS bán cho khách lẻ, không lưu tên.
NO_NAME = OrderRecord("pos", 2, "POS002", 1, None, None, None)
# Trùng mã, SĐT và hóa đơn với SALES nhưng thuộc công ty 2.
OTHER_COMPANY = OrderRecord("sales", 9, "SO001", 2, NEWER, "Trần Bình", "0901234567", _invoices("INV/001"))


class FakeReader:
    """Giả lập nguồn đơn. Cố ý trả cả đơn khác công ty để kiểm tra lớp lọc."""

    def __init__(self, *orders: OrderRecord) -> None:
        self.orders = orders
        # Ghi lại mỗi lần đọc để kiểm tra đầu vào sai thì không đọc.
        self.calls: list[tuple[int, str, OrderLookupMatchBy, bool]] = []

    def find_orders(
        self, company_id: int, value: str, matched_by: OrderLookupMatchBy, by_tail: bool
    ) -> tuple[OrderRecord, ...]:
        self.calls.append((company_id, value, matched_by, by_tail))

        def match(text: str) -> bool:
            return text.endswith(value) if by_tail else text == value

        if matched_by == "order_code":
            return tuple(o for o in self.orders if match(o.order_name))
        if matched_by == "invoice":
            return tuple(o for o in self.orders if any(match(i.name) for i in o.invoices))
        return tuple(
            o for o in self.orders if o.phone is not None and match(normalize_phone(o.phone))
        )

    def latest_orders(
        self, company_id: int, matched_by: OrderLookupMatchBy | None, limit: int
    ) -> tuple[OrderRecord, ...]:
        return tuple(o for o in self.orders if matched_by != "invoice" or o.invoices)

    def find_products(self, company_id: int, text: str, limit: int) -> tuple[ProductMatch, ...]:
        self.product_text = text
        return (ProductMatch(3, "SP03", "Chuột", 2),)

    def orders_of_product(self, company_id: int, product_id: int) -> tuple[OrderRecord, ...]:
        return self.orders if product_id == 3 else ()


@pytest.fixture
def reader() -> FakeReader:
    return FakeReader(SALES, POS, NO_NAME, OTHER_COMPANY)


# Nhân viên công ty 1 đã đăng nhập.
@pytest.fixture
def staff() -> SessionContext:
    return SessionContext(10, 1, True, frozenset({"refund.read"}))


# Khách chưa đăng nhập.
@pytest.fixture
def guest() -> SessionContext:
    return SessionContext(None, 1, False)


def test_lookup_order_uses_the_reader_of_the_session(
    reader: FakeReader, staff: SessionContext
) -> None:
    """Hàm chung H01 trả đúng như phần tìm của T02, phiên tự dựng thì bị từ chối."""
    session = OrderLookupSession(
        user_id=10, company_id=1, is_authenticated=True, order_reader=reader
    )
    found = lookup_order(session, "0901234567", "phone")

    assert found == search_orders(reader, staff, "0901234567", "phone")
    assert [(r.source, r.order_id) for r in found] == [("pos", 1), ("sales", 1)]
    with pytest.raises(ValidationError):
        lookup_order(session, " ", "order_code")
    with pytest.raises(PermissionDeniedError):
        lookup_order(staff, "SO001", "order_code")


@pytest.mark.parametrize(("code", "source"), [("SO001", "sales"), ("POS001", "pos")])
def test_same_id_keeps_source(
    reader: FakeReader, staff: SessionContext, code: str, source: str
) -> None:
    """Ca 1, 2. Đơn Sales và POS cùng ID 1 vẫn tách đúng nguồn."""
    results = search_orders(reader, staff, code, "order_code")

    assert [(r.source, r.order_id, r.order_name) for r in results] == [(source, 1, code)]


def test_many_matches_return_all_newest_first(reader: FakeReader, staff: SessionContext) -> None:
    """Ca 3. Nhiều đơn khớp thì trả hết, không gộp và không tự chọn."""
    results = search_orders(reader, staff, "0901234567", "phone")

    assert [(r.source, r.order_id) for r in results] == [("pos", 1), ("sales", 1)]


def test_guest_never_sees_private_data(reader: FakeReader, guest: SessionContext) -> None:
    """Ca 4. Khách chưa xác minh tìm được đơn nhưng không thấy tên, SĐT."""
    results = search_orders(reader, guest, "0901234567", "phone")

    assert len(results) == 2
    assert all(r.is_masked and r.masked_customer == "N*** V*** A***" for r in results)
    shown = repr(results)
    assert "Nguyễn" not in shown
    assert "901234567" not in shown
    assert "901 234 567" not in shown


def test_staff_lookup_is_also_masked(reader: FakeReader, staff: SessionContext) -> None:
    """Đề xuất 2. Có quyền nhân viên vẫn che cho tới bước xác minh."""
    (result,) = search_orders(reader, staff, "SO001", "order_code")

    assert result.is_masked
    assert result.masked_customer == "N*** V*** A***"


@pytest.mark.parametrize(
    "phone",
    [
        "0901234567",
        "0901 234 567",
        "0901.234-567",
        "(090) 123 4567",
        "+84901234567",
        "84901234567",
        "0084901234567",
        # Dán từ danh bạ, web: dính ký tự ẩn hoặc gạch ngang dài.
        "\u202a0901234567\u202c",
        "\ufeff0901\u200b234567",
        "0901\u2013234\u2013567",
        "0901\u2011234\u2011567",
    ],
)
def test_phone_formats_are_equivalent(
    reader: FakeReader, staff: SessionContext, phone: str
) -> None:
    """Ca 5. Mọi cách viết cùng một SĐT đều cho cùng kết quả."""
    assert len(search_orders(reader, staff, phone, "phone")) == 2
    assert reader.calls == [(1, "0901234567", "phone", False)]


@pytest.mark.parametrize(
    ("query", "matched_by"),
    [("SO001", "order_code"), ("INV/001", "invoice"), ("0901234567", "phone")],
)
def test_other_company_is_hidden(
    reader: FakeReader, staff: SessionContext, query: str, matched_by: OrderLookupMatchBy
) -> None:
    """Ca 6. Đơn công ty khác không lọt ra dù nguồn dữ liệu trả nhầm."""
    results = search_orders(reader, staff, query, matched_by)

    assert results
    assert all(r.order_id != 9 for r in results)


def test_invoice_finds_original_order(reader: FakeReader, staff: SessionContext) -> None:
    """Ca 7. Mã hóa đơn dẫn về đúng đơn gốc."""
    (result,) = search_orders(reader, staff, "  INV/001 ", "invoice")

    assert (result.source, result.order_name) == ("sales", "SO001")
    assert result.matched_by == "invoice"
    assert tuple(i.name for i in result.invoices) == ("INV/001",)


@pytest.mark.parametrize(
    "query",
    [r"INV\2026\00001", "INV-2026-00001", r"2026\00001", "\u200bINV/2026/00001"],
)
def test_invoice_slash_can_be_typed_differently(staff: SessionContext, query: str) -> None:
    """Gõ "\\" hoặc "-" thay cho "/" vẫn ra đúng hóa đơn, mã khớp đứng đầu."""
    order = OrderRecord(
        "sales", 7, "SO007", 1, OLDER, None, None, _invoices("INV/2026/00009", "INV/2026/00001")
    )
    (result,) = search_orders(FakeReader(order), staff, query, "invoice")

    assert tuple(i.name for i in result.invoices) == ("INV/2026/00001", "INV/2026/00009")


def test_invoice_code_with_real_dash_is_kept(staff: SessionContext) -> None:
    """Mã hóa đơn vốn có dấu gạch ngang thì khớp đúng như đã gõ trước."""
    dashed = OrderRecord("sales", 7, "SO007", 1, OLDER, None, None, _invoices("HD-2026-01"))
    slashed = OrderRecord("sales", 8, "SO008", 1, NEWER, None, None, _invoices("HD/2026/01"))
    results = search_orders(FakeReader(dashed, slashed), staff, "HD-2026-01", "invoice")

    assert [r.order_name for r in results] == ["SO007"]


def test_unknown_invoice_with_backslash_finds_nothing(
    reader: FakeReader, staff: SessionContext
) -> None:
    """Mã không tồn tại thì đổi dấu cũng không ra đơn nào."""
    assert search_orders(reader, staff, r"INV\2026\111111", "invoice") == ()


def test_matched_invoice_is_listed_first(staff: SessionContext) -> None:
    """Đơn có nhiều hóa đơn thì hóa đơn khớp đứng đầu, đơn không có thì để trống."""
    order = OrderRecord("sales", 6, "SO006", 1, OLDER, None, None, _invoices("INV/011", "RINV/022", "INV/022"))
    reader = FakeReader(order, NO_NAME)

    (by_tail,) = search_orders(reader, staff, "inv/022".upper(), "invoice")
    assert tuple(i.name for i in by_tail.invoices) == ("INV/022", "RINV/022", "INV/011")
    (by_code,) = search_orders(reader, staff, "SO006", "order_code")
    assert tuple(i.name for i in by_code.invoices) == ("INV/011", "RINV/022", "INV/022")
    (empty,) = search_orders(reader, staff, "POS002", "order_code")
    assert tuple(i.name for i in empty.invoices) == ()


@pytest.mark.parametrize(
    ("query", "matched_by"),
    [
        ("", "order_code"),
        ("   ", "invoice"),
        ("", "phone"),
        ("09012abc67", "phone"),
        ("567", "phone"),
        ("090123456", "phone"),
        ("+844567", "phone"),
        ("090123456789", "phone"),
        ("1901234567", "phone"),
        ("٠٩٠١٢٣٤٥٦٧", "phone"),
        # Gõ mã đơn, mã hóa đơn nhầm vào ô SĐT.
        ("SO001", "phone"),
        ("INV/2026/00001", "phone"),
        ("%%%%", "phone"),
        ("' OR 1=1 --", "phone"),
        ("1" * 10000, "phone"),
        ("SO001", "email"),
    ],
)
def test_invalid_input_stops_before_reading(
    reader: FakeReader, staff: SessionContext, query: str, matched_by: Any
) -> None:
    """Ca 8. Đầu vào sai thì báo lỗi và không đọc dữ liệu."""
    with pytest.raises(ValidationError):
        search_orders(reader, staff, query, matched_by)
    assert reader.calls == []


def test_no_match_returns_empty(reader: FakeReader, staff: SessionContext) -> None:
    """Ca 9. Không có đơn khớp thì trả danh sách rỗng."""
    assert search_orders(reader, staff, "SO999", "order_code") == ()


def test_order_without_customer_name(reader: FakeReader, staff: SessionContext) -> None:
    """Ca 10. Đơn không có tên khách, không có ngày mua vẫn tra được."""
    (result,) = search_orders(reader, staff, "POS002", "order_code")

    assert result.masked_customer is None
    assert result.purchased_at is None


def test_order_without_date_is_listed_last(staff: SessionContext) -> None:
    """Đơn thiếu ngày mua đứng cuối danh sách."""
    undated = OrderRecord("sales", 3, "SO003", 1, None, None, "0901234567")
    results = search_orders(FakeReader(undated, SALES, POS), staff, "0901234567", "phone")

    assert [r.order_name for r in results] == ["POS001", "SO001", "SO003"]


@pytest.mark.parametrize(
    ("query", "matched_by", "names"),
    [
        ("001", "order_code", ["POS001", "SO001"]),
        ("/001", "invoice", ["SO001"]),
        ("4567", "phone", ["POS001", "SO001"]),
        ("4 567", "phone", ["POS001", "SO001"]),
        # Số ở giữa SĐT thì không tính.
        ("0123", "phone", []),
    ],
)
def test_tail_finds_all_matches(
    reader: FakeReader,
    staff: SessionContext,
    query: str,
    matched_by: OrderLookupMatchBy,
    names: list[str],
) -> None:
    """Góp ý của thầy: gõ các số cuối thì hiện mọi đơn khớp, vẫn che tên."""
    results = search_orders(reader, staff, query, matched_by)

    assert [r.order_name for r in results] == names
    assert all(r.is_masked and r.order_id != 9 for r in results)


def test_tail_84_is_not_country_code(staff: SessionContext) -> None:
    """Bốn số cuối bắt đầu bằng 84 không bị hiểu là mã quốc gia."""
    order = OrderRecord("sales", 4, "SO004", 1, OLDER, "An", "0901238412")

    assert len(search_orders(FakeReader(order), staff, "8412", "phone")) == 1


def test_full_code_ignores_longer_code(staff: SessionContext) -> None:
    """Gõ đủ mã thì chỉ ra đúng mã đó, không ra mã dài hơn có cùng phần cuối."""
    invoice = OrderRecord("sales", 1, "SO001", 1, OLDER, None, None, _invoices("INV/001"))
    refund = OrderRecord("sales", 2, "SO002", 1, NEWER, None, None, _invoices("RINV/001"))
    results = search_orders(FakeReader(invoice, refund), staff, "INV/001", "invoice")

    assert [r.order_name for r in results] == ["SO001"]


@pytest.mark.parametrize(
    ("query", "name"), [("SO 001", "SO001"), ("PO S001", "POS001"), ("O 001", "SO001")]
)
def test_spaces_inside_code_are_ignored(
    reader: FakeReader, staff: SessionContext, query: str, name: str
) -> None:
    """Lỡ gõ dấu cách giữa mã vẫn ra đúng đơn."""
    assert [r.order_name for r in search_orders(reader, staff, query, "order_code")] == [name]


def test_code_containing_space_still_works(staff: SessionContext) -> None:
    """Mã vốn có dấu cách thì tìm đúng như đã gõ trước."""
    order = OrderRecord("pos", 5, "Order 0005", 1, OLDER, None, None)

    assert len(search_orders(FakeReader(order), staff, "Order 0005", "order_code")) == 1


def test_short_code_tail_is_rejected(reader: FakeReader, staff: SessionContext) -> None:
    """Phần cuối của mã ngắn hơn 3 ký tự thì báo lỗi."""
    with pytest.raises(ValidationError, match="ít nhất 3"):
        search_orders(reader, staff, "01", "order_code")
    # Dấu cách không được tính vào số ký tự tối thiểu.
    with pytest.raises(ValidationError, match="ít nhất 3"):
        search_orders(reader, staff, "0 1", "order_code")


def test_guest_cannot_search_by_tail(reader: FakeReader, guest: SessionContext) -> None:
    """Khách chưa đăng nhập phải nhập đủ, không dò được bằng số cuối."""
    assert search_orders(reader, guest, "001", "order_code") == ()
    assert search_orders(reader, guest, "/001", "invoice") == ()
    with pytest.raises(ValidationError, match="đăng nhập"):
        search_orders(reader, guest, "4567", "phone")
    assert all(not by_tail for *_, by_tail in reader.calls)


def test_latest_orders_are_masked_and_newest_first(
    reader: FakeReader, staff: SessionContext
) -> None:
    """Chưa gõ gì thì có sẵn đơn mới nhất, che tên, không có đơn công ty khác."""
    results = list_latest_orders(reader, staff)

    assert [r.order_name for r in results] == ["POS001", "SO001", "POS002"]
    assert results[0].masked_customer == "N*** V*** A***"
    assert all(r.is_masked and r.matched_by is None and r.order_id != 9 for r in results)
    assert [r.order_name for r in list_latest_orders(reader, staff, limit=1)] == ["POS001"]
    assert [r.order_name for r in list_latest_orders(reader, staff, "invoice")] == ["SO001"]


def test_orders_of_product(reader: FakeReader, staff: SessionContext) -> None:
    """Bấm Xem đơn ở một sản phẩm thì ra các đơn có sản phẩm đó, vẫn che tên."""
    assert search_products(reader, staff, "  chuột\u200b   không ")[0].order_count == 2
    assert reader.product_text == "chuột không"
    results = list_orders_of_product(reader, staff, 3)
    assert [r.order_name for r in results] == ["POS001", "SO001", "POS002"]
    assert list_orders_of_product(reader, staff, 4) == ()


def test_guest_cannot_browse(reader: FakeReader, guest: SessionContext) -> None:
    """Khách chưa đăng nhập không được xem lướt danh sách đơn và sản phẩm."""
    with pytest.raises(PermissionDeniedError):
        list_latest_orders(reader, guest)
    with pytest.raises(PermissionDeniedError):
        search_products(reader, guest, "chuột")
    with pytest.raises(PermissionDeniedError):
        list_orders_of_product(reader, guest, 3)


def test_results_are_limited_to_newest(staff: SessionContext) -> None:
    """Quá nhiều đơn khớp thì chỉ trả các đơn mới nhất."""
    old = [OrderRecord("sales", i, f"A{i}001", 1, OLDER, None, None) for i in range(MAX_RESULTS)]
    new = OrderRecord("sales", 999, "B001", 1, NEWER, None, None)
    results = search_orders(FakeReader(*old, new), staff, "001", "order_code")

    assert len(results) == MAX_RESULTS
    assert results[0].order_id == 999


@pytest.mark.parametrize(
    ("name", "masked"),
    [("An", "A***"), ("  Trần   Bình ", "T*** B***"), ("", None), ("  ", None), (None, None)],
)
def test_mask_name(name: str | None, masked: str | None) -> None:
    """Chỉ giữ chữ cái đầu mỗi từ, tên trống thì trả None."""
    assert mask_name(name) == masked
