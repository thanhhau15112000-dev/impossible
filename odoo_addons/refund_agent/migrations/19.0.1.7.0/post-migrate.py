"""Giao việc cần làm cho các Ticket đang mở từ trước khi có chức năng này."""

from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    env["refund.case"].search([("state", "not in", ("closed", "cancelled"))])._sync_role_activities()
