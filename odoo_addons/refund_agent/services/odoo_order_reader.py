"""Đọc đầu đơn Sales và POS từ Odoo cho phần tra cứu (T02).

Lớp này thực hiện ``OrderReader``. ``env`` là môi trường Odoo của người đang thao
tác, nên quyền và record rule của họ được giữ nguyên. Không dùng ``sudo()``.
"""

import re
from datetime import UTC, datetime
from typing import Any

from .contracts import (
    InvoiceInfo,
    InvoiceStatus,
    OrderLookupMatchBy,
    OrderSource,
    PermissionDeniedError,
)
from .order_lookup import OrderRecord, ProductMatch

# Tên trường dùng để tìm theo từng kiểu, tách riêng cho Sales và POS.
_SALES_FIELDS: dict[str, tuple[str, ...]] = {
    "order_code": ("name",),
    "invoice": ("invoice_ids.name",),
}
_POS_FIELDS: dict[str, tuple[str, ...]] = {
    # POS có hai mã: mã đơn nội bộ và mã in trên hóa đơn bán lẻ.
    "order_code": ("name", "pos_reference"),
    "invoice": ("account_move.name",),
}


_ORDER_MODELS: dict[OrderSource, str] = {"sales": "sale.order", "pos": "pos.order"}

# Dòng bán thật: bỏ dòng ghi chú, tiền đặt cọc và dòng trả hàng.
_SALES_LINE: list[Any] = [
    ("display_type", "=", False),
    ("is_downpayment", "=", False),
    ("product_id", "!=", False),
    ("product_uom_qty", ">", 0),
]
_POS_LINE: list[Any] = [("qty", ">", 0)]


class OdooOrderReader:
    """Nguồn đơn thật, truyền vào ``search_orders``."""

    def __init__(self, env: Any) -> None:
        self._env = env

    def sources(self) -> tuple[OrderSource, ...]:
        """Các nguồn người này được xem. Chỉ có quyền POS thì vẫn tìm được đơn POS."""
        return tuple(
            source for source, model in _ORDER_MODELS.items()
            if self._env[model].has_access("read")
        )

    def _require_sources(self) -> tuple[OrderSource, ...]:
        """Không xem được nguồn nào thì báo thiếu quyền, không trả danh sách rỗng."""
        if sources := self.sources():
            return sources
        raise PermissionDeniedError("Bạn chưa có quyền xem đơn Sales hoặc POS.")

    def find_orders(
        self, company_id: int, value: str, matched_by: OrderLookupMatchBy, by_tail: bool
    ) -> tuple[OrderRecord, ...]:
        """Tìm đơn đã bán ở cả hai nguồn, chỉ trong công ty được truyền vào."""
        sales, pos = self._search_sold(
            company_id,
            _match_domain(value, matched_by, _SALES_FIELDS, by_tail),
            _match_domain(value, matched_by, _POS_FIELDS, by_tail),
        )
        if matched_by == "phone" and by_tail:
            # Odoo tìm số nằm ở bất kỳ đâu trong SĐT, nên giữ lại đơn có số ở cuối.
            sales = sales.filtered(lambda order: _phone_ends_with(order, value))
            pos = pos.filtered(lambda order: _phone_ends_with(order, value))
        return _to_records(sales, pos)

    def latest_orders(
        self, company_id: int, matched_by: OrderLookupMatchBy | None, limit: int
    ) -> tuple[OrderRecord, ...]:
        """Lấy ``limit`` đơn mới nhất của mỗi nguồn, nơi gọi sẽ gộp và cắt bớt."""
        sales_domain: list[Any] = []
        pos_domain: list[Any] = []
        if matched_by == "invoice":
            # Hóa đơn nháp chưa có mã nên không tính.
            sales_domain = [("invoice_ids", "any", [("state", "=", "posted")])]
            pos_domain = [("account_move.state", "=", "posted")]
        elif matched_by == "phone":
            sales_domain = pos_domain = [("partner_id.phone", "!=", False)]
        return _to_records(*self._search_sold(company_id, sales_domain, pos_domain, limit))

    def find_products(self, company_id: int, text: str, limit: int) -> tuple[ProductMatch, ...]:
        """Gộp sản phẩm từ dòng bán Sales và POS, xếp theo tên."""
        name_domain: list[Any] = []
        if text:
            pattern = _escape_like(text)
            name_domain = [
                "|",
                ("product_id.name", "ilike", pattern),
                ("product_id.default_code", "ilike", pattern),
            ]
        counts: dict[Any, int] = {}
        allowed = self._require_sources()
        for source, model, domain in (
            ("sales", "sale.order.line", [
                ("order_id.company_id", "=", company_id),
                ("order_id.state", "=", "sale"),
                *_SALES_LINE,
            ]),
            ("pos", "pos.order.line", [
                ("order_id.company_id", "=", company_id),
                ("order_id.state", "in", ("paid", "done")),
                ("order_id.is_refund", "=", False),
                *_POS_LINE,
            ]),
        ):
            if source not in allowed:
                continue
            groups = self._env[model]._read_group(
                [*domain, *name_domain], ["product_id"], ["order_id:count_distinct"]
            )
            for product, count in groups:
                counts[product] = counts.get(product, 0) + count
        matches = [
            ProductMatch(product.id, product.default_code or "", product.name, count)
            for product, count in counts.items()
        ]
        matches.sort(key=lambda match: (match.name.casefold(), match.product_id))
        return tuple(matches[:limit])

    def orders_of_product(self, company_id: int, product_id: int) -> tuple[OrderRecord, ...]:
        """Tìm đơn có dòng bán của sản phẩm này."""
        product = ("product_id", "=", product_id)
        return _to_records(*self._search_sold(
            company_id,
            [("order_line", "any", [product, *_SALES_LINE])],
            [("lines", "any", [product, *_POS_LINE])],
        ))

    def _search_sold(
        self,
        company_id: int,
        sales_domain: list[Any],
        pos_domain: list[Any],
        limit: int | None = None,
    ) -> tuple[Any, Any]:
        """Tìm trong các đơn đã bán của một công ty, mới nhất trước.

        Nguồn không có quyền xem thì để rỗng.
        """
        sources = self._require_sources()
        sales, pos = self._env["sale.order"], self._env["pos.order"]
        if "sales" in sources:
            # Chỉ lấy đơn đã xác nhận, bỏ báo giá và đơn hủy.
            sales = sales.search(
                [("company_id", "=", company_id), ("state", "=", "sale"), *sales_domain],
                order="date_order desc, id desc",
                limit=limit,
            )
        if "pos" in sources:
            # Bỏ đơn nháp, đơn hủy và phiếu trả hàng.
            pos = pos.search(
                [
                    ("company_id", "=", company_id),
                    ("state", "in", ("paid", "done")),
                    ("is_refund", "=", False),
                    *pos_domain,
                ],
                order="date_order desc, id desc",
                limit=limit,
            )
        return sales, pos


