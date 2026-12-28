from odoo.tests import TransactionCase, new_test_user


class TestRefundSetup(TransactionCase):
    def test_menu_groups(self) -> None:
        roles = ("intake", "inspection", "approval", "payout", "admin", "report")
        expected = {self.env.ref(f"refund_agent.group_refund_{role}") for role in roles}
        menu = self.env.ref("refund_agent.menu_refund_root")
        self.assertFalse(menu.parent_id)
        self.assertEqual(set(menu.group_ids), expected)

    def test_combined_roles(self) -> None:
        user = new_test_user(
            self.env,
            login="refund_staff",
            groups="base.group_user,refund_agent.group_refund_intake,"
            "refund_agent.group_refund_inspection",
        )
        for role in ("intake", "inspection"):
            self.assertTrue(user.has_group(f"refund_agent.group_refund_{role}"))
        for role in ("approval", "payout", "admin", "report"):
            self.assertFalse(user.has_group(f"refund_agent.group_refund_{role}"))
