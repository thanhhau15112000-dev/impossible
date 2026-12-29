"""Kiểm thử H03.2: trang chủ GocSetUp (dark glass + Mona Sans), đủ 20 SP GocSetUp và /shop."""

from odoo.tests.common import HttpCase, tagged


@tagged("post_install", "-at_install")
class TestGocSetUpWebsite(HttpCase):
    """Xác minh giao diện merchant GocSetUp chạy ổn trên Odoo 19 Website & eCommerce."""

    def test_homepage_renders_gocsetup_design_and_catalog(self):
        resp = self.url_open("/")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("Góc", resp.text)
        self.assertIn("Setup", resp.text)
        self.assertIn("gs-hero-categories", resp.text)
        self.assertNotIn("gsHeroCarousel", resp.text)
        self.assertNotIn("gs-support-col", resp.text)
        self.assertNotIn("gs-cat-idx", resp.text)
        self.assertNotIn("01 ·", resp.text)
        self.assertNotIn("gs-wallpaper", resp.text)
        self.assertNotIn("gs-card-code", resp.text)
        self.assertNotIn("gs-card-tags-overlay", resp.text)
        self.assertIn("/shop", resp.text)
        self.assertIn("/my/orders", resp.text)
        # Kiểm các sản phẩm thật bê từ repo GocSetUp
        self.assertIn("SilentKey Wireless TS01", resp.text)
        self.assertIn("HyperWork", resp.text)
        self.assertIn("Brio 500", resp.text)
        self.assertIn("Orbitkey", resp.text)

    def test_all_20_gocsetup_products_are_published(self):
        gs_count = self.env["ir.model.data"].search_count(
            [("module", "=", "gocsetup_demo"), ("name", "=like", "gs_prod_%")]
        )
        self.assertEqual(gs_count, 20)
        published_gs = self.env["product.template"].search_count(
            [("default_code", "=like", "GS-%"), ("website_published", "=", True)]
        )
        self.assertEqual(published_gs, 20)
        expected = {f"GS-{i:02}" for i in range(1, 21)}
        published = self.env["product.template"].search([("website_published", "=", True)])
        self.assertEqual(len(published), 20)
        self.assertEqual(set(published.mapped("default_code")), expected)
        self.assertFalse(self.env["product.template"].with_context(active_test=False).search(
            [("default_code", "=like", "SP%")], limit=1
        ))

    def test_shop_search_and_product_detail(self):
        shop_resp = self.url_open("/shop")
        self.assertEqual(shop_resp.status_code, 200)
        self.assertIn("SilentKey Wireless TS01", shop_resp.text)
        self.assertNotIn("Laptop ASUS TUF Gaming F15", shop_resp.text)
        self.assertNotIn('<span class="gs-tag">Tài khoản</span>', shop_resp.text)
        self.assertNotIn("BH 12T", shop_resp.text)

        search_resp = self.url_open("/shop?search=HyperWork+Macro")
        self.assertEqual(search_resp.status_code, 200)
        self.assertIn("HyperWork Macro Wireless Mouse", search_resp.text)
        self.assertIn("HyperWork", search_resp.text)
        self.assertNotIn("gs-card-tags-overlay", search_resp.text)
        self.assertNotIn('<span class="gs-tag">Góc Setup</span>', search_resp.text)

        gs_mouse = self.env["product.template"].search([("default_code", "=", "GS-09")], limit=1)
        self.assertTrue(gs_mouse)
        detail_resp = self.url_open(gs_mouse.website_url or f"/shop/product/{gs_mouse.id}")
        self.assertEqual(detail_resp.status_code, 200)
        self.assertIn(gs_mouse.name, detail_resp.text)
        self.assertIn("add_to_cart", detail_resp.text)

        cart_resp = self.url_open("/shop/cart")
        self.assertEqual(cart_resp.status_code, 200)

    def test_shop_cart_is_priced_in_vnd(self):
        user = self.env.ref("gocsetup_demo.portal_user_kh01")
        user.sudo().password = "shop_cart_test_password"
        self.authenticate(user.login, "shop_cart_test_password")
        mouse = self.env["product.template"].search([("default_code", "=", "GS-09")], limit=1)
        before = self.env["sale.order"].search([("partner_id", "=", user.partner_id.id)])
        self.make_jsonrpc_request("/shop/cart/add", {
            "product_template_id": mouse.id, "product_id": mouse.product_variant_id.id, "quantity": 1,
        })
        cart = self.env["sale.order"].search([("partner_id", "=", user.partner_id.id)]) - before
        self.assertEqual(len(cart), 1)
        self.assertEqual(cart.currency_id.name, "VND")
