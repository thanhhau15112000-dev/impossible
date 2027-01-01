"""D15. Tích hợp GHN Sandbox (không dùng gateway production) và mô phỏng khớp hành vi thật."""
import re
import uuid

import requests
from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

METHODS = [("counter", "Tự mang đến cửa hàng"), ("ghn", "Đơn vị vận chuyển đến lấy hàng")]
MODES = [("mock", "Mô phỏng"), ("sandbox", "GHN Sandbox")]
PAYMENT_TYPES = [("1", "Cửa hàng trả phí"), ("2", "Khách trả phí")]
STATUS = [
    ("unknown", "Chờ đối soát vận đơn"), ("ready", "Chờ lấy hàng"),
    ("failed", "Lấy hàng thất bại"), ("picked", "Đã lấy hàng"),
    ("transit", "Đang vận chuyển"), ("delivered", "Giao thành công"),
    ("cancelled", "Đã hủy vận đơn"), ("issue", "Cần kiểm tra vận chuyển"),
]
MAP = {
    "ready_to_pick": "ready", "picking": "ready", "money_collect_picking": "ready",
    "pick_fail": "failed", "picked": "picked", "cancel": "cancelled",
    "storing": "transit", "transporting": "transit", "sorting": "transit",
    "delivering": "transit", "money_collect_delivering": "transit", "delivered": "delivered",
}
MOCK_NEXT = {
    "ready": ("picked", "picked"),
    "failed": ("ready", "ready_to_pick"),
    "picked": ("transit", "transporting"),
    "transit": ("delivered", "delivered"),
}
MOCK_ISSUES = {
    "pick_fail": "failed",
    "delivery_fail": "issue",
    "damage": "issue",
    "lost": "issue",
    "exception": "issue",
}
CANCEL_SHIPPING_REASONS = [
    ("customer_change", "Khách đổi ý / tự mang đến quầy"),
    ("wrong_address", "Sai địa chỉ hoặc giờ lấy hàng"),
    ("pickup_failed", "Lấy hàng thất bại nhiều lần"),
    ("other", "Lý do khác"),
]
CANCEL_TICKET_REASONS = [
    ("customer_change", "Khách đổi ý không trả nữa"),
    ("duplicate_or_mistake", "Tạo nhầm yêu cầu / trùng đơn"),
    ("other", "Lý do khác"),
]
VN_PHONE_RE = re.compile(r"(?:0|\+84)\d{9}")
BASE = "https://dev-online-gateway.ghn.vn/shiip/public-api/v2/"
GHN_ISSUE_LABELS = {
    "ready_to_pick": "Chờ lấy hàng",
    "picking": "Đang đến lấy hàng",
    "pick_fail": "Lấy hàng thất bại",
    "picked": "Đã lấy hàng",
    "storing": "Đang lưu kho trung chuyển",
    "transporting": "Đang vận chuyển",
    "sorting": "Đang phân loại",
    "delivering": "Đang giao về kho",
    "delivered": "Giao thành công",
    "delivery_fail": "Giao về kho thất bại",
    "waiting_to_return": "Chờ hoàn về người gửi",
    "return": "Đang tạo yêu cầu hoàn",
    "return_transporting": "Đang vận chuyển hoàn",
    "return_sorting": "Đang phân loại hoàn",
    "returning": "Đang hoàn về người gửi",
    "return_fail": "Hoàn hàng thất bại",
    "returned": "Đã hoàn về người gửi",
    "exception": "Sự cố ngoại lệ",
    "damage": "Hàng bị hư hỏng",
    "lost": "Hàng bị thất lạc",
    "scrap": "Hàng hủy / thanh lý",
    "cancel": "Đã hủy vận đơn",
}


def resolve_payment_type_id(case):
    """D16 / C3 / BR15: đổi ý hoàn toàn -> khách trả phí (2); còn lại/hỗn hợp -> cửa hàng trả (1)."""
    reasons = {line.reason_code for line in case.line_ids if line.reason_code}
    if reasons == {"change_of_mind"}:
        return "2", "Tất cả sản phẩm đều do đổi ý"
    if not reasons:
        return "1", "Mặc định an toàn khi chưa rõ lý do"
    if len(reasons) > 1:
        return "1", "Yêu cầu gồm nhiều lý do (có lỗi/giao sai)"
    return "1", "Lỗi sản phẩm, giao sai hoặc khác mô tả"


