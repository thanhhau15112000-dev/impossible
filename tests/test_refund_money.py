from dataclasses import replace

import pytest
from refund_agent.services import (
    OrderLineRef,
    OrderSnapshot,
    PaymentEvidence,
    RefundCalculation,
    TicketSnapshot,
    calculate_refund,
    check_eligibility,
)
from refund_agent.services.contracts import Promotion, RefundHistoryEntry
from refund_agent.services.refund_calc import unit_value
from refund_agent.services.settlement import SettlementState, plan
from test_refund_cases import NOW, sample, scenario


def quote(t: TicketSnapshot, order: OrderSnapshot, shop: int = 0) -> RefundCalculation:
    p = sample(shop)
    return calculate_refund(t, order, p, check_eligibility(t, order, p, NOW))


@pytest.mark.parametrize("reason,condition,charge,missing,expected", [
    ("wrong_item", "giao_sai", False, True, 400000),
    ("wrong_item", "giao_sai", True, True, 388000),
    ("damaged", "loi_nsx", True, False, 400000),
    ("damaged", "loi_nsx", False, True, 400000),
    ("doi_y", "khong_loi_da_mo", False, True, 348000),
    ("doi_y", "khong_loi_da_mo", False, False, 360000),
])
def test_box_clause(reason: str, condition: str, charge: bool, missing: bool, expected: int) -> None:
    t, order = scenario("RC01")
    assert t.inspection
    t = replace(t, reason_code=reason, missing_box=missing,
                inspection=replace(t.inspection, condition_code=condition, seal_status="broken"))
    p = sample()
    p = replace(p, parameters={**p.parameters, "missing_box_deduction_pct": 3,
                               "missing_box_applies_to_defect": charge})
    result = calculate_refund(t, order, p, check_eligibility(t, order, p, NOW))
    assert result.refund_amount == expected


def test_damaged_ticket_uses_defect_eligibility_and_fees() -> None:
    t, order = scenario("RC01")
    damaged = replace(t, reason_code="damaged")
    assert quote(damaged, order).refund_amount == 400_000
    damaged = replace(damaged, missing_box=True, missing_accessories=1)
    assert quote(damaged, order) == quote(replace(damaged, reason_code="defect"), order)


@pytest.mark.parametrize("reason", ["doi_y", "change_of_mind"])
@pytest.mark.parametrize("condition", ["loi_nsx", "defect", "giao_sai", "wrong_item"])
def test_d19_change_of_mind_conflicts_with_inspection(reason: str, condition: str) -> None:
    t, order = scenario("RC01")
    assert t.inspection
    opened = replace(t.inspection, seal_status="broken", condition_code="khong_loi_da_mo")
    normal = replace(t, reason_code=reason, inspection=opened)
    policy = sample()
    previous = check_eligibility(normal, order, policy, NOW)
    assert quote(normal, order).refund_amount == 360_000
    conflict = replace(normal, inspection=replace(opened, condition_code=condition))
    check = check_eligibility(conflict, order, policy, NOW)
    assert (check.status, check.route) == ("needs_review", "review")
    assert check.criteria[-1].clause_ref == "D19"
    for assessment in (check, previous):
        result = calculate_refund(conflict, order, policy, assessment)
        assert result.blocked_reason == "inspection_mismatch"
        assert result.refund_amount is None and not result.deductions


@pytest.mark.parametrize(
    "reason,matching,conflicting",
    [
        ("wrong_item", "giao_sai", "loi_nsx"),
        ("sai_sp", "wrong_item", "defect"),
        ("damaged", "loi_nsx", "giao_sai"),
        ("defect", "defect", "wrong_item"),
        ("hong", "damaged", "giao_sai"),
    ],
)
def test_d19_distinguishes_wrong_item_from_defect(
    reason: str, matching: str, conflicting: str
) -> None:
    t, order = scenario("RC01")
    assert t.inspection
    policy = sample()
    correct = replace(
        t,
        reason_code=reason,
        inspection=replace(t.inspection, condition_code=matching),
        state="approved",
        customer_confirmed_version=t.version,
        refund_method="bank_transfer",
    )
    previous = check_eligibility(correct, order, policy, NOW)
    amount = calculate_refund(correct, order, policy, previous)
    proposal = plan(correct, policy, amount)
    state = SettlementState(t.version, 2, shop_holds_item=True, receiver_verified=True)
    assert previous.status == "eligible" and proposal.total == 400_000
    assert state.payment_block(correct, policy, proposal, cashier_id=3, authorized=True) is None

    conflict = replace(correct, inspection=replace(t.inspection, condition_code=conflicting))
    check = check_eligibility(conflict, order, policy, NOW)
    assert (check.status, check.route, check.eligible) == ("needs_review", "review", None)
    assert check.criteria[-1].clause_ref == "D19"
    for assessment in (previous, check):
        result = calculate_refund(conflict, order, policy, assessment)
        assert result.blocked_reason == "inspection_mismatch"
        assert result.refund_amount is None and not result.deductions
        assert plan(conflict, policy, result).total is None
    assert plan(conflict, policy, amount).total is None
    assert (
        state.payment_block(conflict, policy, proposal, cashier_id=3, authorized=True)
        == "inspection_mismatch"
    )


