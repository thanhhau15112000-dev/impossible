"""C7/D24: pay through the Odoo actions, then read back the original order."""

import json
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import patch

from odoo.exceptions import UserError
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

    def _ticket(self, name, product, extra, opened=False):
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
        case = self.env["refund.case"].create({
            "requested_at": anchor + timedelta(days=1),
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
        case._confirm_customer(case.current_assessment_id.id)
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
