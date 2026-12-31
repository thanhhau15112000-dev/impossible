"""Tests for SePay HMAC-SHA256 webhook, idempotency, reconciliation, and settings secrecy."""

from __future__ import annotations

import hashlib
import hmac
import json
import time
from unittest.mock import patch

from odoo.exceptions import AccessError, UserError
from odoo.tests import HttpCase, tagged

from ..models.sepay import (
    PARAM_ACCOUNT_NAME,
    PARAM_ACCOUNT_NUMBER,
    PARAM_BANK_CODE,
    PARAM_WEBHOOK_SECRET,
    extract_order_code,
)

TEST_SECRET = "whsec_unit_test_only_not_real"
TEST_ACCOUNT = "0000000001"
TEST_BANK = "MBBank"


def _sign_body(raw_body: bytes, secret: str, age_seconds: int = 0) -> tuple[str, str]:
    stamp = str(int(time.time()) - age_seconds)
    digest = hmac.new(
        secret.encode("utf-8"),
        stamp.encode("utf-8") + b"." + raw_body,
        hashlib.sha256,
    ).hexdigest()
    return stamp, f"sha256={digest}"


@tagged("post_install", "-at_install")
class TestSepayWebhook(HttpCase):
    def setUp(self) -> None:
        super().setUp()
        icp = self.env["ir.config_parameter"].sudo()
        icp.set_param(PARAM_BANK_CODE, TEST_BANK)
        icp.set_param(PARAM_ACCOUNT_NUMBER, TEST_ACCOUNT)
        icp.set_param(PARAM_ACCOUNT_NAME, "CONG TY TEST")
        icp.set_param(PARAM_WEBHOOK_SECRET, TEST_SECRET)

        self.partner = self.env["res.partner"].create({
            "name": "Khach SePay Test",
            "email": "sepay.customer@example.org",
        })
        self.product = self.env["product.product"].create({
            "name": "Chuot Test SePay",
            "type": "consu",
            "invoice_policy": "order",
            "list_price": 580000.0,
            "taxes_id": [(5, 0, 0)],
        })

    def _make_order(self, name: str, price: float = 580000.0):
        order = self.env["sale.order"].create({
            "name": name,
            "partner_id": self.partner.id,
            "order_line": [(0, 0, {
                "product_id": self.product.id,
                "product_uom_qty": 1.0,
                "price_unit": price,
                "tax_ids": [(5, 0, 0)],
            })],
        })
        return order

    def _post_webhook(self, overrides: dict | None = None, *, secret: str = TEST_SECRET, age: int = 0):
        payload = {
            "id": 1,
            "accountNumber": TEST_ACCOUNT,
            "transferType": "in",
            "content": "SO990001",
            "code": None,
            "transferAmount": 580000,
        }
        if overrides:
            payload.update(overrides)
        raw_body = json.dumps(payload, indent=2).encode("utf-8")
        stamp, signature = _sign_body(raw_body, secret, age_seconds=age)
        return self.url_open(
            "/payment/sepay/webhook",
            data=raw_body,
            headers={
                "Content-Type": "application/json",
                "X-SePay-Timestamp": stamp,
                "X-SePay-Signature": signature,
            },
        )

    def test_extract_order_code_edge_cases(self) -> None:
        self.assertEqual(extract_order_code("SO1000"), ("SO1000", None))
        self.assertEqual(extract_order_code("MBVCB.123.s00001.CT"), ("S00001", None))
        self.assertEqual(extract_order_code("NGUYEN VAN A SO188 FT26356", "FT26356"), ("SO188", None))
        self.assertEqual(extract_order_code("thanh toan", "SO100"), ("SO100", None))
        self.assertEqual(extract_order_code("SO188 SO188"), ("SO188", None))
        self.assertEqual(extract_order_code("SO188 SO189"), (None, "ambiguous_code"))
        self.assertEqual(extract_order_code("SO-188"), (None, "missing_code"))
        self.assertEqual(extract_order_code("TRANS12345"), (None, "missing_code"))

    def test_signature_validation_schema_and_ignored_transfers(self) -> None:
        # Wrong secret -> 401
        resp = self._post_webhook(secret="wrong_secret")
        self.assertEqual(resp.status_code, 401)
        # Expired timestamp (310s > 300s) -> 401
        resp = self._post_webhook(age=310)
        self.assertEqual(resp.status_code, 401)
        # Invalid schema (transferAmount <= 0, boolean amount, bad id) -> 400
        self.assertEqual(self._post_webhook({"transferAmount": 0}).status_code, 400)
        self.assertEqual(self._post_webhook({"transferAmount": True}).status_code, 400)
        self.assertEqual(self._post_webhook({"id": "0"}).status_code, 400)
        # Outgoing transfer or wrong account -> 200 ignored, no transaction saved
        out_resp = self._post_webhook({"transferType": "out"})
        self.assertEqual(out_resp.status_code, 200)
        self.assertEqual(out_resp.json(), {"success": True})
        other_resp = self._post_webhook({"accountNumber": "other"})
        self.assertEqual(other_resp.status_code, 200)
        self.assertEqual(other_resp.json(), {"success": True})
        tx_count = self.env["gocsetup.sepay.transaction"].search_count([("sepay_id", "=", "1")])
        self.assertEqual(tx_count, 0)

    def test_reconciliation_review_idempotency_and_bank_memo_parsing(self) -> None:
        order_main = self._make_order("SO990001", 580000.0)
        order_a = self._make_order("SO9909001", 580000.0)
        order_b = self._make_order("SO9909002", 580000.0)
        order_c = self._make_order("SO9909100", 580000.0)

        # Underpay, overpay, missing code -> review
        for overrides in (
            {"id": 2, "content": "SO990001", "transferAmount": 579999},
            {"id": 3, "content": "SO990001", "transferAmount": 580001},
            {"id": 4, "content": "unknown", "transferAmount": 580000},
        ):
            resp = self._post_webhook(overrides)
            self.assertEqual(resp.status_code, 200)
            self.assertEqual(resp.json(), {"success": True})
        # Duplicate sepay_id=4 stays single row
        self.assertEqual(self._post_webhook({"id": 4, "content": "SO990001"}).status_code, 200)
        self.assertEqual(order_main.state, "draft")

        # Exact match confirms, invoices, posts, pays, reconciles to paid
        self.assertEqual(self._post_webhook({"id": 1, "content": "SO990001"}).status_code, 200)
        order_main.invalidate_recordset()
        self.assertEqual(order_main.state, "sale")
        inv_main = order_main.invoice_ids.filtered(lambda m: m.move_type == "out_invoice")
        self.assertEqual(len(inv_main), 1)
        self.assertEqual(inv_main.state, "posted")
        self.assertEqual(inv_main.payment_state, "paid")

        # Duplicate sepay_id=1 is idempotent (no second payment or transaction)
        self.assertEqual(self._post_webhook({"id": 1, "content": "SO990001"}).status_code, 200)
        # New sepay_id=5 on already-paid order -> review (already_paid)
        self.assertEqual(self._post_webhook({"id": 5, "content": "SO990001"}).status_code, 200)
        tx5 = self.env["gocsetup.sepay.transaction"].search([("sepay_id", "=", "5")])
        self.assertEqual(tx5.status, "review")
        self.assertEqual(tx5.review_reason, "already_paid")

        # Longer code (1000 vs 100), two codes, mismatch, hyphenated code -> review
        for overrides in (
            {"id": 20, "content": "SO99091000"},
            {"id": 21, "content": "SO9909001 SO9909002"},
            {"id": 22, "content": "MBVCB.1 SO9909001 chuyen tien", "transferAmount": 579000},
            {"id": 23, "content": "SO-9909-001"},
        ):
            self.assertEqual(self._post_webhook(overrides).status_code, 200)
            tx = self.env["gocsetup.sepay.transaction"].search([("sepay_id", "=", str(overrides["id"]))])
            self.assertEqual(tx.status, "review")

        self.assertEqual(order_a.state, "draft")
        self.assertEqual(order_b.state, "draft")
        self.assertEqual(order_c.state, "draft")

        # Bank wraps code in lowercase/text -> matched
        self.assertEqual(self._post_webhook({"id": 24, "content": "MBVCB.123.so9909001.CT tu 0123"}).status_code, 200)
        self.assertEqual(self._post_webhook({"id": 25, "content": "NGUYEN VAN A SO9909002 FT26356", "code": "FT26356"}).status_code, 200)
        self.assertEqual(self._post_webhook({"id": 26, "content": "thanh toan", "code": "SO9909100"}).status_code, 200)

        for order in (order_a, order_b, order_c):
            order.invalidate_recordset()
            self.assertEqual(order.state, "sale")
            self.assertTrue(order._gocsetup_sepay_payment_status()["paid"])

        # Second transfer on paid order_a -> review
        self.assertEqual(self._post_webhook({"id": 27, "content": "lan hai SO9909001"}).status_code, 200)
        tx27 = self.env["gocsetup.sepay.transaction"].search([("sepay_id", "=", "27")])
        self.assertEqual(tx27.status, "review")
        self.assertEqual(tx27.review_reason, "already_paid")

        # Check append-only protection on transaction log
        with self.assertRaises(UserError):
            tx27.unlink()
        with self.assertRaises(UserError):
            tx27.write({"status": "matched"})

    def test_unexpected_error_returns_503_and_rolls_back(self) -> None:
        order = self._make_order("SO990888", 580000.0)
        with patch.object(type(order), "action_confirm", side_effect=RuntimeError("boom")):
            resp = self._post_webhook({"id": 999, "content": "SO990888"})
        self.assertEqual(resp.status_code, 503)
        self.assertEqual(
            self.env["gocsetup.sepay.transaction"].search_count([("sepay_id", "=", "999")]),
            0,
        )
        order.invalidate_recordset()
        self.assertEqual(order.state, "draft")

    def test_settings_never_leaks_secret_and_blocks_non_admin(self) -> None:
        defaults = self.env["gocsetup.sepay.settings"].default_get([
            "bank_code",
            "account_number",
            "account_name",
            "secret_status",
            "update_secret",
            "new_webhook_secret",
            "is_ready",
        ])
        self.assertEqual(defaults["bank_code"], TEST_BANK)
        self.assertEqual(defaults["account_number"], TEST_ACCOUNT)
        self.assertEqual(defaults["secret_status"], "Đã cấu hình (ẩn)")
        self.assertFalse(defaults["update_secret"])
        self.assertFalse(defaults["new_webhook_secret"])
        self.assertTrue(defaults["is_ready"])
        self.assertNotIn(TEST_SECRET, json.dumps(defaults, ensure_ascii=False))

        normal_user = self.env["res.users"].create({
            "name": "Regular User SePay",
            "login": "regular_sepay_test",
            "email": "regular.sepay@example.org",
            "group_ids": [(6, 0, [self.env.ref("base.group_user").id])],
        })
        with self.assertRaises(AccessError):
            self.env["gocsetup.sepay.settings"].with_user(normal_user).default_get(["bank_code"])

    def test_portal_status_endpoint_requires_access(self) -> None:
        order = self._make_order("SO990777", 580000.0)
        order._portal_ensure_token()
        # No token and unauthenticated -> 403
        self.assertEqual(self.url_open(f"/my/orders/{order.id}/sepay-status").status_code, 403)
        # Wrong token -> 403
        self.assertEqual(
            self.url_open(f"/my/orders/{order.id}/sepay-status?access_token=bad-token").status_code,
            403,
        )
        # Valid token -> 200 unpaid, then after webhook -> 200 paid
        ok_resp = self.url_open(
            f"/my/orders/{order.id}/sepay-status?access_token={order.access_token}"
        )
        self.assertEqual(ok_resp.status_code, 200)
        self.assertFalse(ok_resp.json()["paid"])

        self.assertEqual(self._post_webhook({"id": 777, "content": "SO990777"}).status_code, 200)
        paid_resp = self.url_open(
            f"/my/orders/{order.id}/sepay-status?access_token={order.access_token}"
        )
        self.assertEqual(paid_resp.status_code, 200)
        self.assertTrue(paid_resp.json()["paid"])
