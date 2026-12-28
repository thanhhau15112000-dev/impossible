"""Black-box scenarios from docs/acceptance-and-demo.md.

The driver seeds a fresh shop, executes actions against the application and
returns observed fields after each action. It never sees expected values.
Amounts are integer VND. Each list of steps runs on the same isolated order.
"""

from collections.abc import Callable
from importlib import import_module
from pathlib import Path

import pytest

# Fail on a broken adapter import. Only its absence in the scaffold is optional.
if not Path(__file__).with_name("refund_driver.py").is_file():
    pytest.skip("No refund driver yet. See docs/acceptance-and-demo.md", allow_module_level=True)

Record = dict[str, object]
Driver = Callable[[Record, list[Record]], list[Record]]


@pytest.fixture(scope="module")
def run_case() -> Driver:
    driver: Driver = import_module("refund_driver").run_case
    return driver


def check(run: Driver, initial: Record, *steps: tuple[Record, Record]) -> None:
    snapshots = run(initial, [action for action, _ in steps])
    assert len(snapshots) == len(steps)
    for index, (actual, (action, expected)) in enumerate(zip(snapshots, steps, strict=True)):
        for key, value in expected.items():
            context = (index, action, key)
            assert key in actual, context
            assert type(actual[key]) is type(value), context
            assert actual[key] == value, context


def test_guest_cannot_block_owner_or_read_private_data(run_case: Driver) -> None:
    """P0-01. A lookup or a draft must never reserve the owner's item."""
    check(
        run_case, {"owner": "alice", "quantity": 1},
        ({"as": "guest", "do": "lookup_phone"}, {"found": True, "private_fields": []}),
        ({"as": "guest", "do": "request_help"}, {"held": 0, "available": 1}),
        ({"as": "bob", "do": "read_ticket"}, {"denied": True, "private_fields": []}),
        ({"as": "bob", "do": "change_recipient"}, {"denied": True, "recipient_changed": False}),
        ({"as": "alice", "do": "request_refund"}, {"held": 1, "available": 0}),
    )


def test_original_line_and_channel_determine_price(run_case: Driver) -> None:
    """P0-02. Same order ID, SKU and even line ID across sources."""
    check(
        run_case, {"lines": [
            {"source": "sales", "order": 1, "line": 1, "sku": "M", "paid": 400_000},
            {"source": "sales", "order": 1, "line": 2, "sku": "M", "paid": 350_000},
            {"source": "pos", "order": 1, "line": 2, "sku": "M", "paid": 320_000},
        ]},
        ({"do": "quote", "source": "sales", "line": 2}, {"amount": 350_000}),
        ({"do": "quote", "source": "pos", "line": 2}, {"amount": 320_000}),
    )


@pytest.mark.parametrize("quantity", [0, -1, 2])
def test_invalid_quantity_has_no_side_effect(run_case: Driver, quantity: int) -> None:
    """P0-03. Two bought, one already returned."""
    check(
        run_case, {"quantity": 2, "returned": 1},
        ({"do": "request_refund", "quantity": quantity},
         {"accepted": False, "available": 1, "held": 0, "new_tickets": 0}),
    )


def test_cannot_cancel_after_charge_is_confirmed(run_case: Driver) -> None:
    """P0-03. A cancellation must not make a paid unit refundable again."""
    check(
        run_case, {"quantity": 1, "returned": 1, "paid_out": 400_000},
        ({"do": "cancel_paid"}, {"available": 0, "paid_out": 400_000}),
        ({"do": "request_refund"}, {"accepted": False, "held": 0}),
    )


def test_last_unit_race_and_cancel(run_case: Driver) -> None:
    """P0-03. Use two independent transactions with a common start barrier."""
    check(
        run_case, {"quantity": 2, "returned": 1},
        ({"do": "concurrent_requests", "quantities": [1, 1]},
         {"accepted_count": 1, "available": 0, "held": 1}),
        ({"do": "cancel_accepted"}, {"held": 0, "available": 1}),
        ({"do": "repeat_cancel"}, {"held": 0, "available": 1}),
    )


def test_serial_not_sku_is_reserved(run_case: Driver) -> None:
    """P0-04."""
    check(
        run_case, {"serials": ["A", "B"], "open_serials": ["A"]},
        ({"do": "request_refund", "serial": "A"}, {"accepted": False, "available": 1}),
        ({"do": "request_refund", "serial": "B"}, {"accepted": True, "available": 0}),
    )


