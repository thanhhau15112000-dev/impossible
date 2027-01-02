"""Công cụ chỉ đọc của agent. Agent trên Ticket và máy chủ MCP cùng gọi qua ``_call``.

Mọi công cụ chạy bằng quyền của người đang đăng nhập, không dùng ``sudo()``.
"""

import json
from typing import Any

from odoo import api, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import html2plaintext

from .policy_answers import current_terms, lookup_terms
from ..services import get_policy, lookup_order
from ..services.agent import redact_data
from ..services.contracts import OrderLineRef, RefundServiceError

ROLES = ("intake", "inspection", "manager", "payout", "admin", "report")


def _text_input(description: str, **extra: Any) -> dict[str, Any]:
    return {"type": "string", "description": description, **extra}


def _schema(**properties: dict[str, Any]) -> dict[str, Any]:
    return {"type": "object", "properties": properties,
            "required": list(properties), "additionalProperties": False}


TICKET = _text_input("Mã Ticket, ví dụ RF/2026/00001")
TOOLS = [
    {"name": "tim_don_hang",
     "description": "Tìm đơn bán online hoặc tại quầy theo mã đơn hoặc số hóa đơn.",
     "input_schema": _schema(ma=_text_input("Mã đơn hoặc số hóa đơn"),
                             kieu=_text_input("Loại mã", enum=["order_code", "invoice"]))},
    {"name": "doc_ho_so",
     "description": "Đọc một Ticket: trạng thái, dòng hàng, kết quả kiểm, lịch sử và bước tiếp theo.",
     "input_schema": _schema(ma_ticket=TICKET)},
    {"name": "tra_chinh_sach_chung",
     "description": "Tra chính sách chung hiện hành theo câu hỏi hoặc mã điều khoản, không cần Ticket.",
     "input_schema": _schema(cau_hoi=_text_input("Câu hỏi chính sách tối đa 100 ký tự"))},
    {"name": "tra_chinh_sach",
     "description": "Đọc phiên bản chính sách và điều khoản áp dụng cho các dòng hàng của Ticket.",
     "input_schema": _schema(ma_ticket=TICKET)},
    {"name": "doc_de_xuat",
     "description": "Đọc số tiền hoàn Odoo đã tính cho Ticket và cách tính. Không tính lại.",
     "input_schema": _schema(ma_ticket=TICKET)},
    {"name": "viec_dang_cho",
     "description": "Liệt kê Ticket đang đến lượt tài khoản này xử lý, theo vai trò được cấp.",
     "input_schema": _schema()},
    {"name": "tim_ticket",
     "description": "Tìm Ticket theo mã đơn hiển thị trên Ticket.",
     "input_schema": _schema(ma_don=_text_input("Mã đơn, ví dụ SO001 hoặc POS101"))},
]
# Công cụ chỉ hiện với các vai này. Công cụ không nêu ở đây thì mọi vai hoàn tiền đều thấy.
TOOL_ROLES = {"viec_dang_cho": ("intake", "inspection", "manager", "payout")}
SCAN_LIMIT = 200


