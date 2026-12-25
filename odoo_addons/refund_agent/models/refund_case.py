"""Model hồ sơ hoàn tiền (refund.case) cho addon refund_agent trên Odoo 19."""

import json
from dataclasses import replace
from datetime import UTC
from typing import Any, Callable

from ..services import (
    InspectionResult, OrderLineRef, OrderSnapshot, RefundServiceError, TicketSnapshot,
    read_order_snapshot,
)
from ..services.settlement import SettlementState

from odoo import exceptions
from odoo import Command, api, fields, models
from odoo.exceptions import UserError, ValidationError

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


DECISION_FIELDS = frozenset(
    {"current_assessment_id", "approved_assessment_id", "cancel_hold", "cancel_version",
     "previously_approved", "refund_approver_id"}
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
    extra_refund = fields.Integer(string="Bồi thường thêm (VND)", copy=False)
    extra_refund_reason = fields.Text(string="Lý do bồi thường", copy=False)
    assessment_amount = fields.Char(related="current_assessment_id.amount_display", compute_sudo=False)
    assessment_route = fields.Selection(related="current_assessment_id.route", compute_sudo=False)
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
    )
    approved_assessment_id = fields.Many2one(
        "refund.assessment", string="Đánh giá đã duyệt", readonly=True, copy=False,
        ondelete="restrict", check_company=True,
    )
    previously_approved = fields.Boolean(string="Đã từng duyệt", readonly=True, copy=False)
    refund_approver_id = fields.Many2one(
        "res.users", string="Người duyệt hiện tại", readonly=True, copy=False,
    )
    cancel_hold = fields.Selection(
        [("none", "Không chặn"), ("requested", "Chờ xét hủy"),
         ("withdrawn_hold", "Chờ quản lý gỡ giữ")],
        string="Tạm dừng chi", required=True, default="none", readonly=True, copy=False,
    )
    cancel_version = fields.Integer(string="Phiên bản khi xin hủy", readonly=True, copy=False)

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
            if not self.env.su and any(
                key in raw_vals or f"default_{key}" in self.env.context for key in DECISION_FIELDS
            ):
                raise exceptions.AccessError("Không được tự đặt kết quả đánh giá hoặc giữ chi.")
            if any(raw_vals.get(k) or self.env.context.get(f"default_{k}")
                   for k in ("extra_refund", "extra_refund_reason")):
                raise ValidationError("Chỉ nhập bồi thường sau khi kiểm hàng.")
            vals = dict(raw_vals)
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

        records = super(
            RefundCase,
            self.with_context(refund_creating_case=True),
        ).create(prepared_vals)
        # Gỡ cờ nội bộ để các thao tác write() sau đó vẫn tăng version và ghi event bình thường
        records = records.with_context(refund_creating_case=False)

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
        if "state" in vals and not self.env.context.get("refund_allow_state_write"):
            raise UserError("Không được sửa trực tiếp trạng thái Ticket; hãy dùng hàm chuyển trạng thái.")
        if "version" in vals and not self.env.context.get("refund_internal_version_bump"):
            raise UserError("Không được sửa trực tiếp phiên bản dữ liệu Ticket.")
        if {"extra_refund", "extra_refund_reason"}.intersection(vals):
            if not self.env.user.has_group("refund_agent.group_refund_intake"):
                raise exceptions.AccessError("Chỉ nhân viên tiếp nhận được nhập bồi thường.")
            self.check_access("write")
            for case in self.sorted("id"):
                case._lock_decision()
                if case.cancel_hold == "requested" or case.approved_assessment_id:
                    raise UserError("Không chỉnh bồi thường khi đang xét hủy hoặc đã duyệt.")
            if any(case.state != "inspected" for case in self):
                raise UserError("Chỉ sửa bồi thường khi Ticket ở bước đã kiểm hàng.")
        if not self.env.su and DECISION_FIELDS.intersection(vals):
            raise exceptions.AccessError("Không được sửa trực tiếp kết quả đánh giá hoặc giữ chi.")

        tracked_keys = CASE_VERSION_TRIGGER_FIELDS.intersection(vals.keys())
        if not tracked_keys or self.env.context.get("refund_creating_case"):
            return bool(super().write(vals))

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

    def _assessment_order(self, ref: OrderLineRef) -> OrderSnapshot:
        if "refund.order.source" not in self.env:
            raise UserError("Chưa có dịch vụ đọc đơn và thực thu H05.")
        return read_order_snapshot(
            self.env["refund.order.source"]._session(), ref.source, ref.order_id
        )

    def action_calculate_refund(self) -> dict[str, str]:
        """Tính lại từ dữ liệu máy chủ. Không nhận số tiền hoàn từ giao diện."""
        self.ensure_one()
        if not self.env.user.has_group("refund_agent.group_refund_intake"):
            raise exceptions.AccessError("Chỉ nhân viên tiếp nhận được tính tiền hoàn.")
        self.check_access("write")
        self._lock_decision()
        if self.state != "inspected" or self.cancel_hold == "requested" or self.approved_assessment_id:
            raise UserError("Chỉ tính khi Ticket đã kiểm hàng, chưa duyệt và không đang xin hủy.")
        if not (self.verified_at and self.verified_by_id and (self.verification_method or "").strip()):
            raise UserError("Cần xác minh chủ đơn trước khi tính tiền hoàn.")
        item = self.line_id
        if not item or item.inspection_state == "not_inspected" or not (item.condition_code or "").strip():
            raise UserError("Thiếu kết quả kiểm hàng.")
        if item.serial_status == "mismatched" or item.gift_evidence or item.missing_accessories:
            raise UserError("Cần đối chiếu sê-ri, giá quà hoặc số phụ kiện thiếu trước khi tính.")
        sale = item.sale_line_id or item.pos_line_id
        ref = OrderLineRef(self.purchase_channel, sale.order_id.id, sale.id)
        ticket = TicketSnapshot(
            self.id, self.name, self.company_id.id, self.partner_id.id or None, self.version,
            ref, item.requested_qty, item.received_qty, item.eligible_qty, item.reason_code,
            self.state, refund_method=self.refund_method or None,
            requested_at=self.requested_at.replace(tzinfo=UTC),
            inspection=InspectionResult(item.inspection_state, item.condition_code),
            held_by_ticket=item.requested_qty, missing_box=item.box_missing,
            activated={"activated": True, "not_activated": False}.get(item.activation_status),
            logged_out={"logged_out": True, "not_logged_out": False}.get(item.account_logout_status),
            extra_refund=self.extra_refund,
        )
        try:
            order = self._assessment_order(ref)
            row = self.env["refund.assessment"]._record_from_snapshots(
                ticket, order, compensation_reason=self.extra_refund_reason if self.extra_refund else None,
            )
            row._attach_to_case(self)
        except RefundServiceError as error:
            raise UserError(str(error)) from error
        return {"type": "ir.actions.client", "tag": "reload"}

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
            raise exceptions.AccessError("Sai công ty của hồ sơ.")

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
                raise exceptions.AccessError("Chỉ quản lý được gỡ giữ.")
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
    ) -> None:
        """Chuyển trạng thái có khóa dòng và đối chiếu trạng thái hiện hành (chuẩn bị cho T04/H10)."""
        self.ensure_one()
        valid_states = {code for code, _ in TICKET_STATES}
        if new_state not in valid_states:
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
                f"(hiện tại: {current_state}, kỳ vọng: {expected_state})."
            )
        self.invalidate_recordset(["state"])
        self.with_context(refund_allow_state_write=True).write({"state": new_state})
        self._log_event(
            event_type=event_type,
            changes={"state": {"old": current_state, "new": new_state}},
            reason=reason,
            rule_code=rule_code,
        )