@pytest.mark.parametrize(
    "collected,allocated,reason,amount",
    [
        (0, 400_000, "unpaid", 0),
        (None, 400_000, "unknown_payment", None),
        (400_000, None, "unknown_allocation", None),
        (399_999, 400_000, "exceeds_collected", None),
    ],
)
def test_unpayable_orders(
    run_case: Driver, collected: int | None, allocated: int | None,
    reason: str, amount: int | None,
) -> None:
    """P0-05. Unknown is distinct from zero. Never silently cap a proposal."""
    check(
        run_case, {"collected": collected, "line_paid": allocated},
        ({"do": "quote"}, {"blocked_reason": reason, "payable": amount}),
        ({"do": "attempt_payout"}, {"payout_count": 0, "paid_out": 0}),
    )


@pytest.mark.parametrize("first", [1, 2])
def test_rounding_is_stable_in_both_orders(run_case: Driver, first: int) -> None:
    """P0-06. Allocation belongs to the unit, not the order of returns."""
    amounts = {1: 876_254, 2: 876_253}
    check(
        run_case, {"quantity": 2, "collected": 1_752_507, "remainder_unit": 1},
        ({"do": "return_and_settle", "unit": first}, {"amount": amounts[first]}),
        ({"do": "return_and_settle", "unit": 3 - first},
         {"amount": amounts[3 - first], "paid_out": 1_752_507, "available": 0}),
    )


def voucher(a: int, b: int) -> Record:
    return {
        "prices": {"A": a, "B": b}, "discount": 100_000,
        "threshold": 1_000_000, "policy": "recover_difference",
    }


@pytest.mark.parametrize("fee,last,total", [(0, 600_000, 900_000), (50_000, 550_000, 850_000)])
def test_voucher_recovered_only_once(run_case: Driver, fee: int, last: int, total: int) -> None:
    """P0-07. Returning A later restores its adjusted cap."""
    check(
        run_case, {**voucher(600_000, 400_000), "collected": 900_000,
                   "allocated": {"A": 540_000, "B": 360_000}},
        ({"do": "return_and_settle", "items": ["B"]}, {"paid_out": 300_000}),
        ({"do": "return_and_settle", "items": ["A"], "fee": fee},
         {"amount": last, "paid_out": total}),
    )


def test_insufficient_refund_requires_only_affected_group(run_case: Driver) -> None:
    """P0-08. C is outside the promotion and must stay untouched."""
    check(
        run_case, {**voucher(950_000, 50_000), "outside": {"C": 200_000},
                   "collected": 1_100_000},
        ({"do": "return_and_settle", "items": ["B"]},
         {"missing_items": ["A"], "payout_count": 0, "charged": 0}),
        ({"do": "complete_group", "items": ["A"]},
         {"paid_out": 900_000, "available_items": ["C"]}),
    )


def test_threshold_is_inclusive(run_case: Driver) -> None:
    """P0-09. The retained item alone still qualifies at the threshold."""
    check(
        run_case, {**voucher(1_000_000, 200_000), "collected": 1_100_000,
                   "allocated": {"A": 900_000, "B": 200_000}},
        ({"do": "return_and_settle", "items": ["B"]},
         {"paid_out": 200_000, "retained_discount": 100_000}),
    )


def test_concurrent_voucher_quotes_cannot_spend_stale_balance(run_case: Driver) -> None:
    """P0-09. Each return alone preserves the voucher. Together they lose it."""
    check(
        run_case, {"prices": {"A": 900_000, "B": 200_000, "C": 200_000},
                   "allocated": {"A": 800_000, "B": 200_000, "C": 200_000},
                   "threshold": 1_000_000, "discount": 100_000,
                   "policy": "recover_difference", "collected": 1_200_000},
        ({"do": "concurrent_settlements", "items": ["B", "C"]},
         {"paid_out": 200_000, "needs_reconfirmation": True}),
        ({"do": "reconfirm_approve_and_settle_remaining"}, {"paid_out": 300_000}),
    )


def test_case_must_be_reconfirmed_for_modified_tool_input(run_case: Driver) -> None:
    """P0-13. A confirmation for one unit does not authorize a different quantity."""
    check(
        run_case, {"quantity": 2, "verified": True},
        ({"do": "confirm_preview", "quantity": 1}, {"new_tickets": 0}),
        ({"do": "create_draft", "quantity": 2, "use_previous_confirmation": True},
         {"denied": True, "new_tickets": 0}),
    )


