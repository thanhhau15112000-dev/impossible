from datetime import timedelta
from unittest.mock import patch
from dataclasses import replace

from odoo import Command, fields
from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged

from ..services.settlement import SettlementState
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

    def test_ticket_progress(self) -> None:
        case = self.env["refund.case"].create({"line_vals": {
            "sale_line_id": self.order.order_line[1].id,
            "requested_qty": 1, "reason_code": "other",
        }})
        for state, held in [("draft", 0), ("verified", 1), ("waiting_return", 1),
                            ("cancelled", 0)]:
            if state != "draft":
                case._transition_state(case.state, state, reason="H05 test")
            lines = read_order_lines(self.session, "sales", self.order.id)
            self.assertEqual([line.held_qty for line in lines], [held, 0])

    def test_quantity_held_until_goods_and_payout_clear(self) -> None:
        case = self.env["refund.case"].create({"line_vals": {
            "sale_line_id": self.order.order_line[1].id,
            "requested_qty": 1, "reason_code": "damaged",
        }})
        case._transition_state("draft", "verified")
        case._transition_state("verified", "waiting_return")
        case.line_id.received_qty = 1
        case._transition_state("waiting_return", "inspected")
        for state in (
            SettlementState(shop_holds_item=True),
            SettlementState(payout="pending", handoff_confirmed=True),
            SettlementState(payout="reconciling", handoff_confirmed=True),
        ):
            with self.assertRaises(UserError):
                case._transition_state("inspected", "closed", settlement=state)
            self.assertEqual(read_order_lines(self.session, "sales", self.order.id)[0].held_qty, 1)
        case._transition_state("inspected", "closed", settlement=SettlementState(handoff_confirmed=True))
        self.assertEqual(read_order_lines(self.session, "sales", self.order.id)[0].held_qty, 0)

    def test_paid_unit_remains_unavailable_after_close(self) -> None:
        case = self.env["refund.case"].create({"line_vals": {
            "sale_line_id": self.order.order_line[1].id,
            "requested_qty": 1, "reason_code": "damaged",
        }})
        case.line_id.eligible_qty = 1
        for state in ("verified", "waiting_return", "inspected", "waiting_confirm",
                      "waiting_approval", "approved"):
            case._transition_state(case.state, state)
        for status in ("pending", "reconciling"):
            settlement = SettlementState(payout=status)
            with self.assertRaises(UserError):
                case._transition_state("approved", "paid", settlement=settlement)
            with self.assertRaises(UserError):
                case._transition_state("approved", "cancelled", reason="Test", settlement=settlement)
        success = SettlementState(payout="succeeded")
        case._transition_state("approved", "paid", settlement=success)
        case._transition_state("paid", "closed", settlement=success)
        item = read_order_lines(self.session, "sales", self.order.id)[0]
        self.assertEqual((item.returned_qty, item.held_qty), (1, 0))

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

    def test_verified_ticket_holds_quantity(self) -> None:
        def draft(qty):
            return self.env["refund.case"].create({"line_vals": {
                "sale_line_id": self.order.order_line[1].id,
                "requested_qty": qty, "reason_code": "damaged",
            }})

        def deliver():
            for move in self.order.picking_ids.move_ids:
                move.quantity = move.product_uom_qty
                move.picked = True
            self.order.picking_ids.with_context(skip_sms=True, skip_backorder=True).button_validate()

        self.order.order_line[1].product_id.is_storable = False
        deliver()
        first, second, third = draft(1), draft(2), draft(1)
        first._mark_order_verified(self.order, fields.Datetime.now())
        item = read_order_lines(self.session, "sales", self.order.id)[0]
        self.assertEqual(item.held_qty, 1)
        with self.assertRaisesRegex(UserError, "yêu cầu trả khác"):
            second._mark_order_verified(self.order, fields.Datetime.now())
        third._mark_order_verified(self.order, fields.Datetime.now())
        self.assertEqual(third.state, "verified")
        # Ticket đang giữ không tự chặn mình.
        line = first.line_id
        self.assertEqual(line._own_hold(line.sale_line_id.id), 1)

    def test_staff_cancel_releases_quantity(self) -> None:
        self.env.user.write({"group_ids": [Command.link(self.env.ref("refund_agent.group_refund_intake").id)]})

        def case_in(*states):
            case = self.env["refund.case"].create({"line_vals": {
                "sale_line_id": self.order.order_line[1].id,
                "requested_qty": 1, "reason_code": "damaged",
            }})
            for state in states:
                case._transition_state(case.state, state)
            return case

        def cancel(case, note):
            self.env["refund.flow"].create({
                "case_id": case.id, "step": "cancel", "revision": case.version, "decision_note": note,
            }).action_apply()

        case = case_in("verified")
        self.assertTrue(case.can_cancel)
        with self.assertRaisesRegex(UserError, "lý do"):
            cancel(case, "   ")
        cancel(case, "Khách đổi ý")
        self.assertEqual(case.state, "cancelled")
        self.assertIn("Khách đổi ý", case.event_ids.mapped("reason"))
        self.assertEqual(read_order_lines(self.session, "sales", self.order.id)[0].held_qty, 0)
        with self.assertRaises(UserError):
            cancel(case, "Lần hai")

        received = case_in("verified", "waiting_return")
        received.line_id.received_qty = 1
        self.assertFalse(received.can_cancel)
        with self.assertRaisesRegex(UserError, "Không thể hủy"):
            cancel(received, "Muộn")