class RefundAgentTools(models.AbstractModel):
    _name = "refund.agent.tools"
    _description = "Công cụ đọc dữ liệu hoàn tiền cho agent"

    @api.model
    def _allowed(self, roles: tuple[str, ...] = ROLES) -> bool:
        return any(self.env.user.has_group("refund_agent.group_refund_" + role) for role in roles)

    @api.model
    def _specs(self) -> list[dict[str, Any]]:
        return [tool for tool in TOOLS if self._allowed(TOOL_ROLES.get(tool["name"], ROLES))]

    @api.model
    def _call(self, name: str, arguments: Any) -> dict[str, Any]:
        """Kiểm tham số, chạy công cụ và che thông tin liên hệ trong kết quả."""
        spec = next((tool for tool in TOOLS if tool["name"] == name), None)
        if not spec:
            return {"error": "unknown_tool", "message": "Không có công cụ này."}
        properties = spec["input_schema"]["properties"]
        if (not isinstance(arguments, dict) or set(arguments) != set(properties)
                or not all(isinstance(value, str) and 0 < len(value.strip()) <= 100 for value in arguments.values())
                or any("enum" in rule and arguments[key] not in rule["enum"] for key, rule in properties.items())):
            return {"error": "invalid_arguments", "message": "Tham số không hợp lệ."}
        if not self._allowed():
            return {"error": "permission", "message": "Tài khoản không có quyền hoàn tiền."}
        if spec not in self._specs():
            return {"error": "permission", "message": "Vai trò của tài khoản không dùng công cụ này."}
        try:
            data = getattr(self, "_tool_" + name)(**{key: value.strip() for key, value in arguments.items()})
        except AccessError:
            return {"error": "permission", "message": "Tài khoản không có quyền đọc dữ liệu này."}
        except (RefundServiceError, UserError) as exc:
            return {"error": "rejected", "message": str(exc)}
        return redact_data(data)

    def _case(self, code: str) -> Any:
        case = self.env["refund.case"].search(
            [("name", "=", code), ("company_id", "=", self.env.company.id)], limit=1)
        if not case:
            raise UserError("Không tìm thấy Ticket trong công ty hiện tại.")
        return case

    def _label(self, record: Any, field: str) -> str:
        value = record[field]
        return dict(record._fields[field]._description_selection(self.env)).get(value, value or "")

    def _ticket_list(self, domain: list[Any], keep: Any) -> dict[str, Any]:
        """Lọc theo giá trị đang hiển thị trên Ticket, trong các Ticket mới nhất."""
        cases = self.env["refund.case"].search(
            [("company_id", "=", self.env.company.id), *domain], order="id desc", limit=SCAN_LIMIT + 1)
        found = cases[:SCAN_LIMIT].filtered(keep)
        return {
            "tong": len(found),
            "chua_xet_het": len(cases) > SCAN_LIMIT,
            "ticket": [{
                "ma_ticket": case.name,
                "trang_thai": self._label(case, "state"),
                "ma_don": case.flow_order or None,
                "san_pham": case.flow_product or None,
                "luot_xu_ly": case.turn_hint or None,
                "buoc_tiep_theo": case.next_hint or None,
            } for case in found[:20]],
        }

    def _tool_viec_dang_cho(self) -> dict[str, Any]:
        return self._ticket_list([("state", "not in", ("closed", "cancelled"))], lambda case: case.turn_mine)

    def _tool_tim_ticket(self, ma_don: str) -> dict[str, Any]:
        return self._ticket_list([], lambda case: (case.flow_order or "").upper() == ma_don.upper())

    def _tool_tim_don_hang(self, ma: str, kieu: str) -> dict[str, Any]:
        results = lookup_order(self.env["refund.order.lookup"]._lookup_session(), ma, kieu)
        return {"don_hang": [{
            "kenh": row.source,
            "ma_don": row.order_name,
            "ngay_mua_utc": row.purchased_at.isoformat() if row.purchased_at else None,
            "khach": row.masked_customer,
            "hoa_don": [invoice.name for invoice in row.invoices],
        } for row in results]}

    def _tool_doc_ho_so(self, ma_ticket: str) -> dict[str, Any]:
        case = self._case(ma_ticket)
        events = self.env["refund.event"].search([("case_id", "=", case.id)], order="id desc", limit=10)
        return {
            "ma_ticket": case.name,
            "phien_ban": case.version,
            "trang_thai": self._label(case, "state"),
            "kenh_mua": self._label(case, "purchase_channel"),
            "don_hang": case.flow_order or None,
            "buoc_tiep_theo": case.next_hint or None,
            "dang_cho": case.turn_hint or None,
            "dong_hang": [{
                "san_pham": line.return_product,
                "so_luong_yeu_cau": line.requested_qty,
                "so_luong_kho_nhan": line.received_qty,
                "ly_do": self._label(line, "reason_code"),
                "ket_luan_kho": line.conclusion,
                "niem_phong": self._label(line, "return_seal") or None,
                "ghi_chu_khach": line.customer_note or None,
                "ghi_chu_kho": line.inspection_note or None,
            } for line in case.line_ids],
            "lich_su_moi_nhat": [{
                "viec": event.audit_title,
                "luc_utc": event.create_date.isoformat(timespec="minutes"),
            } for event in events],
        }

    def _applied_policy(self, case: Any, line: Any) -> Any:
        """Chính sách lúc mua của dòng. Vai không đọc được đơn bán thì lấy theo đánh giá hiện tại."""
        Policy = self.env["refund.policy"]
        try:
            source = line.sale_line_id or line.pos_line_id
            ref = OrderLineRef("sales" if line.sale_line_id else "pos", source.order_id.id, source.id)
            return Policy.browse(get_policy(Policy._session(), ref, line.reason_code).policy_id or [])
        except (AccessError, RefundServiceError):
            row = case.current_assessment_id
            if row and row.has_access("read") and row.policy_id:
                return row.policy_id
            raise

    def _tool_tra_chinh_sach_chung(self, cau_hoi: str) -> dict[str, Any]:
        return lookup_terms(current_terms(self.env["refund.policy"], internal=True), cau_hoi)

    def _tool_tra_chinh_sach(self, ma_ticket: str) -> dict[str, Any]:
        case = self._case(ma_ticket)
        rows = []
        for line in case.line_ids:
            policy = self._applied_policy(case, line)
            if not policy:
                rows.append({"san_pham": line.return_product,
                             "thieu": "Chưa xác định được chính sách tại thời điểm mua."})
                continue
            clauses = self.env["refund.policy.clause"].search([("policy_id", "=", policy.id)], order="code")
            rows.append({
                "san_pham": line.return_product,
                "chinh_sach": policy.name,
                "ma": policy.code,
                "phien_ban": policy.version,
                "tham_so": json.loads(policy.parameters),
                "dieu_khoan": [{"ma": clause.code, "noi_dung": clause.summary} for clause in clauses],
            })
        return {"ma_ticket": case.name, "ap_dung": rows}

    def _tool_doc_de_xuat(self, ma_ticket: str) -> dict[str, Any]:
        """Đọc đúng các trường Ticket đang hiển thị cho người dùng này."""
        case = self._case(ma_ticket)
        breakdown = case.amount_breakdown
        return {
            "ma_ticket": case.name,
            "phien_ban": case.version,
            "so_tien": case.flow_amount or None,
            "nhan_so_tien": case.amount_label if case.flow_amount else None,
            "cach_tinh": html2plaintext(breakdown) if breakdown else None,
            "giai_thich": case.flow_message or None,
            "ghi_chu": None if case.flow_amount else
            "Chưa có số tiền hoàn xem được: Ticket chưa tính, thông tin đã đổi, hoặc tài khoản không có quyền.",
            "buoc_tiep_theo": case.next_hint or None,
        }
