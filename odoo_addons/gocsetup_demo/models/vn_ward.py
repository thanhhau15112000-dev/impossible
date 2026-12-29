"""Model đơn vị hành chính cấp xã/phường/đặc khu Việt Nam theo cấu trúc 2 cấp 2025."""

import json
from pathlib import Path

from odoo import api, fields, models

WARDS_JSON_PATH = Path(__file__).resolve().parent.parent / "data" / "vn_wards_2025.json"


class VnWard(models.Model):
    _name = "gocsetup.vn.ward"
    _description = "Phường / Xã / Đặc khu Việt Nam (2025)"
    _order = "name, code"

    code = fields.Char(string="Mã phường/xã", required=True, index=True)
    name = fields.Char(string="Tên phường/xã/đặc khu", required=True, index=True)
    state_id = fields.Many2one(
        "res.country.state",
        string="Tỉnh / Thành phố",
        required=True,
        index=True,
        ondelete="cascade",
    )

    _code_uniq = models.Constraint(
        "unique(code)",
        "Mã phường/xã phải là duy nhất.",
    )

    @api.model
    def _load_vn_wards_2025(self) -> int:
        """Nạp idempotent 3.321 phường/xã/đặc khu gắn với 34 res.country.state VN."""
        vn_country = self.env.ref("base.vn", raise_if_not_found=False)
        if not vn_country or not WARDS_JSON_PATH.is_file():
            return 0

        data = json.loads(WARDS_JSON_PATH.read_text(encoding="utf-8"))
        states = self.env["res.country.state"].sudo().search(
            [("country_id", "=", vn_country.id)]
        )
        state_by_code = {state.code: state.id for state in states}

        WardSudo = self.sudo()
        existing_by_code = {
            row["code"]: (row["id"], row["name"], row["state_id"][0])
            for row in WardSudo.search_read([], ["code", "name", "state_id"])
        }

        to_create = []
        for state_code, wards in data.items():
            state_id = state_by_code.get(state_code)
            if not state_id:
                continue
            for ward in wards:
                code = str(ward["code"]).strip()
                name = str(ward["name"]).strip()
                existing = existing_by_code.get(code)
                if not existing:
                    to_create.append(
                        {"code": code, "name": name, "state_id": state_id}
                    )
                elif existing[1] != name or existing[2] != state_id:
                    WardSudo.browse(existing[0]).write(
                        {"name": name, "state_id": state_id}
                    )

        if to_create:
            WardSudo.create(to_create)
        return len(to_create)
