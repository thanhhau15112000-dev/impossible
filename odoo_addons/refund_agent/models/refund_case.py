"""Model hồ sơ hoàn tiền (refund.case) cho addon refund_agent trên Odoo 19."""

import json
from dataclasses import replace
from typing import Any, Callable

from odoo import Command, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

from ..services import contracts
from ..services.settlement import SettlementState
from ..services.ticket_flow import Role, check_step


_STATE_TRANSITION = object()
_CASE_CORRECTION = object()

DECISION_FIELDS = frozenset(
    {"return_picking_id", "credit_id", "payment_id", "pos_refund_id", "return_method",
     "shipping_mode", "shipping_client", "tracking_code", "shipping_status",
     "current_assessment_id", "approved_assessment_id", "cancel_hold", "cancel_version",
     "previously_approved", "refund_approver_id",
     "serial_report_read", "serial_report_note", "serial_report_photo"}
)

TICKET_STATES: list[tuple[str, str]] = [
    ("draft", "Nháp tiếp nhận"),
    ("verified", "Đã xác minh"),
    ("waiting_return", "Chờ nhận hàng trả"),
    ("received", "Đã nhận hàng"),
    ("inspected", "Đã kiểm hàng"),
    ("waiting_confirm", "Chờ khách xác nhận"),
    ("waiting_approval", "Chờ phê duyệt"),
    ("approved", "Chờ hoàn tiền"),
    ("paid", "Đã hoàn tiền"),
    ("closed", "Đã đóng"),
    ("cancelled", "Đã hủy"),
    ("reopened", "Đã mở lại"),
]

# Vai trò trong ticket_flow ứng với nhóm quyền nào. Quản lý có sẵn quyền duyệt, còn Quản trị
# chỉ cấu hình nên không được duyệt, chi hay hủy sau duyệt (#21).
ROLE_GROUPS: dict[Role, str] = {
    "intake": "refund_agent.group_refund_intake",
    "inspection": "refund_agent.group_refund_inspection",
    "payout": "refund_agent.group_refund_payout",
    "manager": "refund_agent.group_refund_manager",
}

# Đã chi hoặc đã kết thúc thì giữ nguyên căn cứ hoàn tiền. Cần xét lại thì mở lại Ticket (D34).
LOCKED_STATES: frozenset[str] = frozenset({"paid", "closed", "cancelled"})

# Từ lúc đề xuất tiền tới lúc chi, bước nào cũng xét lại kết quả kiểm hàng.
PROPOSAL_STATES: frozenset[str] = frozenset(
    {"waiting_confirm", "waiting_approval", "approved", "paid"}
)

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
        "extra_refund",
        "extra_refund_reason",
    }
)


