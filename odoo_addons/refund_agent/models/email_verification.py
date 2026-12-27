"""Email verification for the staff intake screen. Only digests reach the database."""
import re
from odoo.http import request
import secrets
from datetime import timedelta

from odoo import api, fields, models, tools
from odoo.exceptions import AccessError, UserError
from odoo.tools.misc import hmac


class RefundChallenge(models.Model):
    _name = "refund.email.challenge"
    _description = "Mã xác minh trả hàng"
    _rec_name = "recipient_key"

    # No public ACL. Share the cooldown across Tickets for the same mailbox.
    recipient_key = fields.Char(required=True)
    digest = fields.Char()
    sent_at = fields.Datetime(required=True)
    attempts = fields.Integer(default=0)
    _one_recipient = models.Constraint("UNIQUE(recipient_key)", "Đã có mã cho địa chỉ này.")

    @api.autovacuum
    def _cleanup_codes(self):
        self.search([("sent_at", "<", fields.Datetime.now() - timedelta(minutes=10))]).unlink()


class RefundEmailVerification(models.Model):
    _inherit = "refund.case"

    # Đọc bằng quyền nội bộ vì có nhân viên Tiếp nhận không được mở đơn bán. Email đã che.
    masked_email = fields.Char(
        compute="_compute_masked_email", compute_sudo=True, groups="refund_agent.group_refund_intake"
    )

    def _otp_order(self):
        source = self.line_id.sale_line_id or self.line_id.pos_line_id
        return source.order_id

    def _otp_address(self, order):
        raw = (order.partner_id.email or "").strip()
        email = tools.email_normalize(raw)
        if not email or email.lower() != raw.lower() or email.split("@")[-1] in (
            "example.com", "example.org", "example.net",
        ):
            return False
        return email

    def _compute_masked_email(self):
        for case in self:
            case.masked_email = False
            if case.state == "draft" and case.line_id:
                email = case._otp_address(case._otp_order())
                if email:
                    local, domain = email.rsplit("@", 1)
                    case.masked_email = local[:1] + "***@" + domain

    def _verify_context(self, revision):
        """Quyền, trạng thái và đơn gốc phải khớp trước khi xác minh khách."""
        self.ensure_one()
        self.check_access("write")
        if not self.env.user.has_group("refund_agent.group_refund_intake"):
            raise AccessError("Cần quyền tiếp nhận.")
        self.env.cr.execute("SELECT id FROM refund_case WHERE id=%s FOR UPDATE", [self.id])
        self.invalidate_recordset()
        if (self.state != "draft" or self.version != revision or self.cancel_hold != "none"
                or self.company_id != self.env.company or not self.line_ids):
            raise UserError("Ticket đã thay đổi. Hãy tải lại trang.")
        order = self._otp_order()
        order.check_access("read")
        if order.company_id != self.company_id or (self.partner_id and self.partner_id != order.partner_id):
            raise UserError("Đơn hàng không khớp với Ticket.")
        return order

    def _otp_context(self, revision):
        order = self._verify_context(revision)
        email = self._otp_address(order)
        if not email:
            raise UserError("Đơn chưa có email hợp lệ để nhận mã.")
        key = hmac(self.sudo().env, "refund.email.recipient", email.lower())
        records = self.env["refund.email.challenge"].sudo().with_context({})
        row = records.search([("recipient_key", "=", key)], limit=1)
        if row:
            self.env.cr.execute("SELECT id FROM refund_email_challenge WHERE id=%s FOR UPDATE", [row.id])
            row.invalidate_recordset()
        return order, email, key, row

    def _otp_digest(self, order, key, code):
        data = (key, self.id, self.version, order._name, order.id, order.partner_id.id, code)
        return hmac(self.sudo().env, "refund.email.code", repr(data))

    def _deliver_code(self, address, code):
        servers = self.env["ir.mail_server"].sudo().with_context({})
        server = servers.search([("name", "=", "GocSetUp - Brevo"), ("active", "=", True)], limit=1)
        if not server or not tools.email_normalize(server.from_filter or ""):
            raise UserError("Chưa cấu hình máy chủ gửi email GocSetUp.")
        message = servers._build_email__(
            server.from_filter, [address], f"GocSetUp · Xác minh trả hàng {self.name}",
            f"Mã xác minh của bạn là {code}. Mã có hiệu lực 5 phút cho Ticket {self.name}.\n"
            "Chỉ cung cấp mã tại quầy khi bạn đang yêu cầu trả hàng. "
            "Nếu không yêu cầu, hãy bỏ qua email này.",
        )
        try:
            sent = servers.send_email(message, mail_server_id=server.id)
        except Exception:
            raise UserError("Không gửi được email. Hãy kiểm tra máy chủ gửi thư.") from None
        if not sent:
            raise UserError("Máy chủ chưa xác nhận gửi email.")

    def action_send_otp(self, revision: int) -> dict:
        order, email, key, row = self._otp_context(revision)
        now = fields.Datetime.now()
        if row:
            wait = 60 - int((now - row.sent_at).total_seconds())
            if wait > 0:
                return {"wait": wait, "message": "Vui lòng chờ trước khi gửi lại."}
        code = f"{secrets.randbelow(1000000):06d}"
        vals = {"sent_at": now, "attempts": 0, "digest": self._otp_digest(order, key, code)}
        if row:
            row.write(vals)
        else:
            row.create(dict(vals, recipient_key=key))
        self._deliver_code(email, code)
        return {"wait": 60, "message": "Đã gửi mã. Mã mới nhất có hiệu lực 5 phút."}

    def action_verify_otp(self, revision: int, code: str) -> dict:
        order, email, key, row = self._otp_context(revision)
        if not isinstance(code, str) or not re.fullmatch(r"[0-9]{6}", code):
            return {"error": "Nhập đủ 6 chữ số."}
        if not row or not row.digest or fields.Datetime.now() >= row.sent_at + timedelta(minutes=5):
            return {"error": "Mã đã hết hạn hoặc không còn hiệu lực. Hãy gửi mã mới."}
        if not secrets.compare_digest(row.digest, self._otp_digest(order, key, code)):
            # Return normally so Odoo commits the attempt counter.
            row.attempts += 1
            if row.attempts >= 5:
                row.digest = False
                return {"error": "Đã nhập sai 5 lần. Hãy gửi mã mới."}
            return {"error": f"Mã không đúng. Còn {5 - row.attempts} lần thử."}
        row.digest = False
        self._mark_order_verified(order, fields.Datetime.now())
        session_key = self._intake_key(order)
        if session_key:
            entry = request.session.get(session_key, {})
            for other in self.browse(entry.get("drafts", [])).exists():
                if (other != self and other.state == "draft" and other.create_uid == self.env.user
                        and other.cancel_hold == "none" and other._otp_order() == order
                        and other.company_id == self.company_id and other.intake_channel == "counter"):
                    other._otp_context(other.version)
                    if other._hold_problem():
                        continue
                    other._mark_order_verified(order, self.verified_at)
            request.session[session_key] = {"proof": self.id}
        return {"verified": True}

    def _mark_order_verified(self, order, timestamp, method="OTP qua email", reason=None):
        problem = self._hold_problem()
        if problem:
            raise UserError(problem)
        self.write({"verification_method": method, "verification_ref": order.name,
                    "verified_at": timestamp, "verified_by_id": self.env.uid,
                    "partner_id": order.partner_id.id})
        self._transition_state("draft", "verified", reason=reason, rule_code="D05")

    def _intake_key(self, order):
        if not request or request.session.uid != self.env.uid or not order:
            return None
        order.check_access("read")
        email = self._otp_address(order)
        if not email or order.company_id != self.env.company:
            return None
        scope = (self.env.cr.dbname, request.session.sid, self.env.uid, order.company_id.id,
                 order._name, order.id, order.partner_id.id, email.lower())
        return "refund_order_" + hmac(self.sudo().env, "refund.intake", repr(scope))

    def _intake_proof(self, order):
        key = self._intake_key(order)
        proof_id = key and request.session.get(key, {}).get("proof")
        if not proof_id or not self.env.user.has_group("refund_agent.group_refund_intake"):
            return False
        proof = self.browse(proof_id).exists()
        if (proof and proof.state != "draft" and proof.verified_by_id == self.env.user
                and proof.verification_method == "OTP qua email" and proof.partner_id == order.partner_id
                and proof._otp_order() == order and proof.verification_ref == order.name):
            return proof.verified_at
        return False

    def _register_intake(self):
        for case in self:
            order = case._otp_order()
            key = case._intake_key(order)
            if not key:
                continue
            verified_at = case._intake_proof(order)
            if verified_at:
                case._otp_context(case.version)
                case._mark_order_verified(order, verified_at)
            else:
                drafts = request.session.get(key, {}).get("drafts", [])
                request.session[key] = {"drafts": [*drafts, case.id]}
