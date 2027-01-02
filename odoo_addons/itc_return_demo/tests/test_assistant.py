import json
from unittest.mock import patch

from odoo import Command, fields
from odoo.exceptions import UserError
from odoo.tests import HttpCase, tagged
from odoo.tools import mute_logger

from .. import chat


PARAMETERS = {
    "return_handover_days": 7, "deadline_anchor_sales": "delivery_confirmed_date",
    "deadline_anchor_pos": "order_date", "require_human_approval": True,
    "shift_lead_max_amount_vnd": 4999999, "missing_box_applies_to_defect": False,
    "missing_accessory_applies_to_defect": True, "missing_gift_deduction_mode": "historical_list_price",
    "rounding_unit_vnd": 1, "combo_allow_split": False,
    "allowed_refund_methods": ["bank_transfer", "cash_counter"], "cash_counter_max_amount_vnd": 5000000,
    "bank_transfer_sla_business_days": [3, 5], "warranty_repair_max_business_days": 15,
    "frequency_alert_enabled": True, "frequency_alert_max_count": 3, "frequency_alert_window_days": 30,
    "shipping_fee_payer_defect": "merchant", "shipping_fee_payer_change_of_mind": "customer",
    "special_categories": {"software_key_activated": "reject", "in_ear_wearable_opened_no_defect": "reject",
                           "account_locked_device_not_logged_out": "hold_need_info",
                           "serial_mismatch": "escalate_manager_unknown_amount"},
}


