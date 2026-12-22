from dataclasses import replace
from datetime import timedelta

import pytest
from refund_agent.services import PayoutStatus
from refund_agent.services.settlement import (
    SettlementState,
    delete_after,
    dispute_target,
    plan,
)
from test_refund_cases import NOW, sample, scenario
from test_refund_money import quote


def test_separate_roles_and_limits() -> None:
    t, order = scenario("RC16")
    t = replace(t, state="approved", customer_confirmed_version=1, refund_method="cash")
    p = sample()
    result = quote(t, order)
    proposal = plan(t, p, result, 3000000)
    assert proposal.approver == "shift_lead" and "cash" in proposal.methods
    assert "cash" not in plan(t, p, result, 1).methods
    other = plan(t, sample(1), quote(t, order, 1), 3000000)
    assert other.approver == "manager" and "cash" not in other.methods
    state = SettlementState(1, 2, shop_holds_item=True, receiver_verified=True)
    assert state.payment_block(t, p, proposal, cashier_id=2, authorized=True) == "separate_roles"
    assert state.payment_block(t, p, proposal, cashier_id=3, authorized=True) is None
    assert state.payment_block(t, p, proposal, cashier_id=3, authorized=False) == "denied"
    assert (
        state.payment_block(replace(t, version=2), p, proposal, cashier_id=3, authorized=True)
        == "stale_approval"
    )
    combined = replace(p, parameters={**p.parameters, "separate_approver_and_cashier": False})
    assert state.payment_block(t, combined, proposal, cashier_id=2, authorized=True) is None


def test_alert_and_compensation() -> None:
    ticket, order = scenario("RC01")
    t = replace(ticket, recent_refunds=2)
    assert plan(t, sample(1), quote(t, order, 1)).warning == "frequency"
    assert plan(t, sample(), quote(t, order)).warning is None
    t = replace(ticket, extra_refund=20000)
    result = plan(t, sample(), quote(t, order))
    assert (result.total, result.approver) == (420000, "manager")


@pytest.mark.parametrize(
    "status,decision",
    [
        (None, "hold_for_handoff"),
        ("failed", "hold_for_handoff"),
        ("pending", "reconcile"),
        ("reconciling", "reconcile"),
        ("succeeded", "linked_adjustment"),
    ],
)
def test_cancel_and_replay(status: PayoutStatus | None, decision: str) -> None:
    t, order = scenario("RC01")
    t = replace(t, state="approved", customer_confirmed_version=1, refund_method="bank_transfer")
    p = sample()
    state = SettlementState(
        1,
        2,
        payout=status,
        cancellation_requested=True,
        shop_holds_item=True,
        receiver_verified=True,
    )
    assert (
        state.cancellation(owner_verified=True, reason="Đổi ý", manager_authorized=True) == decision
    )
    assert state.payment_block(t, p, plan(t, p, quote(t, order)), cashier_id=3, authorized=True)
    assert not state.can_close()
    assert dispute_target(7, status)[1] == 7


def test_handoff_dispute_retention() -> None:
    s = SettlementState(1, 2, cancellation_requested=True)
    assert s.cancellation(owner_verified=False, reason="a", manager_authorized=True) == "denied"
    assert (
        s.cancellation(owner_verified=True, reason="a", manager_authorized=False)
        == "hold_for_manager"
    )
    assert s.cancellation(owner_verified=True, reason="a", manager_authorized=True) == "cancel"
    assert SettlementState().can_close(unpaid_verified=True)
    assert not SettlementState(shop_holds_item=True).can_close(unpaid_verified=True)
    assert SettlementState(handoff_confirmed=True).can_close()
    assert dispute_target(7, "succeeded") == ("linked_adjustment", 7)
    assert delete_after(
        NOW, 90, reopened=False, dispute=False, reconciling=False
    ) == NOW + timedelta(days=90)
    assert delete_after(NOW, 90, reopened=False, dispute=True, reconciling=False) is None
