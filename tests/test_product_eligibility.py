"""ITCP-207: đối chiếu điều kiện trả hàng và căn cứ với GocSetUp V1."""

from dataclasses import replace

import pytest
from refund_agent.services import calculate_refund, check_eligibility
from test_refund_cases import NOW, sample, scenario


@pytest.mark.parametrize(
    ("code", "status", "reason", "ref"),
    [
        ("RC08", "ineligible", "activated", "CS-3.1"),
        ("RC30", "ineligible", "hygiene", "CS-3.2"),
        ("RC34", "missing_data", "logout", "CS-3.3"),
        ("RC35", "needs_review", "serial_mismatch", "CS-3.4"),
    ],
)
def test_special_category_rules(code: str, status: str, reason: str, ref: str) -> None:
    ticket, order = scenario(code)
    policy = sample()
    check = check_eligibility(ticket, order, policy, NOW)
    assert (check.status, check.blocked_reason) == (status, reason)
    assert check.criteria[-1].clause_ref == ref
    result = calculate_refund(ticket, order, policy, check)
    assert result.refund_amount is None
    assert result.amount_status == ("not_applicable" if status == "ineligible" else "unknown")


@pytest.mark.parametrize("condition", [None, "", "unknown", "   "])
def test_opened_earbuds_need_condition_before_rejection(condition: str | None) -> None:
    ticket, order = scenario("RC30")
    assert ticket.inspection
    ticket = replace(ticket, inspection=replace(ticket.inspection, condition_code=condition))
    policy = sample()
    check = check_eligibility(ticket, order, policy, NOW)
    assert check.status == "missing_data"
    assert check.missing_data == ("inspection",)
    assert check.criteria[-1].clause_ref == "CS-3.2"
    assert calculate_refund(ticket, order, policy, check).amount_status == "unknown"


def test_unknown_seal_is_not_an_opened_box() -> None:
    ticket, order = scenario("RC30")
    assert ticket.inspection
    ticket = replace(ticket, inspection=replace(ticket.inspection, seal_status="unknown"))
    check = check_eligibility(ticket, order, sample(), NOW)
    assert check.missing_data == ("seal",)
    assert check.criteria[-1].clause_ref == "CS-3.2"


def test_opened_regular_product_uses_restocking_policy() -> None:
    ticket, order = scenario("RC27")
    policy = sample()
    check = check_eligibility(ticket, order, policy, NOW)
    assert check.status == "eligible"
    seal = next(c for c in check.criteria if c.code == "seal")
    assert seal.clause_ref == "CS-2.3"
    assert seal.reason == "Tình trạng niêm phong: broken"
    result = calculate_refund(ticket, order, policy, check)
    assert result.deductions == (("CS-2.3", 1_399_000),)
    assert result.refund_amount == 12_591_000


def test_missing_charger_is_a_deduction_not_a_rejection() -> None:
    ticket, order = scenario("RC32")
    policy = sample()
    check = check_eligibility(ticket, order, policy, NOW)
    assert check.status == "eligible"
    assert any(c.code == "accessories" and c.clause_ref == "CS-4.2" for c in check.criteria)
    result = calculate_refund(ticket, order, policy, check)
    assert result.deductions == (("CS-4.2", 750_000),)
    assert result.refund_amount == 14_250_000


def test_missing_accessory_respects_defect_exemption() -> None:
    ticket, order = scenario("RC32")
    base = sample()
    policy = replace(
        base,
        parameters={**base.parameters, "missing_accessory_applies_to_defect": False},
    )
    check = check_eligibility(ticket, order, policy, NOW)
    result = calculate_refund(ticket, order, policy, check)
    assert result.deductions == ()
    assert result.refund_amount == 15_000_000


def test_opened_earbuds_with_confirmed_defect_can_be_returned() -> None:
    ticket, order = scenario("RC30")
    assert ticket.inspection
    ticket = replace(
        ticket, reason_code="defect", inspection=replace(ticket.inspection, condition_code="loi_nsx")
    )
    check = check_eligibility(ticket, order, sample(), NOW)
    assert check.status == "eligible"


def test_missing_claim_does_not_reject_earbuds_before_inspection() -> None:
    ticket, order = scenario("RC30")
    ticket = replace(ticket, inspection=None, claimed_seal_status="broken", claimed_condition=None)
    check = check_eligibility(ticket, order, sample(), NOW)
    assert check.missing_data == ("claimed_condition",)
    assert check.criteria[-1].clause_ref == "CS-3.2"
