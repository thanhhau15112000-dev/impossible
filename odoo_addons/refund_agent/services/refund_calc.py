"""Q05/Q06. Whole VND, original unit positions and shared voucher balance."""

from dataclasses import replace
from typing import Any

from .contracts import (
    EligibilityResult,
    OrderSnapshot,
    PolicySnapshot,
    RefundCalculation,
    TicketSnapshot,
    ValidationError,
)
from .eligibility import (
    CHANGE_OF_MIND,
    DEFECT_OR_WRONG_ITEM,
    accessory_charge_applies,
    clause,
    inspection_mismatch,
    selected_line,
)
from .policy import number


def unit_value(total: int, quantity: int, positions: tuple[int, ...]) -> int:
    """Zero-based positions keep each original unit's remainder across returns."""
    if (
        type(total) is not int
        or total < 0
        or quantity <= 0
        or not positions
        or len(set(positions)) != len(positions)
        or any(type(i) is not int or not 0 <= i < quantity for i in positions)
    ):
        raise ValidationError("Phân bổ số lượng không hợp lệ.")
    base, remainder = divmod(total, quantity)
    return base * len(positions) + sum(i < remainder for i in positions)


def inspection_rates(reason: str, policy: PolicySnapshot) -> tuple[int, int | None, int]:
    """Percentage per condition. None means the missing box is exempt."""
    charge_box = reason not in DEFECT_OR_WRONG_ITEM or policy.parameters["missing_box_applies_to_defect"]
    return (
        number(policy, "opened_box_restocking_pct") if reason in CHANGE_OF_MIND else 0,
        number(policy, "missing_box_deduction_pct") if charge_box else None,
        number(policy, "missing_accessory_deduction_pct_each"),
    )


def _inspection_rules(policy: PolicySnapshot) -> list[dict[str, Any]]:
    rules = policy.parameters.get("inspection_rules", [])
    if not isinstance(rules, list) or any(
        not isinstance(rule, dict) or type(rule.get("id")) is not int
        or not isinstance(rule.get("reasons"), list) or "kind" not in rule
        for rule in rules
    ):
        raise ValidationError("Điều khoản kiểm hàng không hợp lệ.")
    return rules


def _fees(t: TicketSnapshot, policy: PolicySnapshot, base: int) -> tuple[tuple[str, int], ...]:
    opened, box, accessory = inspection_rates(t.reason_code, policy)
    rates: list[tuple[str, int]] = []
    if t.reason_code in CHANGE_OF_MIND and t.inspection and t.inspection.seal_status == "broken":
        rates.append(("2.3", opened))
    if t.missing_box and box is not None:
        rates.append(("4.1", box))
    if accessory_charge_applies(t, policy):
        rates.append(("4.2", accessory * t.missing_accessories))
    deductions = []
    selected = set(t.inspection_rule_ids)
    if len(selected) != len(t.inspection_rule_ids):
        raise ValidationError("Điều khoản bị lặp.")
    for rule in _inspection_rules(policy):
        if rule["id"] not in selected:
            continue
        selected.remove(rule["id"])
        if t.reason_code not in rule["reasons"] or rule["kind"] not in ("fixed", "percent"):
            raise ValidationError("Cần xác minh điều khoản kiểm hàng.")
        value = rule["amount"]
        if type(value) is not int or value <= 0 or (rule["kind"] == "percent" and value > 100):
            raise ValidationError("Mức trừ không hợp lệ.")
        code = f"KH-{rule['id']}"
        if rule["kind"] == "percent":
            rates.append((code, value))
        else:
            deductions.append((code, value))
    if selected:
        raise ValidationError("Điều khoản không thuộc phiên bản chính sách.")
    accumulated = rounded = 0
    for suffix, rate in rates:
        accumulated += base * rate
        current = (accumulated + 49) // 100
        code = suffix if suffix.startswith("KH-") else clause(policy, suffix, "D22")
        deductions.append((code, current - rounded))
        rounded = current
    if t.retained_gift_value:
        if policy.parameters.get("missing_gift_deduction_mode") != "historical_list_price":
            raise ValidationError("Thiếu chính sách quà tặng.")
        deductions.append((clause(policy, "4.3", "D21b"), t.retained_gift_value))
    return tuple(deductions)


