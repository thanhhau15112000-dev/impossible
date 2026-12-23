from dataclasses import replace
from datetime import timedelta

import pytest
from refund_agent.services import PayoutStatus
from refund_agent.services.settlement import (
    SettlementState,
    approval_block,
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


def test_reject_cross_ticket_and_stale_calculations() -> None:
    t, order = scenario("RC01")
    other, other_order = scenario("RC16")
    other = replace(other, ticket_id=16)
    p = sample()
    result = quote(t, order)
    assert result.refund_amount == 400_000
    assert quote(other, other_order).refund_amount == 2_790_000
    for target, policy in (
        (other, p),
        (replace(t, ticket_id=16), p),
        (replace(t, line_ref=other.line_ref), p),
        (replace(t, version=t.version + 1), p),
        (t, replace(p, policy_id=55)),
        (t, replace(p, version="new")),
    ):
        target = replace(
            target,
            state="approved",
            customer_confirmed_version=target.version,
            refund_method="bank_transfer",
        )
        state = SettlementState(target.version, 2, shop_holds_item=True, receiver_verified=True)
        wrong = plan(target, policy, result)
        assert wrong.total is None and not wrong.methods and wrong.approver is None
        assert wrong.warning == "stale_context"
        original = plan(t, p, result)
        for proposal in (wrong, original):
            assert state.payment_block(
                target, policy, proposal, cashier_id=3, authorized=True
            ) == "stale_plan"


def test_legacy_calculation_requires_recalculation() -> None:
    ticket, order = scenario("RC01")
    policy = sample()
    legacy = replace(
        quote(ticket, order), ticket_id=None, ticket_version=None, line_ref=None, policy_id=None
    )
    proposal = plan(ticket, policy, legacy)
    assert proposal.warning == "stale_context"
    assert proposal.total is None and not proposal.methods and proposal.approver is None
    assert plan(ticket, policy, quote(ticket, order)).total == 400_000


def test_rejection_keeps_units_until_clear_and_never_restores_paid_units() -> None:
    clear = SettlementState(handoff_confirmed=True)
    assert clear.release_on_rejection(reserved=True, unpaid_verified=True)
    assert not clear.release_on_rejection(reserved=False, unpaid_verified=True)
    assert not clear.release_on_rejection(reserved=True, unpaid_verified=False)
    for blocked in (
        replace(clear, shop_holds_item=True), replace(clear, fees_open=True),
        replace(clear, shipment_open=True), replace(clear, dispute=True),
        replace(clear, payout="pending"), replace(clear, payout="reconciling"),
        replace(clear, payout="succeeded"),
    ):
        assert not blocked.release_on_rejection(reserved=True, unpaid_verified=True)


@pytest.mark.parametrize("shop,threshold", [(0, 5000000), (1, 2000000)])
def test_authority_threshold(shop: int, threshold: int) -> None:
    t, order = scenario("RC01")
    p = sample(shop)
    result = replace(quote(t, order, shop), cap_amount=threshold)
    assert plan(t, p, replace(result, refund_amount=threshold - 1)).approver == "shift_lead"
    assert plan(t, p, replace(result, refund_amount=threshold)).approver == "manager"
    assert plan(t, p, replace(result, extra_refund=1)).approver == "manager"


def test_unconfirmed_fault_blocks_old_amount() -> None:
    t, order = scenario("RC01")
    t = replace(t, state="approved", customer_confirmed_version=1, refund_method="bank_transfer")
    assert t.inspection
    p = sample()
    result = quote(t, order)
    proposal = plan(t, p, result)
    state = SettlementState(1, 2, shop_holds_item=True, receiver_verified=True)
    for inspection in (
        replace(t.inspection, state="fault_not_reproduced"),
        replace(t.inspection, condition_code="fault_not_reproduced"),
    ):
        changed = replace(t, inspection=inspection)
        assert plan(changed, p, result).total is None
        assert state.payment_block(changed, p, proposal, cashier_id=3, authorized=True) == "receipt"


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
        cancel_hold="requested",
        cancel_version=1,
        shop_holds_item=True,
        receiver_verified=True,
    )
    assert state.finish_cancel(authorized=True, manager_authorized=True) == decision
    assert state.payment_block(t, p, plan(t, p, quote(t, order)), cashier_id=3, authorized=True)
    assert not state.can_close()
    assert dispute_target(7, status)[1] == 7


