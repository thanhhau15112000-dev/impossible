"""Kiểm thử dropdown địa chỉ Việt Nam 2 cấp (34 tỉnh/TP, 3.321 phường/xã) + ghi chú thêm."""

from odoo.exceptions import ValidationError
from odoo.tests.common import HttpCase, TransactionCase, tagged

TEST_ONLY_PASSWORD = "vn_addr_test_password"


@tagged("post_install", "-at_install")
class TestGocSetUpVnAddressModel(TransactionCase):
    """Xác minh dữ liệu 2025, đồng bộ hai chiều vn_ward_id <-> city/state_id và view backend."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.vn = cls.env.ref("base.vn")
        cls.us = cls.env.ref("base.us")
        cls.hcm = cls.env["res.country.state"].search(
            [("country_id", "=", cls.vn.id), ("code", "=", "VN-SG")], limit=1
        )
        cls.hn = cls.env["res.country.state"].search(
            [("country_id", "=", cls.vn.id), ("code", "=", "VN-HN")], limit=1
        )
        cls.ward_hcm = cls.env["gocsetup.vn.ward"].search(
            [("state_id", "=", cls.hcm.id)], order="name", limit=1
        )
        cls.ward_hn = cls.env["gocsetup.vn.ward"].search(
            [("state_id", "=", cls.hn.id)], order="name", limit=1
        )

    def test_vn_wards_dataset_loaded_and_idempotent(self):
        Ward = self.env["gocsetup.vn.ward"]
        self.assertTrue(self.vn.state_required)
        self.assertEqual(len(self.vn.state_ids), 34)
        self.assertEqual(Ward.search_count([]), 3321)

        created = Ward._load_vn_wards_2025()
        self.assertEqual(created, 0)
        self.assertEqual(Ward.search_count([]), 3321)

    def test_partner_sync_and_constraints(self):
        Partner = self.env["res.partner"]

        # Chọn trực tiếp vn_ward_id -> tự điền city, state_id, country_id VN
        p1 = Partner.create(
            {
                "name": "Khách Test Ward",
                "vn_ward_id": self.ward_hcm.id,
                "street": "123 Nguyễn Huệ",
                "street2": "Gọi trước khi giao",
            }
        )
        self.assertEqual(p1.city, self.ward_hcm.name)
        self.assertEqual(p1.state_id, self.hcm)
        self.assertEqual(p1.country_id, self.vn)
        self.assertTrue(p1.is_vn_address)

        # Truyền country_id + state_id + city (giống submit từ portal/checkout) -> tự gắn vn_ward_id
        p2 = Partner.create(
            {
                "name": "Khách Test Portal Submit",
                "country_id": self.vn.id,
                "state_id": self.hn.id,
                "city": self.ward_hn.name,
                "street": "12 Tràng Tiền",
                "street2": "Để ở lễ tân",
            }
        )
        self.assertEqual(p2.vn_ward_id, self.ward_hn)

        # Đổi state_id sang tỉnh khác mà không đổi ward -> xóa liên kết ward cũ
        p2.write({"state_id": self.hcm.id})
        self.assertFalse(p2.vn_ward_id)

        # Gắn ward không thuộc state_id hiện tại -> chặn bằng ValidationError
        with self.assertRaises(ValidationError):
            p1.write({"state_id": self.hn.id, "vn_ward_id": self.ward_hcm.id})

        # Đổi sang quốc gia khác VN -> bỏ liên kết ward, giữ city tự nhập
        p1.write({"country_id": self.us.id, "state_id": False, "city": "San Jose"})
        self.assertFalse(p1.vn_ward_id)
        self.assertFalse(p1.is_vn_address)
        self.assertEqual(p1.city, "San Jose")

    def test_backend_partner_views_render_vn_dropdowns(self):
        Partner = self.env["res.partner"]
        for xmlid in (
            "base.view_partner_form",
            "base.view_partner_address_form",
        ):
            view = self.env.ref(xmlid)
            arch = Partner.get_view(view_id=view.id, view_type="form")["arch"]
            self.assertIn('name="vn_ward_id"', arch)
            self.assertIn('name="is_vn_address"', arch)
            self.assertIn("Ghi chú thêm", arch)


@tagged("post_install", "-at_install")
class TestGocSetUpVnAddressHttp(HttpCase):
    """Xác minh endpoint JSON-RPC và 3 form frontend (/my/account, /my/address, /shop/address)."""

    def test_vn_wards_rpc_and_frontend_forms(self):
        vn = self.env.ref("base.vn")
        hcm = self.env["res.country.state"].search(
            [("country_id", "=", vn.id), ("code", "=", "VN-SG")], limit=1
        )
        ward = self.env["gocsetup.vn.ward"].search(
            [("state_id", "=", hcm.id)], order="name", limit=1
        )
        user_kh01 = self.env.ref("gocsetup_demo.portal_user_kh01")
        user_kh01.sudo().password = TEST_ONLY_PASSWORD
        user_kh01.partner_id.sudo().write(
            {
                "country_id": vn.id,
                "state_id": hcm.id,
                "city": ward.name,
                "street": "123 Lê Lợi",
                "street2": "Giao giờ hành chính",
            }
        )

        # Kiểm endpoint JSON-RPC lấy phường/xã theo tỉnh/thành
        rpc_resp = self.url_open(
            f"/gocsetup/vn_wards/{hcm.id}",
            data='{"jsonrpc":"2.0","method":"call","params":{},"id":1}',
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(rpc_resp.status_code, 200)
        wards_payload = rpc_resp.json()["result"]["wards"]
        self.assertEqual(len(wards_payload), 168)

        self.authenticate(user_kh01.login, TEST_ONLY_PASSWORD)

        for url in ("/my/account", "/my/address?address_type=delivery"):
            resp = self.url_open(url)
            self.assertEqual(resp.status_code, 200)
            self.assertIn("Tỉnh / Thành phố", resp.text)
            self.assertIn("Phường / Xã / Đặc khu", resp.text)
            self.assertIn('<select id="o_city" name="city"', resp.text)
            self.assertIn("Địa chỉ chi tiết", resp.text)
            self.assertIn("Ghi chú thêm", resp.text)

        # Kiểm submit tạo/cập nhật địa chỉ trên /my/address/submit
        account_resp = self.url_open("/my/account")
        import re

        m = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', account_resp.text)
        self.assertTrue(m)
        csrf = m.group(1)
        submit_resp = self.url_open(
            "/my/address/submit",
            data={
                "csrf_token": csrf,
                "partner_id": str(user_kh01.partner_id.id),
                "name": user_kh01.partner_id.name,
                "email": user_kh01.partner_id.email,
                "phone": "0901000001",
                "country_id": str(vn.id),
                "state_id": str(hcm.id),
                "city": ward.name,
                "vn_ward_id": str(ward.id),
                "street": "456 Nguyễn Thị Minh Khai",
                "street2": "Gọi trước 15 phút",
                "address_type": "billing",
                "required_fields": "name,email",
            },
        )
        self.assertEqual(submit_resp.status_code, 200)
        partner = self.env["res.partner"].browse(user_kh01.partner_id.id)
        self.assertEqual(partner.street, "456 Nguyễn Thị Minh Khai")
        self.assertEqual(partner.street2, "Gọi trước 15 phút")
        self.assertEqual(partner.state_id, hcm)
        self.assertEqual(partner.city, ward.name)
        self.assertEqual(partner.vn_ward_id, ward)

        # Kiểm thêm sản phẩm vào giỏ rồi mở /shop/address
        import json

        product_tmpl = self.env["product.template"].search(
            [("default_code", "=", "GS-09")], limit=1
        )
        self.assertTrue(product_tmpl)
        add_resp = self.url_open(
            "/shop/cart/add",
            data=json.dumps(
                {
                    "jsonrpc": "2.0",
                    "method": "call",
                    "params": {
                        "product_template_id": product_tmpl.id,
                        "product_id": product_tmpl.product_variant_id.id,
                        "quantity": 1,
                    },
                    "id": 2,
                }
            ),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(add_resp.status_code, 200)
        self.assertNotIn("error", add_resp.json())

        shop_addr_resp = self.url_open("/shop/address?address_type=delivery")
        self.assertEqual(shop_addr_resp.status_code, 200)
        self.assertIn("Tỉnh / Thành phố", shop_addr_resp.text)
        self.assertIn("Phường / Xã / Đặc khu", shop_addr_resp.text)
        self.assertIn('<select id="o_city" name="city"', shop_addr_resp.text)
        self.assertIn("Địa chỉ chi tiết", shop_addr_resp.text)
        self.assertIn("Ghi chú thêm", shop_addr_resp.text)

        # Kiểm khách có địa chỉ cũ (country_id rỗng, city không khớp phường/xã mới):
        # vẫn pre-select VN và giữ tùy chọn cũ để JS không biến dropdown thành ô nhập tay
        user_kh01.partner_id.sudo().write(
            {"country_id": False, "state_id": False, "vn_ward_id": False, "city": "Q.1"}
        )
        legacy_resp = self.url_open("/my/account")
        self.assertEqual(legacy_resp.status_code, 200)
        self.assertTrue(
            re.search(
                rf'<option[^>]*value="{vn.id}"[^>]*selected[^>]*code="VN"',
                legacy_resp.text,
            )
        )
        self.assertIn("Q.1 (cũ - chọn lại phường/xã)", legacy_resp.text)
