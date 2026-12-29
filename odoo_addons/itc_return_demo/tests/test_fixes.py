from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, TransactionCase, tagged

from odoo.addons.refund_agent.services import read_order_snapshot
from odoo.addons.refund_agent.wizard.return_flow import clean_reasons

from .. import portal
from ..portal import IMAGE_BYTES, read_evidence

PNG = b"\x89PNG\r\n\x1a\n"


def upload(name, data):
    return SimpleNamespace(filename=name, read=BytesIO(data).read)


@tagged("post_install", "-at_install")
class TestReturnFixes(TransactionCase):
    def test_returns_requires_portal_owner_in_current_company(self) -> None:
        customer = self.env.ref("gocsetup_demo.portal_user_kh01")
        order = self.env.ref("gocsetup_demo.order_so001")
        controller = portal.CustomerReturns()
        with patch.object(portal, "request", SimpleNamespace()) as req:
            req.env = self.env(user=customer.id, su=False)
            self.assertEqual(controller._order("sales", order.id), order)
            req.env = self.env(user=self.env.ref("gocsetup_demo.portal_user_kh02").id, su=False)
            with self.assertRaises(portal.NotFound):
                controller._order("sales", order.id)
            for user in ("base.user_admin", "base.public_user"):
                req.env = self.env(user=self.env.ref(user).id, su=False)
                with self.assertRaises(portal.Forbidden):
                    controller._owner()

    def test_evidence_checked_by_content(self):
        files = read_evidence([upload("a.png", PNG), upload("b.mp4", b"0000ftypisom")])
        self.assertEqual([kind for _, _, kind in files], ["image/png", "video/mp4"])
        for bad in ([upload("a.jpg", b"<html>")], [upload("a.heic", b"0000ftypheic")],
                    [upload("big.png", PNG + b"0" * IMAGE_BYTES)],
                    [upload(f"{i}.png", PNG) for i in range(7)],
                    [upload(f"{i}.mp4", b"0000ftypisom") for i in range(2)]):
            with self.assertRaises(UserError):
                read_evidence(bad)
        self.assertEqual(read_evidence([upload("", b"")]), [])

    def test_reasons_hide_internal_codes(self):
        text = "D31 · Có thể xét 2 chiếc.\nD12a · Ngày 1, hạn 7 ngày.\nD11a · Nhóm hàng: thuong\nTình trạng niêm phong: broken"
        self.assertEqual(clean_reasons(text), ["Ngày 1, hạn 7 ngày.", "Niêm phong · Đã mở"])
        for value, expected in (("đã mở", "Đã mở"), ("còn nguyên", "Còn nguyên"),
                                ("không áp dụng", "Không có niêm phong")):
            self.assertEqual(clean_reasons(f"CS-2.3 · Tình trạng niêm phong: {value}."),
                             [f"Niêm phong · {expected}"])

    def test_new_ticket_refunds_by_bank_transfer(self):
        self.assertEqual(self.env["refund.case"].default_get(["refund_method"])["refund_method"], "bank_transfer")

    def _case_waiting_receipt(self, serials=()):
        """Ticket trả chuột đang chờ nhận hàng, cùng nhân viên kiểm hàng."""
        inspector = self._user("inspector_receipt_test", "refund_agent.group_refund_inspection",
                               "sales_team.group_sale_salesman", "stock.group_stock_user")
        product = self.env["product.product"].create({"name": "Chuột thử", "is_storable": True,
                                                      "tracking": "serial" if serials else "none"})
        quantity = len(serials) or 1
        stock = self.env["stock.warehouse"].search([("company_id", "=", self.env.company.id)], limit=1).lot_stock_id
        for name in serials:
            lot = self.env["stock.lot"].create({"name": name, "product_id": product.id})
            self.env["stock.quant"]._update_available_quantity(product, stock, 1, lot_id=lot)
        partner = self.env["res.partner"].create({"name": "Khách thử", "email": "khach@localhost.test"})
        currency = self.env.ref("base.VND")
        currency.active = True
        pricelist = self.env["product.pricelist"].create({"name": "VND thử", "currency_id": currency.id})
        order = self.env["sale.order"].create({"partner_id": partner.id, "pricelist_id": pricelist.id, "order_line": [Command.create({
            "product_id": product.id, "product_uom_qty": quantity, "price_unit": 100000,
        })]})
        order.user_id = self.env.ref("base.user_admin")
        order.action_confirm()
        self.assertFalse(order.with_user(inspector).has_access("read"))
        if serials:  # Giữ hàng để phiếu xuất mang đúng từng sê-ri.
            order.picking_ids.action_assign()
            order.picking_ids.move_ids.picked = True
        else:
            order.picking_ids.move_ids.write({"quantity": 1, "picked": True})
        order.picking_ids.with_context(skip_sms=True, skip_backorder=True).button_validate()
        case = self.env["refund.case"].create({"line_vals": {
            "sale_line_id": order.order_line.id, "requested_qty": quantity, "reason_code": "damaged",
        }})
        case._mark_order_verified(order, fields.Datetime.now())
        case._transition_state("verified", "waiting_return")
        case._prepare_receipt()
        return case, order, inspector

    def _user(self, login, *groups):
        return self.env["res.users"].with_context(no_reset_password=True).create({
            "name": login, "login": login,
            "group_ids": [Command.set([self.env.ref(name).id for name in ("base.group_user", *groups)])],
        })

    def _receive(self, case, inspector):
        self.env["refund.flow"].with_user(inspector).create({
            "case_id": case.id, "step": "receive", "revision": case.version, "quantity": 1,
        }).action_apply()

    def _validate_directly(self, receipt):
        receipt.move_ids.write({"quantity": 1, "picked": True})
        receipt.with_context(skip_sms=True, skip_backorder=True).button_validate()

    def test_special_inspection_requires_the_relevant_status(self):
        case, order, inspector = self._case_waiting_receipt()
        self._receive(case, inspector)
        wizard = self.env["refund.flow"].with_user(inspector).create({
            "case_id": case.id, "step": "inspect", "revision": case.version,
            "condition": "khong_loi", "seal": "intact", "complete": True,
        })
        product = order.order_line.product_id
        for category, field, value, message in (
            ("account_device", "account_logout_status", "not_logged_out", "đăng xuất"),
            ("software_key", "activation_status", "activated", "kích hoạt"),
        ):
            product.categ_id = self.env["product.category"].create({"name": category})
            self.assertEqual(wizard.inspection_category, category)
            with self.assertRaisesRegex(UserError, message), self.env.cr.savepoint():
                wizard.action_apply()
            self.assertEqual(case.state, "received")
            wizard[field] = value
        wizard.action_apply()
        self.assertEqual(case.state, "inspected")

        info = case.line_id.with_user(inspector).edit_info
        self.assertIn("activation_status", info)
        self.assertNotIn("account_logout_status", info)
        with self.assertRaisesRegex(UserError, "kích hoạt"), self.env.cr.savepoint():
            case.line_id.with_user(inspector).apply_correction(
                case.version, {"activation_status": "activated"},
                {"activation_status": "unknown"}, "Kiểm tra lại key",
            )

    def test_inspector_receipt_links_stock_return(self):
        case, order, inspector = self._case_waiting_receipt()
        receipt = case.return_picking_id
        keeper = self._user("keeper_receipt_test", "stock.group_stock_user")
        self.assertFalse(receipt.with_user(keeper).refund_case_id)
        self.assertFalse(order.picking_ids.filtered(lambda p: p != receipt).with_user(keeper).refund_guide)
        with self.assertRaisesRegex(UserError, "Ticket hoàn tiền"), self.env.cr.savepoint():
            self._validate_directly(receipt)
        self.assertNotEqual(receipt.state, "done")
        receipt.invalidate_recordset()
        self.assertEqual(receipt.with_user(inspector).refund_next_step, "receive")
        self.assertEqual(receipt.with_user(inspector).action_receive_refund()["context"]["default_step"], "receive")
        self._receive(case, inspector)
        self.assertEqual(case.state, "received")
        self.assertEqual(receipt.state, "done")
        self.assertEqual(case.line_id.return_move_id, receipt.move_ids)
        self.assertEqual(case.next_hint, "Ghi nhận kết quả kiểm hàng.")
        receipt.invalidate_recordset()  # Mỗi request thật đọc lại từ đầu.
        self.assertIn("Đã nhận 1 sản phẩm. Tiếp theo: ghi nhận kết quả kiểm hàng.",
                      receipt.with_user(inspector).refund_guide)
        event = case.event_ids.filtered(lambda e: '"return_move_id"' in (e.changes or ""))
        self.assertEqual(event.audit_stage, 1)
        item = read_order_snapshot(self.env["refund.order.source"]._session(), "sales", order.id).lines[0]
        self.assertEqual((item.returned_qty, item.held_qty), (0, 1))

        ticket = case.with_user(inspector)
        self.assertEqual(ticket.flow_order, order.name)
        self.assertEqual(ticket.action_flow()["context"]["default_step"], "inspect")
        values = {
            "case_id": case.id, "step": "inspect", "revision": case.version,
            "condition": "khong_loi", "seal": "broken", "complete": True,
            "account_logout_status": "logged_out",
            "missing_accessory_count": 1, "missing_accessories": "Cáp",
        }
        with self.assertRaises(AccessError):
            self.env["refund.flow"].with_user(self.env.ref("base.public_user")).create(values).action_apply()
        wizard = self.env["refund.flow"].with_user(inspector).create(values)
        with self.assertRaisesRegex(UserError, "đối chiếu lại đơn gốc"), self.env.cr.savepoint():
            case.verification_ref = "WRONG"
            wizard.revision = case.version
            wizard.action_apply()
        wizard.action_apply()
        self.assertEqual(case.state, "inspected")
        self.assertEqual(case.line_id.inspected_by_id, inspector)
        self.assertEqual(case.line_id.missing_accessory_count, 1)
        info = case.line_id.with_user(inspector).edit_info
        self.assertIn("return_seal", info)
        self.assertNotIn("account_logout_status", info)
        self.assertNotIn("activation_status", info)
        self.assertFalse(order.with_user(inspector).has_access("read"))

    def test_simulated_verification_is_recorded_as_simulation(self):
        _case, order, inspector = self._case_waiting_receipt()
        order = order.copy()
        order.action_confirm()
        order.picking_ids.move_ids.write({"quantity": 1, "picked": True})
        order.picking_ids.with_context(skip_sms=True, skip_backorder=True).button_validate()
        draft = self.env["refund.case"].create({"line_vals": {
            "sale_line_id": order.order_line.id, "requested_qty": 1, "reason_code": "damaged",
        }})
        with self.assertRaises(AccessError):
            draft.with_user(inspector).action_simulate_verification()
        intake = self._user("intake_sim_test", "refund_agent.group_refund_intake",
                            "sales_team.group_sale_salesman_all_leads")
        draft.with_user(intake).action_simulate_verification()
        self.assertEqual((draft.state, draft.verification_method), ("verified", "Giả lập (demo)"))
        with self.assertRaises(UserError):
            draft.with_user(intake).action_simulate_verification()

    def test_receipt_validated_before_can_still_be_recorded(self):
        # Phiếu đã nhập thẳng ở bản cũ: Ticket nói rõ và vẫn ghi nhận được.
        case, _order, inspector = self._case_waiting_receipt()
        receipt = case.return_picking_id
        case.sudo().write({"return_picking_id": False})
        self._validate_directly(receipt)
        case.sudo().write({"return_picking_id": receipt.id})
        self.env.invalidate_all()
        self.assertIn("Ticket chưa ghi nhận", case.next_hint)
        self.assertIn("Ticket chưa ghi nhận", receipt.refund_guide)
        self.assertIn("còn 1 bước", receipt.refund_guide)
        case.sudo().write({"return_method": "ghn", "shipping_status": "transit"})
        self.env.invalidate_all()
        self.assertEqual(receipt.refund_next_step, "shipping")
        self.assertIn("còn 2 bước", receipt.refund_guide)
        self.assertIn("Đang vận chuyển", receipt.refund_guide)
        self.assertEqual(receipt.refund_guide.count("chưa ghi nhận"), 1)
        # Kho không cập nhật được vận đơn: chỉ báo đang chờ ai, không bảo bấm.
        guide = receipt.with_user(inspector).refund_guide
        self.assertIn("Chờ nhân viên tiếp nhận cập nhật vận đơn.", guide)
        self.assertNotIn("Bấm", guide)
        self.assertEqual(receipt.with_user(inspector).refund_ship_status, "transit")
        intake = self._user("intake_guide_test", "refund_agent.group_refund_intake",
                            "sales_team.group_sale_salesman_all_leads", "stock.group_stock_user")
        self.assertIn("Bấm nút Mô phỏng", receipt.with_user(intake).refund_guide)
        case.sudo().write({"return_method": False, "shipping_status": False})
        self.env.invalidate_all()
        self.assertIn("Chờ kho nhận hàng.", receipt.with_user(intake).refund_guide)
        self.assertIn("Bấm Xác nhận nhận hàng", receipt.with_user(inspector).refund_guide)
        self._receive(case, inspector)
        self.assertEqual(case.state, "received")

    def _open_form(self, case, user):
        """Mở và xác nhận form như giao diện: chỉ gửi giá trị điền sẵn."""
        action = case.with_user(user).action_flow()
        return self.env["refund.flow"].with_user(user).with_context(action["context"]).create({})

    def test_prefilled_receipt_can_be_sent_to_manager(self):
        case, _order, inspector = self._case_waiting_receipt(serials=("SN-C",))
        case.sudo().line_ids.write({"reserved_serials": "SN-C"})
        action = case.with_user(inspector).action_flow()
        form = Form(self.env["refund.flow"].with_user(inspector).with_context(action["context"]),
                    view="refund_agent.view_return_flow")
        self.assertEqual(form.serials, "SN-C")
        form.serial_escalate = True
        self.assertFalse(form.serials)
        self.assertFalse(form.demo_prefill)
        form.save().action_apply()
        self.assertEqual(case.line_id.serial_status, "unreadable")
        self.assertEqual(case.state, "waiting_return")

    def test_demo_forms_open_prefilled(self):
        case, _order, inspector = self._case_waiting_receipt(serials=("SN-A", "SN-B"))
        case.sudo().line_ids.write({"reserved_serials": "SN-A\nSN-B"})
        typed = self.env["refund.flow"].with_user(inspector).create({
            "case_id": case.id, "step": "receive", "revision": case.version,
            "quantity": 2, "serials": "SN-A, SN-X",
        })
        self.assertIn("Đã nhập 2/2 mã.", typed.serial_hint)
        with self.assertRaisesRegex(UserError, "Thiếu: SN-B. Thừa: SN-X."), self.env.cr.savepoint():
            typed.action_apply()
        form = self._open_form(case, inspector)
        self.assertEqual((form.serials, form.quantity, form.demo_prefill), ("SN-A\nSN-B", 2, True))
        form.action_apply()
        self.assertEqual(case.state, "received")
        self.assertTrue(case.event_ids.filtered(lambda e: "điền sẵn" in (e.reason or "")))
        form = self._open_form(case, inspector)
        self.assertEqual((form.condition, form.seal, form.complete), ("loi_nsx", "broken", True))
        self.assertTrue(form.inspection_photo)
        form.action_apply()
        self.assertEqual(case.state, "inspected")
        self.assertEqual(case.line_id.condition_code, "loi_nsx")
