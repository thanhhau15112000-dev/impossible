"""Trang chính sách công khai và dữ liệu cho trợ lý phía khách."""
import json

from odoo import fields, http
from odoo.http import request

from .chat import HOW_TO, QUESTION_LIMIT, Passage, answer_question, own_passages, product_passages
from .portal import CustomerReturns


def current_policy() -> dict | None:
    """Chính sách chung đang hiệu lực của công ty, viết lại cho khách đọc.

    Số ngày và tỷ lệ lấy từ bản ghi chính sách. Câu nào không có điều khoản
    tương ứng trong chính sách thì không hiện.
    """
    now = fields.Datetime.now()
    policies = request.env["refund.policy"].sudo().search([
        ("company_id", "=", request.env.company.id), ("state", "=", "approved"),
        ("effective_from", "<=", now), "|", ("effective_to", "=", False), ("effective_to", ">", now),
    ])
    general = policies.filtered(lambda p: p.channel == "all" and not p.product_id and not p.category_id)
    if len(general) != 1:
        return None
    codes = set(general.clauses.mapped("code"))
    refund, exchange = general.refund_days, general.exchange_days

    def texts(*items):
        return [text for code, text in items if code in codes]

    voucher = ("phải trả cả nhóm sản phẩm được giảm giá."
               if general.voucher_mode == "return_full_group" else
               "phần ưu đãi không còn đủ điều kiện trên món giữ lại bị trừ vào tiền hoàn. "
               "Nếu không đủ bù thì phải trả cả nhóm.")
    params = json.loads(general.parameters or "{}")
    cash_limit = params.get("cash_counter_max_amount_vnd")
    cash = (f" Tối đa {cash_limit:,}đ mỗi yêu cầu.".replace(",", ".")
            if isinstance(cash_limit, int) else "")
    sections = {
        "time": ("Thời hạn đổi và trả", texts(
            ("CS-1.1", "Ngày tính từ lúc bạn nhận hàng (đơn online) hoặc ngày mua (tại quầy). Ngày đó là ngày 0."),
            ("CS-2.1", f"Hàng lỗi do nhà sản xuất hoặc giao sai, trong {refund} ngày: "
                       "chọn hoàn 100% số tiền đã trả hoặc đổi 1 đổi 1."),
            ("CS-2.2", f"Hàng lỗi do nhà sản xuất, từ ngày {refund + 1} đến ngày {exchange}: đổi cùng mẫu. "
                       "Hết mẫu thì đổi mẫu tương đương hoặc cửa hàng xét hoàn tiền."),
            ("CS-2.3", f"Đổi ý, trong {refund} ngày: còn nguyên niêm phong được hoàn 100%, "
                       f"đã mở hộp bị trừ {general.opened_pct}%."),
            ("CS-2.4", f"Sau {exchange} ngày, hàng lỗi còn bảo hành được bảo hành miễn phí."),
        )),
        "deduct": ("Các khoản bị trừ", texts(
            ("CS-4.1", f"Thiếu hộp khi trả hàng không lỗi: trừ {general.box_pct}% số tiền đã trả."),
            ("CS-4.2", f"Thiếu phụ kiện đi kèm: trừ {general.accessory_pct}% cho mỗi loại, kể cả hàng lỗi."),
            ("CS-4.3", "Không trả lại quà tặng kèm: trừ giá niêm yết của quà lúc mua."),
            ("CS-4.5", f"Đơn dùng mã giảm giá và chỉ trả một phần: {voucher}"),
        )),
        "deny": ("Trường hợp không nhận đổi trả", texts(
            ("CS-2.5", "Hỏng do sử dụng (rơi vỡ, vào nước, tự tháo máy) hoặc hết bảo hành. "
                       "Cửa hàng có thể báo giá sửa có phí."),
            ("CS-3.1", "Key phần mềm hoặc thẻ cào đã kích hoạt, đã cào."),
            ("CS-3.2", "Tai nghe nhét tai và thiết bị đeo người đã mở hộp mà không lỗi."),
        )),
        "prepare": ("Trước khi gửi hàng", texts(
            ("CS-3.3", "Điện thoại, máy tính bảng, laptop cần đăng xuất iCloud, Google hoặc Microsoft."),
            ("CS-7.2", "Mất hóa đơn vẫn được xét, cửa hàng đối chiếu email hoặc mã OTP của đơn gốc."),
        )),
        "money": ("Nhận tiền hoàn", texts(
            ("CS-8.1", "Mọi khoản hoàn đều do nhân viên cửa hàng duyệt."),
            ("CS-6.1", "Nhận bằng chuyển khoản hoặc tiền mặt tại quầy. "
                       "Đơn chưa thanh toán thì không có khoản hoàn."),
            ("CS-6.2", "Nhận tiền mặt cần xác minh người nhận." + cash),
            ("CS-6.3", "Chuyển khoản trong 3 đến 5 ngày làm việc sau khi duyệt."),
        )),
    }
    return {
        "version": general.version,
        "since": fields.Datetime.context_timestamp(general, general.effective_from).strftime("%d/%m/%Y"),
        "has_special": len(policies) > 1,
        "sections": {key: value for key, value in sections.items() if value[1]},
    }


class CustomerAssistant(CustomerReturns):
    @http.route("/chinh-sach-doi-tra", type="http", auth="public", website=True, methods=["GET"])
    def return_policy(self, **kw):
        return request.render("itc_return_demo.return_policy", {"policy": current_policy()})

    def _is_customer(self) -> bool:
        return request.env.user.has_group("base.group_portal")

    def _own_data(self):
        if not self._is_customer():
            return [], []
        cases, items, _blocked = self._returns_data()
        return [self._card(case) for case in cases], items

    @http.route("/tro-ly/khung", type="http", auth="public", website=True, methods=["GET"], sitemap=False)
    def assistant_content(self, **kw):
        """Nội dung khung trợ lý, chỉ tải khi khách mở."""
        cards, items = self._own_data()
        return request.render("itc_return_demo.assistant_content", {
            "policy": current_policy(), "signed": self._is_customer(),
            "public": request.env.user._is_public(), "cards": cards, "items": items,
        }, headers=[("Cache-Control", "no-store")])

    @http.route("/tro-ly/hoi", type="jsonrpc", auth="public", website=True, methods=["POST"])
    def ask(self, question: str = ""):
        if not self._is_customer():
            return {"status": "login"}
        if not isinstance(question, str) or not 0 < len(question.strip()) <= QUESTION_LIMIT:
            return {"status": "invalid"}
        policy = current_policy()
        shop = [Passage(f"{key}-{index}", title, text)
                for key, (title, texts) in (policy or {}).get("sections", {}).items()
                for index, text in enumerate(texts)]
        cards, items = self._own_data()
        return answer_question(request.env, question, shop + HOW_TO + product_passages(request.env),
                               own_passages(cards, items))