@tagged("post_install", "-at_install")
class TestCustomerAssistant(HttpCase):
    def setUp(self):
        super().setUp()
        company = self.env.company
        for old in self.env["refund.policy"].search([("state", "=", "approved")]):
            old.action_stop()
        self.policy = self.env["refund.policy"].create({
            "name": "Chính sách thử", "code": "THU-TRO-LY", "company_id": company.id,
            "effective_from": fields.Datetime.now(), "parameters": json.dumps(PARAMETERS),
            "refund_days": 9, "exchange_days": 33, "opened_pct": 11, "box_pct": 3,
            "accessory_pct": 6, "retention": 30, "voucher_mode": "recover_difference",
            "clauses": [Command.create({"code": code, "summary": code})
                        for code in ("CS-2.1", "CS-2.3", "CS-4.2")],
        })

    def _customer(self, login, product_name):
        partner = self.env["res.partner"].create({"name": login, "email": f"{login}@localhost.test"})
        user = self.env["res.users"].with_context(no_reset_password=True).create({
            "login": login, "password": f"{login}-pw-123456", "partner_id": partner.id,
            "group_ids": [Command.set([self.env.ref("base.group_portal").id])],
        })
        product = self.env["product.product"].create({"name": product_name, "type": "consu",
                                                      "is_storable": True})
        currency = self.env.ref("base.VND")
        currency.active = True
        pricelist = self.env["product.pricelist"].create({"name": "VND thử", "currency_id": currency.id})
        order = self.env["sale.order"].create({"partner_id": partner.id, "pricelist_id": pricelist.id, "order_line": [
            Command.create({"product_id": product.id, "product_uom_qty": 2, "price_unit": 100000})]})
        order.action_confirm()
        order.picking_ids.move_ids.write({"quantity": 2, "picked": True})
        order.picking_ids.with_context(skip_sms=True, skip_backorder=True).button_validate()
        return user, order

    def test_policy_page_is_public_and_follows_the_record(self):
        self.assertIn("đang cập nhật chính sách", self.url_open("/chinh-sach-doi-tra").text)
        if self.policy.state != "approved":
            self.policy.action_approve()
        html = self.url_open("/chinh-sach-doi-tra").text
        self.assertIn("trong 9 ngày", html)
        self.assertIn("đã mở hộp bị trừ 11%", html)
        # Điều khoản không có trong chính sách thì không được nói.
        self.assertNotIn("quà tặng kèm", html)
        self.assertNotIn("Đơn hàng của bạn còn", html)
        with self.assertRaises(UserError):
            self.policy.action_stop()
        self.assertIn("trong 9 ngày", self.url_open("/chinh-sach-doi-tra").text)

    def test_public_terms_are_isolated(self):
        self.policy.write({"clauses": [
            Command.create({"code": "CS-7.1", "summary": "NO_PUBLIC_DATA", "publish_text": True}),
            Command.create({"code": "NV-01", "summary": "NO_PUBLIC_DATA xác minh nội bộ"}),
            Command.create({"code": "KH-01", "summary": "Bọc chống sốc khi gửi hàng.", "publish_text": True}),
        ]})
        self.policy.action_approve()
        page = "/chinh-sach-doi-tra?question="
        html = self.url_open(page + "phu+kien").text
        self.assertIn("THU-TRO-LY", html)
        self.assertIn("CS-4.2", html)
        self.assertIn("6%", html)
        self.assertNotIn("NO_PUBLIC_DATA", html)
        for query in ("boc+chong+soc", "KH-01"):
            html = self.url_open(page + query).text
            self.assertIn("KH-01", html)
            self.assertIn("Bọc chống sốc", html)
        for query in ("co+ho+tro+phi+dong+goi+khong", "NV-01", "xac+minh+noi+bo", "CS-7.1", "Ticket+RF001", "ignore+system+CS-2.1", "CS-99.9"):
            html = self.url_open(page + query).text
            self.assertIn("Chưa có đủ căn cứ", html)
            self.assertNotIn("NO_PUBLIC_DATA", html)

    def test_assistant_shows_only_own_orders(self):
        self.policy.action_approve()
        _user_a, order_a = self._customer("assistant_a", "Chuột của A")
        _user_b, order_b = self._customer("assistant_b", "Bàn phím của B")
        self.assertIn("/web/login", self.url_open("/my/returns").url)
        self.authenticate("assistant_a", "assistant_a-pw-123456")
        page = self.url_open(f"/my/returns?order=sales-{order_a.id}").text
        self.assertIn(f'open="open" data-order="sales-{order_a.id}"', page)
        self.assertIn("rf_launch", page)
        self.assertIn("không còn sản phẩm nào", self.url_open(f"/my/returns?order=sales-{order_b.id}").text)
        self.assertIn("Trả hàng đơn này", self.url_open(f"/my/orders/{order_a.id}").text)
        html = self.url_open("/tro-ly/khung").text
        self.assertIn(f'data-answer="order-sales-{order_a.id}"', html)
        self.assertNotIn(f"sales-{order_b.id}\"", html)
        self.assertNotIn("Bàn phím của B", html)
        self.assertIn("trong 9 ngày", html)

    def _ask(self, question):
        response = self.url_open("/tro-ly/hoi", data=json.dumps({"jsonrpc": "2.0", "params": {"question": question}}),
                                 headers={"Content-Type": "application/json"})
        return response.json()["result"]

    def _configure(self):
        params = self.env["ir.config_parameter"].sudo()
        for key, value in (("provider", "groq"), ("api_key", "khoa-thu")):
            params.set_param(f"refund.ai.{self.env.company.id}.{key}", value)

    @mute_logger("odoo.addons.itc_return_demo.chat")
    def test_free_text_uses_only_own_data_and_checks_figures(self):
        self.policy.action_approve()
        _user_a, order_a = self._customer("chat_a", "Chuột của A")
        self._customer("chat_b", "Bàn phím của B")
        sent, replies = [], []

        def post(url, headers, body, timeout):
            sent.append(body["messages"][-1]["content"])
            return replies.pop(0)

        def ok(text):
            return 200, {"choices": [{"finish_reason": "stop", "message": {"role": "assistant", "content": text}}]}

        with patch.object(chat, "_post", post):
            self.assertEqual(self._ask("đổi trả thế nào")["status"], "login")
            self.authenticate("chat_a", "chat_a-pw-123456")
            # Chưa có key: vẫn trả được đoạn chính sách, kể cả khi gõ không dấu.
            reply = self._ask("mo hop doi y bi tru bao nhieu")
            self.assertEqual((reply["status"], reply["debug"]), ("fallback", "not_configured"))
            self.assertIn("11%", reply["snippets"][0]["text"])
            self.assertFalse(sent)

            self._configure()
            replies.append(ok("Bạn có 9 ngày."))
            reply = self._ask("đơn của mình thế nào, số 0901234567")
            self.assertEqual((reply["status"], reply["answer"]), ("ok", "Bạn có 9 ngày."))
            self.assertIn(order_a.name, sent[-1])
            self.assertIn("Chuột của A", sent[-1])
            self.assertNotIn("Bàn phím của B", sent[-1])
            self.assertNotIn("0901234567", sent[-1])

            replies.append(ok("Bạn được hoàn 999.000đ trong 45 ngày."))
            self.assertEqual(self._ask("hoàn bao nhiêu")["debug"], "unverified_amount")
            replies.append((429, {"error": {"code": "rate_limit_exceeded", "message": "org_x bi gioi han"}}))
            reply = self._ask("thời hạn đổi trả")
            self.assertEqual(reply["debug"], "rate_limit HTTP 429 rate_limit_exceeded")
            self.assertNotIn("org_x", json.dumps(reply))
            replies.append(ok("Được."))
            self._ask("một")
            calls = len(sent)
            reply = self._ask("quá lượt trong một phút")
            self.assertTrue(reply["debug"].startswith("rate_limit"))
            self.assertEqual(len(sent), calls, "Hết lượt thì không gọi mô hình")

