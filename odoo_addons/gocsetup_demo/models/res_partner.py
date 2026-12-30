"""Mở rộng res.partner hỗ trợ dropdown Tỉnh/TP -> Phường/Xã Việt Nam (2 cấp 2025)."""

from odoo import api, fields, models
from odoo.exceptions import ValidationError


class ResPartner(models.Model):
    _inherit = "res.partner"

    vn_ward_id = fields.Many2one(
        "gocsetup.vn.ward",
        string="Phường / Xã / Đặc khu",
        index=True,
        ondelete="set null",
    )
    is_vn_address = fields.Boolean(
        string="Là địa chỉ Việt Nam",
        compute="_compute_is_vn_address",
    )

    @api.depends("country_id", "company_id.country_id")
    def _compute_is_vn_address(self) -> None:
        for partner in self:
            effective_country = (
                partner.country_id or (partner.company_id or self.env.company).country_id
            )
            partner.is_vn_address = bool(effective_country and effective_country.code == "VN")

    @api.constrains("vn_ward_id", "state_id")
    def _check_vn_ward_matches_state(self) -> None:
        for partner in self:
            if (
                partner.vn_ward_id
                and partner.state_id
                and partner.vn_ward_id.state_id != partner.state_id
            ):
                raise ValidationError(
                    "Phường/Xã đã chọn không thuộc Tỉnh/Thành phố hiện tại."
                )

    @api.model
    def _get_frontend_writable_fields(self):
        writable = super()._get_frontend_writable_fields()
        writable.add("vn_ward_id")
        return writable

    @api.onchange("country_id")
    def _onchange_country_id_vn(self) -> None:
        if self.country_id and self.country_id.code != "VN":
            self.vn_ward_id = False

    @api.onchange("state_id")
    def _onchange_state_id_vn(self) -> None:
        if self.vn_ward_id and self.vn_ward_id.state_id != self.state_id:
            self.vn_ward_id = False
            self.city = False

    @api.onchange("vn_ward_id")
    def _onchange_vn_ward_id(self) -> None:
        if self.vn_ward_id:
            self.city = self.vn_ward_id.name
            if self.state_id != self.vn_ward_id.state_id:
                self.state_id = self.vn_ward_id.state_id
            if not self.country_id and self.vn_ward_id.state_id.country_id:
                self.country_id = self.vn_ward_id.state_id.country_id

    @api.model
    def _vn_country(self):
        return self.env.ref("base.vn", raise_if_not_found=False)

    def _sync_vn_ward_vals(self, vals: dict, existing=None) -> dict:
        """Giữ đồng bộ hai chiều giữa vn_ward_id và city/state_id mà không làm mất city cũ."""
        if not any(k in vals for k in ("vn_ward_id", "city", "state_id", "country_id")):
            return vals

        result = dict(vals)
        vn_country = self._vn_country()
        WardSudo = self.env["gocsetup.vn.ward"].sudo()

        country_id = (
            result["country_id"]
            if "country_id" in result
            else (existing.country_id.id if existing else False)
        )
        state_id = (
            result["state_id"]
            if "state_id" in result
            else (existing.state_id.id if existing else False)
        )
        city = (
            result["city"]
            if "city" in result
            else (existing.city if existing else False)
        )

        # Đổi sang quốc gia khác Việt Nam -> bỏ liên kết phường/xã VN, giữ nguyên city tự nhập.
        if country_id and vn_country and country_id != vn_country.id:
            if "vn_ward_id" in result or (existing and existing.vn_ward_id):
                result["vn_ward_id"] = False
            return result

        # Nếu chọn trực tiếp vn_ward_id -> tự điền city và state_id (+ country VN nếu trống).
        if "vn_ward_id" in result and result["vn_ward_id"]:
            ward = WardSudo.browse(int(result["vn_ward_id"])).exists()
            if ward:
                if "city" not in result or not result["city"]:
                    result["city"] = ward.name
                if not state_id:
                    result["state_id"] = ward.state_id.id
                    state_id = ward.state_id.id
                if not country_id and vn_country:
                    result["country_id"] = vn_country.id
                return result
            result["vn_ward_id"] = False

        # Nếu không truyền vn_ward_id nhưng có state_id + city (VD: submit từ portal/checkout),
        # tự liên kết vào ward khớp tên trong đúng tỉnh/thành.
        is_vn = bool(vn_country and country_id == vn_country.id)
        if not is_vn and not country_id and state_id and vn_country:
            state_rec = self.env["res.country.state"].sudo().browse(int(state_id)).exists()
            is_vn = bool(state_rec and state_rec.country_id.id == vn_country.id)
        if is_vn and state_id and city:
            ward = WardSudo.search(
                [("state_id", "=", int(state_id)), ("name", "=", str(city).strip())],
                limit=1,
            )
            result["vn_ward_id"] = ward.id if ward else False
        elif existing and existing.vn_ward_id:
            # Nếu đổi tỉnh hoặc đổi city khác với ward hiện tại -> xóa liên kết ward cũ để không lệch.
            if (
                ("state_id" in result and existing.vn_ward_id.state_id.id != state_id)
                or ("city" in result and existing.vn_ward_id.name != (city or "").strip())
            ):
                result["vn_ward_id"] = False

        return result

    @api.model_create_multi
    def create(self, vals_list):
        synced = [self._sync_vn_ward_vals(vals) for vals in vals_list]
        return super().create(synced)

    def write(self, vals):
        if len(self) == 1:
            return super().write(self._sync_vn_ward_vals(vals, existing=self))
        if not any(k in vals for k in ("vn_ward_id", "city", "state_id", "country_id")):
            return super().write(vals)
        res = True
        for partner in self:
            res = super(ResPartner, partner).write(
                self._sync_vn_ward_vals(vals, existing=partner)
            ) and res
        return res
