"""Hỏi trợ lý ngay trên Ticket. Lượt hỏi chỉ đọc, không ghi vào hồ sơ."""

import logging
from typing import Any

import requests

from odoo import models
from odoo.exceptions import AccessError, UserError

from ..services.agent import SYSTEM_PROMPT, AgentError, ToolCall, ToolResult, redact, run_agent
from ..services.llm import open_conversation

_logger = logging.getLogger(__name__)

SOURCE_LABELS = {
    "tim_don_hang": "Kết quả tìm đơn",
    "doc_ho_so": "Hồ sơ Ticket",
    "viec_dang_cho": "Việc đang chờ",
    "tim_ticket": "Danh sách Ticket",
    "tra_chinh_sach_chung": "Chính sách chung hiện hành",
    "tra_chinh_sach": "Chính sách áp dụng",
    "doc_de_xuat": "Số tiền Odoo đã tính",
}
FIELD_LABELS = {
    "ap_dung": "Áp dụng", "buoc_tiep_theo": "Bước tiếp theo", "cach_tinh": "Cách tính",
    "chinh_sach": "Chính sách", "dang_cho": "Đang chờ", "dieu_khoan": "Điều khoản",
    "don_hang": "Đơn hàng", "dong_hang": "Dòng hàng", "ghi_chu": "Ghi chú",
    "ghi_chu_kho": "Ghi chú của kho", "ghi_chu_khach": "Ghi chú của khách", "giai_thich": "Giải thích",
    "hoa_don": "Hóa đơn", "ket_luan_kho": "Kết luận của kho", "kenh": "Kênh", "kenh_mua": "Kênh mua",
    "khach": "Khách", "lich_su_moi_nhat": "Lịch sử mới nhất", "luc_utc": "Lúc (UTC)", "ly_do": "Lý do",
    "ma": "Mã", "ma_don": "Mã đơn", "ma_ticket": "Mã Ticket", "message": "Lý do",
    "ngay_mua_utc": "Ngày mua (UTC)", "nhan_so_tien": "Loại số tiền", "niem_phong": "Niêm phong",
    "noi_dung": "Nội dung", "phien_ban": "Phiên bản", "san_pham": "Sản phẩm", "so_luong_kho_nhan": "Kho đã nhận",
    "so_luong_yeu_cau": "Số lượng yêu cầu", "so_tien": "Số tiền", "thieu": "Còn thiếu",
    "trang_thai": "Trạng thái", "viec": "Việc",
}


def _lines(value: Any, indent: str = "") -> list[str]:
    """Trình bày kết quả công cụ để nhân viên đối chiếu. Bỏ giá trị trống và tham số nội bộ."""
    lines: list[str] = []
    if isinstance(value, dict):
        for key, item in value.items():
            if key in ("error", "tham_so") or item in (None, "", [], {}):
                continue
            label = FIELD_LABELS.get(key, key)
            if isinstance(item, (dict, list)) or "\n" in str(item):
                lines.append(f"{indent}{label}:")
                lines.extend(_lines(item, indent + "  "))
            else:
                lines.append(f"{indent}{label}: {item}")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            if index and isinstance(item, dict):
                lines.append("")
            lines.extend(_lines(item, indent))
    else:
        lines.extend(indent + part for part in str(value).splitlines())
    return lines


def _source(result: ToolResult) -> dict[str, Any]:
    return {
        "label": SOURCE_LABELS.get(result.call.name, result.call.name),
        "text": "\n".join(_lines(result.data)),
        "failed": result.failed,
    }


def _post(url: str, headers: dict[str, str], body: dict[str, Any], timeout: float) -> tuple[int, Any]:
    try:
        response = requests.post(url, headers=headers, json=body, timeout=timeout, allow_redirects=False)
        return response.status_code, response.json()
    except requests.Timeout as exc:
        raise AgentError("timeout") from exc
    except (requests.RequestException, ValueError) as exc:
        raise AgentError("network") from exc


class AgentCase(models.Model):
    _inherit = "refund.case"

    def _ai_setting(self, key: str) -> str:
        value = self.env["ir.config_parameter"].sudo().get_param(f"refund.ai.{self.env.company.id}.{key}")
        return (value or "").strip()

    def ask_agent(self, question: str) -> dict[str, Any]:
        self.ensure_one()
        self.check_access("read")
        tools = self.env["refund.agent.tools"]
        if not tools._allowed() or self.company_id != self.env.company:
            raise AccessError("Không có quyền hỏi trợ lý về Ticket này.")
        if not isinstance(question, str) or not 0 < len(question.strip()) <= 1000:
            raise UserError("Câu hỏi cần từ 1 đến 1000 ký tự.")
        results: list[ToolResult] = []

        def call(name: str, arguments: Any) -> dict[str, Any]:
            data = tools._call(name, arguments)
            results.append(ToolResult(ToolCall("", name, arguments), data))
            return data

        reply: dict[str, Any] = {"version": self.version, "answer": "", "sources": []}
        try:
            provider, api_key = self._ai_setting("provider"), self._ai_setting("api_key")
            if not api_key:
                raise AgentError("not_configured")
            conversation = open_conversation(
                provider, _post, api_key, self._ai_setting("model"), SYSTEM_PROMPT, tools._specs(),
                f"Ticket đang mở: {self.name}\nCâu hỏi của nhân viên: {redact(question.strip())}",
            )
            answer = run_agent(conversation, call)
        except AgentError as exc:
            _logger.warning("Trợ lý dừng lượt hỏi: %s (%s)", exc.code, exc)
            reply["status"] = exc.code
            if exc.code == "unverified_amount" and not any(x.call.name == "doc_de_xuat" for x in results):
                # Bỏ câu trả lời, vẫn cho nhân viên xem số liệu gốc của Odoo.
                call("doc_de_xuat", {"ma_ticket": self.name})
        else:
            reply.update(status="ok", answer=answer.text)
        reply["sources"] = [_source(result) for result in results]
        return reply
