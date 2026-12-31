"""SePay VietQR configuration, immutable transaction log, and order reconciliation."""

from __future__ import annotations

import logging
import re
from typing import Any
from urllib.parse import quote

from psycopg2 import IntegrityError

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError

_logger = logging.getLogger(__name__)

PARAM_PREFIX = "gocsetup.sepay."
PARAM_BANK_CODE = f"{PARAM_PREFIX}bank_code"
PARAM_ACCOUNT_NUMBER = f"{PARAM_PREFIX}account_number"
PARAM_ACCOUNT_NAME = f"{PARAM_PREFIX}account_name"
PARAM_WEBHOOK_SECRET = f"{PARAM_PREFIX}webhook_secret"
PARAM_JOURNAL_ID = f"{PARAM_PREFIX}journal_id"

# Avoid matching trailing S inside ordinary words like "TRANS12345".
# Full digit run is captured so SO1000 never matches SO100.
ORDER_CODE_RE = re.compile(r"(?<![A-Z])(?:SO|S)\d+")

STATUS_SELECTION = [
    ("matched", "Đã khớp"),
    ("review", "Chờ rà soát"),
    ("ignored", "Bỏ qua"),
]


def extract_order_code(content: str, sepay_code: str | None = None) -> tuple[str | None, str | None]:
    """Extract a single unambiguous order code from bank memo content or SePay `code`.

    Returns (order_code, error_reason). If two distinct codes appear in the same
    text, returns (None, "ambiguous_code") so the transfer waits for manual review.
    """
    for text in (content or "", sepay_code or ""):
        matches = ORDER_CODE_RE.findall(text.upper())
        if matches:
            unique = list(dict.fromkeys(matches))
            if len(unique) == 1:
                return unique[0], None
            return None, "ambiguous_code"
    return None, "missing_code"


def get_sepay_config(env: api.Environment) -> dict[str, Any]:
    """Read SePay runtime configuration from ir.config_parameter."""
    icp = env["ir.config_parameter"].sudo()
    journal_raw = (icp.get_param(PARAM_JOURNAL_ID) or "").strip()
    journal_id = int(journal_raw) if journal_raw.isdigit() else 0
    return {
        "bank_code": (icp.get_param(PARAM_BANK_CODE) or "").strip(),
        "account_number": (icp.get_param(PARAM_ACCOUNT_NUMBER) or "").strip(),
        "account_name": (icp.get_param(PARAM_ACCOUNT_NAME) or "").strip(),
        "webhook_secret": (icp.get_param(PARAM_WEBHOOK_SECRET) or "").strip(),
        "journal_id": journal_id,
    }


def is_sepay_duplicate_error(env: api.Environment, exc: IntegrityError, sepay_id: str) -> bool:
    """Return True when IntegrityError represents a duplicate sepay_id."""
    if getattr(exc, "pgcode", None) != "23505":
        return False
    diag = getattr(exc, "diag", None)
    constraint = (getattr(diag, "constraint_name", None) or "").lower()
    if "sepay_id" in constraint or "sepay_id" in str(exc).lower():
        return True
    return bool(env["gocsetup.sepay.transaction"].sudo().search_count([("sepay_id", "=", sepay_id)]))


