from typing import Any

from refund_agent.services.breakdown import Stage, approval_stage, stages


def evidence(amount: int | None, deductions: list[list[object]], reason: str = "damaged",
             net_paid: int = 1_499_000) -> dict[str, Any]:
    return {
        "quantity": 2,
        "received_qty": 2,
        "reason": reason,
        "net_paid": net_paid,
        "collected": 2_349_500,
        "policy": {"parameters": {"opened_box_restocking_pct": 10}},
        "calculation": {"refund_amount": amount, "deductions": deductions, "cap_amount": net_paid},
        "inspection": {"seal_status": "broken"},
        "purchased_at": "2026-12-20 18:00:00+00:00",
        "received_at": None,
        "requested_at": "2026-12-27 05:45:37+00:00",
        "eligibility": {"criteria": [
            {"code": "quantity", "passed": True, "reason": "Có thể xét 2 chiếc."},
            {"code": "deadline", "passed": True, "reason": "Ngày 3, hạn 7 ngày."},
            {"code": "seal", "passed": True, "reason": "Tình trạng niêm phong: broken."},
        ]},
    }


def build(data: dict[str, Any]) -> dict[str, Stage]:
    rows = stages(data, unit_price=749_500, bought=2, reason="Hỏng / lỗi", condition="Lỗi nhà sản xuất")
    return {row.name: row for row in rows}


def test_stages_reconcile_from_price_to_refund() -> None:
    result = build(evidence(1_349_100, [["CS-2.3", 149_900]], reason="change_of_mind"))
    assert list(result) == ["Yêu cầu của khách", "Thời hạn trả", "Kiểm hàng", "Giá trị phần trả",
                            "Khoản trừ", "Giới hạn được hoàn"]
    assert result["Giá trị phần trả"].value == "1.499.000đ"
    assert result["Khoản trừ"].value == "-149.900đ"
    assert result["Khoản trừ"].details == [("Phí đổi trả do đã mở hộp (10%)", "-149.900đ")]


def test_discount_shop_dates_and_no_deduction_are_stated() -> None:
    result = build(evidence(1_400_000, [], net_paid=1_400_000))
    assert ("Giảm giá trên đơn", "-99.000đ") in result["Giá trị phần trả"].details
    assert ("Ngày mua", "21/12/2026") in result["Thời hạn trả"].details
    assert ("Ngày nhận", "Chưa rõ") in result["Thời hạn trả"].details
    assert result["Kiểm hàng"].details == [("Kho đã nhận", "2/2 chiếc"), ("Niêm phong", "Đã mở")]
    assert ("Hàng lỗi hoặc giao sai không chịu phí mở hộp.", "") in result["Khoản trừ"].details


def test_refused_line_stops_before_money() -> None:
    assert list(build(evidence(None, []))) == ["Yêu cầu của khách", "Thời hạn trả", "Kiểm hàng"]


def test_approval_names_the_role_and_limit() -> None:
    stage = approval_stage("shift_lead", 1_499_000, 4_999_999)
    assert stage and stage.value == "Trưởng ca"
    assert ("Trưởng ca duyệt đến", "4.999.999đ") in stage.details
    assert approval_stage(None, 0, None) is None


def test_missing_box_waiver_uses_recorded_evidence() -> None:
    data = evidence(400000, [], reason="wrong_item", net_paid=400000)
    data["policy"]["parameters"]["missing_box_applies_to_defect"] = False
    assert not any("Thiếu hộp" in text for text, _ in build(data)["Khoản trừ"].details)
    data["missing_box"] = True
    assert any("Thiếu hộp · miễn phí" in text for text, _ in build(data)["Khoản trừ"].details)
