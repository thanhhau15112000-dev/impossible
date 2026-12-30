"""D15. Không dùng gateway production trong bản thử."""
import re

import requests
from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

METHODS = [("counter", "Tự mang đến cửa hàng"), ("ghn", "Đơn vị vận chuyển đến lấy hàng")]
MODES = [("mock", "Mô phỏng"), ("sandbox", "GHN Sandbox")]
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
BASE = "https://dev-online-gateway.ghn.vn/shiip/public-api/v2/"


def gateway(config, client, payload=None, cancel=None):
    headers = {"Token": config("token"), "ShopId": config("shop_id")}
    try:
        if payload:
            response = requests.post(BASE + "shipping-order/create", headers=headers,
                                     json=payload, timeout=10, allow_redirects=False)
        else:
            if cancel:
                requests.post(BASE + "switch-status/cancel", headers=headers,
                              json={"order_codes": [cancel]}, timeout=10, allow_redirects=False)
            response = requests.get(BASE + "shipping-order/detail-by-client-code",
                                    params={"client_order_code": client}, headers=headers,
                                    timeout=10, allow_redirects=False)
        body = response.json()
        if not isinstance(body, dict) or response.status_code != 200 or body.get("code") != 200:
            if payload and response.status_code in (400, 401, 403, 422):
                raise UserError("GHN từ chối yêu cầu. Kiểm tra cấu hình, địa chỉ và kiện hàng.")
            return False, "unknown"
        data = body.get("data")
        if not isinstance(data, dict) or not data.get("order_code") or data.get("client_order_code", client) != client:
            return False, "unknown"
        return data["order_code"], MAP.get(data.get("status"), "ready" if payload else "issue")
    except (requests.RequestException, ValueError):
        return False, "unknown"


class ReturnShipping(models.Model):
    _inherit = "refund.case"

    return_method = fields.Selection(METHODS, string="Cách trả hàng", readonly=True, copy=False)
    shipping_mode = fields.Selection(MODES, string="Môi trường", readonly=True, copy=False)
    shipping_status = fields.Selection(STATUS, string="Vận chuyển", readonly=True, copy=False)
    shipping_client = fields.Char(readonly=True, copy=False)
    tracking_code = fields.Char(string="Mã vận đơn", readonly=True, copy=False)

    def _setting(self, key):
        value = self.env["ir.config_parameter"].sudo().get_param(
            f"refund.ghn.{self.env.company.id}.{key}"
        )
        if not value or not value.strip():
            raise UserError(f"Thiếu cấu hình GHN của công ty ({key}).")
        return value.strip()

    def _start_return(self, wizard):
        if wizard.method == "counter":
            self.sudo().write(dict(return_method="counter", shipping_mode=False,
                                   shipping_status=False, shipping_client=False, tracking_code=False))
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
            code, status = "DEMO-" + client, "ready"
        else:
            code, status = gateway(self._setting, client, payload)
        self.sudo().write(dict(return_method="ghn", shipping_mode=mode, shipping_client=client,
                               tracking_code=code, shipping_status=status))
        self._log_event("ghn_booking", reason=code or client, rule_code="D15")

    def _shipping_update(self, operation):
        self.ensure_one()
        self.check_access("write")
        if not self.env.user.has_group("refund_agent.group_refund_intake"):
            raise AccessError("Cần quyền tiếp nhận.")
        self.env.cr.execute("SELECT id FROM refund_case WHERE id=%s FOR UPDATE", [self.id])
        self.invalidate_recordset()
        old = self.shipping_status
        if (self.company_id != self.env.company or self.state != "waiting_return"
                or self.return_method != "ghn" or old in ("cancelled", "delivered")
                or self.shipping_mode != self._setting("mode")):
            raise UserError("Không thể cập nhật vận đơn này. Hãy tải lại Ticket.")
        if operation == "cancel" and old not in ("ready", "failed"):
            raise UserError("Chỉ được hủy trước khi đơn vị vận chuyển lấy hàng.")
        code = self.tracking_code
        if self.shipping_mode not in dict(MODES):
            raise UserError("Chưa xác định được môi trường của vận đơn.")
        if self.shipping_mode == "mock":
            if operation == "fail" and old == "ready":
                status = "failed"
            elif operation == "cancel":
                status = "cancelled"
            elif operation == "sync":
                status = {"ready": "picked", "failed": "ready", "picked": "transit",
                          "transit": "delivered"}.get(old)
            else:
                status = None
            if not status:
                raise UserError("Không thể mô phỏng bước này.")
        else:
            if operation == "fail":
                raise UserError("Chỉ mô phỏng khi dùng dữ liệu thử.")
            found, status = gateway(self._setting, self.shipping_client,
                                    cancel=code if operation == "cancel" else None)
            if not found or (code and code != found):
                raise UserError("Chưa đối chiếu được GHN. Giữ vận đơn cũ và kiểm tra lại sau.")
            code = found
        if status != old or code != self.tracking_code:
            self.sudo().write({"shipping_status": status, "tracking_code": code})
            self._bump_version_and_log("ghn_status", {"shipping_status": {"old": old, "new": status}},
                                       reason=code, rule_code="D15")
        if status == "cancelled":
            self.line_ids.sudo().write({"reserved_serials": False})
            self._transition_state("waiting_return", "verified", reason="Đơn vị vận chuyển đã hủy vận đơn", rule_code="D15")
        return {"type": "ir.actions.client", "tag": "reload"}

    def action_shipping_sync(self):
        return self._shipping_update("sync")

    def action_shipping_fail(self):
        return self._shipping_update("fail")

    def action_shipping_cancel(self):
        return self._shipping_update("cancel")


