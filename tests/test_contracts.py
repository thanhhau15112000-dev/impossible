"""Kiểm thử hợp đồng dữ liệu và khung dịch vụ H01 (Python thuần, không cần Odoo)."""

import ast
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest

from refund_agent.services import (
    EligibilityResult,
    InspectionResult,
    OrderLineData,
    OrderLineRef,
    PermissionDeniedError,
    OrderSnapshot,
    PaymentEvidence,
    PayoutResult,
    PayoutStatus,
    PolicySnapshot,
    RefundCalculation,
    RefundHistoryEntry,
    SessionContext,
    TicketSnapshot,
    ValidationError,
    calculate_refund,
    check_eligibility,
    create_payout,
    get_policy,
    lookup_order,
    read_order_lines,
    read_order_snapshot,
    reserve_quantity,
)

UTC_NOW = datetime(2026, 12, 21, 10, 0, tzinfo=UTC)
PURCHASED_AT = datetime(2026, 12, 10, 8, 0, tzinfo=UTC)
RECEIVED_AT = datetime(2026, 12, 12, 9, 30, tzinfo=UTC)
REQUESTED_AT = datetime(2026, 12, 19, 9, 30, tzinfo=UTC)
EVALUATED_AT = datetime(2026, 12, 22, 9, 30, tzinfo=UTC)
EFFECTIVE_FROM = datetime(2026, 12, 1, 0, 0, tzinfo=UTC)


def make_session() -> SessionContext:
    return SessionContext(
        user_id=10,
        company_id=1,
        is_authenticated=True,
        permissions=frozenset({"refund.read", "refund.reserve", "refund.payout"}),
    )


def make_sales_order_sample() -> tuple[OrderLineRef, OrderSnapshot]:
    """Ví dụ xuyên suốt: đơn Sales có dòng số 7, mua 2, đang giữ 1."""
    line_ref = OrderLineRef(source="sales", order_id=1, line_id=7)
    line = OrderLineData(
        line_ref=line_ref,
        order_name="SO001",
        product_code="MOUSE-01",
        product_name="Chuột không dây",
        ordered_qty=2,
        delivered_qty=2,
        returned_qty=0,
        held_qty=1,
        net_paid_amount=800_000,
        amount_status="known",
        product_category="mouse",
        policy_version="v1",
    )
    payment = PaymentEvidence(
        source_key="c1:account_payment:101",
        collected_amount=800_000,
        amount_status="known",
        allocated_to_line=800_000,
        verified=True,
        line_ref=line_ref,
    )
    order = OrderSnapshot(
        source="sales",
        order_id=1,
        order_name="SO001",
        company_id=1,
        partner_id=42,
        purchased_at=PURCHASED_AT,
        received_at=RECEIVED_AT,
        lines=(line,),
        payments=(payment,),
        total_collected_amount=800_000,
        collected_status="known",
        refund_history=(),
        refund_history_status="known",
        already_refunded_amount=0,
        pending_refund_amount=0,
    )
    return line_ref, order


def make_pos_order_sample() -> tuple[OrderLineRef, OrderLineData]:
    """Dòng POS cùng order_id=1 và line_id=7 để kiểm tra phân biệt nguồn."""
    line_ref = OrderLineRef(source="pos", order_id=1, line_id=7)
    line = OrderLineData(
        line_ref=line_ref,
        order_name="POS001",
        product_code="MOUSE-01",
        product_name="Chuột không dây",
        ordered_qty=1,
        delivered_qty=1,
        returned_qty=0,
        held_qty=0,
        net_paid_amount=320_000,
        amount_status="known",
        policy_version="v1",
    )
    return line_ref, line