def _safe_ghn_error(response, token="", fallback="Không rõ lỗi từ GHN."):
    try:
        body = response.json()
        message = (body.get("code_message_value") or body.get("message") or fallback) if isinstance(body, dict) else fallback
    except ValueError:
        message = fallback
    text = str(message)
    if token:
        text = text.replace(token, "***")
    return text[:300]


def _parse_fee(data):
    raw = data.get("total_fee") if isinstance(data, dict) else None
    if isinstance(raw, (int, float)) and not isinstance(raw, bool) and raw >= 0:
        return int(round(raw))
    return None


def estimate_mock_fee(grams, from_province="", to_province=""):
    """Ước tính phí mô phỏng đơn giản để hiển thị rõ trên bản demo."""
    if grams >= 20000:
        return 55000
    fp = (from_province or "").strip().lower()
    tp = (to_province or "").strip().lower()
    if fp and tp and fp == tp:
        return 20900
    return 35900


def ghn_preview(config, payload):
    """Kiểm tra địa chỉ/kiện hàng bằng endpoint preview (chỉ đọc, không tạo đơn thật)."""
    token = config("token")
    headers = {"Token": token, "ShopId": config("shop_id")}
    body_to_send = dict(payload, client_order_code=f"PRV-{uuid.uuid4().hex[:8].upper()}")
    try:
        response = requests.post(
            BASE + "shipping-order/preview",
            headers=headers,
            json=body_to_send,
            timeout=10,
            allow_redirects=False,
        )
    except requests.RequestException:
        raise UserError("Không kết nối được tới GHN staging. Vui lòng thử lại sau.") from None
    try:
        body = response.json()
    except ValueError:
        raise UserError("Phản hồi từ GHN không đúng định dạng JSON.") from None
    if not isinstance(body, dict) or response.status_code != 200 or body.get("code") != 200:
        raise UserError(f"GHN từ chối kiểm tra: {_safe_ghn_error(response, token=token)}")
    data = body.get("data") or {}
    return _parse_fee(data)


def gateway_detail(config, client, payload=None, cancel=None, order_code=None, cancel_reason=None):
    """Gọi GHN staging và trả (order_code, internal_status, raw_ghn_status, total_fee)."""
    token = config("token")
    headers = {"Token": token, "ShopId": config("shop_id")}
    try:
        if payload:
            response = requests.post(
                BASE + "shipping-order/create",
                headers=headers,
                json=payload,
                timeout=10,
                allow_redirects=False,
            )
            try:
                body = response.json()
            except ValueError:
                return False, "unknown", False, None
            if not isinstance(body, dict) or response.status_code != 200 or body.get("code") != 200:
                if response.status_code in (400, 401, 403, 422):
                    detail = _safe_ghn_error(response, token=token, fallback="Kiểm tra cấu hình, địa chỉ và kiện hàng.")
                    raise UserError(f"GHN từ chối yêu cầu: {detail}")
                return False, "unknown", False, None
            data = body.get("data")
            if not isinstance(data, dict) or not data.get("order_code") or data.get("client_order_code", client) != client:
                return False, "unknown", False, None
            raw_status = data.get("status") or "ready_to_pick"
            internal = MAP.get(raw_status, "ready")
            return data["order_code"], internal, raw_status, _parse_fee(data)

        lookup_code = cancel or order_code
        if cancel:
            cancel_body = {"order_codes": [cancel]}
            if cancel_reason:
                cancel_body["reason"] = str(cancel_reason)[:200]
            try:
                cancel_resp = requests.post(
                    BASE + "switch-status/cancel",
                    headers=headers,
                    json=cancel_body,
                    timeout=10,
                    allow_redirects=False,
                )
                cancel_json = cancel_resp.json()
                results = cancel_json.get("data") if isinstance(cancel_json, dict) else None
                if (
                    cancel_resp.status_code == 200
                    and isinstance(cancel_json, dict)
                    and cancel_json.get("code") == 200
                    and isinstance(results, list)
                ):
                    _ = any(
                        isinstance(row, dict) and row.get("order_code") == cancel and row.get("result") is True
                        for row in results
                    )
            except (requests.RequestException, ValueError):
                pass

        # Đã có order_code thì luôn đối soát bằng /detail (GHN xóa client_order_code thành "" sau khi hủy).
        if lookup_code:
            response = requests.post(
                BASE + "shipping-order/detail",
                headers=headers,
                json={"order_code": lookup_code},
                timeout=10,
                allow_redirects=False,
            )
        else:
            response = requests.get(
                BASE + "shipping-order/detail-by-client-code",
                params={"client_order_code": client},
                headers=headers,
                timeout=10,
                allow_redirects=False,
            )
        body = response.json()
        if not isinstance(body, dict) or response.status_code != 200 or body.get("code") != 200:
            return False, "unknown", False, None
        data = body.get("data")
        if not isinstance(data, dict) or not data.get("order_code"):
            return False, "unknown", False, None
        if lookup_code:
            if data["order_code"] != lookup_code:
                return False, "unknown", False, None
        elif data.get("client_order_code", client) != client:
            return False, "unknown", False, None
        raw_status = data.get("status") or ""
        internal = MAP.get(raw_status, "issue")
        return data["order_code"], internal, raw_status or False, _parse_fee(data)
    except (requests.RequestException, ValueError):
        return False, "unknown", False, None