class PickupDetails(models.TransientModel):
    _inherit = "refund.flow"

    method = fields.Selection(METHODS, string="Phương thức trả hàng",
                              help="Khách tự mang hàng đến, hoặc đặt đơn vị vận chuyển đến lấy.")
    mode = fields.Selection(MODES, compute="_mode")
    pickup_name = fields.Char(string="Người gửi")
    pickup_phone = fields.Char(string="Điện thoại")
    pickup_address = fields.Char(string="Số nhà, đường")
    pickup_ward = fields.Char(string="Phường / xã")
    pickup_province = fields.Char(string="Tỉnh / thành phố")
    grams = fields.Integer(string="Khối lượng (g)")
    length = fields.Integer(string="Dài (cm)")
    width = fields.Integer(string="Rộng (cm)")
    height = fields.Integer(string="Cao (cm)")
    confirm_pickup = fields.Boolean(string="Khách xác nhận địa chỉ lấy hàng trên là đúng và đồng ý đặt đơn vị vận chuyển")

    @api.onchange("pickup_name", "pickup_phone", "pickup_address", "pickup_ward", "pickup_province", "method")
    def _reset_confirmation(self):
        self.confirm_pickup = False

    @api.depends("method", "case_id")
    def _mode(self):
        for row in self:
            row.mode = row.case_id._setting("mode") if row.method == "ghn" else False

    def _shipping_payload(self, client):
        sender = [(v or "").strip() for v in (self.pickup_name, self.pickup_phone,
                  self.pickup_address, self.pickup_ward, self.pickup_province)]
        if not all(sender) or not re.fullmatch(r"(?:0|\+84)\d{9}", sender[1]):
            raise UserError("Nhập đủ địa chỉ và số điện thoại Việt Nam hợp lệ.")
        sizes = [self.length, self.width, self.height]
        if not 0 < self.grams <= 50000 or not all(0 < n <= 200 for n in sizes):
            raise UserError("Kiện hàng phải từ 1 đến 50.000 g và mỗi chiều từ 1 đến 200 cm.")
        config = self.case_id._setting
        dest = {key: config(key) for key in ("to_name", "to_phone", "to_address",
                                              "to_ward_name", "to_province_name")}
        fee = config("payment_type_id")
        if fee not in ("1", "2"):
            raise UserError("Cần cấu hình bên thanh toán phí GHN.")
        return dict(dest, client_order_code=client, from_name=sender[0], from_phone=sender[1],
                    from_address=sender[2], from_ward_name=sender[3], from_province_name=sender[4],
                    is_new_from_address=True, is_new_to_address=True, payment_type_id=int(fee),
                    required_note="KHONGCHOXEMHANG", cod_amount=0, weight=self.grams,
                    length=self.length, width=self.width, height=self.height,
                    service_type_id=5 if self.grams >= 20000 else 2,
                    items=[dict(name=self.product, quantity=self.requested, weight=self.grams,
                                length=self.length, width=self.width, height=self.height)])
