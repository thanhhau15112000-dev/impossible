"""Đọc các dòng đơn hàng theo quyền của người dùng Odoo hiện tại."""

import json
from dataclasses import replace
from datetime import UTC, datetime
from typing import Any

from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError as OdooValidationError

from ..services.contracts import (
    NotFoundError, OrderLineData, OrderLineRef, OrderSnapshot, OrderSource, PaymentEvidence,
    PermissionDeniedError, RefundHistoryEntry, SessionContext, ValidationError,
)
from ..services.refund_services import OrderReadSession
from ..services.order_lines import build_order_line
from ..services.pos_collection import PosPayment, reconcile_pos_collection
from ..services.sales_collection import SalesCollection, reconcile_sales_collection


# Chỉ các nhóm đã đối chiếu với danh mục GocSetUp mới áp dụng chính sách thường.
_STANDARD_CATEGORIES = {
    "Bàn phím", "Lót chuột gaming", "Giá treo tai nghe", "Webcam", "Máng quản lý dây",
    "Tấm lót bàn", "Bình giữ nhiệt", "Chuột", "Kệ nâng màn hình", "Arm màn hình",
    "Đèn bàn", "Bàn nâng hạ", "Ghế công thái học", "Tựa tay bàn phím", "Giá treo laptop",
    "Khay để đồ", "Kẹp cốc bàn", "Gác chân", "Kẹp dây từ tính",
}


class RefundCreditLine(models.Model):
    _inherit = "account.move.line"

    refund_stock_move_id = fields.Many2one(
        "stock.move", string="Dòng nhập trả", copy=False, check_company=True,
        ondelete="restrict", help="Dòng kho tương ứng khi hoàn cho hàng đã nhận lại.",
    )
    _refund_move_unique = models.Constraint(
        "UNIQUE(refund_stock_move_id)", "Dòng nhập trả đã gắn với chứng từ khác."
    )

    @api.constrains("refund_stock_move_id", "sale_line_ids", "product_id", "quantity", "product_uom_id")
    def _check_refund_stock_move(self):
        for row in self.filtered("refund_stock_move_id"):
            move = row.refund_stock_move_id
            if (row.move_id.move_type != "out_refund" or move.state != "done"
                    or move.location_id.usage != "customer" or move.product_id != row.product_id
                    or len(row.sale_line_ids) != 1
                    or move.origin_returned_move_id.sale_line_id != row.sale_line_ids
                    or not row.product_uom_id or move.product_uom._compute_quantity(
                        move.quantity, row.product_uom_id, round=False
                    ) != row.quantity):
                raise OdooValidationError("Phiếu trả phải khớp dòng bán, sản phẩm và số lượng.")


class RefundCreditMove(models.Model):
    _inherit = "account.move"

    def action_match_return_moves(self) -> dict[str, Any]:
        """Chứng từ đã ghi sổ bị khóa dòng, nên mở danh sách chỉ sửa được liên kết nhập trả."""
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": "Gắn dòng nhập trả",
            "res_model": "account.move.line",
            "views": [(self.env.ref("refund_agent.refund_credit_line_match_list").id, "list")],
            "search_view_id": [self.env.ref("refund_agent.refund_credit_line_match_search").id, "search"],
            "domain": [("move_id", "=", self.id), ("display_type", "=", "product")],
            "target": "new",
        }


def _refund_category(product: Any) -> str | None:
    category = product.categ_id
    if category.name in ("in_ear", "wearable", "software_key", "account_device"):
        return category.name
    if category.parent_id.name != "Góc Setup":
        return None
    if category.name in _STANDARD_CATEGORIES:
        return "thuong"
    # Tai nghe chụp tai. Không suy rộng sang các mẫu nhét tai cùng danh mục.
    if category.name == "Tai nghe" and product.default_code == "GS-07" and product.name == "Zone Vibe 100":
        return "thuong"
    return None


