from dataclasses import replace

from odoo import Command
from odoo.tests import TransactionCase, tagged

from ..services import PermissionDeniedError, ValidationError, read_order_lines


@tagged("post_install", "-at_install")
class TestOrderSource(TransactionCase):
    def setUp(self) -> None:
        super().setUp()
        self.session = self.env["refund.order.source"]._session()
        product = self.env["product.product"].create({"name": "H05 Mouse"})
        self.order = self.env["sale.order"].create({
            "partner_id": self.env.user.partner_id.id,
            "pricelist_id": self.env["product.pricelist"].create({
                "name": "H05 VND", "currency_id": self.env.ref("base.VND").id,
            }).id,
            "order_line": [
                Command.create({"display_type": "line_note", "name": "Ghi chú"}),
                *[Command.create({
                    "product_id": product.id, "product_uom_qty": 2, "price_unit": price,
                    "tax_ids": [Command.clear()],
                }) for price in (100000, 200000)],
            ],
        })
        self.order.action_confirm()

    def test_lines_and_permissions(self) -> None:
        lines = read_order_lines(self.session, "sales", self.order.id)
        self.assertEqual([line.discounted_line_amount for line in lines], [200000, 400000])
        self.assertNotEqual(lines[0].line_ref, lines[1].line_ref)
        self.assertIsNone(lines[0].net_paid_amount)
        with self.assertRaises(PermissionDeniedError):
            read_order_lines(replace(self.session, company_id=-1), "sales", self.order.id)
        with self.assertRaises(ValidationError):
            read_order_lines(self.session, "sales", True)

    def test_ticket_progress(self) -> None:
        case = self.env["refund.case"].create({"line_vals": {
            "sale_line_id": self.order.order_line[1].id,
            "requested_qty": 1, "reason_code": "other",
        }})
        for state, held in [("draft", 0), ("verified", 0), ("waiting_return", 1),
                            ("cancelled", 0)]:
            if state != "draft":
                case._transition_state(case.state, state, reason="H05 test")
            lines = read_order_lines(self.session, "sales", self.order.id)
            self.assertEqual([line.held_qty for line in lines], [held, 0])
