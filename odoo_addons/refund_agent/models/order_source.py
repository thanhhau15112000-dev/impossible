"""Đọc các dòng đơn hàng theo quyền của người dùng Odoo hiện tại."""

import json
from typing import Any

from odoo import api, models
from odoo.exceptions import AccessError

from ..services.contracts import (
    NotFoundError, OrderLineData, OrderLineRef, OrderSource,
    PermissionDeniedError, SessionContext, ValidationError,
)
from ..services.refund_services import OrderReadSession
from ..services.order_lines import build_order_line


class RefundOrderSource(models.AbstractModel):
    _name = "refund.order.source"
    _description = "Đọc dòng đơn hàng Sales và POS"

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
        )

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
            return tuple(result)
        except AccessError as exc:
            raise PermissionDeniedError("Không có quyền xem lịch sử trả hàng.") from exc

    @api.model
    def _quantities(self, line: Any) -> tuple[float, int]:
        sales = line._name == "sale.order.line"
        company = self.env.company.id
        if sales:
            moves = self.env["stock.move"].search([
                ("company_id", "=", company), ("state", "=", "done"),
                ("origin_returned_move_id.sale_line_id", "=", line.id),
                ("location_id.usage", "=", "customer"),
            ])
            returned = sum(
                move.product_uom._compute_quantity(move.quantity, line.product_uom_id, round=False)
                for move in moves
            )
        else:
            refunds = self.env["pos.order.line"].search([
                ("refunded_orderline_id", "=", line.id),
                ("order_id.company_id", "=", company),
                ("order_id.state", "in", ["paid", "done"]),
            ])
            returned = -sum(refunds.mapped("qty"))

        tickets = self.env["refund.case.line"].search([
            ("company_id", "=", company),
            ("sale_line_id" if sales else "pos_line_id", "=", line.id),
            ("case_id.state", "not in", ["draft", "verified", "cancelled"]),
        ])
        held = paid = 0
        for ticket in tickets:
            case = ticket.case_id
            was_paid = case.state == "paid" or (
                case.state in ("closed", "reopened") and any(
                    json.loads(event.changes or "{}").get("state", {}).get("new") == "paid"
                    for event in case.event_ids
                )
            )
            if was_paid:
                if not ticket.eligible_qty:
                    raise ValidationError("Chưa xác định được số lượng đã hoàn tiền.")
                paid += ticket.eligible_qty
            elif case.state != "closed":
                held += ticket.requested_qty
        # Chưa có liên kết Ticket với phiếu trả để loại trừ trường hợp tính hai lần.
        if returned and (paid or held):
            raise ValidationError("Cần đối chiếu phiếu trả hàng với Ticket của dòng này.")
        return returned + paid, held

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
            ordered_qty=line.product_uom_qty if sales else line.qty,
            delivered_qty=line.qty_delivered if sales else None,
            discounted_line_amount=line.price_total if sales else line.price_subtotal_incl,
            returned_qty=returned_qty,
            held_qty=held_qty,
        )
