from datetime import timedelta
from unittest.mock import patch
from dataclasses import replace

from odoo import Command, fields
from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged

from ..services import NotFoundError, PermissionDeniedError, ValidationError, read_order_lines, read_order_snapshot


@tagged("post_install", "-at_install")
class TestOrderSource(TransactionCase):
    def setUp(self) -> None:
        super().setUp()
        self.session = self.env["refund.order.source"]._session()
        categories = self.env["product.category"]
        parent = categories.create({"name": "Góc Setup"})
        category = categories.create({"name": "Chuột", "parent_id": parent.id})
        product = self.env["product.product"].create({"name": "H05 Mouse", "categ_id": category.id})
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
        config = self.env["pos.config"].create({"name": "H05 POS"})
        deferred = self.env["pos.payment.method"].create({
            "name": "H05 pay later", "split_transactions": True, "journal_id": False,
        })
        journal = self.env["account.journal"].create({
            "name": "H05 Cash", "type": "cash", "code": "H05C",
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

    def _otp_case(self):
        self.env.user.write({"group_ids": [Command.link(self.env.ref("refund_agent.group_refund_intake").id)]})
        self.order.partner_id.email = "otp-test@localhost.test"
        return self.env["refund.case"].create({"line_vals": {
            "sale_line_id": self.order.order_line[1].id,
            "requested_qty": 1, "reason_code": "wrong_item",
        }})

    def test_otp_success_and_stale_ticket(self) -> None:
        case = self._otp_case()
        revision = case.version
        with patch.object(type(case), "_deliver_code") as send:
            case.action_send_otp(revision)
            email, code = send.call_args.args
            self.assertEqual(email, self.order.partner_id.email)
            self.assertEqual(len(code), 6)
            self.assertGreater(case.action_send_otp(revision)["wait"], 0)
            send.assert_called_once()
        wrong = "000000" if code != "000000" else "111111"
        self.assertIn("4 lần", case.action_verify_otp(revision, wrong)["error"])
        self.assertEqual(case.state, "draft")
        self.assertTrue(case.action_verify_otp(revision, code)["verified"])
        self.assertEqual(case.state, "verified")
        self.assertEqual(case.verification_method, "OTP qua email")
        with self.assertRaisesRegex(UserError, "đã thay đổi"):
            case.action_verify_otp(revision, code)
        wizard = self.env["refund.flow"].create({
            "case_id": case.id, "step": "reserve", "revision": case.version,
        })
        with self.assertRaisesRegex(UserError, "xác nhận giao hàng"):
            wizard.action_apply()
        self.assertEqual(case.state, "verified")

    def test_otp_lockout_expiry_resend_and_address_change(self) -> None:
        case = self._otp_case()
        rev = case.version
        with patch.object(type(case), "_deliver_code") as send:
            case.action_send_otp(rev)
            code = send.call_args.args[1]
            row = case._otp_context(rev)[3]
            self.assertNotEqual(row.digest, code)
            wrong = "111111" if code == "000000" else "000000"
            for _ in range(5):
                self.assertIn("error", case.action_verify_otp(rev, wrong))
            self.assertFalse(row.digest)
            self.assertIn("error", case.action_verify_otp(rev, code))
            row.sent_at -= timedelta(seconds=61)
            case.action_send_otp(rev)
            current = send.call_args.args[1]
            self.assertEqual(row.attempts, 0)
            row.sent_at -= timedelta(minutes=5)
            self.assertIn("error", case.action_verify_otp(rev, current))
            case.action_send_otp(rev)
            current = send.call_args.args[1]
            self.order.partner_id.email = "another@localhost.test"
            self.assertIn("error", case.action_verify_otp(rev, current))
            self.order.partner_id.email = False
            with self.assertRaisesRegex(UserError, "email hợp lệ"):
                case.action_send_otp(rev)
        self.assertEqual(case.state, "draft")
