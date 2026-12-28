from dataclasses import replace
from datetime import timedelta

import pytest
from refund_agent.services import ValidationError, calculate_refund, check_eligibility
from refund_agent.services.policy import validate_policy
from refund_agent.services.settlement import SettlementState, approval_block, plan
from test_refund_cases import NOW, sample, scenario
from test_refund_money import quote


def test_cancel_before_payout_and_withdrawal() -> None:
    t, order = scenario("RC01")
    p = sample()
    ticket = replace(
        t, state="approved", customer_confirmed_version=1, refund_method="bank_transfer"
    )
    state = SettlementState(1, 2, shop_holds_item=True, receiver_verified=True)
    held, decision = state.request_cancel(
        version=1, owner_verified=True, reason="Muốn nhận lại chuột"
    )
    assert held.cancel_hold == "requested" and decision == "hold_for_manager"
    assert held.request_cancel(version=1, owner_verified=True, reason="Gửi lại")[0] == held
    assert (
        held.payment_block(
            ticket, p, plan(ticket, p, quote(ticket, order)), cashier_id=3, authorized=True
        )
        == "hold"
    )
    assert approval_block(held.cancel_hold, held.cancel_version, 2) == "hold"
    review = held.reassess_cancel(authorized=True, reason="Khách rút yêu cầu")
    assert review.approved_version is None
    assert approval_block(review.cancel_hold, review.cancel_version, 1) == "stale_approval"
    assert approval_block(review.cancel_hold, review.cancel_version, 2) is None
    assert review.request_cancel(version=1, owner_verified=True, reason="Lặp")[0] == review
    approved = replace(review, approved_version=2, approver_id=2)
    fresh = replace(ticket, version=2, customer_confirmed_version=2)
    proposal = plan(fresh, p, quote(fresh, order))
    assert approved.payment_block(fresh, p, proposal, cashier_id=3, authorized=True) == "hold"
    for blocked in (
        held,
        review,
        replace(approved, payout="pending"),
        replace(approved, payout="reconciling"),
        replace(approved, shop_holds_item=False),
        replace(approved, shipment_open=True),
        replace(approved, fees_open=True),
    ):
        with pytest.raises(ValidationError):
            blocked.release_hold(manager_authorized=True, new_version=2, customer_confirmed=2)
    with pytest.raises(ValidationError):
        approved.release_hold(manager_authorized=False, new_version=2, customer_confirmed=2)
    released = approved.release_hold(manager_authorized=True, new_version=2, customer_confirmed=2)
    assert released.cancel_hold == "none"
    assert released.payment_block(fresh, p, proposal, cashier_id=3, authorized=True) is None
    assert (
        released.payment_block(
            ticket, p, plan(ticket, p, quote(ticket, order)), cashier_id=3, authorized=True
        )
        == "stale_approval"
    )


def test_policy_at_purchase_and_old_assessment() -> None:
    t, order = scenario("RC01")
    assert order.received_at is not None
    t = replace(t, requested_at=order.received_at + timedelta(days=10))
    old = replace(sample(1), effective_to=order.received_at + timedelta(days=5))
    new = replace(sample(), effective_from=old.effective_to or NOW)
    later = NOW + timedelta(days=10)
    approved = check_eligibility(t, order, old, later)
    assert calculate_refund(t, order, old, approved).refund_amount == 400000
    assert check_eligibility(t, order, new, later).status == "missing_data"
    assert (
        calculate_refund(replace(t, version=2), order, old, approved).blocked_reason
        == "stale_context"
    )
    assert calculate_refund(t, order, new, approved).blocked_reason == "stale_context"


@pytest.mark.parametrize("shop,days", [(0, 7), (1, 15)])
def test_boundary_and_delayed_inspection(shop: int, days: int) -> None:
    t, order = scenario("RC01")
    assert order.received_at
    for extra, route in [(0, "refund"), (1, "exchange")]:
        current = replace(t, requested_at=order.received_at + timedelta(days=days + extra))
        assert (
            check_eligibility(current, order, sample(shop), NOW + timedelta(days=40)).route == route
        )


@pytest.mark.parametrize(
    "key,value",
    [
        ("require_human_approval", False),
        ("rounding_unit_vnd", 1000),
        ("missing_box_deduction_pct", -1),
        ("opened_box_restocking_pct", 101),
        ("allowed_refund_methods", []),
        ("frequency_alert_max_count", True),
    ],
)
def test_invalid_policy(key: str, value: object) -> None:
    p = sample()
    with pytest.raises(ValidationError):
        validate_policy(replace(p, parameters={**p.parameters, key: value}))



@pytest.mark.parametrize("days,expected", [(7, "refund"), (8, "exchange")])
def test_pos_uses_purchase_date_without_delivery(days: int, expected: str) -> None:
    t, order = scenario("RC01")
    assert order.purchased_at
    ref = replace(t.line_ref, source="pos")
    ticket = replace(t, line_ref=ref, requested_at=order.purchased_at + timedelta(days=days))
    pos = replace(order, source="pos", received_at=None,
                  lines=(replace(order.lines[0], line_ref=ref),))
    result = check_eligibility(ticket, pos, sample(), NOW + timedelta(days=10))
    assert result.route == expected
    assert any(c.clause_ref == "D12a" for c in result.criteria)
