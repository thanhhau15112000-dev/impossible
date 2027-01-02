"""ITCP-96: khách tự chọn cách trả, gửi thêm ảnh, xin hủy, khiếu nại trên trang trả hàng."""

import json
import re
from unittest.mock import patch

from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import HttpCase, new_test_user, tagged
from odoo.tools import file_open

from .. import portal, settlement

PASSWORD = "returns_portal_test_password"
JPG = b"\xff\xd8\xff" + b"0" * 32
MP4 = b"\x00\x00\x00\x18ftypisom" + b"0" * 32
PNG = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="


@tagged("post_install", "-at_install")
class TestPortalCustomer(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        with file_open("gocsetup_demo/data/policy_gocsetup_v1.json", "r") as stream:
            policy = json.load(stream)["policy"]
        action = cls.env["refund.policy.import"].create({
            "code": policy["code"], "document": json.dumps({"policies": [policy]}),
        }).action_import()
        cls.env["refund.policy"].browse(action["res_id"]).action_approve()
        base = "base.group_user,refund_agent.group_refund_"
        cls.manager = new_test_user(cls.env, login="p96_manager", groups=base + "manager")
        cls.cashier = new_test_user(cls.env, login="p96_cashier", groups=base + "payout")
        cls.inspector = new_test_user(
            cls.env, login="p96_inspector", groups=base + "inspection,stock.group_stock_user,point_of_sale.group_pos_user")
        cls.staff = new_test_user(cls.env, login="p96_staff", groups=(
            base + "intake,sales_team.group_sale_manager,point_of_sale.group_pos_manager,"
            "stock.group_stock_user,account.group_account_manager"))
        cls.startClassPatcher(patch.object(settlement, "DEMO_DATABASE", cls.env.cr.dbname))

    def setUp(self):
        super().setUp()
        self.users = [self.env.ref(f"gocsetup_demo.portal_user_kh0{n}") for n in (1, 2)]
        self.users[0].sudo().password = self.users[1].sudo().password = PASSWORD
        self.partner = self.users[0].partner_id
        self.startPatcher(patch.object(
            portal.CustomerReturns, "_owner", lambda controller: portal.request.env.user.partner_id))
        self.order = self.env.ref("gocsetup_demo.order_so001")
        self.line = self.order.order_line.filtered(lambda x: x.product_id.default_code == "GS-09")
        self._login(0)

    # --- trang khách -----------------------------------------------------------------

    def _login(self, index):
        self.authenticate(self.users[index].login, PASSWORD)
        page = self.url_open("/my/returns").text
        self.csrf = re.search(r'name="csrf_token" value="([^"]+)"', page)
        self.csrf = self.csrf.group(1) if self.csrf else self.csrf_token()

    def _post(self, url, status=200, files=None, **data):
        response = self.url_open(url, data={"csrf_token": self.csrf, **data}, files=files)
        self.assertEqual(response.status_code, status, url)
        self.env.invalidate_all()
        return response.text

    def _cases(self):
        return self.env["refund.case"].search([("partner_id", "=", self.partner.id)])

    def _send(self, **extra):
        before = self._cases()
        page = self._post(f"/my/returns/request/sales/{self.order.id}", **{
            f"reason_{self.line.id}": "damaged", f"qty_{self.line.id}": "1", **extra})
        return self._cases() - before, page

    def _send_files(self, *files):
        before = self._cases()
        page = self._post(f"/my/returns/request/sales/{self.order.id}",
                          files=[("evidence", (name, data, "application/octet-stream")) for name, data in files],
                          **{f"reason_{self.line.id}": "damaged", f"qty_{self.line.id}": "1"})
        return self._cases() - before, page

    def _cancel(self, case, reason="Muốn giữ lại hàng"):
        return self._post(f"/my/returns/cancel/{case.id}", reason=reason)

    def _complain(self, case, note="Số tiền chưa đúng"):
        return self._post(f"/my/returns/confirm/{case.id}/{case.current_assessment_id.id}",
                          choice="review", note=note)

    def _upload(self, case, *files):
        return self._post(f"/my/returns/evidence/{case.id}",
                          files=[("evidence", (name, data, "application/octet-stream")) for name, data in files])

    def _attachments(self, case):
        return self.env["ir.attachment"].search_count(
            [("res_model", "=", "refund.case"), ("res_id", "=", case.id), ("res_field", "=", False)])

    def _serial_order(self, names):
        """Đơn đã giao của khách 1: một sản phẩm theo sê-ri, mỗi mã một chiếc."""
        parent = self.env["product.category"].create({"name": "Góc Setup"})
        product = self.env["product.product"].create({
            "name": "Chuột theo sê-ri", "is_storable": True, "tracking": "serial",
            "categ_id": self.env["product.category"].create({"name": "Chuột", "parent_id": parent.id}).id,
        })
        stock = self.env["stock.warehouse"].search(
            [("company_id", "=", self.env.company.id)], limit=1).lot_stock_id
        for name in names:
            lot = self.env["stock.lot"].create({"name": name, "product_id": product.id})
            self.env["stock.quant"]._update_available_quantity(product, stock, 1, lot_id=lot)
        order = self.env["sale.order"].create({
            "partner_id": self.partner.id, "pricelist_id": self.order.pricelist_id.id,
            "order_line": [Command.create({"product_id": product.id, "product_uom_qty": len(names),
                                           "price_unit": 450000, "tax_ids": [Command.clear()]})],
        })
        order.action_confirm()
        order.picking_ids.action_assign()
        order.picking_ids.move_ids.picked = True
        order.picking_ids.with_context(skip_sms=True, skip_backorder=True).button_validate()
        return order, order.order_line

    # --- phía cửa hàng ---------------------------------------------------------------

    def _cancel_shipping(self, case):
        # Hủy vận đơn đi qua hộp thoại và bắt buộc ghi lý do.
        action = case.with_user(self.staff).action_shipping_cancel()
        self.env["refund.flow"].with_user(self.staff).with_context(**action["context"]).create(
            {"decision_note": "Khách đổi cách gửi"}).action_apply()

    def _step(self, case, user, **values):
        action = case.with_user(user).action_flow()
        if action.get("res_model") == "refund.flow":
            wizard = self.env["refund.flow"].with_user(user).with_context(**action["context"]).create(values)
            wizard.action_apply()
        self.env.invalidate_all()

    def _received(self, case):
        if case.state == "verified" or case._needs_pickup_booking():
            self._step(case, self.staff)
        self._step(case, self.inspector)
        self.assertEqual(case.state, "received")

    def _proposal(self, case):
        """Đi tới lúc chờ khách xác nhận."""
        if case.state in ("verified", "waiting_return"):
            self._received(case)
        self._step(case, self.inspector)
        self._step(case, self.staff)
        self.assertEqual(case.state, "waiting_confirm", case.assessment_details)

    def _approve(self, case):
        self._post(f"/my/returns/confirm/{case.id}/{case.current_assessment_id.id}", choice="accept")
        case.with_user(self.manager).action_demo_approve()
        self.env.invalidate_all()
        self.assertEqual(case.state, "approved")

    def _decide(self, case, **values):
        action = case.with_user(self.manager).action_decide_cancel()
        self.env["refund.cancel.decision"].with_user(self.manager).with_context(
            **action["context"]).create(values).action_apply()
        self.env.invalidate_all()

    # --- ca thử ----------------------------------------------------------------------

    def test_return_method_and_pickup_address(self):
        case, page = self._send(return_method="ghn", pickup_name="An", pickup_phone="0901234567",
                                pickup_address="", pickup_ward="Bến Thành", pickup_province="Hồ Chí Minh")
        self.assertFalse(case)
        self.assertIn("Nhập đủ tên, số điện thoại và địa chỉ", page)
        case, page = self._send(return_method="ghn", pickup_name="An", pickup_phone="123",
                                pickup_address="1 Lê Lợi", pickup_ward="Bến Thành", pickup_province="Hồ Chí Minh")
        self.assertFalse(case)
        self.assertIn("Số điện thoại lấy hàng chưa đúng", page)
        case, page = self._send(return_method="ghn", pickup_name="An", pickup_phone="0901 234 567",
                                pickup_address="1 Lê Lợi", pickup_ward="Bến Thành", pickup_province="Hồ Chí Minh")
        self.assertEqual((case.customer_return_method, case.pickup_phone), ("ghn", "0901234567"))
        self.assertIn("Bạn chọn GHN đến lấy", page)
        self.assertEqual((case.state, case._next_step()), ("waiting_return", "reserve"))
        context = case.with_user(self.staff).action_flow()["context"]
        self.assertEqual((context["default_method"], context["default_pickup_address"]), ("ghn", "1 Lê Lợi"))
        with self.assertRaises(AccessError):
            case.with_user(self.staff).write({"pickup_address": "Sửa thay khách"})

    def test_changed_offer_is_shown_to_customer_before_approval(self):
        """ITCP-235: đổi số tiền sau khi đã duyệt thì khách thấy cũ, mới và phải đồng ý lại."""
        case, _page = self._send()
        self._proposal(case)
        self._approve(case)
        old = case.current_assessment_id
        self.assertNotIn("Phương án đã đổi", self.url_open("/my/returns").text)
        staff = case.with_user(self.staff)
        action = staff.action_correct_compensation()
        staff.env[action["res_model"]].with_context(**action["context"]).create(
            {"amount": 20000, "reason": "Giao trễ"}).action_apply()
        self.env.invalidate_all()
        self._step(case, self.staff)
        self.assertEqual(case.state, "waiting_confirm", case.assessment_details)
        self.assertIn("Phương án đã đổi", self.url_open("/my/returns").text)
        with self.assertRaises(UserError):
            case.with_user(self.manager).action_demo_approve()
        page = self._post(f"/my/returns/confirm/{case.id}/{old.id}", choice="accept")
        self.assertIn("Phương án đã thay đổi", page)
        self.assertEqual(case.state, "waiting_confirm")
        self._approve(case)
        self.assertNotIn("Phương án đã đổi", self.url_open("/my/returns").text)

    def test_counter_request_holds_goods_at_once(self):
        """FR17: khách gửi hợp lệ thì giữ hàng ngay, Kho nhận được luôn."""
        case, _page = self._send(return_method="counter")
        self.assertEqual((case.customer_return_method, case.return_method, case.state),
                         ("counter", "counter", "waiting_return"))
        self.assertTrue(case.return_picking_id)
        self.assertEqual(case._next_step(), "receive")
        self._step(case, self.inspector)
        self.assertEqual(case.state, "received")

    def test_goods_that_cannot_be_held_still_create_the_ticket(self):
        """Ví dụ giao nhiều đợt: khách vẫn gửi được, Ticket chờ Tiếp nhận xử lý, không giữ dở dang."""
        with patch.object(type(self.env["refund.case"]), "_prepare_receipt", autospec=True,
                          side_effect=UserError("Các sản phẩm giao khác đợt cần lập phiếu trả riêng.")):
            case, _page = self._send(return_method="counter")
        self.assertEqual((case.state, case.return_method, bool(case.return_picking_id)),
                         ("verified", False, False))
        self._received(case)

    def test_typed_serial_is_checked_and_held(self):
        order, line = self._serial_order(("SN-A", "SN-B"))
        data = {f"reason_{line.id}": "damaged", f"qty_{line.id}": "1", "return_method": "counter"}
        url = f"/my/returns/request/sales/{order.id}"
        before = self._cases()
        for wrong in ("SN-X", "SN-A, SN-B", "SN-A, SN-A"):
            with self.subTest(wrong=wrong):
                page = self._post(url, **data, **{f"serial_{line.id}": wrong})
                self.assertIn("sê-ri không đúng với đơn này", page)
                self.assertEqual(self._cases(), before)
        self._post(url, **data, **{f"serial_{line.id}": "SN-B"})
        case = self._cases() - before
        self.assertEqual((case.state, case.line_ids.reserved_serials), ("waiting_return", "SN-B"))
        self._step(case, self.inspector, serials="SN-B")
        self.assertEqual((case.state, case.return_picking_id.move_ids.move_line_ids.lot_id.name),
                         ("received", "SN-B"))

    def test_blank_serial_is_recorded_by_the_warehouse(self):
        order, line = self._serial_order(("SN-C", "SN-D"))
        before = self._cases()
        self._post(f"/my/returns/request/sales/{order.id}", **{
            f"reason_{line.id}": "damaged", f"qty_{line.id}": "1", "return_method": "counter"})
        case = self._cases() - before
        self.assertEqual((case.state, case.line_ids.reserved_serials), ("waiting_return", False))
        for wrong in ("", "SN-X"):
            with self.subTest(wrong=wrong), self.assertRaises(UserError), self.env.cr.savepoint():
                self._step(case, self.inspector, serials=wrong)
        self._step(case, self.inspector, serials="SN-D")
        self.assertEqual((case.state, case.line_ids.reserved_serials), ("received", "SN-D"))

    def test_blank_serial_wrong_goods_go_to_manager(self):
        order, line = self._serial_order(("SN-E", "SN-F"))
        before = self._cases()
        self._post(f"/my/returns/request/sales/{order.id}", **{
            f"reason_{line.id}": "damaged", f"qty_{line.id}": "1", "return_method": "counter"})
        case = self._cases() - before
        self._step(case, self.inspector, serials="SN-LA", serial_escalate=True,
                   serial_note="Mã trên hộp không có trong đơn", serial_photo=PNG)
        self.assertEqual((case.state, case.line_ids.serial_status), ("waiting_return", "mismatched"))
        with self.assertRaisesRegex(UserError, "không được nhận vào lô này"), self.env.cr.savepoint():
            self._step(case, self.manager, serial_decision="accept", decision_note="Nhận")

    def test_blank_serial_unreadable_is_entered_by_manager(self):
        order, line = self._serial_order(("SN-G", "SN-H"))
        before = self._cases()
        self._post(f"/my/returns/request/sales/{order.id}", **{
            f"reason_{line.id}": "damaged", f"qty_{line.id}": "1", "return_method": "counter"})
        case = self._cases() - before
        self._step(case, self.inspector, serial_escalate=True, serial_note="Tem mờ", serial_photo=PNG)
        self.assertEqual((case.state, case.line_ids.serial_status), ("waiting_return", "unreadable"))
        for wrong in ("", "SN-X", "SN-G, SN-H"):
            with self.subTest(wrong=wrong), self.assertRaisesRegex(UserError, "Nhập đúng sê-ri"), \
                    self.env.cr.savepoint():
                self._step(case, self.manager, serial_decision="accept", decision_note="Đối chiếu hóa đơn",
                           decided_serials=wrong)
        self._step(case, self.manager, serial_decision="accept", decision_note="Đối chiếu hóa đơn",
                   decided_serials="SN-H")
        self.assertEqual((case.state, case.line_ids.reserved_serials), ("received", "SN-H"))

    def test_wrong_quantity_creates_no_ticket(self):
        """ITCP-223: 0, số âm, quá số còn trả được, không phải số."""
        for qty in ("0", "-1", "2", "1.5", "abc", "", "1000000"):
            with self.subTest(qty=qty):
                case, page = self._send(**{f"qty_{self.line.id}": qty})
                self.assertFalse(case)
                self.assertIn("Nhập số lượng từ 1 đến số còn có thể trả.", page)

    def test_same_item_cannot_be_sent_twice(self):
        key = "a" * 32
        first, _page = self._send(request_key=key)
        again, page = self._send(request_key=key)
        self.assertEqual((len(first), len(again)), (1, 0))
        self.assertIn("đã được gửi trước đó", page)
        other, _page = self._send(request_key="b" * 32)
        self.assertFalse(other)

    def test_more_evidence_is_checked_and_counted_on_the_whole_ticket(self):
        case, _page = self._send()
        self._upload(case, ("a.jpg", JPG), ("b.mp4", MP4))
        self.assertEqual(self._attachments(case), 2)
        self.assertTrue(case.evidence_added_at)
        self.assertIn("chỉ nhận ảnh JPEG", self._upload(case, ("virus.jpg", b"MZ not a picture")))
        self.assertIn("tối đa 6 ảnh và 1 video", self._upload(case, ("c.mp4", MP4)))
        self.assertIn("tối đa 6 ảnh và 1 video", self._upload(case, *[(f"{n}.jpg", JPG) for n in range(6)]))
        self.assertEqual(self._attachments(case), 2)

    def test_video_needs_a_photo(self):
        """FR18: chỉ có video thì không nhận; đã có ảnh trên Ticket thì gửi video sau được."""
        case, page = self._send_files(("v.mp4", MP4))
        self.assertFalse(case)
        self.assertIn("ít nhất 1 ảnh", page)
        case, _page = self._send()
        self.assertIn("ít nhất 1 ảnh", self._upload(case, ("v.mp4", MP4)))
        self.assertEqual(self._attachments(case), 0)
        self._upload(case, ("a.jpg", JPG))
        self._upload(case, ("v.mp4", MP4))
        self.assertEqual(self._attachments(case), 2)

    def test_evidence_after_fault_not_found(self):
        case, _page = self._send()
        self._received(case)
        self._step(case, self.inspector, condition="khong_loi", seal="intact", disposition="stock")
        self.assertEqual(case.state, "inspected")
        self.assertIn("Kho chưa thấy lỗi", self.url_open("/my/returns").text)
        self._upload(case, ("loi.jpg", JPG))
        self.assertEqual(self._attachments(case), 1)
        self.assertIn("Khách gửi thêm ảnh", case.with_user(self.staff).next_hint)

    def test_manager_rejects_when_fault_is_not_proven(self):
        """BR34, ITCP-212: khách báo hỏng, Kho không thấy lỗi thì Quản lý kết thúc được."""
        case, _page = self._send()
        self._received(case)
        self._step(case, self.inspector, condition="khong_loi", seal="intact", disposition="stock")
        self.assertFalse(case.with_user(self.staff).can_reject_unproven)
        manager = case.with_user(self.manager)
        self.assertTrue(manager.can_reject_unproven)
        # Tiếp nhận tính xong mà chưa đủ căn cứ thì Ticket sang Quản lý: đến lượt, có việc cần làm.
        self._step(case, self.staff)
        self.env.invalidate_all()
        self.assertEqual(case.turn_role, "manager")
        self.assertTrue(manager.turn_mine)
        self.assertFalse(case.with_user(self.staff).turn_mine)
        self.assertIn(self.manager, case.activity_ids.user_id)
        context = manager.action_open_reject()["context"]
        model = self.env["refund.approval.reject"].with_context(**context)
        with self.assertRaises(AccessError), self.env.cr.savepoint():
            model.with_user(self.staff).create({"reason": "Thử"}).action_apply()
        with self.assertRaises(UserError), self.env.cr.savepoint():
            model.with_user(self.manager).create({"reason": "  "}).action_apply()
        model.with_user(self.manager).create({"reason": "Khách không có thêm bằng chứng"}).action_apply()
        self.env.invalidate_all()
        self.assertEqual((case.state, case.current_assessment_id.route), ("inspected", "reject"))
        self.assertFalse(manager.can_reject_unproven)
        page = self.url_open("/my/returns").text
        self.assertIn("không đủ điều kiện hoàn tiền", page)
        case.with_user(self.staff).write({"return_channel": "counter"})
        case.with_user(self.manager).action_demo_close()
        self.assertIn(case.state, ("closed", "cancelled"))

    def test_unpaid_order_ends_without_money(self):
        """Đơn chưa thu tiền: không hoàn, CSKH đóng được, không có chứng từ chi."""
        order, line = self._serial_order(["COD-1"])
        order._create_invoices().action_post()
        self.order, self.line = order, line
        case, _page = self._send(**{f"serial_{line.id}": "COD-1"})
        self._received(case)
        self._step(case, self.inspector)
        self._step(case, self.staff)
        self.assertEqual((case.state, case.current_assessment_id.route), ("inspected", "unpaid"))
        self.assertIn("chưa thu tiền", self.url_open("/my/returns").text)
        with self.assertRaises(UserError):
            case.with_user(self.cashier).action_demo_pay()
        case.with_user(self.staff).action_demo_close()
        self.assertEqual(case.state, "closed")
        self.assertFalse(case.payment_id or case.credit_id)

    def test_other_customer_cannot_see_or_touch(self):
        case, _page = self._send()
        self._login(1)
        self.assertNotIn(case.name, self.url_open("/my/returns").text)
        self._post(f"/my/returns/cancel/{case.id}", status=404, reason="Phá")
        self._post(f"/my/returns/evidence/{case.id}", status=404,
                   files=[("evidence", ("a.jpg", JPG, "image/jpeg"))])
        self._post(f"/my/returns/confirm/{case.id}/1", status=404, choice="review", note="Phá")
        self.assertEqual((case.state, case.cancel_hold, self._attachments(case)), ("waiting_return", "none", 0))

    def test_cancel_before_goods_arrive(self):
        case, _page = self._send()
        picking = case.return_picking_id
        self._cancel(case)
        self.assertEqual((case.state, picking.state), ("cancelled", "cancel"))
        self._cancel(case)
        self.assertEqual(case.state, "cancelled")
        again, _page = self._send()
        self.assertEqual(len(again), 1)

    def test_cancel_after_approval_holds_payment_until_manager_accepts(self):
        case, _page = self._send()
        self._proposal(case)
        self._approve(case)
        page = self._cancel(case)
        self.assertEqual((case.state, case.cancel_hold), ("approved", "requested"))
        self.assertIn("Đã nhận yêu cầu hủy", page)
        self.assertIn("Khách xin hủy", case.with_user(self.manager).next_hint)
        with self.assertRaises(UserError):
            case.with_user(self.cashier).action_demo_pay()
        with self.assertRaises(AccessError):
            case.with_user(self.cashier).action_decide_cancel()
        self._decide(case, decision="accept", return_channel="counter")
        self.assertEqual(case.state, "cancelled")
        self.assertTrue(case.return_picking_id.move_ids.returned_move_ids.filtered(lambda m: m.state == "done"))

    def test_cancel_while_warehouse_holds_goods_stops_money_but_not_inspection(self):
        case, _page = self._send()
        self._received(case)
        self._cancel(case)
        self.assertEqual((case.state, case.cancel_hold), ("received", "requested"))
        self.assertFalse(case.with_user(self.manager).can_decide_cancel)
        self._step(case, self.inspector)
        self.assertEqual(case.state, "inspected")
        with self.assertRaises(UserError):
            case.with_user(self.staff).action_flow()
        self._decide(case, decision="accept", return_channel="carrier", outbound_tracking="VD-96")
        self.assertEqual(case.state, "cancelled")
        self.assertNotIn("Khách xin hủy", case.with_user(self.manager).next_hint or "")
        self.assertIn("Đã hủy theo yêu cầu của bạn", self.url_open("/my/returns").text)

    def test_pos_goods_are_handed_back_when_cancel_is_accepted(self):
        order = self.env.ref("gocsetup_demo.order_pos027")
        line = order.lines[:1]
        before = self._cases()
        self._post(f"/my/returns/request/pos/{order.id}",
                   **{f"reason_{line.id}": "damaged", f"qty_{line.id}": "1"})
        case = self._cases() - before
        self.assertEqual(len(case), 1)
        self._received(case)
        self._cancel(case)
        self._step(case, self.inspector)
        self._decide(case, decision="accept", return_channel="counter")
        self.assertEqual(case.state, "cancelled")
        self.assertTrue(case.return_picking_id.move_ids.returned_move_ids.filtered(lambda m: m.state == "done"))
        # Hàng đã về tay khách thì gửi lại được.
        before = self._cases()
        self._post(f"/my/returns/request/pos/{order.id}",
                   **{f"reason_{line.id}": "damaged", f"qty_{line.id}": "1"})
        self.assertEqual(len(self._cases() - before), 1)

    def test_cancel_during_unclear_payment_waits_for_the_result(self):
        case, _page = self._send()
        self._proposal(case)
        self._approve(case)
        case.with_user(self.cashier).action_demo_uncertain()
        self.env.invalidate_all()
        self.assertIn("Đang kiểm tra kết quả chi, chưa xác nhận hủy", self._cancel(case))
        self.assertEqual((case.state, case.cancel_hold), ("approved", "none"))
        case.with_user(self.cashier).action_demo_reconcile()
        self.env.invalidate_all()
        self.assertEqual(case.state, "paid")

    def test_refused_cancel_needs_new_approval_and_release(self):
        case, _page = self._send()
        self._proposal(case)
        self._approve(case)
        self._cancel(case)
        self._decide(case, decision="refuse", note="Hàng đã tháo seal")
        self.assertEqual((case.state, case.cancel_hold), ("inspected", "withdrawn_hold"))
        self.assertIn("Cửa hàng không đồng ý hủy: Hàng đã tháo seal", self.url_open("/my/returns").text)
        self._step(case, self.staff)
        self._approve(case)
        with self.assertRaises(UserError):
            case.with_user(self.cashier).action_demo_pay()
        case.with_user(self.manager).action_release_cancel_hold()
        self.env.invalidate_all()
        case.with_user(self.cashier).action_demo_pay()
        self.env.invalidate_all()
        self.assertEqual((case.state, case.cancel_hold), ("paid", "none"))

        # Đã chi thì không hủy, không khiếu nại, không nhận thêm ảnh.
        self.assertIn("không hủy được", self._cancel(case))
        self.assertIn("không còn khiếu nại được", self._complain(case))
        self.assertIn("không nhận thêm ảnh", self._upload(case, ("a.jpg", JPG)))
        self.assertEqual((case.state, case.complaint_count, self._attachments(case)), ("paid", 0, 0))

    def test_complaint_at_most_three_times(self):
        case, _page = self._send()
        self._proposal(case)
        for turn in (1, 2, 3):
            # Lần 3 khiếu nại sau khi đã duyệt: vẫn được vì chưa chi.
            if turn == 3:
                self._approve(case)
            self._complain(case)
            self.assertEqual((case.state, case.complaint_count), ("received", turn))
            self._proposal(case)
        page = self._complain(case)
        self.assertIn("đã khiếu nại đủ 3 lần", page)
        self.assertEqual((case.state, case.complaint_count), ("waiting_confirm", 3))

        # Vẫn không đồng ý: Quản lý trả lại hàng rồi Ticket kết thúc ở Đã hủy.
        self._post(f"/my/returns/confirm/{case.id}/{case.current_assessment_id.id}",
                   choice="decline", note="Không đồng ý")
        case.with_user(self.staff).write({"return_channel": "counter"})
        self.assertFalse(case.with_user(self.staff).can_close)
        self.assertTrue(case.with_user(self.manager).can_close)
        case.with_user(self.manager).action_demo_close()
        self.env.invalidate_all()
        self.assertEqual(case.state, "cancelled")
        self.assertIn("Hàng đã được bàn giao lại cho bạn", self.url_open("/my/returns").text)

    def test_customer_pickup_address_is_prefilled_for_booking(self):
        case, _page = self._send(return_method="ghn", pickup_name="An", pickup_phone="0901234567",
                                 pickup_address="1 Lê Lợi", pickup_ward="Bến Thành", pickup_province="hồ chí minh")
        context = case.with_user(self.staff).action_flow()["context"]
        state = self.env["res.country.state"].browse(context["default_pickup_province_id"])
        self.assertEqual((state.country_id.code, state.name, context["default_pickup_ward"]),
                         ("VN", "TP Hồ Chí Minh", "Bến Thành"))

    def test_cancel_with_booked_shipment(self):
        """GHN đã đặt đơn thì chưa hủy ngay; hủy vận đơn xong Quản lý mới quyết định được."""
        for key, value in {"mode": "mock", "to_name": "Kho", "to_phone": "0900000000", "to_address": "1 Kho",
                           "to_ward_name": "Bến Thành", "to_district_name": "Quận 1",
                           "to_province_name": "Hồ Chí Minh",
                           "payment_type_id": "1"}.items():
            self.env["ir.config_parameter"].sudo().set_param(f"refund.ghn.{self.env.company.id}.{key}", value)
        case, _page = self._send(return_method="ghn", pickup_name="An", pickup_phone="0901234567",
                                 pickup_address="1 Lê Lợi", pickup_ward="Bến Thành", pickup_province="Hồ Chí Minh")
        self._step(case, self.staff, confirm_pickup=True, grams=500, length=20, width=20, height=20)
        self.assertEqual((case.state, case.shipping_status), ("waiting_return", "ready"), case.tracking_code)
        self._cancel(case)
        self.assertEqual((case.state, case.cancel_hold), ("waiting_return", "requested"))
        self.assertFalse(case.with_user(self.manager).can_decide_cancel)

        def todo():
            self.env.flush_all()
            case.invalidate_recordset(["activity_ids"])
            return case.sudo().activity_ids.user_id

        # Còn vận đơn thì chỉ Tiếp nhận làm được; hủy xong việc mới sang Quản lý.
        self.assertIn(self.staff, todo())
        self.assertNotIn(self.manager, todo())
        self._cancel_shipping(case)
        self.env.invalidate_all()
        self.assertEqual(case.state, "verified")
        self.assertTrue(case.with_user(self.manager).can_decide_cancel)
        self.assertIn(self.manager, todo())
        self.assertNotIn(self.staff, todo())
        self._decide(case, decision="accept")
        self.assertEqual(case.state, "cancelled")
        self.assertFalse(todo())

    def test_counter_after_shipment_is_cancelled(self):
        """Hủy vận đơn xong khách mang đến quầy thì vẫn nhận được hàng."""
        for key, value in {"mode": "mock", "to_name": "Kho", "to_phone": "0900000000", "to_address": "1 Kho",
                           "to_ward_name": "Bến Thành", "to_district_name": "Quận 1",
                           "to_province_name": "Hồ Chí Minh", "payment_type_id": "1"}.items():
            self.env["ir.config_parameter"].sudo().set_param(f"refund.ghn.{self.env.company.id}.{key}", value)
        case, _page = self._send(return_method="ghn", pickup_name="An", pickup_phone="0901234567",
                                 pickup_address="1 Lê Lợi", pickup_ward="Bến Thành", pickup_province="Hồ Chí Minh")
        self._step(case, self.staff, confirm_pickup=True, grams=500, length=20, width=20, height=20)
        self._cancel_shipping(case)
        self.env.invalidate_all()
        self._step(case, self.staff, method="counter")
        self.assertEqual((case.state, case.return_method), ("waiting_return", "counter"))
        self._step(case, self.inspector)
        self.assertEqual(case.state, "received")

    def test_empty_reasons_change_nothing(self):
        case, _page = self._send()
        self._received(case)
        self._cancel(case, reason="   ")
        self.assertEqual((case.state, case.cancel_hold), ("received", "none"))
        self._cancel(case, reason="x" * 501)
        self.assertEqual(case.cancel_hold, "none")
        self._cancel(case)
        self._step(case, self.inspector)
        with self.assertRaisesRegex(UserError, "lý do không đồng ý"), self.env.cr.savepoint():
            self._decide(case, decision="refuse")
        with self.assertRaisesRegex(UserError, "Chọn cách bàn giao"), self.env.cr.savepoint():
            self._decide(case, decision="accept")
        with self.assertRaisesRegex(UserError, "Chọn cách bàn giao"), self.env.cr.savepoint():
            self._decide(case, decision="accept", return_channel="carrier")
        self.env.invalidate_all()
        self.assertEqual((case.state, case.cancel_hold), ("inspected", "requested"))

    def _order_again(self):
        """Đơn đã có Ticket kết thúc và hàng đã về tay khách: gửi lại được và đi tới lúc chi."""
        case, page = self._send(request_key="e" * 32)
        self.assertTrue(case, page)
        self._proposal(case)
        self._approve(case)
        case.with_user(self.cashier).action_demo_pay()
        self.env.invalidate_all()
        self.assertEqual(case.state, "paid")

    def test_new_ticket_after_declined_and_closed(self):
        case, _page = self._send()
        self._proposal(case)
        self._post(f"/my/returns/confirm/{case.id}/{case.current_assessment_id.id}",
                   choice="decline", note="Không đồng ý")
        case.with_user(self.staff).write({"return_channel": "counter"})
        case.with_user(self.manager).action_demo_close()
        self.env.invalidate_all()
        self.assertEqual(case.state, "closed")
        self._order_again()

    def test_new_ticket_after_cancel_with_goods_returned(self):
        case, _page = self._send()
        self._received(case)
        self._cancel(case)
        self._step(case, self.inspector)
        self._decide(case, decision="accept", return_channel="counter")
        self.assertEqual(case.state, "cancelled")
        self._order_again()
