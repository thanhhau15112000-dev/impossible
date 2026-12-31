"""Cấu hình GHN và Địa chỉ kho nhận cho từng công ty (lưu vào ir.config_parameter).

Bảo mật:
- GHN Token không bao giờ được trả về trình duyệt trong default_get()/read().
- Quản trị Hoàn tiền (group_refund_admin) chỉnh môi trường, bên trả phí và Địa chỉ kho nhận.
- Chỉ Quản trị hệ thống (base.group_system) mới được cập nhật ShopId / GHN Token (write-only).
"""
import uuid

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from .return_shipping import MODES, PAYMENT_TYPES, VN_PHONE_RE, ghn_preview


PUBLIC_PARAM_KEYS = (
    "mode", "payment_type_id",
    "to_name", "to_phone", "to_address", "to_ward_name", "to_province_name",
)


class GhnSettings(models.TransientModel):
    _name = "refund.ghn.settings"
    _description = "Cấu hình vận chuyển GHN và Địa chỉ kho nhận"

    company_id = fields.Many2one(
        "res.company", string="Công ty", required=True, readonly=True,
        default=lambda self: self.env.company,
    )
    mode = fields.Selection(MODES, string="Môi trường", required=True, default="mock")
    payment_type_id = fields.Selection(
        PAYMENT_TYPES, string="Bên trả phí vận chuyển", required=True, default="1",
    )

    # Trạng thái kết nối chỉ đọc — không bao giờ trả Token về client
    has_token = fields.Boolean(string="Đã có token", readonly=True)
    connection_status = fields.Char(string="Trạng thái kết nối", compute="_compute_connection_status")
    configured_shop_id = fields.Char(string="GHN ShopId hiện tại", readonly=True)

    # Chỉ Quản trị hệ thống (base.group_system) mới thấy và gửi khóa mới (write-only)
    update_credentials = fields.Boolean(
        string="Cập nhật ShopId / GHN Token",
        groups="base.group_system",
    )
    new_shop_id = fields.Char(string="ShopId mới", groups="base.group_system")
    new_token = fields.Char(string="GHN Token mới (chỉ ghi)", groups="base.group_system")

    # Địa chỉ kho nhận
    to_name = fields.Char(string="Người nhận tại kho")
    to_phone = fields.Char(string="Điện thoại kho nhận")
    to_province_id = fields.Many2one(
        "res.country.state",
        string="Tỉnh / Thành phố",
        domain="[('country_id.code', '=', 'VN')]",
    )
    to_province_name = fields.Char(string="Tỉnh / Thành phố (tên)")
    to_ward_name = fields.Char(string="Phường / Xã / Đặc khu")
    to_address = fields.Char(string="Số nhà, đường")
    has_vn_wards = fields.Boolean(compute="_compute_has_vn_wards")
    last_check_note = fields.Char(string="Kết quả kiểm tra gần nhất", readonly=True)

    def _compute_display_name(self):
        for row in self:
            row.display_name = "Vận chuyển GHN"

    @api.depends("has_token", "configured_shop_id")
    def _compute_connection_status(self):
        for row in self:
            if row.has_token and row.configured_shop_id:
                row.connection_status = f"Đã kết nối khóa (ShopId {row.configured_shop_id})"
            elif row.configured_shop_id:
                row.connection_status = f"Đã có ShopId {row.configured_shop_id} · Chưa cấu hình Token"
            elif row.has_token:
                row.connection_status = "Đã cấu hình Token · Chưa có ShopId"
            else:
                row.connection_status = "Chưa cấu hình khóa kết nối GHN"

    def _check_admin(self):
        if not self.env.user.has_group("refund_agent.group_refund_admin"):
            raise AccessError("Chỉ Quản trị Hoàn tiền mới được cấu hình GHN.")

    def _is_system(self):
        return self.env.user.has_group("base.group_system")

    def _param_key(self, key):
        return f"refund.ghn.{self.company_id.id or self.env.company.id}.{key}"

    def _stored_param(self, key):
        return (self.env["ir.config_parameter"].sudo().get_param(self._param_key(key)) or "").strip()

    @api.depends("company_id")
    def _compute_has_vn_wards(self):
        available = "gocsetup.vn.ward" in self.env
        for row in self:
            row.has_vn_wards = available

    @api.model
    def default_get(self, fields_list):
        self._check_admin()
        res = super().default_get(fields_list)
        company_id = res.get("company_id") or self.env.company.id
        params = self.env["ir.config_parameter"].sudo()
        for key in PUBLIC_PARAM_KEYS:
            val = (params.get_param(f"refund.ghn.{company_id}.{key}") or "").strip()
            if val and key in self._fields:
                res[key] = val
        # Không trả token thô về trình duyệt — chỉ báo trạng thái đã cấu hình.
        res["configured_shop_id"] = (params.get_param(f"refund.ghn.{company_id}.shop_id") or "").strip() or False
        res["has_token"] = bool((params.get_param(f"refund.ghn.{company_id}.token") or "").strip())
        res.pop("new_token", None)
        res.pop("new_shop_id", None)
        if res.get("mode") not in dict(MODES):
            res["mode"] = "mock"
        if res.get("payment_type_id") not in dict(PAYMENT_TYPES):
            res["payment_type_id"] = "1"
        saved_state_id = params.get_param(f"refund.ghn.{company_id}.to_province_id")
        state = (
            self.env["res.country.state"].browse(int(saved_state_id)).exists()
            if (saved_state_id or "").isdigit()
            else self.env["res.country.state"]
        )
        if not state and res.get("to_province_name"):
            state = self.env["res.country.state"].search([
                ("country_id.code", "=", "VN"),
                ("name", "ilike", res["to_province_name"]),
            ], limit=1)
        if state:
            res["to_province_id"] = state.id
            res["to_province_name"] = state.name
        return res

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su and not self._is_system():
            if any(vals.get(k) for vals in vals_list for k in ("update_credentials", "new_shop_id", "new_token")):
                raise AccessError("Chỉ Quản trị hệ thống mới được thay đổi ShopId hoặc GHN Token.")
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.su and not self._is_system():
            if any(vals.get(k) for k in ("update_credentials", "new_shop_id", "new_token")):
                raise AccessError("Chỉ Quản trị hệ thống mới được thay đổi ShopId hoặc GHN Token.")
        return super().write(vals)

    @api.onchange("to_province_id")
    def _onchange_to_province_id(self):
        new_name = self.to_province_id.name or ""
        if self.to_province_name and self.to_province_name != new_name:
            self.to_ward_name = False
        self.to_province_name = new_name or False
        self.last_check_note = False

    def _effective_province_name(self):
        return (self.to_province_id.name or self.to_province_name or "").strip()

    def _resolve_credentials(self):
        shop_id = self._stored_param("shop_id")
        token = self._stored_param("token")
        updating_creds = False
        if self._is_system() and self.update_credentials:
            raw_shop = (self.new_shop_id or "").strip()
            raw_token = (self.new_token or "").strip()
            if raw_shop:
                shop_id = raw_shop
                updating_creds = True
            if raw_token:
                token = raw_token
                updating_creds = True
        return shop_id, token, updating_creds

    def _validate_local(self, require_credentials=False):
        self._check_admin()
        province = self._effective_province_name()
        addr = {
            "to_name": (self.to_name or "").strip(),
            "to_phone": (self.to_phone or "").strip(),
            "to_address": (self.to_address or "").strip(),
            "to_ward_name": (self.to_ward_name or "").strip(),
            "to_province_name": province,
        }
        missing = [
            label for key, label in (
                ("to_name", "Người nhận tại kho"),
                ("to_phone", "Điện thoại kho nhận"),
                ("to_province_name", "Tỉnh / Thành phố"),
                ("to_ward_name", "Phường / Xã / Đặc khu"),
                ("to_address", "Số nhà, đường"),
            ) if not addr[key]
        ]
        if missing:
            raise UserError("Điền đủ thông tin Địa chỉ kho nhận: " + ", ".join(missing) + ".")
        if not VN_PHONE_RE.fullmatch(addr["to_phone"]):
            raise UserError("Số điện thoại kho nhận phải là số Việt Nam hợp lệ (bắt đầu bằng 0 hoặc +84, đủ 10 số).")
        if self.payment_type_id not in dict(PAYMENT_TYPES):
            raise UserError("Chọn bên trả phí vận chuyển.")
        if self.mode not in dict(MODES):
            raise UserError("Chọn môi trường vận chuyển hợp lệ.")
        shop_id, token, updating_creds = self._resolve_credentials()
        if require_credentials or updating_creds:
            if not shop_id or not shop_id.isdigit() or int(shop_id) <= 0:
                raise UserError("GHN ShopId phải là số nguyên dương (cần Quản trị hệ thống thiết lập).")
            if not token or any(ch.isspace() for ch in token):
                raise UserError("Chưa có GHN Token hợp lệ (cần Quản trị hệ thống thiết lập).")
        return addr, shop_id, token, updating_creds

    def _check_ghn_preview(self, addr, shop_id, token):
        config = {"shop_id": shop_id, "token": token}.get
        payload = {
            "client_order_code": f"CFG-CHECK-{uuid.uuid4().hex[:8].upper()}",
            "from_name": addr["to_name"],
            "from_phone": addr["to_phone"],
            "from_address": addr["to_address"],
            "from_ward_name": addr["to_ward_name"],
            "from_province_name": addr["to_province_name"],
            "to_name": addr["to_name"],
            "to_phone": addr["to_phone"],
            "to_address": addr["to_address"],
            "to_ward_name": addr["to_ward_name"],
            "to_province_name": addr["to_province_name"],
            "is_new_from_address": True,
            "is_new_to_address": True,
            "payment_type_id": int(self.payment_type_id),
            "required_note": "KHONGCHOXEMHANG",
            "cod_amount": 0,
            "weight": 500,
            "length": 10,
            "width": 10,
            "height": 10,
            "service_type_id": 2,
            "items": [{"name": "Kiem tra dia chi kho", "quantity": 1, "weight": 500, "length": 10, "width": 10, "height": 10}],
        }
        return ghn_preview(config, payload)

    def _notify(self, title, message, kind="success"):
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {"title": title, "message": message, "type": kind, "sticky": False},
        }

    def action_check_ghn(self):
        self.ensure_one()
        addr, shop_id, token, _updating = self._validate_local(require_credentials=True)
        fee = self._check_ghn_preview(addr, shop_id, token)
        fee_text = f" (phí mẫu nội tỉnh: {fee:,}đ)".replace(",", ".") if fee is not None else ""
        self.last_check_note = f"Hợp lệ với GHN Staging{fee_text}"
        return self._notify("Kiểm tra GHN thành công", f"Địa chỉ kho nhận hợp lệ với GHN staging{fee_text}.")

    def action_save(self):
        self.ensure_one()
        is_sandbox = self.mode == "sandbox"
        addr, shop_id, token, updating_creds = self._validate_local(require_credentials=is_sandbox)
        note = "Đã lưu cấu hình mô phỏng (chưa kiểm tra live với GHN)."
        if is_sandbox:
            fee = self._check_ghn_preview(addr, shop_id, token)
            fee_text = f" · phí mẫu nội tỉnh {fee:,}đ".replace(",", ".") if fee is not None else ""
            note = f"Đã xác thực với GHN Staging{fee_text}"
        params = self.env["ir.config_parameter"].sudo()
        values = {
            "mode": self.mode,
            "payment_type_id": self.payment_type_id,
            "to_province_id": str(self.to_province_id.id or ""),
            **addr,
        }
        if updating_creds and self._is_system():
            values["shop_id"] = shop_id
            values["token"] = token
        for key, value in values.items():
            params.set_param(self._param_key(key), value)
        # Xóa ngay khóa tạm khỏi bản ghi wizard sau khi lưu.
        self.sudo().write({
            "configured_shop_id": shop_id or False,
            "has_token": bool(token),
            "last_check_note": note,
            **({"new_token": False, "new_shop_id": False, "update_credentials": False} if self._is_system() else {}),
        })
        return self._notify("Đã lưu cấu hình GHN", note)
