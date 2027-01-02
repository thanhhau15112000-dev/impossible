"""Luồng chuyển trạng thái Ticket theo tài liệu Q01 (T04, Python thuần).

Bảng ``STEPS`` chép đúng sơ đồ trong ``docs/design/business-rules-and-states.md``
mục 3. Bước không có trong bảng là bị chặn.
"""

from collections.abc import Collection
from dataclasses import dataclass
from typing import Literal

from .contracts import PermissionDeniedError, ValidationError

# "manager" là Quản lý nghiệp vụ: duyệt mọi khoản, mở lại Ticket, kết thúc hủy sau khi đã duyệt.
Role = Literal["intake", "inspection", "payout", "manager"]


@dataclass(frozen=True)
class Step:
    """Điều kiện của một bước chuyển."""

    # Có một trong các vai trò này là được làm. Không vai trò nào làm thay được vai trò khác (D28).
    roles: frozenset[Role]
    needs_reason: bool = False
    # Bước làm thay đổi căn cứ tính tiền, nên kết quả tính trước đó phải tính lại (D26).
    bumps_version: bool = False


def _step(*roles: Role, reason: bool = False, bump: bool = False) -> Step:
    return Step(frozenset(roles), needs_reason=reason, bumps_version=bump)


STEPS: dict[tuple[str, str], Step] = {
    ("draft", "verified"): _step("intake", bump=True),
    ("draft", "cancelled"): _step("intake", reason=True),
    ("verified", "waiting_return"): _step("intake", "inspection", bump=True),
    ("verified", "closed"): _step("intake"),
    ("verified", "cancelled"): _step("intake", reason=True),
    # Nhận hàng chỉ ghi kho đã nhận, phải kiểm từng dòng rồi mới tính tiền (D17, D18).
    ("waiting_return", "received"): _step("inspection"),
    # Hủy vận đơn GHN thì chọn lại cách trả hàng.
    ("waiting_return", "verified"): _step("intake", bump=True),
    ("waiting_return", "cancelled"): _step("intake", reason=True),
    ("received", "inspected"): _step("inspection", bump=True),
    # Thêm món còn thiếu của nhóm ưu đãi; khách không mang tới thì quay lại (D21a).
    ("inspected", "waiting_return"): _step("intake", reason=True, bump=True),
    ("waiting_return", "inspected"): _step("intake", reason=True, bump=True),
    # Kết quả kiểm chưa rõ, trả về kho kiểm lại.
    ("inspected", "received"): _step("intake", "inspection", reason=True, bump=True),
    ("inspected", "waiting_confirm"): _step("intake"),
    ("inspected", "closed"): _step("intake"),
    ("inspected", "cancelled"): _step("intake", reason=True),
    ("waiting_confirm", "waiting_approval"): _step("intake"),
    # Sửa phương án trong lúc chờ khách: tính lại và xin xác nhận lại.
    ("waiting_confirm", "waiting_confirm"): _step("intake", bump=True),
    # Sửa dữ liệu hoặc khách chưa đồng ý: quay lại tính tiền.
    # Quay lại vì khách từ chối thì kết quả kiểm và phương án cũ vẫn dùng để bàn giao hàng.
    ("waiting_confirm", "inspected"): _step("intake", "inspection", reason=True),
    ("waiting_approval", "inspected"): _step("intake", "inspection", "manager", reason=True),
    ("approved", "inspected"): _step("intake", "inspection", reason=True),
    ("waiting_confirm", "closed"): _step("intake"),
    ("waiting_confirm", "cancelled"): _step("intake", reason=True),
    ("waiting_approval", "approved"): _step("manager"),
    ("waiting_approval", "waiting_confirm"): _step("intake", bump=True),
    # Người duyệt từ chối.
    ("waiting_approval", "closed"): _step("manager", reason=True),
    ("waiting_approval", "cancelled"): _step("intake", reason=True),
    ("approved", "waiting_confirm"): _step("intake", bump=True),
    ("approved", "paid"): _step("payout"),
    ("approved", "cancelled"): _step("manager", reason=True),
    ("paid", "closed"): _step("intake"),
    ("closed", "reopened"): _step("intake", "manager", reason=True),
    ("reopened", "waiting_confirm"): _step("intake", "manager", bump=True),
    ("reopened", "closed"): _step("intake", "manager"),
}


def check_step(
    current: str,
    new: str,
    roles: Collection[Role] | None,
    reason: str = "",
    was_approved: bool = False,
) -> Step:
    """Trả điều kiện của bước nếu được phép, ngược lại báo lỗi.

    ``roles`` là các vai trò của người đang thao tác. ``None`` nghĩa là hệ thống tự
    làm: vẫn phải đúng thứ tự và đủ lý do, chỉ không kiểm vai trò.
    ``was_approved`` là Ticket đã từng được duyệt, khi đó chỉ Quản lý được hủy, kể cả
    lúc Ticket đã quay lại chờ khách xác nhận.
    """
    step = STEPS.get((current, new))
    if step is None:
        raise ValidationError("Không được chuyển thẳng giữa hai trạng thái này.")
    allowed = frozenset({"manager"}) if new == "cancelled" and was_approved else step.roles
    if roles is not None and allowed.isdisjoint(roles):
        raise PermissionDeniedError("Bạn không có quyền thực hiện bước này.")
    if step.needs_reason and not reason.strip():
        raise ValidationError("Cần nhập lý do.")
    return step