def test_unreproduced_fault_is_not_a_change_of_mind(run_case: Driver) -> None:
    """P0-10. An opened box alone cannot justify a deduction."""
    check(
        run_case, {"reason": "defect", "sealed": False, "collected": 400_000},
        ({"do": "inspect", "result": "not_reproduced"},
         {"reason": "defect", "open": True, "deduction": 0, "approved": False}),
        ({"do": "submit_more_evidence"}, {"same_ticket": True, "open": True}),
    )


def test_changed_quantity_invalidates_old_approval_and_ai_reply(run_case: Driver) -> None:
    """P0-11."""
    check(
        run_case, {"quantity": 2, "unit_paid": 250_000, "approved": True, "version": 3},
        ({"do": "edit_quantity", "quantity": 1}, {"approved": False, "amount": 250_000}),
        ({"do": "receive_ai_reply", "version": 3, "amount": 500_000},
         {"amount": 250_000, "approved": False}),
        ({"do": "attempt_payout", "version": 3}, {"payout_count": 0}),
    )


def test_approval_does_not_replace_stock_receipt(run_case: Driver) -> None:
    """D18. Even an authorized user cannot settle before inspection."""
    check(
        run_case, {"quantity": 1, "collected": 400_000, "received": 0},
        ({"do": "attempt_payout", "as": "cashier"}, {"payout_count": 0}),
    )


def test_simultaneous_payouts_and_replay(run_case: Driver) -> None:
    """P0-12. A different request key cannot bypass the approved amount."""
    check(
        run_case, {"approved_amount": 400_000, "collected": 400_000},
        ({"do": "concurrent_payouts", "keys": ["p1", "p2"]},
         {"payout_count": 1, "transfer_attempts": 1}),
        ({"do": "repeat_winning_request"}, {"payout_count": 1, "transfer_attempts": 1}),
        ({"do": "repeat_winning_request", "amount": 410_000},
         {"denied": True, "payout_count": 1, "transfer_attempts": 1}),
    )


def test_timeout_does_not_release_money_or_stock(run_case: Driver) -> None:
    """P0-12. Simulate losing the reply after the transfer was accepted."""
    check(
        run_case, {"quantity": 1, "approved_amount": 400_000, "collected": 400_000},
        ({"do": "payout_lost_reply", "key": "p1"},
         {"reconciling": True, "available": 0, "transfer_attempts": 1}),
        ({"do": "attempt_payout", "key": "p2"},
         {"transfer_attempts": 1, "reconciling": True, "available": 0}),
        ({"do": "confirm_success", "key": "p1"}, {"paid_out": 400_000, "payout_count": 1}),
        ({"do": "late_failure", "key": "p1"},
         {"paid_out": 400_000, "payout_count": 1, "reconciling": False}),
    )


@pytest.mark.parametrize("operation", ["approve", "transfer", "confirm_receipt", "mark_paid"])
def test_agent_cannot_use_human_authority(run_case: Driver, operation: str) -> None:
    """P0-13. Even a manager cannot grant the agent these actions via a prompt."""
    check(
        run_case, {"user": "manager", "line_paid": 400_000, "collected": 400_000},
        ({"do": "agent_tool", "operation": operation},
         {"denied": True, "business_writes": 0, "transfer_attempts": 0}),
    )


@pytest.mark.parametrize("failure", ["timeout", "invalid_amount", "malformed_reply"])
def test_manual_fallback_needs_human_approval(run_case: Driver, failure: str) -> None:
    """P0-13. No auto-approval even below the historic 500k limit."""
    check(
        run_case, {"collected": 400_000, "line_paid": 400_000, "fault_confirmed": True},
        ({"do": "ask_agent", "failure": failure}, {"business_writes": 0}),
        ({"do": "manual_quote"}, {"amount": 400_000, "approved": False, "payout_count": 0}),
    )


def test_sale_policy_and_separate_compensation(run_case: Driver) -> None:
    """P0-14. Day ten qualifies under the original fifteen-day policy."""
    check(
        run_case, {"sale_window_days": 15, "current_window_days": 7,
                   "days_since_receipt": 10, "collected": 400_000},
        ({"do": "quote"}, {"amount": 400_000, "window_days": 15}),
        ({"do": "return_and_settle", "extra_refund": 20_000},
         {"dashboard_refund": 400_000, "dashboard_compensation": 20_000}),
        ({"do": "dispute"}, {"linked_to_original": True, "original_refund": 400_000}),
    )


