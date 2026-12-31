from unittest.mock import Mock, patch

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, new_test_user, tagged

from ..wizard.return_shipping import gateway, gateway_detail, requests


@tagged("post_install", "-at_install")
class TestReturnShipping(TransactionCase):
    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls.admin = new_test_user(
            cls.env, "ship_admin", "base.group_user,refund_agent.group_refund_admin"
        )
        cls.intake = new_test_user(
            cls.env, "ship_intake",
            "base.group_user,sales_team.group_sale_salesman_all_leads,refund_agent.group_refund_intake",
        )
        cls.vn = cls.env.ref("base.vn")
        cls.hcm = cls.env["res.country.state"].search(
            [("country_id", "=", cls.vn.id), ("name", "ilike", "Hồ Chí Minh")], limit=1
        )
        if not cls.hcm:
            cls.hcm = cls.env["res.country.state"].create(
                {"country_id": cls.vn.id, "name": "Hồ Chí Minh", "code": "VN-SG-TEST"}
            )
        currency = cls.env.ref("base.VND")
        currency.active = True
        order = cls.env["sale.order"].create({
            "partner_id": cls.env["res.partner"].create({"name": "Khách Ship Test"}).id,
            "pricelist_id": cls.env["product.pricelist"].create({"name": "VND Ship", "currency_id": currency.id}).id,
            "order_line": [Command.create({
                "product_id": cls.env["product.product"].create({"name": "Chuột Ship", "is_storable": False}).id,
                "product_uom_qty": 2, "price_unit": 100000,
            })],
        })
        order.action_confirm()
        order.picking_ids.move_ids.write({"quantity": 2, "picked": True})
        order.picking_ids.with_context(skip_sms=True, skip_backorder=True).button_validate()
        cls.order = order

    def _set_params(self, **values: str) -> None:
        params = self.env["ir.config_parameter"].sudo()
        cid = self.env.company.id
        defaults = {
            "mode": "mock",
            "shop_id": "237954",
            "token": "secret-tok-12345",
            "payment_type_id": "1",
            "to_name": "Kho Góc Setup",
            "to_phone": "0987654321",
            "to_address": "123 Lê Lợi",
            "to_ward_name": "Phường Sài Gòn",
            "to_province_name": self.hcm.name,
            **values,
        }
        for key, val in defaults.items():
            params.set_param(f"refund.ghn.{cid}.{key}", val)

    def _waiting_mock_case(self):
        self._set_params(mode="mock")
        case = self.env["refund.case"].create({
            "line_vals": {"sale_line_id": self.order.order_line.id, "requested_qty": 1, "reason_code": "damaged"},
        })
        case._mark_order_verified(self.order, fields.Datetime.now())
        wizard = self.env["refund.flow"].with_user(self.intake).create({
            "case_id": case.id,
            "step": "reserve",
            "revision": case.version,
            "method": "ghn",
            "pickup_name": "Khách A",
            "pickup_phone": "0912345678",
            "pickup_address": "45 Nguyễn Huệ",
            "pickup_province_id": self.hcm.id,
            "pickup_province": self.hcm.name,
            "pickup_ward": "Phường Bến Thành",
            "grams": 500,
            "length": 20,
            "width": 15,
            "height": 10,
            "confirm_pickup": True,
        })
        wizard.action_apply()
        return case

    def test_lookup_after_timeout(self) -> None:
        config = {"shop_id": "123", "token": "test"}.get
        response = Mock(status_code=200)
        response.json.return_value = {
            "code": 200, "data": {"order_code": "TEST01", "status": "transporting",
                                  "client_order_code": "RT-1", "total_fee": 20900},
        }
        with patch.object(requests, "post", side_effect=requests.Timeout) as post, \
                patch.object(requests, "get", return_value=response) as get:
            self.assertEqual(gateway(config, "RT-1", {"client_order_code": "RT-1"}), (False, "unknown"))
            self.assertEqual(gateway_detail(config, "RT-1"), ("TEST01", "transit", "transporting", 20900))
            post.assert_called_once()
            self.assertEqual(get.call_args.kwargs["params"], {"client_order_code": "RT-1"})
            self.assertEqual(gateway(config, "RT-2"), (False, "unknown"))

    def test_create_omits_status_and_client_code(self) -> None:
        config = {"shop_id": "123", "token": "test"}.get
        response = Mock(status_code=200)
        response.json.return_value = {
            "code": 200, "data": {"order_code": "LYWNRF", "total_fee": 20900},
        }
        with patch.object(requests, "post", return_value=response):
            self.assertEqual(
                gateway_detail(config, "RT-1", payload={"client_order_code": "RT-1"}),
                ("LYWNRF", "ready", "ready_to_pick", 20900),
            )

    def test_sync_with_order_code_uses_detail(self) -> None:
        config = {"shop_id": "123", "token": "test"}.get
        response = Mock(status_code=200)
        response.json.return_value = {
            "code": 200, "data": {"order_code": "GHN1", "client_order_code": "", "status": "cancel"},
        }
        with patch.object(requests, "post", return_value=response) as post, \
                patch.object(requests, "get") as get:
            self.assertEqual(gateway_detail(config, "RT-1", order_code="GHN1"), ("GHN1", "cancelled", "cancel", None))
            self.assertIn("shipping-order/detail", post.call_args.args[0])
            self.assertEqual(post.call_args.kwargs["json"], {"order_code": "GHN1"})
            get.assert_not_called()

    def test_cancel_uses_detail_when_ghn_clears_client_code(self) -> None:
        config = {"shop_id": "123", "token": "test"}.get
        cancel_resp = Mock(status_code=200)
        cancel_resp.json.return_value = {
            "code": 200, "data": [{"order_code": "GHN1", "result": True, "message": "OK"}],
        }
        detail_resp = Mock(status_code=200)
        detail_resp.json.return_value = {
            "code": 200, "data": {"order_code": "GHN1", "client_order_code": "", "status": "cancel"},
        }
        with patch.object(requests, "post", side_effect=[cancel_resp, detail_resp]) as post, \
                patch.object(requests, "get") as get:
            self.assertEqual(
                gateway_detail(config, "RT-1", cancel="GHN1", cancel_reason="Khách đổi ý"),
                ("GHN1", "cancelled", "cancel", None),
            )
            self.assertIn("switch-status/cancel", post.call_args_list[0].args[0])
            self.assertEqual(post.call_args_list[0].kwargs["json"], {"order_codes": ["GHN1"], "reason": "Khách đổi ý"})
            self.assertIn("shipping-order/detail", post.call_args_list[1].args[0])
            get.assert_not_called()

    def test_cancel_keeps_actual_carrier_status_when_already_picked(self) -> None:
        config = {"shop_id": "123", "token": "test"}.get
        cancel_resp = Mock(status_code=400)
        cancel_resp.json.return_value = {"code": 400, "data": [{"order_code": "GHN1", "result": False}]}
        detail_resp = Mock(status_code=200)
        detail_resp.json.return_value = {
            "code": 200, "data": {"order_code": "GHN1", "client_order_code": "RT-1", "status": "picked"},
        }
        with patch.object(requests, "post", side_effect=[cancel_resp, detail_resp]):
            self.assertEqual(gateway_detail(config, "RT-1", cancel="GHN1"), ("GHN1", "picked", "picked", None))

    def test_manual_delivery_confirmation(self) -> None:
        case = self.env["refund.case"].new({
            "state": "waiting_return", "return_method": "ghn", "shipping_status": "picked",
        })
        self.assertEqual(case._next_step(), "shipping")
        case.shipping_status = "delivered"
        self.assertEqual(case._next_step(), "receive")
        case.state = "received"
        self.assertEqual(case._next_step(), "inspect")
        case.state = "waiting_return"
        case.return_method = "counter"
        self.assertEqual(case._next_step(), "receive")

    def test_invalid_pickup(self) -> None:
        wizard = self.env["refund.flow"].new({"pickup_phone": "123"})
        with self.assertRaises(UserError):
            wizard._shipping_payload("RT-1")

    def test_mock_flow_issues_and_cancel_modal(self) -> None:
        case = self._waiting_mock_case()
        self.assertEqual((case.shipping_status, case.shipping_ghn_status, case.shipping_fee), ("ready", "ready_to_pick", 20900))
        self.assertTrue(case.shipping_active)

        # pick_fail -> failed -> ready_to_pick -> picked -> damage (issue)
        case.with_user(self.intake).with_context(ghn_issue_code="pick_fail").action_shipping_issue()
        self.assertEqual((case.shipping_status, case.shipping_ghn_status), ("failed", "pick_fail"))
        case.with_user(self.intake).action_shipping_sync()
        self.assertEqual((case.shipping_status, case.shipping_ghn_status), ("ready", "ready_to_pick"))

        # Cancel via modal step cancel_shipping
        action = case.with_user(self.intake).action_shipping_cancel()
        self.assertEqual(action["context"]["default_step"], "cancel_shipping")
        cancel_wiz = self.env["refund.flow"].with_user(self.intake).create({
            "case_id": case.id,
            "step": "cancel_shipping",
            "revision": case.version,
            "cancel_shipping_reason": "customer_change",
            "decision_note": "Khách tự mang ra quầy",
        })
        cancel_wiz.action_apply()
        self.assertEqual((case.state, case.shipping_status, case.shipping_ghn_status), ("verified", "cancelled", "cancel"))
        self.assertFalse(case.shipping_active)
        self.assertIn("Khách tự mang ra quầy", case.shipping_cancel_reason)

        # Book again -> picked -> delivery_fail (issue)
        case2 = self._waiting_mock_case()
        case2.with_user(self.intake).action_shipping_sync()
        self.assertEqual((case2.shipping_status, case2.shipping_ghn_status), ("picked", "picked"))
        case2.with_user(self.intake).with_context(ghn_issue_code="delivery_fail").action_shipping_issue()
        self.assertEqual((case2.shipping_status, case2.shipping_ghn_status), ("issue", "delivery_fail"))

    def test_ghn_settings_permissions_and_live_validation(self) -> None:
        with self.assertRaises(AccessError):
            self.env["refund.ghn.settings"].with_user(self.intake).create({"mode": "mock"})

        # Business admin không được đổi ShopId/Token
        self._set_params(mode="mock", token="super-secret-token", to_address="Địa chỉ cũ")
        defaults = self.env["refund.ghn.settings"].with_user(self.admin).default_get(
            ["has_token", "configured_shop_id", "to_address"]
        )
        self.assertTrue(defaults["has_token"])
        self.assertEqual(defaults["configured_shop_id"], "237954")
        self.assertNotIn("token", defaults)
        self.assertNotIn("new_token", defaults)
        with self.assertRaises(AccessError):
            self.env["refund.ghn.settings"].with_user(self.admin).create({
                "update_credentials": True, "new_token": "hijack-token",
            })

        # Business admin sửa Địa chỉ kho nhận ở sandbox -> dùng token đã lưu trên server để verify
        settings_model = self.env["refund.ghn.settings"].with_user(self.admin)
        wiz = settings_model.create({
            "mode": "sandbox",
            "payment_type_id": "1",
            "to_name": "Kho Test",
            "to_phone": "0987654321",
            "to_province_id": self.hcm.id,
            "to_province_name": self.hcm.name,
            "to_ward_name": "Phường Bến Nghé",
            "to_address": "123 Lê Lợi",
        })
        bad_resp = Mock(status_code=400)
        bad_resp.json.return_value = {"code": 400, "code_message_value": "Sai thông tin đầu vào (super-secret-token)"}
        with patch.object(requests, "post", return_value=bad_resp):
            with self.assertRaises(UserError) as exc:
                wiz.action_save()
        self.assertNotIn("super-secret-token", str(exc.exception))
        params = self.env["ir.config_parameter"].sudo()
        self.assertEqual(params.get_param(f"refund.ghn.{self.env.company.id}.to_address"), "Địa chỉ cũ")

        good_resp = Mock(status_code=200)
        good_resp.json.return_value = {"code": 200, "data": {"total_fee": 20900}}
        wiz.to_ward_name = "Phường Sài Gòn"
        with patch.object(requests, "post", return_value=good_resp) as post:
            res = wiz.action_save()
            code1 = post.call_args.kwargs["json"]["client_order_code"]
            wiz.action_check_ghn()
            code2 = post.call_args.kwargs["json"]["client_order_code"]
        self.assertEqual(res["params"]["type"], "success")
        self.assertNotEqual(code1, code2)
        self.assertEqual(params.get_param(f"refund.ghn.{self.env.company.id}.mode"), "sandbox")
        self.assertEqual(params.get_param(f"refund.ghn.{self.env.company.id}.to_ward_name"), "Phường Sài Gòn")
        self.assertEqual(params.get_param(f"refund.ghn.{self.env.company.id}.to_address"), "123 Lê Lợi")

        # System admin xoay vòng token (write-only, xóa sạch khỏi wizard sau khi lưu)
        sys_admin = new_test_user(
            self.env, "ship_sys_admin",
            "base.group_user,base.group_system,refund_agent.group_refund_admin",
        )
        sys_wiz = self.env["refund.ghn.settings"].with_user(sys_admin).create({
            "mode": "sandbox",
            "update_credentials": True,
            "new_shop_id": "237954",
            "new_token": "rotated-secret-tok",
            "payment_type_id": "1",
            "to_name": "Kho Test",
            "to_phone": "0987654321",
            "to_province_id": self.hcm.id,
            "to_province_name": self.hcm.name,
            "to_ward_name": "Phường Sài Gòn",
            "to_address": "123 Lê Lợi",
        })
        with patch.object(requests, "post", return_value=good_resp):
            sys_wiz.action_save()
        self.assertEqual(params.get_param(f"refund.ghn.{self.env.company.id}.token"), "rotated-secret-tok")
        self.assertFalse(sys_wiz.new_token)
        self.assertFalse(sys_wiz.update_credentials)

    def test_payment_type_by_reason_rule(self) -> None:
        self._set_params(mode="mock", payment_type_id="1")
        for reason, expected_payer in (
            ("damaged", "1"),
            ("wrong_item", "1"),
            ("not_as_described", "1"),
            ("change_of_mind", "2"),
        ):
            with self.subTest(reason=reason):
                order = self.env["sale.order"].create({
                    "partner_id": self.order.partner_id.id,
                    "pricelist_id": self.order.pricelist_id.id,
                    "order_line": [Command.create({
                        "product_id": self.order.order_line.product_id.id,
                        "product_uom_qty": 2, "price_unit": 100000,
                    })],
                })
                order.action_confirm()
                order.picking_ids.move_ids.write({"quantity": 2, "picked": True})
                order.picking_ids.with_context(skip_sms=True, skip_backorder=True).button_validate()
                case = self.env["refund.case"].create({
                    "line_vals": {
                        "sale_line_id": order.order_line.id,
                        "requested_qty": 1,
                        "reason_code": reason,
                    },
                })
                case._mark_order_verified(order, fields.Datetime.now())
                wiz = self.env["refund.flow"].with_user(self.intake).create({
                    "case_id": case.id,
                    "step": "reserve",
                    "revision": case.version,
                    "method": "ghn",
                    "pickup_name": "Khách A",
                    "pickup_phone": "0912345678",
                    "pickup_address": "45 Nguyễn Huệ",
                    "pickup_province_id": self.hcm.id,
                    "pickup_province": self.hcm.name,
                    "pickup_ward": "Phường Bến Thành",
                    "grams": 500, "length": 20, "width": 15, "height": 10,
                    "confirm_pickup": True,
                })
                self.assertEqual(wiz._shipping_payload("RT-PAY")["payment_type_id"], int(expected_payer))
                wiz.action_apply()
                self.assertEqual(case.shipping_payer, expected_payer)

        # Mixed ticket (damaged + change_of_mind) -> shop pays (1)
        mix_order = self.env["sale.order"].create({
            "partner_id": self.order.partner_id.id,
            "pricelist_id": self.order.pricelist_id.id,
            "order_line": [
                Command.create({"product_id": self.order.order_line.product_id.id, "product_uom_qty": 1, "price_unit": 100000}),
                Command.create({"product_id": self.order.order_line.product_id.id, "product_uom_qty": 1, "price_unit": 100000}),
            ],
        })
        mix_order.action_confirm()
        mix_order.picking_ids.move_ids.write({"quantity": 1, "picked": True})
        mix_order.picking_ids.with_context(skip_sms=True, skip_backorder=True).button_validate()
        mixed = self.env["refund.case"].create({
            "line_ids": [
                Command.create({"sale_line_id": mix_order.order_line[0].id, "requested_qty": 1, "reason_code": "damaged"}),
                Command.create({"sale_line_id": mix_order.order_line[1].id, "requested_qty": 1, "reason_code": "change_of_mind"}),
            ],
        })
        mixed_wiz = self.env["refund.flow"].with_user(self.intake).create({
            "case_id": mixed.id, "step": "reserve", "revision": mixed.version, "method": "ghn",
            "pickup_name": "Khách A", "pickup_phone": "0912345678", "pickup_address": "45 Nguyễn Huệ",
            "pickup_province_id": self.hcm.id, "pickup_province": self.hcm.name, "pickup_ward": "Phường Bến Thành",
            "grams": 500, "length": 20, "width": 15, "height": 10,
        })
        self.assertEqual(mixed_wiz._shipping_payload("RT-MIX")["payment_type_id"], 1)

    def test_get_vn_wards_role_guard(self) -> None:
        outsider = new_test_user(self.env, "ship_outsider", "base.group_user")
        with self.assertRaises(AccessError):
            self.env["refund.case"].with_user(outsider).get_vn_wards(self.hcm.id)
        rows = self.env["refund.case"].with_user(self.admin).get_vn_wards(self.hcm.id)
        self.assertIsInstance(rows, list)
        if "gocsetup.vn.ward" in self.env:
            self.assertGreater(len(rows), 0)