def calculate(
    t: TicketSnapshot, order: OrderSnapshot, p: PolicySnapshot, eligibility: EligibilityResult
) -> RefundCalculation:
    return replace(
        _calculate(t, order, p, eligibility),
        ticket_id=t.ticket_id,
        ticket_version=t.version,
        line_ref=t.line_ref,
        policy_id=p.policy_id,
        policy_version=p.version,
    )


def _calculate(
    t: TicketSnapshot, order: OrderSnapshot, p: PolicySnapshot, eligibility: EligibilityResult
) -> RefundCalculation:
    def stop(reason: str, cap: int | None = None) -> RefundCalculation:
        return RefundCalculation(
            "unknown",
            None,
            cap_amount=cap,
            blocked_reason=reason,
            missing_data=(reason,),
        )

    line = selected_line(t, order)
    if (
        not line
        or order.company_id != p.company_id
        or t.company_id != p.company_id
        or t.partner_id != order.partner_id
        or eligibility.policy_version != p.version
        or (
            eligibility.ticket_id,
            eligibility.ticket_version,
            eligibility.policy_id,
            eligibility.line_ref,
        )
        != (t.ticket_id, t.version, p.policy_id, t.line_ref)
        or p.missing_data
        or t.state in ("closed", "cancelled", "paid")
    ):
        return stop("stale_context")
    if inspection_mismatch(t):
        return stop("inspection_mismatch")
    if (
        order.total_collected_amount == 0
        and not order.refund_history
        and not order.missing_data
        and not order.already_refunded_amount
        and not order.pending_refund_amount
        and not any(item.collected_amount for item in order.payments)
        and eligibility.blocked_reason in (None, "received_at")
    ):
        return RefundCalculation(
            "known",
            0,
            cap_amount=0,
            basis_refs=(clause(p, "6.1", "D13"),),
            blocked_reason="unpaid",
        )
    if eligibility.status == "ineligible" or eligibility.route == "consult":
        return RefundCalculation("not_applicable", None, blocked_reason=eligibility.blocked_reason)
    if eligibility.eligible is not True or eligibility.status != "eligible":
        return stop(eligibility.blocked_reason or "eligibility")
    if (
        not t.inspection
        or t.inspection.state != "inspected"
        or t.received_qty != t.requested_qty
        or t.eligible_qty != t.requested_qty
    ):
        return stop("inspection")
    if not t.requested_at or not p.policy_id:
        return stop("missing_context")
    if order.missing_data:
        return stop(order.missing_data[0])
    if order.total_collected_amount is None or order.total_collected_amount < 0:
        return stop("unknown_payment")
    if order.total_collected_amount == 0:
        return stop("payment_conflict")
    if line.net_paid_amount is None or line.net_paid_amount < 0:
        return stop("unknown_allocation")
    if (
        order.already_refunded_amount is None
        or order.pending_refund_amount is None
        or min(order.already_refunded_amount, order.pending_refund_amount) < 0
    ):
        return stop("refund_history")
    if any(
        type(v) is not int or v < 0
        for v in (t.missing_accessories, t.retained_gift_value, t.extra_refund)
    ):
        return stop("deduction_basis")
    payments: dict[str, int] = {}
    source_limits: dict[str, int] = {}
    for payment in order.payments:
        if payment.verified and payment.collected_amount is not None:
            previous = source_limits.setdefault(payment.source_key, payment.collected_amount)
            if previous != payment.collected_amount:
                return stop("payment_conflict")
        if payment.line_ref != t.line_ref:
            continue
        if (
            not payment.verified
            or payment.collected_amount is None
            or payment.allocated_to_line is None
            or not payment.source_key
            or payment.source_key in payments
            or not 0 <= payment.allocated_to_line <= payment.collected_amount
        ):
            return stop("payment_evidence")
        payments[payment.source_key] = payment.allocated_to_line
    if not payments:
        return stop("payment_evidence")
    consumed = 0
    seen = set()
    paid = pending = 0
    for entry in order.refund_history:
        key = (entry.reference_key, entry.payment_source_key, entry.line_ref)
        if entry.refund_amount is None or entry.refund_amount < 0 or key in seen:
            return stop("refund_history")
        seen.add(key)
        if entry.payment_source_key in source_limits:
            source_limits[entry.payment_source_key] -= entry.refund_amount
        if entry.status == "refunded":
            paid += entry.refund_amount
        else:
            pending += entry.refund_amount
        if entry.line_ref == t.line_ref:
            consumed += entry.refund_amount
            if entry.payment_source_key not in payments:
                return stop("payment_source")
            payments[entry.payment_source_key] -= entry.refund_amount
    if (
        paid != order.already_refunded_amount
        or pending != order.pending_refund_amount
        or min(payments.values()) < 0
    ):
        return stop("refund_history")
    if line.ordered_qty <= 0 or not 0 < t.requested_qty <= line.ordered_qty:
        return stop("quantity")
    if (
        not t.unit_indices
        and line.net_paid_amount % line.ordered_qty
        and t.requested_qty != line.ordered_qty
    ):
        return stop("unit_indices")
    positions = t.unit_indices or tuple(range(t.requested_qty))
    if len(positions) != t.requested_qty:
        return stop("unit_indices")
    base = unit_value(line.net_paid_amount, line.ordered_qty, positions)
    try:
        if any(rule["id"] in t.inspection_rule_ids and rule["kind"] == "review"
               for rule in _inspection_rules(p)):
            return stop("inspection_rule_review")
        fees = _fees(t, p, base)
    except (KeyError, ValidationError):
        return stop("deduction_policy")
    withheld = sum(value for _, value in fees)
    amount = base - withheld
    source_cap = sum(min(value, source_limits[key]) for key, value in payments.items())
    line_cap = min(line.net_paid_amount - consumed, source_cap)
    group = t.promotion
    if line.promo_group_id or group:
        if not group or group.group_id != line.promo_group_id or not group.group_id:
            return stop("promotion")
        if min(
            group.remaining_before_discount,
            group.threshold,
            group.discount_on_kept_items,
            group.recovered,
            group.group_paid,
            group.group_used,
            group.prior_deductions,
        ) < 0 or any(
            (ref.source, ref.order_id) != (order.source, order.order_id) for ref in group.kept_lines
        ):
            return stop("group_balance")
        available = group.group_paid - group.group_used - group.prior_deductions
        if group.adjustment is not None:
            delta = group.adjustment
            lost = group.remaining_before_discount < group.threshold
            if (type(delta) is not int or available < 0 or delta < -group.recovered
                    or delta > group.discount_on_kept_items
                    or p.voucher_rule not in ("return_full_group", "recover_difference")):
                return stop("group_balance")
            if group.kept_lines and (delta >= amount or
                    (group.combo and not p.parameters.get("combo_allow_split")) or
                    (lost and p.voucher_rule == "return_full_group")):
                return RefundCalculation("not_applicable", None, missing_items=group.kept_lines,
                                         blocked_reason="full_group")
            if delta > 0:
                fees += ((clause(p, "4.5", "D21a"), delta),)
            amount -= delta
            line_cap = min(line_cap + max(0, -delta), available, sum(source_limits.values()))
        elif not group.kept_lines:
            if available < 0:
                return stop("group_balance")
            if group.remaining_before_discount or group.discount_on_kept_items:
                return stop("group_balance")
            # Final return restores previously recovered discount, never twice.
            amount = available - withheld
            line_cap = min(line_cap + group.recovered, available, sum(source_limits.values()))
            if amount > base + group.recovered:
                return stop("group_balance")
        else:
            lost = group.remaining_before_discount < group.threshold
            recover = max(0, group.discount_on_kept_items - group.recovered) if lost else 0
            if lost and p.voucher_rule not in ("return_full_group", "recover_difference"):
                return stop("voucher_rule")
            if (
                (group.combo and not p.parameters.get("combo_allow_split"))
                or (lost and p.voucher_rule == "return_full_group")
                or recover > amount
            ):
                return RefundCalculation(
                    "not_applicable",
                    None,
                    missing_items=group.kept_lines,
                    blocked_reason="full_group",
                )
            if recover:
                fees += ((clause(p, "4.5", "D21a"), recover),)
                amount -= recover
            line_cap = min(line_cap, available)
    cap = min(line_cap, order.total_collected_amount - paid - pending)
    if amount < 0:
        return stop("deductions_exceed_price")
    if amount > cap:
        return RefundCalculation(
            "unknown",
            None,
            cap_amount=cap,
            blocked_reason="exceeds_collected",
            warnings=(f"Vượt {amount - cap}đ",),
        )
    return RefundCalculation(
        "known",
        amount,
        t.extra_refund,
        fees,
        cap,
        consumed,
        basis_refs=tuple(dict.fromkeys(
            [c.clause_ref for c in eligibility.criteria if c.clause_ref]
            + [code for code, _ in fees]
        )),
    )
