"""Replay inputs from 41ec0d0, compare outputs separately against Q04."""

import csv
import json
import re
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from refund_agent.services import (
    InspectionResult,
    OrderLineData,
    OrderLineRef,
    OrderSnapshot,
    PaymentEvidence,
    PolicySnapshot,
    TicketSnapshot,
    calculate_refund,
    check_eligibility,
)
from refund_agent.services.contracts import OrderSource, SealStatus
from refund_agent.services.policy import validate_policy
from refund_agent.services.settlement import plan

HERE = Path(__file__).parent
DOCS = HERE.parent / "docs/design"
NOW = datetime(2026, 12, 16, tzinfo=UTC)
with (HERE / "fixtures/returns.csv").open(encoding="utf8") as stream:
    INPUTS = {r["ma_ca"]: r for r in csv.DictReader(stream)}
EXPECTED = {
    row.split("|")[1].strip(" *"): row.split("|")
    for row in (DOCS / "sample-policies-and-cases.md").read_text(encoding="utf8").splitlines()
    if row.startswith("| **RC")
}


def sample(index: int = 0) -> PolicySnapshot:
    row = json.loads((DOCS / "sample-policies.json").read_text(encoding="utf8"))["policies"][index]
    params = row["parameters"]
    policy = PolicySnapshot(
        index + 1,
        1,
        row["code"],
        str(row["version"]),
        datetime.fromisoformat(row["valid_from"]),
        None,
        params["refund_window_days"],
        params["voucher_partial_return_mode"],
        tuple(c["code"] for c in row["clauses"]),
        parameters=params,
    )
    validate_policy(policy)
    return policy


