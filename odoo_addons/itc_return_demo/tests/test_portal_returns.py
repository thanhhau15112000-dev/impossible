"""Trang trả hàng của khách vẫn mở được khi có đơn không đọc được."""

import re
from unittest.mock import patch

from odoo import Command
from odoo.tests import HttpCase, tagged

from odoo.addons.refund_agent.services.contracts import ValidationError as OrderDataError

from .. import portal

TEST_ONLY_PASSWORD = "returns_portal_test_password"


@tagged("post_install", "-at_install")
class TestReturnPortalBlockedOrder(HttpCase):
    def setUp(self):
        super().setUp()
        user = self.env.ref("gocsetup_demo.portal_user_kh01")
        user.sudo().password = TEST_ONLY_PASSWORD
        self.partner = user.partner_id
        # Route chỉ mở ở gocsetup_demo, CI chạy test trong database tên khác.
        self.startPatcher(patch.object(
            portal.CustomerReturns, "_owner", lambda controller: portal.request.env.user.partner_id))
        usd = self.env.ref("base.USD")
        usd.active = True
        pricelist = self.env["product.pricelist"].create({"name": "USD thử", "currency_id": usd.id})
        product = self.env["product.product"].create({"name": "Hàng thử USD", "type": "consu"})
        self.usd_order = self.env["sale.order"].create({
            "partner_id": self.partner.id, "pricelist_id": pricelist.id,
            "order_line": [Command.create({"product_id": product.id, "product_uom_qty": 1, "price_unit": 10})],
        })
        self.usd_order.action_confirm()
        self.so001 = self.env.ref("gocsetup_demo.order_so001")
        self.authenticate(user.login, TEST_ONLY_PASSWORD)

    def _page(self, url="/my/returns", data=None):
        response = self.url_open(url, data=data)
        self.assertEqual(response.status_code, 200)
        return response.text

    def _cases(self):
        return self.env["refund.case"].search([("partner_id", "=", self.partner.id)])

    def _csrf(self, page):
        return re.search(r'name="csrf_token" value="([^"]+)"', page).group(1)

    def test_non_vnd_order_is_listed_with_reason(self):
        mouse = self.so001.order_line.filtered(lambda line: line.product_id.default_code == "GS-09")
        with self.assertLogs(portal._logger, "WARNING") as logs:
            page = self._page()
            self.assertIn(self.usd_order.name, page)
            self.assertIn("Đơn không tính bằng VND.", page)
            self.assertIn(f"báo mã đơn {self.usd_order.name}", page)
            self.assertIn("Hàng thử USD", page)
            self.assertIn(f"/my/returns/request/sales/{self.so001.id}", page)
            self.assertNotIn(f"/my/returns/request/sales/{self.usd_order.id}", page)
            token = self._csrf(page)

            # Gửi thẳng yêu cầu cho đơn bị chặn: báo lại trên trang, không tạo hồ sơ.
            before = self._cases()
            line = self.usd_order.order_line
            page = self._page(f"/my/returns/request/sales/{self.usd_order.id}", {
                "csrf_token": token, f"reason_{line.id}": "damaged", f"qty_{line.id}": "1"})
            self.assertIn(f"Đơn {self.usd_order.name} chưa trả hàng online được.", page)
            self.assertEqual(self._cases(), before)

            # Đơn khác vẫn gửi được và yêu cầu vẫn hiện.
            page = self._page(f"/my/returns/request/sales/{self.so001.id}", {
                "csrf_token": token, f"reason_{mouse.id}": "damaged", f"qty_{mouse.id}": "1"})
            case = self._cases() - before
            self.assertEqual(len(case), 1)
            self.assertIn(f"Đã gửi yêu cầu <strong>{case.name}</strong>", page)
            self.assertIn("Đơn không tính bằng VND.", page)
        self.assertIn("Chỉ hỗ trợ đơn hàng tính bằng VND.", "\n".join(logs.output))

    def test_staff_message_is_logged_not_shown(self):
        source = type(self.env["refund.order.source"])
        error = OrderDataError("Cần đối chiếu phiếu trả POS với Ticket đã chi.")
        with patch.object(source, "_quantities", side_effect=error), \
                self.assertLogs(portal._logger, "WARNING") as logs:
            page = self._page()
        self.assertIn(self.so001.name, page)
        self.assertIn("Thông tin trả hàng của đơn cần cửa hàng đối chiếu lại.", page)
        self.assertNotIn(str(error), page)
        self.assertIn(str(error), "\n".join(logs.output))
