"""Diễn giải số tiền hoàn theo từng khâu, từ bản đánh giá đã lưu. Không tính lại tiền."""

from collections.abc import Mapping
from datetime import datetime
from typing import Any, NamedTuple

from .eligibility import DEFECT_OR_WRONG_ITEM, SHOP_ZONE

_SEALS = {"intact": "Còn nguyên", "broken": "Đã mở", "not_applicable": "Không có niêm phong"}


class Stage(NamedTuple):
    name: str
    value: str
    passed: bool
    details: list[tuple[str, str]]  # (nhãn, giá trị); giá trị rỗng là một câu giải thích.


def money(value: int) -> str:
    return f"{value:,}đ".replace(",", ".")


def _day(value: str | None) -> str:
    return datetime.fromisoformat(value).astimezone(SHOP_ZONE).strftime("%d/%m/%Y") if value else "Chưa rõ"


def _deduction_label(code: str, rates: Mapping[str, Any]) -> str:
    if code.startswith("KH-"):
        return next((r["label"] for r in rates.get("inspection_rules", [])
                     if code == f"KH-{r['id']}"), "Điều khoản kiểm hàng")
    if code.endswith("2.3"):
        return f"Phí đổi trả do đã mở hộp ({rates.get('opened_box_restocking_pct')}%)"
    if code.endswith("4.1"):
        return f"Thiếu hộp ({rates.get('missing_box_deduction_pct')}%)"
    if code.endswith("4.2"):
        return f"Thiếu phụ kiện ({rates.get('missing_accessory_deduction_pct_each')}% mỗi món)"
    if code.endswith(("4.3", "D21b")):
        return "Quà tặng khách giữ lại"
    if code.endswith(("4.5", "D21a")):
        return "Thu lại ưu đãi của đơn"
    return "Khoản trừ theo chính sách"


def stages(evidence: Mapping[str, Any], *, unit_price: int, bought: int, reason: str, condition: str) -> list[Stage]:
    """Các khâu của một sản phẩm, theo đúng thứ tự đi đến số tiền."""
    calculation = evidence["calculation"]
    criteria = {item["code"]: item for item in evidence["eligibility"]["criteria"]}
    quantity = evidence["quantity"]
    result = [Stage("Yêu cầu của khách", reason, True, [
        ("Ngày yêu cầu", _day(evidence.get("requested_at"))), ("Số lượng muốn trả", f"{quantity} chiếc")])]

    deadline = criteria.pop("deadline", None)
    if deadline:
        result.append(Stage("Thời hạn trả", "Trong hạn" if deadline["passed"] else "Không đạt", bool(deadline["passed"]), [
            ("Ngày mua", _day(evidence.get("purchased_at"))), ("Ngày nhận", _day(evidence.get("received_at"))),
            ("Ngày yêu cầu", _day(evidence.get("requested_at"))), (deadline["reason"], "")]))

    inspection = evidence.get("inspection") or {}
    checks = [item for code, item in criteria.items() if code not in ("quantity", "category")]
    details = [("Kho đã nhận", f"{evidence.get('received_qty', 0)}/{quantity} chiếc")]
    if inspection.get("seal_status"):
        details.append(("Niêm phong", _SEALS.get(inspection["seal_status"], "Chưa rõ")))
    # Dòng niêm phong đã nêu ở trên, chỉ giữ các kết luận xét hoàn.
    details += [(item["reason"], "") for item in checks if not item["reason"].startswith("Tình trạng niêm phong:")]
    result.append(Stage("Kiểm hàng", condition or "Chưa kiểm", all(item["passed"] is not False for item in checks), details))

    amount = calculation.get("refund_amount")
    if amount is None:
        return result

    paid = evidence["net_paid"]
    listed = unit_price * bought
    fees = calculation["deductions"]
    withheld = sum(value for _, value in fees)
    returned = amount + withheld
    details = [(f"Giá mua {money(unit_price)} × {bought} chiếc", money(listed))]
    if paid != listed:
        details.append(("Giảm giá trên đơn" if paid < listed else "Thuế, phí trên đơn", money(paid - listed)))
    details += [("Khách đã trả cho sản phẩm này", money(paid)),
                (f"Phần trả lại {quantity}/{bought} chiếc", money(returned))]
    result.append(Stage("Giá trị phần trả", money(returned), True, details))

    rates = evidence["policy"]["parameters"]
    details = [(_deduction_label(code, rates), money(-value)) for code, value in fees]
    if not fees:
        details = [("Hàng lỗi hoặc giao sai không chịu phí mở hộp.", "")] if evidence["reason"] in DEFECT_OR_WRONG_ITEM else []
        details.append(("Không có khoản nào phải trừ.", ""))
    if evidence.get("missing_box") and evidence["reason"] in DEFECT_OR_WRONG_ITEM and (
        rates.get("missing_box_applies_to_defect") is False
    ):
        details.append(("Thiếu hộp · miễn phí do lỗi nhà sản xuất hoặc giao sai.", ""))
    result.append(Stage("Khoản trừ", money(-withheld), True, details))

    cap = calculation.get("cap_amount")
    if cap is not None:
        result.append(Stage("Giới hạn được hoàn", money(cap), amount <= cap, [
            ("Số tiền đơn đã thu", money(evidence.get("collected") or 0)),
            ("Đã hoàn trước đó cho sản phẩm này", money(calculation.get("already_refunded_amount") or 0)),
            ("Tối đa còn được hoàn", money(cap))]))
    return result


def approval_stage(approver: str | None, total: int, shift_lead_limit: int | None) -> Stage | None:
    if not approver:
        return None
    details = [("Số tiền của Ticket", money(total))]
    if shift_lead_limit is not None:
        details.append(("Trưởng ca duyệt đến", money(shift_lead_limit)))
    return Stage("Cấp duyệt", "Quản lý" if approver == "manager" else "Trưởng ca", True, details)