class SepayTransaction(models.Model):
    _name = "gocsetup.sepay.transaction"
    _description = "Giao dịch webhook SePay"
    _order = "received_at desc, id desc"
    _rec_name = "sepay_id"

    _sepay_id_unique = models.Constraint(
        "unique(sepay_id)",
        "Mã giao dịch SePay đã được ghi nhận.",
    )

    sepay_id = fields.Char(string="Mã SePay", required=True, index=True, readonly=True)
    company_id = fields.Many2one(
        "res.company",
        string="Công ty",
        required=True,
        default=lambda self: self.env.company,
        readonly=True,
    )
    account_number = fields.Char(string="Số tài khoản nhận", readonly=True)
    gateway = fields.Char(string="Ngân hàng", readonly=True)
    reference_code = fields.Char(string="Mã tham chiếu NH", readonly=True)
    description = fields.Char(string="Nội dung chuyển khoản", readonly=True)
    currency_id = fields.Many2one(
        "res.currency",
        string="Tiền tệ",
        required=True,
        default=lambda self: self.env.company.currency_id,
        readonly=True,
    )
    amount = fields.Monetary(
        string="Số tiền nhận",
        currency_field="currency_id",
        readonly=True,
    )
    order_id = fields.Many2one("sale.order", string="Đơn hàng", readonly=True, ondelete="restrict")
    invoice_id = fields.Many2one("account.move", string="Hóa đơn", readonly=True, ondelete="restrict")
    payment_id = fields.Many2one("account.payment", string="Phiếu thu", readonly=True, ondelete="restrict")
    status = fields.Selection(
        STATUS_SELECTION,
        string="Trạng thái",
        required=True,
        default="review",
        index=True,
        readonly=True,
    )
    review_reason = fields.Char(string="Lý do rà soát", readonly=True)
    received_at = fields.Datetime(
        string="Thời điểm nhận",
        required=True,
        default=fields.Datetime.now,
        readonly=True,
    )

    def write(self, vals: dict[str, Any]) -> bool:
        if not (self.env.su and self.env.context.get("_gocsetup_sepay_internal")):
            raise UserError(_("Nhật ký giao dịch SePay chỉ đọc, không thể chỉnh sửa."))
        return super().write(vals)

    def unlink(self) -> bool:
        raise UserError(_("Nhật ký giao dịch SePay không thể bị xóa."))


class SepaySettings(models.TransientModel):
    _name = "gocsetup.sepay.settings"
    _description = "Cấu hình SePay (Test Mode)"

    bank_code = fields.Char(
        string="Mã ngân hàng (VietQR)",
        help="Ví dụ: MBBank, VCB, TCB, ACB, BIDV, VTB...",
    )
    account_number = fields.Char(
        string="Số tài khoản nhận",
        help="Số tài khoản ngân hàng (hoặc VA Test Mode) nhận tiền qua SePay.",
    )
    account_name = fields.Char(
        string="Tên chủ tài khoản",
        help="Tên hiển thị dưới mã VietQR cho khách kiểm tra.",
    )
    journal_id = fields.Many2one(
        "account.journal",
        string="Sổ nhật ký ngân hàng",
        domain="[('type', '=', 'bank')]",
        help="Sổ ghi nhận phiếu thu tự động. Để trống để dùng sổ ngân hàng đầu tiên của công ty.",
    )
    secret_status = fields.Char(string="Trạng thái Webhook Secret", readonly=True)
    update_secret = fields.Boolean(
        string="Cập nhật Webhook Secret",
        groups="base.group_system",
        default=False,
    )
    new_webhook_secret = fields.Char(
        string="Webhook Secret mới",
        groups="base.group_system",
        help="Chỉ ghi, không trả lại trình duyệt sau khi lưu.",
    )
    webhook_url_hint = fields.Char(string="Webhook URL", readonly=True)
    is_ready = fields.Boolean(string="Sẵn sàng nhận webhook", readonly=True)

    @api.model
    def _check_admin(self) -> None:
        if not self.env.user.has_group("base.group_system"):
            raise AccessError(_("Chỉ quản trị hệ thống mới được truy cập cấu hình SePay."))

    @api.model
    def default_get(self, fields_list: list[str]) -> dict[str, Any]:
        self._check_admin()
        res = super().default_get(fields_list)
        cfg = get_sepay_config(self.env)
        base_url = (self.env["ir.config_parameter"].sudo().get_param("web.base.url") or "").rstrip("/")
        secret_set = bool(cfg["webhook_secret"])
        res.update({
            "bank_code": cfg["bank_code"] or False,
            "account_number": cfg["account_number"] or False,
            "account_name": cfg["account_name"] or False,
            "journal_id": cfg["journal_id"] or False,
            "secret_status": "Đã cấu hình (ẩn)" if secret_set else "Chưa cấu hình",
            "update_secret": False,
            "new_webhook_secret": False,
            "webhook_url_hint": f"{base_url}/payment/sepay/webhook" if base_url else "/payment/sepay/webhook",
            "is_ready": bool(cfg["bank_code"] and cfg["account_number"] and secret_set),
        })
        return res

    def action_save(self) -> dict[str, Any]:
        self.ensure_one()
        self._check_admin()

        bank_code = (self.bank_code or "").strip()
        account_number = (self.account_number or "").strip()
        account_name = (self.account_name or "").strip()
        icp = self.env["ir.config_parameter"].sudo()

        icp.set_param(PARAM_BANK_CODE, bank_code)
        icp.set_param(PARAM_ACCOUNT_NUMBER, account_number)
        icp.set_param(PARAM_ACCOUNT_NAME, account_name)
        icp.set_param(PARAM_JOURNAL_ID, str(self.journal_id.id) if self.journal_id else "")

        if self.update_secret:
            new_secret = (self.new_webhook_secret or "").strip()
            if not new_secret:
                raise UserError(_("Vui lòng nhập Webhook Secret mới khi bật cập nhật."))
            icp.set_param(PARAM_WEBHOOK_SECRET, new_secret)

        # Clear write-only input before returning view.
        self.write({"update_secret": False, "new_webhook_secret": False})
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("Đã lưu cấu hình SePay"),
                "message": _("Thông tin tài khoản và webhook đã được cập nhật."),
                "type": "success",
                "sticky": False,
                "next": {"type": "ir.actions.act_window_close"},
            },
        }


