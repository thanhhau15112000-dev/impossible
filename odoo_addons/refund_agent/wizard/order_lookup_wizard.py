"""Màn hình tra cứu đơn cho nhân viên tiếp nhận (T02.2)."""

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from ..services import refund_services
from ..services.contracts import (
    InvoiceInfo,
    NotFoundError,
    OrderLineData,
    OrderLineRef,
    OrderLookupResult,
    PermissionDeniedError,
    SessionContext,
    ValidationError,
)
from ..services.odoo_order_reader import OdooOrderReader
from ..services.order_lookup import (
    MAX_RESULTS,
    OrderLookupSession,
    list_latest_orders,
    list_orders_of_product,
    search_orders,
    search_products,
)
from ..services.ticket_intake import ReturnChoice, available_quantity, check_choices


class RefundOrderLookup(models.TransientModel):
    """Ô nhập và danh sách đơn tìm được. Dữ liệu tạm, Odoo tự dọn."""

    _name = "refund.order.lookup"
    _description = "Tra cứu đơn hàng"

    matched_by = fields.Selection(
        [
            ("recent", "Gần đây"),
            ("order_code", "Mã đơn"),
            ("invoice", "Mã hóa đơn"),
            ("phone", "Số điện thoại"),
            ("product", "Tên sản phẩm"),
        ],
        string="Tìm theo",
        required=True,
        default="recent",
    )
    # Để trống thì hiện sẵn các đơn mới nhất.
    query = fields.Char(string="Nội dung tìm")
    # Chỉ có nội dung khi đã bấm tìm mà không có đơn.
    not_found_message = fields.Char(readonly=True)
    # Còn kết quả nhưng không hiện hết.
    has_more = fields.Boolean(readonly=True)
    # Danh sách có sẵn, chưa gõ gì.
    is_default_list = fields.Boolean(readonly=True)
    item_ids = fields.One2many(
        "refund.order.lookup.item", "lookup_id", string="Sản phẩm tìm được", readonly=True
    )
    # Sản phẩm vừa bấm Xem đơn. Trống nghĩa là đang ở danh sách sản phẩm.
    viewed_product = fields.Char(string="Đơn có sản phẩm", readonly=True)
    line_ids = fields.One2many(
        "refund.order.lookup.line", "lookup_id", string="Đơn tìm được", readonly=True
    )
    # Đơn đang được chọn để lấy sản phẩm. Trống nghĩa là đang ở bước tìm đơn.
    selected_id = fields.Many2one(
        "refund.order.lookup.line", string="Đơn đã chọn", readonly=True, ondelete="set null"
    )
    selected_name = fields.Char(related="selected_id.order_name", string="Mã đơn đã chọn")
    selected_source = fields.Selection(related="selected_id.source", string="Nguồn đơn")
    selected_customer = fields.Char(related="selected_id.masked_customer", string="Khách hàng")
    product_ids = fields.One2many(
        "refund.order.lookup.product", "lookup_id", string="Sản phẩm trong đơn"
    )

    def _session(self) -> SessionContext:
        """Người dùng và công ty lấy từ phiên Odoo, không lấy từ ô nhập."""
        if "refund.order.source" in self.env:
            # H05 chỉ nhận phiên do chính nó tạo, kèm hàm đọc đơn.
            return self.env["refund.order.source"]._session()
        return SessionContext(
            user_id=self.env.uid, company_id=self.env.company.id, is_authenticated=True
        )

    @api.model
    def _lookup_session(self) -> OrderLookupSession:
        """Phiên để module khác gọi ``refund_services.lookup_order``."""
        return OrderLookupSession(
            user_id=self.env.uid,
            company_id=self.env.company.id,
            is_authenticated=not self.env.user._is_public(),
            order_reader=OdooOrderReader(self.env),
        )

    def _reader(self) -> OdooOrderReader:
        """Nguồn đọc đơn theo quyền của người đang tìm."""
        reader = OdooOrderReader(self.env)
        if not reader.sources():
            raise AccessError(
                "Bạn chưa có quyền xem đơn Sales hoặc POS. Hãy nhờ quản trị cấp quyền."
            )
        return reader

    def _reopen(self) -> dict[str, object]:
        """Mở lại chính màn hình này để hiện dữ liệu mới."""
        return {
            "type": "ir.actions.act_window",
            "name": "Tra cứu đơn",
            "res_model": self._name,
            "res_id": self.id,
            "view_mode": "form",
            "target": "new",
            "context": {"dialog_size": "extra-large"},
        }

    @api.model
    def action_open(self) -> dict[str, object]:
        """Mở màn hình từ menu, có sẵn các đơn gần đây."""
        return self.create({}).action_search()

    def action_search(self) -> dict[str, object]:
        """Tìm theo mục đang mở rồi mở lại chính màn hình này kèm kết quả."""
        self.ensure_one()
        if self.matched_by == "product":
            return self._show_products()
        reader, session = self._reader(), self._session()
        text = (self.query or "").strip()
        if self.matched_by == "recent":
            return self._show_orders(list_latest_orders(reader, session))
        # Lấy dư một đơn để biết còn kết quả chưa hiện hay không.
        limit = MAX_RESULTS + 1
        if not text:
            return self._show_orders(list_latest_orders(reader, session, self.matched_by, limit))
        try:
            return self._show_orders(
                search_orders(reader, session, text, self.matched_by, limit=limit)
            )
        except ValidationError as error:
            # Đổi lỗi nghiệp vụ thành thông báo cho người dùng.
            raise UserError(str(error)) from error

    def _show_products(self) -> dict[str, object]:
        """Hiện các sản phẩm đã bán khớp tên."""
        products = search_products(
            self._reader(), self._session(), self.query or "", limit=MAX_RESULTS + 1
        )
        self._show_orders((), found=bool(products))
        self.write({
            "has_more": len(products) > MAX_RESULTS,
            "item_ids": [
                fields.Command.create({
                    "product_id": product.product_id,
                    "name": f"[{product.code}] {product.name}" if product.code else product.name,
                    "order_count": product.order_count,
                })
                for product in products[:MAX_RESULTS]
            ],
        })
        return self._reopen()

    def _show_orders_of(self, item: "RefundOrderLookupItem") -> dict[str, object]:
        """Hiện các đơn có sản phẩm vừa bấm."""
        self.ensure_one()
        name = item.name
        results = list_orders_of_product(
            self._reader(), self._session(), item.product_id, limit=MAX_RESULTS + 1
        )
        self._show_orders(results)
        self.viewed_product = name
        return self._reopen()

    def _show_orders(
        self, results: tuple[OrderLookupResult, ...], found: bool = False
    ) -> dict[str, object]:
        """Xóa kết quả lần trước, ghi kết quả mới (đã che tên)."""
        self.write({
            "selected_id": False,
            "product_ids": [fields.Command.clear()],
            "item_ids": [fields.Command.clear()],
            "viewed_product": False,
            "not_found_message": False if results or found else self._not_found_message(),
            "is_default_list": not (self.query or "").strip(),
            "has_more": len(results) > MAX_RESULTS,
            "line_ids": [fields.Command.clear()] + [
                fields.Command.create({
                    "source": result.source,
                    "order_id": result.order_id,
                    "order_name": result.order_name,
                    "invoice_names": "\n".join(map(_invoice_label, result.invoices)),
                    # Odoo chỉ nhận giờ UTC không gắn múi giờ.
                    "purchased_at": result.purchased_at
                    and result.purchased_at.replace(tzinfo=None),
                    "masked_customer": result.masked_customer,
                })
                for result in results[:MAX_RESULTS]
            ],
        })
        return self._reopen()

    def _read_products(self, order: "RefundOrderLookupLine") -> tuple[OrderLineData, ...]:
        """Đọc sản phẩm của đơn qua dịch vụ H05-A, đổi lỗi thành thông báo dễ hiểu."""
        try:
            return refund_services.read_order_lines(
                self._session(), order.source, order.order_id
            )
        except NotImplementedError as error:
            raise UserError("Chức năng đọc sản phẩm trong đơn (H05-A) chưa sẵn sàng.") from error
        except (NotFoundError, PermissionDeniedError) as error:
            # Không nói rõ là thiếu quyền hay không có đơn, để không lộ thông tin.
            raise UserError("Không mở được đơn này. Hãy tìm lại đơn.") from error
        except ValidationError as error:
            # Ví dụ đơn không tính bằng VND, hoặc số đã trả cần đối chiếu.
            raise UserError(str(error)) from error

    def _open_products(self, order: "RefundOrderLookupLine") -> dict[str, object]:
        """Chuyển sang bước chọn sản phẩm của đơn vừa bấm."""
        self.ensure_one()
        self.write({
            "selected_id": order.id,
            "product_ids": [fields.Command.clear()] + [
                fields.Command.create({
                    "order_line_id": line.line_ref.line_id,
                    "product_code": line.product_code,
                    "product_name": line.product_name,
                    "ordered_qty": line.ordered_qty,
                    "delivered_qty": "Chưa rõ" if line.delivered_qty is None else str(line.delivered_qty),
                    "returned_qty": line.returned_qty,
                    "held_qty": line.held_qty,
                    "available_qty": available_quantity(line),
                    "paid_amount": _format_amount(_line_amount(line)),
                })
                for line in self._read_products(order)
            ],
        })
        return self._reopen()

    def action_back(self) -> dict[str, object]:
        """Quay lại danh sách đơn vừa tìm."""
        self.ensure_one()
        self.write({"selected_id": False, "product_ids": [fields.Command.clear()]})
        return self._reopen()

    def action_create_tickets(self) -> dict[str, object]:
        """Tạo Ticket nháp cho từng sản phẩm đã chọn, rồi mở Ticket vừa tạo."""
        self.ensure_one()
        order = self.selected_id
        if not order:
            raise UserError("Cần chọn đơn trước.")
        choices = [
            ReturnChoice(
                OrderLineRef(order.source, order.order_id, product.order_line_id),
                product.return_qty,
                product.reason_code or None,
                product.customer_note or "",
            )
            for product in self.product_ids
            if product.chosen
        ]
        try:
            # Đọc lại đơn vì số lượng có thể đã đổi trong lúc nhân viên đang chọn.
            check_choices(self._read_products(order), choices)
        except ValidationError as error:
            raise UserError(str(error)) from error

        source_field = "sale_line_id" if order.source == "sales" else "pos_line_id"
        # Để trống khách hàng: chỉ điền sau khi xác minh chủ đơn.
        cases = self.env["refund.case"].create([
            {
                "company_id": self.env.company.id,
                "intake_channel": "counter",
                "line_vals": {
                    source_field: choice.line_ref.line_id,
                    "requested_qty": choice.quantity,
                    "reason_code": choice.reason_code,
                    "customer_note": choice.note,
                },
            }
            for choice in choices
        ])
        # Xóa lựa chọn để không tạo trùng nếu bấm lại.
        self.write({"selected_id": False, "product_ids": [fields.Command.clear()]})
        action: dict[str, object] = {
            "type": "ir.actions.act_window",
            "name": "Ticket vừa tạo",
            "res_model": "refund.case",
            "target": "current",
        }
        if len(cases) == 1:
            return {**action, "res_id": cases.id, "views": [(False, "form")]}
        return {
            **action,
            "domain": [("id", "in", cases.ids)],
            "views": [(False, "list"), (False, "form")],
        }

    def _not_found_message(self) -> str:
        """Báo không có đơn, kèm nguồn chưa tìm được vì thiếu quyền."""
        message = self._no_match_message()
        sources = self._reader().sources()
        if len(sources) == 1:
            seen, missing = ("Sales", "POS") if sources == ("sales",) else ("POS", "Sales")
            message += f" Mới tìm trong đơn {seen}, tài khoản chưa có quyền xem đơn {missing}."
        return message

    def _no_match_message(self) -> str:
        """Nêu lại nội dung vừa tìm để người dùng tự đối chiếu."""
        text = (self.query or "").strip()
        if not text:
            return "Chưa có đơn nào."
        # Nội dung quá dài thì cắt bớt cho dễ đọc.
        text = text if len(text) <= 40 else f"{text[:40]}..."
        if self.matched_by == "phone":
            return (
                f"Không tìm thấy đơn nào với số điện thoại {text}. "
                "Kiểm tra lại từng số, có thể gõ nhầm hoặc đảo thứ tự."
            )
        if self.matched_by == "product":
            return f"Không có đơn nào bán sản phẩm tên {text}. Kiểm tra lại tên hoặc gõ ngắn hơn."
        label = "mã hóa đơn" if self.matched_by == "invoice" else "mã đơn"
        return f"Không tìm thấy đơn nào với {label} {text}. Kiểm tra lại mã hoặc đổi kiểu tìm."