def scenario(code: str) -> tuple[TicketSnapshot, OrderSnapshot]:
    r = INPUTS[code]
    source: OrderSource = "sales" if r["ma_don"].startswith("SO") else "pos"
    ref = OrderLineRef(source, int(re.sub(r"\D", "", r["ma_don"])), 1)
    category = {"key": "software_key", "thiet_bi_tk": "account_device"}.get(
        r["loai_dac_thu"], r["loai_dac_thu"]
    )
    price = int(r["thanh_tien"])
    quantity = int(r["sl"])
    serial = r["serial"]
    line = OrderLineData(
        ref,
        r["ma_don"],
        r["ma_sp"],
        r["ma_sp"],
        quantity,
        quantity,
        int(r["returned"]),
        int(r["ho_so_mo_khac"]),
        price,
        "known",
        category,
        (serial,) if serial else (),
    )
    collected = price if r["thanh_toan"] == "da_thu" else 0

    def day(name: str) -> datetime:
        return datetime.fromisoformat(r[name]).replace(tzinfo=UTC)

    order = OrderSnapshot(
        source,
        ref.order_id,
        r["ma_don"],
        1,
        1,
        day("ngay_mua"),
        day("ngay_nhan") if r["ngay_nhan"] else None,
        (line,),
        (PaymentEvidence("p1", collected, "known", collected, True, ref),),
        collected,
        "known",
        (),
        "known",
        0,
        0,
    )
    condition = r["tinh_trang_kiem"]
    seal: SealStatus = "broken" if "da_mo" in condition else "intact"
    count = int(r["sl_yeu_cau"])
    inspection = InspectionResult(
        "fault_not_reproduced" if r["ly_do"] == "hong" and "khong_loi" in condition else "inspected",
        condition,
        seal,
    )
    anchor = order.received_at or day("ngay_mua")
    months = anchor.month - 1 + int(r["bao_hanh_thang"])
    expiration = anchor.replace(year=anchor.year + months // 12, month=months % 12 + 1)
    ticket = TicketSnapshot(
        1,
        code,
        1,
        1,
        1,
        ref,
        count,
        count,
        count,
        r["ly_do"],
        "inspected",
        serial_number=serial if r["serial_khop"] == "1" else "mismatch",
        requested_at=day("ngay_yeu_cau"),
        inspection=inspection,
        wants_exchange=r["muon"] == "doi",
        warranty_valid=day("ngay_yeu_cau") <= expiration,
        activated=r["da_kich_hoat"] == "1",
        logged_out=r["da_dang_xuat"] == "1",
        missing_box=r["thieu_hop"] == "1",
        missing_accessories=int(r["thieu_phu_kien"]),
        retained_gift_value=int(r["gift"]),
        recent_refunds=int(r["recent"]),
    )
    return ticket, order


@pytest.mark.parametrize("code", [f"RC{i:02}" for i in range(1, 41)])
def test_q04(code: str) -> None:
    ticket, order = scenario(code)
    policy = sample()
    check = check_eligibility(ticket, order, policy, NOW)
    result = calculate_refund(ticket, order, policy, check)
    expected = EXPECTED[code]
    amount = re.sub(r"\D", "", expected[5])
    assert result.amount_status == expected[4].strip(" *`")
    assert result.refund_amount == (int(amount) if amount else None)
    clauses = set(re.findall(r"(?:CS-\d+\.\d+|D\d+[a-z]?)", expected[7]))
    actual = set(result.basis_refs) | {c.clause_ref for c in check.criteria}
    assert clauses & actual, (code, actual, clauses)
    proposal = plan(ticket, policy, result, cash_balance=30000000)
    if "Trưởng ca" in expected[6]:
        assert proposal.approver == "shift_lead"
    if "Quản lý duyệt" in expected[6]:
        assert proposal.approver == "manager"
    if "cash_counter" in expected[6]:
        assert "cash" in proposal.methods
    if "Từ chối" in expected[6] and "sửa" not in expected[6]:
        assert check.route == "reject"
    if "exchange" in expected[6]:
        assert check.route == "exchange"
    if "repair" in expected[6]:
        assert check.route == ("paid_repair" if "repair_paid" in expected[6] else "repair")


@pytest.mark.parametrize(
    "code,route,amount",
    [
        ("RC02", "refund", 4500000),
        ("RC20", "refund", 5290000),
        ("RC06", "exchange", None),
        ("RC27", "refund", 11891500),
        ("RC28", "refund", 2072000),
        ("RC32", "refund", 13800000),
        ("RC16", "refund", 2790000),
    ],
)
def test_techmart(code: str, route: str, amount: int | None) -> None:
    ticket, order = scenario(code)
    p = sample(1)
    check = check_eligibility(ticket, order, p, NOW)
    assert check.route == route
    assert calculate_refund(ticket, order, p, check).refund_amount == amount


def test_preliminary_and_missing_date() -> None:
    ticket, order = scenario("RC01")
    early = replace(ticket, inspection=None, claimed_condition="defect")
    p = sample()
    check = check_eligibility(early, order, p, NOW)
    assert check.eligible
    assert calculate_refund(early, order, p, check).amount_status == "unknown"
    assert check_eligibility(early, replace(order, received_at=None), p, NOW).eligible is None


@pytest.mark.parametrize("index,limit", [(0, 7), (1, 15)])
@pytest.mark.parametrize("source", ["sales", "pos"])
@pytest.mark.parametrize("offset", [None, -1, 0, 1], ids=["same-day", "before", "last", "after"])
def test_refund_window(index: int, limit: int, source: OrderSource, offset: int | None) -> None:
    ticket, order = scenario("RC01")
    ref = replace(ticket.line_ref, source=source)
    anchor = order.received_at if source == "sales" else order.purchased_at
    assert anchor is not None
    day = 0 if offset is None else limit + offset
    order = replace(
        order,
        source=source,
        received_at=order.received_at if source == "sales" else None,
        lines=(replace(order.lines[0], line_ref=ref),),
        payments=(replace(order.payments[0], line_ref=ref),),
    )
    ticket = replace(ticket, line_ref=ref, requested_at=anchor + timedelta(days=day))
    result = check_eligibility(ticket, order, sample(index), anchor + timedelta(days=50))
    assert result.route == ("refund" if day <= limit else "exchange")


@pytest.mark.parametrize("index,limit", [(0, 5_000_000), (1, 2_000_000)])
@pytest.mark.parametrize("offset", [-1, 0, 1])
def test_approval_threshold(index: int, limit: int, offset: int) -> None:
    ticket, order = scenario("RC01")
    policy = sample(index)
    price = limit + offset
    order = replace(
        order,
        lines=(replace(order.lines[0], net_paid_amount=price),),
        total_collected_amount=price,
        payments=(replace(order.payments[0], collected_amount=price, allocated_to_line=price),),
    )
    check = check_eligibility(ticket, order, policy, NOW)
    calc = calculate_refund(ticket, order, policy, check)
    assert calc.refund_amount == price
    assert plan(ticket, policy, calc).approver == ("manager" if offset >= 0 else "shift_lead")