class SaleOrderSepay(models.Model):
    _inherit = "sale.order"

    def _gocsetup_sepay_payment_status(self) -> dict[str, Any]:
        """Return normalized payment status for portal polling and QR visibility."""
        self.ensure_one()
        posted_invoices = self.invoice_ids.filtered(
            lambda m: m.move_type == "out_invoice" and m.state == "posted"
        )
        if posted_invoices:
            states = set(posted_invoices.mapped("payment_state"))
            paid_states = {"paid", "in_payment"}
            if states and states <= paid_states and all(
                inv.currency_id.is_zero(inv.amount_residual) for inv in posted_invoices
            ):
                payment_state = "paid" if "paid" in states else "in_payment"
                return {
                    "paid": True,
                    "payment_state": payment_state,
                    "order_state": self.state,
                    "amount_due": 0.0,
                }
            unpaid = posted_invoices.filtered(
                lambda inv: inv.payment_state not in paid_states
                and not inv.currency_id.is_zero(inv.amount_residual)
            )
            amount_due = sum(unpaid.mapped("amount_residual")) if unpaid else 0.0
            payment_state = "partial" if (states & paid_states or "partial" in states) else "not_paid"
            return {
                "paid": False,
                "payment_state": payment_state,
                "order_state": self.state,
                "amount_due": float(amount_due),
            }

        return {
            "paid": False,
            "payment_state": "not_paid",
            "order_state": self.state,
            "amount_due": float(self.amount_total),
        }

    def _gocsetup_get_sepay_qr_data(self) -> dict[str, Any] | None:
        """Build VietQR card payload for unpaid orders when SePay bank info is configured."""
        self.ensure_one()
        if self.state not in ("draft", "sent", "sale"):
            return None
        cfg = get_sepay_config(self.env)
        if not (cfg["bank_code"] and cfg["account_number"]):
            return None
        status = self._gocsetup_sepay_payment_status()
        if status["paid"]:
            return None
        amount_int = int(round(status["amount_due"]))
        if amount_int <= 0:
            return None
        acc = quote(cfg["account_number"], safe="")
        bank = quote(cfg["bank_code"], safe="")
        des = quote(self.name or "", safe="")
        qr_url = f"https://qr.sepay.vn/img?acc={acc}&bank={bank}&amount={amount_int}&des={des}"
        token = self.access_token or ""
        status_url = f"/my/orders/{self.id}/sepay-status"
        if token:
            status_url = f"{status_url}?access_token={quote(token, safe='')}"
        return {
            "bank_code": cfg["bank_code"],
            "account_number": cfg["account_number"],
            "account_name": cfg["account_name"],
            "amount_int": amount_int,
            "amount_formatted": f"{amount_int:,}".replace(",", ".") + "đ",
            "transfer_content": self.name,
            "qr_url": qr_url,
            "status_url": status_url,
            "order_id": self.id,
        }