def _line_amount(line: OrderLineData) -> int | None:
    """Thành tiền sau giảm giá (H05), chưa có thì lấy số tiền đã thu của dòng."""
    amount = getattr(line, "discounted_line_amount", None)
    return line.net_paid_amount if amount is None else amount


def _invoice_label(invoice: InvoiceInfo) -> str:
    """Mã kèm loại và trạng thái, ví dụ ``INV/2026/00001 (đã hủy)``."""
    notes = [
        note
        for note, shown in (
            ("phiếu hoàn tiền", invoice.is_credit_note),
            ("nháp", invoice.status == "draft"),
            ("đã hủy", invoice.status == "cancelled"),
        )
        if shown
    ]
    return f"{invoice.name} ({', '.join(notes)})" if notes else invoice.name


def _format_amount(amount: int | None) -> str:
    """Hiện tiền kiểu ``450.000 ₫``. Chưa biết thì ghi rõ, không ghi 0."""
    return "Chưa rõ" if amount is None else f"{amount:,} ₫".replace(",", ".")


class RefundOrderLookupLine(models.TransientModel):
    """Một đơn trong danh sách kết quả."""

    _name = "refund.order.lookup.line"
    _description = "Kết quả tra cứu đơn hàng"

    lookup_id = fields.Many2one("refund.order.lookup", required=True, ondelete="cascade")
    source = fields.Selection([("sales", "Sales"), ("pos", "POS")], string="Nguồn", required=True)
    # Chỉ là số ID, phải đi cùng source vì Sales và POS có thể trùng ID.
    order_id = fields.Integer(string="ID đơn", required=True)
    order_name = fields.Char(string="Mã đơn")
    # Mỗi mã một dòng để không bị cắt mất phần ghi chú đã hủy hay phiếu hoàn.
    invoice_names = fields.Text(string="Mã hóa đơn")
    purchased_at = fields.Datetime(string="Ngày mua")
    masked_customer = fields.Char(string="Khách hàng")

    def action_select(self) -> dict[str, object]:
        """Bấm Chọn ở một đơn để xem sản phẩm trong đơn."""
        self.ensure_one()
        return self.lookup_id._open_products(self)


