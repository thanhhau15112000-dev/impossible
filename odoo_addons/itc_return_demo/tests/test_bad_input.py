"""Khách và nhân viên điền sai, chọn lộn, bấm lặp: không được lỗi trang, không được ghi sai."""

from odoo.exceptions import UserError
from odoo.tests import tagged

from . import test_portal_customer as base

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64
GHN = {"return_method": "ghn", "pickup_name": "An", "pickup_phone": "0901234567",
       "pickup_address": "1 Lê Lợi", "pickup_ward": "Bến Thành", "pickup_province": "Hồ Chí Minh"}


@tagged("post_install", "-at_install")
class TestBadInput(base.TestPortalCustomer):
    def _refused(self, label, **data):
        """Gửi dữ liệu sai: trang vẫn 200, có lời nhắc, không tạo Ticket."""
        before = self._cases()
        page = self._post(f"/my/returns/request/sales/{self.order.id}", **{
            f"reason_{self.line.id}": "damaged", f"qty_{self.line.id}": "1", **data})
        with self.subTest(label):
            self.assertFalse(self._cases() - before, "vẫn tạo Ticket")
            self.assertIn('alert-danger', page)

    def test_wrong_quantity_and_reason(self):
        qty, reason = f"qty_{self.line.id}", f"reason_{self.line.id}"
        for value in ("0", "-1", "99", "1.5", "abc", "", "1e3", "9999999999", " 1"):
            self._refused(f"số lượng {value!r}", **{qty: value})
        for value in ("", "hack", "DAMAGED"):
            self._refused(f"lý do {value!r}", **{reason: value})

    def test_wrong_return_method_and_address(self):
        self._refused("cách trả lạ", return_method="drone")
        self._refused("cách trả trống", return_method="")
        for field in ("pickup_name", "pickup_phone", "pickup_address", "pickup_ward", "pickup_province"):
            self._refused(f"thiếu {field}", **{**GHN, field: "   "})
        for phone in ("abc", "123", "09012345678901", "+1 202 555 0100", "0901234567; DROP"):
            self._refused(f"điện thoại {phone!r}", **{**GHN, "pickup_phone": phone})

    def test_phone_written_with_spaces_or_country_code(self):
        case, page = self._send(**{**GHN, "pickup_phone": "+84 901.234-567"})
        self.assertEqual(case.pickup_phone, "+84901234567", page[:200])

    def test_form_keeps_what_the_customer_typed(self):
        lid = self.line.id
        case, page = self._send(**{**GHN, f"qty_{lid}": "99", f"note_{lid}": "Vỡ góc trái"})
        self.assertFalse(case)
        for kept in ('value="Vỡ góc trái"', 'value="1 Lê Lợi"', 'value="Bến Thành"'):
            self.assertIn(kept, page)
        self.assertRegex(page, r'<option value="damaged" selected="selected"')
        self.assertRegex(page, r'value="ghn"[^>]*checked="checked"')

    def test_note_without_reason_is_not_silently_dropped(self):
        lid = self.line.id
        for field in ("note", "serial"):
            case, page = self._send(**{f"reason_{lid}": "", f"{field}_{lid}": "Vỡ góc trái"})
            with self.subTest(field):
                self.assertFalse(case)
                self.assertIn("chưa chọn lý do trả", page)

    def test_wrong_files(self):
        for label, files in (
                ("tệp chữ đổi đuôi jpg", [("a.jpg", b"xin chao")]),
                ("tệp rỗng", [("a.png", b"")]),
                ("ảnh quá 5 MB", [("a.png", PNG + b"0" * (5 * 1024 * 1024))]),
                ("7 ảnh", [(f"{n}.png", PNG) for n in range(7)])):
            cases, page = self._send_files(*files)
            with self.subTest(label):
                self.assertFalse(cases)
                self.assertIn('alert-danger', page)

    def test_long_and_markup_text_is_kept_safe(self):
        case, _page = self._send(**{f"note_{self.line.id}": "<script>alert(1)</script>" + "x" * 2000})
        self.assertEqual(len(case.line_ids.customer_note), 500)
        page = self.url_open("/my/returns").text
        self.assertNotIn("<script>alert(1)</script>", page)

    def test_wrong_addresses(self):
        other = self.env["sale.order"].search([("partner_id", "!=", self.partner.id),
                                               ("partner_id", "!=", False)], limit=1)
        self.assertTrue(other)
        for url in (f"/my/returns/request/sales/{other.id}", "/my/returns/request/sales/99999999",
                    f"/my/returns/request/xxx/{self.order.id}"):
            with self.subTest(url):
                self._post(url, status=404)
        for url in ("/my/returns/cancel/99999999", "/my/returns/evidence/99999999",
                    "/my/returns/confirm/99999999/1"):
            with self.subTest(url):
                self._post(url, status=404)

    def test_pressing_send_twice(self):
        first, _page = self._send(request_key="a" * 32)
        again, _page = self._send(request_key="a" * 32)
        self.assertTrue(first)
        self.assertFalse(again)
        # Mở tab khác gửi lại cùng món (khóa bấm khác) cũng không được trùng.
        self._refused("gửi trùng món", request_key="b" * 32)

    def test_wrong_cancel(self):
        case, _page = self._send()
        for label, reason in (("trống", ""), ("toàn dấu cách", "    "), ("quá dài", "x" * 501)):
            page = self._cancel(case, reason=reason)
            with self.subTest(label):
                self.assertEqual(case.state, "waiting_return")
                self.assertIn('alert-danger', page)
        self._cancel(case)
        self._cancel(case)
        self.assertEqual(case.state, "cancelled")
        self._upload(case, ("a.png", PNG))
        self.assertEqual(self._attachments(case), 0)

    def test_wrong_confirm(self):
        case, _page = self._send()
        self._proposal(case)
        row = case.current_assessment_id.id
        url = f"/my/returns/confirm/{case.id}/"
        for label, target, data in (
                ("lựa chọn lạ", row, {"choice": "hack"}),
                ("phương án không tồn tại", 99999999, {"choice": "accept"}),
                ("khiếu nại không lý do", row, {"choice": "review", "note": "  "}),
                ("khiếu nại quá dài", row, {"choice": "review", "note": "x" * 501}),
                ("nhận lại hàng không lý do", row, {"choice": "decline", "note": ""})):
            page = self._post(url + str(target), **data)
            with self.subTest(label):
                self.assertEqual((case.state, case.complaint_count), ("waiting_confirm", 0))
                self.assertIn('alert-danger', page)
        self._post(url + str(row), choice="accept")
        page = self._post(url + str(row), choice="accept")
        self.assertEqual(case.state, "waiting_approval")
        self.assertIn('alert-danger', page)

    def test_wrong_serial(self):
        order, line = self._serial_order(["SN-A", "SN-B"])
        url = f"/my/returns/request/sales/{order.id}"
        for label, qty, typed in (("mã không có", "1", "SN-Z"), ("thừa mã", "1", "SN-A, SN-B"),
                                  ("trùng mã", "2", "SN-A, SN-A"), ("thiếu mã", "2", "SN-A")):
            before = self._cases()
            page = self._post(url, **{f"reason_{line.id}": "damaged", f"qty_{line.id}": qty,
                                      f"serial_{line.id}": typed})
            with self.subTest(label):
                self.assertFalse(self._cases() - before)
                self.assertIn('alert-danger', page)
        before = self._cases()
        # Khách gõ chữ thường, thừa dấu cách, mỗi mã một dòng.
        self._post(url, **{f"reason_{line.id}": "damaged", f"qty_{line.id}": "2",
                           f"serial_{line.id}": " sn-a \n sn-b ,"})
        case = self._cases() - before
        self.assertTrue(case, "không nhận sê-ri chữ thường")
        self.assertEqual(sorted(case.line_ids.reserved_serials.split()), ["SN-A", "SN-B"])

    def test_wrong_product_can_be_cancelled_and_sent_again(self):
        first, _page = self._send()
        self._cancel(first, reason="Chọn nhầm sản phẩm")
        again, _page = self._send()
        self.assertEqual((first.state, again.state), ("cancelled", "waiting_return"))

    def test_wrong_parcel_size_books_nothing(self):
        for key, value in {"mode": "mock", "to_name": "Kho", "to_phone": "0900000000", "to_address": "1 Kho",
                           "to_ward_name": "Bến Thành", "to_district_name": "Quận 1",
                           "to_province_name": "Hồ Chí Minh", "payment_type_id": "1"}.items():
            self.env["ir.config_parameter"].sudo().set_param(f"refund.ghn.{self.env.company.id}.{key}", value)
        case, _page = self._send(**GHN)
        parcel = {"confirm_pickup": True, "grams": 500, "length": 20, "width": 20, "height": 20}
        for label, wrong in (("0 g", {"grams": 0}), ("âm", {"grams": -5}), ("quá nặng", {"grams": 60000}),
                             ("dài 0", {"length": 0}), ("cao 500", {"height": 500})):
            with self.subTest(label):
                with self.assertRaisesRegex(UserError, "Kiện hàng phải từ"), self.env.cr.savepoint():
                    self._step(case, self.staff, **{**parcel, **wrong})
                self.env.invalidate_all()
                self.assertFalse(case.tracking_code)


# Chỉ chạy ca mới, không chạy lại test của lớp cha.
for _name in [n for n in dir(base.TestPortalCustomer) if n.startswith("test_")]:
    if _name not in TestBadInput.__dict__ and callable(getattr(TestBadInput, _name)):
        setattr(TestBadInput, _name, None)