def make_ticket_sample(line_ref: OrderLineRef) -> TicketSnapshot:
    return TicketSnapshot(
        ticket_id=100,
        ticket_name="RF-0100",
        company_id=1,
        partner_id=42,
        version=1,
        line_ref=line_ref,
        requested_qty=1,
        received_qty=1,
        eligible_qty=1,
        reason_code="defect",
        state="inspection",
        refund_method="bank_transfer",
        requested_at=REQUESTED_AT,
        claimed_condition="dead_on_arrival",
        claimed_seal_status="intact",
    )


def make_policy_sample() -> PolicySnapshot:
    return PolicySnapshot(
        policy_id=5,
        company_id=1,
        policy_code="DEFAULT",
        version="v1",
        effective_from=EFFECTIVE_FROM,
        effective_to=None,
        return_window_days=15,
        voucher_rule="recover_difference",
        clause_refs=("D12a", "D21a"),
    )


def test_sales_and_pos_same_line_id_are_distinct() -> None:
    sales_ref, sales_order = make_sales_order_sample()
    pos_ref, pos_line = make_pos_order_sample()

    assert sales_ref.order_id == pos_ref.order_id == 1
    assert sales_ref.line_id == pos_ref.line_id == 7
    assert sales_ref != pos_ref

    by_ref = {
        sales_ref: sales_order.lines[0].net_paid_amount,
        pos_ref: pos_line.net_paid_amount,
    }
    assert len(by_ref) == 2
    assert by_ref[sales_ref] == 800_000
    assert by_ref[pos_ref] == 320_000
    assert sales_order.lines[0].ordered_qty == 2
    assert sales_order.lines[0].held_qty == 1


def test_unknown_amount_is_distinct_from_zero() -> None:
    unpaid = RefundCalculation(amount_status="known", refund_amount=0)
    unknown = RefundCalculation(
        amount_status="unknown",
        refund_amount=None,
        missing_data=("payment_allocation",),
    )
    not_applicable = RefundCalculation(
        amount_status="not_applicable",
        refund_amount=None,
    )

    assert unpaid.refund_amount == 0
    assert unknown.refund_amount is None
    assert not_applicable.refund_amount is None
    assert unpaid != unknown
    assert unknown.missing_data == ("payment_allocation",)


def test_missing_data_eligibility_is_distinct_from_ineligible() -> None:
    missing = EligibilityResult(
        status="missing_data",
        eligible=None,
        policy_version=None,
        missing_data=("policy_at_purchase",),
    )
    ineligible = EligibilityResult(
        status="ineligible",
        eligible=False,
        policy_version="v1",
        blocked_reason="window_expired",
    )

    assert missing.eligible is None
    assert ineligible.eligible is False
    assert missing.status != ineligible.status


@pytest.mark.parametrize("bad_amount", [400_000.0, True, False])
def test_vnd_amount_rejects_float_and_bool(bad_amount: Any) -> None:
    with pytest.raises(ValidationError):
        RefundCalculation(amount_status="known", refund_amount=bad_amount)


def test_amount_status_must_match_none_presence() -> None:
    with pytest.raises(ValidationError):
        RefundCalculation(amount_status="known", refund_amount=None)
    with pytest.raises(ValidationError):
        RefundCalculation(amount_status="unknown", refund_amount=0)
    with pytest.raises(ValidationError):
        PaymentEvidence(
            source_key="c1:pos_payment:1",
            collected_amount=0,
            amount_status="unknown",
            allocated_to_line=None,
            verified=False,
        )


def test_timestamps_require_utc() -> None:
    naive = datetime(2026, 12, 21, 10, 0)
    ict = datetime(2026, 12, 21, 17, 0, tzinfo=timezone(timedelta(hours=7)))

    for bad_dt in (naive, ict):
        with pytest.raises(ValidationError):
            PolicySnapshot(
                policy_id=1,
                company_id=1,
                policy_code="DEFAULT",
                version="v1",
                effective_from=bad_dt,
                effective_to=None,
                return_window_days=15,
                voucher_rule=None,
            )


