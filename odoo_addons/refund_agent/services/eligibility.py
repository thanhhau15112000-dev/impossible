"""Q03/Q08. Evaluate the customer's claim or the warehouse's later findings."""

from datetime import datetime, timedelta, timezone

from .contracts import (
    CriterionResult,
    EligibilityResult,
    EligibilityStatus,
    OrderLineData,
    OrderSnapshot,
    PolicySnapshot,
    TicketSnapshot,
    ValidationError,
    _require_utc,
)
from .policy import number

DEFECT_REASONS = ("damaged", "defect", "hong")
WRONG_ITEM_REASONS = ("sai_sp", "wrong_item")
DEFECT_OR_WRONG_ITEM = DEFECT_REASONS + WRONG_ITEM_REASONS
CHANGE_OF_MIND = ("doi_y", "change_of_mind")
CONFIRMED_DEFECT = ("loi_nsx", "defect", "damaged")
CONFIRMED_WRONG_ITEM = ("giao_sai", "wrong_item")
CONFIRMED_FAULT = CONFIRMED_DEFECT + CONFIRMED_WRONG_ITEM
SHOP_ZONE = timezone(timedelta(hours=7))


def inspection_mismatch(ticket: TicketSnapshot) -> bool:
    inspection = ticket.inspection
    if not inspection or inspection.state != "inspected":
        return False
    return finding_mismatch(ticket.reason_code, inspection.condition_code)


def finding_mismatch(reason: str, condition: str | None) -> bool:
    return (
        (reason in CHANGE_OF_MIND and condition in CONFIRMED_FAULT)
        or (reason in DEFECT_REASONS and condition in CONFIRMED_WRONG_ITEM)
        or (reason in WRONG_ITEM_REASONS and condition in CONFIRMED_DEFECT)
    )


def selected_line(ticket: TicketSnapshot, order: OrderSnapshot) -> OrderLineData | None:
    ref = ticket.line_ref
    if (ref.source, ref.order_id) != (order.source, order.order_id):
        return None
    matches = [line for line in order.lines if line.line_ref == ref]
    return matches[0] if len(matches) == 1 else None


def clause(policy: PolicySnapshot, suffix: str, fallback: str) -> str:
    refs = [ref for ref in policy.clause_refs if ref.endswith("-" + suffix)]
    return refs[0] if len(refs) == 1 else fallback


def _reject_opened_for_hygiene(category: str, rules: dict[str, object]) -> bool:
    return category in ("in_ear", "wearable") and (
        rules.get("in_ear_wearable_opened_no_defect") == "reject"
    )


def accessory_charge_applies(ticket: TicketSnapshot, policy: PolicySnapshot) -> bool:
    """A missing accessory can affect the amount without blocking the return."""
    return bool(ticket.missing_accessories) and accessory_fee_enabled(ticket.reason_code, policy)


def accessory_fee_enabled(reason: str, policy: PolicySnapshot) -> bool:
    return (
        reason not in DEFECT_OR_WRONG_ITEM
        or bool(policy.parameters["missing_accessory_applies_to_defect"])
    )


