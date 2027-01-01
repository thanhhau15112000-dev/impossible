"""C7/D24: pay through the Odoo actions, then read back the original order."""

import json
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import patch

from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, new_test_user, tagged
from odoo.tools import file_open

from odoo.addons.refund_agent.services import read_order_snapshot

from .. import portal, settlement


@tagged("post_install", "-at_install")
class TestCompensation(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        with file_open("gocsetup_demo/data/policy_gocsetup_v1.json", "r") as stream:
            policy = json.load(stream)["policy"]
        action = cls.env["refund.policy.import"].create({
            "code": policy["code"], "document": json.dumps({"policies": [policy]}),
        }).action_import()
        cls.env["refund.policy"].browse(action["res_id"]).action_approve()
        cls.manager = new_test_user(
            cls.env, login="c7_manager", groups="base.group_user,refund_agent.group_refund_manager"
        )
        cls.cashier = new_test_user(
            cls.env, login="c7_cashier", groups="base.group_user,refund_agent.group_refund_payout"
        )
        cls.staff = new_test_user(
            cls.env, login="c7_staff", groups=(
                "base.group_user,refund_agent.group_refund_intake,sales_team.group_sale_manager,"
                "point_of_sale.group_pos_manager,stock.group_stock_user,account.group_account_manager"
            )
        )
        cls.startClassPatcher(patch.object(settlement, "DEMO_DATABASE", cls.env.cr.dbname))

    def _ticket(self, name, product, extra, opened=False, *, approve=True):
        order = self.env.ref("gocsetup_demo.order_" + name.lower())
        sales = order._name == "sale.order"
        source = (order.order_line if sales else order.lines).filtered(
            lambda x: x.product_id.default_code == product
        )
        source.ensure_one()
        anchor = order.date_order
        if sales:
            deliveries = order.picking_ids.filtered(
                lambda p: p.state == "done" and p.picking_type_code == "outgoing"
            )
            anchor = max(deliveries.mapped("date_done"))
        # SO001/SO006 arrive yesterday at 10:00 VN. The next morning can still be
        # in the future on a fresh installation. Request one hour after delivery.
        case = self.env["refund.case"].create({
            "requested_at": anchor + timedelta(hours=1),
            "line_vals": {
                ("sale_line_id" if sales else "pos_line_id"): source.id, "requested_qty": 1,
                "reason_code": "change_of_mind" if opened else "damaged",
            },
        })
        case._mark_order_verified(order, case.requested_at)
        if source.product_id.tracking == "serial":
            case.line_id.reserved_serials = case._available_lots(case.line_id)[:1].name
        case._transition_state("verified", "waiting_return")
        case._validate_receipt()
        case.line_id.write({
            "received_qty": 1,
            "return_move_id": case._receipt_move(case.line_id).id if sales else False,
        })
        case._transition_state("waiting_return", "received")
        case.line_id.write({
            "inspection_state": "inspected", "eligible_qty": 1,
            "return_seal": "broken" if opened else "intact",
            "condition_code": "khong_loi" if opened else "loi_nsx",
            "inspected_at": case.requested_at, "inspected_by_id": self.env.uid,
        })
        case._transition_state("received", "inspected")
        if extra:
            case.with_user(self.staff).write({"extra_refund": extra, "extra_refund_reason": "Giao trễ"})
        if approve:
            self._approve(case)
        return case

    def _approve(self, case):
        case.with_user(self.staff).action_flow()
        self.assertEqual(case.state, "waiting_confirm", case.assessment_details)
        total = case.current_assessment_id.evidence["settlement"]["total"]
        display = f"{total:,}đ".replace(",", ".")
        self.assertEqual(case.flow_amount, display)
        with patch.object(portal, "request", SimpleNamespace(env=self.env)):
            card = portal.CustomerReturns()._card(case)
        self.assertEqual(card["amount"], display)
        self.assertEqual(bool(card.get("breakdown")), bool(case.extra_refund))
        # ITCP-247: sudo on the portal retains the customer UID, unlike the test admin.
        customer = case.partner_id.user_ids.filtered("share")[:1] or new_test_user(
            self.env, login=f"voucher_customer_{case.partner_id.id}", groups="base.group_portal",
            partner_id=case.partner_id.id,
        )
        request = SimpleNamespace(env=case.with_user(customer).env, redirect=lambda url: url)
        with patch.object(portal, "request", request):
            result = portal.CustomerReturns().confirm(case.id, case.current_assessment_id.id)
        self.assertEqual(result.get_data(as_text=True), "/my/returns")
        self.assertEqual(case.state, "waiting_approval")
        self.assertEqual(case.demo_confirmed_id.evidence["settlement"]["total"], total)
        case.with_user(self.manager).action_demo_approve()

    def _pay(self, case, goods, extra):
        self.assertEqual(case.approved_assessment_id.evidence["settlement"]["total"], goods + extra)
        case.with_user(self.cashier).action_demo_pay()
        self.assertEqual(case.state, "paid")
        if case.line_id.sale_line_id:
            self.assertEqual(case.credit_id.amount_total, goods)
            self.assertEqual(case.payment_id.amount, goods)
        else:
            self.assertEqual(case.pos_refund_id.amount_total, -goods)
        self.assertEqual(bool(case.compensation_payment_id), bool(extra))
        if extra:
            self.assertEqual(case.compensation_payment_id.amount, extra)
            self.assertEqual(case.compensation_payment_id.state, "paid")
            self.assertFalse(case.compensation_payment_id.reconciled_invoice_ids)
            self.assertNotEqual(case.payment_id, case.compensation_payment_id)

    def test_sales_full(self):
        self._pay(self._ticket("SO001", "GS-09", 200000), 840000, 200000)

    def test_pos_full(self):
        self._pay(self._ticket("POS001", "GS-07", 200000), 2439000, 200000)

    def _two_returns(self, name, product, price):
        self._pay(self._ticket(name, product, 100000), price, 100000)
        second = self._ticket(name, product, 0)
        self._pay(second, price, 0)
        item = second.line_id.sale_line_id or second.line_id.pos_line_id
        snap = read_order_snapshot(self.env["refund.order.source"]._session(),
                                   second.purchase_channel, item.order_id.id)
        self.assertEqual(sum(h.refund_amount for h in snap.refund_history
                             if h.line_ref.line_id == item.id), 2 * price)

    def test_sales_second_unit(self):
        self._two_returns("SO006", "GS-05", 499000)

    def test_pos_second_unit(self):
        self._two_returns("POS001", "GS-06", 2537000)

    def test_sales_opened(self):
        self._pay(self._ticket("SO023", "GS-07", 50000, True), 2195100, 50000)

    def test_pos_opened(self):
        self._pay(self._ticket("POS001", "GS-07", 50000, True), 2195100, 50000)

    def test_failed_compensation_rolls_back_both_documents(self):
        case = self._ticket("SO001", "GS-09", 200000)
        payments = self.env["account.payment"].search_count([])
        credits = self.env["account.move"].search_count([("move_type", "=", "out_refund")])
        with patch.object(type(case), "_check_compensation_payment", side_effect=UserError("C7")):
            with self.assertRaisesRegex(UserError, "C7"):
                case.with_user(self.cashier).action_demo_pay()
        self.assertEqual(case.state, "approved")
        self.assertFalse(case.credit_id or case.payment_id or case.compensation_payment_id)
        self.assertEqual(self.env["account.payment"].search_count([]), payments)
        self.assertEqual(self.env["account.move"].search_count([("move_type", "=", "out_refund")]), credits)
        self._pay(case, 840000, 200000)

    def test_correct_before_payment_and_reconcile_both(self):
        case = self._ticket("POS001", "GS-07", 200000)
        original = case.approved_assessment_id
        staff = case.with_user(self.staff)
        action = staff.action_correct_compensation()
        wizard = staff.env[action["res_model"]].with_context(**action["context"]).create({
            "amount": 50000, "reason": "Sửa nhầm số tiền",
        })
        wizard.action_apply()
        self.assertEqual(case.state, "inspected")
        self.assertFalse(case.demo_confirmed_id or case.approved_assessment_id or case.demo_approver_id)
        self.assertGreater(case.version, original.case_version)
        self.assertEqual(original.evidence["calculation"]["extra_refund"], 200000)
        payer = case.with_user(self.cashier)
        with self.assertRaises(UserError):
            payer.action_demo_pay()
        case.with_user(self.staff).action_flow()
        with self.assertRaises(UserError):
            case._confirm_customer(original.id)
        case._confirm_customer(case.current_assessment_id.id)
        case.with_user(self.manager).action_demo_approve()
        payer.action_demo_uncertain()
        with self.assertRaises(UserError):
            staff.action_correct_compensation()
        with self.assertRaises(UserError):
            payer.action_demo_pay()
        payment = case.compensation_payment_id
        self.assertEqual(payment.amount, 50000)
        with self.assertRaisesRegex(UserError, "phiếu chi bồi thường"), self.env.cr.savepoint():
            payment.action_cancel()
            payer.action_demo_reconcile()
        self.assertTrue(case.checking_payment)
        payer.action_demo_reconcile()
        self.assertEqual(case.state, "paid")
        self.assertEqual(case.compensation_payment_id, payment)
        with self.assertRaises(UserError):
            staff.action_correct_compensation()

    def _voucher(self, name, threshold, prices, *, combo=False):
        order = self.env.ref("gocsetup_demo.order_" + name.lower())
        lines = order.order_line if order._name == "sale.order" else order.lines
        order.refund_vouchers = {"D9": {
            "threshold": threshold, "combo": combo,
            "lines": {str(x.id): prices[x.product_id.default_code] for x in lines},
        }}
        return order

    def _sales_voucher(self, **kwargs):
        return self._voucher("SO091", 1000000, {
            "GS-01": [784000, 749500], "GS-09": [890000, 850500],
        }, **kwargs)

    def test_voucher_sales_two_returns(self):
        self._sales_voucher()
        self._pay(self._ticket("SO091", "GS-09", 0), 816000, 0)
        self._pay(self._ticket("SO091", "GS-01", 0), 784000, 0)

    def test_voucher_pos_two_returns(self):
        order = self._voucher("POS028", 800000, {
            "GS-20": [429000, 423000], "GS-05": [499000, 459500],
        })
        self._pay(self._ticket("POS028", "GS-20", 0), 383500, 0)
        self._pay(self._ticket("POS028", "GS-05", 0), 499000, 0)
        snap = read_order_snapshot(self.env["refund.order.source"]._session(), "pos", order.id)
        self.assertEqual(snap.already_refunded_amount, 882500)

    def test_voucher_combo_blocks_partial(self):
        self._sales_voucher(combo=True)
        case = self._ticket("SO091", "GS-09", 0, approve=False)
        case.with_user(self.staff).action_flow()
        self.assertEqual(case.state, "inspected")
        self.assertIn("Cần trả thêm", case.assessment_details)
        self.assertEqual(case.current_assessment_id.route, "blocked")
        self.assertIn("Chưa được hoàn riêng", case._next_hint())
        self.assertFalse(case.current_assessment_id.evidence["settlement"]["total"])

    def test_voucher_stale_payment(self):
        order = self._sales_voucher()
        case = self._ticket("SO091", "GS-09", 0)
        order.refund_vouchers = {}
        with self.assertRaisesRegex(UserError, "voucher"):
            case.with_user(self.cashier).action_demo_pay()
        self.assertFalse(case.credit_id)

    def test_approver_cannot_pay_even_with_both_roles(self):
        both = new_test_user(self.env, login="d9_both", groups=(
            "base.group_user,refund_agent.group_refund_manager,refund_agent.group_refund_payout"
        ))
        self.manager = both
        case = self._ticket("SO001", "GS-09", 100000)
        with self.assertRaisesRegex(UserError, "khác người duyệt"):
            case.with_user(both).action_demo_pay()
        self.assertFalse(case.payment_id)
        self._pay(case, 840000, 100000)

    def _open_as_cashier(self, *documents):
        """Đọc như lúc bấm mở chứng từ, và chắc chắn Kế toán không sửa được."""
        for document in documents:
            self.assertTrue(document)
            opened = document.with_user(self.cashier)
            self.env.invalidate_all()
            self.assertEqual(len(opened.web_read({"name": {}, "state": {}, "partner_id": {}})), 1)
            with self.assertRaises(AccessError):
                opened.check_access("write")

    def test_cashier_opens_sales_documents(self):
        case = self._ticket("SO001", "GS-09", 200000)
        self._pay(case, 840000, 200000)
        self._open_as_cashier(case.credit_id, case.payment_id, case.compensation_payment_id)

    def test_cashier_opens_counter_documents(self):
        case = self._ticket("POS001", "GS-07", 200000)
        self._pay(case, 2439000, 200000)
        self._open_as_cashier(case.line_ids.pos_line_id.order_id, case.pos_refund_id)
        self.env.invalidate_all()
        refund = case.pos_refund_id.with_user(self.cashier)
        self.assertTrue(refund.lines.mapped("qty"))
        self.assertTrue(refund.payment_ids.mapped("amount"))

    def test_cashier_sees_payee_and_approver_before_paying(self):
        case = self._ticket("SO001", "GS-09", 0)
        view = case.with_user(self.cashier).get_view(view_type="form")["arch"]
        for name in ("flow_amount", "payee_info", "refund_approver_id"):
            self.assertIn(f'name="{name}"', view)
        ticket = case.with_user(self.cashier)
        self.assertEqual(ticket.flow_amount, "840.000đ")
        self.assertIn(case.partner_id.name, ticket.payee_info)
        self.assertEqual(ticket.refund_approver_id, self.manager)

    def test_cashier_cannot_pay_before_approval_or_twice(self):
        case = self._ticket("SO001", "GS-09", 0, approve=False)
        with self.assertRaises(UserError):
            case.with_user(self.cashier).action_demo_pay()
        self.assertFalse(case.credit_id or case.payment_id)
        self._approve(case)
        self._pay(case, 840000, 0)
        documents = case.credit_id, case.payment_id
        with self.assertRaises(UserError):
            case.with_user(self.cashier).action_demo_pay()
        self.assertEqual((case.credit_id, case.payment_id), documents)

    def test_voucher_two_open_tickets(self):
        self._sales_voucher()
        first = self._ticket("SO091", "GS-09", 0, approve=False)
        second = self._ticket("SO091", "GS-01", 0, approve=False)
        with self.assertRaisesRegex(UserError, "Ticket trước"), self.env.cr.savepoint():
            second.with_user(self.staff).action_flow()
        self._approve(first)
        self._pay(first, 816000, 0)
        self._approve(second)
        self._pay(second, 784000, 0)

    def test_voucher_threshold_kept(self):
        self._voucher("SO091", 784000, {
            "GS-01": [784000, 749500], "GS-09": [890000, 850500],
        })
        self._pay(self._ticket("SO091", "GS-09", 0), 850500, 0)

    def test_voucher_wrong_price(self):
        self._voucher("SO091", 1000000, {
            "GS-01": [784000, 749501], "GS-09": [890000, 850500],
        })
        case = self._ticket("SO091", "GS-09", 0, approve=False)
        with self.assertRaisesRegex(UserError, "Giá thực trả"):
            case.with_user(self.staff).action_flow()
        self.assertFalse(case.current_assessment_id)

    def test_voucher_combo_complete(self):
        order = self._sales_voucher(combo=True)
        anchor = max(order.picking_ids.filtered(
            lambda p: p.state == "done" and p.picking_type_code == "outgoing"
        ).mapped("date_done"))
        case = self.env["refund.case"].create({
            "requested_at": anchor + timedelta(days=1),
            "line_ids": [(0, 0, {"sale_line_id": source.id, "requested_qty": 1,
                                 "reason_code": "damaged"}) for source in order.order_line],
        })
        case._mark_order_verified(order, case.requested_at)
        for line in case.line_ids:
            if line.sale_line_id.product_id.tracking == "serial":
                line.reserved_serials = case._available_lots(line)[:1].name
        case._transition_state("verified", "waiting_return")
        case._validate_receipt()
        for line in case.line_ids:
            line.write({"received_qty": 1, "return_move_id": case._receipt_move(line).id})
        case._transition_state("waiting_return", "received")
        case.line_ids.write({
            "inspection_state": "inspected", "eligible_qty": 1, "return_seal": "intact",
            "condition_code": "loi_nsx", "inspected_at": case.requested_at,
            "inspected_by_id": self.env.uid,
        })
        case._transition_state("received", "inspected")
        self._approve(case)
        self._pay(case, 1600000, 0)

    def test_portal_voucher_owner_and_stale_balance(self):
        order = self._sales_voucher()
        case = self._ticket("SO091", "GS-09", 0, approve=False)
        case.with_user(self.staff).action_flow()
        row = case.current_assessment_id
        other = new_test_user(self.env, login="other_voucher_customer", groups="base.group_portal")
        with self.assertRaisesRegex(UserError, "xác minh"):
            case.with_user(other).sudo()._confirm_customer(row.id)
        owner = case.partner_id.user_ids.filtered("share")[:1] or new_test_user(
            self.env, login="owner_voucher_customer", groups="base.group_portal", partner_id=case.partner_id.id)
        order.refund_vouchers = {}
        with self.assertRaisesRegex(UserError, "voucher"):
            case.with_user(owner).sudo()._confirm_customer(row.id)
        self.assertEqual(case.state, "waiting_confirm")
        self.assertFalse(case.demo_confirmed_id)

    def test_voucher_stale_approval(self):
        order = self._sales_voucher()
        case = self._ticket("SO091", "GS-09", 0, approve=False)
        case.with_user(self.staff).action_flow()
        case._confirm_customer(case.current_assessment_id.id)
        order.refund_vouchers = {}
        with self.assertRaisesRegex(UserError, "voucher"):
            case.with_user(self.manager).action_demo_approve()
        self.assertFalse(case.approved_assessment_id)

    def test_voucher_recovery_exceeds_refund(self):
        # Deliberately extreme discount on the kept item. No zero-value payout.
        self._voucher("POS028", 1100000, {
            "GS-20": [429000, 423000], "GS-05": [900000, 459500],
        })
        case = self._ticket("POS028", "GS-20", 0, approve=False)
        case.with_user(self.staff).action_flow()
        self.assertEqual(case.state, "inspected")
        self.assertEqual(case.current_assessment_id.route, "blocked")
        self.assertFalse(case.current_assessment_id.evidence["settlement"]["total"])
        self.assertFalse(case.pos_refund_id)
