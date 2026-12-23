"""Q09/Q10. Decisions only. T04/T09 persist them while holding the case lock."""

from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from typing import Literal

from .contracts import (
    OrderLineRef,
    PayoutStatus,
    PolicySnapshot,
    RefundCalculation,
    TicketSnapshot,
    ValidationError,
)
from .eligibility import inspection_mismatch
from .policy import number


@dataclass(frozen=True)
class SettlementPlan:
    total: int | None
    methods: tuple[str, ...]
    approver: str | None
    warning: str | None = None
    ticket_id: int | None = None
    ticket_version: int | None = None
    policy_id: int | None = None
    policy_version: str | None = None
    line_ref: OrderLineRef | None = None


def plan(
    ticket: TicketSnapshot,
    policy: PolicySnapshot,
    result: RefundCalculation,
    cash_balance: int | None = None,
) -> SettlementPlan:
    if (
        result.ticket_id != ticket.ticket_id
        or result.ticket_version != ticket.version
        or result.line_ref != ticket.line_ref
        or result.policy_id != policy.policy_id
        or result.policy_version != policy.version
    ):
        return SettlementPlan(None, (), None, "stale_context")
    if ticket.inspection and (
        ticket.inspection.state == "fault_not_reproduced"
        or ticket.inspection.condition_code == "fault_not_reproduced"
    ):
        return SettlementPlan(None, (), None, "fault_not_reproduced")
    if inspection_mismatch(ticket):
        return SettlementPlan(None, (), None, "inspection_mismatch")
    if (
        result.amount_status != "known"
        or result.blocked_reason
        or not result.refund_amount
        or result.refund_amount < 0
        or ticket.company_id != policy.company_id
        or result.cap_amount is None
        or result.refund_amount > result.cap_amount
    ):
        return SettlementPlan(None, (), None, result.blocked_reason or "no_payment")
    extra = result.extra_refund or 0
    if extra < 0:
        raise ValidationError("Bồi thường không thể âm.")
    total = result.refund_amount + extra
    allowed = policy.parameters.get("allowed_refund_methods")
    if not isinstance(allowed, list):
        raise ValidationError("Thiếu phương thức chi.")
    methods = []
    if "bank_transfer" in allowed:
        methods.append("bank_transfer")
    if (
        "cash_counter" in allowed
        and cash_balance is not None
        and total <= min(cash_balance, number(policy, "cash_counter_max_amount_vnd"))
    ):
        methods.append("cash")
    frequent = (
        ticket.partner_id is not None
        and policy.parameters.get("frequency_alert_enabled")
        and ticket.recent_refunds >= number(policy, "frequency_alert_max_count")
    )
    # D24: the goods cap above excludes compensation. C7 uses total only for limits.
    manager = extra > 0 or frequent or total > number(policy, "shift_lead_max_amount_vnd")
    return SettlementPlan(
        total,
        tuple(methods),
        "manager" if manager else "shift_lead",
        "frequency" if frequent else None,
        result.ticket_id,
        result.ticket_version,
        result.policy_id,
        result.policy_version,
        result.line_ref,
    )


CancelHold = Literal["none", "requested", "withdrawn_hold"]


def approval_block(hold: CancelHold, cancel_version: int | None, version: int) -> str | None:
    """Check after locking refund.case, before writing an approval."""
    if hold == "none":
        return None
    if hold != "withdrawn_hold":
        return "hold"
    if not cancel_version or version <= cancel_version:
        return "stale_approval"
    return None


