import json
from datetime import UTC, datetime
from typing import ClassVar

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from ..services.contracts import (
    OrderLineRef,
    PolicySnapshot,
    SessionContext,
    ValidationError,
)
from ..services.policy import validate_policy


class RefundPolicy(models.Model):
    _name = "refund.policy"
    _description = "Phiên bản chính sách hoàn tiền"
    _order = "effective_from desc, id desc"
    _unique_version = models.Constraint(
        "UNIQUE(company_id, code, version)", "Mã và phiên bản đã tồn tại."
    )

    name = fields.Char(required=True)
    company_id = fields.Many2one("res.company", required=True, default=lambda s: s.env.company)
    code = fields.Char(required=True)
    version = fields.Char(required=True, copy=False)
    previous_policy_id = fields.Many2one(
        "refund.policy",
        string="Phiên bản trước",
        ondelete="restrict",
        check_company=True,
        copy=False,
    )
    gap_warning = fields.Char(
        string="Cảnh báo khoảng trống",
        compute="_compute_gap_warning",
    )
    state = fields.Selection(
        [("draft", "Nháp"), ("approved", "Đã duyệt"), ("stopped", "Đã ngừng")],
        default="draft",
        required=True,
        copy=False,
    )
    effective_from = fields.Datetime(required=True)
    effective_to = fields.Datetime()
    stopped_at = fields.Datetime(copy=False)
    approved_by = fields.Many2one("res.users", copy=False)
    channel = fields.Selection(
        [("all", "Cả hai"), ("sales", "Đơn bán"), ("pos", "Tại quầy")], default="all", required=True
    )
    product_id = fields.Many2one("product.product", ondelete="restrict", check_company=True)
    category_id = fields.Many2one("product.category", ondelete="restrict")
    parameters = fields.Text(required=True, string="Tham số bổ sung (JSON)")
    refund_days = fields.Integer(string="Hạn hoàn (ngày)", required=True)
    exchange_days = fields.Integer(string="Hạn đổi (ngày)", required=True)
    opened_pct = fields.Integer(string="Mở hộp (%)", required=True)
    box_pct = fields.Integer(string="Thiếu hộp (%)", required=True)
    accessory_pct = fields.Integer(string="Mỗi phụ kiện thiếu (%)", required=True)
    separate_roles = fields.Boolean(string="Tách người duyệt và người chi")
    retention = fields.Integer(string="Lưu bằng chứng (ngày)", required=True)
    voucher_mode = fields.Selection(
        [("recover_difference", "Trừ chênh lệch"), ("return_full_group", "Trả cả nhóm")],
        required=True,
        string="Xử lý voucher",
    )
    _param_fields: ClassVar[dict[str, str]] = {
        "refund_window_days": "refund_days",
        "exchange_window_days": "exchange_days",
        "opened_box_restocking_pct": "opened_pct",
        "missing_box_deduction_pct": "box_pct",
        "missing_accessory_deduction_pct_each": "accessory_pct",
        "separate_approver_and_cashier": "separate_roles",
        "media_retention_days": "retention",
        "voucher_partial_return_mode": "voucher_mode",
    }
    clauses = fields.One2many("refund.policy.clause", "policy_id", copy=True)
    _check_company_auto = True

    def _effective_end(self):
        self.ensure_one()
        return min(filter(None, (self.effective_to, self.stopped_at)), default=None)

    @api.depends("previous_policy_id", "effective_from", "previous_policy_id.effective_to", "previous_policy_id.stopped_at")
    def _compute_gap_warning(self):
        for rec in self:
            warning = False
            prev = rec.previous_policy_id
            if prev and rec.effective_from:
                prev_end = prev._effective_end()
                if prev_end and rec.effective_from > prev_end:
                    warning = (
                        f"Đang hở khoảng trống hiệu lực từ {prev_end} đến {rec.effective_from} "
                        f"so với phiên bản {prev.version}."
                    )
            rec.gap_warning = warning

    @api.model
    def _next_version(self, company_id, code):
        existing = self.search([("company_id", "=", company_id), ("code", "=", code)])
        nums = [int(v) for v in existing.mapped("version") if v and v.isdigit()]
        return str(max(nums, default=0) + 1)

    @api.constrains("version")
    def _check_version_format(self):
        for rec in self:
            if not rec.version or not rec.version.isascii() or not rec.version.isdecimal() or rec.version.startswith("0"):
                raise UserError("Phiên bản phải là số nguyên dương (1, 2, 3...).")

    @api.constrains("previous_policy_id")
    def _check_previous_policy(self):
        for rec in self:
            if rec.previous_policy_id == rec:
                raise UserError("Không thể chọn chính sách này làm phiên bản trước của chính nó.")

    def _scopes_overlap(self, other):
        self.ensure_one()
        other.ensure_one()
        if self.company_id != other.company_id:
            return False
        channel_hit = (
            self.channel == "all" or other.channel == "all" or self.channel == other.channel
        )
        product_hit = (
            not self.product_id or not other.product_id or self.product_id == other.product_id
        )
        category_hit = (
            not self.category_id or not other.category_id or self.category_id == other.category_id
        )
        product = self.product_id or other.product_id
        category = self.category_id or other.category_id
        return (channel_hit and product_hit and category_hit
                and (not product or not category or product.categ_id == category))

    def _periods_overlap(self, other):
        a_start, a_end = self.effective_from, self._effective_end()
        b_start, b_end = other.effective_from, other._effective_end()
        return (a_end is None or b_start < a_end) and (b_end is None or a_start < b_end)

    def copy_data(self, default=None):
        default = dict(default or {})
        vals_list = super().copy_data(default)
        for rec, vals in zip(self, vals_list):
            target_company = vals.get("company_id", rec.company_id.id)
            target_code = vals.get("code", rec.code)
            same_series = target_company == rec.company_id.id and target_code == rec.code
            if "version" not in default:
                vals["version"] = self._next_version(target_company, target_code)
            if same_series and "previous_policy_id" not in default:
                vals["previous_policy_id"] = rec.id
            if same_series and "effective_from" not in default:
                prev_end = rec._effective_end()
                if prev_end:
                    vals["effective_from"] = prev_end
        return vals_list

    def action_create_next_version(self):
        self.ensure_one()
        self.check_access("create")
        if self.state not in ("approved", "stopped"):
            raise UserError("Chỉ tạo phiên bản kế tiếp từ bản đã duyệt hoặc đã ngừng.")
        prev_end = self._effective_end()
        draft = self.copy(
            {
                "version": self._next_version(self.company_id.id, self.code),
                "previous_policy_id": self.id,
                "effective_from": prev_end or fields.Datetime.now(),
                "effective_to": False,
            }
        )
        return {
            "type": "ir.actions.act_window",
            "res_model": self._name,
            "res_id": draft.id,
            "view_mode": "form",
            "target": "current",
        }

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            vals.update(state="draft", approved_by=False, stopped_at=False)
            if not vals.get("version"):
                company_id = vals.get("company_id") or self.env.company.id
                code = vals.get("code")
                if code:
                    vals["version"] = self._next_version(company_id, code)
        return super().create(vals_list)

    def _lock_draft(self):
        if not self:
            return
        self.check_access("write")
        self.env.cr.execute(
            "SELECT id FROM refund_policy WHERE id IN %s ORDER BY id FOR UPDATE", [tuple(self.ids)]
        )
        self.invalidate_recordset()
        if any(r.state != "draft" for r in self):
            raise UserError("Bản đã duyệt được bảo toàn. Hãy tạo phiên bản mới.")

    def write(self, vals):
        self._lock_draft()
        if {"state", "approved_by", "stopped_at"} & vals.keys():
            raise AccessError("Hãy dùng nút duyệt hoặc ngừng.")
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _prevent_delete(self):
        self._lock_draft()

    def action_approve(self):
        self.ensure_one()
        self._lock_draft()
        if self.product_id and self.category_id and self.product_id.categ_id != self.category_id:
            raise UserError("Sản phẩm không thuộc danh mục đã chọn.")
        if self.previous_policy_id:
            prev = self.previous_policy_id
            if prev.state not in ("approved", "stopped"):
                raise UserError("Phiên bản trước phải ở trạng thái Đã duyệt hoặc Đã ngừng.")
            if prev.code == self.code and int(self.version) <= int(prev.version):
                raise UserError(
                    f"Số phiên bản mới ({self.version}) phải lớn hơn phiên bản trước ({prev.version})."
                )
        try:
            validate_policy(self._snapshot())
        except (ValidationError, ValueError, TypeError, AttributeError) as exc:
            raise UserError(str(exc)) from exc
        others = self.search(
            [
                ("id", "!=", self.id),
                ("company_id", "=", self.company_id.id),
                ("state", "in", ["approved", "stopped"]),
            ]
        )
        for other in others:
            if self._scopes_overlap(other) and self._periods_overlap(other):
                end_label = other._effective_end() or "không giới hạn"
                raise UserError(
                    f"Chồng lấn thời gian và phạm vi với chính sách {other.code} "
                    f"phiên bản {other.version} ({other.effective_from} → {end_label})."
                )
        return super().write({"state": "approved", "approved_by": self.env.uid})

    def action_stop(self):
        self.ensure_one()
        self.check_access("write")
        if self.state != "approved":
            raise UserError("Chỉ ngừng bản đang được duyệt.")
        return super().write({"state": "stopped", "stopped_at": fields.Datetime.now()})

    def _snapshot(self):
        self.ensure_one()
        params = json.loads(self.parameters)
        if not isinstance(params, dict):
            raise UserError("Tham số bổ sung phải là một đối tượng JSON.")
        params.update({key: self[field] for key, field in self._param_fields.items()})
        end = min(filter(None, (self.effective_to, self.stopped_at)), default=None)
        return PolicySnapshot(
            self.id,
            self.company_id.id,
            self.code,
            self.version,
            self.effective_from.replace(tzinfo=UTC),
            end.replace(tzinfo=UTC) if end else None,
            params.get("refund_window_days"),
            params.get("voucher_partial_return_mode"),
            tuple(self.clauses.mapped("code")),
            parameters=params,
        )

    @api.model
    def _session(self):
        self.check_access("read")
        return SessionContext(
            self.env.uid, self.env.company.id, True, frozenset({"refund.read"}), self._read_policy
        )

    @api.model
    def _read_policy(self, ref: OrderLineRef, reason: str, purchased_at):
        model = {"sales": "sale.order.line", "pos": "pos.order.line"}[ref.source]
        line = self.env[model].browse(ref.line_id)
        line.check_access("read")
        order = line.order_id
        if order.id != ref.order_id or order.company_id != self.env.company:
            raise AccessError("Không truy cập được dòng bán.")
        at = order.date_order
        if purchased_at and at != purchased_at.astimezone(UTC).replace(tzinfo=None):
            raise UserError("Mốc mua không khớp đơn gốc.")
        matches = (
            self.search(
                [
                    ("company_id", "=", self.env.company.id),
                    ("state", "in", ["approved", "stopped"]),
                    ("effective_from", "<=", at),
                    "|",
                    ("effective_to", "=", False),
                    ("effective_to", ">", at),
                    "|",
                    ("stopped_at", "=", False),
                    ("stopped_at", ">", at),
                    ("channel", "in", ["all", ref.source]),
                    ("product_id", "in", [False, line.product_id.id]),
                    ("category_id", "in", [False, line.product_id.categ_id.id]),
                ],
                limit=2,
            )
            if at
            else self.browse()
        )
        if len(matches) == 1:
            return matches._snapshot()
        problem = "ambiguous_policy" if matches else "policy_at_purchase"
        return PolicySnapshot(
            0,
            self.env.company.id,
            "",
            "",
            datetime.min.replace(tzinfo=UTC),
            None,
            None,
            None,
            missing_data=(problem,),
        )


