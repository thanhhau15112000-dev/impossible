"""Kiểm thử chọn đơn, chọn sản phẩm và tạo Ticket từ màn hình tra cứu (T02.2)."""

from typing import Any
from unittest.mock import patch

from odoo import fields
from odoo.exceptions import UserError
from odoo.tests import TransactionCase, new_test_user, tagged

from ..services import refund_services
from ..services.contracts import (
    NotFoundError,
    OrderLineData,
    OrderLineRef,
    PermissionDeniedError,
    ValidationError,
)


@tagged("post_install", "-at_install")
class TestOrderToTicket(TransactionCase):
    """Dùng dòng bán thật trong Odoo, riêng phần đọc dòng (H05-A) là hàm giả."""

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls.partner = cls.env["res.partner"].create({"name": "Nguyễn Văn An", "phone": "0901234567"})
        cls.mouse = cls.env["product.product"].create({"name": "Chuột", "list_price": 450000})
        # Đơn có hai dòng cùng một con chuột nhưng khác giá.
        cls.sale = cls.env["sale.order"].create({
            "name": "T022-SO001",
            "partner_id": cls.partner.id,
            "order_line": [
                fields.Command.create(
                    {"product_id": cls.mouse.id, "product_uom_qty": 2, "price_unit": price}
                )
                for price in (450000, 390000)
            ],
        })
        cls.sale.action_confirm()
        cls.first, cls.second = cls.sale.order_line

        config = cls.env["pos.config"].create({"name": "Quầy T02.2", "company_id": cls.env.company.id})
        session = cls.env["pos.session"].create({"config_id": config.id, "user_id": cls.env.uid})
        cls.pos = cls.env["pos.order"].create({
            "name": "T022-POS001",
            "session_id": session.id,
            "partner_id": cls.partner.id,
            "state": "paid",
            "amount_tax": 0,
            "amount_total": 450000,
            "amount_paid": 450000,
            "amount_return": 0,
            "lines": [fields.Command.create({
                "product_id": cls.mouse.id,
                "qty": 1,
                "price_unit": 450000,
                "price_subtotal": 450000,
                "price_subtotal_incl": 450000,
            })],
        })
        cls.staff = new_test_user(
            cls.env,
            login="t022_staff",
            groups="base.group_user,refund_agent.group_refund_intake,"
            "sales_team.group_sale_salesman_all_leads,point_of_sale.group_pos_user",
        )

    def setUp(self) -> None:
        super().setUp()
        # Số đã trả theo ID dòng Sales, từng test tự đổi.
        self.returned: dict[int, int] = {}
        # Số đã giao theo ID dòng, không ghi thì là chưa rõ.
        self.delivered: dict[int, int] = {}
        self.real_read_order_lines = refund_services.read_order_lines
        reader = patch.object(refund_services, "read_order_lines", side_effect=self._fake_lines)
        self.reader = reader.start()
        self.addCleanup(reader.stop)

    def _fake_lines(self, session: Any, source: str, order_id: int) -> tuple[OrderLineData, ...]:
        """Thay cho H05-A: trả các dòng của hai đơn mẫu."""
        order, lines = (
            (self.sale, self.sale.order_line) if source == "sales" else (self.pos, self.pos.lines)
        )
        self.assertEqual((session.company_id, order_id), (self.env.company.id, order.id))
        return tuple(
            OrderLineData(
                line_ref=OrderLineRef(source, order.id, line.id),
                order_name=order.name,
                product_code="SP25",
                product_name="Chuột",
                ordered_qty=int(line.product_uom_qty if source == "sales" else line.qty),
                delivered_qty=self.delivered.get(line.id),
                returned_qty=self.returned.get(line.id, 0),
                held_qty=0,
                net_paid_amount=int(line.price_unit) if source == "sales" else None,
                amount_status="known" if source == "sales" else "unknown",
            )
            for line in lines
        )

    def _open(self, code: str = "T022-SO001") -> Any:
        """Tìm đơn rồi bấm Chọn, như nhân viên làm trên màn hình."""
        lookup = self.env["refund.order.lookup"].with_user(self.staff).create(
            {"query": code, "matched_by": "order_code"}
        )
        lookup.action_search()
        lookup.line_ids.action_select()
        return lookup

    def _create(self, lookup: Any) -> Any:
        """Bấm Tạo Ticket và trả về các Ticket được mở ra."""
        action = lookup.action_create_tickets()
        self.assertEqual(action["res_model"], "refund.case")
        cases = self.env["refund.case"]
        return cases.browse(action["res_id"]) if "res_id" in action else cases.search(action["domain"])

    def test_products_are_listed(self) -> None:
        """Bấm Chọn thì hiện đủ dòng, đúng giá từng dòng, tên khách vẫn che."""
        self.returned = {self.first.id: 1}
        lookup = self._open()
        self.assertEqual(lookup.selected_name, "T022-SO001")
        self.assertEqual(lookup.selected_customer, "N*** V*** A***")
        self.assertEqual(
            [(p.order_line_id, p.paid_amount, p.available_qty) for p in lookup.product_ids],
            [(self.first.id, "450.000 ₫", 1), (self.second.id, "390.000 ₫", 2)],
        )
        self.assertEqual(self._open("T022-POS001").product_ids.paid_amount, "Chưa rõ")

    def test_only_delivered_products_can_be_returned(self) -> None:
        """Mua 2 mới giao 1 thì trả tối đa 1, dòng chưa giao thì báo hướng dẫn hủy đơn."""
        self.delivered = {self.first.id: 1, self.second.id: 0}
        lookup = self._open()
        self.assertEqual(
            [(p.delivered_qty, p.available_qty) for p in lookup.product_ids], [("1", 1), ("0", 0)]
        )
        for product, message in zip(lookup.product_ids, ("từ 1 đến 1", "hủy đơn"), strict=True):
            lookup.product_ids.chosen = False
            product.write({"chosen": True, "return_qty": 2, "reason_code": "damaged"})
            with self.assertRaisesRegex(UserError, message):
                lookup.action_create_tickets()
        self.assertEqual(self._open("T022-POS001").product_ids.delivered_qty, "Chưa rõ")

    def test_real_reader_opens_order(self) -> None:
        """Dùng phần đọc đơn thật của H05: bấm Chọn mở được đơn và tạo được Ticket."""
        if "refund.order.source" not in self.env:
            self.skipTest("Chưa có phần đọc đơn H05.")
        self.reader.side_effect = self.real_read_order_lines
        vnd = self.env.ref("base.VND")
        vnd.active = True
        pricelist = self.env["product.pricelist"].create({"name": "VND", "currency_id": vnd.id})
        order = self.env["sale.order"].create({
            "name": "T022-SO002",
            "partner_id": self.partner.id,
            "pricelist_id": pricelist.id,
            "order_line": [fields.Command.create({
                "product_id": self.mouse.id,
                "product_uom_qty": 2,
                "price_unit": 400000,
                "tax_ids": [fields.Command.clear()],
            })],
        })
        order.action_confirm()
        # Chưa giao thì chưa trả được, giao xong mới tạo Ticket.
        self.assertEqual(self._open("T022-SO002").product_ids.available_qty, 0)
        order.picking_ids.move_ids.write({"quantity": 2, "picked": True})
        order.picking_ids._action_done()
        lookup = self._open("T022-SO002")
        self.assertEqual((lookup.product_ids.delivered_qty, lookup.product_ids.available_qty), ("2", 2))
        self.assertEqual(lookup.product_ids.paid_amount, "800.000 ₫")
        lookup.product_ids.write({"chosen": True, "reason_code": "damaged"})
        self.assertEqual(self._create(lookup).line_id.sale_line_id, order.order_line)

    def test_unreadable_quantity_is_explained(self) -> None:
        """H05 báo dữ liệu cần đối chiếu thì hiện đúng câu đó, không văng lỗi."""
        self.reader.side_effect = ValidationError("Cần đối chiếu phiếu trả.")
        with self.assertRaisesRegex(UserError, "Cần đối chiếu phiếu trả"):
            self._open()

    def test_second_line_of_same_product(self) -> None:
        """P0-02: chọn dòng thứ hai thì Ticket gắn đúng dòng thứ hai."""
        lookup = self._open()
        lookup.product_ids[1].write(
            {"chosen": True, "return_qty": 2, "reason_code": "damaged", "customer_note": "Liệt nút"}
        )
        case = self._create(lookup)
        self.assertEqual(case.line_id.sale_line_id, self.second)
        self.assertFalse(case.line_id.pos_line_id)
        self.assertEqual((case.requested_qty, case.reason_code), (2, "damaged"))
        self.assertEqual(case.line_id.customer_note, "Liệt nút")
        self.assertEqual((case.state, case.intake_channel), ("draft", "counter"))
        self.assertEqual(case.created_by_id, self.staff)
        # Chưa xác minh chủ đơn nên chưa gán khách.
        self.assertFalse(case.partner_id)

    def test_many_lines_make_separate_tickets(self) -> None:
        """Chọn hai dòng thì ra hai Ticket riêng, bấm lại không tạo trùng."""
        lookup = self._open()
        lookup.product_ids.write({"chosen": True, "reason_code": "wrong_item"})
        cases = self._create(lookup)
        self.assertEqual(len(cases), 2)
        self.assertEqual(cases.line_ids.sale_line_id, self.sale.order_line)
        with self.assertRaisesRegex(UserError, "chọn đơn trước"):
            lookup.action_create_tickets()

    def test_pos_ticket(self) -> None:
        """Đơn POS tạo Ticket gắn dòng POS."""
        lookup = self._open("T022-POS001")
        lookup.product_ids.write({"chosen": True, "reason_code": "other"})
        case = self._create(lookup)
        self.assertEqual(case.line_id.pos_line_id, self.pos.lines)
        self.assertEqual(case.purchase_channel, "pos")

    def test_wrong_choices_create_nothing(self) -> None:
        """Chưa chọn, sai số lượng hoặc thiếu lý do thì báo lỗi, không tạo Ticket."""
        before = self.env["refund.case"].search_count([])
        for values, message in (
            ({}, "ít nhất một sản phẩm"),
            ({"chosen": True, "return_qty": 3, "reason_code": "other"}, "từ 1 đến 2"),
            ({"chosen": True, "return_qty": 0, "reason_code": "other"}, "từ 1 đến 2"),
            ({"chosen": True}, "lý do"),
        ):
            with self.subTest(values=values):
                lookup = self._open()
                lookup.product_ids[0].write(values)
                with self.assertRaisesRegex(UserError, message):
                    lookup.action_create_tickets()
        self.assertEqual(self.env["refund.case"].search_count([]), before)

    def test_quantity_is_checked_again(self) -> None:
        """Hàng bị trả hết trong lúc đang chọn thì không tạo được Ticket."""
        lookup = self._open()
        lookup.product_ids[0].write({"chosen": True, "reason_code": "damaged"})
        self.returned = {self.first.id: 2}
        with self.assertRaisesRegex(UserError, "không còn số lượng"):
            lookup.action_create_tickets()

    def test_reader_errors_are_readable(self) -> None:
        """H05-A chưa có, thiếu quyền hoặc mất đơn thì báo câu dễ hiểu."""
        for error, message in (
            (NotImplementedError(), "chưa sẵn sàng"),
            (PermissionDeniedError(), "Không mở được đơn"),
            (NotFoundError(), "Không mở được đơn"),
        ):
            with self.subTest(error=type(error).__name__):
                self.reader.side_effect = error
                with self.assertRaisesRegex(UserError, message):
                    self._open()

    def test_back_and_new_search_clear_selection(self) -> None:
        """Quay lại hoặc tìm lại thì bỏ đơn và sản phẩm đang chọn."""
        lookup = self._open()
        lookup.action_back()
        self.assertFalse(lookup.selected_id or lookup.product_ids)
        self.assertEqual(len(lookup.line_ids), 1)
        lookup.line_ids.action_select()
        lookup.action_search()
        self.assertFalse(lookup.selected_id or lookup.product_ids)
