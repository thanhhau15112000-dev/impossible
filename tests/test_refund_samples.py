"""Validate reference data only. Passing here is not Odoo acceptance."""

import json
from datetime import date

from refund_samples import DATA, actors, refund_input, special_orders


def test_reference_cases() -> None:
    expected = json.loads((DATA / "expected.json").read_text(encoding="utf8"))
    inputs = json.loads((DATA / "inputs.json").read_text(encoding="utf8"))
    assert inputs.keys() == expected.keys() == {f"RC{i:02}" for i in range(1, 41)}
    for key, result in expected.items():
        initial = refund_input(key)
        assert initial["sale_policy"]["code"] == "GOCSETUP-V1"
        order, request = initial["order"], initial["request"]
        assert order["ma_don"] == request["ma_don"], key
        assert any(line["ma_sp"] == request["ma_sp"] for line in initial["lines"]), key
        assert all(line["ma_don"] == order["ma_don"] for line in initial["lines"]), key
        if order["ngay_nhan"]:
            requested = date.fromisoformat(request["ngay_yeu_cau"])
            received = date.fromisoformat(order["ngay_nhan"])
            assert (requested - received).days == request["so_ngay"], key
        else:
            assert key in {"RC05", "RC39"} and order["thanh_toan"] == "chua_thu"
        assert len(request) == 15 and not any("mong_doi" in name for name in request)
        assert result["source"] and result["decision"]
        assert result["state"] in {"known", "unknown", "not_applicable"}
        if result["state"] == "known":
            assert type(result["amount"]) is int and result["amount"] >= 0
        else:
            assert result["amount"] is None
    assert expected["RC28"]["amount"] == 2_279_200
    assert expected["RC33"]["amount"] == 17_100_000
    assert len(inputs["RC36"]["history"]) == 3
    assert {k for k, v in expected.items() if v["amount"] == 0} == {"RC05", "RC39"}
    assert {k for k, v in expected.items() if v["state"] == "unknown"} == {
        "RC10", "RC34", "RC35"
    }


def test_policy_comparisons() -> None:
    cases = json.loads((DATA / "techmart.json").read_text(encoding="utf8"))
    assert cases.keys() == {f"TM-{i:02}" for i in range(1, 11)}
    for key, case in cases.items():
        initial = refund_input(key)
        assert initial.pop("sale_policy")["code"] == "TECHMART-V1"
        assert case["expected"] and "expected" not in initial
        if "base" in case:
            original = refund_input(case["base"])
            original.pop("sale_policy")
            assert initial == original


def test_fixture_isolation() -> None:
    users = actors()
    assert len(users) == 8
    users["guest"]["verified"] = True
    assert actors()["guest"]["verified"] is False
    special_orders()["serial"]["open_serials"].append("B")
    assert special_orders()["serial"]["open_serials"] == ["A"]
    refund_input("RC01")["lines"].clear()
    assert refund_input("RC01")["lines"]