@dataclass(frozen=True)
class SettlementState:
    """Authoritative values supplied by the locked Ticket and payout, never a prompt."""

    approved_version: int | None = None
    approver_id: int | None = None
    payout: PayoutStatus | None = None
    cancel_hold: CancelHold = "none"
    cancel_version: int | None = None
    previously_approved: bool = False
    shop_holds_item: bool = False
    shipment_open: bool = False
    dispute: bool = False
    fees_open: bool = False
    handoff_confirmed: bool = False
    receiver_verified: bool = False
    cancel_reason: str = ""
    adjustment_required: bool = False

    def __post_init__(self) -> None:
        # K10 also applies when reconstructing a snapshot after a delayed response.
        if self.payout == "succeeded" and self.cancel_hold == "requested":
            object.__setattr__(self, "cancel_hold", "none")
            object.__setattr__(self, "adjustment_required", True)

    @property
    def goods_clear(self) -> bool:
        return not (self.shop_holds_item or self.shipment_open or self.fees_open)

    def request_cancel(
        self, *, owner_verified: bool, reason: str, version: int
    ) -> tuple["SettlementState", str]:
        """Accept a request without authorizing handoff or releasing inventory."""
        if not owner_verified or not reason.strip() or version <= 0:
            return self, "denied"
        if self.payout == "succeeded":
            return self, "linked_adjustment"
        if self.cancel_version is not None and version < self.cancel_version:
            return self, "stale_request"
        if self.cancel_hold == "withdrawn_hold" and version == self.cancel_version:
            return self, "stale_request"
        held = (
            self
            if self.cancel_hold == "requested"
            else replace(
                self,
                cancel_hold="requested",
                cancel_version=version,
                cancel_reason=reason.strip(),
                previously_approved=self.previously_approved or self.approved_version is not None,
            )
        )
        if self.payout in ("pending", "reconciling"):
            return held, "reconcile"
        return held, "hold_for_manager" if held.previously_approved else "hold_for_review"

    def reconcile_payout(self, result: Literal["succeeded", "failed"]) -> "SettlementState":
        """K10. Apply the verified outcome once, retaining the request for D34."""
        if result not in ("succeeded", "failed"):
            raise ValidationError("Chưa xác định kết quả chi.")
        if self.payout == result:
            return self
        if self.payout not in ("pending", "reconciling"):
            raise ValidationError("Không có giao dịch đang chờ kết quả.")
        return replace(self, payout=result)

    def finish_cancel(self, *, authorized: bool, manager_authorized: bool) -> str:
        """Caller finalizes a non-terminal Ticket and releases its units exactly once."""
        if not authorized:
            return "denied"
        if self.payout == "succeeded" and self.adjustment_required:
            return "linked_adjustment"
        if self.cancel_hold != "requested":
            return "denied"
        if self.payout in ("pending", "reconciling"):
            return "reconcile"
        if (
            self.previously_approved or self.approved_version is not None
        ) and not manager_authorized:
            return "hold_for_manager"
        if self.dispute or not self.goods_clear:
            return "hold_for_handoff"
        return "cancel"

    def reassess_cancel(self, *, authorized: bool, reason: str) -> "SettlementState":
        """K11: verified owner withdraws or manager rejects. Prior approval expires."""
        if (
            not authorized
            or not reason.strip()
            or self.cancel_hold != "requested"
            or not self.cancel_version
            or self.payout not in (None, "failed")
            or self.dispute
            or not self.shop_holds_item
            or self.shipment_open
        ):
            raise ValidationError("Chưa thể xét lại yêu cầu hủy.")
        return replace(self, cancel_hold="withdrawn_hold", approved_version=None, approver_id=None)

    def release_hold(
        self, *, manager_authorized: bool, new_version: int, customer_confirmed: int
    ) -> "SettlementState":
        """Release only an independently recorded approval, never approve implicitly."""
        if (
            not manager_authorized
            or self.cancel_hold != "withdrawn_hold"
            or approval_block(self.cancel_hold, self.cancel_version, new_version)
            or self.dispute
            or self.payout not in (None, "failed")
            or not self.shop_holds_item
            or self.shipment_open
            or self.fees_open
            or not self.receiver_verified
            or self.approved_version != new_version
            or customer_confirmed != new_version
            or not self.approver_id
        ):
            raise ValidationError("Chưa đủ điều kiện gỡ tạm dừng chi.")
        return replace(self, cancel_hold="none", cancel_version=None, previously_approved=False)

    def release_on_rejection(self, *, reserved: bool, unpaid_verified: bool) -> bool:
        """D31/D33. T05 reads reserved under the sale-line lock and consumes it once."""
        return (
            reserved and unpaid_verified
            and self.payout in (None, "failed")
            and self.can_close(unpaid_verified=True)
        )

    def can_close(self, *, unpaid_verified: bool = False) -> bool:
        return (
            not self.dispute
            and self.goods_clear
            and self.cancel_hold == "none"
            and self.payout not in ("pending", "reconciling")
            and (
                self.payout == "succeeded"
                or (self.approved_version is None and (unpaid_verified or self.handoff_confirmed))
            )
        )

    def payment_block(
        self,
        t: TicketSnapshot,
        policy: PolicySnapshot,
        proposal: SettlementPlan,
        *,
        cashier_id: int,
        authorized: bool,
    ) -> str | None:
        if not authorized or not cashier_id or t.company_id != policy.company_id:
            return "denied"
        if self.payout in ("pending", "reconciling", "succeeded"):
            return "check_existing_payment"
        if self.cancel_hold != "none" or self.dispute:
            return "hold"
        if inspection_mismatch(t):
            return "inspection_mismatch"
        if not self.receiver_verified or self.shipment_open or self.fees_open:
            return "verification"
        if (
            t.state != "approved"
            or not self.approver_id
            or t.version != self.approved_version
            or t.customer_confirmed_version != t.version
        ):
            return "stale_approval"
        if (
            policy.parameters.get("separate_approver_and_cashier", True)
            and cashier_id == self.approver_id
        ):
            return "separate_roles"
        if (
            not t.inspection
            or t.inspection.state != "inspected"
            or t.inspection.condition_code == "fault_not_reproduced"
            or t.received_qty != t.requested_qty
            or not self.shop_holds_item
        ):
            return "receipt"
        if (
            proposal.ticket_id != t.ticket_id
            or proposal.ticket_version != t.version
            or proposal.line_ref != t.line_ref
            or proposal.policy_id != policy.policy_id
            or proposal.policy_version != policy.version
        ):
            return "stale_plan"
        if not proposal.total or t.refund_method not in proposal.methods:
            return "method_or_funds"
        return None


def dispute_target(case_id: int, status: PayoutStatus | None) -> tuple[str, int]:
    if status in ("pending", "reconciling"):
        return "reconcile", case_id
    return ("linked_adjustment" if status == "succeeded" else "reassess"), case_id


def delete_after(
    closed_at: datetime | None,
    original_days: int,
    *,
    reopened: bool,
    dispute: bool,
    reconciling: bool,
) -> datetime | None:
    if original_days < 0:
        raise ValidationError("Thời hạn lưu không hợp lệ.")
    if not closed_at or reopened or dispute or reconciling:
        return None
    return closed_at + timedelta(days=original_days)
