"""Đóng Ticket: trả nhiều lần cùng sản phẩm và khách nhận lại hàng."""

from types import SimpleNamespace
from unittest.mock import patch

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, new_test_user, tagged

# Tính tiền có test riêng; ở đây chỉ cần đề xuất nhận lại hàng bình thường.
OFFER = SimpleNamespace(route="standard", evidence={})


@tagged("post_install", "-at_install")
class TestCloseTicket(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        sales = "base.group_user,sales_team.group_sale_salesman_all_leads,"
        cls.intake = new_test_user(cls.env, "close_intake", sales + "refund_agent.group_refund_intake")
        cls.inspector = new_test_user(cls.env, "close_inspector", sales + "refund_agent.group_refund_inspection")
        cls.approver = new_test_user(cls.env, "close_approver", "base.group_user,refund_agent.group_refund_manager")
        cls.product = cls.env["product.product"].create({"name": "Chuột không sê-ri", "is_storable": True})
        cls.partner = cls.env["res.partner"].create({"name": "Khách thử", "email": "khach@localhost.test"})
        currency = cls.env.ref("base.VND")
        currency.active = True
        cls.pricelist = cls.env["product.pricelist"].create({"name": "VND thử", "currency_id": currency.id})
        cls.warehouse = cls.env["stock.warehouse"].search([("company_id", "=", cls.env.company.id)], limit=1)
        cls.env["stock.quant"]._update_available_quantity(cls.product, cls.warehouse.lot_stock_id, 10)

    def _received_case(self):
        order = self.env["sale.order"].create({
            "partner_id": self.partner.id, "pricelist_id": self.pricelist.id,
            "order_line": [Command.create({
                "product_id": self.product.id, "product_uom_qty": 1, "price_unit": 100000,
            })],
        })
        order.action_confirm()
        order.picking_ids.move_ids.write({"quantity": 1, "picked": True})
        order.picking_ids.with_context(skip_sms=True, skip_backorder=True).button_validate()
        case = self.env["refund.case"].create({"line_vals": {
            "sale_line_id": order.order_line.id, "requested_qty": 1, "reason_code": "damaged",
        }})
        case._mark_order_verified(order, fields.Datetime.now())
        case._transition_state("verified", "waiting_return")
        self.env["refund.flow"].with_user(self.inspector).create({
            "case_id": case.id, "step": "receive", "revision": case.version, "quantity": 1,
        }).action_apply()
        self.assertEqual(case.state, "received")
        return case

    def _waiting_stock(self, case):
        """Số còn dùng được và số đang bị giữ ở khu chờ kiểm."""
        self.env.invalidate_all()
        quants = self.env["stock.quant"].search([
            ("product_id", "=", self.product.id),
            ("location_id", "=", case.return_picking_id.move_ids.location_dest_id.id),
        ])
        return sum(quants.mapped("quantity")), sum(quants.mapped("reserved_quantity"))

    def test_second_return_of_same_product_can_leave_waiting_area(self):
        for turn in ("lần đầu", "lần hai"):
            with self.subTest(turn):
                case = self._received_case()
                case.line_ids.sudo().write({"disposition": "stock"})
                case.sudo()._route_accepted(OFFER)
                self.assertEqual(self._waiting_stock(case), (0, 0))

    def _declined_case(self):
        case = self._received_case()
        self.env["refund.flow"].with_user(self.inspector).create({
            "case_id": case.id, "step": "inspect", "revision": case.version, "condition": "khong_loi",
            "seal": "intact", "disposition": "stock", "complete": True, "inspection_note": "Máy chạy tốt",
        }).action_apply()
        self.assertEqual(case.state, "inspected")
        case.sudo().write({"customer_choice": "decline"})
        return case

    def _close(self, case, user):
        """Chức năng mô phỏng chỉ chạy ở gocsetup_demo nên thay bước khóa."""
        model = type(self.env["refund.case"])
        with patch.object(model, "_demo_lock", lambda case, state, role=None: OFFER):
            case.with_user(user).action_demo_close()

    def test_approver_closes_when_customer_takes_goods_back(self):
        case = self._declined_case()
        by_intake, by_approver = case.with_user(self.intake), case.with_user(self.approver)
        self.assertEqual((by_intake.can_close, by_intake.waiting_approver_close), (False, True))
        self.assertTrue(by_approver.can_close)
        with self.assertRaises(AccessError):
            self._close(case, self.intake)

        def todo():
            self.env.flush_all()
            case.invalidate_recordset(["activity_ids"])
            return case.sudo().activity_ids.user_id

        # Chưa chọn cách trả lại hàng thì việc ở Tiếp nhận, chọn xong mới sang Quản lý.
        self.assertIn(self.intake, todo())
        self.assertNotIn(self.approver, todo())
        with self.assertRaisesRegex(UserError, "Chọn cách bàn giao"), self.env.cr.savepoint():
            self._close(case, self.approver)
        by_intake.return_channel = "counter"
        self.assertIn(self.approver, todo())
        self.assertNotIn(self.intake, todo())
        self._close(case, self.approver)
        self.assertEqual(case.state, "closed")
        self.assertFalse(todo())
        self.assertFalse(case.payment_id)
        self.assertEqual(self._waiting_stock(case), (0, 0))
        handoff = case.return_picking_id.move_ids.returned_move_ids
        self.assertEqual((handoff.state, handoff.location_dest_id.usage), ("done", "customer"))

    def test_only_intake_closes_paid_ticket(self):
        case = self._received_case()
        case.invalidate_recordset()
        self.env.cr.execute("UPDATE refund_case SET state = 'paid' WHERE id = %s", [case.id])
        self.env.invalidate_all()
        self.assertTrue(case.with_user(self.intake).can_close)
        self.assertFalse(case.with_user(self.approver).can_close)
        with self.assertRaises(AccessError):
            self._close(case, self.approver)
