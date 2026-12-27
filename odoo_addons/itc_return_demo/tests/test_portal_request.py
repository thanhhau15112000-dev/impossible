"""Khách gửi yêu cầu trên portal: đúng đơn, đúng số lượng, bấm hai lần chỉ ra một Ticket (T03)."""

import re
from unittest.mock import patch

from odoo import Command
from odoo.http import request
from odoo.tests import HttpCase, new_test_user, tagged

from ..portal import CustomerReturns

PASSWORD = "t03_portal_test_password"


@tagged("post_install", "-at_install")
class TestPortalRequest(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        currency = cls.env.ref("base.VND")
        currency.active = True
        cls.pricelist = cls.env["product.pricelist"].create({"name": "VND T03", "currency_id": currency.id})
        cls.product = cls.env["product.product"].create({"name": "Chuột T03", "is_storable": False})
        cls.user, cls.other = (
            new_test_user(cls.env, login, "base.group_portal", password=PASSWORD, email=f"{login}@localhost.test")
            for login in ("t03_khach_a", "t03_khach_b"))
        cls.order, cls.other_order = (cls._sell(user) for user in (cls.user, cls.other))

    @classmethod
    def _sell(cls, user):
        order = cls.env["sale.order"].create({
            "partner_id": user.partner_id.id, "pricelist_id": cls.pricelist.id,
            "order_line": [Command.create({
                "product_id": cls.product.id, "product_uom_qty": 2, "price_unit": 100000})],
        })
        order.action_confirm()
        order.picking_ids.move_ids.write({"quantity": 2, "picked": True})
        order.picking_ids.with_context(skip_sms=True, skip_backorder=True).button_validate()
        return order

    def setUp(self):
        super().setUp()
        # Trang chỉ mở trong database demo. Bài thử giữ nguyên các kiểm tra còn lại.
        owner = patch.object(CustomerReturns, "_owner", lambda controller: request.env.user.partner_id)
        owner.start()
        self.addCleanup(owner.stop)
        self.authenticate(self.user.login, PASSWORD)

    def _cases(self):
        self.env.invalidate_all()
        return self.env["refund.case"].search([("partner_id", "=", self.user.partner_id.id)])

    def _form(self):
        page = self.url_open("/my/returns").text
        return {name: re.search(rf'name="{name}" value="([^"]+)"', page)[1]
                for name in ("csrf_token", "request_key")}

    def _send(self, form=None, order=None, **values):
        order = order or self.order
        line = order.order_line.id
        data = {**(form or self._form()), f"reason_{line}": values.get("reason", "damaged"),
                f"qty_{line}": values.get("qty", "1"), f"note_{line}": "Liệt nút"}
        return self.url_open(f"/my/returns/request/sales/{order.id}", data=data)

    def test_request_shows_its_code_and_holds_the_unit(self):
        page = self._send()
        case = self._cases()
        self.assertEqual(len(case), 1)
        self.assertIn("Mã theo dõi", page.text)
        self.assertIn(case.name, page.text)
        self.assertEqual((case.state, case.intake_channel, case.line_id.sale_line_id, case.requested_qty,
                          case.reason_code, case.verified_by_id),
                         ("verified", "portal", self.order.order_line, 1, "damaged", self.user))
        self.assertTrue(case.verified_at)
        item = self.env["refund.order.source"]._read_order_lines(
            self.env["refund.order.source"]._session(), "sales", self.order.id)[0]
        self.assertEqual(item.held_qty, 1)

    def test_sending_twice_makes_one_ticket(self):
        """Mua 2, gửi lại cùng biểu mẫu trả 1: không được thành hai Ticket."""
        form = self._form()
        self._send(form)
        again = self._send(form)
        case = self._cases()
        self.assertEqual(len(case), 1)
        self.assertIn("đã được gửi trước đó", again.text)
        self.assertIn(case.name, again.text)
        # Mở trang mới rồi gửi là một yêu cầu khác, cho chiếc còn lại.
        self._send()
        self.assertEqual(len(self._cases()), 2)

    def test_wrong_quantity_or_reason_creates_nothing(self):
        for qty in ("0", "-1", "3", "1.5", "abc", ""):
            with self.subTest(qty=qty):
                self.assertIn("Nhập số lượng từ 1", self._send(qty=qty).text)
        self.assertIn("Chọn lý do", self._send(reason="").text)
        self.assertIn("Nhập số lượng từ 1", self._send(reason="khac").text)
        self.assertIn("Trang đã cũ", self._send({**self._form(), "request_key": "x"}).text)
        self.assertFalse(self._cases())

    def test_other_customer_is_blocked(self):
        self.assertEqual(self._send(order=self.other_order).status_code, 404)
        self.assertFalse(self.env["refund.case"].search([
            ("line_ids.sale_line_id", "in", self.other_order.order_line.ids)]))
        self._send()
        case = self._cases()
        self.authenticate(self.other.login, PASSWORD)
        self.assertNotIn(case.name, self.url_open(f"/my/returns?sent={case.id}").text)