def test_ticket_distinguishes_requested_at_evaluated_at_and_order_milestones() -> None:
    sales_ref, sales_order = make_sales_order_sample()
    ticket = make_ticket_sample(sales_ref)
    pos_ref, pos_line = make_pos_order_sample()
    pos_order = OrderSnapshot(
        source="pos",
        order_id=1,
        order_name="POS001",
        company_id=1,
        partner_id=42,
        purchased_at=PURCHASED_AT,
        received_at=None,
        lines=(pos_line,),
    )

    # Sales có mốc nhận hàng (received_at), POS dùng mốc mua (purchased_at);
    # cả hai tách khỏi ngày khách gửi (requested_at) và ngày xét duyệt (EVALUATED_AT).
    assert sales_order.received_at == RECEIVED_AT
    assert pos_order.purchased_at == PURCHASED_AT
    assert pos_order.received_at is None
    assert ticket.requested_at == REQUESTED_AT
    assert EVALUATED_AT > ticket.requested_at
    assert (ticket.requested_at - RECEIVED_AT).days == 7
    assert (EVALUATED_AT - RECEIVED_AT).days == 10
    assert sales_order.lines[0].product_category == "mouse"
    assert pos_order.lines[0].line_ref == pos_ref


def test_ticket_and_inspection_timestamps_require_utc() -> None:
    sales_ref, _ = make_sales_order_sample()
    naive = datetime(2026, 12, 19, 9, 30)
    ict = datetime(2026, 12, 19, 16, 30, tzinfo=timezone(timedelta(hours=7)))

    for bad_dt in (naive, ict):
        with pytest.raises(ValidationError):
            TicketSnapshot(
                ticket_id=101,
                ticket_name="RF-0101",
                company_id=1,
                partner_id=42,
                version=1,
                line_ref=sales_ref,
                requested_qty=1,
                received_qty=None,
                eligible_qty=None,
                reason_code="change_of_mind",
                state="intake",
                requested_at=bad_dt,
            )
        with pytest.raises(ValidationError):
            InspectionResult(state="inspected", inspected_at=bad_dt)


def test_claimed_condition_preserved_when_not_inspected_and_seal_distinct() -> None:
    sales_ref, _ = make_sales_order_sample()
    no_seal_ticket = TicketSnapshot(
        ticket_id=102,
        ticket_name="RF-0102",
        company_id=1,
        partner_id=42,
        version=1,
        line_ref=sales_ref,
        requested_qty=1,
        received_qty=None,
        eligible_qty=None,
        reason_code="change_of_mind",
        state="intake",
        requested_at=REQUESTED_AT,
        claimed_condition="unused",
        claimed_seal_status="not_applicable",
        inspection=None,
    )
    unknown_seal_ticket = TicketSnapshot(
        ticket_id=103,
        ticket_name="RF-0103",
        company_id=1,
        partner_id=42,
        version=1,
        line_ref=sales_ref,
        requested_qty=1,
        received_qty=None,
        eligible_qty=None,
        reason_code="change_of_mind",
        state="intake",
        requested_at=REQUESTED_AT,
        claimed_condition="opened_box",
        claimed_seal_status="unknown",
        inspection=None,
    )
    inspected = InspectionResult(
        state="fault_not_reproduced",
        condition_code="clean",
        seal_status="broken",
        warranty_seal_status="intact",
        misuse_detected=False,
        inspected_at=EVALUATED_AT,
    )

    assert no_seal_ticket.inspection is None
    assert no_seal_ticket.claimed_condition == "unused"
    assert no_seal_ticket.claimed_seal_status == "not_applicable"
    assert unknown_seal_ticket.claimed_seal_status == "unknown"
    assert len({no_seal_ticket.claimed_seal_status, unknown_seal_ticket.claimed_seal_status}) == 2
    assert inspected.state == "fault_not_reproduced"
    assert inspected.seal_status == "broken"
    assert inspected.warranty_seal_status == "intact"
    assert inspected.misuse_detected is False