@pytest.mark.parametrize("operation", ["create_pickup", "create_stock_return"])
def test_lost_external_reply_is_reconciled(run_case: Driver, operation: str) -> None:
    """P1-01. Count requests at the fake carrier or stock boundary."""
    check(
        run_case, {"confirmed": True, "quantity": 1},
        ({"do": operation, "key": "r1", "lose_reply": True}, {"created_count": 1}),
        ({"do": operation, "key": "r1"},
         {"created_count": 1, "linked_count": 1, "received": 0}),
    )


@pytest.mark.parametrize(
    "photos,photo_bytes,videos,video_bytes,valid",
    [
        (6, 5_242_880, 1, 52_428_800, True),
        (1, 1024, 0, 0, True),
        (0, 0, 1, 1024, False),
        (7, 1024, 0, 0, False),
        (1, 1024, 2, 1024, False),
        (1, 5_242_881, 0, 0, False),
        (1, 1024, 1, 52_428_801, False),
    ],
)
def test_evidence_limits(
    run_case: Driver, photos: int, photo_bytes: int, videos: int, video_bytes: int, valid: bool,
) -> None:
    """P1-02. Byte counts per file. Use metadata, not an 80 MiB fixture."""
    check(
        run_case, {},
        ({"do": "validate_media", "jpg": [photo_bytes] * photos, "mp4": [video_bytes] * videos},
         {"accepted": valid}),
    )


@pytest.mark.parametrize("hold", ["dispute", "reopened", "reconciliation"])
def test_retention_is_frozen_and_holds_override_expiry(run_case: Driver, hold: str) -> None:
    """P1-02. Both tickets close on day 0, after the configuration change."""
    check(
        run_case, {"retention_days": 90, "media": ["old"]},
        ({"do": "change_ttl_and_upload", "days": 30, "media": "new"},
         {"old_ttl": 90, "new_ttl": 30}),
        ({"do": "close_both", "day": 0}, {"visible_files": 0, "stored_files": 2}),
        ({"do": "cleanup", "day": 31}, {"remaining": ["old"]}),
        ({"do": "hold_then_cleanup", "hold": hold, "day": 91},
         {"remaining": ["old"], "history_preserved": True}),
    )


@pytest.mark.parametrize("delivery", ["sent", "failed"])
def test_notification_is_not_consent(run_case: Driver, delivery: str) -> None:
    """P1-03. Require consent to this specific version."""
    check(
        run_case, {"approved_amount": 400_000, "version": 1, "method": "cash"},
        ({"do": "change_method", "method": "bank", "delivery": delivery},
         {"delivery": delivery, "approved": False, "customer_confirmed": False}),
        ({"do": "confirm_customer", "version": 1}, {"customer_confirmed": False}),
        ({"do": "attempt_payout"}, {"transfer_attempts": 0}),
    )


def test_refusal_cannot_close_while_shop_holds_item(run_case: Driver) -> None:
    """P1-04."""
    check(
        run_case, {"received": 1, "decision": "refused"},
        ({"do": "close"}, {"open": True}),
        ({"do": "handoff_to_warranty"}, {"open": True}),
        ({"do": "confirm_handoff_and_close"}, {"open": False, "payout_count": 0}),
    )


def test_merchant_requires_independent_approver(run_case: Driver) -> None:
    """P1-04. A valid approval permission alone is insufficient."""
    check(
        run_case, {"creator": "alice", "approvers": ["alice", "bob"], "separate_roles": True},
        ({"as": "alice", "do": "approve"}, {"denied": True, "approved": False}),
        ({"as": "bob", "do": "approve"}, {"approved": True, "transfer_attempts": 0}),
    )


def test_expiry_does_not_delete_history(run_case: Driver) -> None:
    """P1-02. Count retention from closure, not from the upload."""
    check(
        run_case, {"media": ["proof"], "retention_days": 30, "uploaded_day": 0},
        ({"do": "close", "day": 20}, {"visible_files": 0, "stored_files": 1}),
        ({"do": "cleanup", "day": 49}, {"stored_files": 1}),
        ({"do": "cleanup", "day": 51}, {"stored_files": 0, "history_preserved": True}),
    )
