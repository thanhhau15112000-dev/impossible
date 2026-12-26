"""Model hồ sơ hoàn tiền (refund.case) cho addon refund_agent trên Odoo 19."""

import json
from typing import Any

from odoo import Command, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

from ..services import contracts
from ..services.ticket_flow import Role, check_step

TICKET_STATES: list[tuple[str, str]] = [
    ("draft", "Nháp tiếp nhận"),
    ("verified", "Đã xác minh"),
    ("waiting_return", "Chờ nhận hàng trả"),
    ("inspected", "Đã kiểm hàng"),
    ("waiting_confirm", "Chờ khách xác nhận"),
    ("waiting_approval", "Chờ phê duyệt"),
    ("approved", "Đã phê duyệt"),
    ("paid", "Đã chi hoàn"),
    ("closed", "Đã đóng"),
    ("cancelled", "Đã hủy"),
    ("reopened", "Đã mở lại"),
]

# Vai trò trong ticket_flow ứng với nhóm quyền nào. Quản lý có sẵn quyền duyệt, còn Quản trị
# chỉ cấu hình nên không được duyệt, chi hay hủy sau duyệt (#21).
ROLE_GROUPS: dict[Role, str] = {
    "intake": "refund_agent.group_refund_intake",
    "inspection": "refund_agent.group_refund_inspection",
    "approval": "refund_agent.group_refund_approval",
    "payout": "refund_agent.group_refund_payout",
    "manager": "refund_agent.group_refund_manager",
}

# Đã chi hoặc đã kết thúc thì giữ nguyên căn cứ hoàn tiền. Cần xét lại thì mở lại Ticket (D34).
LOCKED_STATES: frozenset[str] = frozenset({"paid", "closed", "cancelled"})

# Các trường đầu vào ảnh hưởng đến điều kiện hoàn hoặc tính tiền -> đổi sẽ tăng version
CASE_VERSION_TRIGGER_FIELDS: frozenset[str] = frozenset(
    {
        "partner_id",
        "currency_id",
        "refund_method",
        "verification_method",
        "verified_by_id",
        "verified_at",
        "verification_ref",
    }
)


def serialize_event_value(value: Any) -> Any:
    """Chuyển đổi giá trị trường Odoo thành dạng JSON-safe để ghi vào refund.event."""
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if hasattr(value, "ids") and hasattr(value, "display_name"):
        if not value:
            return None
        if len(value) == 1:
            return {"id": value.id, "name": value.display_name}
        return [{"id": rec.id, "name": rec.display_name} for rec in value]
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)


def dump_changes(changes: dict[str, dict[str, Any]]) -> str:
    """Định dạng JSON chuẩn cho cột changes của refund.event."""
    return json.dumps(changes, ensure_ascii=False, sort_keys=True)


