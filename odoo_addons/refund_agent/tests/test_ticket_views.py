"""Kiểm thử danh sách và chi tiết Ticket (T01)."""

from typing import Any

from lxml import etree

from odoo import fields
from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, new_test_user, tagged

from ..models.refund_case import _STATE_TRANSITION, TICKET_STATES

GROUPS = ("intake", "inspection", "approval", "payout", "admin", "report")


@tagged("post_install", "-at_install")
class TestTicketViews(TransactionCase):
    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls.customer = cls.env["res.partner"].create({"name": "Nguyễn Bí Mật"})
        cls.mouse, cls.laptop = cls.env["product.product"].create(
            [{"name": "Chuột T01"}, {"name": "Laptop T01"}]
        )
        cls.sale = cls.env["sale.order"].create({
            "name": "T01-SO001",
            "partner_id": cls.customer.id,
            "date_order": "2026-12-10 08:00:00",
            "order_line": [
                fields.Command.create({"product_id": product.id})
                for product in (cls.mouse, cls.laptop)
            ],
        })
        # Mỗi nhóm một tài khoản, không có thêm quyền bán hàng hay POS.
        cls.users = {
            group: new_test_user(
                cls.env, login=f"t01_{group}",
                groups=f"base.group_user,refund_agent.group_refund_{group}",
            )
            for group in GROUPS
        }
        cls.action = cls.env.ref("refund_agent.action_refund_case")

    def _create(self, line: Any) -> Any:
        return self.env["refund.case"].create({
            "line_vals": {"sale_line_id": line.id, "requested_qty": 1, "reason_code": "damaged"},
        })

    def _search_filter(self, name: str) -> list[Any]:
        """Lấy đúng điều kiện của một bộ lọc trên màn hình."""
        view = self.env["refund.case"].get_view(self.action.search_view_id.id or None, "search")
        node = etree.fromstring(view["arch"]).find(f".//filter[@name='{name}']")
        return fields.Domain(eval(node.get("domain"), {"uid": self.env.uid}))

    def _view_spec(self, node: Any, model: Any) -> dict[str, Any]:
        """Các trường một màn hình yêu cầu, gồm danh sách con và tên của trường liên kết."""
        spec: dict[str, Any] = {}
        parent = node if node.tag == "field" else None
        for item in node.iter("field"):
            if item is node or next(item.iterancestors("field"), None) is not parent:
                continue
            field = model._fields[item.get("name")]
            spec[field.name] = {}
            if field.relational:
                children = self._view_spec(item, self.env[field.comodel_name])
                spec[field.name] = {"fields": {"display_name": {}} | children}
        return spec

    def test_ticket_shows_all_its_products(self) -> None:
        """Một Ticket nhiều món thì danh sách hiện đủ các món, một món thì chỉ hiện món đó."""
        both = self.env["refund.case"].create({"line_ids": [
            fields.Command.create({"sale_line_id": line.id, "requested_qty": 1})
            for line in self.sale.order_line
        ]})
        self.assertEqual(both.product_ids, self.mouse | self.laptop)
        self.assertEqual(self._create(self.sale.order_line[1]).product_ids, self.laptop)
        self.assertEqual(both.order_name, "T01-SO001")
        self.assertEqual(str(both.purchased_at), "2026-12-10 08:00:00")

    def test_every_role_can_open_list_and_form(self) -> None:
        """Sáu nhóm đều xem được đơn, sản phẩm và lịch sử dù không có quyền bán hàng."""
        case = self._create(self.sale.order_line[0])
        for group, user in self.users.items():
            with self.subTest(group=group):
                self.env.invalidate_all()
                found = self.env["refund.case"].with_user(user).search([("id", "=", case.id)])
                for view_type in ("list", "form"):
                    arch = etree.fromstring(found.get_view(view_type=view_type)["arch"])
                    names = {
                        node.get("name") for node in arch.iter("field")
                        if not any(parent.tag == "field" for parent in node.iterancestors())
                    }
                    row = found.web_read({name: {} for name in names})[0]
                    self.assertEqual(row.get("order_name") or row["flow_order"], "T01-SO001")
                self.assertEqual(found.event_ids.audit_title, "Tạo ticket")

    def test_user_without_role_is_blocked(self) -> None:
        self._create(self.sale.order_line[0])
        outsider = new_test_user(
            self.env, login="t01_none", groups="base.group_user,sales_team.group_sale_manager"
        )
        with self.assertRaises(AccessError):
            self.env["refund.case"].with_user(outsider).search([])

    def test_other_company_is_hidden(self) -> None:
        """Nhân viên công ty khác không thấy Ticket, dòng yêu cầu và lịch sử."""
        case = self._create(self.sale.order_line[0])
        company = self.env["res.company"].create({"name": "Công ty T01"})
        other = new_test_user(
            self.env, login="t01_other", company_id=company.id, company_ids=[(6, 0, company.ids)],
            groups="base.group_user,refund_agent.group_refund_intake",
        )
        for model, record in (
            ("refund.case", case), ("refund.case.line", case.line_ids), ("refund.event", case.event_ids)
        ):
            with self.subTest(model=model):
                self.assertFalse(self.env[model].with_user(other).search([("id", "in", record.ids)]))
                with self.assertRaises(AccessError):
                    record.with_user(other).check_access("read")

    def test_each_state_filter(self) -> None:
        """Có đủ 12 bộ lọc, mỗi bộ lọc chỉ ra Ticket ở đúng trạng thái đó."""
        cases = {}
        for state, _label in TICKET_STATES:
            cases[state] = self._create(self.sale.order_line[0])
            cases[state].sudo().with_context(refund_allow_state_write=_STATE_TRANSITION).write({"state": state})
        mine = fields.Domain("order_name", "=", "T01-SO001")
        for state, case in cases.items():
            with self.subTest(state=state):
                domain = mine & self._search_filter(f"state_{state}")
                self.assertEqual(self.env["refund.case"].search(domain), case)
        still_open = self.env["refund.case"].search(mine & self._search_filter("open"))
        self.assertEqual(len(still_open), 10)
        self.assertNotIn(cases["closed"], still_open)
        self.assertNotIn(cases["cancelled"], still_open)

    def test_empty_list_tells_what_to_do(self) -> None:
        """Không có Ticket thì danh sách trống, có câu hướng dẫn tra cứu đơn."""
        domain = [("order_name", "=", "KHONG-CO")]
        self.assertEqual(self.env["refund.case"].web_search_read(domain, {"name": {}})["length"], 0)
        self.assertIn("Tra cứu đơn", self.action.help)

    def _verify(self, case: Any) -> None:
        case.write({
            "verification_method": "invoice",
            "verified_by_id": self.env.uid,
            "verified_at": fields.Datetime.now(),
        })

    def test_customer_is_hidden_until_verified(self) -> None:
        """D05: chưa xác minh chủ đơn thì màn hình không có tên khách."""
        case = self._create(self.sale.order_line[0])
        self.assertEqual(case.customer_display, "Chưa xác minh")
        case.partner_id = self.customer
        self.assertEqual(case.customer_display, "Chưa xác minh")
        # Đọc đúng những trường màn hình cần, như trình duyệt làm.
        for view_type in ("list", "form"):
            view = etree.fromstring(case.get_view(view_type=view_type)["arch"])
            shown = str(case.web_read(self._view_spec(view, case)))
            self.assertIn("T01-SO001", shown)
            self.assertNotIn("Bí Mật", shown)
        self._verify(case)
        self.assertEqual(case.customer_display, "Nguyễn Bí Mật")

    def test_customer_search_finds_only_verified_tickets(self) -> None:
        """D05: gõ tên khách không dò ra Ticket chưa xác minh, hoặc đã thay, xóa khách."""
        case = self._create(self.sale.order_line[0])
        view = self.env["refund.case"].get_view(self.action.search_view_id.id or None, "search")
        node = etree.fromstring(view["arch"]).find(".//field[@name='partner_id']")
        found = lambda name: self.env["refund.case"].search(eval(node.get("filter_domain"), {"self": name}))
        case.partner_id = self.customer
        self.assertNotIn(case, found("Bí Mật"))
        self._verify(case)
        self.assertIn(case, found("Bí Mật"))
        case.partner_id = self.env["res.partner"].create({"name": "Trần Bình"})
        self.assertNotIn(case, found("Trần Bình"))
        self._verify(case)
        case.partner_id = False
        self.assertNotIn(case, found("Bí Mật") | found("Trần Bình"))

    def test_history_hides_removed_customer(self) -> None:
        """D05: chọn khách rồi xóa đi thì lịch sử cũng không còn tên, giống ô Khách."""
        case = self._create(self.sale.order_line[0])
        case.partner_id = self.customer
        event = case.event_ids.sorted("id")[-1]
        self.assertEqual(event.audit_detail, "Khách hàng · — → đã che")
        self._verify(case)
        self.assertEqual(event.audit_detail, "Khách hàng · — → Nguyễn Bí Mật")
        case.partner_id = False
        self.assertEqual(case.customer_display, "Chưa xác minh")
        self.assertEqual(event.audit_detail, "Khách hàng · — → đã che")
        case.partner_id = self.customer
        self._verify(case)
        other = self.env["res.partner"].create({"name": "Trần Bình"})
        case.partner_id = other
        self.assertFalse(case.verified_at)
        self.assertEqual(case.customer_display, "Chưa xác minh")
        view = etree.fromstring(case.get_view(view_type="form")["arch"])
        shown = str(case.web_read(self._view_spec(view, case)))
        self.assertNotIn("Bí Mật", shown)
        self.assertNotIn("Trần Bình", shown)
        self._verify(case)
        self.assertEqual(case.customer_display, "Trần Bình")
        self.assertNotIn("Bí Mật", str(case.event_ids.mapped("audit_detail")))

    def test_history_hides_customer_in_order_line_name(self) -> None:
        """Tên dòng bán của Odoo có thể kèm tên khách, lịch sử chỉ ghi số dòng."""
        first, second = self.sale.order_line
        case = self._create(first)
        case.line_ids.sale_line_id = second
        self.assertEqual(
            case.event_ids.sorted("id")[-1].audit_detail,
            f"Dòng đơn Sales · dòng số {first.id} → dòng số {second.id}",
        )

    def test_verified_walk_in_customer(self) -> None:
        """Đã xác minh nhưng đơn không lưu khách thì ghi Khách lẻ."""
        case = self._create(self.sale.order_line[0])
        self._verify(case)
        self.assertEqual(case.customer_display, "Khách lẻ")

    def test_history_is_readable(self) -> None:
        """Lịch sử hiện câu tiếng Việt, không hiện mã và JSON."""
        case = self._create(self.sale.order_line[0])
        self._verify(case)
        case.line_ids.write({"reason_code": "wrong_item"})
        case.refund_method = "bank_transfer"
        case.refund_method = "cash"
        case._transition_state("draft", "verified")
        # Xác minh và đổi phương thức hoàn đều ghi sự kiện "Cập nhật ticket".
        shown = [(event.audit_title, event.audit_detail) for event in case.event_ids]
        self.assertIn(("Cập nhật sản phẩm", "Lý do trả hàng · Hỏng / lỗi → Giao sai"), shown)
        self.assertIn(("Cập nhật ticket", "Phương thức hoàn · Chuyển khoản → Tiền mặt"), shown)
        self.assertIn(("Chuyển trạng thái", "Trạng thái · Nháp tiếp nhận → Đã xác minh"), shown)
        self.assertTrue(any("Mã Ticket · — → RF/" in text for label, text in shown if label == "Tạo ticket"))

    def test_history_shows_lists(self) -> None:
        """Bằng chứng có nhiều ảnh (T08) thì lịch sử liệt kê từng ảnh, không báo lỗi."""
        case = self._create(self.sale.order_line[0])
        for old, new, shown in (
            ([], [11, 12], "— → 11, 12"),
            ([11, 12], [], "11, 12 → —"),
            (None, [{"id": 11, "name": "mat-truoc.jpg"}, {"id": 12}], "mat-truoc.jpg, 12"),
        ):
            with self.subTest(new=new):
                case.record_evidence_change({"image_ids": {"old": old, "new": new}})
                event = case.event_ids.sorted("id")[-1]
                self.assertEqual(event.audit_title, "Cập nhật bằng chứng")
                self.assertTrue(event.audit_detail.endswith(shown), event.audit_detail)

    def test_search_by_order_or_product(self) -> None:
        """Tìm được Ticket theo mã đơn và tên sản phẩm."""
        case = self._create(self.sale.order_line[1])
        for domain in ([("order_name", "ilike", "so001")], [("product_ids", "ilike", "laptop t01")]):
            with self.subTest(domain=domain):
                self.assertIn(case, self.env["refund.case"].search(domain))
