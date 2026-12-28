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
from .order_lookup import OrderRecord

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
        sources = self._require_sources()
        sales, pos = self._env["sale.order"], self._env["pos.order"]
        if "sales" in sources:
            # Chỉ lấy đơn đã xác nhận, bỏ báo giá và đơn hủy.
            sales = sales.search([
                ("company_id", "=", company_id),
                ("state", "=", "sale"),
                *_match_domain(value, matched_by, _SALES_FIELDS, by_tail),
            ])
        if "pos" in sources:
            # Bỏ đơn nháp, đơn hủy và phiếu trả hàng.
            pos = pos.search([
                ("company_id", "=", company_id),
                ("state", "in", ("paid", "done")),
                ("is_refund", "=", False),
                *_match_domain(value, matched_by, _POS_FIELDS, by_tail),
            ])
        if matched_by == "phone" and by_tail:
            # Odoo tìm số nằm ở bất kỳ đâu trong SĐT, nên giữ lại đơn có số ở cuối.
            sales = sales.filtered(lambda order: _phone_ends_with(order, value))
            pos = pos.filtered(lambda order: _phone_ends_with(order, value))
        return tuple(
            [_to_record(order, "sales") for order in sales]
            + [_to_record(order, "pos") for order in pos]
        )


def _match_domain(
    value: str,
    matched_by: OrderLookupMatchBy,
    fields: dict[str, tuple[str, ...]],
    by_tail: bool,
) -> list[Any]:
    """Tạo điều kiện tìm khớp y nguyên hoặc khớp phần cuối theo domain của Odoo."""
    if matched_by == "product_name":
        sales = fields is _SALES_FIELDS
        pattern = re.sub(r"([\\%_])", r"\\\1", value)
        return [("order_line" if sales else "lines", "any", [
            ("product_id.name", "ilike", pattern),
            ("product_uom_qty" if sales else "qty", ">", 0),
            ("is_downpayment" if sales else "refunded_orderline_id", "=", False),
        ])]
    if matched_by == "phone":
        if by_tail:
            # Có "%" ở đầu để Odoo không hiểu "00" (như 0002) là đầu số quốc tế.
            return [("partner_id.phone_mobile_search", "like", f"%{value}")]
        # Khách có thể được lưu dạng 0..., 84... hoặc +84..., nên tìm cả ba.
        local = value.removeprefix("0")
        return [("partner_id.phone_mobile_search", "in", [value, f"84{local}", f"+84{local}"])]
    names = fields[matched_by]
    if by_tail:
        # Thêm dấu gạch chéo ngược trước ký tự đặc biệt để "%" và "_" được hiểu là chữ thường.
        pattern = "%" + re.sub(r"([\\%_])", r"\\\1", value)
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


def to_invoice(move: Any) -> InvoiceInfo:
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
        invoices=tuple(to_invoice(move) for move in invoices if move.name and move.name != "/"),
    )
