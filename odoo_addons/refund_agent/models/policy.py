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


# Reference links only. Eligibility and fees always use the policy fields.
CLAUSE_TOPICS = {
    "refund_days": "Hạn hoàn tiền",
    "exchange_days": "Hạn đổi hàng lỗi",
    "opened_pct": "Đổi ý và đã mở hộp",
    "box_pct": "Thiếu hộp",
    "accessory_pct": "Thiếu phụ kiện",
    "voucher_mode": "Trả một phần đơn có ưu đãi",
    "refund_methods": "Phương thức hoàn",
    "cash_limit": "Tiền mặt tối đa",
    "separate_roles": "Tách người duyệt và người chi",
    "retention": "Thời gian lưu bằng chứng",
}


OPTION_DEFAULTS = {
    "frequency_alert_max_count": 3,
    "frequency_alert_window_days": 30,
    "days_draft": 3,
    "days_verified": 3,
    "return_handover_days": 7,
    "days_received": 3,
    "days_inspected": 3,
    "days_waiting_confirm": 3,
    "days_waiting_approval": 3,
    "days_approved": 3,
    "days_paid": 3,
    "days_reopened": 3,
}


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
    # Keep the import format and existing approved versions. Only merge edited keys.
    parameters = fields.Text(required=True, default=lambda self: json.dumps({
        "return_handover_days": 7, "require_human_approval": True, "rounding_unit_vnd": 1,
        "missing_box_applies_to_defect": False, "missing_accessory_applies_to_defect": True,
        "cash_counter_max_amount_vnd": 5000000,
        "allowed_refund_methods": ["bank_transfer", "cash_counter"],
        "frequency_alert_enabled": True, "frequency_alert_max_count": 3,
        "frequency_alert_window_days": 30, "combo_allow_split": False,
        "missing_gift_deduction_mode": "historical_list_price",
        "special_categories": {
            "software_key_activated": "reject", "in_ear_wearable_opened_no_defect": "reject",
            "account_locked_device_not_logged_out": "hold_need_info",
            "serial_mismatch": "escalate_manager_unknown_amount",
        },
    }))
    box_on_defect = fields.Boolean("Áp dụng phí hộp khi lỗi hoặc giao sai",
                                   compute="_compute_options", readonly=False)
    accessory_on_defect = fields.Boolean("Áp dụng phí phụ kiện khi lỗi hoặc giao sai",
                                         compute="_compute_options", readonly=False)
    cash_limit = fields.Integer("Tiền mặt tối đa (đ)", compute="_compute_options", readonly=False)
    refund_methods = fields.Selection(
        [("both", "Cả hai"), ("bank_transfer", "Chuyển khoản"), ("cash_counter", "Tiền mặt tại quầy")],
        string="Phương thức hoàn", compute="_compute_options", readonly=False,
    )
    frequency_alert_enabled = fields.Boolean("Bật cảnh báo", compute="_compute_options", readonly=False)
    frequency_alert_max_count = fields.Integer("Cảnh báo từ lần hoàn", compute="_compute_options", readonly=False)
    frequency_alert_window_days = fields.Integer("Khoảng theo dõi", compute="_compute_options", readonly=False)
    days_draft = fields.Integer("Tiếp nhận", compute="_compute_options", readonly=False)
    days_verified = fields.Integer("Chuẩn bị nhận hàng", compute="_compute_options", readonly=False)
    return_handover_days = fields.Integer("Khách gửi hàng", compute="_compute_options", readonly=False)
    days_received = fields.Integer("Kiểm hàng", compute="_compute_options", readonly=False)
    days_inspected = fields.Integer("Lập phương án", compute="_compute_options", readonly=False)
    days_waiting_confirm = fields.Integer("Khách xác nhận", compute="_compute_options", readonly=False)
    days_waiting_approval = fields.Integer("Duyệt hoàn", compute="_compute_options", readonly=False)
    days_approved = fields.Integer("Chi hoàn", compute="_compute_options", readonly=False)
    days_paid = fields.Integer("Đóng hồ sơ", compute="_compute_options", readonly=False)
    days_reopened = fields.Integer("Xử lý khiếu nại", compute="_compute_options", readonly=False)
    _options: ClassVar[dict[str, str]] = {
        **{key: key for key in OPTION_DEFAULTS},
        "frequency_alert_enabled": "frequency_alert_enabled",
        "box_on_defect": "missing_box_applies_to_defect",
        "accessory_on_defect": "missing_accessory_applies_to_defect",
        "cash_limit": "cash_counter_max_amount_vnd",
    }
    refund_days = fields.Integer(string="Hạn hoàn (ngày)", required=True, default=7)
    exchange_days = fields.Integer(string="Hạn đổi (ngày)", required=True, default=30)
    opened_pct = fields.Integer(string="Mở hộp (%)", required=True, default=10)
    box_pct = fields.Integer(string="Thiếu hộp (%)", required=True, default=2)
    accessory_pct = fields.Integer(string="Mỗi phụ kiện thiếu (%)", required=True, default=5)
    separate_roles = fields.Boolean(string="Tách người duyệt và người chi", default=True)
    retention = fields.Integer(string="Lưu bằng chứng (ngày)", required=True, default=90)
    voucher_mode = fields.Selection(
        [("recover_difference", "Trừ chênh lệch"), ("return_full_group", "Trả cả nhóm")],
        required=True,
        string="Xử lý voucher", default="recover_difference",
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
    inspection_rule_ids = fields.One2many(
        "refund.inspection.rule", "policy_id", string="Điều khoản kiểm hàng", copy=True,
    )
    clauses = fields.One2many(
        "refund.policy.clause", "policy_id", copy=True,
        default=lambda self: [
            fields.Command.create({"code": f"CS-{code}", "summary": title})
            for code, title in (
                ("2.1", "Hạn hoàn tiền"), ("2.2", "Hạn đổi hàng lỗi"),
                ("2.3", "Đổi ý và đã mở hộp"), ("2.4", "Xét bảo hành sau hạn đổi"),
                ("4.1", "Thiếu hộp"), ("4.2", "Thiếu phụ kiện"),
                ("4.3", "Khách giữ quà tặng"), ("4.5", "Trả một phần nhóm ưu đãi"),
                ("6.1", "Phương thức hoàn"), ("6.2", "Hạn mức tiền mặt"),
                ("7.1", "Cảnh báo tần suất hoàn"),
            )
        ],
    )
    _check_company_auto = True

    @api.depends("parameters")
    def _compute_options(self):
        for rec in self:
            params = json.loads(rec.parameters or "{}")
            for field, key in self._options.items():
                rec[field] = params.get(key, OPTION_DEFAULTS.get(key))
            methods = params.get("allowed_refund_methods") or []
            rec.refund_methods = "both" if len(methods) > 1 else next(iter(methods), False)

    @api.model
    def _merge_options(self, values, original=None):
        vals = dict(values)
        raw = vals.get("parameters") or original or self.default_get(["parameters"])["parameters"]
        params = json.loads(raw)
        for field, key in self._options.items():
            if field in vals:
                value = vals.pop(field)
                if field == "cash_limit":
                    if type(value) is not int or value < 0:
                        raise UserError("Hạn mức phải là số nguyên không âm.")
                elif key in OPTION_DEFAULTS:
                    if type(value) is not int or not 1 <= value <= 3650:
                        raise UserError("Số lần và số ngày phải là số nguyên từ 1 đến 3650.")
                elif type(value) is not bool:
                    raise UserError("Lựa chọn áp dụng phí không hợp lệ.")
                params[key] = value
        if "refund_methods" in vals:
            method = vals.pop("refund_methods")
            if method not in ("both", "bank_transfer", "cash_counter"):
                raise UserError("Chọn phương thức hoàn tiền.")
            params["allowed_refund_methods"] = (
                ["bank_transfer", "cash_counter"] if method == "both" else [method]
            )
        vals["parameters"] = json.dumps(params, ensure_ascii=False)
        return vals

    @api.constrains("parameters")
    def _check_limits(self):
        for rec in self:
            try:
                params = json.loads(rec.parameters)
            except (TypeError, ValueError) as exc:
                raise UserError("Cấu hình chính sách không hợp lệ.") from exc
            if not isinstance(params, dict):
                raise UserError("Cấu hình chính sách không hợp lệ.")
            for key, default in OPTION_DEFAULTS.items():
                value = params.get(key, default)
                if type(value) is not int or not 1 <= value <= 3650:
                    raise UserError("Số lần và số ngày phải là số nguyên từ 1 đến 3650.")

    @api.constrains("refund_days", "exchange_days", "opened_pct", "box_pct", "accessory_pct", "retention")
    def _check_clause_values(self):
        for rec in self:
            if not 0 <= rec.refund_days <= rec.exchange_days or rec.retention < 0:
                raise UserError("Số ngày không được âm. Hạn đổi phải bằng hoặc dài hơn hạn hoàn.")
            if any(not 0 <= rate <= 100 for rate in (rec.opened_pct, rec.box_pct, rec.accessory_pct)):
                raise UserError("Mức trừ phải từ 0 đến 100%.")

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

    def copy(self, default=None):
        copies = super().copy(default)
        if "inspection_rule_ids" not in (default or {}):
            for source, target in zip(self, copies):
                clauses = {c.code: c for c in target.clauses}
                rules = {r.name: r for r in target.inspection_rule_ids}
                for rule in source.inspection_rule_ids:
                    if rule.clause_ids and rule.name in rules:
                        ids = [clauses[c.code].id for c in rule.clause_ids if c.code in clauses]
                        rules[rule.name].clause_ids = [fields.Command.set(ids)]
        return copies

    def _link_target(self, topic, rule_id):
        self.ensure_one()
        self.check_access("read")
        if rule_id:
            rule = self.inspection_rule_ids.filtered(lambda r: r.id == rule_id)
            if not rule or topic:
                raise UserError("Điều khoản kiểm hàng không thuộc phiên bản đang mở.")
            return rule.name, rule.clause_ids
        if topic not in CLAUSE_TOPICS:
            raise UserError("Chọn một mục trong tab Điều khoản.")
        return CLAUSE_TOPICS[topic], self.clauses.filtered(lambda c: topic in (c.link_topics or []))

    def action_view_clauses(self):
        return self._clause_dialog(self.env.context.get("policy_topic"))

    def _clause_dialog(self, topic=None, rule_id=None):
        title, linked = self._link_target(topic, rule_id)
        return {
            "type": "ir.actions.client", "tag": "refund_agent.choose_clauses",
            "params": {
                "policyId": self.id, "topic": topic, "ruleId": rule_id,
                "title": f"{title} · {self.code} · Phiên bản {self.version}",
                "editable": self.state == "draft" and self.has_access("write"),
                "rows": [{"id": c.id, "code": c.code, "text": c.summary, "checked": c in linked}
                         for c in self.clauses],
            },
        }

    def action_save_clause_links(self, topic, rule_id, ids):
        self.ensure_one()
        self._lock_draft()
        _, linked = self._link_target(topic, rule_id)
        if not isinstance(ids, list) or not all(type(i) is int for i in ids) or set(ids) - set(self.clauses.ids):
            raise UserError("Văn bản phải thuộc đúng phiên bản đang mở. Hãy tải lại chính sách.")
        if rule_id:
            self.inspection_rule_ids.browse(rule_id).clause_ids = [fields.Command.set(ids)]
        else:
            selected = set(ids)
            for clause in self.clauses:
                if (clause.id in selected) != (clause in linked):
                    clause.link_topics = sorted(set(clause.link_topics or []) ^ {topic})
        return True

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
        return super().create([
            self._merge_options(vals) if self._options.keys() & vals.keys() or "refund_methods" in vals else vals
            for vals in vals_list
        ])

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
        if self._options.keys() & vals.keys() or "refund_methods" in vals:
            for rec in self:
                super(RefundPolicy, rec).write(self._merge_options(vals, rec.parameters))
            return True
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
        now = fields.Datetime.now()
        if not self.effective_to or self.effective_to > now:
            raise UserError(
                "Không thể ngừng vì chưa có chính sách thay thế liên tục cho cùng phạm vi. "
                "Hãy tạo phiên bản kế tiếp rồi chọn Duyệt và thay thế ngay, "
                "hoặc để bản hiện tại chạy đến hết hạn nếu đã có bản kế tiếp được duyệt."
            )
        return super().write({"state": "stopped", "stopped_at": now})

    def action_replace_now(self):
        """Cut over a live policy and its successor in one transaction."""
        self.ensure_one()
        self._lock_draft()
        old = self.previous_policy_id
        if not old:
            raise UserError("Cần chọn phiên bản trước để thay thế.")
        old.check_access("write")
        self.env.cr.execute("SELECT id FROM refund_policy WHERE id = %s FOR UPDATE", [old.id])
        old.invalidate_recordset()
        now = fields.Datetime.now()
        if (old.state != "approved" or old.effective_from >= now
                or (old.effective_to and old.effective_to <= now)):
            raise UserError("Chỉ có thể thay thế ngay phiên bản đang có hiệu lực.")
        if any(self[key] != old[key] for key in ("company_id", "channel", "product_id", "category_id")):
            raise UserError("Bản thay thế phải cùng công ty, kênh bán, sản phẩm và danh mục với bản trước.")
        if self.effective_to and (not old.effective_to or self.effective_to < old.effective_to):
            raise UserError("Bản thay thế phải bảo đảm toàn bộ thời gian còn lại của bản trước.")
        with self.env.cr.savepoint():
            self.write({"effective_from": now})
            super(RefundPolicy, old).write({"state": "stopped", "stopped_at": now})
            self.action_approve()
        return True

    def _snapshot(self):
        self.ensure_one()
        params = json.loads(self.parameters)
        if not isinstance(params, dict):
            raise UserError("Tham số bổ sung phải là một đối tượng JSON.")
        params.update({key: self[field] for key, field in self._param_fields.items()})
        # Rule IDs are local to a single immutable policy version. Never trust imported JSON for fees.
        params["inspection_rules"] = [
            rule._as_rule() for rule in self.inspection_rule_ids if rule.enabled
        ]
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
        return self._policy_at_purchase(line, ref.source, at)

    @api.model
    def _policy_at_purchase(self, line, channel, at):
        """Caller verifies the source order and company before passing its date."""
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
                    ("channel", "in", ["all", channel]),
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
    _rec_name = "code"
    version = fields.Char(related="policy_id.version", string="Phiên bản")
    link_topics = fields.Json(default=lambda self: [], copy=True)
    linked_rules = fields.Many2many(
        "refund.inspection.rule", "refund_rule_clause_rel", "clause_id", "rule_id", readonly=True, copy=False,
    )
    link_summary = fields.Char(string="Liên kết với", compute="_compute_link_summary")

    @api.depends("link_topics", "linked_rules.name")
    def _compute_link_summary(self):
        for clause in self:
            labels = [CLAUSE_TOPICS[key] for key in clause.link_topics or [] if key in CLAUSE_TOPICS]
            clause.link_summary = ", ".join(labels + clause.linked_rules.mapped("name"))

    @api.constrains("link_topics")
    def _check_topics(self):
        for clause in self:
            if clause.link_topics and (not isinstance(clause.link_topics, list)
                                       or any(key not in CLAUSE_TOPICS for key in clause.link_topics)):
                raise UserError("Mục liên kết không hợp lệ.")

    _unique_code = models.Constraint("UNIQUE(policy_id, code)", "Trùng mã điều khoản.")
    policy_id = fields.Many2one("refund.policy", required=True, ondelete="cascade")
    code = fields.Char(required=True)
    summary = fields.Text(required=True)
    publish_text = fields.Boolean(
        "Công khai văn bản bổ sung", default=False, copy=False,
        help="Cho phép khách tìm nguyên văn điều khoản bổ sung sau khi duyệt. "
             "Các điều khoản chuẩn vẫn dùng số liệu cấu hình. Không nhập thông tin nội bộ.",
    )

    @api.model_create_multi
    def create(self, vals_list):
        if any("linked_rules" in vals for vals in vals_list):
            raise UserError("Hãy chọn liên kết từ tab Điều khoản.")
        records = super().create(vals_list)
        records.policy_id._lock_draft()
        return records

    def write(self, vals):
        if "linked_rules" in vals:
            raise UserError("Hãy chọn liên kết từ tab Điều khoản.")
        if "policy_id" in vals:
            raise UserError("Không chuyển điều khoản giữa hai chính sách.")
        self.policy_id._lock_draft()
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _prevent_delete(self):
        self.policy_id._lock_draft()


class RefundInspectionRule(models.Model):
    _name = "refund.inspection.rule"
    _description = "Điều khoản kiểm hàng bổ sung"
    _unique_name = models.Constraint("UNIQUE(policy_id, name)", "Trùng điều kiện kiểm hàng.")

    policy_id = fields.Many2one("refund.policy", required=True, ondelete="cascade")
    clause_ids = fields.Many2many(
        "refund.policy.clause", "refund_rule_clause_rel", "rule_id", "clause_id",
        string="Văn bản gốc", copy=False,
    )

    @api.constrains("clause_ids", "policy_id")
    def _check_clause_version(self):
        for rule in self:
            if any(c.policy_id != rule.policy_id for c in rule.clause_ids):
                raise UserError("Văn bản phải thuộc cùng bộ chính sách và phiên bản.")

    def action_choose_clauses(self):
        self.ensure_one()
        self.check_access("read")
        return self.policy_id._clause_dialog(rule_id=self.id)

    enabled = fields.Boolean(string="Bật", default=True)
    name = fields.Char(string="Dấu hiệu kho cần kiểm", required=True, size=100)
    kind = fields.Selection([
        ("fixed", "Trừ tiền (đ)"), ("percent", "Trừ tỷ lệ (%)"), ("review", "Chờ xác minh"),
    ], default="fixed", required=True, string="Xử lý")
    amount = fields.Integer(string="Mức trừ")
    change = fields.Boolean(string="Đổi ý", default=True)
    defect = fields.Boolean(string="Lỗi NSX")
    wrong = fields.Boolean(string="Giao sai")
    misdescribed = fields.Boolean(string="Sai mô tả", help="Khách chọn Không đúng mô tả.")
    description = fields.Char(compute="_describe", string="Nội dung tự tạo")

    @api.onchange("kind")
    def _reset_review_amount(self):
        if self.kind == "review":
            self.amount = 0

    @api.depends("name", "kind", "amount", "change", "defect", "wrong", "misdescribed")
    def _describe(self):
        for rule in self:
            reasons = ", ".join(label for key, label in (
                ("change", "đổi ý"), ("defect", "lỗi NSX"), ("wrong", "giao sai"),
                ("misdescribed", "không đúng mô tả"),
            ) if rule[key])
            rule.description = f"{rule._label()} · {reasons}"

    def _label(self):
        self.ensure_one()
        action = "chờ xác minh"
        if self.kind == "fixed":
            action = f"trừ {self.amount:,}đ mỗi dòng".replace(",", ".")
        elif self.kind == "percent":
            action = f"trừ {self.amount}% giá thực trả"
        return f"{self.name or 'Điều kiện'} · {action}"

    @api.depends("name", "kind", "amount")
    def _compute_display_name(self):
        for rule in self:
            rule.display_name = rule._label()

    def _as_rule(self):
        self.ensure_one()
        return {
            "id": self.id, "label": self._label(), "kind": self.kind, "amount": self.amount,
            "reasons": [key for key, on in (
                ("change_of_mind", self.change), ("damaged", self.defect), ("wrong_item", self.wrong),
                ("not_as_described", self.misdescribed),
            ) if on],
        }

    @api.constrains("name", "policy_id")
    def _check_distinct_conditions(self):
        for policy in self.policy_id:
            seen = {"thiếu hộp", "thiếu phụ kiện", "đổi ý và đã mở hộp"}
            for rule in policy.inspection_rule_ids:
                key = " ".join(rule.name.casefold().split())
                if key in seen:
                    raise UserError("Tình trạng đã có trong chính sách. Hãy sửa dòng hiện có để tránh trừ hai lần.")
                seen.add(key)

    @api.constrains("name", "change", "defect", "wrong", "misdescribed", "kind", "amount")
    def _validate_rule(self):
        for rule in self:
            if not rule.name.strip() or not (rule.change or rule.defect or rule.wrong or rule.misdescribed):
                raise UserError("Nhập điều kiện và chọn ít nhất một lý do trả.")
            if rule.kind == "review":
                if rule.amount:
                    raise UserError("Chờ xác minh không kèm mức trừ.")
            elif rule.amount <= 0 or (rule.kind == "percent" and rule.amount > 100):
                raise UserError("Mức trừ phải dương và tỷ lệ không vượt 100%.")

    @api.model_create_multi
    def create(self, vals_list):
        rules = super().create(vals_list)
        rules.policy_id._lock_draft()
        return rules

    def write(self, vals):
        if "policy_id" in vals:
            raise UserError("Không chuyển điều khoản sang phiên bản khác.")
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
