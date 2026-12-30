"""Màn hình tra cứu đơn cho nhân viên tiếp nhận (T02.2)."""

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from ..services import refund_services
from ..services.contracts import (
    InvoiceInfo,
    NotFoundError,
    OrderLineData,
    OrderLineRef,
    PermissionDeniedError,
    SessionContext,
    ValidationError,
)
from ..services.odoo_order_reader import OdooOrderReader, to_invoice
from ..services.order_lookup import MAX_RESULTS, OrderLookupSession, mask_name, search_orders
from ..services.ticket_intake import ReturnChoice, available_quantity, check_choices


class RefundOrderLookup(models.TransientModel):
    """Ô nhập và danh sách đơn tìm được. Dữ liệu tạm, Odoo tự dọn."""

    _name = "refund.order.lookup"
    _description = "Tra cứu đơn hàng"

    matched_by = fields.Selection(
        [("recent", "Gần đây"), ("order_code", "Mã đơn"), ("invoice", "Mã hóa đơn"), ("phone", "Số điện thoại"),
         ("product_name", "Tên sản phẩm")],
        string="Tìm theo",
        required=True,
        default="order_code",
    )
    query = fields.Char(string="Nội dung tìm")
    # Chỉ có nội dung khi đã bấm tìm mà không có đơn.
    not_found_message = fields.Char(readonly=True)
    # Còn đơn khớp nhưng không hiện hết.
    has_more = fields.Boolean(readonly=True)
    line_ids = fields.One2many(
        "refund.order.lookup.line", "lookup_id", string="Đơn tìm được", readonly=True
    )
    # Đơn đang được chọn để lấy sản phẩm. Trống nghĩa là đang ở bước tìm đơn.
    session_verified = fields.Boolean(compute="_compute_session_verified")

    @api.depends("selected_id")
    def _compute_session_verified(self):
        for wizard in self:
            row = wizard.selected_id
            model = "sale.order" if row.source == "sales" else "pos.order"
            order = row and self.env[model].browse(row.order_id).exists()
            wizard.session_verified = bool(order and self.env["refund.case"]._intake_proof(order))

    selected_id = fields.Many2one(
        "refund.order.lookup.line", string="Đơn đã chọn", readonly=True, ondelete="set null"
    )
    selected_name = fields.Char(related="selected_id.order_name", string="Mã đơn đã chọn")
    selected_source = fields.Selection(related="selected_id.source", string="Nguồn đơn")
    selected_customer = fields.Char(related="selected_id.masked_customer", string="Khách hàng")
    product_ids = fields.One2many(
        "refund.order.lookup.product", "lookup_id", string="Sản phẩm trong đơn"
    )

    catalog_ids = fields.One2many("refund.lookup.item", "lookup_id", readonly=True)
    filter_product_id = fields.Many2one("product.product", readonly=True)

    def action_catalog(self) -> dict[str, object]:
        self.ensure_one()
        self._reader()
        product_ids = set()
        for model, conditions in (
            ("sale.order.line", [("order_id.state", "=", "sale"), ("product_uom_qty", ">", 0),
                                 ("display_type", "=", False), ("is_downpayment", "=", False)]),
            ("pos.order.line", [("order_id.state", "in", ["paid", "done"]), ("qty", ">", 0),
                                ("order_id.is_refund", "=", False), ("refunded_orderline_id", "=", False)]),
        ):
            lines = self.env[model]
            if not lines.has_access("read") or not self.env[model[:-5]].has_access("read"):
                continue
            groups = lines._read_group(
                [("order_id.company_id", "=", self.env.company.id), *conditions], ["product_id"]
            )
            product_ids.update(product.id for (product,) in groups if product)
        domain = [("id", "in", list(product_ids))]
        text = (self.query or "").strip()
        if text:
            domain.append(("name", "ilike", text.replace("\\", "\\\\").replace("_", "\\_").replace("%", "\\%")))
        products = self.env["product.product"].with_context(active_test=False).search(
            domain, order="name, id"
        )
        self.write({
            "filter_product_id": False, "line_ids": [fields.Command.clear()],
            "has_more": False, "not_found_message": False if products else "Không tìm thấy sản phẩm.",
            "catalog_ids": [fields.Command.clear()] + [
                fields.Command.create({"product_id": product.id, "label": product.display_name})
                for product in products
            ],
        })
        return self._reopen()

    @api.model
    def action_open_recent(self) -> dict[str, object]:
        return self.create({"matched_by": "recent"})._browse_orders()

    def action_tab(self) -> dict[str, object]:
        self.ensure_one()
        self.write({"matched_by": self.env.context["lookup_tab"], "query": False, "filter_product_id": False})
        return self._browse_orders()

    def _browse_orders(self) -> dict[str, object]:
        if self.matched_by == "product_name" and not self.filter_product_id:
            return self.action_catalog()
        self._reader()
        limit = 5 if self.matched_by == "recent" else MAX_RESULTS
        rows = []
        for source, model, domain in (
            ("sales", "sale.order", [("state", "=", "sale")]),
            ("pos", "pos.order", [("state", "in", ["paid", "done"]), ("is_refund", "=", False)]),
        ):
            orders = self.env[model]
            if not orders.has_access("read"):
                continue
            if self.matched_by == "invoice":
                field = "invoice_ids" if source == "sales" else "account_move"
                domain.append((field + ".name", "not in", [False, "/"]))
            elif self.matched_by == "phone":
                domain.append(("partner_id.phone", "!=", False))
            elif self.matched_by == "product_name":
                field = "order_line" if source == "sales" else "lines"
                sales = source == "sales"
                domain.append((field, "any", [
                    ("product_id", "=", self.filter_product_id.id),
                    ("product_uom_qty" if sales else "qty", ">", 0),
                    ("is_downpayment" if sales else "refunded_orderline_id", "=", False),
                ]))
            for order in orders.search(
                [("company_id", "=", self.env.company.id), *domain],
                order="date_order desc, id desc", limit=None if self.filter_product_id else limit + 1,
            ):
                row = {
                    "source": source, "order_id": order.id, "order_name": order.name,
                    "purchased_at": order.date_order,
                    "masked_customer": mask_name(order.partner_id.name or None),
                }
                if self.matched_by == "invoice":
                    invoices = order.invoice_ids if source == "sales" else order.account_move
                    names = [_invoice_label(to_invoice(inv)) for inv in invoices if inv.name and inv.name != "/"]
                    if not names:
                        continue
                    row["invoice_names"] = "\n".join(names)
                rows.append(row)
        rows.sort(key=lambda row: row["purchased_at"], reverse=True)
        if self.filter_product_id:
            limit = len(rows)
        self.write({
            "selected_id": False,
            "not_found_message": False if rows else "Chưa có đơn phù hợp.",
            "has_more": self.matched_by != "recent" and len(rows) > limit,
            "line_ids": [fields.Command.clear()] + [
                fields.Command.create(row) for row in rows[:limit]
            ],
        })
        return self._reopen()

    def _session(self) -> SessionContext:
        """Người dùng và công ty lấy từ phiên Odoo, không lấy từ ô nhập."""
        return self.env["refund.order.source"]._session()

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
            "name": "Tạo Ticket trả hàng · Tra cứu đơn",
            "res_model": self._name,
            "res_id": self.id,
            "view_mode": "form",
            "target": "new",
            "context": {"dialog_size": "extra-large"},
        }

    def action_search(self) -> dict[str, object]:
        """Tìm đơn rồi mở lại chính màn hình này kèm danh sách kết quả."""
        self.ensure_one()
        if self.matched_by == "product_name":
            return self.action_catalog()
        if self.matched_by == "recent" or not (self.query or "").strip():
            return self._browse_orders()
        try:
            # Lấy dư một đơn để biết còn kết quả chưa hiện hay không.
            results = search_orders(
                self._reader(),
                self._session(),
                self.query or "",
                self.matched_by,
                limit=MAX_RESULTS + 1,
            )
        except ValidationError as error:
            # Đổi lỗi nghiệp vụ thành thông báo cho người dùng.
            raise UserError(str(error)) from error

        # Xóa kết quả lần trước, ghi kết quả mới (đã che tên).
        self.write({
            "selected_id": False,
            "product_ids": [fields.Command.clear()],
            "not_found_message": False if results else self._not_found_message(),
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
            lines = refund_services.read_order_lines(
                self._session(), order.source, order.order_id
            )
        except NotImplementedError as error:
            raise UserError("Dịch vụ đọc đơn chưa sẵn sàng. Hãy thử lại sau.") from error
        except ValidationError as error:
            raise UserError(str(error)) from error
        except (NotFoundError, PermissionDeniedError) as error:
            # Không nói rõ là thiếu quyền hay không có đơn, để không lộ thông tin.
            raise UserError("Không mở được đơn này. Hãy tìm lại đơn.") from error
        # Phí giao hàng và dịch vụ không phải hàng trả lại được.
        model = "sale.order.line" if order.source == "sales" else "pos.order.line"
        goods = self.env[model].browse([line.line_ref.line_id for line in lines]).filtered(
            lambda row: row.product_id.type != "service")
        return tuple(line for line in lines if line.line_ref.line_id in goods.ids)

    order_total_text = fields.Char(compute="_compute_payment_summary")
    payment_status = fields.Selection([
        ("unknown", "Chưa xác định thanh toán"), ("cod", "COD · Chưa thu tiền"),
        ("unpaid", "Chưa thu tiền"), ("partial", "Thanh toán một phần"),
        ("paid", "Đã thanh toán"), ("refunding", "Đang chờ hoàn"),
        ("part_refund", "Đã hoàn một phần"), ("refunded", "Đã hoàn toàn bộ"),
        ("free", "Đơn 0 ₫"),
    ], compute="_compute_payment_summary")
    payment_note = fields.Char(compute="_compute_payment_summary")
    return_block = fields.Char(compute="_compute_return_block")

    @api.depends("product_ids.available_qty", "product_ids.held_qty")
    def _compute_return_block(self) -> None:
        for wizard in self:
            rows = wizard.product_ids
            wizard.return_block = False
            if rows and not any(rows.mapped("available_qty")):
                if any(rows.mapped("held_qty")):
                    wizard.return_block = (
                        "Sản phẩm đang nằm trong một Ticket khác."
                    )
                else:
                    wizard.return_block = "Đơn không còn sản phẩm để trả."

    payment_date_text = fields.Char(compute="_compute_payment_summary")
    collected_text = fields.Char(compute="_compute_payment_summary")
    refunded_text = fields.Char(compute="_compute_payment_summary")
    pending_text = fields.Char(compute="_compute_payment_summary")
    balance_text = fields.Char(compute="_compute_payment_summary")
    payment_error = fields.Char(compute="_compute_payment_summary")

    @api.depends("selected_id")
    def _compute_payment_summary(self) -> None:
        for wizard in self:
            wizard.order_total_text = False
            wizard.payment_status = False
            wizard.payment_note = False
            wizard.payment_date_text = False
            wizard.collected_text = False
            wizard.refunded_text = False
            wizard.pending_text = False
            wizard.balance_text = False
            wizard.payment_error = False
            order = wizard.selected_id
            if not order:
                continue
            try:
                data = refund_services.read_order_snapshot(
                    wizard._session(), order.source, order.order_id
                )
            except PermissionDeniedError:
                wizard.payment_error = "Không có quyền xem chứng từ."
                continue
            except (NotFoundError, ValidationError) as error:
                raise UserError(str(error)) from error
            paid = data.total_collected_amount
            refunded = data.already_refunded_amount
            pending = data.pending_refund_amount
            balance = None if None in (paid, refunded, pending) else paid - refunded - pending
            model = "sale.order" if data.source == "sales" else "pos.order"
            record = self.env[model].browse(order.order_id)
            total = int(record.amount_total)
            wizard.order_total_text = _format_amount(total)
            note = False
            if paid is None:
                status = "unknown"
                note = "Chưa đủ chứng từ để xác định số tiền đã thu."
            elif not paid and total:
                # Chỉ dữ liệu GocSetUp quy ước lưu kênh thanh toán ở mã tham chiếu.
                cod = (data.source == "sales"
                       and (record.client_order_ref or "").split("/")[0].strip().lower() == "cod"
                       and record.get_external_id().get(record.id, "").startswith("gocsetup_demo."))
                status = "cod" if cod else "unpaid"
                note = "Đơn chưa thu tiền, không phát sinh hoàn tiền."
            elif not total and not paid:
                status, note = "free", "Đơn này không phát sinh thanh toán."
            elif balance is None:
                status, note = "unknown", "Cần đối chiếu lịch sử hoàn tiền trước khi tính số dư."
            elif pending:
                status = "refunding"
            elif refunded:
                status = "part_refund" if balance else "refunded"
            else:
                status = "partial" if paid < total else "paid"
            wizard.payment_status = status
            wizard.payment_note = note
            stamp = data.purchased_at if data.source == "pos" else data.received_at
            wizard.payment_date_text = (fields.Datetime.context_timestamp(
                wizard, stamp.replace(tzinfo=None)
            ).strftime("%d/%m/%Y") if stamp else "Chưa rõ")
            wizard.collected_text = _format_amount(paid)
            # Ẩn dòng bằng 0. Giá trị chưa rõ (None) vẫn hiện.
            wizard.refunded_text = False if refunded == 0 else _format_amount(refunded)
            wizard.pending_text = False if pending == 0 else _format_amount(pending)
            wizard.balance_text = False if refunded == 0 and pending == 0 else _format_amount(balance)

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
                    "paid_amount": _format_amount(line.discounted_line_amount if line.discounted_line_amount is not None else line.net_paid_amount),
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
        cases = self.env["refund.case"].create({
            "company_id": self.env.company.id,
            "intake_channel": "counter",
            "line_ids": [fields.Command.create({
                source_field: choice.line_ref.line_id,
                "requested_qty": choice.quantity,
                "reason_code": choice.reason_code,
                "customer_note": choice.note,
            }) for choice in choices],
        })
        cases._register_intake()
        # Xóa lựa chọn để không tạo trùng nếu bấm lại.
        self.write({"selected_id": False, "product_ids": [fields.Command.clear()]})
        action: dict[str, object] = {
            "type": "ir.actions.act_window",
            "name": "Ticket vừa tạo",
            "res_model": "refund.case",
            "target": "current",
        }
        return {**action, "res_id": cases.id, "views": [(False, "form")]}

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
        text = self.query.strip()
        # Nội dung quá dài thì cắt bớt cho dễ đọc.
        text = text if len(text) <= 40 else f"{text[:40]}..."
        if self.matched_by == "product_name":
            return f"Không tìm thấy đơn có sản phẩm tên chứa “{text}”. Thử nhập tên ngắn hơn."
        if self.matched_by == "phone":
            return (
                f"Không tìm thấy đơn nào với số điện thoại {text}. "
                "Kiểm tra lại từng số, có thể gõ nhầm hoặc đảo thứ tự."
            )
        label = "mã hóa đơn" if self.matched_by == "invoice" else "mã đơn"
        return f"Không tìm thấy đơn nào với {label} {text}. Kiểm tra lại mã hoặc đổi kiểu tìm."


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
    masked_customer = fields.Char(string="Khách hàng", help="Tên khách được che cho đến khi xác minh.")

    tab_detail = fields.Char(compute="_compute_tab_detail", string="Chi tiết")

    @api.depends("lookup_id.matched_by", "source", "order_id")
    def _compute_tab_detail(self) -> None:
        for row in self:
            row.tab_detail = False
            mode = row.lookup_id.matched_by
            if mode != "phone":
                continue
            sales = row.source == "sales"
            order = self.env["sale.order" if sales else "pos.order"].browse(row.order_id)
            if not order or order.company_id != self.env.company:
                continue
            digits = "".join(c for c in (order.partner_id.phone or "") if c.isdigit())
            row.tab_detail = "•••• " + digits[-4:] if len(digits) > 4 else "••••"

    def action_select(self) -> dict[str, object]:
        """Bấm Chọn ở một đơn để xem sản phẩm trong đơn."""
        self.ensure_one()
        return self.lookup_id._open_products(self)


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
    delivered_qty = fields.Char(string="Đã giao", readonly=True)
    returned_qty = fields.Integer(string="Đã trả", readonly=True)
    held_qty = fields.Integer(string="Đang xử lý", readonly=True)
    available_qty = fields.Integer(string="SL có thể trả", readonly=True)
    paid_amount = fields.Char(string="Thành tiền", readonly=True)
    chosen = fields.Boolean(string="Chọn")
    return_qty = fields.Integer(string="SL trả", default=1)
    reason_code = fields.Selection(
        selection=lambda self: self.env["refund.case.line"]._fields["reason_code"].selection,
        string="Lý do",
    )
    customer_note = fields.Char(string="Ghi chú")


class RefundLookupItem(models.TransientModel):
    _name = "refund.lookup.item"
    _description = "Sản phẩm đã bán"

    lookup_id = fields.Many2one("refund.order.lookup", required=True, ondelete="cascade")
    product_id = fields.Many2one("product.product", required=True, ondelete="cascade")
    label = fields.Char(string="Sản phẩm", readonly=True)

    def action_orders(self) -> dict[str, object]:
        self.ensure_one()
        self.lookup_id.filter_product_id = self.product_id
        return self.lookup_id._browse_orders()