def test_handoff_dispute_retention() -> None:
    s = SettlementState(1, 2, cancel_hold="requested", cancel_version=1)
    assert s.finish_cancel(authorized=False, manager_authorized=True) == "denied"
    assert s.finish_cancel(authorized=True, manager_authorized=False) == "hold_for_manager"
    assert s.finish_cancel(authorized=True, manager_authorized=True) == "cancel"
    assert SettlementState().can_close(unpaid_verified=True)
    assert not SettlementState(shop_holds_item=True).can_close(unpaid_verified=True)
    assert SettlementState(handoff_confirmed=True).can_close()
    assert dispute_target(7, "succeeded") == ("linked_adjustment", 7)
    assert delete_after(
        NOW, 90, reopened=False, dispute=False, reconciling=False
    ) == NOW + timedelta(days=90)
    assert delete_after(NOW, 90, reopened=False, dispute=True, reconciling=False) is None


def test_k05_request_never_finishes_or_allows_approval() -> None:
    state = SettlementState()
    for verified, reason in [(False, "Đổi ý"), (True, " ")]:
        assert state.request_cancel(version=1, owner_verified=verified, reason=reason) == (
            state,
            "denied",
        )
    held, action = state.request_cancel(version=1, owner_verified=True, reason="Đổi ý")
    assert action == "hold_for_review"
    assert approval_block(held.cancel_hold, held.cancel_version, 1) == "hold"
    assert held.finish_cancel(authorized=True, manager_authorized=False) == "cancel"
    assert state.finish_cancel(authorized=True, manager_authorized=True) == "denied"


@pytest.mark.parametrize("status", ["pending", "reconciling"])
def test_k10_cancel_before_successful_reconciliation(status: PayoutStatus) -> None:
    state = SettlementState(1, 2, payout=status)
    held, action = state.request_cancel(version=1, owner_verified=True, reason="Lấy lại chuột")
    assert action == "reconcile" and not held.can_close()
    paid = held.reconcile_payout("succeeded")
    assert replace(held, payout="succeeded") == paid
    assert paid.cancel_hold == "none" and paid.can_close()
    assert paid.cancel_version == 1 and paid.cancel_reason == "Lấy lại chuột"
    assert paid.adjustment_required and dispute_target(7, paid.payout) == ("linked_adjustment", 7)
    assert paid.finish_cancel(authorized=True, manager_authorized=True) == "linked_adjustment"
    assert paid.reconcile_payout("succeeded") is paid
    assert not replace(paid, dispute=True).can_close()
    assert not replace(paid, fees_open=True).can_close()
    assert not state.reconcile_payout("succeeded").adjustment_required
    failed = held.reconcile_payout("failed")
    assert failed.cancel_hold == "requested" and not failed.can_close()


def test_k07_payment_started_first_then_reconciled() -> None:
    state = SettlementState(1, 2, payout="pending")
    held, action = state.request_cancel(version=1, owner_verified=True, reason="Đổi ý")
    assert action == "reconcile"
    assert (
        held.reconcile_payout("succeeded").finish_cancel(authorized=True, manager_authorized=True)
        == "linked_adjustment"
    )
    failed = replace(held, payout="failed", approved_version=None)
    assert failed.finish_cancel(authorized=True, manager_authorized=False) == "hold_for_manager"
    assert (
        replace(failed, fees_open=True).finish_cancel(authorized=True, manager_authorized=True)
        == "hold_for_handoff"
    )
    assert failed.finish_cancel(authorized=True, manager_authorized=True) == "cancel"


@pytest.mark.parametrize(
    "shop,goods,extra,cash",
    [
        (0, 4990000, 20000, False),
        (0, 4980000, 20000, True),
        (0, 400000, 20000, True),
        (1, 400000, 20000, True),
        (1, 1990000, 20000, False),
    ],
)
def test_c7_extra_never_expands_goods_cap(shop: int, goods: int, extra: int, cash: bool) -> None:
    t, order = scenario("RC01")
    t = replace(t, extra_refund=extra)
    result = replace(quote(t, order, shop), refund_amount=goods, cap_amount=goods)
    proposal = plan(t, sample(shop), result, 6000000)
    assert proposal.total == goods + extra
    assert proposal.approver == "manager"
    assert ("cash" in proposal.methods) == cash
    assert plan(t, sample(shop), replace(result, refund_amount=goods + 1), 6000000).total is None