def serialize_event_value(value: Any) -> Any:
    """Chuyển đổi giá trị trường Odoo thành dạng JSON-safe để ghi vào refund.event."""
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, models.BaseModel):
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
        string="Ngày yêu cầu",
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
        help='Cách cửa hàng trả tiền lại cho khách.')
    verification_method = fields.Char(string="Cách xác minh")
    verified_by_id = fields.Many2one("res.users", string="Người xác minh")
    verified_at = fields.Datetime(string="Thời điểm xác minh")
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
    extra_refund = fields.Integer(string="Bồi thường thêm (VND)", copy=False,
        help='Khoản cửa hàng trả thêm ngoài tiền hàng. Chỉ nhập được khi Ticket đang ở trạng thái Đã kiểm hàng.')
    extra_refund_reason = fields.Text(string="Lý do bồi thường", copy=False,
        help='Bắt buộc khi có bồi thường thêm. Quản lý đọc lý do này.')
    assessment_amount = fields.Char(related="current_assessment_id.amount_display", compute_sudo=False,
        help='Số tiền của lần tính gần nhất. Đây chưa phải số đã chi.')
    assessment_route = fields.Selection(related="current_assessment_id.route", compute_sudo=False,
        help='Kết quả xét theo chính sách: hoàn tiền, đổi hàng, từ chối, hoặc không phải hoàn vì đơn chưa thu tiền.')
    assessment_details = fields.Text(related="current_assessment_id.explanation", compute_sudo=False)

    @api.constrains("extra_refund", "extra_refund_reason")
    def _check_compensation(self) -> None:
        for case in self:
            if case.extra_refund < 0:
                raise ValidationError("Tiền bồi thường không được âm.")
            if case.extra_refund and not (case.extra_refund_reason or "").strip():
                raise ValidationError("Cần nhập lý do bồi thường.")

    current_assessment_id = fields.Many2one(
        "refund.assessment", string="Đánh giá hiện tại", readonly=True, copy=False,
        ondelete="restrict", check_company=True,
        help='Bản tính tiền đang dùng. Thông tin thay đổi thì phải tính lại và có bản mới.')
    approved_assessment_id = fields.Many2one(
        "refund.assessment", string="Đánh giá đã duyệt", readonly=True, copy=False,
        ondelete="restrict", check_company=True,
        help='Bản tính tiền người duyệt đã chốt. Chỉ được chi theo bản này.')
    previously_approved = fields.Boolean(string="Đã từng duyệt", readonly=True, copy=False,
        help='Ticket từng được duyệt rồi bị đưa về để tính lại.')
    refund_approver_id = fields.Many2one(
        "res.users", string="Người duyệt hiện tại", readonly=True, copy=False,
        help='Người đã duyệt phương án đang chờ chi.')
    cancel_hold = fields.Selection(
        [("none", "Không chặn"), ("requested", "Chờ xét hủy"),
         ("withdrawn_hold", "Chờ quản lý gỡ giữ")],
        string="Tạm dừng chi", required=True, default="none", readonly=True, copy=False,
        help='Khách xin hủy sau khi đã duyệt thì việc chi bị tạm giữ cho đến khi quản lý quyết định.')
    cancel_version = fields.Integer(string="Phiên bản khi xin hủy", readonly=True, copy=False,
        help='Phiên bản Ticket tại lúc khách xin hủy, dùng để đối chiếu.')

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
        string="Số lượng khách muốn trả",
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
    # Thông tin đơn gốc để xem, lọc và gom nhóm (T01). Đọc bằng quyền nội bộ vì nhóm
    # Quản lý, Xác nhận chi, Báo cáo không có quyền mở đơn bán.
    order_name = fields.Char(
        string="Mã đơn", compute="_compute_order_info", store=True, index=True
    )
    product_ids = fields.Many2many(
        "product.product", string="Sản phẩm", compute="_compute_order_info", store=True
    )
    purchased_at = fields.Datetime(
        string="Ngày mua", compute="_compute_purchased_at", compute_sudo=True
    )
    customer_display = fields.Char(string="Khách", compute="_compute_customer_display")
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
                case.requested_qty = sum(case.line_ids.mapped("requested_qty"))
                case.reason_code = line.reason_code if len(set(case.line_ids.mapped("reason_code"))) == 1 else False
                # Còn dòng chưa kiểm thì Ticket chưa kiểm; D11c (fault_not_reproduced) là một kết luận kiểm.
                unchecked = "not_inspected" in case.line_ids.mapped("inspection_state")
                case.inspection_state = "not_inspected" if unchecked else line.inspection_state
            else:
                case.purchase_channel = False
                case.requested_qty = 0
                case.reason_code = False
                case.inspection_state = False

    @api.depends(
        "line_ids.sale_line_id.order_id.name",
        "line_ids.sale_line_id.product_id",
        "line_ids.pos_line_id.order_id.name",
        "line_ids.pos_line_id.product_id",
    )
    def _compute_order_info(self) -> None:
        for case in self:
            # Các dòng của một Ticket luôn cùng một đơn (D04).
            source = case.line_ids.sale_line_id or case.line_ids.pos_line_id
            case.order_name = source.order_id.name
            case.product_ids = source.product_id

    @api.depends("line_ids.sale_line_id", "line_ids.pos_line_id")
    def _compute_purchased_at(self) -> None:
        for case in self:
            source = case.line_ids[:1].sale_line_id or case.line_ids[:1].pos_line_id
            case.purchased_at = source.order_id.date_order

    @api.depends("partner_id.name", "verified_at", "verification_method", "verified_by_id")
    def _compute_customer_display(self) -> None:
        """D05: chưa xác minh chủ đơn thì không lấy tên khách từ đơn gốc ra xem."""
        for case in self:
            # Đã xác minh bằng hóa đơn nhưng đơn không lưu khách thì là khách lẻ.
            verified = case._has_customer_verification()
            case.customer_display = (case.partner_id.name or "Khách lẻ") if verified else "Chưa xác minh"

    def _has_customer_verification(self) -> bool:
        self.ensure_one()
        return bool(self.verified_at and self.verified_by_id and (self.verification_method or "").strip())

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
            if not self.env.su and any(
                key in raw_vals or f"default_{key}" in self.env.context for key in DECISION_FIELDS
            ):
                raise AccessError("Không được tự đặt kết quả đánh giá hoặc giữ chi.")
            if any(raw_vals.get(k) or self.env.context.get(f"default_{k}")
                   for k in ("extra_refund", "extra_refund_reason")):
                raise ValidationError("Chỉ nhập bồi thường sau khi kiểm hàng.")
            vals = dict(raw_vals)
            if vals.get("state", self.env.context.get("default_state", "draft")) != "draft":
                raise UserError("Ticket mới phải ở trạng thái nháp.")
            line_vals = vals.pop("line_vals", None)
            if line_vals is not None:
                if vals.get("line_ids"):
                    raise ValidationError("Chỉ truyền một trong line_vals hoặc line_ids.")
                vals["line_ids"] = [Command.create(line_vals)]

            line_cmds = vals.get("line_ids") or []
            create_cmds = [
                cmd for cmd in line_cmds if isinstance(cmd, (list, tuple)) and cmd[0] == Command.CREATE
            ]
            if not create_cmds or len(create_cmds) != len(line_cmds):
                raise ValidationError(
                    "Mỗi Ticket phải được tạo kèm ít nhất một dòng yêu cầu trong cùng giao dịch."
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
                    "requested_qty": {"old": None, "new": case.requested_qty},
                },
                reason="",
            )
        return records

    def write(self, vals: dict[str, Any]) -> bool:
        if "state" in vals and self.env.context.get("refund_allow_state_write") is not _STATE_TRANSITION:
            raise UserError("Không được sửa trực tiếp trạng thái Ticket; hãy dùng hàm chuyển trạng thái.")
        if "version" in vals and not (
            self.env.su and self.env.context.get("refund_internal_version_bump")
        ):
            raise UserError("Không được sửa trực tiếp phiên bản dữ liệu Ticket.")
        if {"extra_refund", "extra_refund_reason"}.intersection(vals):
            if not self.env.user.has_group("refund_agent.group_refund_intake"):
                raise AccessError("Chỉ nhân viên tiếp nhận được nhập bồi thường.")
            self.check_access("write")
            for case in self.sorted("id"):
                case._lock_decision()
                if vals.get("extra_refund") and len(case.line_ids) != 1:
                    raise UserError("Chỉ nhập bồi thường cho Ticket một dòng để tránh cộng trùng.")
                if case.cancel_hold == "requested" or case.approved_assessment_id:
                    raise UserError("Không chỉnh bồi thường khi đang xét hủy hoặc đã duyệt.")
            allowed_comp_states = (
                ("inspected", "waiting_confirm", "waiting_approval")
                if self.env.context.get("refund_case_correction") is _CASE_CORRECTION
                else ("inspected",)
            )
            if any(case.state not in allowed_comp_states for case in self):
                raise UserError("Chỉ sửa bồi thường khi Ticket ở bước đã kiểm hàng.")
        if not self.env.su and DECISION_FIELDS.intersection(vals):
            raise AccessError("Không được sửa trực tiếp kết quả đánh giá hoặc giữ chi.")

        # Xác minh chỉ áp dụng cho khách đã đối chiếu. Không chuyển sang khách khác.
        if "partner_id" in vals and not {"verified_at", "verified_by_id", "verification_method"} <= vals.keys():
            changed = self.filtered(lambda case: case.partner_id.id != vals["partner_id"])
            if changed and changed != self:
                return changed.write(vals) and (self - changed).write(vals)
            if changed:
                vals = dict(vals, verified_at=False, verified_by_id=False,
                            verification_method=False, verification_ref=False)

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
            {"version": next_version, "approved_assessment_id": False,
             "current_assessment_id": False, "refund_approver_id": False,
             "previously_approved": self.previously_approved or bool(self.approved_assessment_id)}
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

    def action_calculate_refund(self) -> dict[str, Any]:
        """Các giao diện cũ cũng đi qua luồng kiểm quyền và tính mọi dòng."""
        self.ensure_one()
        self.check_access("write")
        if self._next_step() != "calculate":
            raise UserError("Ticket chưa ở bước tính tiền hoàn.")
        return self.action_flow()

    def action_assessment_history(self) -> dict[str, Any]:
        self.ensure_one()
        self.check_access("read")
        self.env["refund.assessment"].check_access("read")
        action = self.env["ir.actions.actions"]._for_xml_id("refund_agent.assessment_action")
        action["domain"] = [("company_id", "=", self.company_id.id), ("case_id", "=", self.id)]
        return action

    def _lock_decision(self) -> None:
        """K07: caller takes payout/transaction locks only after this lock."""
        self.ensure_one()
        self.check_access("read")
        self.flush_recordset()
        self.env.cr.execute("SELECT id FROM refund_case WHERE id = %s FOR UPDATE", [self.id])
        if not self.env.cr.fetchone():
            raise UserError("Không tìm thấy hồ sơ.")
        self.invalidate_recordset()
        if self.company_id != self.env.company:
            raise AccessError("Sai công ty của hồ sơ.")

    def _check_payout_assessment(self, assessment_id: int, total: int) -> None:
        """T09 calls this under the Ticket lock before writing any payout."""
        self._lock_decision()
        row = self.approved_assessment_id
        if (
            self.state != "approved" or self.cancel_hold != "none"
            or not row or row != self.current_assessment_id or row.id != assessment_id
            or row.case_version != self.version or not self.refund_approver_id
            or type(total) is not int or total <= 0
            or row.sudo().evidence["settlement"]["total"] != total
        ):
            raise UserError("Chưa được chi hoặc phương án đã thay đổi.")

    def _apply_cancel_decision(
        self, action: str, *, reason: str, read_state: Callable, expected_version: int,
        owner_verified: bool = False, confirmed_assessment_id: int | None = None,
    ) -> str:
        """Private T04/T09 bridge. read_state reads locked payout and warehouse facts."""
        self._lock_decision()
        if self.version != expected_version or self.state in ("closed", "paid", "cancelled"):
            raise UserError("Hồ sơ đã thay đổi hoặc kết thúc.")
        if not reason.strip():
            raise UserError("Cần ghi lý do.")
        manager = self.env.user.has_group("refund_agent.group_refund_manager")
        approved = self.approved_assessment_id
        state: SettlementState = replace(
            read_state(self),
            cancel_hold=self.cancel_hold,
            cancel_version=self.cancel_version or None,
            previously_approved=self.previously_approved or self.state == "approved" or bool(approved),
            approved_version=approved.case_version if approved else None,
            approver_id=self.refund_approver_id.id or None,
        )
        if action == "request":
            after, decision = state.request_cancel(
                owner_verified=owner_verified, reason=reason, version=self.version,
            )
            if after == state:
                return decision
        elif action == "withdraw":
            after = state.reassess_cancel(authorized=owner_verified or manager, reason=reason)
            decision = "withdrawn_hold"
        elif action == "release":
            if not manager:
                raise AccessError("Chỉ quản lý được gỡ giữ.")
            if not approved or approved != self.current_assessment_id or approved.id != confirmed_assessment_id:
                raise UserError("Cần khách xác nhận và duyệt đúng bản mới.")
            after = state.release_hold(
                manager_authorized=manager, new_version=self.version, customer_confirmed=self.version,
            )
            decision = "released"
        elif action == "reconcile" and state.adjustment_required and state.payout == "succeeded":
            if self.cancel_hold != "requested":
                return "linked_adjustment"
            after, decision = state, "linked_adjustment"
        else:
            raise UserError("Thao tác hoặc kết quả đối soát không hợp lệ.")

        values = {
            "cancel_hold": after.cancel_hold,
            "cancel_version": after.cancel_version or 0,
            "previously_approved": self.previously_approved or after.previously_approved,
        }
        changes = {k: {"old": self[k], "new": v} for k, v in values.items()}
        changes["assessment"] = {"old": approved.id, "new": False if action == "withdraw" else approved.id}
        self.sudo().write(values)
        if action == "withdraw":
            self._bump_version_and_log("cancel_withdraw", changes, reason, "K11")
        else:
            self._log_event("cancel_" + action, changes, reason, "K11" if action == "release" else "K07")
        return decision

    def _transition_state(
        self,
        expected_state: str,
        new_state: str,
        event_type: str = "state_changed",
        reason: str = "",
        rule_code: str = "",
        *,
        settlement: SettlementState | None = None,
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
        roles = self._current_roles()
        if expected_state == "waiting_return" and self.late_handover:
            if new_state != "cancelled":
                raise UserError("Khách gửi hàng trễ. Cần Quản lý gia hạn trước khi tiếp tục.")
            if roles is not None and "manager" not in roles:
                raise AccessError("Chỉ Quản lý được hủy khi khách gửi hàng trễ.")
        try:
            step = check_step(
                expected_state,
                new_state,
                roles,
                reason or "",
                late_handover=expected_state == "waiting_return" and self.late_handover,
                was_approved=bool(self.sudo()._events_entering("approved")),
            )
        except contracts.PermissionDeniedError as error:
            raise AccessError(f"{prefix}{error}") from error
        except contracts.ValidationError as error:
            raise UserError(f"{prefix}{error}") from error
        if problem := self.sudo()._transition_problem(expected_state, new_state, settlement):
            raise UserError(f"{prefix}{problem}")
        self._check_settlement(expected_state, new_state, settlement)
        if new_state in ("cancelled", "verified") and expected_state == "waiting_return":
            self._cancel_return_picking()

        # Nhóm Kiểm định, Quản lý, Xác nhận chi chỉ có quyền đọc Ticket, nên ghi bằng
        # quyền nội bộ sau khi đã kiểm đủ. Lịch sử vẫn ghi đúng người thao tác.
        self.sudo().with_context(refund_allow_state_write=_STATE_TRANSITION).write({"state": new_state})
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

    def _check_settlement(
        self, current_state: str, new_state: str, settlement: SettlementState | None
    ) -> None:
        """Đối chiếu tiền, hàng và vận đơn trước khi ghi đã chi, hủy hoặc đóng (H05, Q09)."""
        if new_state == "paid":
            if (current_state != "approved" or not settlement or settlement.payout != "succeeded"
                    or self.cancel_hold != "none" or settlement.cancel_hold != "none"):
                raise UserError("Chỉ ghi đã chi sau khi xác nhận giao dịch thành công.")
        if new_state in ("cancelled", "closed"):
            if (self.return_method == "ghn" and self.shipping_status not in ("cancelled", "delivered")):
                raise UserError("Cần xử lý xong vận đơn trước khi kết thúc Ticket.")
            if current_state in ("cancelled", "closed"):
                raise UserError("Ticket đã kết thúc.")
            if new_state == "cancelled" and self.env["refund.order.source"]._ticket_paid(self):
                raise UserError("Không hủy Ticket đã chi hoàn.")
            if self.cancel_hold != "none" and (not settlement or settlement.cancel_hold != self.cancel_hold):
                raise UserError("Cần đối chiếu yêu cầu hủy trước khi kết thúc.")
            if (any(self.line_ids.mapped("received_qty")) or current_state in (
                "inspected", "waiting_confirm", "waiting_approval", "approved", "paid", "reopened"
            )) and not settlement:
                raise UserError("Cần xác nhận nghĩa vụ hàng và tiền trước khi kết thúc.")
            if settlement:
                if (settlement.payout in ("pending", "reconciling")
                        or not settlement.goods_clear or settlement.dispute):
                    raise UserError("Chưa thể giải phóng hàng khi còn nghĩa vụ hoặc chờ đối soát.")
                if settlement.payout == "succeeded" and not self._was_paid():
                    raise UserError("Cần ghi nhận giao dịch thành công trước khi đóng Ticket.")
                if new_state == "cancelled" and settlement.payout == "succeeded":
                    raise UserError("Không hủy Ticket đã chi hoàn.")
                if (any(self.line_ids.mapped("received_qty")) and not settlement.handoff_confirmed
                        and settlement.payout != "succeeded"):
                    raise UserError("Cần xác nhận bàn giao hàng.")
                if new_state == "cancelled" and (
                    current_state == "approved" or settlement.previously_approved
                    or settlement.approved_version is not None
                ):
                    decision = settlement.finish_cancel(
                        authorized=True,
                        manager_authorized=self.env.user.has_group(ROLE_GROUPS["manager"]),
                    )
                    if decision != "cancel" or not self.env.user.has_group(ROLE_GROUPS["manager"]):
                        raise UserError("Chỉ Quản lý nghiệp vụ được hủy sau phê duyệt.")
                if new_state == "closed" and not settlement.can_close():
                    raise UserError("Chưa đủ điều kiện đóng Ticket.")

    def _cancel_return_picking(self) -> None:
        """Bỏ phiếu nhập trả chưa nhận khi hủy hoặc chọn lại cách trả hàng."""
        picking = self.return_picking_id
        if picking and picking.state == "done":
            raise UserError("Kho đã nhận hàng. Cần xử lý bàn giao trước.")
        if picking:
            picking.sudo().action_cancel()
            self.sudo().write({"return_picking_id": False})

    def _current_roles(self) -> set[Role] | None:
        """Vai trò của người đang thao tác. ``None`` khi hệ thống tự chạy."""
        if self.env.su:
            return None
        return {role for role, group in ROLE_GROUPS.items() if self.env.user.has_group(group)}

    def _transition_problem(
        self, current_state: str, new_state: str, settlement: SettlementState | None = None
    ) -> str:
        """Trả lý do dữ liệu chưa đủ để chuyển, đủ rồi thì trả chuỗi rỗng.

        T05, Q07, T07 và T09 kế thừa hàm này để thêm điều kiện của mình, ví dụ còn
        số lượng để giữ, khách đã xác nhận, hoặc chứng từ chi đã thành công.
        """
        self.ensure_one()
        if not self.line_ids:
            return "Ticket chưa gắn với dòng nào của đơn gốc."
        if new_state in ("verified", "waiting_return") and not (
            (self.verification_method or "").strip() and self.verified_by_id and self.verified_at
        ):
            return "Cần ghi cách xác minh, người xác minh và thời điểm xác minh."
        # Một Ticket có nhiều dòng hàng (D04), dòng nào chưa đủ cũng phải dừng.
        for line in self.line_ids:
            if problem := self._line_problem(line, new_state):
                return problem
        if new_state in PROPOSAL_STATES and sum(self.line_ids.mapped("eligible_qty")) <= 0:
            return "Không có sản phẩm nào đủ điều kiện hoàn."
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
        # Người gọi đã xác nhận bàn giao hàng thì không còn giữ hàng của khách.
        handed_over = settlement is not None and settlement.handoff_confirmed
        if new_state in ("closed", "cancelled") and self._is_holding_goods() and not handed_over:
            return "Cửa hàng còn giữ hàng của khách, cần trả lại hàng trước."
        return ""

    def _line_problem(self, line: Any, new_state: str) -> str:
        """Điều kiện kiểm hàng của từng dòng, dòng đủ thì trả chuỗi rỗng."""
        if new_state == "inspected":
            if line.inspection_state == "not_inspected" or not (line.condition_code or "").strip():
                return "Kho chưa ghi kết quả và tình trạng kiểm hàng."
            # Thực nhận 0 vẫn hợp lệ, ví dụ kiện rỗng. Chưa kiểm thì đã chặn ở trên.
            if not 0 <= line.eligible_qty <= line.received_qty:
                return "Số lượng đủ điều kiện phải từ 0 đến số lượng thực nhận."
            if line.eligible_qty > line.requested_qty:
                return "Số lượng đủ điều kiện vượt số lượng khách yêu cầu."
        if new_state in PROPOSAL_STATES:
            # D11c, D18: phải kiểm hàng xong và có kết luận mới tính tiền. Kho có thể kiểm
            # lại giữa chừng nên bước nào sau đó cũng xét lại.
            if line.inspection_state == "fault_not_reproduced":
                return "Kho chưa phát hiện lỗi, cần thêm bằng chứng hoặc kiểm tra lại."
            if line.inspection_state != "inspected":
                return "Chưa kiểm hàng xong nên chưa đề xuất hoàn tiền được."
            if not (line.condition_code or "").strip():
                return "Kho chưa ghi tình trạng thực tế sau khi kiểm hàng."
            if line.eligible_qty > min(line.received_qty, line.requested_qty):
                return "Số lượng đủ điều kiện vượt số lượng thực nhận hoặc khách yêu cầu."
        return ""

    def _cancel_hold_problem(self, new_state: str) -> str:
        """K05, K11: khách xin hủy thì chặn duyệt và chi, rút hủy thì chỉ duyệt bản mới."""
        hold = self.cancel_hold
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
        return sum(self.line_ids.mapped("received_qty")) > 0 and not self._was_paid()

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