class RefundOrderLookupItem(models.TransientModel):
    """Một sản phẩm đã bán trong mục Tên sản phẩm."""

    _name = "refund.order.lookup.item"
    _description = "Sản phẩm tìm được khi tra cứu đơn"

    lookup_id = fields.Many2one("refund.order.lookup", required=True, ondelete="cascade")
    product_id = fields.Integer(string="ID sản phẩm", required=True)
    name = fields.Char(string="Sản phẩm")
    order_count = fields.Integer(string="Số đơn")

    def action_view_orders(self) -> dict[str, object]:
        """Bấm Xem đơn để hiện các đơn có sản phẩm này."""
        self.ensure_one()
        return self.lookup_id._show_orders_of(self)


class RefundOrderLookupProduct(models.TransientModel):
    """Một dòng sản phẩm của đơn đã chọn, để tick và nhập số lượng trả."""

    _name = "refund.order.lookup.product"
    _description = "Sản phẩm trong đơn tra cứu"

    lookup_id = fields.Many2one("refund.order.lookup", required=True, ondelete="cascade")
    # ID của dòng bán gốc, dùng để phân biệt hai dòng cùng sản phẩm.
    order_line_id = fields.Integer(string="ID dòng", required=True, readonly=True)
    product_code = fields.Char(string="Mã", readonly=True)
    product_name = fields.Char(string="Sản phẩm", readonly=True)
    ordered_qty = fields.Integer(string="SL mua", readonly=True)
    # Để dạng chữ vì chưa rõ số đã giao khác với đã giao 0.
    delivered_qty = fields.Char(string="SL đã giao", readonly=True)
    returned_qty = fields.Integer(string="SL đã trả", readonly=True)
    held_qty = fields.Integer(string="SL đang giữ", readonly=True)
    available_qty = fields.Integer(string="SL còn lại", readonly=True)
    paid_amount = fields.Char(string="Thành tiền", readonly=True)
    chosen = fields.Boolean(string="Chọn")
    return_qty = fields.Integer(string="SL trả", default=1)
    reason_code = fields.Selection(
        selection=lambda self: self.env["refund.case.line"]._fields["reason_code"].selection,
        string="Lý do",
    )
    customer_note = fields.Char(string="Ghi chú")
