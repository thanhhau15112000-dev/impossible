from dataclasses import replace
from unittest.mock import patch

from odoo import Command, fields
from odoo.exceptions import ValidationError as OdooValidationError
from odoo.tests import TransactionCase, tagged

from ..services import NotFoundError, PermissionDeniedError, ValidationError, read_order_lines, read_order_snapshot


@tagged("post_install", "-at_install")
class TestOrderSource(TransactionCase):
    def setUp(self) -> None:
        super().setUp()
        self.vnd = self.env.ref("base.VND")
        self.vnd.active = True
        self.session = self.env["refund.order.source"]._session()
        categories = self.env["product.category"]
        parent = categories.create({"name": "Góc Setup"})
        category = categories.create({"name": "Chuột", "parent_id": parent.id})
        product = self.env["product.product"].create({"name": "H05 Mouse", "categ_id": category.id})
        self.order = self.env["sale.order"].create({
            "partner_id": self.env.user.partner_id.id,
            "pricelist_id": self.env["product.pricelist"].create({
                "name": "H05 VND", "currency_id": self.vnd.id,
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
        self.assertEqual(lines[0].product_category, "thuong")
        with self.assertRaises(PermissionDeniedError):
            read_order_lines(replace(self.session, company_id=-1), "sales", self.order.id)
        with self.assertRaises(ValidationError):
            read_order_lines(self.session, "sales", True)

    def test_category_requires_evidence(self) -> None:
        product = self.order.order_line[1].product_id
        for name, expected in (("Tai nghe", None), ("in_ear", "in_ear"), ("Khác", None)):
            product.categ_id.name = name
            lines = read_order_lines(self.session, "sales", self.order.id)
            self.assertEqual(lines[0].product_category, expected)

    def test_sales_history_before_delivery(self) -> None:
        reader = self.env["refund.order.source"]
        self.assertEqual(reader._read_sales_history(self.order.id), (None, ()))
        with self.assertRaises(PermissionDeniedError):
            reader.with_user(self.env.ref("base.public_user"))._read_sales_history(self.order.id)
        with self.assertRaises(ValidationError):
            reader._read_sales_history(False)

    def test_sales_collection(self) -> None:
        reader = self.env["refund.order.source"]
        snapshot = read_order_snapshot(self.session, "sales", self.order.id)
        self.assertIsNone(snapshot.total_collected_amount)
        self.assertIsNone(snapshot.received_at)
        with self.assertRaises(PermissionDeniedError):
            read_order_snapshot(replace(self.session, company_id=-1), "sales", self.order.id)
        self.assertIsNone(reader._read_sales_collection(self.order.id).total_collected_amount)
        with self.assertRaises(PermissionDeniedError):
            reader.with_user(self.env.ref("base.public_user"))._read_sales_collection(self.order.id)
        invoice = self.order._create_invoices()
        self.assertIsNone(reader._read_sales_collection(self.order.id).total_collected_amount)
        invoice.action_post()
        result = reader._read_sales_collection(self.order.id)
        self.assertEqual(result.collected_status, "known")
        self.assertEqual(result.total_collected_amount, 0)
        snapshot = read_order_snapshot(self.session, "sales", self.order.id)
        self.assertEqual(snapshot.total_collected_amount, 0)
        self.assertEqual(snapshot.already_refunded_amount, 0)
        self.assertTrue(all(line.net_paid_amount == 0 for line in snapshot.lines))

    def test_pos_collection(self) -> None:
        sales = self.env["account.journal"].create({
            "name": "H05 Sales", "type": "sale", "code": "H05S", "currency_id": self.vnd.id,
        })
        config = self.env["pos.config"].create({"name": "H05 POS", "journal_id": sales.id})
        deferred = self.env["pos.payment.method"].create({
            "name": "H05 pay later", "split_transactions": True, "journal_id": False,
        })
        journal = self.env["account.journal"].create({
            "name": "H05 Cash", "type": "cash", "code": "H05C", "currency_id": self.vnd.id,
        })
        cash = self.env["pos.payment.method"].create({
            "name": "H05 Cash", "journal_id": journal.id,
        })
        config.payment_method_ids = [Command.set([cash.id, deferred.id])]
        session = self.env["pos.session"].create({"config_id": config.id})
        session.action_pos_session_open()
        for method, expected in [(deferred, 0), (cash, 890000)]:
            order = self.env["pos.order"].create({
                "session_id": session.id, "partner_id": self.order.partner_id.id,
                "amount_tax": 0, "amount_total": 890000, "amount_paid": 0, "amount_return": 0,
                "lines": [Command.create({
                    "product_id": self.order.order_line[1].product_id.id,
                    "qty": 1, "price_unit": 890000, "tax_ids": [Command.clear()],
                    "price_subtotal": 890000, "price_subtotal_incl": 890000,
                })],
            })
            with self.assertRaises(NotFoundError):
                read_order_snapshot(self.session, "pos", order.id)
            order.add_payment({
                "pos_order_id": order.id,
                "amount": 890000, "payment_method_id": method.id,
                "payment_date": fields.Datetime.now(),
            })
            order.action_pos_order_paid()
            snapshot = read_order_snapshot(self.session, "pos", order.id)
            self.assertIsNone(snapshot.lines[0].delivered_qty)
            order._create_order_picking()
            delivered = read_order_snapshot(self.session, "pos", order.id)
            self.assertEqual(delivered.lines[0].delivered_qty, 1)
            self.assertEqual(snapshot.total_collected_amount, expected)
            self.assertEqual(snapshot.lines[0].net_paid_amount, expected)
            self.assertEqual(snapshot.lines[0].product_category, "thuong")
            self.assertEqual(snapshot.already_refunded_amount, 0)
            self.assertIsNotNone(snapshot.purchased_at)

    def test_sales_return_and_credit_overlap(self) -> None:
        reader = self.env["refund.order.source"]
        line = self.order.order_line[1]
        with patch.object(type(reader), "_stock_returned_qty", return_value=1):
            for credit, expected in [
                ((0, 0, 0), (1, 0)),
                ((1, 0, 1), (1, 0)),
                ((0, 1, 1), (0, 1)),
            ]:
                with patch.object(type(reader), "_credited_units", return_value=credit):
                    self.assertEqual(reader._quantities(line), expected)
            with patch.object(type(reader), "_credited_units", return_value=(1, 0, 0)):
                with self.assertRaises(ValidationError):
                    reader._quantities(line)

    def test_ticket_matches_only_its_own_stock_return(self) -> None:
        sale = self.order.order_line[1]
        sale.product_uom_qty = 1
        outgoing = sale.move_ids.filtered(lambda m: m.state != "cancel")[:1]
        outgoing.quantity = 1
        outgoing.picked = True
        outgoing._action_done()
        move = self.env["stock.move"].create({
            "product_id": sale.product_id.id, "product_uom_qty": 1,
            "product_uom": sale.product_uom_id.id, "origin_returned_move_id": outgoing.id,
            "location_id": outgoing.location_dest_id.id, "location_dest_id": outgoing.location_id.id,
        })
        move._action_confirm()
        move.quantity = 1
        move.picked = True
        move._action_done()
        case = self.env["refund.case"].create({
            "verification_method": "invoice", "verified_by_id": self.env.uid,
            "verified_at": fields.Datetime.now(),
            "line_vals": {"sale_line_id": sale.id, "requested_qty": 1, "received_qty": 1},
        })
        case._transition_state("draft", "verified")
        case._transition_state("verified", "waiting_return")
        reader = self.env["refund.order.source"]
        # Thiếu liên kết: không tự ghép theo số lượng trùng nhau.
        with self.assertRaises(ValidationError):
            read_order_lines(self.session, "sales", self.order.id)
        case.line_id.return_move_id = move
        line = read_order_lines(self.session, "sales", self.order.id)[0]
        self.assertEqual((line.returned_qty, line.held_qty), (0, 1))
        with self.assertRaises(OdooValidationError):
            case.line_id.sale_line_id = self.order.order_line[2]
        # Chiếc đã trả trước đó và chiếc đang yêu cầu là hai chiếc độc lập.
        case.line_id.write({"return_move_id": False, "received_qty": 0})
        sale.product_uom_qty = 2
        self.assertEqual(reader._quantities(sale), (1, 1))

    def _deliver_and_pay(self):
        """Giao và thu đủ đơn mẫu, trả về dòng bán mua 2 giá 200.000đ."""
        for move in self.order.picking_ids.move_ids:
            move.quantity = move.product_uom_qty
            move.picked = True
        self.order.picking_ids.move_ids._action_done()
        invoice = self.order._create_invoices()
        invoice.action_post()
        self._pay(invoice)
        return self.order.order_line[2], invoice

    def _pay(self, move) -> None:
        self.env["account.payment.register"].with_context(
            active_model="account.move", active_ids=move.ids,
        ).create({})._create_payments()

    def _return_one(self, sale):
        outgoing = sale.move_ids.filtered(lambda m: m.location_dest_id.usage == "customer")
        move = self.env["stock.move"].create({
            "product_id": sale.product_id.id, "product_uom_qty": 1,
            "product_uom": sale.product_uom_id.id, "origin_returned_move_id": outgoing.id,
            "location_id": outgoing.location_dest_id.id, "location_dest_id": outgoing.location_id.id,
        })
        move._action_confirm()
        move.quantity = 1
        move.picked = True
        move._action_done()
        return move

    def test_received_ticket_without_link_stops(self) -> None:
        sale, _invoice = self._deliver_and_pay()
        case = self.env["refund.case"].create({
            "verification_method": "invoice", "verified_by_id": self.env.uid,
            "verified_at": fields.Datetime.now(),
            "line_vals": {"sale_line_id": sale.id, "requested_qty": 1, "received_qty": 1},
        })
        case._transition_state("draft", "verified")
        case._transition_state("verified", "waiting_return")
        move = self._return_one(sale)
        # Mua 2: nếu không dừng thì một chiếc bị tính cả đã trả lẫn đang giữ.
        with self.assertRaisesRegex(ValidationError, "gắn dòng nhập trả vào Ticket"):
            read_order_lines(self.session, "sales", self.order.id)
        case.line_id.return_move_id = move
        line = read_order_lines(self.session, "sales", self.order.id)[1]
        self.assertEqual((line.returned_qty, line.held_qty), (0, 1))

    def test_match_return_on_posted_credit_note(self) -> None:
        sale, invoice = self._deliver_and_pay()
        move = self._return_one(sale)
        credit = invoice._reverse_moves([{"invoice_date": fields.Date.today()}])
        credit.invoice_line_ids = [
            Command.update(row.id, {"quantity": 1}) if row.sale_line_ids == sale
            else Command.delete(row.id) for row in credit.invoice_line_ids
        ]
        credit.action_post()
        self._pay(credit)
        with self.assertRaisesRegex(ValidationError, "Gắn dòng nhập trả"):
            read_order_lines(self.session, "sales", self.order.id)

        clerk = self.env["res.users"].with_context(no_reset_password=True).create({
            "name": "H05 kế toán", "login": "h05_clerk",
            "group_ids": [Command.set([self.env.ref(name).id for name in (
                "base.group_user", "account.group_account_invoice", "stock.group_stock_user",
            )])],
        })
        action = credit.with_user(clerk).action_match_return_moves()
        rows = self.env["account.move.line"].with_user(clerk).search(action["domain"])
        self.assertEqual(rows.sale_line_ids, sale)
        other = self._return_one(self.order.order_line[1])
        with self.assertRaises(OdooValidationError):
            rows.write({"refund_stock_move_id": other.id})
        rows.write({"refund_stock_move_id": move.id})
        self.assertEqual(credit.state, "posted")
        line = read_order_lines(self.session, "sales", self.order.id)[1]
        self.assertEqual((line.returned_qty, line.held_qty), (1, 0))

    def test_ticket_progress(self) -> None:
        case = self.env["refund.case"].create({
            "verification_method": "invoice", "verified_by_id": self.env.uid,
            "verified_at": fields.Datetime.now(),
            "line_vals": {
                "sale_line_id": self.order.order_line[1].id,
                "requested_qty": 1, "reason_code": "other",
            },
        })
        for state, held in [("draft", 0), ("verified", 0), ("waiting_return", 1),
                            ("cancelled", 0)]:
            if state != "draft":
                case._transition_state(case.state, state, reason="H05 test")
            lines = read_order_lines(self.session, "sales", self.order.id)
            self.assertEqual([line.held_qty for line in lines], [held, 0])