def test_order_snapshot_tracks_refund_history_and_separates_extra_refund() -> None:
    # Dựng dữ liệu đơn thu 1.000.000đ, đã hoàn 600.000đ (kèm bồi thường riêng 50.000đ);
    # phép tính trần còn lại 400.000đ thuộc Q05.
    line_ref = OrderLineRef(source="sales", order_id=2, line_id=11)
    line = OrderLineData(
        line_ref=line_ref,
        order_name="SO002",
        product_code="KB-01",
        product_name="Bàn phím cơ",
        ordered_qty=2,
        delivered_qty=2,
        returned_qty=1,
        held_qty=0,
        net_paid_amount=1_000_000,
        amount_status="known",
        product_category="keyboard",
    )
    payment = PaymentEvidence(
        source_key="c1:account_payment:201",
        collected_amount=1_000_000,
        amount_status="known",
        allocated_to_line=1_000_000,
        verified=True,
        line_ref=line_ref,
    )
    prior_refund = RefundHistoryEntry(
        reference_key="c1:refund_payout:1",
        payment_source_key=payment.source_key,
        line_ref=line_ref,
        status="refunded",
        refund_amount=600_000,
        amount_status="known",
        extra_refund=50_000,
    )
    order = OrderSnapshot(
        source="sales",
        order_id=2,
        order_name="SO002",
        company_id=1,
        partner_id=42,
        purchased_at=PURCHASED_AT,
        received_at=RECEIVED_AT,
        lines=(line,),
        payments=(payment,),
        total_collected_amount=1_000_000,
        collected_status="known",
        refund_history=(prior_refund,),
        refund_history_status="known",
        already_refunded_amount=600_000,
        pending_refund_amount=0,
    )

    assert order.total_collected_amount == 1_000_000
    assert order.already_refunded_amount == 600_000
    assert order.pending_refund_amount == 0
    assert order.refund_history[0].payment_source_key == payment.source_key
    assert order.refund_history[0].line_ref == line_ref
    assert order.refund_history[0].refund_amount == 600_000
    assert order.refund_history[0].extra_refund == 50_000


def test_order_snapshot_tracks_pending_reconciliation_hold() -> None:
    line_ref = OrderLineRef(source="sales", order_id=3, line_id=12)
    payment_key = "c1:account_payment:301"
    line = OrderLineData(
        line_ref=line_ref,
        order_name="SO003",
        product_code="KB-02",
        product_name="Bàn phím không dây",
        ordered_qty=2,
        delivered_qty=2,
        returned_qty=1,
        held_qty=1,
        net_paid_amount=1_000_000,
        amount_status="known",
    )
    payment = PaymentEvidence(
        source_key=payment_key,
        collected_amount=1_000_000,
        amount_status="known",
        allocated_to_line=1_000_000,
        verified=True,
        line_ref=line_ref,
    )
    refunded = RefundHistoryEntry(
        reference_key="c1:refund_payout:10",
        payment_source_key=payment_key,
        line_ref=line_ref,
        status="refunded",
        refund_amount=600_000,
    )
    reconciling = RefundHistoryEntry(
        reference_key="c1:refund_payout:11",
        payment_source_key=payment_key,
        line_ref=line_ref,
        status="reconciling",
        refund_amount=200_000,
    )
    order = OrderSnapshot(
        source="sales",
        order_id=3,
        order_name="SO003",
        company_id=1,
        partner_id=42,
        purchased_at=PURCHASED_AT,
        received_at=RECEIVED_AT,
        lines=(line,),
        payments=(payment,),
        total_collected_amount=1_000_000,
        collected_status="known",
        refund_history=(refunded, reconciling),
        refund_history_status="known",
        already_refunded_amount=600_000,
        pending_refund_amount=200_000,
    )

    assert [e.status for e in order.refund_history] == ["refunded", "reconciling"]
    assert all(e.payment_source_key == payment_key for e in order.refund_history)
    assert all(e.line_ref == line_ref for e in order.refund_history)
    assert order.already_refunded_amount == 600_000
    assert order.pending_refund_amount == 200_000