def _escape_like(text: str) -> str:
    """Thêm dấu gạch chéo ngược để "%" và "_" được hiểu là chữ thường."""
    return re.sub(r"([\\%_])", r"\\\1", text)


def _match_domain(
    value: str,
    matched_by: OrderLookupMatchBy,
    fields: dict[str, tuple[str, ...]],
    by_tail: bool,
) -> list[Any]:
    """Tạo điều kiện tìm khớp y nguyên hoặc khớp phần cuối theo domain của Odoo."""
    if matched_by == "phone":
        if by_tail:
            # Có "%" ở đầu để Odoo không hiểu "00" (như 0002) là đầu số quốc tế.
            return [("partner_id.phone_mobile_search", "like", f"%{value}")]
        # Khách có thể được lưu dạng 0..., 84... hoặc +84..., nên tìm cả ba.
        local = value.removeprefix("0")
        return [("partner_id.phone_mobile_search", "in", [value, f"84{local}", f"+84{local}"])]
    names = fields[matched_by]
    if by_tail:
        pattern = "%" + _escape_like(value)
        if matched_by == "invoice":
            # Bỏ phiếu hoàn (RINV) vì số cuối của nó hay trùng với hóa đơn bán.
            move = names[0].removesuffix(".name")
            return [(move, "any", [("name", "=ilike", pattern), ("move_type", "=", "out_invoice")])]
        return ["|"] * (len(names) - 1) + [(name, "=ilike", pattern) for name in names]
    # Nhiều trường thì nối bằng HOẶC.
    return ["|"] * (len(names) - 1) + [(name, "=", value) for name in names]


def _phone_ends_with(order: Any, tail: str) -> bool:
    """So phần cuối SĐT của khách, chỉ tính chữ số."""
    return re.sub(r"[^0-9]", "", order.partner_id.phone or "").endswith(tail)


def _to_records(sales: Any, pos: Any) -> tuple[OrderRecord, ...]:
    """Gộp đơn hai nguồn, giữ đúng nguồn của từng đơn."""
    return tuple(
        [_to_record(order, "sales") for order in sales]
        + [_to_record(order, "pos") for order in pos]
    )


def _to_invoice(move: Any) -> InvoiceInfo:
    """Giữ trạng thái và loại chứng từ để nhân viên không nhầm với hóa đơn còn hiệu lực."""
    statuses: dict[str, InvoiceStatus] = {"draft": "draft", "cancel": "cancelled"}
    return InvoiceInfo(
        name=move.name,
        status=statuses.get(move.state, "posted"),
        is_credit_note=move.move_type == "out_refund",
    )


def _to_record(order: Any, source: OrderSource) -> OrderRecord:
    """Chuyển một bản ghi Odoo thành ``OrderRecord``, giữ đúng nguồn."""
    ordered_at: datetime | None = order.date_order or None
    invoices = order.invoice_ids if source == "sales" else order.account_move
    return OrderRecord(
        source=source,
        order_id=order.id,
        order_name=order.name,
        company_id=order.company_id.id,
        # Odoo lưu giờ UTC nhưng không gắn múi giờ, contract thì bắt buộc có.
        purchased_at=ordered_at.replace(tzinfo=UTC) if ordered_at else None,
        customer_name=order.partner_id.name or None,
        phone=order.partner_id.phone or None,
        # Hóa đơn nháp chưa có mã nên bỏ qua.
        invoices=tuple(_to_invoice(move) for move in invoices if move.name and move.name != "/"),
    )
