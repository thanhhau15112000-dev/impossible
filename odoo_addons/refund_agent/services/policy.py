"""Validate parameters shared by the form and independent simulations."""

from datetime import UTC, datetime

from .contracts import (
    OrderLineRef,
    PermissionDeniedError,
    PolicySnapshot,
    SessionContext,
    ValidationError,
)


def number(policy: PolicySnapshot, key: str) -> int:
    value = policy.parameters.get(key)
    if type(value) is not int or value < 0 or (key.endswith(("_pct", "_pct_each")) and value > 100):
        raise ValidationError(f"Thiếu hoặc sai tham số {key}")
    return value


def validate_policy(policy: PolicySnapshot) -> None:
    if policy.effective_to and policy.effective_to <= policy.effective_from:
        raise ValidationError("Ngày kết thúc phải sau ngày bắt đầu.")
    for key in (
        "refund_window_days",
        "exchange_window_days",
        "return_handover_days",
        "shift_lead_max_amount_vnd",
        "opened_box_restocking_pct",
        "missing_box_deduction_pct",
        "missing_accessory_deduction_pct_each",
        "frequency_alert_max_count",
        "frequency_alert_window_days",
        "media_retention_days",
        "cash_counter_max_amount_vnd",
    ):
        number(policy, key)
    p = policy.parameters
    if number(policy, "exchange_window_days") < number(policy, "refund_window_days"):
        raise ValidationError("Hạn đổi hàng phải bao gồm thời gian hoàn tiền.")
    if not isinstance(p.get("special_categories"), dict):
        raise ValidationError("Thiếu quy định cho nhóm sản phẩm đặc thù.")
    if policy.voucher_rule not in ("recover_difference", "return_full_group"):
        raise ValidationError("Chưa chọn cách xử lý voucher.")
    if p.get("require_human_approval") is not True or number(policy, "rounding_unit_vnd") != 1:
        raise ValidationError("Phải có người duyệt và tính đến đồng.")
    for key in (
        "separate_approver_and_cashier",
        "frequency_alert_enabled",
        "combo_allow_split",
        "missing_box_applies_to_defect",
        "missing_accessory_applies_to_defect",
    ):
        if type(p.get(key)) is not bool:
            raise ValidationError(f"Thiếu lựa chọn {key}")
    methods = p.get("allowed_refund_methods")
    if (
        not isinstance(methods, list)
        or not methods
        or any(m not in ("cash_counter", "bank_transfer") for m in methods)
    ):
        raise ValidationError("Cần chọn phương thức chi hợp lệ.")
    if not policy.clause_refs or len(set(policy.clause_refs)) != len(policy.clause_refs):
        raise ValidationError("Cần có điều khoản với mã không trùng nhau.")


def lookup(
    session: SessionContext, line: OrderLineRef, reason: str, purchased_at: datetime | None
) -> PolicySnapshot:
    if (
        not session.is_authenticated
        or not session.user_id
        or "refund.read" not in session.permissions
    ):
        raise PermissionDeniedError("Chưa có quyền xem chính sách.")
    if session.policy_reader is None:
        return PolicySnapshot(
            0,
            session.company_id,
            "",
            "",
            datetime.min.replace(tzinfo=UTC),
            None,
            None,
            None,
            missing_data=("policy_reader",),
        )
    policy = session.policy_reader(line, reason, purchased_at)
    if session.company_id != policy.company_id:
        raise PermissionDeniedError("Sai công ty.")
    return policy