def test_single_payment_source_allocates_to_two_lines() -> None:
    line_a = OrderLineRef(source="sales", order_id=4, line_id=1)
    line_b = OrderLineRef(source="sales", order_id=4, line_id=2)
    shared_source_key = "c1:account_payment:401"
    payments = (
        PaymentEvidence(
            source_key=shared_source_key,
            collected_amount=1_000_000,
            amount_status="known",
            allocated_to_line=600_000,
            verified=True,
            line_ref=line_a,
        ),
        PaymentEvidence(
            source_key=shared_source_key,
            collected_amount=1_000_000,
            amount_status="known",
            allocated_to_line=400_000,
            verified=True,
            line_ref=line_b,
        ),
    )
    history = (
        RefundHistoryEntry(
            reference_key="c1:refund_payout:21",
            payment_source_key=shared_source_key,
            line_ref=line_a,
            status="refunded",
            refund_amount=300_000,
        ),
        RefundHistoryEntry(
            reference_key="c1:refund_payout:22",
            payment_source_key=shared_source_key,
            line_ref=line_b,
            status="pending",
            refund_amount=100_000,
        ),
    )
    order = OrderSnapshot(
        source="sales",
        order_id=4,
        order_name="SO004",
        company_id=1,
        partner_id=42,
        purchased_at=PURCHASED_AT,
        received_at=RECEIVED_AT,
        lines=(),
        payments=payments,
        total_collected_amount=1_000_000,
        collected_status="known",
        refund_history=history,
        refund_history_status="known",
        already_refunded_amount=300_000,
        pending_refund_amount=100_000,
    )

    alloc_by_line = {p.line_ref: p.allocated_to_line for p in order.payments}
    assert alloc_by_line == {line_a: 600_000, line_b: 400_000}
    assert {p.source_key for p in order.payments} == {shared_source_key}
    assert {h.line_ref: (h.status, h.refund_amount) for h in order.refund_history} == {
        line_a: ("refunded", 300_000),
        line_b: ("pending", 100_000),
    }


def test_refund_history_unknown_is_distinct_from_verified_zero() -> None:
    line_ref, _ = make_sales_order_sample()
    verified_zero = OrderSnapshot(
        source="sales",
        order_id=5,
        order_name="SO005",
        company_id=1,
        partner_id=42,
        purchased_at=PURCHASED_AT,
        received_at=RECEIVED_AT,
        lines=(),
        refund_history=(),
        refund_history_status="known",
        already_refunded_amount=0,
        pending_refund_amount=0,
    )
    unknown_history = OrderSnapshot(
        source="sales",
        order_id=5,
        order_name="SO005",
        company_id=1,
        partner_id=42,
        purchased_at=PURCHASED_AT,
        received_at=RECEIVED_AT,
        lines=(),
        refund_history=(),
        refund_history_status="unknown",
        already_refunded_amount=None,
        pending_refund_amount=None,
        missing_data=("refund_history",),
    )

    assert verified_zero.already_refunded_amount == 0
    assert verified_zero.pending_refund_amount == 0
    assert unknown_history.already_refunded_amount is None
    assert unknown_history.pending_refund_amount is None
    assert verified_zero != unknown_history

    with pytest.raises(ValidationError):
        OrderSnapshot(
            source="sales",
            order_id=5,
            order_name="SO005",
            company_id=1,
            partner_id=42,
            purchased_at=PURCHASED_AT,
            received_at=RECEIVED_AT,
            lines=(),
            refund_history_status="unknown",
            already_refunded_amount=0,
            pending_refund_amount=0,
        )
    with pytest.raises(ValidationError):
        OrderSnapshot(
            source="sales",
            order_id=5,
            order_name="SO005",
            company_id=1,
            partner_id=42,
            purchased_at=PURCHASED_AT,
            received_at=RECEIVED_AT,
            lines=(),
            refund_history_status="known",
            already_refunded_amount=None,
            pending_refund_amount=0,
        )
    with pytest.raises(ValidationError):
        OrderSnapshot(
            source="sales",
            order_id=5,
            order_name="SO005",
            company_id=1,
            partner_id=42,
            purchased_at=PURCHASED_AT,
            received_at=RECEIVED_AT,
            lines=(),
            refund_history=(
                RefundHistoryEntry(
                    reference_key="c1:refund_payout:99",
                    payment_source_key="c1:account_payment:99",
                    line_ref=line_ref,
                    status="reconciling",
                    refund_amount=None,
                    amount_status="unknown",
                ),
            ),
            refund_history_status="known",
            already_refunded_amount=0,
            pending_refund_amount=0,
        )
    with pytest.raises(ValidationError):
        RefundHistoryEntry(
            reference_key="c1:refund_payout:100",
            payment_source_key="c1:account_payment:100",
            line_ref=line_ref,
            status="refunded",
            refund_amount=100_000,
            extra_refund=True,
        )