class RefundCase(models.Model):
    """Hồ sơ Ticket hoàn tiền: mỗi Ticket gắn đúng một refund.case.line."""

    _name = "refund.case"
    _description = "Hồ sơ trả hàng và hoàn tiền"
    _order = "requested_at desc, id desc"

    _name_company_uniq = models.Constraint(
        "UNIQUE(company_id, name)",
        "Mã Ticket phải duy nhất trong cùng công ty.",
    )
    _version_positive = models.Constraint(
        "CHECK(version >= 1)",
        "Phiên bản dữ liệu Ticket phải lớn hơn hoặc bằng 1.",
    )

    name = fields.Char(
        string="Mã Ticket",
        required=True,
        copy=False,
        readonly=True,
        default="New",
        index=True,
    )
    company_id = fields.Many2one(
        "res.company",
        string="Công ty",
        required=True,
        index=True,
        default=lambda self: self.env.company,
    )
    partner_id = fields.Many2one(
        "res.partner",
        string="Khách hàng",
        index=True,
        help="Để trống khi nháp tiếp nhận chưa xác minh chủ đơn.",
    )
    currency_id = fields.Many2one(
        "res.currency",
        string="Tiền tệ",
        required=True,
        default=lambda self: self.env.company.currency_id,
    )
    created_by_id = fields.Many2one(
        "res.users",
        string="Người tạo",
        required=True,
        readonly=True,
        default=lambda self: self.env.user,
    )
    requested_at = fields.Datetime(
        string="Thời điểm yêu cầu (UTC)",
        required=True,
        readonly=True,
        default=fields.Datetime.now,
        index=True,
    )
    purchase_channel = fields.Selection(
        [("sales", "Online (Sales)"), ("pos", "Tại quầy (POS)")],
        string="Kênh mua",
        compute="_compute_line_summary",
        store=True,
        readonly=True,
    )
    intake_channel = fields.Selection(
        [("portal", "Portal"), ("counter", "Tại quầy")],
        string="Kênh tiếp nhận",
        required=True,
        default="counter",
    )
    refund_method = fields.Selection(
        [
            ("cash", "Tiền mặt"),
            ("bank_transfer", "Chuyển khoản"),
            ("store_credit", "Tín dụng cửa hàng"),
            ("other", "Khác"),
        ],
        string="Phương thức hoàn",
    )
    verification_method = fields.Char(string="Cách xác minh")
    verified_by_id = fields.Many2one("res.users", string="Người xác minh")
    verified_at = fields.Datetime(string="Thời điểm xác minh (UTC)")
    verification_ref = fields.Char(string="Tham chiếu xác minh")
    state = fields.Selection(
        TICKET_STATES,
        string="Trạng thái",
        required=True,
        default="draft",
        readonly=True,
        copy=False,
        index=True,
    )
    version = fields.Integer(
        string="Phiên bản dữ liệu",
        required=True,
        default=1,
        readonly=True,
        copy=False,
    )
    line_ids = fields.One2many(
        "refund.case.line",
        "case_id",
        string="Dòng yêu cầu",
    )
    line_id = fields.Many2one(
        "refund.case.line",
        string="Chi tiết dòng",
        compute="_compute_line_id",
    )
    requested_qty = fields.Integer(
        string="SL yêu cầu",
        compute="_compute_line_summary",
        store=True,
    )
    reason_code = fields.Selection(
        [
            ("damaged", "Hỏng / lỗi"),
            ("wrong_item", "Giao sai"),
            ("not_as_described", "Không đúng mô tả"),
            ("change_of_mind", "Đổi ý"),
            ("other", "Khác"),
        ],
        string="Lý do",
        compute="_compute_line_summary",
        store=True,
    )
    inspection_state = fields.Selection(
        [
            ("not_inspected", "Chưa kiểm"),
            ("inspected", "Đã kiểm"),
            ("fault_not_reproduced", "Chưa phát hiện lỗi"),
        ],
        string="Trạng thái kiểm hàng",
        compute="_compute_line_summary",
        store=True,
    )
    event_ids = fields.One2many(
        "refund.event",
        "case_id",
        string="Lịch sử sự kiện",
        readonly=True,
    )

    @api.depends("line_ids")
    def _compute_line_id(self) -> None:
        for case in self:
            case.line_id = case.line_ids[:1]

    @api.depends(
        "line_ids.sale_line_id",
        "line_ids.pos_line_id",
        "line_ids.requested_qty",
        "line_ids.reason_code",
        "line_ids.inspection_state",
    )
    def _compute_line_summary(self) -> None:
        for case in self:
            line = case.line_ids[:1]
            if line:
                if line.sale_line_id:
                    case.purchase_channel = "sales"
                elif line.pos_line_id:
                    case.purchase_channel = "pos"
                else:
                    case.purchase_channel = False
                case.requested_qty = line.requested_qty
                case.reason_code = line.reason_code
                case.inspection_state = line.inspection_state
            else:
                case.purchase_channel = False
                case.requested_qty = 0
                case.reason_code = False
                case.inspection_state = False

    @api.model
    def _next_case_name(self, company_id: int) -> str:
        """Cấp mã Ticket RF/%(year)s/00001 độc lập theo từng công ty."""
        seq_model = self.env["ir.sequence"].sudo()
        seq = seq_model.search(
            [("code", "=", "refund.case"), ("company_id", "=", company_id)],
            limit=1,
        )
        if not seq:
            seq = seq_model.create(
                {
                    "name": f"Mã Ticket Hoàn Tiền ({company_id})",
                    "code": "refund.case",
                    "prefix": "RF/%(year)s/",
                    "padding": 5,
                    "company_id": company_id,
                    "use_date_range": False,
                }
            )
        return str(seq.next_by_id())

    @api.model_create_multi
    def create(self, vals_list: list[dict[str, Any]]) -> "RefundCase":
        prepared_vals: list[dict[str, Any]] = []
        for raw_vals in vals_list:
            vals = dict(raw_vals)
            if vals.get("state", "draft") != "draft":
                raise UserError("Ticket mới luôn bắt đầu ở trạng thái Nháp tiếp nhận.")
            line_vals = vals.pop("line_vals", None)
            if line_vals is not None:
                if vals.get("line_ids"):
                    raise ValidationError("Chỉ truyền một trong line_vals hoặc line_ids.")
                vals["line_ids"] = [Command.create(line_vals)]

            line_cmds = vals.get("line_ids") or []
            create_cmds = [
                cmd for cmd in line_cmds if isinstance(cmd, (list, tuple)) and cmd[0] == Command.CREATE
            ]
            if len(line_cmds) != 1 or len(create_cmds) != 1:
                raise ValidationError(
                    "Mỗi Ticket phải được tạo kèm đúng một dòng yêu cầu trong cùng giao dịch."
                )

            company_id = vals.get("company_id") or self.env.company.id
            vals.setdefault("company_id", company_id)
            if not vals.get("currency_id"):
                vals["currency_id"] = self.env["res.company"].browse(company_id).currency_id.id
            if not vals.get("name") or vals["name"] == "New":
                vals["name"] = self._next_case_name(company_id)
            vals.setdefault("version", 1)
            vals.setdefault("state", "draft")
            vals.setdefault("created_by_id", self.env.user.id)
            prepared_vals.append(vals)

        records = super().create(prepared_vals)

        for case in records:
            line = case.line_ids[:1]
            case._log_event(
                event_type="created",
                changes={
                    "name": {"old": None, "new": case.name},
                    "state": {"old": None, "new": case.state},
                    "requested_qty": {"old": None, "new": line.requested_qty if line else None},
                },
                reason="",
            )
        return records

    def write(self, vals: dict[str, Any]) -> bool:
        # Cờ trong context có thể gửi từ trình duyệt, nên phải kèm quyền nội bộ (sudo).
        if "state" in vals and not (
            self.env.su and self.env.context.get("refund_allow_state_write")
        ):
            raise UserError("Không được sửa trực tiếp trạng thái Ticket; hãy dùng hàm chuyển trạng thái.")
        if "version" in vals and not (
            self.env.su and self.env.context.get("refund_internal_version_bump")
        ):
            raise UserError("Không được sửa trực tiếp phiên bản dữ liệu Ticket.")

        tracked_keys = CASE_VERSION_TRIGGER_FIELDS.intersection(vals.keys())
        if not tracked_keys:
            return bool(super().write(vals))
        self._check_not_locked()

        before_map: dict[int, dict[str, Any]] = {
            case.id: {key: case[key] for key in tracked_keys} for case in self
        }
        res = bool(super().write(vals))

        for case in self:
            changes: dict[str, dict[str, Any]] = {}
            for key in tracked_keys:
                old_val = serialize_event_value(before_map[case.id][key])
                new_val = serialize_event_value(case[key])
                if old_val != new_val:
                    changes[key] = {"old": old_val, "new": new_val}
            if changes:
                case._bump_version_and_log(
                    event_type="data_updated",
                    changes=changes,
                    reason=str(self.env.context.get("refund_change_reason") or ""),
                )
        return res

    def unlink(self) -> bool:
        if not self.env.is_superuser():
            raise UserError(
                "Không được xóa Ticket hoàn tiền; hãy chuyển sang trạng thái đã hủy kèm lý do."
            )
        return bool(super().unlink())

    def _check_not_locked(self) -> None:
        """Chặn người dùng sửa căn cứ hoàn tiền của Ticket đã chi, đã đóng hoặc đã hủy."""
        if self.env.su:
            return
        for case in self:
            if case.state in LOCKED_STATES:
                label = dict(TICKET_STATES)[case.state]
                raise UserError(f"{case.name} ở trạng thái {label} nên không sửa được dữ liệu.")

    def _bump_version_and_log(
        self,
        event_type: str,
        changes: dict[str, dict[str, Any]],
        reason: str = "",
        rule_code: str = "",
    ) -> None:
        """Tăng version +1 và ghi refund.event trong cùng giao dịch (dùng sudo nội bộ cho version/event)."""
        self.ensure_one()
        self.flush_recordset(["version"])
        self.env.cr.execute(
            "SELECT version FROM refund_case WHERE id = %s FOR UPDATE",
            (self.id,),
        )
        row = self.env.cr.fetchone()
        next_version = (row[0] if row else self.version) + 1
        self.invalidate_recordset(["version"])
        self.sudo().with_context(refund_internal_version_bump=True).write(
            {"version": next_version}
        )
        self._log_event(
            event_type=event_type,
            changes=changes,
            reason=reason,
            rule_code=rule_code,
            version=next_version,
        )

    def _log_event(
        self,
        event_type: str,
        changes: dict[str, dict[str, Any]] | None = None,
        reason: str = "",
        rule_code: str = "",
        version: int | None = None,
    ) -> models.BaseModel:
        """Ghi thêm một sự kiện bất biến vào refund.event mà không tăng version."""
        self.ensure_one()
        return self.env["refund.event"].sudo().create(
            {
                "case_id": self.id,
                "version": self.version if version is None else version,
                "event_type": event_type,
                "actor_id": self.env.user.id,
                "rule_code": rule_code or False,
                "occurred_at": fields.Datetime.now(),
                "changes": dump_changes(changes or {}),
                "reason": reason or False,
            }
        )

    def record_evidence_change(
        self,
        changes: dict[str, dict[str, Any]],
        reason: str = "",
    ) -> None:
        """Điểm nối cho T08 khi cập nhật bằng chứng media: tăng version + ghi event."""
        self.ensure_one()
        self._bump_version_and_log(
            event_type="evidence_updated",
            changes=changes,
            reason=reason,
        )

    def _transition_state(
        self,
        expected_state: str,
        new_state: str,
        event_type: str = "state_changed",
        reason: str = "",
        rule_code: str = "",
    ) -> None:
        """Cách duy nhất để đổi trạng thái Ticket (T04).

        Khóa Ticket, đọc lại trạng thái, kiểm bước theo Q01, kiểm quyền và dữ liệu,
        rồi mới ghi trạng thái cùng lịch sử. Có lỗi thì không ghi gì.
        """
        self.ensure_one()
        self.check_access("read")
        labels = dict(TICKET_STATES)
        if new_state not in labels:
            raise ValidationError(f"Trạng thái Ticket không hợp lệ: {new_state}.")
        self.flush_recordset(["state"])
        self.env.cr.execute(
            "SELECT state FROM refund_case WHERE id = %s FOR UPDATE",
            (self.id,),
        )
        row = self.env.cr.fetchone()
        current_state = row[0] if row else None
        if current_state != expected_state:
            raise UserError(
                f"Trạng thái Ticket {self.name} đã thay đổi "
                f"(hiện tại: {labels.get(current_state, current_state)}, "
                f"kỳ vọng: {labels.get(expected_state, expected_state)})."
            )
        # Người khác có thể vừa sửa Ticket trong lúc chờ khóa.
        self.invalidate_recordset()
        self.line_ids.invalidate_recordset()

        prefix = f"{self.name}, {labels[expected_state]} → {labels[new_state]}: "
        try:
            step = check_step(
                expected_state,
                new_state,
                self._current_roles(),
                reason or "",
                was_approved=bool(self.sudo()._events_entering("approved")),
            )
        except contracts.PermissionDeniedError as error:
            raise AccessError(f"{prefix}{error}") from error
        except contracts.ValidationError as error:
            raise UserError(f"{prefix}{error}") from error
        if problem := self.sudo()._transition_problem(expected_state, new_state):
            raise UserError(f"{prefix}{problem}")

        # Nhóm Kiểm định, Phê duyệt, Xác nhận chi chỉ có quyền đọc Ticket, nên ghi bằng
        # quyền nội bộ sau khi đã kiểm đủ. Lịch sử vẫn ghi đúng người thao tác.
        self.sudo().with_context(refund_allow_state_write=True).write({"state": new_state})
        self.invalidate_recordset(["state"])
        log = self._bump_version_and_log if step.bumps_version else self._log_event
        log(
            event_type=event_type,
            changes={"state": {"old": current_state, "new": new_state}},
            reason=reason,
            rule_code=rule_code,
        )
        # Lịch sử đã đọc ở trên, đọc lại để dòng mới nhất đứng đầu.
        self.invalidate_recordset(["event_ids"])

    def _current_roles(self) -> set[Role] | None:
        """Vai trò của người đang thao tác. ``None`` khi hệ thống tự chạy."""
        if self.env.su:
            return None
        return {role for role, group in ROLE_GROUPS.items() if self.env.user.has_group(group)}

    def _transition_problem(self, current_state: str, new_state: str) -> str:
        """Trả lý do dữ liệu chưa đủ để chuyển, đủ rồi thì trả chuỗi rỗng.

        T05, Q07, T07 và T09 kế thừa hàm này để thêm điều kiện của mình, ví dụ còn
        số lượng để giữ, khách đã xác nhận, hoặc chứng từ chi đã thành công.
        """
        self.ensure_one()
        line = self.line_id
        if not line:
            return "Ticket chưa gắn với dòng nào của đơn gốc."
        if new_state in ("verified", "waiting_return") and not (
            (self.verification_method or "").strip() and self.verified_by_id and self.verified_at
        ):
            return "Cần ghi cách xác minh, người xác minh và thời điểm xác minh."
        if new_state == "inspected":
            if line.inspection_state == "not_inspected" or not (line.condition_code or "").strip():
                return "Kho chưa ghi kết quả và tình trạng kiểm hàng."
            # Thực nhận 0 vẫn hợp lệ, ví dụ kiện rỗng. Chưa kiểm thì đã chặn ở trên.
            if not 0 <= line.eligible_qty <= line.received_qty:
                return "Số lượng đủ điều kiện phải từ 0 đến số lượng thực nhận."
            if line.eligible_qty > line.requested_qty:
                return "Số lượng đủ điều kiện vượt số lượng khách yêu cầu."
        if new_state in ("waiting_confirm", "waiting_approval", "approved", "paid"):
            # D11c, D18: phải kiểm hàng xong và có kết luận mới tính tiền. Kho có thể kiểm
            # lại giữa chừng nên bước nào sau đó cũng xét lại.
            if line.inspection_state == "fault_not_reproduced":
                return "Kho chưa phát hiện lỗi, cần thêm bằng chứng hoặc kiểm tra lại."
            if line.inspection_state != "inspected":
                return "Chưa kiểm hàng xong nên chưa đề xuất hoàn tiền được."
            if not (line.condition_code or "").strip():
                return "Kho chưa ghi tình trạng thực tế sau khi kiểm hàng."
            if line.eligible_qty <= 0:
                return "Không có sản phẩm nào đủ điều kiện hoàn."
            if line.eligible_qty > min(line.received_qty, line.requested_qty):
                return "Số lượng đủ điều kiện vượt số lượng thực nhận hoặc khách yêu cầu."
        if new_state == "waiting_confirm" and self._was_paid():
            return "Ticket đã chi hoàn. Phần chênh lệch phải lập yêu cầu điều chỉnh riêng."
        if new_state == "waiting_approval" and self.version != self._version_entering("waiting_confirm"):
            # D26: khách chỉ xác nhận được phương án lập từ dữ liệu hiện tại.
            return "Dữ liệu đã thay đổi sau khi lập phương án, cần tính lại trước khi khách xác nhận."
        if new_state in ("approved", "paid"):
            # D26, P0-11: chỉ duyệt và chi đúng phương án khách đã đồng ý.
            if self.version != self._version_entering("waiting_approval"):
                return "Dữ liệu đã thay đổi sau khi khách xác nhận, cần tính lại và xin xác nhận lại."
        if problem := self._cancel_hold_problem(new_state):
            return problem
        if new_state in ("closed", "cancelled") and self._is_holding_goods():
            return "Cửa hàng còn giữ hàng của khách, cần trả lại hàng trước."
        return ""

    def _cancel_hold_problem(self, new_state: str) -> str:
        """K05, K11: khách xin hủy thì chặn duyệt và chi, rút hủy thì chỉ duyệt bản mới.

        Các trường giữ chi do Q07 thêm, chưa có thì bỏ qua.
        """
        hold = self.cancel_hold if "cancel_hold" in self._fields else "none"
        if hold == "none" or new_state not in ("approved", "paid"):
            return ""
        if hold == "requested":
            return "Khách đang xin hủy, chưa được duyệt hoặc chi."
        if new_state == "paid":
            return "Khách đã rút yêu cầu hủy, cần Quản lý gỡ giữ trước khi chi."
        if self.version <= self.cancel_version:
            return "Cần lập lại phương án và xin khách xác nhận sau khi rút yêu cầu hủy."
        return ""

    def _is_holding_goods(self) -> bool:
        """D33: đã nhận hàng mà chưa chi hoàn thì hàng vẫn là của khách.

        Chưa có chỗ ghi việc trả lại hàng. ITCP-209 bổ sung thì sửa ở đây.
        """
        self.ensure_one()
        return self.line_id.received_qty > 0 and not self._was_paid()

    def _was_paid(self) -> bool:
        """Ticket đã từng chi hoàn, kể cả khi sau đó đã đóng hoặc mở lại."""
        self.ensure_one()
        return self.state == "paid" or bool(self._events_entering("paid"))

    def _version_entering(self, state: str) -> int:
        """Phiên bản dữ liệu ở lần gần nhất vào trạng thái này, chưa từng vào thì trả 0."""
        return self._events_entering(state)[:1].version

    def _events_entering(self, state: str) -> models.BaseModel:
        """Các dòng lịch sử chuyển vào một trạng thái, mới nhất trước."""
        self.ensure_one()
        return self.event_ids.sorted("id", reverse=True).filtered(
            lambda event: json.loads(event.changes or "{}").get("state", {}).get("new") == state
        )
