"""Việc cần làm của Odoo đi theo vai đang giữ Ticket."""

from odoo import Command
from odoo.tests import TransactionCase, new_test_user, tagged

from ..models.refund_case import _STATE_TRANSITION


@tagged("post_install", "-at_install")
class TestRoleActivity(TransactionCase):
    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()

        def user(login, role, **values):
            return new_test_user(cls.env, login, f"base.group_user,refund_agent.group_refund_{role}", **values)

        cls.intake = user("ra_intake", "intake")
        cls.inspection = user("ra_kho", "inspection")
        cls.manager = user("ra_manager", "manager")
        cls.payout = user("ra_payout", "payout")
        cls.payout_other = user("ra_payout2", "payout")
        cls.admin = user("ra_admin", "admin")
        other = cls.env["res.company"].create({"name": "Cửa hàng khác RA"})
        cls.outsider = user("ra_outsider", "intake", company_id=other.id, company_ids=[Command.set(other.ids)])
        product = cls.env["product.product"].create({"name": "Bàn phím RA", "is_storable": False})
        cls.order = cls.env["sale.order"].create({
            "partner_id": cls.env["res.partner"].create({"name": "Khách RA"}).id,
            "order_line": [Command.create({"product_id": product.id, "product_uom_qty": 2, "price_unit": 100000})],
        })
        cls.order.action_confirm()
        cls.order.picking_ids.move_ids.write({"quantity": 2, "picked": True})
        cls.order.picking_ids.with_context(skip_sms=True, skip_backorder=True).button_validate()

    def _case(self):
        return self.env["refund.case"].create({"line_vals": {
            "sale_line_id": self.order.order_line.id, "requested_qty": 1, "reason_code": "damaged"}})

    def _todo(self, case):
        self.env.flush_all()
        case.invalidate_recordset(["activity_ids"])
        ours = self.env.ref("refund_agent.mail_activity_role_turn")
        mine = case.activity_ids.filtered(lambda act: act.activity_type_id == ours)
        users = (self.intake | self.inspection | self.manager | self.payout | self.payout_other
                 | self.admin | self.outsider)
        return sorted(act.user_id.login for act in mine if act.user_id in users)

    def _set(self, case, **values):
        # Chỉ kiểm việc đi theo vai, điều kiện chuyển bước đã có test riêng.
        case.sudo().with_context(refund_allow_state_write=_STATE_TRANSITION).write(values)
        return self._todo(case)

    def test_activity_follows_the_role_holding_the_ticket(self) -> None:
        case = self._case()
        self.assertEqual(self._todo(case), ["ra_intake"])
        self.assertEqual(self._set(case, state="waiting_return", return_method="counter"), ["ra_kho"])
        self.assertEqual(self._set(case, state="received"), ["ra_kho"])
        self.assertEqual(self._set(case, state="waiting_approval"), ["ra_manager"])
        self.assertEqual(self._set(case, state="approved"), ["ra_payout", "ra_payout2"])
        self.assertEqual(self._set(case, state="closed"), [])
        self.assertFalse(case.sudo().activity_ids)

    def test_one_activity_per_person_and_title_follows_the_state(self) -> None:
        case = self._case()
        self._set(case, state="waiting_return", return_method="counter")
        first = case.sudo().activity_ids.filtered(lambda act: act.user_id == self.inspection)
        self._set(case, return_method="counter")
        self.assertEqual(case.sudo().activity_ids.filtered(lambda act: act.user_id == self.inspection), first)
        self._set(case, state="received")
        later = case.sudo().activity_ids.filtered(lambda act: act.user_id == self.inspection)
        self.assertEqual(len(later), 1)
        self.assertNotEqual(later.summary, "")
        self.assertTrue(later.summary.startswith("Kho: "))

    def test_approver_does_not_get_the_payout_activity(self) -> None:
        case = self._case()
        self._set(case, state="waiting_approval")
        case.sudo().write({"refund_approver_id": self.payout.id})
        self.assertEqual(self._set(case, state="approved"), ["ra_payout2"])

    def test_activity_shows_in_the_user_menu_and_creator_is_not_subscribed(self) -> None:
        case = self._case()
        self.env.flush_all()
        groups = self.env["res.users"].with_user(self.intake)._get_activity_groups()
        self.assertIn("refund.case", [group["model"] for group in groups])
        self.assertNotIn(self.env.user.partner_id, case.message_partner_ids)

    def test_menu_filter_shows_only_my_tickets(self) -> None:
        case = self._case()
        self.env.flush_all()
        arch = self.env["refund.case"].with_user(self.intake).get_view(view_type="search")["arch"]
        self.assertIn("activity_ids.user_id", arch)
        mine = [("activity_ids.user_id", "=", self.intake.id)]
        theirs = [("activity_ids.user_id", "=", self.inspection.id)]
        self.assertIn(case, self.env["refund.case"].with_user(self.intake).search(mine))
        self.assertNotIn(case, self.env["refund.case"].with_user(self.inspection).search(theirs))
        for name in ("filter_activities_my", "activities_overdue", "activities_today"):
            self.assertIn(f'name="{name}"', arch)