@pytest.mark.parametrize(
    "status",
    ["pending", "reconciling", "succeeded", "failed"],
)
def test_payout_result_uses_single_status_for_all_states(status: PayoutStatus) -> None:
    result = PayoutResult(
        request_key="req-001",
        ticket_id=100,
        assessment_id=1,
        status=status,
        payout_ref="SIM-001" if status == "succeeded" else None,
        refund_amount=400_000,
        extra_refund=0,
    )

    assert result.status == status
    assert not hasattr(result, "reconciling")


def test_payout_result_rejects_reconciling_flag() -> None:
    bad_kwargs: dict[str, Any] = {
        "request_key": "req-001",
        "ticket_id": 100,
        "assessment_id": 1,
        "status": "reconciling",
        "payout_ref": None,
        "refund_amount": 400_000,
        "extra_refund": 0,
        "reconciling": False,
    }
    with pytest.raises(TypeError):
        PayoutResult(**bad_kwargs)


def test_all_service_stubs_raise_not_implemented() -> None:
    session = make_session()
    sales_ref, order = make_sales_order_sample()
    ticket = make_ticket_sample(sales_ref)
    policy = make_policy_sample()
    eligibility = EligibilityResult(
        status="eligible",
        eligible=True,
        policy_version=policy.version,
    )

    with pytest.raises(PermissionDeniedError):
        read_order_lines(session, "sales", 1)
    with pytest.raises(PermissionDeniedError):
        read_order_snapshot(session, "sales", 1)
    with pytest.raises(PermissionDeniedError):
        lookup_order(session, "SO001", "order_code")
    with pytest.raises(NotImplementedError):
        get_policy(session, sales_ref, "defect", order.purchased_at)
    with pytest.raises(NotImplementedError):
        check_eligibility(ticket, order, policy, UTC_NOW)
    with pytest.raises(NotImplementedError):
        calculate_refund(ticket, order, policy, eligibility)
    with pytest.raises(NotImplementedError):
        reserve_quantity(session, ticket.ticket_id, ticket.version, sales_ref, 1)
    with pytest.raises(NotImplementedError):
        create_payout(
            session,
            ticket.ticket_id,
            ticket.version,
            1,
            "req-001",
            "bank_transfer",
        )


def test_minimal_manifest_is_valid_and_independent() -> None:
    manifest_path = (
        Path(__file__).resolve().parent.parent
        / "odoo_addons"
        / "refund_agent"
        / "__manifest__.py"
    )
    manifest = ast.literal_eval(manifest_path.read_text(encoding="utf-8"))

    assert isinstance(manifest, dict)
    assert manifest["version"].startswith("19.0.")
    assert manifest["installable"] is True
    assert manifest["license"]
    assert "base" in manifest["depends"]
    assert "gocsetup_demo" not in manifest["depends"]
