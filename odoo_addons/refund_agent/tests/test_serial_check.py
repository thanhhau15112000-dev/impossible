"""Sê-ri không đối chiếu được ở bước nhận hàng trả (CS-3.4)."""

import json
from typing import Any

from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, TransactionCase, new_test_user, tagged

# Ảnh PNG 1x1 đủ để Odoo nhận là ảnh.
PHOTO = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
PRICE = 100000

POLICY = {
    "refund_window_days": 7, "exchange_window_days": 30, "return_handover_days": 7,
    "shift_lead_max_amount_vnd": 4999999, "opened_box_restocking_pct": 10,
    "missing_box_deduction_pct": 2, "missing_accessory_deduction_pct_each": 5,
    "frequency_alert_max_count": 3, "frequency_alert_window_days": 30, "media_retention_days": 90,
    "cash_counter_max_amount_vnd": 5000000, "voucher_partial_return_mode": "recover_difference",
    "require_human_approval": True, "rounding_unit_vnd": 1, "separate_approver_and_cashier": True,
    "frequency_alert_enabled": True, "combo_allow_split": False, "missing_box_applies_to_defect": False,
    "missing_accessory_applies_to_defect": True, "allowed_refund_methods": ["bank_transfer"],
    "special_categories": {},
}


@tagged("post_install", "-at_install")
class TestSerialCheck(TransactionCase):
    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        staff = ("base.group_user,sales_team.group_sale_manager,stock.group_stock_user,"
                 "point_of_sale.group_pos_user,")
        cls.intake = new_test_user(
            cls.env, "serial_intake", staff + "account.group_account_invoice,refund_agent.group_refund_intake")
        cls.inspector = new_test_user(
            cls.env, "serial_inspector", staff + "refund_agent.group_refund_inspection")
        # Người duyệt và Quản lý không có quyền bán hàng, quầy hay kho.
        cls.approver = new_test_user(
            cls.env, "serial_approver", "base.group_user,refund_agent.group_refund_approval")
        cls.manager = new_test_user(
            cls.env, "serial_manager", "base.group_user,refund_agent.group_refund_manager")
        parent = cls.env["product.category"].create({"name": "Góc Setup"})
        cls.category = cls.env["product.category"].create({"name": "Chuột", "parent_id": parent.id})
        cls.partner = cls.env["res.partner"].create({"name": "Khách thử"})
        currency = cls.env.ref("base.VND")
        currency.active = True
        cls.pricelist = cls.env["product.pricelist"].create({"name": "VND thử", "currency_id": currency.id})
        cls.stock = cls.env["stock.warehouse"].search(
            [("company_id", "=", cls.env.company.id)], limit=1).lot_stock_id

    def _sale(self, serials: tuple[str, ...]) -> Any:
        """Đơn đã giao, mỗi sản phẩm một sê-ri trên một dòng."""
        products = []
        for name in serials:
            product = self.env["product.product"].create({
                "name": f"Chuột {name}", "is_storable": True, "tracking": "serial",
                "categ_id": self.category.id,
            })
            lot = self.env["stock.lot"].create({"name": name, "product_id": product.id})
            self.env["stock.quant"]._update_available_quantity(product, self.stock, 1, lot_id=lot)
            products.append(product)
        order = self.env["sale.order"].create({
            "partner_id": self.partner.id, "pricelist_id": self.pricelist.id,
            "order_line": [Command.create({
                "product_id": product.id, "product_uom_qty": 1, "price_unit": PRICE,
                "tax_ids": [Command.clear()],
            }) for product in products],
        })
        order.action_confirm()
        order.picking_ids.action_assign()
        order.picking_ids.move_ids.picked = True
        order.picking_ids.with_context(skip_sms=True, skip_backorder=True).button_validate()
        return order

    def _pos_sale(self, lines: tuple[tuple[str, ...], ...], deferred: bool = False) -> Any:
        """Đơn tại quầy đã xuất kho, mỗi dòng một sản phẩm kèm các sê-ri đã quét."""
        currency = self.pricelist.currency_id
        journals = self.env["account.journal"]
        sales = journals.create({"name": "Quầy VND", "type": "sale", "code": "PSNS", "currency_id": currency.id})
        cash = journals.create({"name": "Tiền mặt quầy", "type": "cash", "code": "PSNC", "currency_id": currency.id})
        method = self.env["pos.payment.method"].create(
            {"name": "Ghi nợ", "split_transactions": True, "journal_id": False} if deferred
            else {"name": "Tiền mặt", "journal_id": cash.id})
        config = self.env["pos.config"].create({"name": "Quầy thử sê-ri", "journal_id": sales.id})
        config.payment_method_ids = [Command.set(method.ids)]
        session = self.env["pos.session"].create({"config_id": config.id})
        session.action_pos_session_open()
        shelf = config.picking_type_id.default_location_src_id
        values = []
        for serials in lines:
            product = self.env["product.product"].create({
                "name": f"Chuột {serials[0]}", "is_storable": True, "tracking": "serial",
                "categ_id": self.category.id,
            })
            for name in serials:
                lot = self.env["stock.lot"].create({"name": name, "product_id": product.id})
                self.env["stock.quant"]._update_available_quantity(product, shelf, 1, lot_id=lot)
            total = PRICE * len(serials)
            values.append(Command.create({
                "product_id": product.id, "qty": len(serials), "price_unit": PRICE,
                "price_subtotal": total, "price_subtotal_incl": total, "tax_ids": [Command.clear()],
                "pack_lot_ids": [Command.create({"lot_name": name}) for name in serials],
            }))
        total = PRICE * sum(map(len, lines))
        order = self.env["pos.order"].create({
            "session_id": session.id, "partner_id": self.partner.id, "lines": values,
            "amount_tax": 0, "amount_total": total, "amount_paid": 0, "amount_return": 0,
        })
        order.add_payment({"pos_order_id": order.id, "amount": total, "payment_method_id": method.id})
        order.action_pos_order_paid()
        order._create_order_picking()
        self.assertEqual(order.picking_ids.mapped("state"), ["done"])
        self.assertEqual(sorted(order.picking_ids.move_line_ids.lot_id.mapped("name")), sorted(sum(lines, ())))
        return order

    def _waiting_case(self, order: Any) -> Any:
        key, lines = (("pos_line_id", order.lines) if order._name == "pos.order"
                      else ("sale_line_id", order.order_line))
        case = self.env["refund.case"].create({"line_ids": [Command.create({
            key: line.id, "requested_qty": 1, "reason_code": "damaged",
        }) for line in lines]})
        case._mark_order_verified(order, order.date_order)
        self._apply(case, self.intake, step="reserve", method="counter")
        self.assertEqual(case.state, "waiting_return")
        return case

    def _apply(self, case: Any, user: Any, **values: Any) -> Any:
        return self.env["refund.flow"].with_user(user).create(
            {"case_id": case.id, "revision": case.version, **values}).action_apply()

    def _report(self, case: Any, serials: str = "", **values: Any) -> Any:
        return self._apply(case, self.inspector, **{
            "step": "receive", "quantity": case.requested_qty, "serials": serials,
            "serial_escalate": True, "serial_photo": PHOTO, "serial_note": "Tem bị mờ", **values})

    def _decide(self, case: Any, decision: str, user: Any = None, **values: Any) -> Any:
        return self._apply(case, user or self.manager, **{
            "step": "serial", "serial_decision": decision,
            "decision_note": "Đối chiếu hóa đơn và hộp", **values})

    def _manager_form(self, case: Any, decision: str) -> Any:
        """Mở form Ticket rồi form quyết định đúng như Quản lý thao tác trên giao diện."""
        ticket = Form(case.with_user(self.manager), view="refund_agent.view_refund_case_form")
        self.assertEqual((ticket.flow_step, ticket.serial_expected), ("serial", case.serial_expected))
        action = case.with_user(self.manager).with_context(serial_decision=decision).action_flow()
        form = Form(self.env["refund.flow"].with_user(self.manager).with_context(action["context"]),
                    view="refund_agent.view_return_flow")
        self.assertEqual((form.serial_decision, form.serial_expected), (decision, case.serial_expected))
        return form

    def _assert_nothing_received(self, case: Any) -> None:
        self.assertEqual(case.state, "waiting_return")
        self.assertNotEqual(case.return_picking_id.state, "done")
        self.assertEqual(sum(case.line_ids.mapped("received_qty")), 0)
        self.assertFalse(case.current_assessment_id)

    def test_unreadable_waits_for_manager(self) -> None:
        case = self._waiting_case(self._sale(("SN-1",)))
        self._report(case)
        self._assert_nothing_received(case)
        self.assertEqual(case.line_id.serial_status, "unreadable")
        self.assertEqual((case.serial_expected, case.serial_report_note), ("SN-1", "Tem bị mờ"))
        self.assertEqual((case.flow_step, case.next_hint), ("serial", "Quản lý xác minh sê-ri."))
        self.assertFalse(case.serial_mismatched)
        # Đang giữ hàng của khách nên không hủy được, kể cả gọi thẳng máy chủ.
        self.assertFalse(case.with_user(self.intake).can_cancel)
        with self.assertRaises(UserError), self.env.cr.savepoint():
            case.with_user(self.intake)._transition_state(
                "waiting_return", "cancelled", reason="Khách đổi ý")
        with self.assertRaisesRegex(UserError, "Hồ sơ đã thay đổi"), self.env.cr.savepoint():
            self._apply(case, self.inspector, step="receive", quantity=1, serials="SN-1")
        receipt = case.return_picking_id.with_user(self.manager)
        self.assertEqual(receipt.sudo().refund_next_step, "serial")

        for user in (self.inspector, self.approver, self.intake):
            with self.assertRaises(AccessError), self.env.cr.savepoint():
                self._decide(case, "accept", user=user)
        with self.assertRaisesRegex(UserError, "ghi căn cứ"), self.env.cr.savepoint():
            self._decide(case, "accept", decision_note=" ")

        form = self._manager_form(case, "accept")
        form.decision_note = "Đối chiếu hóa đơn và hộp"
        form.save().action_apply()
        self.assertEqual(case.state, "received")
        self.assertEqual(case.line_id.serial_status, "matched")
        self.assertEqual(case.return_picking_id.state, "done")
        self.assertEqual(case.return_picking_id.move_ids.move_line_ids.lot_id.name, "SN-1")
        self.assertEqual(case.line_id.return_move_id, case.return_picking_id.move_ids)
        kinds = case.event_ids.mapped("event_type")
        self.assertIn("serial_report", kinds)
        self.assertIn("serial_decision", kinds)
        self.assertEqual(case.event_ids.filtered(lambda e: e.event_type == "serial_decision").actor_id,
                         self.manager)

    def test_other_serial_is_returned_to_customer(self) -> None:
        order = self._sale(("SN-2",))
        case = self._waiting_case(order)
        receipt = case.return_picking_id
        typed = self.env["refund.flow"].with_user(self.inspector).create({
            "case_id": case.id, "step": "receive", "revision": case.version,
            "serials": "SN-X", "serial_escalate": True})
        self.assertIn("Sẽ báo sê-ri khác", typed.serial_hint)
        typed.serials = False
        self.assertIn("Sẽ báo tem không đọc được", typed.serial_hint)
        self._report(case, "SN-X", serial_note="Mã trên hàng khác mã đã giữ")
        self._assert_nothing_received(case)
        self.assertEqual(case.line_id.serial_status, "mismatched")
        self.assertEqual(case.serial_report_read, "SN-X")
        self.assertTrue(case.serial_mismatched)

        with self.assertRaisesRegex(UserError, "không được nhận vào lô này"), self.env.cr.savepoint():
            self._decide(case, "accept")
        with self.assertRaisesRegex(UserError, "trả lại hàng"), self.env.cr.savepoint():
            self._decide(case, "reject")
        self._assert_nothing_received(case)

        form = self._manager_form(case, "reject")
        form.decision_note = "Đối chiếu hóa đơn và hộp"
        form.handed_back = True
        form.save().action_apply()
        self.assertEqual(case.state, "cancelled")
        self.assertEqual(receipt.state, "cancel")
        self.assertFalse(case.return_picking_id)
        # Sê-ri được nhả, khách mang đúng chiếc tới thì lập Ticket mới được.
        again = self._waiting_case(order)
        self.assertEqual(again.line_id.reserved_serials, "SN-2")

    def test_delivered_shipment_can_still_be_refused(self) -> None:
        case = self._waiting_case(self._sale(("SN-3",)))
        case.sudo().write({"return_method": "ghn", "shipping_status": "delivered"})
        self._report(case, "SN-X")
        self._decide(case, "reject", handed_back=True)
        self.assertEqual(case.state, "cancelled")

    def test_report_needs_evidence_and_a_missing_serial(self) -> None:
        case = self._waiting_case(self._sale(("SN-4",)))
        for values, message in (
            ({"serial_note": " "}, "ảnh sê-ri"),
            ({"serial_photo": False}, "ảnh sê-ri"),
            ({"quantity": 0}, "đủ số lượng"),
            ({"serials": "SN-4, SN-X"}, "Không thiếu sê-ri"),
        ):
            with self.subTest(values), self.assertRaisesRegex(UserError, message), self.env.cr.savepoint():
                self._report(case, **values)
        # Gõ nhầm mà không chọn chuyển Quản lý thì chỉ cảnh báo, không lưu gì.
        with self.assertRaisesRegex(UserError, "Thiếu: SN-4. Thừa: SN-X."), self.env.cr.savepoint():
            self._apply(case, self.inspector, step="receive", quantity=1, serials="SN-X")
        self.assertEqual((case.line_id.serial_status, case.flow_step), ("unknown", "receive"))

    def test_warehouse_without_sales_rights(self) -> None:
        warehouse = new_test_user(
            self.env, "serial_warehouse",
            "base.group_user,sales_team.group_sale_salesman,stock.group_stock_user,"
            "refund_agent.group_refund_inspection")

        def someone_elses_order(serial: str) -> Any:
            order = self._sale((serial,))
            order.user_id = self.env.ref("base.user_admin")
            self.assertFalse(order.with_user(warehouse).has_access("read"))
            return order

        def receive_form(case: Any) -> Any:
            Form(case.with_user(warehouse), view="refund_agent.view_refund_case_form")
            action = case.with_user(warehouse).action_flow()
            return Form(self.env["refund.flow"].with_user(warehouse).with_context(action["context"]),
                        view="refund_agent.view_return_flow")

        case = self._waiting_case(someone_elses_order("SN-7"))
        form = receive_form(case)
        form.serial_escalate = True
        form.serial_photo = PHOTO
        form.serial_note = "Tem bị mờ"
        form.save().action_apply()
        self.assertEqual((case.flow_step, case.line_id.serial_status), ("serial", "unreadable"))

        other = self._waiting_case(someone_elses_order("SN-8"))
        form = receive_form(other)
        form.serials = "SN-8"
        form.save().action_apply()
        self.assertEqual((other.state, other.line_id.serial_status), ("received", "matched"))

    def test_serial_status_is_not_editable(self) -> None:
        case = self._waiting_case(self._sale(("SN-5",)))
        self._report(case)
        for user in (self.inspector, self.intake):
            with self.assertRaises(AccessError), self.env.cr.savepoint():
                case.line_id.with_user(user).write({"serial_status": "matched"})
        with self.assertRaises(AccessError), self.env.cr.savepoint():
            case.with_user(self.intake).write({"serial_report_note": "Sửa"})
        order = self._sale(("SN-6",))
        with self.assertRaises(AccessError), self.env.cr.savepoint():
            self.env["refund.case"].with_user(self.intake).create({"line_vals": {
                "sale_line_id": order.order_line.id, "requested_qty": 1, "serial_status": "matched",
            }})

    def test_one_bad_line_holds_the_whole_ticket(self) -> None:
        case = self._waiting_case(self._sale(("SN-7", "SN-8")))
        with self.assertRaisesRegex(UserError, "nhập nhiều lần"), self.env.cr.savepoint():
            self._report(case, "SN-7, SN-7")
        self._report(case, "SN-7")
        self._assert_nothing_received(case)
        statuses = {x.reserved_serials: x.serial_status for x in case.line_ids}
        self.assertEqual(statuses, {"SN-7": "unknown", "SN-8": "unreadable"})
        self._decide(case, "accept")
        self.assertEqual(case.state, "received")
        self.assertEqual(case.line_ids.mapped("serial_status"), ["matched", "matched"])

    def test_intake_picks_one_serial_on_the_reserve_form(self) -> None:
        product = self.env["product.product"].create({
            "name": "Chuột hai chiếc", "is_storable": True, "tracking": "serial", "categ_id": self.category.id,
        })
        for name in ("SN-10", "SN-11"):
            lot = self.env["stock.lot"].create({"name": name, "product_id": product.id})
            self.env["stock.quant"]._update_available_quantity(product, self.stock, 1, lot_id=lot)
        order = self.env["sale.order"].create({
            "partner_id": self.partner.id, "pricelist_id": self.pricelist.id,
            "order_line": [Command.create({"product_id": product.id, "product_uom_qty": 2, "price_unit": PRICE})],
        })
        order.action_confirm()
        order.picking_ids.action_assign()
        order.picking_ids.move_ids.picked = True
        order.picking_ids.with_context(skip_sms=True, skip_backorder=True).button_validate()
        case = self.env["refund.case"].create({"line_vals": {
            "sale_line_id": order.order_line.id, "requested_qty": 1, "reason_code": "damaged",
        }})
        case._mark_order_verified(order, order.date_order)
        action = case.with_user(self.intake).action_flow()
        form = Form(self.env["refund.flow"].with_user(self.intake).with_context(action["context"]),
                    view="refund_agent.view_return_flow")
        form.method = "counter"
        form.selected_lots.clear()  # Bản demo có thể đã chọn sẵn một sê-ri.
        form.selected_lots.add(self.env["stock.lot"].search([("name", "=", "SN-11"), ("product_id", "=", product.id)]))
        form.save().action_apply()
        self.assertEqual((case.state, case.line_id.reserved_serials), ("waiting_return", "SN-11"))

    def _paid_sale(self, paid: int) -> Any:
        order = self._sale(("SN-9",))
        invoice = order._create_invoices()
        invoice.action_post()
        if paid:
            self.env["account.payment.register"].with_context(
                active_model="account.move", active_ids=invoice.ids,
            ).create({"amount": paid})._create_payments()
        return order

    def _proposal_after_manager_accepts(self, order: Any) -> Any:
        """Đi hết từ báo sê-ri đến tính tiền."""
        document = {"policies": [{
            "scope": {"channels": ["sales", "pos"], "applies_to": "all"}, "code": "SERIAL", "version": 1,
            "name": "Thử sê-ri", "parameters": POLICY, "valid_from": "2026-01-01T00:00:00Z",
            "clauses": [{"code": "CS-2.1", "summary": "Lỗi NSX"}],
        }]}
        imported = self.env["refund.policy.import"].create(
            {"code": "SERIAL", "document": json.dumps(document)}).action_import()
        self.env["refund.policy"].browse(imported["res_id"]).action_approve()
        case = self._waiting_case(order)
        self._report(case)
        self._decide(case, "accept")
        self._apply(case, self.inspector, step="inspect", condition="loi_nsx", seal="broken",
                    disposition="fault", complete=True, inspection_photo=PHOTO)
        self.assertEqual(case.state, "inspected")
        case.with_user(self.intake).action_flow()
        return case

    def test_inspection_policy_preview_and_record(self) -> None:
        order = self._paid_sale(PRICE)
        case = self._waiting_case(order)
        self._report(case)
        self._decide(case, "accept")
        flow = self.env["refund.flow"].with_user(self.inspector).create({
            "case_id": case.id, "revision": case.version, "step": "inspect",
            "condition": "loi_nsx", "seal": "broken", "inspection_photo": PHOTO,
            "complete": True, "missing_box": True,
        })
        self.assertIn("Chưa xác định", flow.policy_warning)
        policy = self.env["refund.policy"].create({
            "name": "Kiểm hàng", "code": "CHECK", "effective_from": "2020-01-01 00:00:00",
            "box_on_defect": True, "box_pct": 3, "accessory_pct": 4,
        })
        policy.action_approve()
        policy.copy({"box_pct": 9})
        flow.invalidate_recordset()
        self.assertIn("CHECK", flow.policy_caption)
        self.assertEqual(flow.box_rule, "Trừ 3%")
        flow.condition = "giao_sai"
        self.assertIn("xác minh", flow.policy_warning)
        self.assertFalse(flow.box_rule)
        flow.write({"condition": "loi_nsx", "missing_accessory_count": 2})
        self.assertIn("8%", flow.accessory_rule)
        with self.assertRaises(UserError):
            flow.action_apply()
        flow.missing_accessories = "Cáp, sạc"
        flow.action_apply()
        self.assertTrue(case.line_id.box_missing)
        event = case.event_ids.filtered(lambda e: e.event_type == "inspection_policy")
        self.assertIn("Trừ 3%", event.reason)
        self.assertIn("Cáp, sạc", event.reason)
        case.with_user(self.intake).action_flow()
        self.assertEqual(case.current_assessment_id.sudo().evidence["settlement"]["total"], PRICE * 89 // 100)

    def test_rule_review_requires_reinspection(self) -> None:
        case = self._waiting_case(self._paid_sale(PRICE))
        self._report(case)
        self._decide(case, "accept")
        policy = self.env["refund.policy"].create({
            "name": "Kiểm lại", "code": "HOLD", "effective_from": "2020-01-01 00:00:00",
            "inspection_rule_ids": [Command.create({"name": "Kiểm tem", "kind": "review", "defect": True})],
        })
        policy.action_approve()
        self._apply(case, self.inspector, step="inspect", condition="loi_nsx", seal="broken",
                    complete=True, inspection_photo=PHOTO,
                    inspection_rule_ids=[Command.set(policy.inspection_rule_ids.ids)])
        case.with_user(self.intake).action_flow()
        self.assertTrue(case.rule_review)
        self.assertEqual(case.current_assessment_id.route, "review")
        row = case.current_assessment_id.id
        with self.assertRaises(UserError):
            self._apply(case, self.intake, step="resolve", resolution="accept", assessment=row)
        self._apply(case, self.intake, step="resolve", resolution="recheck", assessment=row)
        self.assertEqual(case.state, "received")
        self._apply(case, self.inspector, step="inspect", condition="loi_nsx", seal="broken",
                    complete=True, inspection_photo=PHOTO)
        case.with_user(self.intake).action_flow()
        self.assertEqual(case.state, "waiting_confirm")

    def test_mismatched_finding_changes_rules_only_after_verification(self):
        case = self._waiting_case(self._paid_sale(PRICE))
        self._report(case)
        self._decide(case, "accept")
        policy = self.env["refund.policy"].create({
            "name": "Đối chiếu", "code": "D19", "effective_from": "2020-01-01 00:00:00",
            "inspection_rule_ids": [
                Command.create({"name": "Thiếu sách", "amount": 20000, "defect": True}),
                Command.create({"name": "Thiếu túi", "amount": 10000, "wrong": True}),
            ],
        })
        policy.action_approve()
        defect, wrong = policy.inspection_rule_ids
        flow = self.env["refund.flow"].with_user(self.inspector).create({
            "case_id": case.id, "revision": case.version, "step": "inspect",
            "condition": "loi_nsx", "seal": "broken", "inspection_photo": PHOTO, "complete": True,
        })
        flow.condition = False
        self.assertFalse(flow.available_rule_ids)
        self.assertFalse(flow.preview_refund)
        flow.condition = "khong_loi"
        self.assertFalse(flow.available_rule_ids)
        self.assertFalse(flow.preview_refund)
        flow.condition = "loi_nsx"
        flow.inspection_rule_ids = defect
        flow.condition = "giao_sai"
        flow._keep_applicable_rules()
        self.assertFalse(flow.inspection_rule_ids)
        self.assertEqual(flow.available_rule_ids.ids, wrong.ids)
        self.assertIn("xác minh", flow.policy_warning)
        flow.inspection_rule_ids = wrong
        self.assertFalse(flow.preview_refund)
        flow.action_apply()
        case.with_user(self.intake).action_flow()
        row = case.current_assessment_id
        self.assertEqual(row.route, "review")
        self._apply(case, self.intake, step="resolve", resolution="accept", assessment=row.id)
        self.assertEqual(case.current_assessment_id.sudo().evidence["settlement"]["total"], PRICE - 10000)

    def test_custom_inspection_rule(self) -> None:
        case = self._waiting_case(self._paid_sale(PRICE))
        self._report(case)
        self._decide(case, "accept")
        policy = self.env["refund.policy"].create({
            "name": "Bổ sung", "code": "EXTRA", "effective_from": "2020-01-01 00:00:00",
            "inspection_rule_ids": [
                Command.create({"name": "Thiếu sách", "amount": 20000, "defect": True}),
                Command.create({"name": "Đã tắt", "enabled": False, "defect": True, "amount": 100}),
                Command.create({"name": "Chỉ đổi ý", "amount": 100}),
                Command.create({"name": "Thiếu túi", "kind": "percent", "amount": 3, "defect": True}),
            ],
        })
        policy.action_approve()
        rule, disabled, other, bag = policy.inspection_rule_ids
        with self.assertRaises(UserError):
            rule.write({"amount": 1})
        draft = policy.copy()
        flow = self.env["refund.flow"].with_user(self.inspector).create({
            "case_id": case.id, "revision": case.version, "step": "inspect",
            "condition": "loi_nsx", "seal": "broken", "inspection_photo": PHOTO, "complete": True,
        })
        self.assertEqual(flow.available_rule_ids.ids, [rule.id, bag.id])
        for invalid in (disabled, other, draft.inspection_rule_ids[0]):
            flow.inspection_rule_ids = [Command.set(invalid.ids)]
            with self.assertRaises(UserError):
                flow.action_apply()
        flow.inspection_rule_ids = [Command.set([rule.id, bag.id])]
        self.assertFalse(flow.preview_refund)
        self.assertIn("không có quyền", flow.preview_note)
        # A second inspector with invoice access can check the estimate before saving.
        reviewer = new_test_user(
            self.env, "preview_inspector",
            "base.group_user,sales_team.group_sale_manager,stock.group_stock_user,"
            "account.group_account_invoice,refund_agent.group_refund_inspection")
        preview = self.env["refund.flow"].with_user(reviewer).create({
            "case_id": case.id, "revision": case.version, "step": "inspect",
            "condition": "loi_nsx", "seal": "broken",
            "inspection_rule_ids": [Command.set([rule.id, bag.id])],
        })
        self.assertEqual((preview.preview_base, preview.preview_fees, preview.preview_refund),
                         ("100.000đ", "23.000đ", "77.000đ"), preview.preview_note)
        preview.inspection_rule_ids = False
        self.assertEqual(preview.preview_refund, "100.000đ")
        self.assertFalse(case.current_assessment_id)
        self.assertEqual(case.state, "received")
        flow.action_apply()
        self.assertEqual(case.line_id.inspection_rule_ids, rule | bag)
        case.with_user(self.intake).action_flow()
        evidence = case.current_assessment_id.sudo().evidence
        self.assertEqual(evidence["settlement"]["total"], PRICE * 97 // 100 - 20000)
        self.assertEqual(evidence["inspection_rule_ids"], [rule.id, bag.id])

    def test_paid_order_gets_a_proposal(self) -> None:
        case = self._proposal_after_manager_accepts(self._paid_sale(PRICE))
        row = case.current_assessment_id.sudo()
        self.assertEqual((row.route, row.amount_status, case.state), ("refund", "known", "waiting_confirm"))
        self.assertEqual(row.evidence["settlement"]["total"], PRICE)

    def test_unpaid_order_refunds_nothing(self) -> None:
        case = self._proposal_after_manager_accepts(self._paid_sale(0))
        row = case.current_assessment_id.sudo()
        self.assertEqual((row.route, row.amount_status, case.state), ("unpaid", "known", "inspected"))
        self.assertFalse(row.evidence["settlement"]["methods"])
        self.assertIn("Không phát sinh hoàn tiền", case.no_collection)

    def test_proposal_above_collected_has_no_amount(self) -> None:
        case = self._proposal_after_manager_accepts(self._paid_sale(PRICE - 60000))
        row = case.current_assessment_id.sudo()
        self.assertEqual((row.amount_status, case.state), ("unknown", "inspected"))
        self.assertFalse(case.flow_amount)

    def test_pos_matching_serial_is_received(self) -> None:
        case = self._waiting_case(self._pos_sale((("POS-1",),)))
        self.assertEqual((case.purchase_channel, case.line_id.reserved_serials), ("pos", "POS-1"))
        self._apply(case, self.inspector, step="receive", quantity=1, serials="POS-1")
        self.assertEqual((case.state, case.line_id.serial_status), ("received", "matched"))

    def test_pos_unreadable_is_accepted_and_refunded(self) -> None:
        case = self._proposal_after_manager_accepts(self._pos_sale((("POS-2",),)))
        self.assertEqual(case.return_picking_id.move_ids.move_line_ids.lot_id.name, "POS-2")
        row = case.current_assessment_id.sudo()
        self.assertEqual((row.route, row.amount_status, case.state), ("refund", "known", "waiting_confirm"))
        self.assertEqual(row.evidence["settlement"]["total"], PRICE)

    def test_pos_pay_later_is_accepted_without_refund(self) -> None:
        case = self._proposal_after_manager_accepts(self._pos_sale((("POS-3",),), deferred=True))
        row = case.current_assessment_id.sudo()
        self.assertEqual((row.route, row.amount_status, case.state), ("unpaid", "known", "inspected"))
        self.assertFalse(row.evidence["settlement"]["methods"])

    def test_pos_manager_accepts_on_the_form(self) -> None:
        case = self._waiting_case(self._pos_sale((("POS-4",),)))
        self._report(case)
        self._assert_nothing_received(case)
        form = self._manager_form(case, "accept")
        form.decision_note = "Đối chiếu hóa đơn và hộp"
        form.save().action_apply()
        self.assertEqual(case.state, "received")

    def test_pos_other_serial_is_returned_to_customer(self) -> None:
        order = self._pos_sale((("POS-5",),))
        case = self._waiting_case(order)
        receipt = case.return_picking_id
        self._report(case, "POS-X")
        with self.assertRaisesRegex(UserError, "không được nhận vào lô này"), self.env.cr.savepoint():
            self._decide(case, "accept")
        form = self._manager_form(case, "reject")
        form.decision_note = "Đối chiếu hóa đơn và hộp"
        form.handed_back = True
        form.save().action_apply()
        self.assertEqual((case.state, receipt.state), ("cancelled", "cancel"))
        self.assertEqual(self._waiting_case(order).line_id.reserved_serials, "POS-5")

    def test_pos_other_unit_of_the_same_line_is_another_serial(self) -> None:
        order = self._pos_sale((("POS-6", "POS-7"),))
        case = self.env["refund.case"].create({"line_vals": {
            "pos_line_id": order.lines.id, "requested_qty": 1, "reason_code": "damaged",
        }})
        case._mark_order_verified(order, order.date_order)
        chosen = order.picking_ids.move_line_ids.lot_id.filtered(lambda lot: lot.name == "POS-6")
        self._apply(case, self.intake, step="reserve", method="counter",
                    selected_lots=[Command.set(chosen.ids)])
        self._report(case, "POS-7")
        self.assertEqual((case.line_id.serial_status, case.serial_expected), ("mismatched", "POS-6"))
        self._decide(case, "reject", handed_back=True)
        self.assertEqual(case.state, "cancelled")
