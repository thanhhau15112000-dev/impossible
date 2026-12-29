from datetime import timedelta
from dataclasses import replace
from unittest.mock import patch

from odoo import Command, fields
from odoo.exceptions import UserError
from odoo.exceptions import ValidationError as OdooValidationError
from odoo.tests import TransactionCase, tagged

from ..services.settlement import SettlementState
from ..services import NotFoundError, PermissionDeniedError, ValidationError, read_order_lines, read_order_snapshot

# Kho đã kiểm xong một chiếc và đủ điều kiện hoàn.
INSPECTED = {
    "received_qty": 1, "eligible_qty": 1, "inspection_state": "inspected", "condition_code": "loi_nsx",
}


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

    def test_discount_reward_is_not_a_returnable_product(self) -> None:
        discount = self.order.order_line[-1]
        discount.price_unit = -10000
        with self.assertRaises(ValidationError):
            read_order_lines(self.session, "sales", self.order.id)
        # Emulate optional sale_loyalty metadata without requiring the addon.
        reward = property(lambda line: line.id == discount.id)
        with patch.object(type(discount), "reward_id", reward, create=True):
            lines = read_order_lines(self.session, "sales", self.order.id)
            self.assertEqual([line.line_ref.line_id for line in lines], [self.order.order_line[1].id])
            self.assertEqual(self.order.amount_total, 180000)
            self.assertIsNone(lines[0].net_paid_amount)
            discount.price_unit = 0
            self.assertEqual(len(read_order_lines(self.session, "sales", self.order.id)), 2)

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
        # Demo khóa dòng bán sau khi xác minh; liên kết vẫn phải khớp số thực nhận.
        with self.assertRaises(UserError):
            case.line_id.sale_line_id = self.order.order_line[2]
        with self.assertRaises(OdooValidationError):
            case.line_id.received_qty = 2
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

        # Liên kết không còn khớp dữ liệu kho: dịch vụ báo bằng lỗi của hợp đồng đọc đơn.
        mismatch = OdooValidationError("Phiếu trả phải khớp dòng bán, sản phẩm và số lượng.")
        with patch.object(type(rows), "_check_refund_stock_move", side_effect=mismatch), \
                self.assertRaisesRegex(ValidationError, "phải khớp"):
            read_order_lines(self.session, "sales", self.order.id)

    def _verified(self) -> dict:
        """Căn cứ xác minh chủ đơn, thiếu thì Ticket không rời trạng thái nháp."""
        return {"verification_method": "invoice", "verified_by_id": self.env.uid,
                "verified_at": fields.Datetime.now()}

    def test_paid_ticket_with_credit_note_counts_once(self) -> None:
        sale, invoice = self._deliver_and_pay()
        case = self.env["refund.case"].create({**self._verified(), "line_vals": {
            "sale_line_id": sale.id, "requested_qty": 1, "reason_code": "damaged", **INSPECTED,
        }})
        move = self._return_one(sale)
        case.line_id.return_move_id = move
        success = SettlementState(payout="succeeded")
        for state in ("verified", "waiting_return", "received", "inspected", "waiting_confirm",
                      "waiting_approval", "approved", "paid"):
            case._transition_state(case.state, state, settlement=success)
        credit = invoice._reverse_moves([{"invoice_date": fields.Date.today()}])
        credit.invoice_line_ids = [
            Command.update(row.id, {"quantity": 1, "refund_stock_move_id": move.id})
            if row.sale_line_ids == sale else Command.delete(row.id) for row in credit.invoice_line_ids
        ]
        credit.action_post()
        self._pay(credit)
        case.sudo().credit_id = credit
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
        for state, held in [("draft", 0), ("verified", 1), ("waiting_return", 1),
                            ("cancelled", 0)]:
            if state != "draft":
                case._transition_state(case.state, state, reason="H05 test")
            lines = read_order_lines(self.session, "sales", self.order.id)
            self.assertEqual([line.held_qty for line in lines], [held, 0])

    def test_quantity_held_until_goods_and_payout_clear(self) -> None:
        case = self.env["refund.case"].create({**self._verified(), "line_vals": {
            "sale_line_id": self.order.order_line[1].id,
            "requested_qty": 1, "reason_code": "damaged",
        }})
        case._transition_state("draft", "verified")
        case._transition_state("verified", "waiting_return")
        case._transition_state("waiting_return", "received")
        case.line_id.write(INSPECTED)
        case._transition_state("received", "inspected")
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
        case = self.env["refund.case"].create({**self._verified(), "line_vals": {
            "sale_line_id": self.order.order_line[1].id,
            "requested_qty": 1, "reason_code": "damaged",
        }})
        case.line_id.write(INSPECTED)
        for state in ("verified", "waiting_return", "received", "inspected", "waiting_confirm",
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
            case = self.env["refund.case"].create({**self._verified(), "line_vals": {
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
