"""Kiểm thử luồng trạng thái Ticket T04 (Python thuần, không cần Odoo)."""

import re
from itertools import product
from pathlib import Path

import pytest

from refund_agent.services.contracts import PermissionDeniedError, ValidationError
from refund_agent.services.ticket_flow import STEPS, Role, check_step

STATES = {
    "draft", "verified", "waiting_return", "received", "inspected", "waiting_confirm",
    "waiting_approval",
    "approved", "paid", "closed", "cancelled", "reopened",
}
ALL_ROLES: set[Role] = {"intake", "inspection", "payout", "manager"}
Q01 = Path(__file__).parents[1] / "docs" / "design" / "business-rules-and-states.md"


def test_steps_match_q01_diagram() -> None:
    """Bảng trong code khớp từng mũi tên của sơ đồ Q01, không thêm, không bớt."""
    arrows = set(re.findall(r"^ +(\w+) --> (\w+) :", Q01.read_text(encoding="utf-8"), re.M))

    assert set(STEPS) == arrows
    assert {state for step in STEPS for state in step} == STATES


@pytest.mark.parametrize(("current", "new"), sorted(product(STATES, STATES) - STEPS.keys()))
def test_step_outside_diagram_is_blocked(current: str, new: str) -> None:
    """Nhảy cóc, đi lùi hoặc đi từ Ticket đã đóng, đã hủy đều bị chặn, kể cả đủ mọi quyền."""
    for roles in (ALL_ROLES, None):
        with pytest.raises(ValidationError, match="chuyển thẳng"):
            check_step(current, new, roles, "có lý do")


@pytest.mark.parametrize(("current", "new"), sorted(STEPS))
def test_only_listed_roles_can_move(current: str, new: str) -> None:
    """Mỗi bước chỉ vai trò được giao mới làm được, không vai trò nào làm thay."""
    step = STEPS[current, new]
    for role in ALL_ROLES:
        if role in step.roles:
            assert check_step(current, new, {role}, "lý do") is step
        else:
            with pytest.raises(PermissionDeniedError):
                check_step(current, new, {role}, "lý do")
    with pytest.raises(PermissionDeniedError):
        check_step(current, new, set(), "lý do")


def test_approve_pay_and_late_cancel_have_their_own_role() -> None:
    """D28, C6: duyệt, xác nhận chi và hủy sau duyệt mỗi bước một vai trò."""
    assert STEPS["waiting_approval", "approved"].roles == {"manager"}
    assert STEPS["approved", "paid"].roles == {"payout"}
    assert STEPS["approved", "cancelled"].roles == {"manager"}


def test_cancel_after_approval_is_for_manager_only() -> None:
    """Đã từng duyệt thì chỉ Quản lý được hủy, dù Ticket đang ở trạng thái nào."""
    for current, new in STEPS:
        if new != "cancelled":
            # Các bước khác không đổi người làm.
            assert check_step(current, new, None, "lý do", was_approved=True)
            continue
        for role in ALL_ROLES - {"manager"}:
            with pytest.raises(PermissionDeniedError):
                check_step(current, new, {role}, "lý do", was_approved=True)
        assert check_step(current, new, {"manager"}, "lý do", was_approved=True)


def test_cancel_reject_and_reopen_need_reason() -> None:
    """Hủy, từ chối duyệt, mở lại và quay về kiểm, nhận hàng hoặc tính lại phải có lý do, chỉ gõ dấu cách thì không tính."""
    needing = {pair for pair, step in STEPS.items() if step.needs_reason}

    assert needing == {pair for pair in STEPS if pair[1] in ("cancelled", "reopened")} | {
        ("waiting_approval", "closed"), ("inspected", "received"), ("waiting_confirm", "inspected"),
        ("waiting_approval", "inspected"), ("approved", "inspected"),
        ("inspected", "waiting_return"), ("waiting_return", "inspected"),
    }
    for current, new in needing:
        with pytest.raises(ValidationError, match="lý do"):
            check_step(current, new, None, "   ")
