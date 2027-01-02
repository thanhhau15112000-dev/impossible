"""Trang chính sách công khai và dữ liệu cho trợ lý phía khách."""

from odoo import http
from odoo.addons.refund_agent.models.policy_answers import current_terms, lookup_terms
from odoo.http import request

from .chat import HOW_TO, QUESTION_LIMIT, Passage, answer_question, own_passages, product_passages
from .portal import CustomerReturns


def current_policy() -> dict | None:
    """Chính sách chung đang hiệu lực của công ty, viết lại cho khách đọc.

    Số ngày và tỷ lệ lấy từ bản ghi chính sách. Câu nào không có điều khoản
    tương ứng trong chính sách thì không hiện.
    """
    return current_terms(request.env["refund.policy"].sudo())


class CustomerAssistant(CustomerReturns):
    @http.route("/chinh-sach-doi-tra", type="http", auth="public", website=True, methods=["GET"])
    def return_policy(self, **kw):
        policy = current_policy()
        return request.render("itc_return_demo.return_policy", {
            "policy": policy, "answer": lookup_terms(policy, kw["question"]) if "question" in kw else None,
        }, headers=[("Cache-Control", "no-store")])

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