def gateway(config, client, payload=None, cancel=None, order_code=None, cancel_reason=None):
    """Wrapper gọn trả (order_code, internal_status)."""
    code, status, _raw, _fee = gateway_detail(
        config, client, payload=payload, cancel=cancel, order_code=order_code, cancel_reason=cancel_reason,
    )
    return code, status


class ReturnShipping(models.Model):
    _inherit = "refund.case"

    return_method = fields.Selection(METHODS, string="Cách trả hàng", readonly=True, copy=False)
    shipping_mode = fields.Selection(MODES, string="Môi trường", readonly=True, copy=False)
    shipping_status = fields.Selection(STATUS, string="Vận chuyển", readonly=True, copy=False)
    shipping_ghn_status = fields.Char(string="Trạng thái GHN", readonly=True, copy=False)
    shipping_fee = fields.Integer(string="Phí vận chuyển (đ)", readonly=True, copy=False)
    shipping_payer = fields.Selection(PAYMENT_TYPES, string="Bên trả phí", readonly=True, copy=False)
    shipping_client = fields.Char(readonly=True, copy=False)
    tracking_code = fields.Char(string="Mã vận đơn", readonly=True, copy=False)
    shipping_cancel_reason = fields.Text(string="Lý do hủy vận đơn", readonly=True, copy=False)
    shipping_active = fields.Boolean(compute="_compute_shipping_active")
    shipping_ghn_label = fields.Char(compute="_compute_shipping_active")
    shipping_fee_display = fields.Char(compute="_compute_shipping_active")

    @api.depends("return_method", "state", "shipping_ghn_status", "shipping_fee")
    def _compute_shipping_active(self):
        for case in self:
            case.shipping_active = (
                case.return_method == "counter"
                or (case.return_method == "ghn" and case.state != "verified")
            )
            raw = (case.shipping_ghn_status or "").strip()
            case.shipping_ghn_label = (
                GHN_ISSUE_LABELS.get(raw) or ("Cần đối chiếu với đơn vị vận chuyển" if case.shipping_status == "issue" else False)
            )
            case.shipping_fee_display = (
                f"{case.shipping_fee:,}đ".replace(",", ".") if case.shipping_fee else False
            )

    @api.model
    def get_vn_wards(self, state_id):
        """Trả danh sách phường/xã 2025 theo state_id nếu gocsetup.vn.ward đang cài."""
        if not (
            self.env.user.has_group("refund_agent.group_refund_intake")
            or self.env.user.has_group("refund_agent.group_refund_admin")
        ):
            raise AccessError("Không có quyền đọc danh mục phường/xã.")
        if not state_id or "gocsetup.vn.ward" not in self.env:
            return []
        try:
            sid = int(state_id)
        except (TypeError, ValueError):
            return []
        if sid <= 0:
            return []
        return self.env["gocsetup.vn.ward"].sudo().search_read(
            [("state_id", "=", sid)],
            ["name", "code"],
            order="name asc, code asc",
        )

    def _setting(self, key):
        value = self.env["ir.config_parameter"].sudo().get_param(
            f"refund.ghn.{self.env.company.id}.{key}"
        )
        if not value or not value.strip():
            raise UserError(
                f"Thiếu cấu hình GHN của công ty ({key}). "
                "Vào Trả hàng và hoàn tiền → Cấu hình → Vận chuyển GHN để thiết lập."
            )
        return value.strip()

    def _setting_optional(self, key, default=""):
        value = self.env["ir.config_parameter"].sudo().get_param(
            f"refund.ghn.{self.env.company.id}.{key}"
        )
        return value.strip() if value and value.strip() else default

    def _start_return(self, wizard):
        if wizard.method == "counter":
            self.sudo().write(dict(
                return_method="counter", shipping_mode=False,
                shipping_status=False, shipping_ghn_status=False,
                shipping_fee=0, shipping_payer=False, shipping_client=False, tracking_code=False,
                shipping_cancel_reason=False,
            ))
            return
        if wizard.method != "ghn" or not wizard.confirm_pickup:
            raise UserError("Chọn phương thức và xác nhận thông tin lấy hàng với khách.")
        mode = self._setting("mode")
        if mode not in dict(MODES) or wizard.mode != mode:
            raise UserError("Cần kiểm tra lại môi trường vận chuyển.")
        db_key = self.env["ir.config_parameter"].sudo().get_param("database.uuid")[:8]
        client = f"RT-{db_key}-{self.company_id.id}-{self.id}-{self.version}"
        payload = wizard._shipping_payload(client)
        if mode == "mock":
            code, status, raw_status = "DEMO-" + client, "ready", "ready_to_pick"
            fee = estimate_mock_fee(
                payload["weight"], payload.get("from_province_name"), payload.get("to_province_name"),
            )
        else:
            code, status, raw_status, fee = gateway_detail(self._setting, client, payload=payload)
        self.sudo().write(dict(
            return_method="ghn", shipping_mode=mode, shipping_client=client,
            tracking_code=code, shipping_status=status,
            shipping_ghn_status=raw_status or False, shipping_fee=fee or 0,
            shipping_payer=str(payload["payment_type_id"]),
            shipping_cancel_reason=False,
        ))
        self._log_event("ghn_booking", reason=f"{code or client} · {raw_status or status}", rule_code="D15")

    def _shipping_update(self, operation, reason="", issue_code=None):
        self.ensure_one()
        self.check_access("write")
        if not self.env.user.has_group("refund_agent.group_refund_intake"):
            raise AccessError("Cần quyền tiếp nhận.")
        self.env.cr.execute("SELECT id FROM refund_case WHERE id=%s FOR UPDATE", [self.id])
        self.invalidate_recordset()
        old = self.shipping_status
        old_raw = self.shipping_ghn_status
        if (
            self.company_id != self.env.company or self.state != "waiting_return"
            or self.return_method != "ghn" or old in ("cancelled", "delivered")
            or self.shipping_mode != self._setting("mode")
        ):
            raise UserError("Không thể cập nhật vận đơn này. Hãy tải lại Ticket.")
        if operation == "cancel" and old not in ("ready", "failed"):
            raise UserError("Chỉ được hủy trước khi đơn vị vận chuyển lấy hàng.")
        code = self.tracking_code
        if self.shipping_mode not in dict(MODES):
            raise UserError("Chưa xác định được môi trường của vận đơn.")
        fee = self.shipping_fee
        if self.shipping_mode == "mock":
            if operation == "fail" and old == "ready":
                status, raw_status = "failed", "pick_fail"
            elif operation == "issue":
                target = issue_code or (self.env.context.get("ghn_issue_code"))
                if target not in MOCK_ISSUES:
                    raise UserError("Kịch bản mô phỏng không hợp lệ.")
                if target == "pick_fail" and old != "ready":
                    raise UserError("Chỉ mô phỏng lấy thất bại khi đang chờ lấy hàng.")
                if target != "pick_fail" and old not in ("picked", "transit"):
                    raise UserError("Chỉ mô phỏng sự cố vận chuyển sau khi đã lấy hàng.")
                status, raw_status = MOCK_ISSUES[target], target
            elif operation == "cancel":
                status, raw_status = "cancelled", "cancel"
            elif operation == "sync":
                pair = MOCK_NEXT.get(old)
                if not pair:
                    raise UserError("Không thể mô phỏng bước này.")
                status, raw_status = pair
            else:
                raise UserError("Không thể mô phỏng bước này.")
        else:
            if operation in ("fail", "issue"):
                raise UserError("Chỉ mô phỏng khi dùng dữ liệu thử.")
            found, status, raw_status, new_fee = gateway_detail(
                self._setting,
                self.shipping_client,
                cancel=code if operation == "cancel" else None,
                order_code=code or None,
                cancel_reason=reason if operation == "cancel" else None,
            )
            if not found or (code and code != found):
                raise UserError("Chưa đối chiếu được GHN. Giữ vận đơn cũ và kiểm tra lại sau.")
            code = found
            if new_fee is not None:
                fee = new_fee
        clean_reason = (reason or "").strip()
        if status != old or code != self.tracking_code or raw_status != old_raw or fee != self.shipping_fee:
            vals = {
                "shipping_status": status,
                "shipping_ghn_status": raw_status or False,
                "tracking_code": code,
                "shipping_fee": fee,
            }
            if status == "cancelled" and clean_reason:
                vals["shipping_cancel_reason"] = clean_reason
            self.sudo().write(vals)
            log_parts = [code or self.shipping_client]
            if raw_status:
                log_parts.append(raw_status)
            if clean_reason:
                log_parts.append(clean_reason)
            self._bump_version_and_log(
                "ghn_status",
                {"shipping_status": {"old": old, "new": status}},
                reason=" · ".join(filter(None, log_parts)),
                rule_code="D15",
            )
        if operation == "cancel" and status != "cancelled":
            label = GHN_ISSUE_LABELS.get(raw_status, raw_status or status)
            raise UserError(f"GHN chưa hủy vận đơn (trạng thái thực tế: {label}). Giữ nguyên Ticket.")
        if status == "cancelled":
            self.line_ids.sudo().write({"reserved_serials": False})
            self._transition_state(
                "waiting_return", "verified",
                reason=clean_reason or "Đơn vị vận chuyển đã hủy vận đơn",
                rule_code="D15",
            )
        return {"type": "ir.actions.client", "tag": "reload"}

    def action_shipping_sync(self):
        return self._shipping_update("sync")

    def action_shipping_fail(self):
        return self._shipping_update("fail")

    def action_shipping_issue(self):
        return self._shipping_update("issue", issue_code=self.env.context.get("ghn_issue_code"))

    def action_shipping_cancel(self):
        self.ensure_one()
        self.check_access("write")
        if not self.env.user.has_group("refund_agent.group_refund_intake"):
            raise AccessError("Cần quyền tiếp nhận.")
        if (
            self.company_id != self.env.company
            or self.state != "waiting_return"
            or self.return_method != "ghn"
            or self.shipping_status not in ("ready", "failed")
        ):
            raise UserError("Chỉ được hủy vận đơn khi đang chờ lấy hàng hoặc lấy thất bại.")
        return {
            "type": "ir.actions.act_window",
            "res_model": "refund.flow",
            "view_mode": "form",
            "target": "new",
            "name": "Hủy vận đơn GHN",
            "context": {
                "default_case_id": self.id,
                "default_step": "cancel_shipping",
                "default_revision": self.version,
                "dialog_size": "medium",
            },
        }


