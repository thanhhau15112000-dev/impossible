"""Kiểm thử H03.5: tài khoản portal khách mẫu, phân quyền /my/orders và POS ngoài portal."""

from odoo.exceptions import AccessError
from odoo.tests.common import HttpCase, TransactionCase, tagged

from ..hooks import setup_store

TEST_ONLY_PASSWORD = "h03_portal_test_password"


@tagged("post_install", "-at_install")
class TestGocSetUpPortalAccess(TransactionCase):
    """Đảm bảo khách chỉ đọc được đơn Sales của chính mình theo record rule Odoo."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user_kh01 = cls.env.ref("gocsetup_demo.portal_user_kh01")
        cls.user_kh02 = cls.env.ref("gocsetup_demo.portal_user_kh02")
        cls.user_kh03 = cls.env.ref("gocsetup_demo.portal_user_kh03")
        cls.so001 = cls.env.ref("gocsetup_demo.order_so001")
        cls.so002 = cls.env.ref("gocsetup_demo.order_so002")

    def test_portal_users_are_configured_and_idempotent(self):
        portal_group = self.env.ref("base.group_portal")
        internal_group = self.env.ref("base.group_user")

        for code, user in (
            ("KH01", self.user_kh01),
            ("KH02", self.user_kh02),
            ("KH03", self.user_kh03),
        ):
            self.assertEqual(user.partner_id.ref, code)
            self.assertIn(portal_group, user.group_ids)
            self.assertNotIn(internal_group, user.group_ids)
            self.assertTrue(user.share)

        setup_store(self.env)
        portal_xmlid_count = self.env["ir.model.data"].search_count(
            [("module", "=", "gocsetup_demo"), ("name", "=like", "portal_user_%")]
        )
        self.assertEqual(portal_xmlid_count, 3)

    def test_portal_record_rule_isolation(self):
        kh01_orders = self.env["sale.order"].with_user(self.user_kh01).search([])
        self.assertIn(self.so001, kh01_orders)
        self.assertNotIn(self.so002, kh01_orders)
        self.assertEqual(len(kh01_orders), 5)

        kh02_orders = self.env["sale.order"].with_user(self.user_kh02).search([])
        self.assertIn(self.so002, kh02_orders)
        self.assertNotIn(self.so001, kh02_orders)
        self.assertEqual(len(kh02_orders), 7)

        # KH03 chỉ có đơn POS, không có đơn Sales trên portal
        kh03_orders = self.env["sale.order"].with_user(self.user_kh03).search([])
        self.assertFalse(kh03_orders)

        # Truy cập trực tiếp đơn của khách khác phải bị chặn
        with self.assertRaises(AccessError):
            _ = self.so002.with_user(self.user_kh01).name
        with self.assertRaises(AccessError):
            _ = self.so001.with_user(self.user_kh02).name


@tagged("post_install", "-at_install")
class TestGocSetUpPortalHttp(HttpCase):
    """Kiểm thử HTTP thật trên route chuẩn /my/orders của Odoo 19."""

    def test_portal_my_orders_and_cross_account_block(self):
        user_kh01 = self.env.ref("gocsetup_demo.portal_user_kh01")
        user_kh01.sudo().password = TEST_ONLY_PASSWORD
        so001 = self.env.ref("gocsetup_demo.order_so001")
        so002 = self.env.ref("gocsetup_demo.order_so002")

        self.authenticate(user_kh01.login, TEST_ONLY_PASSWORD)

        list_resp = self.url_open("/my/orders")
        self.assertEqual(list_resp.status_code, 200)
        self.assertIn("SO001", list_resp.text)
        self.assertNotIn("SO002", list_resp.text)
        # Đơn POS027 của KH01 không hiển thị ở danh sách /my/orders mặc định
        self.assertNotIn("POS027", list_resp.text)

        detail_resp = self.url_open(f"/my/orders/{so001.id}")
        self.assertEqual(detail_resp.status_code, 200)
        self.assertIn("SO001", detail_resp.text)
        self.assertIn("HyperWork Macro Wireless Mouse", detail_resp.text)

        # Khách A mở thẳng URL đơn của khách B phải bị chặn / chuyển hướng về /my
        other_resp = self.url_open(f"/my/orders/{so002.id}", allow_redirects=True)
        self.assertNotIn("SO002", other_resp.text)
