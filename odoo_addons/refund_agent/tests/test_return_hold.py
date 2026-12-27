"""Kiểm thử khóa dòng đơn, giữ số lượng và chặn trùng sê-ri (H10-A, T05)."""

from typing import Any

from psycopg2.errors import LockNotAvailable, SerializationFailure

from odoo import SUPERUSER_ID, Command, api, fields
from odoo.exceptions import UserError
from odoo.modules.registry import Registry
from odoo.tests import BaseCase, TransactionCase, get_db_name, new_test_user, tagged
from odoo.tools import mute_logger

from ..services import read_order_lines
from ..wizard.return_flow import lock_source_lines

STAFF = "base.group_user,sales_team.group_sale_salesman_all_leads,refund_agent.group_refund_intake"


def make_order(env: Any, partner: Any, product: Any, quantity: int) -> Any:
    currency = env.ref("base.VND")
    currency.active = True
    return env["sale.order"].create({
        "partner_id": partner.id,
        "pricelist_id": env["product.pricelist"].create({"name": "VND T05", "currency_id": currency.id}).id,
        "order_line": [Command.create({
            "product_id": product.id, "product_uom_qty": quantity, "price_unit": 100000,
            "tax_ids": [Command.clear()],
        })],
    })


def make_draft(env: Any, line: Any, quantity: int = 1) -> Any:
    return env["refund.case"].create({"line_vals": {
        "sale_line_id": line.id, "requested_qty": quantity, "reason_code": "damaged",
    }})


@tagged("post_install", "-at_install")
class TestTwoSessions(BaseCase):
    """Hai phiên thật trên hai kết nối, nên phải ghi dữ liệu thật rồi tự dọn."""

    def setUp(self) -> None:
        super().setUp()
        self.registry = Registry(get_db_name())
        with self.registry.cursor() as cr:
            env = self._env(cr)
            intake = env.ref("refund_agent.group_refund_intake")
            self.grant = intake not in env.user.group_ids
            env.user.group_ids |= intake
            # Dịch vụ không sinh phiếu kho nên dọn lại được sau khi thử.
            product = env["product.product"].create({"name": "Chuột T05", "type": "service"})
            partner = env["res.partner"].create({"name": "Khách T05"})
            orders = env["sale.order"]
            for _ in range(2):
                order = make_order(env, partner, product, 3)
                order.action_confirm()
                order.order_line.qty_delivered = 3
                orders |= order
            self.lines = orders.order_line.ids
            self.orders = orders.ids
            cases = env["refund.case"]
            for index, quantity in ((0, 2), (0, 2), (1, 2)):
                cases |= make_draft(env, orders[index].order_line, quantity)
            self.case_ids = cases.ids
            self.others = [("product.template", product.product_tmpl_id.ids), ("res.partner", partner.ids),
                           ("product.pricelist", orders.pricelist_id.ids)]
        self.addCleanup(self._clean)

    def _env(self, cr: Any) -> Any:
        return api.Environment(cr, SUPERUSER_ID, {})

    def _clean(self) -> None:
        with self.registry.cursor() as cr:
            env = self._env(cr)
            cases = env["refund.case"].browse(self.case_ids)
            cases.event_ids.unlink()
            cases.unlink()
            orders = env["sale.order"].browse(self.orders)
            orders._action_cancel()
            orders.unlink()
            for model, ids in self.others:
                env[model].browse(ids).unlink()
            if self.grant:
                env.user.group_ids -= env.ref("refund_agent.group_refund_intake")

    def _case(self, cr: Any, index: int) -> Any:
        """Ticket 0 và 1 cùng một dòng đơn, Ticket 2 thuộc đơn khác."""
        return self._env(cr)["refund.case"].browse(self.case_ids[index])

    def _verify(self, cr: Any, index: int) -> None:
        case = self._case(cr, index)
        case._mark_order_verified(case._otp_order(), fields.Datetime.now())
        case.env.flush_all()

    def test_only_one_request_gets_the_last_units(self) -> None:
        """P0-03: mua 3, hai người cùng yêu cầu 2 thì chỉ một người giữ được."""
        with self.registry.cursor() as first, self.registry.cursor() as second:
            # Người sau đã đọc số lượng cũ trước khi người đầu lưu.
            self._case(second, 1).line_ids.requested_qty
            self._verify(first, 0)
            second.execute("SET LOCAL lock_timeout = '300ms'")
            with mute_logger("odoo.sql_db"), self.assertRaises(LockNotAvailable):
                self._verify(second, 1)
            second.rollback()

            self._case(second, 1).line_ids.requested_qty
            first.commit()
            # Odoo gặp lỗi này sẽ tự chạy lại yêu cầu, không dùng số cũ.
            with mute_logger("odoo.sql_db"), self.assertRaises(SerializationFailure):
                self._verify(second, 1)
            second.rollback()
            with self.assertRaisesRegex(UserError, "yêu cầu trả khác"):
                self._verify(second, 1)
            second.rollback()
            self.assertEqual(self._case(second, 1).state, "draft")

    def test_other_order_is_not_blocked(self) -> None:
        """Hai đơn khác nhau thì không ai chờ ai."""
        with self.registry.cursor() as first, self.registry.cursor() as second:
            self._verify(first, 0)
            second.execute("SET LOCAL lock_timeout = '300ms'")
            self._verify(second, 2)

    def test_failed_session_releases_the_line(self) -> None:
        """Phiên đầu lỗi thì khóa được nhả, người sau làm tiếp."""
        with self.registry.cursor() as first, self.registry.cursor() as second:
            self._verify(first, 0)
            first.rollback()
            second.execute("SET LOCAL lock_timeout = '300ms'")
            self._verify(second, 1)

    def test_raising_quantity_locks_the_line(self) -> None:
        """Hai Ticket đang giữ 1 chiếc cùng sửa lên 2 thì chỉ một bên được, vì chỉ mua 3."""
        with self.registry.cursor() as cr:
            for index in (0, 1):
                self._case(cr, index).line_ids.requested_qty = 1
                self._verify(cr, index)

        def correct(cr: Any, index: int) -> None:
            case = self._case(cr, index)
            line = case.line_ids
            line.apply_correction(case.version, {"requested_qty": 1}, {"requested_qty": 2}, "Khách trả thêm")
            case.env.flush_all()

        with self.registry.cursor() as first, self.registry.cursor() as second:
            self._case(second, 1).line_ids.requested_qty
            correct(first, 0)
            first.commit()
            with mute_logger("odoo.sql_db"), self.assertRaises(SerializationFailure):
                correct(second, 1)
            second.rollback()
            with self.assertRaisesRegex(UserError, "vượt mức"):
                correct(second, 1)
            second.rollback()
            env = self._env(second)
            item = read_order_lines(env["refund.order.source"]._session(), "sales", self.orders[0])[0]
            self.assertEqual(item.held_qty, 3)

    def test_shared_lock_waits(self) -> None:
        with self.registry.cursor() as first, self.registry.cursor() as second:
            lock_source_lines(first, "sales", self.lines[:1])
            second.execute("SET LOCAL lock_timeout = '300ms'")
            lock_source_lines(second, "sales", self.lines[1:])
            with mute_logger("odoo.sql_db"), self.assertRaises(LockNotAvailable):
                lock_source_lines(second, "sales", self.lines[:1])
            second.rollback()


