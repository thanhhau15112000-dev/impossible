import json
from datetime import UTC, datetime

from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, new_test_user, tagged
from ..services import OrderLineRef, get_policy
from ..services import (
    InspectionResult,
    OrderLineData,
    OrderSnapshot,
    PaymentEvidence,
    TicketSnapshot,
)


@tagged("post_install", "-at_install")
class TestPolicy(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.policy = cls.env["refund.policy"]
        cls.product = cls.env["product.product"].create({"name": "Mouse"})
        cls.order = cls.env["sale.order"].create(
            {
                "partner_id": cls.env.user.partner_id.id,
                "date_order": "2026-02-10 00:00:00",
            }
        )
        line = cls.env["sale.order.line"].create(
            {
                "order_id": cls.order.id,
                "product_id": cls.product.id,
                "price_unit": 400000,
            }
        )
        cls.ref = OrderLineRef("sales", cls.order.id, line.id)
        cls.reader = new_test_user(
            cls.env,
            login="policy_reader",
            groups="base.group_user,refund_agent.group_refund_intake",
        )

    def draft(self):
        parameters = {
            "refund_window_days": 7,
            "exchange_window_days": 30,
            "return_handover_days": 7,
            "shift_lead_max_amount_vnd": 4999999,
            "opened_box_restocking_pct": 10,
            "missing_box_deduction_pct": 2,
            "missing_accessory_deduction_pct_each": 5,
            "frequency_alert_max_count": 3,
            "frequency_alert_window_days": 30,
            "media_retention_days": 90,
            "cash_counter_max_amount_vnd": 5000000,
            "voucher_partial_return_mode": "recover_difference",
            "require_human_approval": True,
            "rounding_unit_vnd": 1,
            "separate_approver_and_cashier": True,
            "frequency_alert_enabled": True,
            "combo_allow_split": False,
            "missing_box_applies_to_defect": False,
            "missing_accessory_applies_to_defect": True,
            "allowed_refund_methods": ["bank_transfer"],
            "special_categories": {},
        }
        document = {
            "policies": [
                {
                    "scope": {"channels": ["sales", "pos"], "applies_to": "all"},
                    "code": "TEST",
                    "version": 1,
                    "name": "Test",
                    "parameters": parameters,
                    "valid_from": "2026-01-01T00:00:00Z",
                    "clauses": [{"code": "CS-2.1", "summary": "Lỗi NSX"}],
                }
            ]
        }
        action = (
            self.env["refund.policy.import"]
            .create(
                {
                    "code": "TEST",
                    "document": json.dumps(document),
                }
            )
            .action_import()
        )
        return self.policy.browse(action["res_id"])

    def lookup(self):
        return get_policy(
            self.policy._session(), self.ref, "defect", self.order.date_order.replace(tzinfo=UTC)
        )

    def test_versions(self):
        old = self.draft()
        self.assertEqual(old.state, "draft")
        old.effective_to = "2026-03-01 00:00:00"
        old.action_approve()
        new = old.copy(
            {
                "version": "2",
                "effective_from": "2026-03-01 00:00:00",
                "effective_to": False,
                "refund_days": 15,
            }
        )
        new.action_approve()
        self.assertEqual(self.lookup().return_window_days, 7)
        self.order.date_order = "2026-03-01 00:00:00"
        self.assertEqual(self.lookup().return_window_days, 15)
        with self.assertRaises(UserError):
            old.refund_days = 15
        with self.assertRaises(UserError):
            old.clauses.write({"summary": "changed"})
        with self.assertRaises(UserError):
            old.unlink()

    def test_assessment_history(self):
        policy = self.draft()
        policy.action_approve()
        ref = self.ref
        date = self.order.date_order.replace(tzinfo=UTC)
        company = self.env.company.id
        partner = self.order.partner_id.id
        line = OrderLineData(
            ref, self.order.name, "SP02", "Mouse", 1, 1, 0, 0, 400000, "known", "mouse"
        )
        order = OrderSnapshot(
            "sales",
            ref.order_id,
            line.order_name,
            company,
            partner,
            date,
            date,
            (line,),
            (PaymentEvidence("p1", 400000, "known", 400000, True, ref),),
            400000,
            "known",
            (),
            "known",
            0,
            0,
        )
        case = self.env["refund.case"].with_user(self.reader).create({
            "intake_channel": "counter",
            "line_vals": {"sale_line_id": ref.line_id, "requested_qty": 1, "reason_code": "damaged"},
        })
        ticket = TicketSnapshot(
            case.id,
            case.name,
            company,
            partner,
            1,
            ref,
            1,
            1,
            1,
            case.line_ids.reason_code,
            "inspected",
            requested_at=date,
            inspection=InspectionResult("inspected", "defect"),
        )
        staff = new_test_user(
            self.env,
            login="assessment_user",
            groups="sales_team.group_sale_manager,refund_agent.group_refund_intake",
        )
        ledger = self.env["refund.assessment"].with_user(staff)
        first = ledger._record_from_snapshots(ticket, order)
        second = ledger._record_from_snapshots(ticket, order)
        self.assertNotEqual(first.id, second.id)
        approver = new_test_user(
            self.env, login="assessment_approver",
            groups="base.group_user,refund_agent.group_refund_approval",
        )
        with self.assertRaises(UserError):
            first._attach_to_case(case)
        second._attach_to_case(case)
        self.assertEqual(case.current_assessment_id, second)
        with self.assertRaises(AccessError):
            second._attach_to_case(case, approved=True)
        with self.assertRaises(AccessError):
            case.write({"approved_assessment_id": second.id})
        with self.assertRaises(AccessError):
            case.write({"cancel_hold": "none"})
        with self.assertRaises(AccessError):
            case.with_user(approver).check_access("write")
        approval = second.with_user(approver)
        case.sudo().write({"cancel_hold": "requested", "cancel_version": case.version})
        with self.assertRaises(UserError):
            approval._attach_to_case(case, approved=True)
        self.assertFalse(case.approved_assessment_id)
        case.sudo().write({"cancel_hold": "none", "cancel_version": 0})
        approval._attach_to_case(case, approved=True)
        self.assertEqual(case.approved_assessment_id, second)
        self.assertEqual(case.version, ticket.version)
        self.assertEqual(first.sudo().evidence["calculation"]["refund_amount"], 400000)
        with self.assertRaises(AccessError):
            first.read(["evidence"])
        self.assertEqual(first.policy_id, policy)
        with self.assertRaises(AccessError):
            first.with_user(self.reader).write({"amount_display": "900000"})
        with self.assertRaises(AccessError):
            ledger.with_user(self.reader).create({"amount_display": "900000"})

    def test_stopped_policy_keeps_history(self):
        policy = self.draft()
        policy.action_approve()
        policy.action_stop()
        self.assertEqual(self.lookup().policy_id, policy.id)
        self.order.date_order = "2099-01-01 00:00:00"
        self.assertIn("policy_at_purchase", self.lookup().missing_data)

    def test_scope_permissions_and_overlap(self):
        draft = self.draft()
        with self.assertRaises(AccessError):
            draft.with_user(self.reader).action_approve()
        draft.product_id = self.env["product.product"].create({"name": "Other"})
        draft.action_approve()
        self.assertIn("policy_at_purchase", self.lookup().missing_data)
        for version in ("2", "3"):
            draft.copy({"version": version, "product_id": self.product.id}).action_approve()
        self.assertIn("ambiguous_policy", self.lookup().missing_data)