def evaluate(
    t: TicketSnapshot, order: OrderSnapshot, p: PolicySnapshot, evaluated_at: datetime
) -> EligibilityResult:
    _require_utc("evaluated_at", evaluated_at)
    criteria: list[CriterionResult] = []

    def record(code: str, ok: bool | None, ref: str, explanation: str) -> None:
        criteria.append(
            CriterionResult(
                code,
                "mandatory",
                "gray" if ok is None else "green" if ok else "red",
                ok,
                explanation,
                ref,
                t.ticket_name,
            )
        )

    def result(
        status: EligibilityStatus,
        route: str,
        reason: str | None = None,
        missing: tuple[str, ...] = (),
    ) -> EligibilityResult:
        return EligibilityResult(
            status,
            True if status == "eligible" else False if status == "ineligible" else None,
            p.version,
            tuple(criteria),
            missing,
            reason,
            route,
            t.ticket_id,
            t.version,
            p.policy_id,
            t.line_ref,
        )

    def need(key: str, ref: str) -> EligibilityResult:
        record(key, None, ref, "Cần bổ sung hoặc xác minh dữ liệu.")
        return result("missing_data", "review", key, (key,))

    line = selected_line(t, order)
    if (
        not line
        or t.company_id != order.company_id
        or order.company_id != p.company_id
        or t.partner_id != order.partner_id
    ):
        raise ValidationError("Sai dòng bán, công ty hoặc khách hàng.")
    if t.state in ("cancelled", "closed", "paid"):
        return result("ineligible", "blocked", "inactive_ticket")
    if p.missing_data or p.return_window_days is None or not p.policy_id:
        return need(next(iter(p.missing_data), "policy_at_purchase"), "D02")
    if (
        not order.purchased_at
        or order.purchased_at < p.effective_from
        or (p.effective_to and order.purchased_at >= p.effective_to)
        or (line.policy_version and line.policy_version != p.version)
    ):
        return need("policy_at_purchase", "D02")
    if line.delivered_qty is None:
        return need("delivered_qty", "D31")
    available = min(line.ordered_qty, line.delivered_qty) - line.returned_qty - line.held_qty
    valid_qty = (
        0 <= line.returned_qty <= line.ordered_qty
        and 0 <= t.held_by_ticket <= min(line.held_qty, t.requested_qty)
        and type(t.requested_qty) is int
        and 0 < t.requested_qty <= available + t.held_by_ticket
    )
    record("quantity", valid_qty, "D31", f"Có thể xét {available + t.held_by_ticket} chiếc.")
    if not valid_qty:
        return result("ineligible", "blocked", "quantity")
    if line.serial_numbers and (t.serial_number not in line.serial_numbers or t.requested_qty != 1):
        record("serial", None, clause(p, "3.4", "D19"), "Quản lý cần xác minh số sê-ri.")
        return result("needs_review", "review", "serial_mismatch")
    anchor = order.received_at if order.source == "sales" else order.purchased_at
    if not anchor or not t.requested_at or t.requested_at < anchor or t.requested_at > evaluated_at:
        return need("received_at" if not anchor else "requested_at", "D12a")
    days = (t.requested_at.astimezone(SHOP_ZONE).date() - anchor.astimezone(SHOP_ZONE).date()).days
    within = days <= p.return_window_days
    record("deadline", within, "D12a", f"Ngày {days}, hạn {p.return_window_days} ngày.")
    inspection = t.inspection
    if inspection and (
        inspection.state == "fault_not_reproduced" or inspection.condition_code == "fault_not_reproduced"
    ):
        record("inspection", None, clause(p, "2.6", "D11c"), "Chưa tái hiện được lỗi.")
        return result("needs_review", "review", "fault_not_reproduced")
    checked = inspection is not None and inspection.state == "inspected"
    seal = inspection.seal_status if inspection and checked else t.claimed_seal_status
    condition = inspection.condition_code if inspection and checked else t.claimed_condition
    special = p.parameters.get("special_categories")
    if not isinstance(special, dict):
        return need("special_categories", "D11a")
    if inspection_mismatch(t):
        claim = "đổi ý"
        if t.reason_code in DEFECT_REASONS:
            claim = "hàng lỗi"
        elif t.reason_code in WRONG_ITEM_REASONS:
            claim = "giao sai"
        finding = "giao sai" if condition in CONFIRMED_WRONG_ITEM else "hàng lỗi"
        record(
            "inspection",
            None,
            "D19",
            f"Khách khai {claim} nhưng kho ghi nhận {finding}. "
            "Cần nhân viên xác minh trước khi tính tiền hoàn.",
        )
        return result("needs_review", "review", "inspection_mismatch")
    category = line.product_category
    if not category:
        return need("category", "D11a")
    if category in ("software_key", "in_ear", "wearable", "account_device"):
        required = {
            "software_key": "software_key_activated",
            "in_ear": "in_ear_wearable_opened_no_defect",
            "wearable": "in_ear_wearable_opened_no_defect",
            "account_device": "account_locked_device_not_logged_out",
        }
        if required[category] not in special:
            return need("category_rule", "D11a")
    record("category", True, "D11a", f"Nhóm hàng: {category}")
    if category == "software_key":
        if t.activated is None:
            return need("activation", clause(p, "3.1", "D11a"))
        if t.activated and special.get("software_key_activated") == "reject":
            record("activation", False, clause(p, "3.1", "D11a"), "Đã kích hoạt.")
            return result("ineligible", "reject", "activated")
    if category == "account_device" and t.logged_out is not True:
        return need("logout", clause(p, "3.3", "D19"))
    if condition == "loi_nguoi_dung" or (inspection and inspection.misuse_detected):
        record("misuse", False, clause(p, "2.5", "D20"), "Cần báo giá trước khi sửa.")
        return result("ineligible", "paid_repair", "misuse")
    if t.reason_code in DEFECT_OR_WRONG_ITEM:
        if checked and condition not in CONFIRMED_FAULT:
            return need("inspection", "D11c")
        if not checked and not condition:
            return need("claimed_condition", "D11a")
        if not within or t.wants_exchange:
            if days <= number(p, "exchange_window_days"):
                record(
                    "exchange",
                    True,
                    clause(p, "2.2" if not within else "2.1", "D11a"),
                    "Trong hạn đổi hàng.",
                )
                return result("ineligible", "exchange", "exchange")
            if t.warranty_valid is None:
                return need("warranty", "D11a")
            record(
                "warranty",
                t.warranty_valid,
                clause(p, "2.4" if t.warranty_valid else "2.5", "D20"),
                "Đối chiếu thời hạn bảo hành.",
            )
            return result("ineligible", "repair" if t.warranty_valid else "paid_repair", "warranty")
        record("defect", True, clause(p, "2.1", "D11a"), "Trong hạn hoàn do lỗi hoặc giao sai.")
    elif t.reason_code in CHANGE_OF_MIND or t.reason_code in ("khong_nhu_mo_ta", "not_as_described"):
        if not within:
            record("change", False, clause(p, "2.3", "D11a"), "Quá hạn hoàn.")
            return result("ineligible", "reject", "expired")
        hygiene = _reject_opened_for_hygiene(category, special)
        ref = clause(p, "3.2" if hygiene else "2.3", "D11b")
        if seal not in ("intact", "broken", "not_applicable"):
            return need("seal", ref)
        if (condition or "").strip().lower() in ("", "unknown"):
            return need("inspection" if checked else "claimed_condition", ref)
        if seal == "broken" and hygiene:
            if condition in CONFIRMED_FAULT:
                return need("inspection", ref)
            record("hygiene", False, ref, "Hàng vệ sinh cá nhân không lỗi đã mở hộp.")
            return result("ineligible", "reject", "hygiene")
        record("seal", True, ref, f"Tình trạng niêm phong: {seal}")
    else:
        return result(
            "needs_review", "consult" if t.reason_code == "consult" else "review", "other_reason"
        )
    if type(t.missing_accessories) is not int or t.missing_accessories < 0:
        return need("deduction_basis", clause(p, "4.2", "D22"))
    if t.missing_accessories:
        applies = accessory_charge_applies(t, p)
        note = "Khấu trừ theo chính sách." if applies else "Không khấu trừ cho trường hợp này."
        criteria.append(
            CriterionResult(
                "accessories", "reference", "yellow" if applies else "green", None,
                f"Thiếu {t.missing_accessories} loại phụ kiện. {note}",
                clause(p, "4.2", "D22"), t.ticket_name,
            )
        )
    record(
        "inspection",
        True if checked else None,
        "D18",
        "Đã kiểm hàng" if checked else "Sơ bộ theo lời khai, chưa được chi.",
    )
    return result("eligible", "refund")
