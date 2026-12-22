"""Q09/Q10. Decisions only. T04/T09 persist them while holding the case lock."""

from dataclasses import dataclass, replace
from datetime import datetime, timedelta

from .contracts import (
    PayoutStatus,
    PolicySnapshot,
    RefundCalculation,
    TicketSnapshot,
    ValidationError,
)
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


def plan(
    ticket: TicketSnapshot,
    policy: PolicySnapshot,
    result: RefundCalculation,
    cash_balance: int | None = None,
) -> SettlementPlan:
    if (
        result.amount_status != "known"
        or result.blocked_reason
        or not result.refund_amount
        or result.refund_amount < 0
        or result.policy_version != policy.version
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
    manager = extra or frequent or total > number(policy, "shift_lead_max_amount_vnd")
    return SettlementPlan(
        total,
        tuple(methods),
        "manager" if manager else "shift_lead",
        "frequency" if frequent else None,
        ticket.ticket_id,
        ticket.version,
        policy.policy_id,
    )


@dataclass(frozen=True)
class SettlementState:
    """Authoritative values supplied by the locked Ticket and payout, never a prompt."""

    approved_version: int | None = None
    approver_id: int | None = None
    payout: PayoutStatus | None = None
    cancellation_requested: bool = False
    shop_holds_item: bool = False
    shipment_open: bool = False
    dispute: bool = False
    fees_open: bool = False
    handoff_confirmed: bool = False
    receiver_verified: bool = False

    @property
    def goods_clear(self) -> bool:
        return not (self.shop_holds_item or self.shipment_open or self.fees_open)

    def request_cancel(
        self, *, owner_verified: bool, reason: str, manager_authorized: bool = False
    ) -> tuple["SettlementState", str]:
        """Persist the returned hold under the same lock as payment_block."""
        decision = self.cancellation(
            owner_verified=owner_verified, reason=reason, manager_authorized=manager_authorized
        )
        if decision in ("denied", "linked_adjustment"):
            return self, decision
        return replace(self, cancellation_requested=True), decision

    def release_hold(
        self,
        *,
        manager_authorized: bool,
        new_version: int,
        prior_version: int,
        customer_confirmed: int,
        approver_id: int,
    ) -> "SettlementState":
        if (
            not manager_authorized
            or not self.cancellation_requested
            or self.dispute
            or self.payout not in (None, "failed")
            or not self.shop_holds_item
            or self.shipment_open
            or self.fees_open
            or not self.receiver_verified
            or new_version <= max(prior_version, self.approved_version or 0)
            or customer_confirmed != new_version
            or not approver_id
        ):
            raise ValidationError("Chưa đủ điều kiện gỡ tạm dừng chi.")
        return replace(
            self,
            cancellation_requested=False,
            approved_version=new_version,
            approver_id=approver_id,
        )

    def cancellation(self, *, owner_verified: bool, reason: str, manager_authorized: bool) -> str:
        if not owner_verified or not reason.strip():
            return "denied"
        if self.payout == "succeeded":
            return "linked_adjustment"
        if self.payout in ("pending", "reconciling"):
            return "reconcile"
        if self.approved_version is not None and not manager_authorized:
            return "hold_for_manager"
        if self.dispute or not self.goods_clear:
            return "hold_for_handoff"
        return "cancel"

    def can_close(self, *, unpaid_verified: bool = False) -> bool:
        return (
            not self.dispute
            and self.goods_clear
            and not self.cancellation_requested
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
        if self.cancellation_requested or self.dispute:
            return "hold"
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
            or t.received_qty != t.requested_qty
            or not self.shop_holds_item
        ):
            return "receipt"
        if (proposal.ticket_id, proposal.ticket_version, proposal.policy_id) != (
            t.ticket_id,
            t.version,
            policy.policy_id,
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
