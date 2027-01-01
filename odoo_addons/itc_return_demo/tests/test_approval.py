"""D28 · Kiểm tra quyền trên nút duyệt với Ticket đã nhận hàng."""

from unittest.mock import patch

from odoo import fields
from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, new_test_user, tagged

from .. import settlement


@tagged("post_install", "-at_install")
class TestDemoApproval(TransactionCase):
    def test_manager_approval_without_configuration_rights(self):
        manager = new_test_user(
            self.env, login="d28_manager", groups="base.group_user,refund_agent.group_refund_manager"
        )
        staff = new_test_user(
            self.env, login="d28_staff",
            groups="base.group_user,refund_agent.group_refund_intake,refund_agent.group_refund_payout",
        )
        admin = new_test_user(
            self.env, login="d28_admin",
            groups="base.group_user,refund_agent.group_refund_admin",
        )
        self.assertFalse(manager.has_group("refund_agent.group_refund_admin"))
        order = self.env.ref("gocsetup_demo.order_so001")
        mouse = order.order_line.filtered(lambda line: line.product_id.default_code == "GS-09")
        case = self.env["refund.case"].create({"line_vals": {
            "sale_line_id": mouse.id, "requested_qty": 1, "reason_code": "damaged",
        }})
        case._mark_order_verified(order, fields.Datetime.now())
        case._transition_state("verified", "waiting_return")
        case._validate_receipt()
        case.line_id.write({
            "received_qty": 1, "return_move_id": case._receipt_move(case.line_id).id,
        })
        case._transition_state("waiting_return", "received")
        case.line_id.write({
            "inspection_state": "inspected", "condition_code": "loi_nsx", "eligible_qty": 1,
            "inspected_at": fields.Datetime.now(), "inspected_by_id": self.env.uid,
        })
        case._transition_state("received", "inspected")
        row = self.env["refund.assessment"].create({
            "company_id": case.company_id.id, "case_id": case.id, "case_name": case.name,
            "case_version": case.version, "evaluated_at": fields.Datetime.now(),
            "route": "refund", "amount_status": "known", "explanation": "Có bồi thường",
            "evidence": {"settlement": {
                "approver": "manager", "total": 1040000, "methods": ["bank_transfer"],
            }},
        })
        row._attach_to_case(case)
        case._transition_state("inspected", "waiting_confirm")
        # Chỉ thay tên cơ sở dữ liệu thử, giữ kiểm tra khóa, vai trò và phiên bản.
        with patch.object(settlement, "DEMO_DATABASE", self.env.cr.dbname):
            case._confirm_customer(row.id)
            for actor in (staff, admin):
                with self.assertRaises(AccessError):
                    case.with_user(actor).action_demo_approve()
                self.assertEqual(case.state, "waiting_approval")
                self.assertFalse(case.approved_assessment_id)
            case.with_user(manager).action_demo_approve()
        self.assertEqual(case.state, "approved")
        self.assertEqual(case.approved_assessment_id, row)
        self.assertEqual(case.refund_approver_id, manager)
        self.assertEqual(case.demo_approver_id, manager)