class PickupDetails(models.TransientModel):
    _inherit = "refund.flow"

    method = fields.Selection(
        METHODS, string="Phương thức trả hàng",
        help="Khách tự mang hàng đến, hoặc đặt đơn vị vận chuyển đến lấy.",
    )
    mode = fields.Selection(MODES, compute="_mode")
    pickup_name = fields.Char(string="Người gửi")
    pickup_phone = fields.Char(string="Điện thoại")
    pickup_address = fields.Char(string="Số nhà, đường")
    pickup_province_id = fields.Many2one(
        "res.country.state",
        string="Tỉnh / thành phố",
        domain="[('country_id.code', '=', 'VN')]",
    )
    pickup_ward = fields.Char(string="Phường / xã")
    pickup_province = fields.Char(string="Tỉnh / thành phố (tên)")
    grams = fields.Integer(string="Khối lượng (g)")
    length = fields.Integer(string="Dài (cm)")
    width = fields.Integer(string="Rộng (cm)")
    height = fields.Integer(string="Cao (cm)")
    confirm_pickup = fields.Boolean(
        string="Xác nhận địa chỉ lấy hàng trên là đúng và đồng ý đặt đơn vị vận chuyển",
    )
    dest_summary = fields.Char(string="Địa chỉ kho nhận", compute="_compute_dest_summary")
    dest_missing = fields.Boolean(compute="_compute_dest_summary")
    service_label = fields.Char(string="Dịch vụ GHN", compute="_compute_shipping_info")
    fee_payer_label = fields.Char(string="Bên trả phí", compute="_compute_shipping_info")
    fee_payer_reason = fields.Char(compute="_compute_shipping_info")
    estimated_fee = fields.Integer(string="Phí dự kiến (đ)", readonly=True)
    estimated_fee_display = fields.Char(compute="_compute_shipping_info")

    cancel_shipping_reason = fields.Selection(CANCEL_SHIPPING_REASONS, string="Lý do hủy vận đơn (nhanh)")
    cancel_ticket_reason = fields.Selection(CANCEL_TICKET_REASONS, string="Lý do hủy yêu cầu (nhanh)")
    cancel_impact = fields.Text(compute="_compute_cancel_impact")
    ship_tracking = fields.Char(related="case_id.tracking_code")
    ship_status_label = fields.Char(compute="_compute_cancel_impact")

    @api.onchange("pickup_province_id")
    def _onchange_pickup_province_id(self):
        new_name = self.pickup_province_id.name or ""
        if self.pickup_province and self.pickup_province != new_name:
            self.pickup_ward = False
        self.pickup_province = new_name or False
        self.confirm_pickup = False
        self.estimated_fee = 0

    @api.onchange("pickup_name", "pickup_phone", "pickup_address", "pickup_ward", "pickup_province", "method")
    def _reset_confirmation(self):
        self.confirm_pickup = False
        self.estimated_fee = 0

    @api.depends("method", "case_id")
    def _mode(self):
        for row in self:
            if row.method != "ghn":
                row.mode = False
                continue
            val = row.case_id._setting_optional("mode")
            row.mode = val if val in dict(MODES) else False

    @api.depends("method", "case_id")
    def _compute_dest_summary(self):
        for row in self:
            row.dest_summary = False
            row.dest_missing = False
            if not row.case_id or row.method != "ghn":
                continue
            get_opt = row.case_id._setting_optional
            vals = [get_opt(k) for k in ("to_name", "to_phone", "to_address", "to_ward_name", "to_province_name")]
            if not all(vals):
                row.dest_missing = True
                row.dest_summary = "Chưa cấu hình đủ Địa chỉ kho nhận (vào Cấu hình → Vận chuyển GHN)."
            else:
                row.dest_summary = f"{vals[0]} · {vals[1]}\n{vals[2]}, {vals[3]}, {vals[4]}"

    @api.depends("grams", "case_id", "case_id.line_ids.reason_code", "method", "estimated_fee")
    def _compute_shipping_info(self):
        payer_map = dict(PAYMENT_TYPES)
        for row in self:
            row.service_label = "Hàng nặng (từ 20 kg)" if (row.grams or 0) >= 20000 else "Hàng nhẹ (dưới 20 kg)"
            if row.case_id:
                payer, payer_reason = resolve_payment_type_id(row.case_id)
                row.fee_payer_label = payer_map[payer]
                row.fee_payer_reason = payer_reason
            else:
                row.fee_payer_label = "Chưa xác định"
                row.fee_payer_reason = False
            row.estimated_fee_display = (
                f"{row.estimated_fee:,}đ".replace(",", ".") if row.estimated_fee else False
            )

    @api.depends("case_id", "step")
    def _compute_cancel_impact(self):
        state_labels = dict(self.env["refund.case"]._fields["state"]._description_selection(self.env))
        ship_labels = dict(STATUS)
        for row in self:
            case = row.case_id
            row.cancel_impact = False
            row.ship_status_label = False
            if not case:
                continue
            if case.shipping_status:
                s_lbl = ship_labels.get(case.shipping_status, case.shipping_status)
                raw = (case.shipping_ghn_status or "").strip()
                row.ship_status_label = GHN_ISSUE_LABELS.get(raw, s_lbl) if raw else s_lbl
            serials = [c for line in case.line_ids for c in (line.reserved_serials or "").splitlines()]
            if row.step == "cancel_shipping":
                lines = [
                    f"Mã vận đơn: {case.tracking_code or case.shipping_client or '—'}",
                    f"Ticket {case.name} quay về Đã xác minh (CHƯA bị hủy yêu cầu).",
                    "Phiếu nhập trả nháp sẽ bị hủy để chọn lại cách trả hàng.",
                ]
                if serials:
                    lines.append(f"Nhả sê-ri đang giữ: {', '.join(serials)}.")
                row.cancel_impact = "\n".join(lines)
            elif row.step == "cancel":
                lines = [
                    f"Ticket {case.name}: {state_labels.get(case.state, case.state)} → Đã hủy (không thể hoàn tác).",
                    f"Số lượng giữ sẽ được nhả: {case.requested_qty} sản phẩm.",
                ]
                if case.return_picking_id:
                    lines.append(f"Phiếu nhập trả nháp {case.return_picking_id.name} sẽ bị hủy theo.")
                if serials:
                    lines.append(f"Sê-ri sẽ được nhả: {', '.join(serials)}.")
                row.cancel_impact = "\n".join(lines)

    def action_estimate_fee(self):
        self.ensure_one()
        if self.step != "reserve" or self.method != "ghn":
            raise UserError("Chọn phương thức đơn vị vận chuyển trước khi ước tính phí.")
        mode = self.case_id._setting("mode")
        payload = self._shipping_payload("ESTIMATE")
        if mode == "mock":
            fee = estimate_mock_fee(
                payload["weight"], payload.get("from_province_name"), payload.get("to_province_name"),
            )
        else:
            fee = ghn_preview(self.case_id._setting, payload)
        self.estimated_fee = fee or 0
        return {
            "type": "ir.actions.act_window",
            "res_model": "refund.flow",
            "res_id": self.id,
            "view_mode": "form",
            "target": "new",
            "name": "Chọn phương thức trả hàng",
            "context": dict(self.env.context),
        }

    def _shipping_payload(self, client):
        province = (self.pickup_province_id.name or self.pickup_province or "").strip()
        sender = [
            (v or "").strip()
            for v in (self.pickup_name, self.pickup_phone, self.pickup_address, self.pickup_ward, province)
        ]
        if not all(sender) or not VN_PHONE_RE.fullmatch(sender[1]):
            raise UserError("Nhập đủ địa chỉ lấy hàng và số điện thoại Việt Nam hợp lệ.")
        sizes = [self.length, self.width, self.height]
        if not 0 < self.grams <= 50000 or not all(0 < n <= 200 for n in sizes):
            raise UserError("Kiện hàng phải từ 1 đến 50.000 g và mỗi chiều từ 1 đến 200 cm.")
        config = self.case_id._setting
        dest = {
            key: config(key)
            for key in ("to_name", "to_phone", "to_address", "to_ward_name", "to_province_name")
        }
        fee, _payer_reason = resolve_payment_type_id(self.case_id)
        return dict(
            dest,
            client_order_code=client,
            from_name=sender[0],
            from_phone=sender[1],
            from_address=sender[2],
            from_ward_name=sender[3],
            from_province_name=sender[4],
            is_new_from_address=True,
            is_new_to_address=True,
            payment_type_id=int(fee),
            required_note="KHONGCHOXEMHANG",
            cod_amount=0,
            weight=self.grams,
            length=self.length,
            width=self.width,
            height=self.height,
            service_type_id=5 if self.grams >= 20000 else 2,
            items=[dict(
                name=self.product, quantity=self.requested, weight=self.grams,
                length=self.length, width=self.width, height=self.height,
            )],
        )
