"""Việc cần làm của Odoo: Ticket sang vai nào thì người vai đó thấy ở biểu tượng hoạt động."""

from odoo import api, models

ACTIVITY = "refund_agent.mail_activity_role_turn"
ROLE_NAMES = {"intake": "Tiếp nhận", "inspection": "Kho", "manager": "Quản lý", "payout": "Kế toán"}


class RefundRoleActivity(models.Model):
    _name = "refund.case"
    _inherit = ["refund.case", "mail.thread", "mail.activity.mixin"]

    @api.model_create_multi
    def create(self, vals_list):
        # Không tự thêm người tạo (có thể là khách portal) làm người theo dõi.
        quiet = self.with_context(mail_create_nosubscribe=True, mail_create_nolog=True)
        return super(RefundRoleActivity, quiet).create(vals_list)

    def _compute_field_value(self, field):
        # Vai đang giữ việc là trường tính, đổi không đi qua write() nên bắt ở đây.
        super()._compute_field_value(field)
        if field.compute == "_compute_task_routing":
            self.filtered(lambda case: isinstance(case.id, int))._sync_role_activities()

    def write(self, vals):
        result = super().write(vals)
        # Lượt còn đổi theo ô khác (cách trả lại hàng, người xác nhận...) nên xét lại sau mỗi lần ghi.
        self.filtered(lambda case: isinstance(case.id, int))._sync_role_activities()
        return result

    def _role_activity_users(self) -> dict:
        """Người cần làm ngay và tên vai của họ: {res.users: "Kho"}."""
        self.ensure_one()
        if self.state in ("closed", "cancelled") or not self.line_ids:
            return {}
        # Cùng hàm với dòng "Đến lượt bạn / Đang chờ" trên màn hình Ticket, để hai chỗ không lệch nhau.
        role = self._turn_role() or {"reopened": "manager", "paid": "intake"}.get(self.state)
        if role not in ROLE_NAMES:
            return {}
        users = self.env.ref(f"refund_agent.group_refund_{role}").all_user_ids.filtered(
            lambda user: user.active and not user.share and self.company_id in user.company_ids)
        if role == "payout":
            users -= self.refund_approver_id
        users = users.filtered(lambda user: self.with_user(user)._turn_mine(role))
        return {user: ROLE_NAMES[role] for user in users}

    def _sync_role_activities(self) -> None:
        """Giữ đúng một việc cho mỗi người đang đến lượt, gỡ việc của người đã xong lượt."""
        kind = self.env.ref(ACTIVITY, raise_if_not_found=False)
        if not kind or not self:
            return
        # Tạo việc có thể kéo theo tính lại trường rồi gọi lại chính hàm này, nên chặn lồng nhau.
        busy = self.env.cr.cache.setdefault("refund_role_activity", set())
        # Hệ thống tự giao việc: người vừa bấm có thể không có quyền ghi Ticket, và không gửi email.
        for case in self.sudo().with_context(mail_activity_quick_update=True):
            if case.id in busy:
                continue
            busy.add(case.id)
            try:
                states = dict(case._fields["state"]._description_selection(case.env))
                wanted = {(user.id, f"{role}: {states.get(case.state, case.state)}")
                          for user, role in case._role_activity_users().items()}
                keep = set()
                stale = case.activity_ids.browse()
                for act in case.activity_ids.filtered(lambda act: act.activity_type_id == kind):
                    key = (act.user_id.id, act.summary)
                    if key in wanted and key not in keep:
                        keep.add(key)
                    else:
                        stale |= act
                stale.unlink()
                for user_id, summary in sorted(wanted - keep):
                    case.activity_schedule(ACTIVITY, user_id=user_id, summary=summary)
            finally:
                busy.discard(case.id)