def _select_bank_journal(env: api.Environment, company: models.Model, journal_id: int) -> models.Model:
    Journal = env["account.journal"].sudo()
    if journal_id:
        journal = Journal.browse(journal_id).exists()
        if journal and journal.type == "bank" and journal.company_id == company:
            return journal
    return Journal.search([("type", "=", "bank"), ("company_id", "=", company.id)], limit=1)


def _amounts_match(currency: models.Model, expected: float, received_int: int) -> bool:
    if currency.compare_amounts(expected, float(received_int)) == 0:
        return True
    return False


def process_sepay_incoming_transfer(
    env: api.Environment,
    tx_data: dict[str, Any],
    configured_account: str,
    journal_id: int = 0,
) -> dict[str, Any]:
    """Atomically record and reconcile a verified incoming SePay transfer.

    Guarantees:
    - Idempotent on `sepay_id` via PostgreSQL UNIQUE constraint inside savepoint.
    - Serializes concurrent transfers against the same `sale.order` with `FOR UPDATE`.
    - Creates review record (never auto-pays) on missing/ambiguous code, unknown order,
      cancelled order, amount mismatch, multiple unpaid invoices, or already-paid order.
    - Rolls back all changes inside the savepoint if any unexpected DB error occurs.
    """
    sepay_id = str(tx_data["id"])
    description = (tx_data.get("content") or "").strip()
    sepay_code = tx_data.get("code")
    amount_int = int(tx_data["transferAmount"])
    gateway = (tx_data.get("gateway") or "").strip() or False
    reference_code = (tx_data.get("referenceCode") or "").strip() or False

    order_code, code_error = extract_order_code(description, sepay_code)

    Tx = env["gocsetup.sepay.transaction"].sudo()
    Order = env["sale.order"].sudo()

    try:
        with env.cr.savepoint():
            tx = Tx.create({
                "sepay_id": sepay_id,
                "account_number": configured_account,
                "gateway": gateway,
                "reference_code": reference_code,
                "description": description,
                "amount": float(amount_int),
                "status": "review",
                "review_reason": code_error or False,
            })

            def hold(reason: str, order: Any = False, invoice: Any = False) -> dict[str, Any]:
                vals: dict[str, Any] = {"status": "review", "review_reason": reason}
                if order:
                    vals["order_id"] = order.id
                    vals["company_id"] = order.company_id.id
                    vals["currency_id"] = order.currency_id.id
                if invoice:
                    vals["invoice_id"] = invoice.id
                tx.with_context(_gocsetup_sepay_internal=True).write(vals)
                return {"success": True, "status": "review", "reason": reason}

            if not order_code:
                return hold(code_error or "missing_code")

            order = Order.search([("name", "=", order_code)], limit=1)
            if not order:
                return hold("order_not_found")

            # Serialize concurrent webhooks targeting the same order.
            env.cr.execute("SELECT id FROM sale_order WHERE id = %s FOR UPDATE", (order.id,))
            order.invalidate_recordset()
            order.invoice_ids.invalidate_recordset()

            if order.state == "cancel":
                return hold("order_cancelled", order=order)

            posted_invoices = order.invoice_ids.filtered(
                lambda m: m.move_type == "out_invoice" and m.state == "posted"
            )
            paid_states = {"paid", "in_payment"}
            if posted_invoices and all(
                inv.payment_state in paid_states or inv.currency_id.is_zero(inv.amount_residual)
                for inv in posted_invoices
            ):
                return hold("already_paid", order=order, invoice=posted_invoices[:1])

            if len(posted_invoices) > 1:
                unpaid_posted = posted_invoices.filtered(
                    lambda inv: inv.payment_state not in paid_states
                    and not inv.currency_id.is_zero(inv.amount_residual)
                )
                if len(unpaid_posted) != 1:
                    return hold("multiple_invoices", order=order)
                target_invoice = unpaid_posted[0]
            elif len(posted_invoices) == 1:
                target_invoice = posted_invoices[0]
            else:
                target_invoice = False

            # Compare received amount before mutating order/invoice state.
            if target_invoice:
                expected_amount = target_invoice.amount_residual
                currency = target_invoice.currency_id
                if not _amounts_match(currency, expected_amount, amount_int):
                    return hold("amount_mismatch", order=order, invoice=target_invoice)
            else:
                expected_amount = order.amount_total
                currency = order.currency_id
                if not _amounts_match(currency, expected_amount, amount_int):
                    return hold("amount_mismatch", order=order)

            journal = _select_bank_journal(env, order.company_id, journal_id)
            if not journal:
                return hold("no_bank_journal", order=order, invoice=target_invoice)

            if order.state in ("draft", "sent"):
                order.action_confirm()

            if not target_invoice:
                draft_invoices = order.invoice_ids.filtered(
                    lambda m: m.move_type == "out_invoice" and m.state == "draft"
                )
                if not draft_invoices:
                    created = order._create_invoices()
                    draft_invoices = created.filtered(
                        lambda m: m.move_type == "out_invoice" and m.state == "draft"
                    )
                if not draft_invoices:
                    return hold("no_invoice", order=order)
                if len(draft_invoices) > 1:
                    return hold("multiple_invoices", order=order)
                target_invoice = draft_invoices[0]
                target_invoice.action_post()

            # Re-verify residual after posting in case rounding/taxes changed it.
            if not _amounts_match(target_invoice.currency_id, target_invoice.amount_residual, amount_int):
                raise ValueError("Invoice residual mismatch after posting")

            payment = env["account.payment"].sudo().with_company(order.company_id).create({
                "payment_type": "inbound",
                "partner_type": "customer",
                "partner_id": target_invoice.partner_id.id,
                "amount": target_invoice.amount_residual,
                "currency_id": target_invoice.currency_id.id,
                "journal_id": journal.id,
                "memo": f"SEPAY {sepay_id} {order.name}",
                "payment_reference": reference_code or f"SEPAY-{sepay_id}",
            })
            payment.action_post()

            receivable_lines = (target_invoice.line_ids + payment.move_id.line_ids).filtered(
                lambda line: line.account_id.account_type == "asset_receivable" and not line.reconciled
            )
            if len(receivable_lines) < 2:
                raise RuntimeError("Missing receivable lines for SePay reconciliation")
            receivable_lines.reconcile()

            tx.with_context(_gocsetup_sepay_internal=True).write({
                "company_id": order.company_id.id,
                "currency_id": target_invoice.currency_id.id,
                "order_id": order.id,
                "invoice_id": target_invoice.id,
                "payment_id": payment.id,
                "status": "matched",
                "review_reason": False,
            })
            return {"success": True, "status": "matched", "order": order.name}
    except IntegrityError as exc:
        if is_sepay_duplicate_error(env, exc, sepay_id):
            return {"success": True, "duplicate": True}
        _logger.exception("SePay integrity error for sepay_id=%s", sepay_id)
        return {"_http_status": 503}
    except Exception:
        _logger.exception("SePay webhook reconciliation failed for sepay_id=%s", sepay_id)
        return {"_http_status": 503}