@tagged("post_install", "-at_install")
class TestHoldOnTicket(TransactionCase):
    """Nhân viên làm qua hộp thoại thật, hàng có phiếu giao và sê-ri thật."""

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls.staff = new_test_user(cls.env, "t05_staff", STAFF + ",stock.group_stock_user")
        cls.approver = new_test_user(cls.env, "t05_approver", "base.group_user,refund_agent.group_refund_approval")
        cls.partner = cls.env["res.partner"].create({"name": "Khách T05", "email": "t05@localhost.test"})
        cls.product = cls.env["product.product"].create({
            "name": "Bàn phím T05", "is_storable": True, "tracking": "serial",
        })
        cls.lots = cls.env["stock.lot"].create([
            {"name": name, "product_id": cls.product.id} for name in ("SN001", "SN002", "SN003")
        ])
        cls.stock = cls.env["stock.warehouse"].search([("company_id", "=", cls.env.company.id)], limit=1).lot_stock_id
        cls.line = cls._sell(cls.lots[:2])

    @classmethod
    def _sell(cls, lots: Any) -> Any:
        """Bán và giao đúng các sê-ri này."""
        for lot in lots:
            cls.env["stock.quant"]._update_available_quantity(cls.product, cls.stock, 1, lot_id=lot)
        order = make_order(cls.env, cls.partner, cls.product, len(lots))
        order.action_confirm()
        move = order.picking_ids.move_ids
        move.move_line_ids = [Command.clear()] + [Command.create({
            "product_id": cls.product.id, "product_uom_id": move.product_uom.id, "quantity": 1,
            "lot_id": lot.id, "location_id": move.location_id.id, "location_dest_id": move.location_dest_id.id,
        }) for lot in lots]
        move.picked = True
        order.picking_ids.with_context(skip_sms=True, skip_backorder=True).button_validate()
        assert order.picking_ids.state == "done"
        return order.order_line

    def _verified(self, line: Any = None, quantity: int = 1) -> Any:
        line = line or self.line
        case = make_draft(self.env, line, quantity)
        case._mark_order_verified(line.order_id, fields.Datetime.now())
        return case

    def _dialog(self, case: Any, lots: Any = None) -> Any:
        return self.env["refund.flow"].with_user(self.staff).create({
            "case_id": case.id, "step": "reserve", "revision": case.version, "method": "counter",
            "selected_lots": [Command.set(lots.ids if lots else [])],
        })

    def _reserve(self, case: Any, lots: Any = None) -> Any:
        self._dialog(case, lots).action_apply()
        return case

    def _cancel(self, case: Any) -> None:
        self.env["refund.flow"].with_user(self.staff).create({
            "case_id": case.id, "step": "cancel", "revision": case.version, "decision_note": "Tạo nhầm",
        }).action_apply()

    def test_taken_serial_names_the_open_ticket(self) -> None:
        """P0-04: hai hộp thoại cùng chọn SN001, người sau được báo mã Ticket, không bị đổi sang SN002."""
        first, second = self._verified(), self._verified()
        late = self._dialog(second, self.lots[0])
        self._reserve(first, self.lots[0])
        with self.assertRaisesRegex(UserError, f"SN001 đang thuộc Ticket {first.name}"):
            late.action_apply()
        self.assertFalse(second.line_id.reserved_serials)
        self.assertEqual(second.state, "verified")
        # Hộp thoại mở lại thì thấy ngay sê-ri nào đang bận.
        self.assertIn(first.name, self._dialog(second).taken_note)
        # Chiếc khác của cùng sản phẩm vẫn trả được.
        self._reserve(second, self.lots[1])
        self.assertEqual(second.line_id.reserved_serials, "SN002")
        self.assertEqual(second.state, "waiting_return")

    def test_cancel_frees_the_serial(self) -> None:
        first = self._reserve(self._verified(), self.lots[0])
        self._cancel(first)
        again = self._verified()
        self.assertFalse(self._dialog(again).taken_note)
        self._reserve(again, self.lots[0])
        self.assertEqual(again.line_id.reserved_serials, "SN001")

    def test_resold_serial_can_be_returned(self) -> None:
        """Shop đã nhận SN001 rồi bán lại: đơn mới vẫn trả được dù Ticket cũ chưa đóng."""
        first = self._reserve(self._verified(), self.lots[0])
        first.sudo()._validate_receipt()
        self.assertEqual(first.return_picking_id.state, "done")
        second = self._verified(self._sell(self.lots[0]))
        self.assertFalse(self._dialog(second).taken_note)
        self._reserve(second)
        self.assertEqual(second.line_id.reserved_serials, "SN001")

    def test_remaining_quantity_on_ticket(self) -> None:
        """Nháp chưa giữ, xác minh thì giữ, hủy thì trả lại đúng số."""
        draft = make_draft(self.env, self.line)
        self.assertIn("đã mua 2, còn trả được 2", draft.remaining_info)
        case = self._verified()
        for user in (self.staff, self.approver):
            draft.invalidate_recordset()
            self.assertIn("còn trả được 1", draft.with_user(user).remaining_info)
        self._cancel(case)
        draft.invalidate_recordset()
        self.assertIn("còn trả được 2", draft.remaining_info)
        undelivered = make_order(self.env, self.partner, self.product, 1)
        undelivered.action_confirm()
        self.assertIn("chưa xác nhận giao hàng", make_draft(self.env, undelivered.order_line).remaining_info)

    def test_fee_is_not_offered_for_return(self) -> None:
        """Phí giao hàng nằm trong đơn nhưng không hiện để chọn trả."""
        fee = self.env["product.product"].create({"name": "Phí giao hàng", "type": "service"})
        order = self.line.order_id
        self.env["sale.order.line"].create({"order_id": order.id, "product_id": fee.id, "qty_delivered": 1})
        lookup = self.env["refund.order.lookup"].with_user(self.staff).create({
            "matched_by": "order_code", "query": order.name,
        })
        lookup._open_products(self.env["refund.order.lookup.line"].with_user(self.staff).create({
            "lookup_id": lookup.id, "source": "sales", "order_id": order.id,
        }))
        self.assertEqual(lookup.product_ids.mapped("order_line_id"), self.line.ids)
