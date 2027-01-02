"""Chỉ ghi chứng từ trong database thử, không gọi cổng thanh toán."""
import base64

from odoo import Command, api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import file_open
from odoo.addons.refund_agent.services import read_order_snapshot
from odoo.addons.refund_agent.services.settlement import SettlementState
from odoo.addons.gocsetup_demo.seed_data import _get_or_open_pos_session

from .customer import CUSTOMER_FIELDS, MAX_COMPLAINTS

DEMO_DATABASE = "gocsetup_demo"


class CompensationEdit(models.TransientModel):
    _name = "refund.compensation.edit"
    _description = "Sửa bồi thường trước khi chi"

    case_id = fields.Many2one("refund.case", string="Ticket", required=True, readonly=True)
    revision = fields.Integer(required=True, readonly=True)
    assessment_id = fields.Many2one("refund.assessment", required=True, readonly=True)
    amount = fields.Integer(string="Bồi thường mới (đồng)", required=True)
    reason = fields.Text(string="Lý do điều chỉnh", required=True)

    def action_apply(self) -> dict:
        self.ensure_one()
        self.check_access("read")
        case = self.case_id
        case._check_correction()
        if self.revision != case.version or self.assessment_id != case.current_assessment_id:
            raise UserError("Phương án đã thay đổi. Hãy mở lại Ticket.")
        reason = (self.reason or "").strip()
        if not reason or self.amount < 0 or self.amount == case.extra_refund:
            raise UserError("Nhập số tiền mới không âm và lý do sửa.")
        case.sudo()._reset_after_correction(reason)
        case.with_context(refund_change_reason=reason).write({
            "extra_refund": self.amount, "extra_refund_reason": reason if self.amount else False,
        })
        return {"type": "ir.actions.client", "tag": "reload"}


class ApprovalReject(models.TransientModel):
    _name = "refund.approval.reject"
    _description = "Từ chối phương án ở bước duyệt"

    case_id = fields.Many2one("refund.case", string="Ticket", required=True, readonly=True)
    revision = fields.Integer(required=True, readonly=True)
    assessment_id = fields.Many2one("refund.assessment", readonly=True)
    reason = fields.Text(string="Lý do từ chối", required=True)

    def action_apply(self) -> dict:
        self.ensure_one()
        self.check_access("read")
        if self.case_id.state == "inspected":
            self.case_id._reject_unproven(self.revision, self.reason)
        else:
            self.case_id._reject_approval(self.assessment_id, self.revision, self.reason)
        return {"type": "ir.actions.client", "tag": "reload"}


