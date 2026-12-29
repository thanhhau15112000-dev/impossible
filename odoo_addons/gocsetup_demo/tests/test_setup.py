"""Kiểm thử H03.1, H03.3, H03.4: cấu hình shop, 300 đơn mẫu, RC01 và idempotency."""

import json
from pathlib import Path

from odoo import Command, fields
from odoo.tests.common import TransactionCase, tagged

from ..hooks import (
    BANK_PM_NAME,
    CASH_PM_NAME,
    POS_CONFIG_NAME,
    PRICELIST_NAME,
    setup_store,
)


@tagged("post_install", "-at_install")
class TestGocSetUpSetup(TransactionCase):
    """Đảm bảo gocsetup_demo hoạt động độc lập và giữ đúng 300 đơn mẫu + RC01."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.warehouse = cls.env["stock.warehouse"].search(
            [("company_id", "=", cls.company.id)],
            limit=1,
        )
        cls.product = cls.env["product.template"].create(
            {
                "name": "Chuột thử nghiệm H03.1",
                "default_code": "GS-TEST-MOUSE",
                "list_price": 450000.0,
                "type": "consu",
                "is_storable": True,
                "sale_ok": True,
                "available_in_pos": True,
                "taxes_id": [Command.clear()],
            }
        ).product_variant_id
        cls.env["stock.quant"].with_context(inventory_mode=True).create(
            {
                "product_id": cls.product.id,
                "location_id": cls.warehouse.lot_stock_id.id,
                "inventory_quantity": 5,
            }
        ).action_apply_inventory()

    def _seeded_xmlid_count(self, prefix: str) -> int:
        return self.env["ir.model.data"].search_count(
            [("module", "=", "gocsetup_demo"), ("name", "=like", f"{prefix}%")]
        )

    def test_independent_install_and_store_config(self):
        refund_module = self.env["ir.module.module"].search(
            [("name", "=", "refund_agent")],
            limit=1,
        )
        self.assertNotEqual(
            refund_module.state,
            "installed",
            "gocsetup_demo không được phụ thuộc hoặc tự cài refund_agent",
        )

        self.assertEqual(self.company.currency_id.name, "VND")
        self.assertTrue(self.company.chart_template)
        self.assertTrue(self.warehouse)

        pricelist = self.env["product.pricelist"].search(
            [("name", "=", PRICELIST_NAME), ("company_id", "=", self.company.id)],
        )
        self.assertEqual(len(pricelist), 1)
        self.assertEqual(pricelist.currency_id.name, "VND")

        pos_config = self.env["pos.config"].search(
            [("name", "=", POS_CONFIG_NAME), ("company_id", "=", self.company.id)],
        )
        self.assertEqual(len(pos_config), 1)
        self.assertSetEqual(
            set(pos_config.payment_method_ids.mapped("name")),
            {CASH_PM_NAME, BANK_PM_NAME},
        )

        self.assertTrue(self.env.ref("gocsetup_demo.partner_demo_online"))
        self.assertTrue(self.env.ref("gocsetup_demo.partner_demo_pos"))
        self.assertTrue(self.env.ref("gocsetup_demo.user_gocsetup_sales"))
        self.assertTrue(self.env.ref("gocsetup_demo.user_gocsetup_cashier"))

    def test_seeded_300_orders_and_history_counts(self):
        self.assertEqual(self._seeded_xmlid_count("customer_kh"), 80)
        self.assertEqual(self._seeded_xmlid_count("gs_prod_"), 20)
        self.assertEqual(self._seeded_xmlid_count("order_so"), 189)
        self.assertEqual(self._seeded_xmlid_count("order_pos"), 111)
        self.assertEqual(self._seeded_xmlid_count("refund_"), 21)

        # Kiểm đếm trực tiếp trên model nghiệp vụ (tách riêng 6 đơn hoàn POS)
        self.assertEqual(self.env["sale.order"].search_count([("name", "=like", "SO%")]), 189)
        pos_orders = self.env["pos.order"].search([])
        original_pos = pos_orders.filtered(
            lambda o: o.name.startswith("POS") and not o.lines.mapped("refunded_orderline_id")
        )
        refund_pos = pos_orders.filtered(lambda o: bool(o.lines.mapped("refunded_orderline_id")))
        self.assertEqual(len(original_pos), 111)
        self.assertEqual(len(refund_pos), 6)

    def test_rc01_demo_order_and_policy_sample_file(self):
        so001 = self.env.ref("gocsetup_demo.order_so001")
        self.assertEqual(so001.partner_id.ref, "KH01")
        self.assertEqual(so001.amount_total, 6330000.0)

        mouse_line = so001.order_line.filtered(lambda l: l.product_id.default_code == "GS-09")
        self.assertEqual(len(mouse_line), 1)
        self.assertEqual(mouse_line.product_uom_qty, 1.0)
        self.assertEqual(mouse_line.price_unit, 840000.0)
        self.assertEqual(mouse_line.qty_delivered, 1.0)
        self.assertIn("890.000đ", mouse_line.name)
        self.assertIn("50.000đ", mouse_line.name)

        posted_invoices = so001.invoice_ids.filtered(
            lambda m: m.move_type == "out_invoice" and m.state == "posted"
        )
        self.assertEqual(len(posted_invoices), 1)
        self.assertIn(posted_invoices.payment_state, ("in_payment", "paid"))

        desk_line = so001.order_line.filtered(lambda l: l.product_id.default_code == "GS-13")
        self.assertEqual(len(desk_line), 1)
        self.assertEqual(desk_line.move_ids.move_line_ids.lot_id.mapped("name"), ["GS-13-0001"])

        policy_path = Path(__file__).resolve().parent.parent / "data" / "policy_gocsetup_v1.json"
        self.assertTrue(policy_path.is_file())
        policy_data = json.loads(policy_path.read_text(encoding="utf-8"))
        self.assertEqual(policy_data["policy"]["code"], "GOCSETUP-V1")

    def test_setup_store_is_idempotent(self):
        before_so = self.env["sale.order"].search_count([])
        before_po = self.env["pos.order"].search_count([])
        before_partners = self.env["res.partner"].search_count([])
        before_products = self.env["product.template"].search_count([])

        setup_store(self.env)
        setup_store(self.env)

        self.assertEqual(self.env["sale.order"].search_count([]), before_so)
        self.assertEqual(self.env["pos.order"].search_count([]), before_po)
        self.assertEqual(self.env["res.partner"].search_count([]), before_partners)
        self.assertEqual(self.env["product.template"].search_count([]), before_products)
        self.assertEqual(
            self.env["product.pricelist"].search_count(
                [("name", "=", PRICELIST_NAME), ("company_id", "=", self.company.id)]
            ),
            1,
        )
        self.assertEqual(
            self.env["pos.config"].search_count(
                [("name", "=", POS_CONFIG_NAME), ("company_id", "=", self.company.id)]
            ),
            1,
        )
        self.assertEqual(
            self.env["pos.payment.method"].search_count(
                [
                    ("name", "in", [CASH_PM_NAME, BANK_PM_NAME]),
                    ("company_id", "=", self.company.id),
                ]
            ),
            2,
        )

    def test_new_order_defaults_to_vnd_pricelist(self):
        # Tắt tính năng bảng giá thì đơn lấy VND từ công ty và test không chứng minh được gì.
        self.env.ref("base.group_user").implied_ids |= self.env.ref("product.group_product_pricelist")
        usd = self.env.ref("base.USD")
        usd.active = True
        self.env["product.pricelist"].create(
            {"name": "Mặc định USD", "currency_id": usd.id, "company_id": self.company.id, "sequence": 10}
        )
        pricelist = self.env["product.pricelist"].search(
            [("name", "=", PRICELIST_NAME), ("company_id", "=", self.company.id)],
        )
        website = self.env["website"].search([("company_id", "=", self.company.id)], limit=1)
        self.assertTrue(pricelist._is_available_on_website(website))

        for partner in (
            self.env.ref("gocsetup_demo.portal_user_kh01").partner_id,
            self.env["res.partner"].create({"name": "Khách mới"}),
        ):
            order = self.env["sale.order"].create({"partner_id": partner.id})
            self.assertEqual(order.pricelist_id, pricelist)
            self.assertEqual(order.currency_id.name, "VND")

    def test_sales_order_delivery_and_payment_flow(self):
        partner = self.env.ref("gocsetup_demo.partner_demo_online")
        pricelist = self.env["product.pricelist"].search(
            [("name", "=", PRICELIST_NAME), ("company_id", "=", self.company.id)],
            limit=1,
        )
        order = self.env["sale.order"].create(
            {
                "partner_id": partner.id,
                "pricelist_id": pricelist.id,
                "order_line": [
                    Command.create(
                        {
                            "product_id": self.product.id,
                            "product_uom_qty": 1,
                            "price_unit": 450000.0,
                            "tax_ids": [Command.clear()],
                        }
                    )
                ],
            }
        )
        order.action_confirm()

        self.assertTrue(order.picking_ids)
        for picking in order.picking_ids:
            for move in picking.move_ids:
                move.quantity = move.product_uom_qty
                move.picked = True
            picking.with_context(skip_backorder=True, skip_sms=True).button_validate()

        self.assertEqual(order.order_line.qty_delivered, 1.0)

        invoice = order._create_invoices()
        invoice.invoice_date = fields.Date.today()
        invoice.action_post()

        self.env["account.payment.register"].with_context(
            active_model="account.move",
            active_ids=invoice.ids,
        ).create({"payment_date": fields.Date.today()}).action_create_payments()

        self.assertEqual(invoice.amount_total, 450000.0)
        self.assertIn(invoice.payment_state, ("in_payment", "paid"))

    def test_pos_order_payment_and_picking_flow(self):
        partner = self.env.ref("gocsetup_demo.partner_demo_pos")
        pos_config = self.env["pos.config"].search(
            [("name", "=", POS_CONFIG_NAME), ("company_id", "=", self.company.id)],
            limit=1,
        )
        cash_pm = pos_config.payment_method_ids.filtered(lambda pm: pm.is_cash_count)[:1]
        self.assertTrue(cash_pm)

        session = self.env["pos.session"].create(
            {"config_id": pos_config.id, "user_id": self.env.uid}
        )
        session.action_pos_session_open()

        pos_order = self.env["pos.order"].create(
            {
                "name": "POS-TEST-H031",
                "session_id": session.id,
                "partner_id": partner.id,
                "amount_tax": 0.0,
                "amount_total": 450000.0,
                "amount_paid": 0.0,
                "amount_return": 0.0,
                "lines": [
                    Command.create(
                        {
                            "product_id": self.product.id,
                            "full_product_name": self.product.display_name,
                            "qty": 1,
                            "price_unit": 450000.0,
                            "price_subtotal": 450000.0,
                            "price_subtotal_incl": 450000.0,
                            "tax_ids": [Command.clear()],
                        }
                    )
                ],
            }
        )
        pos_order.add_payment(
            {
                "pos_order_id": pos_order.id,
                "amount": 450000.0,
                "payment_method_id": cash_pm.id,
                "payment_date": fields.Datetime.now(),
            }
        )
        pos_order.action_pos_order_paid()
        pos_order._create_order_picking()

        self.assertEqual(pos_order.state, "paid")
        self.assertEqual(pos_order.amount_paid, 450000.0)
        self.assertTrue(pos_order.picking_ids)