def test_missing_payment_and_allocation() -> None:
    t, order = scenario("RC01")
    unknown = replace(order, total_collected_amount=None, collected_status="unknown")
    assert quote(t, unknown).blocked_reason == "unknown_payment"
    line = replace(order.lines[0], net_paid_amount=None, amount_status="unknown")
    assert quote(t, replace(order, lines=(line,))).blocked_reason == "unknown_allocation"
    result = quote(t, replace(order, total_collected_amount=399999))
    assert result.refund_amount is None and result.warnings == ("Vượt 1đ",)
    for code in ("RC05", "RC39"):
        result = quote(*scenario(code))
        assert result.refund_amount == 0 and result.blocked_reason == "unpaid"


def test_units_and_multiple_sources() -> None:
    assert [unit_value(1752507, 2, (i,)) for i in (1, 0)] == [876253, 876254]
    t, order = scenario("RC01")
    sources = tuple(
        PaymentEvidence(k, v, "known", v, True, t.line_ref)
        for k, v in (("a", 150000), ("b", 250000))
    )
    order = replace(order, payments=sources)
    assert quote(t, order).refund_amount == 400000
    history = RefundHistoryEntry("h", "a", t.line_ref, "reconciling", 100000)
    held = replace(order, refund_history=(history,), pending_refund_amount=100000)
    assert quote(t, held).cap_amount == 300000
    assert quote(t, held).refund_amount is None
    assert quote(t, replace(order, payments=sources * 2)).refund_amount is None


def group_case(
    price: int, kept: int, discount: int, paid: int = 900000, used: int = 0, recovered: int = 0
) -> tuple[TicketSnapshot, OrderSnapshot]:
    t, order = scenario("RC01")
    other = OrderLineRef(order.source, order.order_id, 2)
    group = Promotion(
        "voucher", kept, 1000000, discount, recovered, paid, used, 0, (other,) if kept else ()
    )
    history = (RefundHistoryEntry("old", "p2", other, "refunded", used),) if used else ()
    return replace(t, promotion=group), replace(
        order,
        lines=(replace(order.lines[0], net_paid_amount=price, promo_group_id="voucher"),),
        payments=(PaymentEvidence("p1", paid - used, "known", price, True, t.line_ref),)
        + ((PaymentEvidence("p2", used, "known", used, True, other),) if used else ()),
        total_collected_amount=paid,
        already_refunded_amount=used,
        refund_history=history,
    )


def test_voucher_first_last_and_depreciation() -> None:
    t, order = group_case(360000, 600000, 60000)
    assert quote(t, order).refund_amount == 300000
    assert quote(t, order, 1).blocked_reason == "full_group"
    t, order = group_case(540000, 0, 0, used=300000, recovered=60000)
    assert quote(t, order).refund_amount == 600000
    assert quote(replace(t, retained_gift_value=50000), order).refund_amount == 550000


def test_full_group_and_threshold() -> None:
    t, order = group_case(45000, 950000, 95000)
    result = quote(t, order)
    assert result.missing_items and result.refund_amount is None
    assert quote(*group_case(900000, 0, 0)).refund_amount == 900000
    assert quote(*group_case(200000, 1000000, 100000, 1100000)).refund_amount == 200000
    assert quote(*group_case(200000, 1100000, 100000, 1200000)).refund_amount == 200000
    assert quote(*group_case(200000, 900000, 100000, 1200000, used=200000)).refund_amount == 100000


@pytest.mark.parametrize("paid", [False, True])
def test_compensation_and_held_unit(paid: bool) -> None:
    t, order = scenario("RC01")
    if paid:
        order = replace(order, lines=(replace(order.lines[0], held_qty=1),))
        assert quote(t, order).amount_status == "not_applicable"
    else:
        result = quote(replace(t, extra_refund=20000), order)
        assert (result.refund_amount, result.extra_refund) == (400000, 20000)


def test_inspection_rule_amounts_and_blocks() -> None:
    t, order = scenario("RC01")
    t = replace(t, reason_code="damaged")
    p = sample()
    rules = [
        {"id": 1, "kind": "fixed", "amount": 20000, "reasons": ["damaged"]},
        {"id": 2, "kind": "percent", "amount": 3, "reasons": ["damaged"]},
        {"id": 3, "kind": "review", "amount": 0, "reasons": ["damaged"]},
        {"id": 4, "kind": "fixed", "amount": 500000, "reasons": ["damaged"]},
    ]
    p = replace(p, parameters={**p.parameters, "inspection_rules": rules})

    def check(*ids: int) -> RefundCalculation:
        ticket = replace(t, inspection_rule_ids=ids)
        return calculate_refund(ticket, order, p, check_eligibility(ticket, order, p, NOW))

    assert check().refund_amount == 400000
    assert check(1, 2).refund_amount == 368000
    assert check(3).blocked_reason == "inspection_rule_review"
    assert check(4).blocked_reason == "deductions_exceed_price"
    assert check(1, 1).blocked_reason == check(5).blocked_reason == "deduction_policy"
