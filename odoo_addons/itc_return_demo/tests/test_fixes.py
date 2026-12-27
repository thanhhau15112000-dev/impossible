from io import BytesIO
from types import SimpleNamespace

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged

from odoo.addons.refund_agent.services import read_order_snapshot
from odoo.addons.refund_agent.wizard.return_flow import clean_reasons

from ..portal import IMAGE_BYTES, read_evidence

PNG = b"\x89PNG\r\n\x1a\n"


def upload(name, data):
    return SimpleNamespace(filename=name, read=BytesIO(data).read)


@tagged("post_install", "-at_install")
class TestReturnFixes(TransactionCase):
    def test_evidence_checked_by_content(self):
        files = read_evidence([upload("a.png", PNG), upload("b.mp4", b"0000ftypisom")])
        self.assertEqual([kind for _, _, kind in files], ["image/png", "video/mp4"])
        for bad in ([upload("a.jpg", b"<html>")], [upload("a.heic", b"0000ftypheic")],
                    [upload("big.png", PNG + b"0" * IMAGE_BYTES)],
                    [upload(f"{i}.png", PNG) for i in range(7)],
                    [upload(f"{i}.mp4", b"0000ftypisom") for i in range(2)]):
            with self.assertRaises(UserError):
                read_evidence(bad)
        self.assertEqual(read_evidence([upload("", b"")]), [])

    def test_reasons_hide_internal_codes(self):
        text = "D31 · Có thể xét 2 chiếc.\nD12a · Ngày 1, hạn 7 ngày.\nD11a · Nhóm hàng: thuong\nTình trạng niêm phong: broken"
        self.assertEqual(clean_reasons(text), ["Ngày 1, hạn 7 ngày.", "Niêm phong · Đã mở"])

    def test_new_ticket_refunds_by_bank_transfer(self):
        self.assertEqual(self.env["refund.case"].default_get(["refund_method"])["refund_method"], "bank_transfer")

    def test_inspector_receipt_links_stock_return(self):
        inspector = self.env["res.users"].with_context(no_reset_password=True).create({
            "name": "Kiểm hàng thử", "login": "inspector_receipt_test",
            "group_ids": [Command.set([self.env.ref(name).id for name in (
                "base.group_user", "refund_agent.group_refund_inspection",
                "sales_team.group_sale_salesman", "stock.group_stock_user",
            )])],
        })
        product = self.env["product.product"].create({"name": "Chuột thử", "is_storable": True})
        partner = self.env["res.partner"].create({"name": "Khách thử", "email": "khach@localhost.test"})
        currency = self.env.ref("base.VND")
        currency.active = True
        pricelist = self.env["product.pricelist"].create({"name": "VND thử", "currency_id": currency.id})
        order = self.env["sale.order"].create({"partner_id": partner.id, "pricelist_id": pricelist.id, "order_line": [Command.create({
            "product_id": product.id, "product_uom_qty": 1, "price_unit": 100000,
        })]})
        order.user_id = self.env.ref("base.user_admin")
        order.action_confirm()
        self.assertFalse(order.with_user(inspector).has_access("read"))
        order.picking_ids.move_ids.write({"quantity": 1, "picked": True})
        order.picking_ids.with_context(skip_sms=True, skip_backorder=True).button_validate()
        case = self.env["refund.case"].create({"line_vals": {
            "sale_line_id": order.order_line.id, "requested_qty": 1, "reason_code": "damaged",
        }})
        case._mark_order_verified(order, fields.Datetime.now())
        case._transition_state("verified", "waiting_return")
        self.env["refund.flow"].with_user(inspector).create({
            "case_id": case.id, "step": "receive", "revision": case.version, "quantity": 1,
        }).action_apply()
        self.assertEqual(case.state, "received")
        self.assertEqual(case.line_id.return_move_id, case.return_picking_id.move_ids)
        event = case.event_ids.filtered(lambda e: '"return_move_id"' in (e.changes or ""))
        self.assertEqual(event.audit_stage, 1)
        item = read_order_snapshot(self.env["refund.order.source"]._session(), "sales", order.id).lines[0]
        self.assertEqual((item.returned_qty, item.held_qty), (0, 1))

        ticket = case.with_user(inspector)
        self.assertEqual(ticket.flow_order, order.name)
        self.assertEqual(ticket.action_flow()["context"]["default_step"], "inspect")
        values = {
            "case_id": case.id, "step": "inspect", "revision": case.version,
            "condition": "khong_loi", "seal": "broken", "complete": True,
            "account_logout_status": "logged_out",
            "missing_accessory_count": 1, "missing_accessories": "Cáp",
        }
        with self.assertRaises(AccessError):
            self.env["refund.flow"].with_user(self.env.ref("base.public_user")).create(values).action_apply()
        wizard = self.env["refund.flow"].with_user(inspector).create(values)
        with self.assertRaisesRegex(UserError, "đối chiếu lại đơn gốc"), self.env.cr.savepoint():
            case.verification_ref = "WRONG"
            wizard.revision = case.version
            wizard.action_apply()
        wizard.action_apply()
        self.assertEqual(case.state, "inspected")
        self.assertEqual(case.line_id.inspected_by_id, inspector)
        self.assertEqual(case.line_id.missing_accessory_count, 1)
        self.assertFalse(order.with_user(inspector).has_access("read"))