class Settlement(models.Model):
    _inherit = "refund.case"

    # Bản demo chỉ chi qua chuyển khoản; ghi ngay khi tạo để không đổi phiên bản đã tính.
    refund_method = fields.Selection(default="bank_transfer")
    payee_info = fields.Char(compute="_payee_info", string="Người nhận",
        help='Người nhận tiền hoàn và tài khoản trên hồ sơ. Bản thử nghiệm không chuyển tiền thật.')
    evidence_ids = fields.Many2many("ir.attachment", compute="_evidence", string="Bằng chứng của khách")
    customer_choice = fields.Selection([
        ("decline", "Không đồng ý"), ("review", "Yêu cầu xem xét lại"), ("accept", "Đã đồng ý"),
    ], string="Phản hồi của khách", readonly=True, copy=False,
        help='Câu trả lời của khách trên cổng khách hàng: đồng ý, xin xem xét lại, hoặc không đồng ý và nhận lại hàng.')
    customer_feedback = fields.Text(string="Nội dung phản hồi", readonly=True, copy=False)
    return_channel = fields.Selection([("counter", "Khách đến lấy"), ("carrier", "Gửi qua vận chuyển")],
                                      string="Cách trả lại hàng", copy=False,
        help='Cách giao lại cho khách món không được hoàn.')
    outbound_tracking = fields.Char(string="Mã vận đơn gửi lại", copy=False,
        help='Mã vận đơn của chuyến gửi trả hàng lại cho khách, tạo ở đơn vị vận chuyển.')
    has_rejected = fields.Boolean(compute="_is_unpaid")
    approval_level = fields.Char(compute="_is_unpaid", string="Cấp duyệt",
        help='Quản lý duyệt mọi khoản hoàn.')
    checking_payment = fields.Boolean(string="Đang đối soát", readonly=True, copy=False)
    compensation_payment_id = fields.Many2one(
        "account.payment", string="Phiếu chi bồi thường", readonly=True, copy=False,
        check_company=True, ondelete="restrict",
    )
    _unique_compensation = models.Constraint(
        "UNIQUE(compensation_payment_id)", "Phiếu bồi thường đã thuộc Ticket khác."
    )
    demo_approver_id = fields.Many2one("res.users", readonly=True, copy=False)
    demo_confirmed_id = fields.Many2one("refund.assessment", readonly=True, copy=False)
    # Phương án khách đã đồng ý gần nhất, giữ lại khi phải lập lại để so cũ và mới (ITCP-235).
    agreed_offer_id = fields.Many2one("refund.assessment", readonly=True, copy=False)
    offer_change = fields.Char(string="Phương án thay đổi", compute="_offer_change", compute_sudo=True)
    demo_unpaid = fields.Boolean(compute="_is_unpaid")
    can_reject_unproven = fields.Boolean(compute="_can_reject_unproven")
    can_close = fields.Boolean(compute="_can_close")
    waiting_approver_close = fields.Boolean(compute="_can_close")
    can_choose_return = fields.Boolean(compute="_can_close")

    @api.depends("partner_id", "customer_display")
    def _payee_info(self):
        for case in self:
            # D05: khách bị thay hoặc xóa sau khi xác minh thì không hiện tên và tài khoản.
            if not case._has_customer_verification():
                case.payee_info = case.customer_display
                continue
            banks = case.partner_id.sudo().bank_ids
            account = ", ".join(f"{b.bank_id.name or 'Ngân hàng chưa rõ'} {b.acc_number}" for b in banks)
            case.payee_info = f"{case.partner_id.name} · {account or 'Hồ sơ chưa có tài khoản nhận tiền'}"

    def _evidence(self):
        for case in self:
            case.evidence_ids = self.env["ir.attachment"].search([
                ("res_model", "=", case._name), ("res_id", "=", case.id), ("res_field", "=", False),
            ])

    @api.depends("state", "version", "current_assessment_id", "cancel_hold", "line_ids.condition_code")
    @api.depends_context("uid")
    def _can_reject_unproven(self):
        manager = self.env.user.has_group("refund_agent.group_refund_manager")
        for case in self:
            case.can_reject_unproven = manager and case.cancel_hold == "none" and case._fault_not_found()

    @api.depends("state", "version", "current_assessment_id", "agreed_offer_id")
    def _offer_change(self):
        names = {"bank_transfer": "chuyển khoản", "cash": "tiền mặt"}
        for case in self:
            case.offer_change = False
            old, new = case.agreed_offer_id, case.current_assessment_id
            if (case.state not in ("inspected", "waiting_confirm") or not old or not new
                    or old == new or new.case_version != case.version):
                continue
            plans = []
            for row in (old, new):
                methods = ", ".join(names.get(x, x) for x in row.evidence["settlement"]["methods"])
                plans.append(row._customer_total_display() + (f" ({methods})" if methods else ""))
            if plans[0] != plans[1]:
                case.offer_change = (f"Phương án đã đổi. Đã đồng ý: {plans[0]}. Mới: {plans[1]}. "
                                     "Cần khách xác nhận lại.")

    @api.depends("current_assessment_id", "customer_choice")
    def _is_unpaid(self):
        for case in self:
            row = case.current_assessment_id.sudo()
            evidence = row.evidence or {}
            case.has_rejected = (case.customer_choice == "decline" or row.route == "reject"
                                 or any(x["route"] == "reject" for x in evidence.get("parts", [])))
            case.approval_level = "Quản lý" if evidence.get("settlement", {}).get("approver") else False
            case.demo_unpaid = case.customer_choice == "decline" or row.route in ("unpaid", "reject")

    def _unproven_held(self) -> bool:
        """Đã tính mà chưa đủ căn cứ vì Kho không thấy lỗi: đến lượt Quản lý kết luận."""
        row = self.current_assessment_id.sudo()
        return (self.cancel_hold == "none" and row.route == "review" and row.case_version == self.version
                and self._fault_not_found())

    def _compute_task_routing(self):
        super()._compute_task_routing()
        for case in self.filtered(lambda case: case._unproven_held()):
            case.turn_role = "manager"

    def _turn_role(self):
        if self._unproven_held():
            return "manager"
        if not self._next_step() and (self.state == "paid" or (self.state == "inspected" and self.demo_unpaid)):
            return "intake" if self._handoff_missing() else self._close_role()
        return super()._turn_role()

    def _turn_mine(self, role):
        # Người đã duyệt không được tự chi hoặc đối soát khoản đó.
        if role == "payout" and self.demo_approver_id == self.env.user:
            return False
        return super()._turn_mine(role)

    def _handoff_missing(self) -> bool:
        """Còn hàng bị từ chối mà chưa chọn cách trả lại cho khách."""
        return (self.state in ("inspected", "paid") and self.has_rejected
                and (not self.return_channel
                     or (self.return_channel == "carrier" and not (self.outbound_tracking or "").strip())))

    def _close_role(self):
        """Trả lại toàn bộ hàng, không chi: Quản lý đóng. Còn lại: tiếp nhận đóng."""
        self.ensure_one()
        if self._complaints_exhausted():
            return "manager"
        returns_all = self.customer_choice == "decline" or self.current_assessment_id.sudo().route == "reject"
        return "manager" if self.state == "inspected" and returns_all else "intake"

    @api.depends("state", "demo_unpaid", "current_assessment_id", "customer_choice")
    @api.depends_context("uid")
    def _can_close(self):
        for case in self:
            ready = case.state == "paid" or (case.state == "inspected" and case.demo_unpaid)
            role = case._close_role()
            allowed = self.env.user.has_group("refund_agent.group_refund_" + role)
            case.can_close = ready and allowed
            case.waiting_approver_close = ready and role == "manager" and not allowed
            case.can_choose_return = self.env.user.has_group("refund_agent.group_refund_intake")

    @api.model_create_multi
    def create(self, vals_list):
        protected = {"checking_payment", "customer_choice", "customer_feedback",
                     "demo_approver_id", "demo_confirmed_id", "agreed_offer_id",
                     "compensation_payment_id"} | CUSTOMER_FIELDS
        if not self.env.su and any(protected & v.keys() or any(self.env.context.get("default_" + k)
                                                            for k in protected) for v in vals_list):
            raise AccessError("Không đặt trước kết quả xử lý.")
        return super().create(vals_list)

    def write(self, vals):
        if {"return_channel", "outbound_tracking"} & vals.keys() and not self.env.su:
            if (not self.env.user.has_group("refund_agent.group_refund_intake")
                    or any(c.state not in ("paid", "inspected") or not c.has_rejected for c in self)):
                raise AccessError("Chỉ chọn bàn giao cho hàng bị từ chối trước khi đóng.")
        if not self.env.su and ({"checking_payment", "customer_choice", "customer_feedback"} | CUSTOMER_FIELDS) & vals.keys():
            raise AccessError("Không sửa trực tiếp phản hồi hoặc trạng thái đối soát.")
        if not self.env.su and {"demo_approver_id", "demo_confirmed_id", "agreed_offer_id",
                                "compensation_payment_id"} & vals.keys():
            raise AccessError("Không sửa trực tiếp xác nhận.")
        return super().write(vals)

    def _reset_after_correction(self, reason):
        super()._reset_after_correction(reason)
        self.write({"customer_choice": False, "customer_feedback": False,
                    "demo_confirmed_id": False, "demo_approver_id": False})

    def _demo_lock(self, state, role=None):
        self.ensure_one()
        if self.env.cr.dbname != DEMO_DATABASE:
            raise UserError("Chức năng mô phỏng chỉ dùng trong gocsetup_demo.")
        self.check_access("read")
        if role and not self.env.user.has_group("refund_agent.group_refund_" + role):
            raise AccessError("Thiếu quyền xử lý.")
        self.env.cr.execute("SELECT id FROM refund_case WHERE id=%s FOR UPDATE", [self.id])
        self.invalidate_recordset()
        row = self.current_assessment_id
        # Người duyệt, người chi không có quyền kho nên đọc phiếu nhận bằng quyền nội bộ.
        if (self.state != state or self.company_id != self.env.company
                # Đã bác yêu cầu hủy thì được xác nhận, duyệt lại; chi phải chờ Quản lý gỡ (C6).
                or self.cancel_hold == "requested" or (self.cancel_hold != "none" and state in ("approved", "paid"))
                or not row or row.case_version != self.version or row.case_id != self.id
                or self.return_picking_id.sudo().state != "done" or any(x.received_qty != x.requested_qty for x in self.line_ids)):
            raise UserError("Ticket đã thay đổi hoặc chưa hoàn tất kiểm hàng.")
        return row.sudo()

    def _customer_reply(self, assessment_id, choice, note):
        if choice not in ("review", "decline"):
            raise UserError("Phương án đã thay đổi, hãy tải lại.")
        # Khiếu nại được tới trước khi chi, kể cả khi đã đồng ý hoặc bị từ chối.
        state = "waiting_confirm" if choice == "decline" else self.state
        if state == "approved" and self.checking_payment:
            raise UserError("Cửa hàng đang kiểm tra kết quả chi, chưa nhận khiếu nại được.")
        if state == "approved" and self.cancel_hold != "none":
            raise UserError("Cửa hàng đang xử lý yêu cầu hủy của bạn, chưa nhận khiếu nại được.")
        if choice == "review" and not self._complaint_open():
            raise UserError("Yêu cầu này không còn khiếu nại được. Hãy tải lại trang.")
        row = self._demo_lock(state)
        if row.id != assessment_id:
            raise UserError("Phương án đã thay đổi, hãy tải lại.")
        if choice == "review" and self.complaint_count >= MAX_COMPLAINTS:
            raise UserError(f"Bạn đã khiếu nại đủ {MAX_COMPLAINTS} lần. "
                            "Hãy đồng ý với phương án hoặc nhận lại toàn bộ hàng.")
        note = (note or "").strip()
        if not note or len(note) > 500:
            raise UserError("Vui lòng nêu lý do trong 500 ký tự.")
        self.write({"customer_choice": choice, "customer_feedback": note,
                    "demo_confirmed_id": False, "demo_approver_id": False})
        if state != "inspected":
            self._transition_state(state, "inspected", reason=note, rule_code="D26")
        if choice == "review":
            self.complaint_count += 1
            self._log_event("customer_complaint", reason=f"Lần {self.complaint_count} · {note}", rule_code="D34")
            self.write({"current_assessment_id": False, "approved_assessment_id": False})
            self.line_ids.write({"inspected_at": False, "inspection_state": "not_inspected"})
            self._transition_state("inspected", "received", reason="Khách yêu cầu kiểm lại", rule_code="D26")

    def action_flow(self):
        # Bản demo mở form là đã điền sẵn, người dùng chỉ bấm xác nhận.
        action = super().action_flow()
        context = action.get("context", {})
        if context.get("default_step"):
            action["context"] = {**context, **self._demo_defaults(context["default_step"])}
        return action

    def _demo_photo(self) -> str:
        with file_open("itc_return_demo/static/sim_inspection.png", "rb") as image:
            return base64.b64encode(image.read()).decode()

    def _demo_defaults(self, step):
        if step == "reserve":
            chosen = self.env["stock.lot"]
            for line in self.line_ids:
                options = self._available_lots(line)
                if len(options) > line.requested_qty:
                    chosen |= options[:line.requested_qty]
            return {**self._pickup_defaults(), "default_selected_lots": chosen.ids}
        if step == "receive":
            serials = [code for line in self._pending_lines() for code in (line.reserved_serials or "").splitlines()]
            if not serials:
                return {}
            # Ảnh và ghi chú chỉ dùng khi chọn chuyển Quản lý.
            return {"default_serials": "\n".join(serials), "default_demo_prefill": True,
                    "default_serial_note": "Điền sẵn để demo, chưa đối chiếu trên hàng thật.",
                    "default_serial_photo": self._demo_photo()}
        if step == "inspect":
            reason = self.line_ids.filtered(lambda x: not x.inspected_at)[:1].reason_code
            condition = {"wrong_item": "giao_sai", "change_of_mind": "khong_loi"}.get(reason, "loi_nsx")
            values = {"default_condition": condition, "default_complete": True, "default_demo_prefill": True,
                      "default_seal": "intact" if condition == "khong_loi" else "broken",
                      "default_disposition": "stock" if condition == "khong_loi" else "fault",
                      "default_inspection_note": "Điền sẵn để demo, chưa kiểm hàng thật."}
            if condition == "loi_nsx":
                values["default_inspection_photo"] = self._demo_photo()
            return values
        return {}

    def _next_hint(self):
        if self._unproven_held():
            return "Kho không thấy lỗi. Quản lý từ chối, hoặc Kho sửa kết quả kiểm rồi Tiếp nhận tính lại."
        if self.checking_payment:
            return "Đối soát chứng từ chi trước khi chi lại."
        if self.state == "received" and self.customer_choice == "review":
            return "Khách yêu cầu xem xét lại. Kiểm lại hàng và ghi kết quả."
        if self.state == "inspected" and self._complaints_exhausted():
            return "Khách đã khiếu nại đủ 3 lần và không đồng ý. Trả lại hàng, rồi Quản lý bấm Đóng Ticket để hủy."
        if not self._next_step() and self._handoff_missing():
            return "Chọn cách trả lại hàng bị từ chối cho khách (gửi vận chuyển thì nhập mã vận đơn)."
        if self.state == "paid":
            return "Đóng Ticket để kết thúc."
        return super()._next_hint()

    def _next_step(self):
        if self.customer_choice == "decline" and self.state == "inspected":
            return False
        return super()._next_step()

    def _confirm_customer(self, assessment_id):
        row = self._demo_lock("waiting_confirm")
        self._verify_vouchers()
        if row.id != assessment_id or "bank_transfer" not in row.evidence["settlement"]["methods"]:
            raise UserError("Phương án đã thay đổi. Vui lòng kiểm tra lại.")
        self.write({"demo_confirmed_id": row.id, "agreed_offer_id": row.id, "customer_choice": "accept"})
        self._transition_state("waiting_confirm", "waiting_approval", reason="Khách đồng ý chuyển khoản trên portal", rule_code="D26")

    def action_demo_approve(self):
        row = self._demo_lock("waiting_approval", "manager")
        if row != self.demo_confirmed_id:
            raise UserError("Chưa có xác nhận cho đúng phương án.")
        row.with_env(self.env)._attach_to_case(self, approved=True)
        self.sudo().write({"demo_approver_id": self.env.uid})
        self.sudo()._transition_state("waiting_approval", "approved", rule_code="D28")
        return {"type": "ir.actions.client", "tag": "reload"}

    def action_open_reject(self) -> dict:
        self.ensure_one()
        return {
            "type": "ir.actions.act_window", "name": "Từ chối phương án",
            "res_model": "refund.approval.reject", "view_mode": "form", "target": "new",
            "context": {"default_case_id": self.id, "default_revision": self.version,
                        "default_assessment_id": self.current_assessment_id.id, "dialog_size": "medium"},
        }

    def _reject_approval(self, assessment, revision, reason):
        """Quản lý từ chối ở bước duyệt: không chi, hàng đã nhận phải trả lại rồi mới đóng."""
        row = self._demo_lock("waiting_approval", "manager")
        if row != assessment or revision != self.version:
            raise UserError("Phương án đã thay đổi. Mở lại Ticket.")
        reason = (reason or "").strip()
        if not reason or len(reason) > 500:
            raise UserError("Cần ghi lý do từ chối trong 500 ký tự.")
        result = self._rejection("Từ chối duyệt · " + reason, row)
        self._transition_state("waiting_approval", "inspected", reason=reason, rule_code="D28")
        self.sudo().write({"customer_choice": False, "customer_feedback": False, "demo_confirmed_id": False})
        result._attach_to_case(self)

    def _rejection(self, explanation, previous):
        """Bản đánh giá kết luận không hoàn, do Quản lý quyết định."""
        return self.env["refund.assessment"].sudo().create({
            "company_id": self.company_id.id, "case_id": self.id, "case_name": self.name,
            "case_version": self.version, "evaluated_at": fields.Datetime.now(),
            "route": "reject", "amount_status": "not_applicable", "explanation": explanation,
            "evidence": {"previous": previous.id, "collected": (previous.sudo().evidence or {}).get("collected"),
                         "settlement": {"total": 0, "methods": [], "approver": None}},
        })

    def _reject_unproven(self, revision, reason):
        """BR34: Kho chưa thấy lỗi, khách không bổ sung được bằng chứng thì Quản lý từ chối."""
        self.ensure_one()
        if self.env.cr.dbname != DEMO_DATABASE:
            raise UserError("Chức năng mô phỏng chỉ dùng trong gocsetup_demo.")
        if not self.env.user.has_group("refund_agent.group_refund_manager"):
            raise AccessError("Thiếu quyền xử lý.")
        self._lock_decision()
        if revision != self.version or self.cancel_hold != "none" or not self._fault_not_found():
            raise UserError("Ticket đã thay đổi. Mở lại Ticket.")
        reason = (reason or "").strip()
        if not reason or len(reason) > 500:
            raise UserError("Cần ghi lý do từ chối trong 500 ký tự.")
        result = self._rejection("Từ chối, thiếu bằng chứng lỗi · " + reason, self.current_assessment_id)
        self._log_event("manager_rejected", reason=reason, rule_code="D14")
        result._attach_to_case(self)

    def _allocations(self, amount):
        parts = self.current_assessment_id.sudo().evidence.get("parts", [])
        values = {p["line"]: p["amount"] for p in parts} if parts else {self.line_id.id: amount}
        if (set(values) != set(self.line_ids.ids) or sum(values.values()) != amount
                or any(v < 0 for v in values.values())):
            raise UserError("Cần tính lại tổng tiền từng dòng.")
        return [(x, values[x.id]) for x in self.line_ids if values[x.id]]

    def _check_balance(self, amount):
        line = self.line_id
        src = line.sale_line_id or line.pos_line_id
        order = src.order_id
        if line.sale_line_id:
            self.env.cr.execute("UPDATE sale_order SET id=id WHERE id=%s", [order.id])
        else:
            self.env.cr.execute("UPDATE pos_order SET id=id WHERE id=%s", [order.id])
        snap = read_order_snapshot(self.env["refund.order.source"]._session(),
                                   "sales" if line.sale_line_id else "pos", order.id)
        if (order.partner_id != self.partner_id or snap.total_collected_amount is None
                or snap.already_refunded_amount is None or snap.pending_refund_amount != 0
                or snap.total_collected_amount - snap.already_refunded_amount < amount):
            raise UserError("Cần đối chiếu số dư đơn.")
        self._verify_vouchers(snap)
        amounts = {x.id: v for x, v in self._allocations(amount)}
        for x in self.line_ids:
            source = x.sale_line_id or x.pos_line_id
            item = next((i for i in snap.lines if i.line_ref.line_id == source.id), None)
            if not item or item.held_qty < x.requested_qty:
                raise UserError("Số lượng giữ không khớp.")
            promo = self._line_evidence(x).get("promotion") or {}
            released = max(0, -(promo.get("adjustment") or 0))
            if x.id in amounts and (item.net_paid_amount is None or
                    item.net_paid_amount + released - sum(h.refund_amount for h in snap.refund_history
                                               if h.line_ref == item.line_ref) < amounts[x.id]):
                raise UserError("Cần đối chiếu số dư dòng bán.")
        if not amount and snap.total_collected_amount != 0:
            raise UserError("Đơn đã thu tiền, không thể đóng theo nhánh COD.")

    def _credit_sale(self, amount):
        line = self.line_ids.sale_line_id
        inv = line.invoice_lines.move_id.filtered(lambda m: m.move_type == "out_invoice" and m.state == "posted")
        if len(inv) != 1 or inv.payment_state != "paid":
            raise UserError("Cần đối chiếu hóa đơn và khoản thu gốc.")
        wizard = self.env["account.move.reversal"].with_context(
            active_model="account.move", active_ids=inv.ids
        ).create({"reason": self.name, "journal_id": inv.journal_id.id, "date": fields.Date.today()})
        credit = self.env["account.move"].browse(wizard.refund_moves()["res_id"])
        entries = credit.invoice_line_ids.filtered(lambda l: l.display_type == "product")
        remaining = entries
        for x, value in self._allocations(amount):
            chosen = entries.filtered(lambda l: l.sale_line_ids == x.sale_line_id)
            move = self._receipt_move(x)
            if len(chosen) != 1 or len(move) != 1:
                raise UserError("Chưa xác định được dòng hóa đơn gốc.")
            remaining -= chosen
            chosen.write({"quantity": x.requested_qty, "price_unit": value / x.requested_qty,
                          "discount": 0, "refund_stock_move_id": move.id})
        remaining.unlink()
        if credit.amount_total != amount:
            raise UserError("Giá trị chứng từ chưa khớp với tiền được duyệt.")
        credit.action_post()
        self.env["account.payment.register"].with_context(
            active_model="account.move", active_ids=credit.ids
        ).create({"payment_date": fields.Date.today()}).action_create_payments()
        payment = credit.matched_payment_ids | credit.reconciled_payment_ids
        if len(payment) != 1 or payment.state != "paid" or payment.amount != amount:
            raise UserError("Không xác nhận được thanh toán nội bộ.")
        self.write({"credit_id": credit.id, "payment_id": payment.id})

    def _credit_pos(self, amount):
        original = self.line_id.pos_line_id
        order = original.order_id
        session = _get_or_open_pos_session(self.env, order.config_id)
        refund = order._refund()
        remaining = refund.lines
        for x, value in self._allocations(amount):
            entry = refund.lines.filtered(lambda l: l.refunded_orderline_id == x.pos_line_id)
            entry.ensure_one()
            remaining -= entry
            entry.pack_lot_ids.filtered(lambda l: l.lot_name not in (x.reserved_serials or "").splitlines()).unlink()
            entry.write({"qty": -x.requested_qty, "price_unit": value / x.requested_qty, "discount": 0})
            entry._onchange_amount_line_all()
        remaining.unlink()
        refund._compute_prices()
        if refund.amount_total != -amount:
            raise UserError("Số tiền POS không khớp.")
        self._receipts().write({"pos_order_id": refund.id, "pos_session_id": session.id})
        method = session.config_id.payment_method_ids.filtered(lambda m: m.type == "bank" and not m.use_payment_terminal)[:1]
        if not method:
            raise UserError("Thiếu phương thức chuyển khoản nội bộ.")
        refund.add_payment({"pos_order_id": refund.id, "amount": -amount, "payment_method_id": method.id,
                            "payment_date": fields.Datetime.now()})
        refund.action_pos_order_paid()
        refund._create_order_picking()
        if refund.picking_ids != self._receipts() or refund.state not in ("paid", "done"):
            raise UserError("Cần kiểm tra lại phiếu hoàn POS.")
        self.pos_refund_id = refund

    def action_demo_pay(self):
        return self._post_payment(False)

    def action_demo_uncertain(self):
        return self._post_payment(True)

    def _transition_state(self, expected_state, new_state, *args, **kwargs):
        if self.checking_payment:
            raise UserError("Phải đối soát giao dịch trước khi chuyển trạng thái.")
        return super()._transition_state(expected_state, new_state, *args, **kwargs)

    def _payment_amounts(self, row):
        """D24/C7: chỉ tiền hàng được trừ vào số dư đơn gốc."""
        total = row.evidence["settlement"]["total"]
        self._check_payout_assessment(row.id, total)
        calculation = row.evidence.get("calculation", {})
        extra = calculation.get("extra_refund") or 0
        if (type(extra) is not int or not 0 <= extra < total or extra != self.extra_refund
                or row.route != "refund" or self.refund_approver_id != self.demo_approver_id
                or (extra and (len(self.line_ids) != 1 or not row.evidence.get("compensation_reason")))
                or (not row.evidence.get("parts") and calculation.get("refund_amount") != total - extra)):
            raise UserError("Tiền hàng và bồi thường không khớp phương án đã duyệt.")
        return total - extra, extra

    def _pay_compensation(self, amount):
        """Phiếu chi nội bộ độc lập, không phân bổ vào dòng bán hoặc hóa đơn."""
        journal = self.env["account.journal"].search([
            ("company_id", "=", self.company_id.id), ("type", "=", "bank"),
            ("currency_id", "in", [False, self.company_id.currency_id.id]),
        ])
        method = journal.outbound_payment_method_line_ids.filtered(
            lambda line: line.code == "manual"
        )[:1]
        if not method:
            raise UserError("Thiếu phương thức chi thủ công trong sổ ngân hàng.")
        payment = self.env["account.payment"].create({
            "payment_type": "outbound", "partner_type": "customer",
            "partner_id": self.partner_id.id, "amount": amount,
            "currency_id": self.company_id.currency_id.id,
            "journal_id": method.journal_id.id, "payment_method_line_id": method.id,
            "memo": f"Bồi thường {self.name} · {self.extra_refund_reason}",
        })
        payment.action_post()
        # Mô phỏng ngân hàng xác nhận phiếu thủ công trong database demo.
        if payment.state == "in_process":
            payment.action_validate()
        self.compensation_payment_id = payment
        self._check_compensation_payment(amount)
        self._log_event("compensation_issued", reason=f"{payment.name} · {amount}đ", rule_code="C7")

    def _check_compensation_payment(self, amount):
        payment = self.compensation_payment_id
        if not amount and not payment:
            return
        if (not payment or not amount or payment == self.payment_id
                or payment.state != "paid" or payment.payment_type != "outbound"
                or payment.partner_id != self.partner_id or payment.company_id != self.company_id
                or payment.currency_id != self.company_id.currency_id or payment.amount != amount):
            raise UserError("Cần đối chiếu phiếu chi bồi thường của Ticket.")

    def _post_payment(self, uncertain):
        row = self._demo_lock("approved", "payout")
        if self.checking_payment:
            raise UserError("Lần chi trước chưa rõ kết quả. Hãy đối soát chứng từ, không chi lại.")
        if self.credit_id or self.pos_refund_id or self.payment_id or self.compensation_payment_id:
            raise UserError("Ticket đã có chứng từ hoàn. Không chi lại.")
        if row != self.demo_confirmed_id or row != self.approved_assessment_id or not self.demo_approver_id:
            raise UserError("Phương án chưa được khách xác nhận và phê duyệt.")
        if self.demo_approver_id == self.env.user:
            raise UserError("Người chi phải khác người duyệt.")
        amount, extra = self._payment_amounts(row)
        case = self.sudo()
        case._check_balance(amount)
        # Không để lại chứng từ lẻ nếu bên gọi bắt lỗi rồi tiếp tục giao dịch.
        with self.env.cr.savepoint():
            if case.line_id.sale_line_id:
                case._credit_sale(amount)
            else:
                case._credit_pos(amount)
            if extra:
                case._pay_compensation(extra)
            if uncertain:
                case.checking_payment = True
                case._log_event("reconciling", reason="Mất phản hồi chi, khóa gửi lại", rule_code="D32")
            else:
                case._finish_payment()
        return {"type": "ir.actions.client", "tag": "reload"}

    def action_demo_reconcile(self):
        row = self._demo_lock("approved", "payout")
        if (not self.checking_payment or self.demo_approver_id == self.env.user
                or row != self.approved_assessment_id or row != self.demo_confirmed_id):
            raise UserError("Không có giao dịch phù hợp để đối soát.")
        case = self.sudo()
        amount, extra = self._payment_amounts(row)
        case._check_compensation_payment(extra)
        payment, pos = case.payment_id, case.pos_refund_id
        sales_ok = (payment and payment.state == "paid" and payment.amount == amount
                    and case.credit_id.state == "posted" and case.credit_id.amount_total == amount
                    and payment in (case.credit_id.matched_payment_ids | case.credit_id.reconciled_payment_ids))
        pos_ok = (pos and pos.state in ("paid", "done", "invoiced") and pos.amount_total == -amount
                  and sum(pos.payment_ids.mapped("amount")) == -amount)
        if not (sales_ok or pos_ok):
            raise UserError("Chứng từ chưa xác nhận đủ tiền. Tiếp tục giữ đối soát.")
        case.checking_payment = False
        case._finish_payment()
        return {"type": "ir.actions.client", "tag": "reload"}

    def action_correct_compensation(self) -> dict:
        self.ensure_one()
        self._check_correction()
        return {
            "type": "ir.actions.act_window", "name": "Sửa bồi thường trước khi chi",
            "res_model": "refund.compensation.edit", "view_mode": "form", "target": "new",
            "context": {"default_case_id": self.id, "default_revision": self.version,
                        "default_assessment_id": self.current_assessment_id.id,
                        "default_amount": self.extra_refund},
        }

    def _check_correction(self):
        self.check_access("write")
        if not self.env.user.has_group("refund_agent.group_refund_intake"):
            raise AccessError("Chỉ nhân viên tiếp nhận được đề nghị sửa bồi thường.")
        self._lock_decision()
        if (self.state not in ("waiting_confirm", "waiting_approval", "approved")
                or self.cancel_hold != "none" or self.checking_payment
                or self.credit_id or self.pos_refund_id or self.payment_id or self.compensation_payment_id
                or len(self.line_ids) != 1 or not self.current_assessment_id):
            raise UserError("Chỉ sửa trước khi chi, khi không có yêu cầu hủy hoặc đối soát.")

    def _finish_payment(self):
        self._transition_state("approved", "paid", reason="Đã đối chiếu chứng từ chi mô phỏng",
                               settlement=SettlementState(payout="succeeded"), rule_code="D32")
        return {"type": "ir.actions.client", "tag": "reload"}

    def _rejected_lines(self, row):
        parts = row.evidence.get("parts", [])
        ids = [p["line"] for p in parts if p["route"] == "reject"]
        if self.customer_choice == "decline" or row.route == "reject":
            return self.line_ids
        return self.line_ids.filtered(lambda x: x.id in ids)

    def _handoff_rejected(self, row):
        self._return_goods(self._rejected_lines(row))

    def _return_goods(self, rejected):
        """Lập phiếu xuất trả đúng món về cho khách."""
        if not rejected:
            return
        if not self.return_channel or (self.return_channel == "carrier" and not (self.outbound_tracking or "").strip()):
            raise UserError("Chọn cách bàn giao và nhập mã vận đơn nếu gửi hàng.")
        returned = self._receipts().move_ids.filtered(lambda m: m.origin_returned_move_id in
                                                      [self._outgoing(x) for x in rejected])
        if len(returned) != len(rejected) or returned.returned_move_ids.filtered(lambda m: m.state != "cancel"):
            raise UserError("Cần đối chiếu hàng bàn giao lại cho khách.")
        ref = self.outbound_tracking if self.return_channel == "carrier" else "Tại quầy"
        # Món bổ sung nằm ở phiếu nhập riêng nên mỗi phiếu nhập có một phiếu xuất trả.
        for receipt in returned.picking_id:
            moves = returned.filtered(lambda m: m.picking_id == receipt)
            wizard = self.env["stock.return.picking"].with_context(
                active_model="stock.picking", active_id=receipt.id, active_ids=receipt.ids,
            ).create({})
            for entry in wizard.product_return_moves:
                entry.quantity = entry.move_id.quantity if entry.move_id in moves else 0
            delivery = wizard._create_return()
            if delivery.move_ids.origin_returned_move_id != moves or delivery.location_dest_id.usage != "customer":
                raise UserError("Phiếu bàn giao hàng từ chối chưa khớp.")
            for move in delivery.move_ids:
                original = move.origin_returned_move_id
                move.quantity = original.quantity
                if move.move_line_ids.lot_id != original.move_line_ids.lot_id:
                    raise UserError("Cần đối chiếu sê-ri khi bàn giao hàng từ chối.")
                move.picked = True
            delivery.with_context(skip_sms=True, skip_backorder=True).button_validate()
            if delivery.state != "done":
                raise UserError("Chưa hoàn tất bàn giao lại hàng.")
            delivery.origin = f"{self.name} · {ref}"
            self._log_event("return_handoff", reason=f"{delivery.name} · {ref}", rule_code="D33")

    def action_demo_close(self):
        unpaid = self.state == "inspected"
        row = self._demo_lock("inspected" if unpaid else "paid")
        role = self._close_role()
        if not self.env.user.has_group("refund_agent.group_refund_" + role):
            raise AccessError("Cần Quản lý xác nhận trả lại hàng." if role == "manager" else "Thiếu quyền xử lý.")
        if unpaid:
            if role == "intake":
                if row.route != "unpaid":
                    raise UserError("Chưa xử lý xong đề xuất.")
                self.sudo()._check_balance(0)
        elif not (self.payment_id or self.pos_refund_id):
            raise UserError("Thiếu chứng từ chi.")
        if unpaid and self.cancel_hold == "withdrawn_hold":
            # Đóng mà không chi thì không còn khoản nào phải giữ.
            self.sudo().write({"cancel_hold": "none", "cancel_version": 0})
        # Khiếu nại đủ số lần mà vẫn không đồng ý: kết thúc là Đã hủy, không phải Đã đóng.
        end, reason = (("cancelled", "Hết lượt khiếu nại, đã trả lại hàng") if self._complaints_exhausted()
                       else ("closed", "Đã kiểm tra bàn giao và nghĩa vụ"))
        self.sudo()._handoff_rejected(row)
        self.sudo()._route_accepted(row)
        self.sudo()._transition_state(self.state, end, reason=reason,
                                     settlement=SettlementState(handoff_confirmed=True,
                                                                payout=None if unpaid else "succeeded"),
                                     rule_code="D33")
        return {"type": "ir.actions.client", "tag": "reload"}


    def _route_accepted(self, row):
        receipt = self.return_picking_id
        warehouse = receipt.picking_type_id.warehouse_id
        for line in self.line_ids - self._rejected_lines(row):
            if not line.disposition or (line.condition_code == "loi_nsx" and line.disposition == "stock"):
                raise UserError("Cần kiểm tra phân loại trước khi nhập kho.")
            dest = warehouse.lot_stock_id
            if line.disposition != "stock":
                label = dict(line._fields["disposition"].selection)[line.disposition]
                locations = self.env["stock.location"]
                dest = locations.search([("location_id", "=", warehouse.view_location_id.id),
                                         ("usage", "=", "internal"), ("name", "=", label),
                                         ("company_id", "=", self.company_id.id)], limit=1)
                if not dest:
                    dest = locations.create({"location_id": warehouse.view_location_id.id,
                                             "usage": "internal", "company_id": self.company_id.id,
                                             "name": label})
            origin = self._receipt_move(line)
            origin.ensure_one()
            for item in origin.move_line_ids:
                available = self.env["stock.quant"]._get_available_quantity(
                    item.product_id, item.location_dest_id, lot_id=item.lot_id, strict=True)
                if available < item.quantity:
                    raise UserError("Không đủ hàng ở khu chờ kiểm để điều chuyển.")
            if origin.quantity != line.received_qty or origin.state != "done":
                raise UserError("Chưa đủ hàng thực nhận.")
            vals = {"product_id": origin.product_id.id, "location_id": origin.location_dest_id.id,
                    "location_dest_id": dest.id}
            picking = self.env["stock.picking"].create({
                "picking_type_id": warehouse.int_type_id.id, "origin": self.name,
                "location_id": origin.location_dest_id.id, "location_dest_id": dest.id,
                "move_ids": [Command.create(dict(vals, product_uom=origin.product_uom.id,
                                                product_uom_qty=origin.quantity))],
            })
            picking.action_confirm()
            # Xác nhận phiếu có thể tự giữ hàng. Nhả ra trước khi ghi đúng dòng đã nhận,
            # nếu không số giữ còn sót và lần trả sau của cùng sản phẩm không đóng được.
            picking.do_unreserve()
            move = picking.move_ids
            move.move_line_ids = [Command.clear()] + [
                Command.create(dict(vals, product_uom_id=x.product_uom_id.id,
                                    quantity=x.quantity, lot_id=x.lot_id.id))
                for x in origin.move_line_ids
            ]
            move.picked = True
            picking.with_context(skip_sms=True, skip_backorder=True).button_validate()
            if picking.state != "done" or move.quantity != origin.quantity:
                raise UserError("Chưa chuyển đủ hàng khỏi khu chờ kiểm.")
            self._log_event("stock_disposition", reason=f"{picking.name} · {dest.display_name}", rule_code="D33")


class DemoFlow(models.TransientModel):
    _inherit = "refund.flow"

    demo_prefill = fields.Boolean(readonly=True)

    @api.onchange("serial_escalate")
    def _onchange_serial_escalate(self):
        # Sê-ri điền sẵn là đúng số đã giữ; khi báo Quản lý thì phải nhập theo hàng thật.
        if self.serial_escalate and self.demo_prefill:
            self.serials = False
            self.demo_prefill = False

    def _receive_note(self):
        if self.demo_prefill:
            return "Sê-ri điền sẵn để demo, chưa đọc trên hàng"
        return super()._receive_note()
