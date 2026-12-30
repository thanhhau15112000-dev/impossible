"""Kiểm thử nút tiếp nhận và hủy trên Ticket theo vai trò, trạng thái và lịch sử (T04)."""

from typing import Any

from lxml import etree

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, new_test_user, tagged

from ..services import read_order_lines

ROLES = ("intake", "inspection", "approval", "payout", "admin", "report")


@tagged("post_install", "-at_install")
class TestTicketButtons(TransactionCase):
    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls.users = {
            role: new_test_user(
                cls.env, f"t04_{role}",
                f"base.group_user,sales_team.group_sale_salesman_all_leads,refund_agent.group_refund_{role}")
            for role in ROLES
        }
        currency = cls.env.ref("base.VND")
        currency.active = True
        order = cls.env["sale.order"].create({
            "partner_id": cls.env["res.partner"].create({"name": "Khách T04"}).id,
            "pricelist_id": cls.env["product.pricelist"].create({"name": "VND T04", "currency_id": currency.id}).id,
            "order_line": [Command.create({
                "product_id": cls.env["product.product"].create({"name": "Chuột T04", "is_storable": False}).id,
                "product_uom_qty": 5, "price_unit": 100000,
            })],
        })
        order.action_confirm()
        order.picking_ids.move_ids.write({"quantity": 5, "picked": True})
        order.picking_ids.with_context(skip_sms=True, skip_backorder=True).button_validate()
        cls.order = order

    def _case(self, state: str = "verified") -> Any:
        case = self.env["refund.case"].create({"line_vals": {
            "sale_line_id": self.order.order_line.id, "requested_qty": 1, "reason_code": "damaged",
        }})
        if state != "draft":
            case._mark_order_verified(self.order, fields.Datetime.now())
        if state == "waiting_return":
            self._apply(case, "intake", "reserve", method="counter")
        self.assertEqual(case.state, state)
        return case

    def _apply(self, case: Any, role: str, step: str, **values: Any) -> None:
        self.env["refund.flow"].with_user(self.users[role]).create({
            "case_id": case.id, "step": step, "revision": case.version, **values,
        }).action_apply()

    def _moves(self, case: Any) -> Any:
        return case.event_ids.filtered(lambda event: event.event_type == "state_changed")

    def _held_quantity(self) -> int:
        session = self.env["refund.order.source"]._session()
        return read_order_lines(session, "sales", self.order.id)[0].held_qty

    def test_intake_is_done_once_and_logged(self) -> None:
        case = self._case()
        before = self._moves(case)
        self.assertEqual(self._held_quantity(), 0)
        self._apply(case, "intake", "reserve", method="counter")
        self.assertEqual(case.state, "waiting_return")
        self.assertEqual(self._held_quantity(), 1)
        event = self._moves(case) - before
        self.assertEqual(len(event), 1)
        self.assertEqual(event.actor_id, self.users["intake"])
        self.assertTrue(event.occurred_at)
        with self.assertRaises(UserError):
            self._apply(case, "intake", "reserve", method="counter")
        self.assertEqual(len(self._moves(case) - before), 1)

    def test_unverified_ticket_cannot_skip_to_intake(self) -> None:
        case = self._case("draft")
        with self.assertRaises(UserError):
            self._apply(case, "intake", "reserve", method="counter")
        self.assertEqual(case.state, "draft")

    def test_cancel_in_each_state_before_goods_arrive(self) -> None:
        for state in ("draft", "verified", "waiting_return"):
            with self.subTest(state=state):
                case = self._case(state)
                before = self._moves(case)
                self.assertEqual(self._held_quantity(), int(state == "waiting_return"))
                for note in (False, "", "   "):
                    with self.assertRaisesRegex(UserError, "lý do"):
                        self._apply(case, "intake", "cancel", decision_note=note)
                self.assertEqual(case.state, state)
                self._apply(case, "intake", "cancel", decision_note="Khách đổi ý")
                self.assertEqual(case.state, "cancelled")
                event = self._moves(case) - before
                self.assertEqual((len(event), event.reason, event.actor_id),
                                 (1, "Khách đổi ý", self.users["intake"]))
                self.assertFalse(case.can_cancel)
                self.assertEqual(self._held_quantity(), 0)
                with self.assertRaises(UserError):
                    self._apply(case, "intake", "cancel", decision_note="Lần hai")
                self.assertEqual(self._held_quantity(), 0)
                self.assertEqual(len(self._moves(case) - before), 1)
                if case.return_picking_id:
                    self.assertEqual(case.return_picking_id.state, "cancel")

    def test_goods_in_shop_cannot_be_cancelled_or_closed(self) -> None:
        case = self._case("waiting_return")
        self._apply(case, "inspection", "receive", quantity=1)
        self.assertEqual(case.state, "received")
        self.assertFalse(case.with_user(self.users["intake"]).can_cancel)
        with self.assertRaises(UserError):
            self._apply(case, "intake", "cancel", decision_note="Muộn")
        with self.assertRaises(UserError):
            case._transition_state("received", "closed")
        self.assertEqual(case.state, "received")

    def test_other_roles_cannot_take_in_or_cancel(self) -> None:
        for role in ROLES:
            if self.users[role].has_group("refund_agent.group_refund_intake"):
                continue
            case = self._case()
            with self.subTest(role=role):
                for step, values in (("reserve", {"method": "counter"}), ("cancel", {"decision_note": "Thử"})):
                    with self.assertRaises(AccessError):
                        self._apply(case, role, step, **values)
                with self.assertRaises(UserError):
                    case.with_user(self.users[role]).action_cancel_request()
                self.assertEqual(case.state, "verified")

    def test_buttons_are_shown_to_the_right_role_only(self) -> None:
        for role, user in self.users.items():
            arch = etree.fromstring(self.env["refund.case"].with_user(user).get_view(
                self.env.ref("refund_agent.view_refund_case_form").id, "form")["arch"])
            shown = bool(arch.xpath("//button[@name='action_cancel_request']"))
            with self.subTest(role=role):
                self.assertEqual(shown, user.has_group("refund_agent.group_refund_intake"))
