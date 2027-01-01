"""Kiểm thử phân luồng Việc của tôi theo role và Biên bản kiểm hàng bất biến."""

import base64

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, new_test_user, tagged

TINY_PNG = base64.b64encode(
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\xcf\xc0"
    b"\x00\x00\x03\x01\x01\x00\x18\xdd\x8d\xb0\x00\x00\x00\x00IEND\xaeB`\x82"
).decode()


@tagged("post_install", "-at_install")
class TestRoleTasksAndReports(TransactionCase):
    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls.users = {
            role: new_test_user(
                cls.env,
                f"rt_{role}",
                f"base.group_user,refund_agent.group_refund_{role}",
            )
            for role in ("intake", "inspection", "manager", "payout", "admin", "report")
        }
        cls.users["intake"].write({"group_ids": [(4, cls.env.ref("sales_team.group_sale_salesman_all_leads").id)]})
        cls.users["inspection"].write({"group_ids": [(4, cls.env.ref("stock.group_stock_user").id)]})
        cls.multi = new_test_user(
            cls.env,
            "rt_multi",
            "base.group_user,refund_agent.group_refund_admin,refund_agent.group_refund_intake,refund_agent.group_refund_inspection",
        )
        cls.currency = cls.env.ref("base.VND")
        cls.currency.active = True
        cls.product = cls.env["product.product"].create({
            "name": "Chuột Role Task", "is_storable": False, "weight": 0.4,
        })
        cls.policy = cls.env["refund.policy"].with_user(cls.users["admin"]).create({
            "name": "Chính sách RT",
            "code": "RT-POL",
            "version": "1",
            "effective_from": "2026-01-01 00:00:00",
            "inspection_rule_ids": [
                Command.create({
                    "name": "Trầy xước vỏ",
                    "kind": "fixed",
                    "amount": 30000,
                    "defect": True,
                    "change": True,
                }),
            ],
        })
        cls.policy.with_user(cls.users["admin"]).action_approve()
        cls.order = cls.env["sale.order"].create({
            "partner_id": cls.env["res.partner"].create({"name": "Khách Role Task"}).id,
            "pricelist_id": cls.env["product.pricelist"].create({"name": "VND RT", "currency_id": cls.currency.id}).id,
            "date_order": "2026-12-20 08:00:00",
            "order_line": [Command.create({
                "product_id": cls.product.id, "product_uom_qty": 3, "price_unit": 450000,
            })],
        })
        cls.order.action_confirm()
        cls.order.picking_ids.move_ids.write({"quantity": 3, "picked": True})
        cls.order.picking_ids.with_context(skip_sms=True, skip_backorder=True).button_validate()

    def _new_case(self, reason="damaged"):
        return self.env["refund.case"].create({
            "line_vals": {
                "sale_line_id": self.order.order_line.id,
                "requested_qty": 1,
                "reason_code": reason,
            },
        })

    def test_role_home_routing(self) -> None:
        cases = (
            ("intake", "Việc tiếp nhận", "search_default_task_todo_intake"),
            ("inspection", "Hàng chờ nhận & kiểm", "search_default_task_todo_inspection"),
            ("manager", "Cần quyết định & Ngoại lệ", "search_default_task_todo_manager"),
            ("payout", "Chờ hoàn tiền", "search_default_task_todo_payout"),
        )
        for role, title, ctx_key in cases:
            with self.subTest(role=role):
                action = self.env["refund.case"].with_user(self.users[role]).action_open_role_home()
                self.assertEqual(action["name"], title)
                self.assertEqual(action["context"].get(ctx_key), 1)
                if role == "payout":
                    self.assertIn(("refund_approver_id", "!=", self.users[role].id), action["domain"])

        admin_action = self.env["refund.case"].with_user(self.users["admin"]).action_open_role_home()
        self.assertEqual(admin_action["res_model"], "refund.policy")

        report_action = self.env["refund.case"].with_user(self.users["report"]).action_open_role_home()
        self.assertEqual(report_action["name"], "Tổng quan Ticket (chỉ đọc)")

        multi_action = self.env["refund.case"].with_user(self.multi).action_open_role_home()
        self.assertEqual(multi_action["name"], "Việc của tôi")
        self.assertEqual(multi_action["domain"], [("turn_role", "in", ["inspection", "intake"])])
        self.assertEqual(multi_action["context"].get("search_default_group_turn_role"), 1)
        self.assertEqual(multi_action["context"].get("rf_view_role"), "all")

        # Chuyển góc nhìn lọc theo vai trò (view-as filter): không đổi quyền thật, chặn vai không hợp lệ.
        admin_views = self.env["refund.case"].with_user(self.users["admin"]).get_available_role_views()
        self.assertEqual([v["key"] for v in admin_views], ["intake", "inspection", "manager", "payout"])
        insp_view = self.env["refund.case"].with_user(self.users["admin"]).action_open_role_home("inspection")
        self.assertEqual(insp_view["name"], "Hàng chờ nhận & kiểm")
        self.assertEqual(insp_view["context"].get("rf_view_role"), "inspection")
        payout_view = self.env["refund.case"].with_user(self.users["admin"]).action_open_role_home("payout")
        self.assertIn(("refund_approver_id", "!=", self.users["admin"].id), payout_view["domain"])
        with self.assertRaises(AccessError):
            self.env["refund.case"].with_user(self.users["inspection"]).action_open_role_home("payout")

        # Xác nhận chạy trực tiếp ir.actions.server (action_refund_home) không lỗi AccessError
        # với cả các role không có quyền write trên refund.case (inspection, manager, payout, report).
        home_action = self.env.ref("refund_agent.action_refund_home")
        for role in ("intake", "inspection", "manager", "payout", "admin", "report"):
            with self.subTest(server_action_role=role):
                res = home_action.with_user(self.users[role]).run()
                self.assertIsInstance(res, dict)
        no_role_user = new_test_user(self.env, "rt_norole", "base.group_user")
        with self.assertRaises(AccessError):
            home_action.with_user(no_role_user).run()

        # Admin và Report có quyền đọc (read-only) trên refund.assessment
        for ro_role in ("admin", "report"):
            model = self.env["refund.assessment"].with_user(self.users[ro_role])
            model.check_access("read")
            with self.assertRaises(AccessError):
                model.check_access("write")
            with self.assertRaises(AccessError):
                model.check_access("create")

    def test_turn_role_and_exception_stored_values(self) -> None:
        case = self._new_case()
        self.assertEqual((case.turn_role, case.task_exception), ("intake", "none"))

        case._mark_order_verified(self.order, fields.Datetime.now())
        self.assertEqual((case.turn_role, case.task_exception), ("intake", "none"))

        self.env["refund.flow"].with_user(self.users["intake"]).create({
            "case_id": case.id, "step": "reserve", "revision": case.version, "method": "counter",
        }).action_apply()
        self.assertEqual((case.turn_role, case.task_exception), ("inspection", "none"))

        # Simulate GHN failed exception
        case.sudo().write({"return_method": "ghn", "shipping_mode": "mock", "shipping_status": "failed"})
        self.assertEqual((case.turn_role, case.task_exception), ("intake", "shipping_issue"))

        # Delivered -> back to inspection, no exception
        case.sudo().write({"shipping_status": "delivered"})
        self.assertEqual((case.turn_role, case.task_exception), ("inspection", "none"))

        # Cancel hold when warehouse still needs to receive/inspect -> stays visible to Kho
        # and flagged as cancel_hold exception so Manager also sees it (K05).
        case.sudo().write({"cancel_hold": "requested"})
        self.assertEqual((case.turn_role, case.task_exception), ("inspection", "cancel_hold"))

        # Cancel hold during GHN shipping (before arrival) or after inspection -> Manager.
        case.sudo().write({"shipping_status": "ready"})
        self.assertEqual((case.turn_role, case.task_exception), ("manager", "cancel_hold"))

        case.sudo().write({"shipping_status": "delivered"})
        case.sudo()._transition_state("waiting_return", "received")
        self.assertEqual((case.turn_role, case.task_exception), ("inspection", "cancel_hold"))

        case.line_id.sudo().write({
            "received_qty": 1,
            "condition_code": "loi_nsx",
            "inspected_at": fields.Datetime.now(),
            "inspection_state": "inspected",
        })
        case.sudo()._transition_state("received", "inspected")
        self.assertEqual((case.turn_role, case.task_exception), ("manager", "cancel_hold"))

    def test_immutable_inspection_report_snapshots_and_rounds(self) -> None:
        case = self._new_case()
        case._mark_order_verified(self.order, fields.Datetime.now())
        self.env["refund.flow"].with_user(self.users["intake"]).create({
            "case_id": case.id, "step": "reserve", "revision": case.version, "method": "counter",
        }).action_apply()
        self.env["refund.flow"].with_user(self.users["inspection"]).create({
            "case_id": case.id, "step": "receive", "revision": case.version, "quantity": 1,
        }).action_apply()
        rule = self.policy.inspection_rule_ids[0]
        self.env["refund.flow"].with_user(self.users["inspection"]).create({
            "case_id": case.id,
            "step": "inspect",
            "revision": case.version,
            "condition": "loi_nsx",
            "seal": "broken",
            "disposition": "fault",
            "inspection_photo": TINY_PNG,
            "inspection_note": "Lần 1: trầy nắp trên",
            "inspection_rule_ids": [Command.set(rule.ids)],
            "complete": True,
        }).action_apply()
        self.assertEqual(case.state, "inspected")
        self.assertEqual(case.turn_role, "intake")
        self.assertEqual(case.inspection_report_count, 1)
        r1 = case.inspection_report_ids[0]
        self.assertEqual(r1.round_no, 1)
        self.assertEqual(r1.policy_id, self.policy)
        self.assertIn("Trầy xước vỏ", r1.checked_rules_text or "")
        self.assertEqual(r1.inspected_by_id, self.users["inspection"])
        self.assertEqual(case.latest_report_id, r1)
        # Sau khi đã có biên bản bất biến, kho không sửa trực tiếp kết quả kiểm qua edit_info
        line_as_insp = case.line_id.with_user(self.users["inspection"])
        insp_info = line_as_insp.edit_info or {}
        self.assertNotIn("condition_code", insp_info)
        self.assertNotIn("inspection_note", insp_info)
        self.assertNotIn("inspection_photo", insp_info)

        # Re-inspect -> round 2 report created, round 1 preserved
        case.line_id.sudo().write({"inspected_at": False, "inspection_state": "not_inspected"})
        case._transition_state("inspected", "received", reason="Kiểm lại")
        self.env["refund.flow"].with_user(self.users["inspection"]).create({
            "case_id": case.id,
            "step": "inspect",
            "revision": case.version,
            "condition": "loi_nsx",
            "seal": "broken",
            "disposition": "fault",
            "inspection_photo": TINY_PNG,
            "inspection_note": "Lần 2: xác nhận lỗi mạch",
            "complete": True,
        }).action_apply()
        self.assertEqual(case.inspection_report_count, 2)
        rounds = sorted(case.inspection_report_ids.mapped("round_no"))
        self.assertEqual(rounds, [1, 2])
        self.assertEqual(r1.inspection_note, "Lần 1: trầy nắp trên")

        # Immutability check
        with self.assertRaises(UserError):
            r1.with_user(self.users["inspection"]).write({"inspection_note": "sửa lén"})
        with self.assertRaises(UserError):
            r1.with_user(self.users["inspection"]).unlink()

        # Company isolation check
        other_company = self.env["res.company"].create({"name": "Công ty khác RT"})
        other_user = new_test_user(
            self.env, "rt_other_co", company_id=other_company.id,
            company_ids=[(6, 0, other_company.ids)],
            groups="base.group_user,refund_agent.group_refund_intake",
        )
        self.assertFalse(self.env["refund.inspection.report"].with_user(other_user).search([("id", "=", r1.id)]))
        with self.assertRaises(AccessError):
            r1.with_user(other_user).check_access("read")

        # actor_role ghi nhận vai trò phía server, bỏ qua giá trị giả mạo từ client.
        ev_spoof = self.env["refund.event"].sudo().create({
            "case_id": case.id,
            "version": case.version,
            "event_type": "inspection_policy",
            "actor_id": self.multi.id,
            "actor_role": "payout",
        })
        self.assertEqual(ev_spoof.actor_role, "inspection")
        ev_single = self.env["refund.event"].sudo().create({
            "case_id": case.id,
            "version": case.version,
            "event_type": "data_updated",
            "actor_id": self.users["inspection"].id,
        })
        self.assertEqual(ev_single.actor_role, "inspection")

        # Open action button works for intake
        act = case.with_user(self.users["intake"]).action_view_inspection_reports()
        self.assertEqual(act["res_model"], "refund.inspection.report")
        self.assertEqual(act["view_mode"], "list,form")