class RefundPolicyClause(models.Model):
    _name = "refund.policy.clause"
    _description = "Điều khoản hoàn tiền"
    _unique_code = models.Constraint("UNIQUE(policy_id, code)", "Trùng mã điều khoản.")
    policy_id = fields.Many2one("refund.policy", required=True, ondelete="cascade")
    code = fields.Char(required=True)
    summary = fields.Text(required=True)

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records.policy_id._lock_draft()
        return records

    def write(self, vals):
        if "policy_id" in vals:
            raise UserError("Không chuyển điều khoản giữa hai chính sách.")
        self.policy_id._lock_draft()
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _prevent_delete(self):
        self.policy_id._lock_draft()


class ImportPolicy(models.TransientModel):
    _name = "refund.policy.import"
    _description = "Nhập một bản chính sách mẫu"

    document = fields.Text(required=True)
    code = fields.Char(required=True)

    def action_import(self):
        self.ensure_one()
        policy = self.env["refund.policy"]
        policy.check_access("create")
        try:
            (sample,) = [s for s in json.loads(self.document)["policies"] if s["code"] == self.code]
            params = dict(sample["parameters"])
            values = {field: params.pop(key) for key, field in policy._param_fields.items()}
            for key, field in [("valid_from", "effective_from"), ("valid_to", "effective_to")]:
                if sample.get(key):
                    stamp = datetime.fromisoformat(sample[key])
                    if not stamp.tzinfo:
                        raise ValueError("Thiếu múi giờ")
                    values[field] = stamp.astimezone(UTC).replace(tzinfo=None)
            channels = sorted(sample["scope"]["channels"])
            if sample["scope"]["applies_to"] != "all":
                raise ValueError("Chỉ nhập mẫu có phạm vi toàn cửa hàng")
            values.update(
                name=sample["name"],
                code=self.code,
                version=str(sample["version"]),
                channel={("pos", "sales"): "all", ("pos",): "pos", ("sales",): "sales"}[
                    tuple(channels)
                ],
                parameters=json.dumps(params, ensure_ascii=False, indent=2),
                clauses=[
                    fields.Command.create({"code": c["code"], "summary": c["summary"]})
                    for c in sample["clauses"]
                ],
            )
        except (KeyError, ValueError, TypeError) as exc:
            raise UserError("Kiểm tra mã bộ, phạm vi và dữ liệu JSON mẫu.") from exc
        draft = policy.create(values)
        return {
            "type": "ir.actions.act_window",
            "res_model": policy._name,
            "res_id": draft.id,
            "view_mode": "form",
            "target": "current",
        }
