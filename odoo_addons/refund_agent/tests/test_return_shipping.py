from unittest.mock import Mock, patch

from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged

from ..wizard.return_shipping import gateway, requests


@tagged("post_install", "-at_install")
class TestReturnShipping(TransactionCase):
    def test_lookup_after_timeout(self) -> None:
        config = {"shop_id": "123", "token": "test"}.get
        response = Mock(status_code=200)
        response.json.return_value = {
            "code": 200, "data": {"order_code": "TEST01", "status": "transporting",
                                  "client_order_code": "RT-1"},
        }
        with patch.object(requests, "post", side_effect=requests.Timeout) as post, \
                patch.object(requests, "get", return_value=response) as get:
            self.assertEqual(gateway(config, "RT-1", {"client_order_code": "RT-1"}), (False, "unknown"))
            self.assertEqual(gateway(config, "RT-1"), ("TEST01", "transit"))
            post.assert_called_once()
            self.assertEqual(get.call_args.kwargs["params"], {"client_order_code": "RT-1"})
            self.assertEqual(gateway(config, "RT-2"), (False, "unknown"))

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

    def test_cancel_checks_actual_carrier_status(self) -> None:
        config = {"shop_id": "123", "token": "test"}.get
        response = Mock(status_code=200)
        response.json.return_value = {"code": 200, "data": {"order_code": "GHN1", "status": "picked"}}
        with patch.object(requests, "post") as post, patch.object(requests, "get", return_value=response):
            self.assertEqual(gateway(config, "RT-1", cancel="GHN1"), ("GHN1", "picked"))
            self.assertEqual(post.call_args.kwargs["json"], {"order_codes": ["GHN1"]})
