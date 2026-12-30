"""Database cài từ trước: đưa bảng giá VND của cửa hàng mẫu lên làm mặc định."""

from odoo import SUPERUSER_ID, api

from odoo.addons.gocsetup_demo.hooks import _ensure_pricelist


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    _ensure_pricelist(env, env.company, env.ref("base.VND"))
