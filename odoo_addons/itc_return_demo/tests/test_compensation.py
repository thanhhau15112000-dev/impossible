"""C7/D24: pay through the Odoo actions, then read back the original order."""

import json
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import patch

from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, new_test_user, tagged
from odoo.tools import file_open

from odoo.addons.refund_agent.services import read_order_snapshot
from odoo.addons.refund_agent.services.ticket_intake import available_quantity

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
                lambda p: p.state == "done" and p.picking_type_code == "outgoing" and not p.return_id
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
        # ITCP-235: phương án khách đã đồng ý bị đổi thì nêu cả cũ lẫn mới, chưa duyệt được.
        totals = [f"{x.evidence['settlement']['total']:,}đ".replace(",", ".")
                  for x in (original, case.current_assessment_id)]
        self.assertNotEqual(*totals)
        change = case.with_user(self.staff).offer_change
        self.assertIn(f"Đã đồng ý: {totals[0]}", change)
        self.assertIn(f"Mới: {totals[1]}", change)
        with self.assertRaises(UserError):
            case.with_user(self.manager).action_demo_approve()
        with self.assertRaises(UserError):
            case._confirm_customer(original.id)
        case._confirm_customer(case.current_assessment_id.id)
        self.assertFalse(case.offer_change)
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

    def _staff_wizard(self, case, action_name):
        action = getattr(case.with_user(self.staff), action_name)()
        return self.env[action["res_model"]].with_user(self.staff).browse(action["res_id"])

    def _short_group(self):
        """Đơn combo chỉ trả một món: bản tính báo phải trả cả nhóm (ITCP-244)."""
        order = self._sales_voucher(combo=True)
        case = self._ticket("SO091", "GS-09", 0, approve=False)
        case.line_id.disposition = "fault"
        case.with_user(self.staff).action_flow()
        self.assertTrue(case.with_user(self.staff).can_add_missing)
        self.assertTrue(case.with_user(self.staff).can_end_incomplete)
        missing = order.order_line - case.line_ids.sale_line_id
        return case, order, missing

    def _flow(self, case, user):
        action = case.with_user(user).action_flow()
        self.env["refund.flow"].with_user(user).with_context(**action["context"]).create({}).action_apply()

    def test_missing_item_added_then_paid(self):
        case, order, missing = self._short_group()
        warehouse = new_test_user(self.env, login="c244_kho", groups=(
            "base.group_user,refund_agent.group_refund_inspection,stock.group_stock_user,"
            "point_of_sale.group_pos_user"
        ))
        self._staff_wizard(case, "action_add_missing").action_apply()
        self.assertEqual(case.state, "waiting_return")
        self.assertEqual(case.line_ids.sale_line_id, order.order_line)
        self.assertEqual(len(case.added_picking_ids), 1)
        self.assertEqual(case._next_step(), "receive")
        self._flow(case, warehouse)
        self.assertEqual(case.added_picking_ids.state, "done")
        self.assertEqual(case._next_step(), "inspect")
        self._flow(case, warehouse)
        self.assertEqual(case.state, "inspected")
        self._approve(case)
        self._pay(case, 1600000, 0)
        case.with_user(self.staff).action_demo_close()
        self.assertEqual(case.state, "closed")

    def _return_and_close(self, case):
        case.with_user(self.staff).write({"return_channel": "counter"})
        with self.assertRaises(AccessError):
            case.with_user(self.staff).action_demo_close()
        case.with_user(self.manager).action_demo_close()
        self.assertEqual(case.state, "closed")
        self.assertFalse(case.credit_id or case.payment_id)

    def test_missing_item_not_returned(self):
        case = self._short_group()[0]
        wizard = self._staff_wizard(case, "action_end_incomplete")
        with self.assertRaisesRegex(UserError, "lý do"):
            wizard.action_apply()
        wizard.reason = "Khách giữ lại món còn thiếu"
        wizard.action_apply()
        self.assertEqual(case.current_assessment_id.route, "reject")
        self.assertFalse(case.with_user(self.staff).can_end_incomplete)
        self._return_and_close(case)

    def test_missing_item_added_but_never_brought(self):
        case = self._short_group()[0]
        self._staff_wizard(case, "action_add_missing").action_apply()
        picking = case.added_picking_ids
        wizard = self._staff_wizard(case, "action_end_incomplete")
        wizard.reason = "Khách không mang tới"
        wizard.action_apply()
        self.assertEqual(case.state, "inspected")
        self.assertEqual(len(case.line_ids), 1)
        self.assertEqual(picking.state, "cancel")
        self.assertFalse(case.added_picking_ids)
        self._return_and_close(case)

    def test_missing_item_rejected_inputs(self):
        case, order, missing = self._short_group()
        staff = case.with_user(self.staff)
        other = self.env.ref("gocsetup_demo.order_so001").order_line[:1]
        with self.assertRaisesRegex(UserError, "không thuộc đơn"):
            staff._add_missing(other.ids, case.version)
        with self.assertRaisesRegex(UserError, "đã có trong Ticket"):
            staff._add_missing(case.line_ids.sale_line_id.ids, case.version)
        with self.assertRaisesRegex(UserError, "ít nhất một món"):
            staff._add_missing([], case.version)
        with self.assertRaises(AccessError):
            case.with_user(self.cashier)._add_missing(missing.ids, case.version)
        holder = self._ticket("SO091", "GS-01", 0, approve=False)
        with self.assertRaisesRegex(UserError, f"đang thuộc Ticket {holder.name}"):
            staff._add_missing(missing.ids, case.version)
        self.assertEqual(len(case.line_ids), 1)
        self.assertFalse(case.added_picking_ids)

    def test_missing_item_then_customer_cancels(self):
        case = self._short_group()[0]
        self._staff_wizard(case, "action_add_missing").action_apply()
        case.sudo()._customer_cancel("Đổi ý, không trả nữa")
        self.assertEqual((case.state, case.cancel_hold), ("inspected", "requested"))
        self.assertEqual(len(case.line_ids), 1)
        case.with_user(self.manager)._accept_cancel("counter", False)
        self.assertEqual(case.state, "cancelled")

    def test_missing_serial_item_added(self):
        """Món bổ sung có sê-ri thì tự giữ đúng sê-ri trên phiếu xuất."""
        order = self._sales_voucher(combo=True)
        case = self._ticket("SO091", "GS-09", 0, approve=False)
        case.with_user(self.staff).action_flow()
        self._staff_wizard(case, "action_add_missing").action_apply()
        added = case.line_ids.filtered(lambda x: x.sale_line_id.product_id.default_code == "GS-01")
        delivered = order.picking_ids.move_line_ids.filtered(lambda m: m.product_id == added.sale_line_id.product_id).lot_id
        self.assertTrue(delivered)
        self.assertIn(added.reserved_serials, delivered.mapped("name"))

    def test_missing_item_pos_added_then_paid(self):
        """POS: hai phiếu nhập trả cùng gắn vào một đơn hoàn."""
        self._voucher("POS028", 800000, {"GS-20": [429000, 423000], "GS-05": [499000, 459500]}, combo=True)
        case = self._ticket("POS028", "GS-20", 0, approve=False)
        case.line_id.disposition = "fault"
        case.with_user(self.staff).action_flow()
        warehouse = new_test_user(self.env, login="c244_pos", groups=(
            "base.group_user,refund_agent.group_refund_inspection,stock.group_stock_user,"
            "point_of_sale.group_pos_user"
        ))
        self._staff_wizard(case, "action_add_missing").action_apply()
        self._flow(case, warehouse)
        self._flow(case, warehouse)
        self._approve(case)
        total = case.approved_assessment_id.evidence["settlement"]["total"]
        self._pay(case, total, 0)
        self.assertEqual(case.pos_refund_id.picking_ids, case.return_picking_id | case.added_picking_ids)
        case.with_user(self.staff).action_demo_close()
        self.assertEqual(case.state, "closed")

    # ITCP-244: các ca ngoại lệ của nhóm phải trả đủ.
    def _user(self, login, extra=""):
        return new_test_user(self.env, login=login, groups=(
            "base.group_user,stock.group_stock_user,point_of_sale.group_pos_user" + extra))

    def _warehouse(self, login):
        return self._user(login, ",refund_agent.group_refund_inspection")

    def _add_receive_inspect(self, case, warehouse):
        self._staff_wizard(case, "action_add_missing").action_apply()
        self._flow(case, warehouse)
        self._flow(case, warehouse)

    def test_missing_item_double_submit(self):
        case = self._short_group()[0]
        first = self._staff_wizard(case, "action_add_missing")
        second = self._staff_wizard(case, "action_add_missing")
        first.action_apply()
        for wizard in (first, second):
            with self.assertRaisesRegex(UserError, "đã thay đổi"):
                wizard.action_apply()
        self.assertEqual(len(case.line_ids), 2)
        self.assertEqual(len(case.added_picking_ids), 1)

    def test_missing_item_only_for_short_group(self):
        case = self._ticket("SO001", "GS-09", 0, approve=False)
        case.with_user(self.staff).action_flow()
        self.assertEqual(case.state, "waiting_confirm")
        staff = case.with_user(self.staff)
        self.assertFalse(staff.can_add_missing or staff.can_end_incomplete)
        with self.assertRaisesRegex(UserError, "đang thiếu món"):
            staff._add_missing(case.line_ids.sale_line_id.ids, case.version)
        with self.assertRaisesRegex(UserError, "thiếu món"):
            staff._end_incomplete("x", case.version)
        with self.assertRaisesRegex(UserError, "không còn món"):
            staff.action_add_missing()

    def test_missing_item_blocked_while_cancel_requested(self):
        case, order, missing = self._short_group()
        case.sudo()._customer_cancel("Đổi ý")
        staff = case.with_user(self.staff)
        self.assertEqual(case.cancel_hold, "requested")
        self.assertFalse(staff.can_add_missing or staff.can_end_incomplete)
        with self.assertRaisesRegex(UserError, "chờ hủy"):
            staff._add_missing(missing.ids, case.version)
        with self.assertRaisesRegex(UserError, "chờ hủy"):
            staff._end_incomplete("x", case.version)

    def test_missing_item_wrong_count_or_serial_at_receive(self):
        case = self._short_group()[0]
        self._staff_wizard(case, "action_add_missing").action_apply()
        warehouse = self._warehouse("c244_sai")
        action = case.with_user(warehouse).action_flow()
        flows = self.env["refund.flow"].with_user(warehouse).with_context(**action["context"])
        with self.assertRaisesRegex(UserError, "đủ số lượng"), self.env.cr.savepoint():
            flows.create({"quantity": 2}).action_apply()
        with self.assertRaisesRegex(UserError, "chưa khớp"), self.env.cr.savepoint():
            flows.create({"serials": "SAI-SERI"}).action_apply()
        with self.assertRaisesRegex(UserError, "Món bổ sung sai sê-ri"), self.env.cr.savepoint():
            flows.create({"serials": "SAI-SERI", "serial_escalate": True,
                          "serial_note": "Tem khác"}).action_apply()
        self.assertEqual(case.state, "waiting_return")
        self.assertEqual(case.added_picking_ids.state, "assigned")
        wizard = self._staff_wizard(case, "action_end_incomplete")
        wizard.reason = "Món mang tới không đúng chiếc đã bán"
        wizard.action_apply()
        self._return_and_close(case)

    def test_missing_item_receipt_only_on_ticket(self):
        case = self._short_group()[0]
        self._staff_wizard(case, "action_add_missing").action_apply()
        with self.assertRaisesRegex(UserError, "thuộc Ticket hoàn tiền"):
            case.added_picking_ids.with_context(skip_sms=True).button_validate()

    def test_missing_item_after_ghn_delivery(self):
        case = self._short_group()[0]
        case.sudo().write({"return_method": "ghn", "shipping_status": "delivered", "tracking_code": "GHN1"})
        self._staff_wizard(case, "action_add_missing").action_apply()
        self.assertEqual(case._next_step(), "receive")
        self.assertFalse(case.with_user(self.staff).can_cancel)

    def test_missing_item_declined_then_returned_again(self):
        """Khiếu nại, rồi không đồng ý sau khi đã thêm món: trả cả hai món, lần sau trả lại được."""
        case, order, missing = self._short_group()
        warehouse = self._warehouse("c244_tra")
        self._add_receive_inspect(case, warehouse)
        case.with_user(self.staff).action_flow()
        self.assertEqual(case.state, "waiting_confirm")
        case._customer_reply(case.current_assessment_id.id, "review", "Xem lại số tiền")
        self.assertEqual(case.state, "received")  # Khiếu nại thì kho kiểm lại cả hai món.
        self._flow(case, warehouse)
        self._flow(case, warehouse)
        case.with_user(self.staff).action_flow()
        self.assertEqual(case.state, "waiting_confirm")
        case._customer_reply(case.current_assessment_id.id, "decline", "Không đồng ý")
        self._return_and_close(case)
        back = self.env["stock.picking"].search(
            [("return_id", "in", (case.return_picking_id | case.added_picking_ids).ids)])
        self.assertEqual(back.mapped("state"), ["done", "done"])
        self.assertEqual(back.move_ids.product_id, order.order_line.product_id)
        again = self._ticket("SO091", "GS-09", 0, approve=False)
        again.line_id.disposition = "fault"
        again.with_user(self.staff).action_flow()
        self._add_receive_inspect(again, warehouse)
        self._approve(again)
        self._pay(again, 1600000, 0)

    def test_missing_item_paid_blocks_second_refund(self):
        case = self._short_group()[0]
        self._add_receive_inspect(case, self._warehouse("c244_chi"))
        self._approve(case)
        self._pay(case, 1600000, 0)
        order = self.env.ref("gocsetup_demo.order_so091")
        snapshot = read_order_snapshot(self.env["refund.order.source"]._session(), "sales", order.id)
        self.assertEqual([available_quantity(x) for x in snapshot.lines], [0, 0])

    def test_missing_item_cancel_after_received(self):
        case = self._short_group()[0]
        warehouse = self._warehouse("c244_huy")
        self._staff_wizard(case, "action_add_missing").action_apply()
        self._flow(case, warehouse)
        case.sudo()._customer_cancel("Đổi ý")
        self.assertEqual((case.state, case.cancel_hold), ("received", "requested"))
        self._flow(case, warehouse)
        case.with_user(self.manager)._accept_cancel("counter", False)
        self.assertEqual(case.state, "cancelled")
        back = self.env["stock.picking"].search(
            [("return_id", "in", (case.return_picking_id | case.added_picking_ids).ids)])
        self.assertEqual(back.mapped("state"), ["done", "done"])

    def test_missing_item_two_rounds(self):
        """Nhóm ba món: thêm từng đợt, mỗi đợt một phiếu nhập."""
        order = self._voucher("POS029", 1000000, {
            "GS-08": [300000, 269000], "GS-07": [2500000, 2439000], "GS-04": [2800000, 2784000]}, combo=True)
        case = self._ticket("POS029", "GS-08", 0, approve=False)
        case.line_id.disposition = "fault"
        case.with_user(self.staff).action_flow()
        warehouse = self._warehouse("c244_dot")
        wizard = self._staff_wizard(case, "action_add_missing")
        self.assertEqual(len(wizard.line_ids), 2)
        wizard.line_ids[1].selected = False
        wizard.action_apply()
        self._flow(case, warehouse)
        self._flow(case, warehouse)
        case.with_user(self.staff).action_flow()
        self.assertEqual(case.state, "inspected")
        self.assertTrue(case.with_user(self.staff).can_add_missing)
        self._add_receive_inspect(case, warehouse)
        self.assertEqual(len(case.added_picking_ids), 2)
        self.assertEqual(case.line_ids.pos_line_id, order.lines)
        self._approve(case)
        self._pay(case, case.approved_assessment_id.evidence["settlement"]["total"], 0)
        case.with_user(self.staff).action_demo_close()
        self.assertEqual(case.state, "closed")

    def test_missing_quantity_of_same_item(self):
        """Mua 2 mới trả 1: chưa thêm được số lượng, chỉ còn đường không trả đủ."""
        self._voucher("POS007", 800000, {"GS-03": [900000, 878000]}, combo=True)
        case = self._ticket("POS007", "GS-03", 0, approve=False)
        case.with_user(self.staff).action_flow()
        staff = case.with_user(self.staff)
        self.assertFalse(staff.can_add_missing)
        self.assertTrue(staff.can_end_incomplete)
        self.assertIn("lập Ticket mới", case._next_hint())

    def test_missing_item_complaint_reopens_choice(self):
        """Đã ghi không trả đủ, khách khiếu nại: kho kiểm lại rồi vẫn thêm món được."""
        case = self._short_group()[0]
        warehouse = self._warehouse("c244_lai")
        with patch.object(portal, "request", SimpleNamespace(env=self.env)):
            self.assertTrue(portal.CustomerReturns()._card(case))
        wizard = self._staff_wizard(case, "action_end_incomplete")
        wizard.reason = "Khách không mang tới"
        wizard.action_apply()
        with patch.object(portal, "request", SimpleNamespace(env=self.env)):
            self.assertTrue(portal.CustomerReturns()._card(case)["can_complain"])
        case._customer_reply(case.current_assessment_id.id, "review", "Tôi sẽ mang món còn lại tới")
        self._flow(case, warehouse)
        # Ngoài đời mỗi vai là một yêu cầu riêng, không dùng chung bộ nhớ đệm quyền đọc hóa đơn.
        self.env.invalidate_all()
        case.with_user(self.staff).action_flow()
        self.assertTrue(case.with_user(self.staff).can_add_missing)
        self._add_receive_inspect(case, warehouse)
        case.with_user(self.staff).action_flow()
        self.assertEqual(case.state, "waiting_confirm")

    def test_missing_item_pos_ended_then_returned_again(self):
        self._voucher("POS028", 800000, {"GS-20": [429000, 423000], "GS-05": [499000, 459500]}, combo=True)
        case = self._ticket("POS028", "GS-20", 0, approve=False)
        case.with_user(self.staff).action_flow()
        wizard = self._staff_wizard(case, "action_end_incomplete")
        wizard.reason = "Khách không trả đủ"
        wizard.action_apply()
        self._return_and_close(case)
        again = self._ticket("POS028", "GS-20", 0, approve=False)
        again.line_id.disposition = "fault"
        again.with_user(self.staff).action_flow()
        self._add_receive_inspect(again, self._warehouse("c244_pos2"))
        self._approve(again)
        self._pay(again, again.approved_assessment_id.evidence["settlement"]["total"], 0)

    def test_missing_item_mismatch_and_correction(self):
        """Món bổ sung kho kết luận khác lời khai, và đã có biên bản thì không sửa tại chỗ."""
        self._sales_voucher(combo=True)
        case = self._ticket("SO091", "GS-09", 0, True, approve=False)
        case.line_id.disposition = "stock"
        case.with_user(self.staff).action_flow()
        warehouse = self._warehouse("c244_lech")
        self._staff_wizard(case, "action_add_missing").action_apply()
        self._flow(case, warehouse)
        action = case.with_user(warehouse).action_flow()
        self.env["refund.flow"].with_user(warehouse).with_context(**action["context"]).create(
            {"condition": "giao_sai", "seal": "broken", "disposition": "fault"}).action_apply()
        case.with_user(self.staff).action_flow()
        self.assertEqual(case._next_step(), "resolve")
        added = case.line_ids.filtered(lambda x: x.sale_line_id.product_id.default_code == "GS-01")
        self.assertEqual(case._mismatch_ids(), added.ids)
        self.assertFalse(case.with_user(self.staff).can_add_missing)
        action = case.with_user(self.staff).with_context(resolution="accept").action_flow()
        self.env["refund.flow"].with_user(self.staff).with_context(**action["context"]).create({}).action_apply()
        self.assertEqual(case.state, "waiting_confirm")
        before = case.current_assessment_id
        line = added.with_user(warehouse)
        # Đã có biên bản kiểm hàng bất biến thì kho không sửa tại chỗ được nữa.
        with self.assertRaises(UserError):
            line.apply_correction(case.version, {"return_seal": "broken"}, {"return_seal": "intact"}, "Ghi nhầm")
        self.assertEqual(case.current_assessment_id, before)
        self.assertFalse(case.with_user(self.staff).can_add_missing)

    # ITCP-212: Quản lý duyệt, từ chối.

    def _waiting_approval(self, name="SO001", product="GS-09"):
        case = self._ticket(name, product, 0, approve=False)
        case.with_user(self.staff).action_flow()
        case._confirm_customer(case.current_assessment_id.id)
        self.assertEqual(case.state, "waiting_approval")
        return case

    def _reject_wizard(self, case, reason, user=None):
        action = case.with_user(user or self.manager).action_open_reject()
        return self.env[action["res_model"]].with_user(user or self.manager).with_context(
            **action["context"]).create({"reason": reason})

    def _reject_then_close(self, name):
        case = self._waiting_approval(name)
        offered = case.current_assessment_id
        self._reject_wizard(case, "Ảnh bằng chứng không khớp hàng").action_apply()
        self.assertEqual((case.state, case.current_assessment_id.route), ("inspected", "reject"))
        self.assertIn("Ảnh bằng chứng không khớp hàng", case.current_assessment_id.explanation)
        self.assertNotEqual(case.current_assessment_id, offered)
        self.assertFalse(case.approved_assessment_id or case.demo_confirmed_id or case.customer_choice)
        # Đã từ chối thì không chi được, và chưa đóng khi còn giữ hàng.
        with self.assertRaises(UserError):
            case.with_user(self.cashier).action_demo_pay()
        with self.assertRaises(UserError):
            case.with_user(self.manager).action_demo_close()
        self._return_and_close(case)
        return case

    def test_manager_rejects_sales(self):
        case = self._reject_then_close("SO001")
        source = case.line_id.sale_line_id
        snapshot = read_order_snapshot(
            self.env["refund.order.source"]._session(), "sales", source.order_id.id)
        # Đã trả lại khách nên món lại được gửi yêu cầu nếu còn hạn.
        line = next(x for x in snapshot.lines if x.line_ref.line_id == source.id)
        self.assertEqual(available_quantity(line), 1)

    def test_manager_rejects_pos(self):
        case = self._waiting_approval("POS001", "GS-07")
        self._reject_wizard(case, "Không đủ căn cứ").action_apply()
        self._return_and_close(case)
        self.assertFalse(case.pos_refund_id)

    def test_reject_needs_reason_and_manager(self):
        case = self._waiting_approval()
        for user in (self.staff, self.cashier):
            with self.assertRaises(AccessError):
                case.with_user(user)._reject_approval(case.current_assessment_id, case.version, "x")
            with self.assertRaises(AccessError):
                case.with_user(user).action_demo_approve()
        for reason in ("   ", "x" * 501):
            with self.assertRaises(UserError):
                self._reject_wizard(case, reason).action_apply()
        self.assertEqual(case.state, "waiting_approval")
        self.assertFalse(case.approved_assessment_id)

    def test_reject_stale_double_or_wrong_state(self):
        case = self._waiting_approval()
        first, second = self._reject_wizard(case, "Lần một"), self._reject_wizard(case, "Lần hai")
        first.action_apply()
        with self.assertRaises(UserError):
            second.action_apply()
        with self.assertRaises(UserError):
            case.with_user(self.manager).action_demo_approve()

    def test_reject_after_approve_is_blocked(self):
        case = self._waiting_approval()
        wizard = self._reject_wizard(case, "Muộn")
        case.with_user(self.manager).action_demo_approve()
        with self.assertRaises(UserError):
            wizard.action_apply()
        self.assertEqual(case.state, "approved")

    def test_reject_blocked_while_cancel_requested(self):
        case = self._waiting_approval()
        case.sudo().write({"cancel_hold": "requested", "cancel_version": case.version})
        with self.assertRaises(UserError):
            self._reject_wizard(case, "Đang xin hủy").action_apply()
        self.assertEqual(case.state, "waiting_approval")

    def test_old_offer_needs_manager(self):
        """Phương án lập trước đây ghi cấp duyệt khác thì vẫn do Quản lý duyệt."""
        case = self._waiting_approval()
        self.assertEqual(case.approval_level, "Quản lý")
        row = case.current_assessment_id.sudo()
        self.assertEqual(row.evidence["settlement"]["approver"], "manager")
        self.env.cr.execute("""UPDATE refund_assessment SET evidence = jsonb_set(
            evidence::jsonb, '{settlement,approver}', '"cap_cu"') WHERE id = %s""", [row.id])
        row.invalidate_recordset()
        with self.assertRaises(AccessError):
            case.with_user(self.staff).action_demo_approve()
        case.with_user(self.manager).action_demo_approve()
        self.assertEqual(case.state, "approved")

    def test_inspection_change_after_approve_needs_new_approval(self):
        case = self._ticket("SO001", "GS-09", 0)
        warehouse = self._warehouse("c212_sua")
        case.line_id.with_user(warehouse).apply_correction(
            case.version, {"return_seal": "intact"}, {"return_seal": "broken"}, "Ghi nhầm niêm phong")
        self.assertNotEqual(case.state, "approved")
        self.assertFalse(case.approved_assessment_id)
        with self.assertRaises(UserError):
            case.with_user(self.cashier).action_demo_pay()

    def test_manager_alone_rejects_mismatch(self):
        case = self._ticket("SO001", "GS-09", 0, approve=False)
        case.line_id.write({"condition_code": "giao_sai", "disposition": "fault"})
        case.with_user(self.staff).action_flow()
        self.assertEqual(case._next_step(), "resolve", case.assessment_details)
        for user, choice in ((self.staff, "reject"), (self.manager, "accept"), (self.manager, "recheck")):
            with self.assertRaises(AccessError):
                wizard = self.env["refund.flow"].with_user(user).create({
                    "case_id": case.id, "step": "resolve", "revision": case.version,
                    "assessment": case.current_assessment_id.id, "resolution": choice, "decision_note": "x",
                })
                wizard.action_apply()
        action = case.with_user(self.manager).with_context(resolution="reject").action_flow()
        model = self.env["refund.flow"].with_user(self.manager).with_context(**action["context"])
        with self.assertRaises(UserError):
            model.create({"decision_note": " "}).action_apply()
        model.create({"decision_note": "Hàng nhận không đúng như khai"}).action_apply()
        self.assertEqual(case.current_assessment_id.route, "reject")
        self._return_and_close(case)

    def test_complaint_after_manager_reject_needs_approval_again(self):
        case = self._waiting_approval()
        self._reject_wizard(case, "Chưa đủ bằng chứng").action_apply()
        case._customer_reply(case.current_assessment_id.id, "review", "Tôi gửi thêm ảnh")
        self.assertEqual(case.state, "received")
        case.line_id.write({"inspection_state": "inspected", "inspected_at": case.requested_at})
        case._transition_state("received", "inspected")
        self._approve(case)
        self.assertEqual(case.state, "approved")
        self.assertEqual(case.complaint_count, 1)

    def test_reject_after_withdrawn_cancel_then_close(self):
        case = self._waiting_approval()
        case.sudo().write({"cancel_hold": "withdrawn_hold", "cancel_version": case.version - 1})
        self._reject_wizard(case, "Không đủ căn cứ").action_apply()
        self._return_and_close(case)
        self.assertEqual(case.cancel_hold, "none")
