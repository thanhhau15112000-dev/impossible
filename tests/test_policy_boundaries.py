from dataclasses import replace
from datetime import timedelta

import pytest
from refund_agent.services import ValidationError, calculate_refund, check_eligibility
from refund_agent.services.policy import validate_policy
from refund_agent.services.settlement import SettlementState, plan
from test_refund_cases import NOW, sample, scenario
from test_refund_money import quote


def test_cancel_before_payout_and_withdrawal() -> None:
    t, order = scenario("RC01")
    p = sample()
    ticket = replace(
        t, state="approved", customer_confirmed_version=1, refund_method="bank_transfer"
    )
    state = SettlementState(1, 2, shop_holds_item=True, receiver_verified=True)
    held, decision = state.request_cancel(owner_verified=True, reason="Muốn nhận lại chuột")
    assert held.cancellation_requested and decision == "hold_for_manager"
    assert held.request_cancel(owner_verified=True, reason="Gửi lại")[0] == held
    assert (
        held.payment_block(
            ticket, p, plan(ticket, p, quote(ticket, order)), cashier_id=3, authorized=True
        )
        == "hold"
    )
    for blocked in (
        replace(held, payout="pending"),
        replace(held, payout="reconciling"),
        replace(held, shop_holds_item=False),
        replace(held, shipment_open=True),
    ):
        with pytest.raises(ValidationError):
            blocked.release_hold(
                manager_authorized=True,
                prior_version=1,
                new_version=2,
                customer_confirmed=2,
                approver_id=2,
            )
    with pytest.raises(ValidationError):
        held.release_hold(
            manager_authorized=True,
            prior_version=1,
            new_version=1,
            customer_confirmed=1,
            approver_id=2,
        )
    released = held.release_hold(
        manager_authorized=True, prior_version=1, new_version=2, customer_confirmed=2, approver_id=2
    )
    assert not released.cancellation_requested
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
