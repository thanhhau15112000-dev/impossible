"""HTTP endpoints for SePay VietQR webhook verification and portal status polling."""

from __future__ import annotations

import hashlib
import hmac
import json
import re
import time
from typing import Any

from odoo.addons.portal.controllers.portal import CustomerPortal
from odoo.exceptions import AccessError, MissingError
from odoo.http import Controller, Response, request, route

from ..models.sepay import get_sepay_config, process_sepay_incoming_transfer

TIMESTAMP_RE = re.compile(r"^\d{10}$")
SIGNATURE_RE = re.compile(r"^sha256=[a-f0-9]{64}$", re.IGNORECASE)
POSITIVE_INT_STR_RE = re.compile(r"^[1-9]\d*$")
MAX_TIMESTAMP_DRIFT_SECONDS = 300


def _json_response(payload: dict[str, Any], status: int = 200, no_store: bool = False) -> Response:
    headers = [("Content-Type", "application/json")]
    if no_store:
        headers.append(("Cache-Control", "no-store"))
    return Response(json.dumps(payload), status=status, headers=headers)


def verify_sepay_signature(raw_body: bytes, stamp: str, signature: str, secret: str, now: float | None = None) -> bool:
    """Verify SePay HMAC-SHA256 signature and timestamp freshness window."""
    if not secret or not isinstance(raw_body, (bytes, bytearray)):
        return False
    if not TIMESTAMP_RE.match(stamp or "") or not SIGNATURE_RE.match(signature or ""):
        return False
    current_ts = int(time.time() if now is None else now)
    if abs(current_ts - int(stamp)) > MAX_TIMESTAMP_DRIFT_SECONDS:
        return False
    message = stamp.encode("utf-8") + b"." + bytes(raw_body)
    digest = hmac.new(secret.encode("utf-8"), message, hashlib.sha256).digest()
    provided = bytes.fromhex(signature[7:])
    return hmac.compare_digest(digest, provided)


def parse_sepay_payload(raw_body: bytes) -> dict[str, Any] | None:
    """Validate incoming SePay webhook JSON payload matching the strict schema."""
    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return None
    if not isinstance(payload, dict):
        return None

    tx_id = payload.get("id")
    if isinstance(tx_id, bool):
        return None
    if isinstance(tx_id, int):
        if tx_id <= 0:
            return None
    elif isinstance(tx_id, str):
        if not POSITIVE_INT_STR_RE.match(tx_id):
            return None
    else:
        return None

    account_number = payload.get("accountNumber")
    if not isinstance(account_number, str) or not account_number:
        return None

    transfer_type = payload.get("transferType")
    if transfer_type not in ("in", "out"):
        return None

    transfer_amount = payload.get("transferAmount")
    if isinstance(transfer_amount, bool) or not isinstance(transfer_amount, int) or transfer_amount <= 0:
        return None

    content = payload.get("content")
    if not isinstance(content, str):
        return None

    code = payload.get("code")
    if code is not None and not isinstance(code, str):
        return None

    return payload


class GocSetUpSepayController(Controller):
    @route(
        "/payment/sepay/webhook",
        type="http",
        auth="public",
        methods=["POST"],
        csrf=False,
        save_session=False,
    )
    def sepay_webhook(self, **kwargs):
        cfg = get_sepay_config(request.env)
        raw_body = request.httprequest.get_data(cache=True, as_text=False)
        stamp = (request.httprequest.headers.get("X-SePay-Timestamp") or "").strip()
        signature = (request.httprequest.headers.get("X-SePay-Signature") or "").strip()

        if not verify_sepay_signature(raw_body, stamp, signature, cfg["webhook_secret"]):
            return Response("Unauthorized", status=401)

        tx_data = parse_sepay_payload(raw_body)
        if tx_data is None:
            return Response("Bad Request", status=400)

        configured_account = cfg["account_number"]
        if not configured_account:
            return Response("Service Unavailable", status=503)

        if tx_data["transferType"] != "in" or tx_data["accountNumber"] != configured_account:
            return _json_response({"success": True})

        result = process_sepay_incoming_transfer(
            request.env,
            tx_data,
            configured_account=configured_account,
            journal_id=cfg["journal_id"],
        )
        http_status = result.pop("_http_status", 200)
        if http_status != 200:
            return Response("Service Unavailable", status=http_status)
        return _json_response({"success": True})

    @route(
        "/my/orders/<int:order_id>/sepay-status",
        type="http",
        auth="public",
        methods=["GET"],
        website=True,
    )
    def sepay_order_status(self, order_id: int, access_token: str | None = None, **kwargs):
        portal_helper = CustomerPortal()
        order_sudo = None
        try:
            order_sudo = portal_helper._document_check_access(
                "sale.order", order_id, access_token=access_token
            )
        except (AccessError, MissingError):
            if request.session.get("sale_last_order_id") == order_id:
                candidate = request.env["sale.order"].sudo().browse(order_id).exists()
                if candidate:
                    order_sudo = candidate
        if not order_sudo:
            return _json_response({"error": "forbidden"}, status=403, no_store=True)

        status = order_sudo._gocsetup_sepay_payment_status()
        return _json_response(
            {
                "paid": bool(status["paid"]),
                "payment_state": status["payment_state"],
                "order_state": status["order_state"],
            },
            status=200,
            no_store=True,
        )
