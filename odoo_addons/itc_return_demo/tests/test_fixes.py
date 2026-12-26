from io import BytesIO
from types import SimpleNamespace

from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged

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