class RefundOrderSource(models.AbstractModel):
    _name = "refund.order.source"
    _description = "Đọc dòng đơn hàng Sales và POS"

    @api.model
    def _sales_snapshot(self, session: SessionContext, order_id: int) -> OrderSnapshot:
        lines = self._read_order_lines(session, "sales", order_id)
        order = self._sales_order(order_id)
        received, history = self._read_sales_history(order_id)
        receipts = []
        try:
            collection = self._collect_invoices(order, receipts)
        except AccessError as exc:
            raise PermissionDeniedError("Không có quyền xem chứng từ thu tiền.") from exc
        collected = collection.total_collected_amount
        missing = []
        if received is None:
            missing.append("Chưa xác định ngày giao hàng.")
        if collected is None:
            missing.append("Chưa xác định số tiền đã thu.")
        payments = []
        if collected is not None:
            if (collected in (0, order.amount_total)
                    and sum(line.discounted_line_amount for line in lines) == order.amount_total):
                lines = tuple(replace(
                    line, amount_status="known",
                    net_paid_amount=line.discounted_line_amount if collected else 0,
                ) for line in lines)
            for payment_id, amount in receipts:
                key = f"account.payment:{payment_id}"
                if len(receipts) == 1 and lines and lines[0].amount_status == "known":
                    payments.extend(
                        PaymentEvidence(key, amount, "known", line.net_paid_amount, True, line.line_ref)
                        for line in lines
                    )
                else:
                    payments.append(PaymentEvidence(key, amount, "known", None, True))
                    if "Chưa phân bổ tiền thu theo dòng." not in missing:
                        missing.append("Chưa phân bổ tiền thu theo dòng.")
        refunded = pending = None
        if history is not None:
            refunded = sum(e.refund_amount for e in history if e.status == "refunded")
            pending = sum(e.refund_amount for e in history if e.status != "refunded")
            if collected is not None and refunded + pending > collected:
                refunded = pending = None
        if refunded is None:
            missing.append("Cần đối chiếu lịch sử hoàn tiền.")
        return OrderSnapshot(
            source="sales", order_id=order.id, order_name=order.name,
            company_id=order.company_id.id, partner_id=order.partner_id.id,
            purchased_at=order.date_order.replace(tzinfo=UTC) if order.date_order else None,
            received_at=received, lines=lines, payments=tuple(payments),
            total_collected_amount=collected, collected_status=collection.collected_status,
            refund_history=history or (), refund_history_status="known" if refunded is not None else "unknown",
            already_refunded_amount=refunded, pending_refund_amount=pending,
            missing_data=tuple(missing),
        )

    @api.model
    def _read_sales_collection(self, order_id: int) -> SalesCollection:
        """Đọc tiền đã thu trước khi trừ các khoản hoàn."""
        try:
            return self._collect_invoices(self._sales_order(order_id))
        except AccessError as exc:
            raise PermissionDeniedError("Không có quyền xem chứng từ thu tiền.") from exc

    @api.model
    def _sales_order(self, order_id: int) -> Any:
        if not self.env.user._is_internal():
            raise PermissionDeniedError("Cần phiên nhân viên để đọc tiền đã thu.")
        if type(order_id) is not int or order_id <= 0:
            raise ValidationError("ID đơn hàng không hợp lệ.")
        try:
            order = self.env["sale.order"].search([
                ("id", "=", order_id), ("state", "=", "sale"),
                ("company_id", "=", self.env.company.id),
            ], limit=1)
            if not order:
                raise NotFoundError("Không tìm thấy đơn Sales trong phạm vi được xem.")
            if order.currency_id.name != "VND":
                raise ValidationError("Chỉ hỗ trợ đơn hàng tính bằng VND.")
            return order
        except AccessError as exc:
            raise PermissionDeniedError("Không có quyền xem đơn Sales.") from exc

    @api.model
    def _read_sales_history(
        self, order_id: int
    ) -> tuple[datetime | None, tuple[RefundHistoryEntry, ...] | None]:
        """Ngày giao và lịch sử chi hoàn. None là chưa đủ căn cứ, () là không có khoản hoàn."""
        order = self._sales_order(order_id)
        try:
            deliveries = order.picking_ids.filtered(
                # Phiếu trả lại hàng bị từ chối (return_id) không phải lần giao bán.
                lambda p: p.location_dest_id.usage == "customer" and p.state != "cancel" and not p.return_id
            )
            deliveries.check_access("read")
            received_at = None
            # Không áp ngày của một lần giao cho các sản phẩm giao khác đợt.
            if len(deliveries) == 1 and deliveries.state == "done" and deliveries.date_done:
                received_at = deliveries.date_done.replace(tzinfo=UTC)
            return received_at, self._sales_refunds(order)
        except AccessError as exc:
            raise PermissionDeniedError("Không có quyền xem giao hàng hoặc chi hoàn.") from exc

    @api.model
    def _sales_refunds(self, order: Any) -> tuple[RefundHistoryEntry, ...] | None:
        invoices = order.invoice_ids.filtered(lambda m: m.move_type == "out_invoice")
        credits = (order.invoice_ids | invoices.reversal_move_ids).filtered(
            lambda m: m.move_type == "out_refund" and m.state != "cancel"
        )
        credits.check_access("read")
        entries = []
        for credit in credits:
            original = credit.reversed_entry_id
            if (not original or original not in invoices or original.state != "posted"
                    or credit.state != "posted" or credit.company_id != order.company_id
                    or credit.currency_id != order.currency_id or credit.reversal_move_ids):
                return None
            source = original.matched_payment_ids | original.reconciled_payment_ids
            payout = credit.matched_payment_ids | credit.reconciled_payment_ids
            source.check_access("read")
            payout.check_access("read")
            # Chỉ gắn nguồn khi xác định được duy nhất phiếu thu và phiếu chi.
            if (len(source) != 1 or len(payout) != 1
                    or source.payment_type != "inbound" or payout.payment_type != "outbound"
                    or source.invoice_ids != original or payout.invoice_ids != credit
                    or source.state != "paid" or source.amount != original.amount_total
                    or payout.amount != credit.amount_total or payout.amount <= 0
                    or any(p.currency_id != order.currency_id or p.company_id != order.company_id
                           for p in (source, payout))):
                return None
            if payout.state == "paid" and credit.payment_state == "paid":
                status = "refunded"
            elif payout.state == "in_process":
                status = "reconciling"
            else:
                return None
            lines = credit.invoice_line_ids.filtered(lambda l: l.display_type == "product")
            if sum(lines.mapped("price_total")) != payout.amount:
                return None
            for line in lines:
                sale = line.sale_line_ids
                if (len(sale) != 1 or sale.order_id != order
                        or sale not in original.invoice_line_ids.sale_line_ids
                        or not line.price_total.is_integer() or line.price_total < 0):
                    return None
                entries.append(RefundHistoryEntry(
                    reference_key=f"account.payment:{payout.id}:line:{line.id}",
                    payment_source_key=f"account.payment:{source.id}",
                    line_ref=OrderLineRef("sales", order.id, sale.id),
                    status=status, refund_amount=int(line.price_total),
                ))
        return tuple(entries)

    @api.model
    def _collect_invoices(self, order: Any, receipts: list[tuple[int, int]] | None = None) -> SalesCollection:
        unknown = SalesCollection("unknown", None)
        invoices = order.invoice_ids.filtered(
            lambda inv: inv.move_type == "out_invoice" and inv.state != "cancel"
        )
        invoices.check_access("read")
        if not invoices:
            return unknown
        total = outstanding = 0
        if receipts is None:
            receipts = []
        for inv in invoices:
            if (inv.state != "posted" or inv.payment_state not in ("paid", "partial", "not_paid")
                    or inv.company_id != order.company_id or inv.currency_id != order.currency_id
                    or not inv.amount_total.is_integer() or not inv.amount_residual.is_integer()):
                return unknown
            # Không gán toàn bộ tiền của hóa đơn gộp cho một đơn.
            for line in inv.invoice_line_ids.filtered(lambda row: row.display_type == "product"):
                if line.sale_line_ids.order_id != order:
                    return unknown
            total += int(inv.amount_total)
            outstanding += int(inv.amount_residual)
            payments = inv.matched_payment_ids | inv.reconciled_payment_ids
            payments.check_access("read")
            for payment in payments:
                if (payment.state != "paid" or payment.payment_type != "inbound"
                        or payment.company_id != order.company_id
                        or payment.currency_id != order.currency_id
                        or payment.invoice_ids != inv or not payment.amount.is_integer()):
                    return unknown
                receipts.append((payment.id, int(payment.amount)))
        return reconcile_sales_collection(
            invoice_total=total, outstanding=outstanding, receipts=tuple(receipts),
            evidence_complete=total == order.amount_total,
        )

    @api.model
    def _read_sale_lines(self, source: OrderSource, order_id: int) -> Any:
        if source not in ("sales", "pos") or type(order_id) is not int or order_id <= 0:
            raise ValidationError("Nguồn đơn hàng hoặc ID đơn hàng không hợp lệ.")
        sales = source == "sales"
        model = "sale.order" if sales else "pos.order"
        states = ["sale"] if sales else ["paid", "done"]
        try:
            order = self.env[model].search([
                ("id", "=", order_id),
                ("company_id", "=", self.env.company.id),
                ("state", "in", states),
            ], limit=1)
            if not order or (not sales and order.is_refund):
                raise NotFoundError("Không tìm thấy đơn hàng trong phạm vi được xem.")
            if order.currency_id.name != "VND":
                raise ValidationError("Chỉ hỗ trợ đơn hàng tính bằng VND.")
            lines = order.order_line if sales else order.lines
            lines.check_access("read")
            if sales:
                return lines.filtered(
                    lambda line: not line.display_type and not line.is_downpayment
                    and line.product_id and line.product_uom_qty > 0
                    # sale_loyalty is optional. Discount lines are not returnable goods.
                    and not (line.price_total < 0 and getattr(line, "reward_id", False))
                )
            return lines.filtered(
                lambda line: line.qty > 0 and not line.refunded_orderline_id
            )
        except AccessError as exc:
            raise PermissionDeniedError("Không có quyền đọc đơn hàng.") from exc

    @api.model
    def _session(self) -> OrderReadSession:
        return OrderReadSession(
            user_id=self.env.uid, company_id=self.env.company.id,
            is_authenticated=not self.env.user._is_public(), reader=self._read_order_lines,
            snapshot_reader=self._snapshot,
        )

    @api.model
    def _snapshot(self, session: SessionContext, source: OrderSource, order_id: int) -> OrderSnapshot:
        if source == "sales":
            return self._sales_snapshot(session, order_id)
        lines = self._read_order_lines(session, source, order_id)
        try:
            return self._pos_snapshot(self.env["pos.order"].browse(order_id), lines)
        except AccessError as exc:
            raise PermissionDeniedError("Không có quyền xem giao dịch POS.") from exc

    @api.model
    def _with_pos_deliveries(
        self, order: Any, lines: tuple[OrderLineData, ...]
    ) -> tuple[OrderLineData, ...]:
        """Chỉ xác nhận khi phiếu kho khớp đủ số bán của cùng sản phẩm."""
        moves = order.picking_ids.move_ids
        moves.check_access("read")
        delivered = {}
        for product in order.lines.product_id:
            sold = order.lines.filtered(lambda item: item.product_id == product)
            outgoing = moves.filtered(
                lambda move: move.product_id == product and move.state == "done"
                and move.location_dest_id.usage == "customer"
                and move.location_id.usage == "internal" and not move.origin_returned_move_id
            )
            if not outgoing or any(move.product_uom != product.uom_id for move in outgoing):
                continue
            if all(item.qty > 0 for item in sold) and sum(outgoing.mapped("quantity")) == sum(sold.mapped("qty")):
                delivered.update({item.id: int(item.qty) for item in sold})
        return tuple(
            replace(line, delivered_qty=delivered.get(line.line_ref.line_id)) for line in lines
        )

    @api.model
    def _pos_snapshot(self, order: Any, lines: tuple[OrderLineData, ...]) -> OrderSnapshot:
        payments = order.payment_ids
        payments.check_access("read")
        complete = (
            order.amount_total.is_integer() and order.amount_paid.is_integer()
            and (bool(payments) or order.amount_total == 0)
            and all(p.amount.is_integer() and p.payment_status in (False, "done")
                    and p.payment_method_id.type in ("cash", "bank", "pay_later")
                    for p in payments)
        )
        transactions = tuple(
            PosPayment(p.id, int(p.amount), p.is_change, p.payment_method_id.type == "pay_later")
            for p in payments
        ) if complete else ()
        collection = reconcile_pos_collection(
            order_total=int(order.amount_total), amount_paid=int(order.amount_paid),
            payments=transactions, evidence_complete=complete,
        )
        collected = collection.total_collected_amount
        missing = []
        evidence = []
        source_key = None
        if collected is None:
            missing.append("Chưa xác định tiền đã thu tại quầy.")
        else:
            if (collected in (0, order.amount_total)
                    and sum(line.discounted_line_amount for line in lines) == order.amount_total):
                lines = tuple(replace(
                    line, amount_status="known",
                    net_paid_amount=line.discounted_line_amount if collected else 0,
                ) for line in lines)
            receipts = [p for p in transactions if not p.is_change and not p.is_deferred]
            if len(receipts) == 1 and collected and lines and lines[0].amount_status == "known":
                source_key = f"pos.payment:{receipts[0].payment_id}"
                evidence.extend(
                    PaymentEvidence(source_key, collected, "known", line.net_paid_amount, True, line.line_ref)
                    for line in lines
                )
            elif collected:
                missing.append("Chưa phân bổ giao dịch POS cho từng dòng.")
                if not any(p.is_change for p in transactions):
                    evidence.extend(
                        PaymentEvidence(f"pos.payment:{p.payment_id}", p.amount, "known", None, True)
                        for p in receipts
                    )
        history = self._pos_refunds(order, lines, source_key)
        if history is None:
            missing.append("Cần đối chiếu phiếu trả hàng POS.")
        return OrderSnapshot(
            source="pos", order_id=order.id, order_name=order.name,
            company_id=order.company_id.id, partner_id=order.partner_id.id or None,
            purchased_at=order.date_order.replace(tzinfo=UTC) if order.date_order else None,
            received_at=None, lines=lines, payments=tuple(evidence),
            total_collected_amount=collected, collected_status=collection.collected_status,
            refund_history=history or (), refund_history_status="unknown" if history is None else "known",
            already_refunded_amount=None if history is None else sum(e.refund_amount for e in history),
            pending_refund_amount=None if history is None else 0,
            missing_data=tuple(missing),
        )

    @api.model
    def _pos_refunds(
        self, order: Any, lines: tuple[OrderLineData, ...], source_key: str | None
    ) -> tuple[RefundHistoryEntry, ...] | None:
        by_id = {line.line_ref.line_id: line for line in lines}
        returns = self._pos_return_lines(list(by_id))
        entries = []
        totals: dict[int, int] = {}
        released: dict[int, int] = {}
        for refund in returns.order_id:
            payouts = refund.payment_ids
            payouts.check_access("read")
            if (not source_key or not refund.is_refund or refund.currency_id != order.currency_id
                    or refund.amount_total >= 0 or refund.amount_paid != refund.amount_total
                    or sum(payouts.mapped("amount")) != refund.amount_total
                    or any(p.amount >= 0 or p.is_change or p.payment_status not in (False, "done")
                           or p.payment_method_id.type not in ("cash", "bank") for p in payouts)):
                return None
            total = 0
            for row in refund.lines:
                original = row.refunded_orderline_id
                amount = abs(row.price_subtotal_incl)
                if (original.id not in by_id or row.product_id != original.product_id
                        or row.qty >= 0 or not amount.is_integer()):
                    return None
                line = by_id[original.id]
                total += int(amount)
                totals[original.id] = totals.get(original.id, 0) + int(amount)
                if order.sudo().refund_vouchers:
                    # D21a: only restore credit evidenced by this exact POS refund.
                    links = self.env["refund.case.line"].sudo().search([
                        ("pos_line_id", "=", original.id), ("case_id.pos_refund_id", "=", refund.id),
                        ("company_id", "=", order.company_id.id),
                    ])
                    if len(links) == 1 and self._ticket_paid(links.case_id):
                        evidence = links.case_id._line_evidence(links)
                        promo = evidence.get("promotion") or {}
                        if promo and evidence["calculation"]["refund_amount"] == amount:
                            released[original.id] = released.get(original.id, 0) + max(
                                0, -(promo.get("adjustment") or 0)
                            )
                if (line.net_paid_amount is None or
                        totals[original.id] > line.net_paid_amount + released.get(original.id, 0)):
                    return None
                entries.append(RefundHistoryEntry(
                    reference_key=f"pos.order.line:{row.id}", payment_source_key=source_key,
                    line_ref=line.line_ref, status="refunded", refund_amount=int(amount),
                ))
            if total != -refund.amount_total:
                return None
        return tuple(entries)

    @api.model
    def _pos_return_lines(self, ids: list[int]) -> Any:
        return self.env["pos.order.line"].search([
            ("refunded_orderline_id", "in", ids),
            ("order_id.company_id", "=", self.env.company.id),
            ("order_id.state", "in", ["paid", "done"]),
        ])

    @api.model
    def _read_order_lines(
        self, session: SessionContext, source: OrderSource, order_id: int
    ) -> tuple[OrderLineData, ...]:
        if (session.user_id != self.env.uid or session.company_id != self.env.company.id
                or not self.env.user._is_internal()):
            raise PermissionDeniedError("Phiên không có quyền đọc đơn hàng.")
        try:
            lines = self._read_sale_lines(source, order_id)
            result = []
            for line in lines:
                returned, held = self._quantities(line)
                result.append(self._line_data(line, returned_qty=returned, held_qty=held))
            if source == "pos" and lines:
                return self._with_pos_deliveries(lines[0].order_id, tuple(result))
            return tuple(result)
        except AccessError as exc:
            raise PermissionDeniedError("Không có quyền xem lịch sử trả hàng.") from exc

    @api.model
    def _credited_units(self, line: Any) -> tuple[int, int, int]:
        """Chỉ tính chứng từ hoàn đủ giá trị của từng chiếc trên đúng dòng bán."""
        units = pending = linked = 0
        for row in line.invoice_lines:
            credit = row.move_id
            if (credit.move_type != "out_refund" or credit.state != "posted"
                    or credit.payment_state not in ("paid", "in_payment") or credit.reversal_move_ids):
                continue
            if (row.sale_line_ids != line or row.product_id != line.product_id
                    or credit.company_id != line.company_id or credit.currency_id != line.currency_id
                    or line not in credit.reversed_entry_id.invoice_line_ids.sale_line_ids
                    or not row.product_uom_id or not line.product_uom_qty):
                continue
            qty = row.product_uom_id._compute_quantity(row.quantity, line.product_uom_id, round=False)
            full_value = line.currency_id.compare_amounts(
                row.price_total, line.price_total * qty / line.product_uom_qty
            ) == 0
            if qty > 0 and qty.is_integer() and row.price_total > 0 and (full_value or row.refund_stock_move_id):
                if row.refund_stock_move_id:
                    try:
                        row._check_refund_stock_move()
                    except OdooValidationError as error:
                        raise ValidationError(str(error)) from error
                    linked += int(qty)
                if credit.payment_state == "paid":
                    units += int(qty)
                else:
                    pending += int(qty)
        return units, pending, linked

    @api.model
    def _stock_return_moves(self, line: Any) -> Any:
        return self.env["stock.move"].search([
            ("company_id", "=", self.env.company.id), ("state", "=", "done"),
            ("origin_returned_move_id.sale_line_id", "=", line.id),
            ("location_id.usage", "=", "customer"),
        ])

    @api.model
    def _stock_returned_qty(self, line: Any, ticket_moves: Any) -> float:
        moves = self._stock_return_moves(line) - ticket_moves
        # Ticket đã hủy cũng có thể đã trả hàng lại cho khách.
        tickets = self.env["refund.case"].search([
            ("state", "in", ("closed", "cancelled")), "|", ("return_picking_id", "in", moves.picking_id.ids),
            ("added_picking_ids", "in", moves.picking_id.ids),
        ])
        closed = tickets.return_picking_id | tickets.added_picking_ids
        # Hàng bị từ chối đã bàn giao lại cho khách thì không tính là đã trả.
        return sum(
            move.product_uom._compute_quantity(move.quantity, line.product_uom_id, round=False)
            for move in moves
            if not (move.picking_id in closed and move.returned_move_ids.filtered(
                lambda m: m.state == "done" and m.location_dest_id.usage == "customer"
                and m.quantity == move.quantity
            ))
        )

    @api.model
    def _ticket_paid(self, case: Any) -> bool:
        return case.state == "paid" or (
            case.state in ("closed", "reopened") and any(
                json.loads(event.changes or "{}").get("state", {}).get("new") == "paid"
                for event in case.event_ids
            )
        )

    @api.model
    def _quantities(self, line: Any) -> tuple[float, int]:
        sales = line._name == "sale.order.line"
        company = self.env.company.id
        tickets = self.env["refund.case.line"].search([
            ("company_id", "=", company),
            ("sale_line_id" if sales else "pos_line_id", "=", line.id),
            ("case_id.state", "not in", ["draft", "verified", "cancelled"]),
        ])
        held = paid = 0
        ticket_moves = self.env["stock.move"]
        unlinked_receipt = False
        for ticket in tickets:
            case = ticket.case_id
            was_paid = self._ticket_paid(case)
            if sales and ticket.return_move_id and (was_paid or case.state != "closed"):
                # D17: chính phiếu kho này đã nằm trong phần giữ/đã chi của Ticket.
                try:
                    ticket._check_return_move()
                except OdooValidationError as error:
                    raise ValidationError(str(error)) from error
                if was_paid and ticket.eligible_qty != ticket.received_qty:
                    raise ValidationError("Cần đối chiếu số đã chi với số thực nhận.")
                # Đã chi kèm chứng từ hoàn: chiếc này được khớp theo chứng từ, không trừ ở đây.
                if not (was_paid and case.credit_id):
                    ticket_moves |= ticket.return_move_id
            if was_paid:
                if not ticket.eligible_qty:
                    raise ValidationError("Chưa xác định được số lượng đã hoàn tiền.")
                if not (case.credit_id or case.pos_refund_id):
                    paid += ticket.eligible_qty
            elif case.state != "closed":
                held += ticket.requested_qty
                unlinked_receipt |= bool(ticket.received_qty and not ticket.return_move_id)
        if sales:
            # Chiếc đã nhận có thể đang nằm trong một phiếu nhập chưa gắn: vừa là đã trả, vừa đang giữ.
            if unlinked_receipt and self._stock_return_moves(line) - ticket_moves:
                raise ValidationError("Cần gắn dòng nhập trả vào Ticket đã nhận hàng để tránh tính trùng.")
            returned = self._stock_returned_qty(line, ticket_moves)
            credited, pending, linked = self._credited_units(line)
            if ticket_moves and (credited or pending) and (
                ticket_moves & line.invoice_lines.refund_stock_move_id or credited + pending > linked
            ):
                raise ValidationError("Cần đối chiếu chứng từ hoàn tiền với dòng nhập trả của Ticket.")
            if (credited or pending or returned) and paid:
                raise ValidationError("Cần đối chiếu chứng từ hoàn tiền với Ticket đã chi.")
            # Không tự ghép hai chứng từ chỉ vì số lượng bằng nhau.
            if linked > returned:
                raise ValidationError("Chưa xác nhận được dòng nhập trả đã liên kết.")
            if returned > linked and credited + pending > linked and line.product_uom_qty > 1:
                raise ValidationError(
                    "Cần gắn dòng nhập trả vào chứng từ hoàn để tránh tính trùng. "
                    "Mở chứng từ hoàn và chọn “Gắn dòng nhập trả”."
                )
            if returned and line.product_uom_qty == 1:
                linked = min(1, credited + pending)
            returned = returned - linked + credited
            held += pending
        else:
            refunds = self._pos_return_lines([line.id])
            returned = -sum(refunds.mapped("qty"))
            if returned and paid:
                raise ValidationError("Cần đối chiếu phiếu trả POS với Ticket đã chi.")
        return returned + paid, held

    @api.model
    def _delivered_sales_qty(self, line: Any) -> float:
        # qty_delivered có thể đã trừ phiếu trả. Dùng lượng giao gốc để chỉ trừ một lần.
        outgoing = line.move_ids.filtered(
            lambda move: move.state == "done" and move.location_dest_id.usage == "customer"
            and not move.origin_returned_move_id and move.product_id == line.product_id
        )
        if not outgoing:
            return line.qty_delivered
        return sum(
            move.product_uom._compute_quantity(move.quantity, line.product_uom_id, round=False)
            for move in outgoing
        )

    @api.model
    def _line_data(
        self, line: Any, *, returned_qty: float, held_qty: float
    ) -> OrderLineData:
        """Chỉ tạo kết quả khi đã biết số lượng đã trả và đang xử lý."""
        sales = line._name == "sale.order.line"
        order = line.order_id
        return build_order_line(
            line_ref=OrderLineRef("sales" if sales else "pos", order.id, line.id),
            order_name=order.name,
            product_code=line.product_id.default_code or "",
            product_name=line.product_id.name,
            product_category=_refund_category(line.product_id),
            ordered_qty=line.product_uom_qty if sales else line.qty,
            delivered_qty=self._delivered_sales_qty(line) if sales else None,
            discounted_line_amount=line.price_total if sales else line.price_subtotal_incl,
            returned_qty=returned_qty,
            held_qty=held_qty,
        )
