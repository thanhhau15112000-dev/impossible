"""Kiểm thử tra cứu đơn trên Odoo với đơn Sales và POS thật (T02)."""

from typing import Any

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, new_test_user, tagged

from ..services.contracts import PermissionDeniedError
from ..services.refund_services import lookup_order


@tagged("post_install", "-at_install")
class TestOrderLookup(TransactionCase):
    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls.company = cls.env.company
        # Hai khách, SĐT của An được lưu có dấu cách và mã +84.
        cls.an = cls.env["res.partner"].create({"name": "Nguyễn Văn An", "phone": "+84 901 234 567"})
        cls.binh = cls.env["res.partner"].create({"name": "Trần Bình", "phone": "0911.222.333"})
        cls.product = cls.env["product.product"].create(
            {"name": "Chuột", "list_price": 450000, "taxes_id": False, "invoice_policy": "order"}
        )
        cls.sale = cls._sale(cls.an, "T02-SO001")
        cls.sale.action_confirm()
        cls.sale.date_order = "2026-12-10 08:00:00"

        config = cls.env["pos.config"].create({"name": "Quầy T02", "company_id": cls.company.id})
        cls.pos_session = cls.env["pos.session"].create({"config_id": config.id, "user_id": cls.env.uid})
        cls.pos = cls._pos(cls.an, "T02-POS001", date_order="2026-12-15 08:00:00")

        # Nhân viên tiếp nhận có thêm quyền xem đơn Sales và POS.
        cls.staff = new_test_user(
            cls.env,
            login="t02_staff",
            groups="base.group_user,refund_agent.group_refund_intake,"
            "sales_team.group_sale_salesman_all_leads,point_of_sale.group_pos_user",
        )

    @classmethod
    def _sale(cls, partner: Any, name: str, **values: Any) -> Any:
        return cls.env["sale.order"].create({
            "name": name,
            "partner_id": partner.id,
            "order_line": [fields.Command.create({"product_id": cls.product.id})],
            **values,
        })

    @classmethod
    def _pos(cls, partner: Any, name: str, **values: Any) -> Any:
        return cls.env["pos.order"].create({
            "name": name,
            "pos_reference": f"HD-{name}",
            "session_id": cls.pos_session.id,
            "partner_id": partner.id,
            "state": "paid",
            "amount_tax": 0,
            "amount_total": 450000,
            "amount_paid": 450000,
            "amount_return": 0,
            **values,
        })

    def _search(self, query: str, matched_by: str, user: Any = None) -> Any:
        lookup = self.env["refund.order.lookup"].with_user(user or self.staff).create(
            {"query": query, "matched_by": matched_by}
        )
        lookup.action_search()
        return lookup.line_ids

    def _found(self, query: str, matched_by: str) -> list[tuple[str, int]]:
        return [(line.source, line.order_id) for line in self._search(query, matched_by)]

    def test_order_code_keeps_source(self) -> None:
        """Mã đơn Sales, mã POS và mã trên hóa đơn bán lẻ ra đúng nguồn."""
        self.assertEqual(self._found("T02-SO001", "order_code"), [("sales", self.sale.id)])
        self.assertEqual(self._found("T02-POS001", "order_code"), [("pos", self.pos.id)])
        self.assertEqual(self._found("HD-T02-POS001", "order_code"), [("pos", self.pos.id)])

    def test_same_database_id_keeps_source(self) -> None:
        """Hai đơn Sales và POS có cùng ID thật trong database vẫn không lẫn."""
        # Đặt bộ đếm ID của hai bảng về cùng một số để hai đơn nhận ID giống nhau.
        self.env.cr.execute(
            "SELECT setval(pg_get_serial_sequence('sale_order', 'id'), 900000),"
            " setval(pg_get_serial_sequence('pos_order', 'id'), 900000)"
        )
        sale = self._sale(self.binh, "T02-SAME-SO")
        sale.action_confirm()
        pos = self._pos(self.binh, "T02-SAME-POS")
        self.assertEqual(sale.id, pos.id)

        self.assertEqual(self._found("T02-SAME-SO", "order_code"), [("sales", sale.id)])
        self.assertEqual(self._found("T02-SAME-POS", "order_code"), [("pos", pos.id)])
        self.assertCountEqual(
            self._found("0911222333", "phone"), [("sales", sale.id), ("pos", pos.id)]
        )

    def test_phone_lists_all_orders_newest_first(self) -> None:
        """Mọi cách viết SĐT ra cùng danh sách, đơn mới nhất trước."""
        expected = [("pos", self.pos.id), ("sales", self.sale.id)]
        for phone in ("0901234567", "0901 234 567", "+84901234567", "84901234567"):
            with self.subTest(phone=phone):
                self.assertEqual(self._found(phone, "phone"), expected)

    def test_code_tail_lists_all_orders(self) -> None:
        """Gõ các số cuối của mã đơn thì ra mọi đơn khớp, không phân biệt hoa thường."""
        expected = [("pos", self.pos.id), ("sales", self.sale.id)]
        self.sale.name, self.pos.name = "T02-SO98701", "T02-POS98701"
        self.assertEqual(self._found("98701", "order_code"), expected)
        self.assertEqual(self._found("so98701", "order_code"), [("sales", self.sale.id)])
        # Số nằm giữa mã thì không khớp, "%" và "_" chỉ là chữ thường.
        self.assertFalse(self._found("9870", "order_code"))
        self.assertFalse(self._found("%98701", "order_code"))
        self.assertFalse(self._found("_98701", "order_code"))
        with self.assertRaisesRegex(UserError, "ít nhất 3"):
            self._search("01", "order_code")

    def test_phone_tail_lists_all_orders(self) -> None:
        """Bốn số cuối khớp cả SĐT lưu có dấu cách và +84."""
        expected = [("pos", self.pos.id), ("sales", self.sale.id)]
        self.an.phone = "+84 901 298 765"
        # Odoo tìm SĐT bằng SQL, nên cần ghi xuống database trước.
        self.env.flush_all()
        self.assertEqual(self._found("8765", "phone"), expected)
        # 2987 nằm giữa SĐT nên không khớp.
        self.assertFalse(self._found("2987", "phone"))
        # Số cuối bắt đầu bằng 00 từng bị Odoo hiểu là đầu số quốc tế.
        self.an.phone = "0900 098 765"
        self.env.flush_all()
        self.assertEqual(self._found("00098765", "phone"), expected)

    def test_invoice_tail_skips_credit_note(self) -> None:
        """Số cuối hóa đơn ra đơn gốc, số cuối phiếu hoàn thì không."""
        invoice = self.sale._create_invoices()
        invoice.action_post()
        invoice.name = "INV/2026/98701"
        refund = invoice._reverse_moves()
        refund.action_post()
        refund.name = "RINV/2026/98702"
        self.assertEqual(self._found("98701", "invoice"), [("sales", self.sale.id)])
        self.assertFalse(self._found("98702", "invoice"))
        # Gõ đủ mã phiếu hoàn vẫn ra đơn gốc như trước.
        self.assertEqual(self._found("RINV/2026/98702", "invoice"), [("sales", self.sale.id)])

    def test_wrong_or_hostile_input_finds_nothing(self) -> None:
        """Gõ nhầm ô, ký tự đại diện, chuỗi dài, SQL hay HTML đều không ra đơn nào."""
        invoice = self.sale._create_invoices()
        invoice.action_post()
        texts = ("%%%", "___", chr(92) * 3, "A" * 10000, "' OR 1=1 --", "<b>SO001</b>", "0901234567")
        for matched_by in ("order_code", "invoice"):
            for text in texts:
                with self.subTest(matched_by=matched_by, text=text[:20]):
                    self.assertFalse(self._found(text, matched_by))
        # Đổi chỗ mã đơn và mã hóa đơn.
        self.assertFalse(self._found("T02-SO001", "invoice"))
        self.assertFalse(self._found(invoice.name, "order_code"))
        for text in ("T02-SO001", "%%%%", "' OR 1=1 --", "1" * 10000):
            with self.subTest(text=text[:20]), self.assertRaisesRegex(UserError, "không hợp lệ"):
                self._search(text, "phone")

    def test_nearly_right_input_still_finds_order(self) -> None:
        """Dấu cách trong mã, ngoặc và đầu 0084 trong SĐT vẫn ra đúng đơn."""
        both = [("pos", self.pos.id), ("sales", self.sale.id)]
        self.assertEqual(self._found("T02-SO 001", "order_code"), [("sales", self.sale.id)])
        self.assertEqual(self._found("(090) 123 4567", "phone"), both)
        self.assertEqual(self._found("0084901234567", "phone"), both)

    def test_invoice_slash_can_be_typed_differently(self) -> None:
        """Gõ gạch chéo ngược hoặc gạch ngang thay cho "/" vẫn ra đúng hóa đơn."""
        invoice = self.sale._create_invoices()
        invoice.action_post()
        invoice.name = "INV/2026/98701"
        for mark in (chr(92), "-"):
            query = invoice.name.replace("/", mark)
            with self.subTest(query=query):
                self.assertEqual(self._found(query, "invoice"), [("sales", self.sale.id)])
        self.assertFalse(self._found("INV/2026/111111".replace("/", chr(92)), "invoice"))

    def test_too_many_results_shows_notice(self) -> None:
        """Hơn 50 đơn khớp thì hiện 50 đơn và bật thông báo."""
        orders = self.env["sale.order"].create([
            {"name": f"T02-{i}-98701", "partner_id": self.binh.id} for i in range(51)
        ])
        orders.state = "sale"
        lines = self._search("98701", "order_code")
        self.assertEqual(len(lines), 50)
        self.assertTrue(lines.lookup_id.has_more)

    def _lookup(self, matched_by: str, query: str = "") -> Any:
        lookup = self.env["refund.order.lookup"].with_user(self.staff).create(
            {"query": query, "matched_by": matched_by}
        )
        lookup.action_search()
        return lookup

    def test_menu_opens_with_recent_orders(self) -> None:
        """Vừa mở màn hình là có 5 đơn mới nhất của cả hai nguồn."""
        for day in range(1, 6):
            self._pos(self.binh, f"T02-MOI{day}", date_order=f"2099-01-0{day} 08:00:00")
        self.sale.date_order = "2099-01-06 08:00:00"
        action = self.env["refund.order.lookup"].with_user(self.staff).action_open()
        lookup = self.env["refund.order.lookup"].browse(action["res_id"])
        self.assertEqual(lookup.matched_by, "recent")
        self.assertEqual(
            lookup.line_ids.mapped("order_name"),
            ["T02-SO001", "T02-MOI5", "T02-MOI4", "T02-MOI3", "T02-MOI2"],
        )
        self.assertFalse(lookup.has_more)

    def test_empty_query_lists_orders_of_that_kind(self) -> None:
        """Chưa gõ gì: mục hóa đơn chỉ có đơn đã xuất hóa đơn, mục SĐT chỉ có khách có SĐT."""
        self.sale.date_order = "2099-01-06 08:00:00"
        no_phone = self.env["res.partner"].create({"name": "Khách lẻ"})
        self._pos(no_phone, "T02-LE", date_order="2099-01-07 08:00:00")
        self.assertEqual(self._lookup("order_code").line_ids[0].order_name, "T02-LE")
        self.assertEqual(self._lookup("phone").line_ids[0].order_name, "T02-SO001")
        self.assertNotIn("T02-SO001", self._lookup("invoice").line_ids.mapped("order_name"))
        self.sale._create_invoices().action_post()
        lookup = self._lookup("invoice", "   ")
        self.assertEqual(lookup.line_ids[0].order_name, "T02-SO001")
        self.assertTrue(lookup.is_default_list)
        self.assertTrue(all(lookup.line_ids.mapped("invoice_names")))

    def test_product_name_lists_products_then_orders(self) -> None:
        """Tìm một phần tên ra sản phẩm đã bán, bấm Xem đơn ra đơn có sản phẩm đó."""
        self.product.write({"name": "Chuột T02 100%", "default_code": "T02-SP"})
        self.env["product.product"].create({"name": "Chuột T02 chưa bán"})
        self.env["pos.order.line"].create({
            "order_id": self.pos.id, "product_id": self.product.id, "qty": 1,
            "price_unit": 450000, "price_subtotal": 450000, "price_subtotal_incl": 450000,
        })
        # Báo giá chưa phải đơn đã bán nên không tính.
        self._sale(self.binh, "T02-QUOTE")
        for query in ("t02 100", "T02-SP", "100%"):
            with self.subTest(query=query):
                items = self._lookup("product", query).item_ids
                self.assertEqual(
                    [(i.name, i.order_count) for i in items], [("[T02-SP] Chuột T02 100%", 2)]
                )
        self.assertFalse(self._lookup("product", "T02_100").item_ids)
        lookup = items.lookup_id
        items.action_view_orders()
        self.assertEqual(lookup.line_ids.mapped("order_name"), ["T02-POS001", "T02-SO001"])
        self.assertEqual(lookup.viewed_product, "[T02-SP] Chuột T02 100%")
        # Quay lại thì hiện danh sách sản phẩm như trước.
        lookup.action_search()
        self.assertEqual(len(lookup.item_ids), 1)
        self.assertFalse(lookup.line_ids or lookup.viewed_product)

    def test_changing_tab_clears_old_results(self) -> None:
        """Từ mục sản phẩm sang mục khác thì không còn danh sách sản phẩm."""
        lookup = self._lookup("product")
        self.assertTrue(lookup.item_ids)
        lookup.write({"matched_by": "recent", "query": False})
        lookup.action_search()
        self.assertTrue(lookup.line_ids)
        self.assertFalse(lookup.item_ids)

    def test_private_data_is_masked(self) -> None:
        """Kết quả chỉ có tên đã che, không có tên thật và SĐT."""
        lines = self._search("0901234567", "phone")
        self.assertEqual(set(lines.mapped("masked_customer")), {"N*** V*** A***"})
        shown = str(lines.read())
        self.assertNotIn("Nguyễn", shown)
        self.assertNotIn("901", shown)

    def test_invoice_finds_order(self) -> None:
        """Mã hóa đơn dẫn về đúng đơn Sales gốc."""
        invoice = self.sale._create_invoices()
        invoice.action_post()
        self.assertEqual(self._found(invoice.name, "invoice"), [("sales", self.sale.id)])

    def test_invoice_code_is_shown(self) -> None:
        """Kết quả hiện mã hóa đơn, nhiều hóa đơn thì mã khớp đứng đầu."""
        self.assertFalse(self._search("T02-SO001", "order_code").invoice_names)
        first = self.sale._create_invoices()
        first.action_post()
        first.name = "INV/2026/98701"
        self.sale.order_line.product_uom_qty = 2
        second = self.sale._create_invoices()
        second.action_post()
        second.name = "INV/2026/98702"
        for query, shown in (
            ("98701", "INV/2026/98701\nINV/2026/98702"),
            ("98702", "INV/2026/98702\nINV/2026/98701"),
        ):
            with self.subTest(query=query):
                self.assertEqual(self._search(query, "invoice").invoice_names, shown)

    def test_cancelled_invoice_and_credit_note_are_labelled(self) -> None:
        """Hóa đơn đã hủy và phiếu hoàn vẫn ra đơn gốc nhưng ghi rõ để không nhầm."""
        cancelled = self.sale._create_invoices()
        cancelled.action_post()
        cancelled.name = "INV/2026/98701"
        cancelled.button_draft()
        self.assertEqual(
            self._search("INV/2026/98701", "invoice").invoice_names, "INV/2026/98701 (nháp)"
        )
        cancelled.button_cancel()
        for query in ("INV/2026/98701", "98701"):
            with self.subTest(query=query):
                self.assertEqual(
                    self._search(query, "invoice").invoice_names, "INV/2026/98701 (đã hủy)"
                )
        valid = self.sale._create_invoices()
        valid.action_post()
        valid.name = "INV/2026/98702"
        refund = valid._reverse_moves()
        refund.action_post()
        refund.name = "RINV/2026/98703"
        shown = self._search("RINV/2026/98703", "invoice").invoice_names.split("\n")
        self.assertEqual(shown[0], "RINV/2026/98703 (phiếu hoàn tiền)")
        self.assertCountEqual(shown[1:], ["INV/2026/98701 (đã hủy)", "INV/2026/98702"])
        # Tìm theo cách khác cũng thấy nhãn, không riêng mục Mã hóa đơn.
        by_code = self._search("T02-SO001", "order_code").invoice_names
        self.assertIn("RINV/2026/98703 (phiếu hoàn tiền)", by_code)

    def test_pos_invoice_code_is_shown(self) -> None:
        """Đơn POS có xuất hóa đơn cũng tìm và hiện được mã hóa đơn."""
        invoice = self.env["account.move"].create({
            "move_type": "out_invoice",
            "partner_id": self.an.id,
            "invoice_line_ids": [fields.Command.create({"product_id": self.product.id})],
        })
        invoice.action_post()
        self.pos.account_move = invoice
        lines = self._search(invoice.name, "invoice")
        self.assertEqual((lines.source, lines.order_id), ("pos", self.pos.id))
        self.assertEqual(lines.invoice_names, invoice.name)

    def test_not_found_message_repeats_query(self) -> None:
        """Không thấy đơn thì nhắc lại đúng nội dung vừa tìm."""
        for query, matched_by, text in (
            ("0901234576", "phone", "số điện thoại 0901234576. Kiểm tra lại từng số"),
            ("4576", "phone", "số điện thoại 4576"),
            ("999999", "invoice", "mã hóa đơn 999999"),
            ("999999", "order_code", "mã đơn 999999"),
            ("không có hàng này", "product", "sản phẩm tên không có hàng này"),
        ):
            with self.subTest(query=query, matched_by=matched_by):
                lookup = self.env["refund.order.lookup"].with_user(self.staff).create(
                    {"query": query, "matched_by": matched_by}
                )
                lookup.action_search()
                self.assertIn(text, lookup.not_found_message)

    def test_other_company_is_hidden(self) -> None:
        """Đơn của công ty khác không xuất hiện, kể cả khi trùng SĐT."""
        other = self.env["res.company"].create({"name": "Công ty khác"})
        sale = self._sale(self.binh, "T02-OTHER", company_id=other.id, order_line=[])
        sale.state = "sale"
        self.assertFalse(self._found("T02-OTHER", "order_code"))
        self.assertFalse(self._found("0911222333", "phone"))

    def test_unsold_and_refund_orders_are_skipped(self) -> None:
        """Báo giá, đơn POS nháp và phiếu trả POS không phải đơn đã bán."""
        self._sale(self.binh, "T02-QUOTE")
        self._pos(self.binh, "T02-DRAFT", state="draft")
        self._pos(self.binh, "T02-RETURN", is_refund=True)
        self.assertFalse(self._found("0911222333", "phone"))

    def test_bad_phone_shows_message(self) -> None:
        """SĐT sai dạng thì báo lỗi dễ hiểu."""
        with self.assertRaisesRegex(UserError, "không hợp lệ"):
            self._search("0901abc", "phone")

    def test_no_match_and_search_again(self) -> None:
        """Không có đơn thì danh sách rỗng, tìm lại thì thay kết quả cũ."""
        lookup = self.env["refund.order.lookup"].with_user(self.staff).create(
            {"query": "T02-SO001", "matched_by": "order_code"}
        )
        self.assertFalse(lookup.not_found_message)
        lookup.action_search()
        self.assertEqual(len(lookup.line_ids), 1)
        lookup.query = "KHONG-CO"
        lookup.action_search()
        self.assertTrue(lookup.not_found_message)
        self.assertFalse(lookup.line_ids)

    def test_results_belong_to_the_searcher(self) -> None:
        """Nhân viên tiếp nhận khác không đọc được kết quả tìm của mình."""
        lookup = self._lookup("order_code", "T02-SO001")
        items = self._lookup("product").item_ids
        colleague = new_test_user(self.env, login="t02_colleague", groups="base.group_user,"
                                  "refund_agent.group_refund_intake")
        self.assertTrue(lookup.line_ids and items)
        for records in (lookup, lookup.line_ids, items):
            with self.subTest(model=records._name), self.assertRaises(AccessError):
                records.with_user(colleague).read()

    def _staff_with(self, login: str, *groups: str) -> Any:
        return new_test_user(self.env, login=login, groups=",".join(
            ("base.group_user", "refund_agent.group_refund_intake", *groups)
        ))

    def test_staff_searches_the_sources_they_can_read(self) -> None:
        """Chỉ có quyền POS hoặc Sales thì vẫn tìm được đơn của nguồn đó, đủ mọi mục."""
        self.sale._create_invoices().action_post()
        pos_only = self._staff_with("t02_pos", "point_of_sale.group_pos_user")
        sales_only = self._staff_with("t02_sales", "sales_team.group_sale_salesman_all_leads")
        for user, own, other, blocked in (
            (pos_only, self.pos, self.sale, "Sales"), (sales_only, self.sale, self.pos, "POS")
        ):
            with self.subTest(user=user.login):
                self.env.invalidate_all()
                self.assertEqual(self._search(own.name, "order_code", user).order_id, own.id)
                self.assertEqual(self._search("0901234567", "phone", user).order_id, own.id)
                self.assertEqual(self._search("4567", "phone", user).order_id, own.id)
                lookup = self.env["refund.order.lookup"].with_user(user)
                for tab in ("recent", "order_code", "invoice", "phone", "product"):
                    lookup.create({"matched_by": tab}).action_search()
                found = lookup.create({"query": other.name, "matched_by": "order_code"})
                found.action_search()
                self.assertFalse(found.line_ids)
                self.assertIn(f"chưa có quyền xem đơn {blocked}", found.not_found_message)

    def test_other_modules_can_call_lookup_order(self) -> None:
        """Hàm chung H01 trả đúng đơn theo quyền người gọi, tên khách vẫn che."""
        lookup = self.env["refund.order.lookup"]
        session = lookup.with_user(self.staff)._lookup_session()
        found = lookup_order(session, "T02-SO001", "order_code")
        self.assertEqual([(r.source, r.order_id) for r in found], [("sales", self.sale.id)])
        self.assertEqual(found[0].masked_customer, "N*** V*** A***")
        self.assertEqual(len(lookup_order(session, "0901234567", "phone")), 2)
        self.assertEqual(lookup_order(session, "KHONG-CO", "order_code"), ())
        no_orders = lookup.with_user(self._staff_with("t02_no_orders"))._lookup_session()
        with self.assertRaises(PermissionDeniedError):
            lookup_order(no_orders, "T02-SO001", "order_code")

    def test_access_is_enforced(self) -> None:
        """Không thuộc nhóm Tiếp nhận, hoặc thiếu quyền xem đơn, đều bị chặn."""
        outsider = new_test_user(
            self.env, login="t02_outsider", groups="base.group_user,sales_team.group_sale_manager"
        )
        intake_only = new_test_user(
            self.env,
            login="t02_intake_only",
            groups="base.group_user,refund_agent.group_refund_intake",
        )
        for user in (outsider, intake_only):
            with self.subTest(user=user.login):
                with self.assertRaises(AccessError):
                    self._search("T02-SO001", "order_code", user)
                with self.assertRaises(AccessError):
                    self.env["refund.order.lookup"].with_user(user).action_open()
