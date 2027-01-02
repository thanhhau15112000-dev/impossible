"""Việc khách tự làm trên trang trả hàng, và phần Quản lý xử lý yêu cầu hủy."""
import logging
import re
import unicodedata

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.addons.refund_agent.services.settlement import SettlementState
from odoo.addons.refund_agent.wizard.return_shipping import METHODS

_logger = logging.getLogger(__name__)

MAX_COMPLAINTS = 3
PICKUP_FIELDS = ("pickup_name", "pickup_phone", "pickup_address", "pickup_ward", "pickup_province")
# Chỉ trang khách và máy chủ ghi, nhân viên không sửa thay khách.
CUSTOMER_FIELDS = {"customer_return_method", *PICKUP_FIELDS, "complaint_count", "portal_request_key",
                   "cancel_reason", "cancel_answer", "evidence_added_at"}
HELD_STATES = ("inspected", "waiting_confirm", "waiting_approval", "approved")


def read_pickup(values: dict) -> dict:
    """Cách trả hàng khách chọn. GHN đến lấy thì phải đủ địa chỉ và số điện thoại."""
    method = values.get("return_method")
    if method not in dict(METHODS):
        raise UserError("Chọn cách trả hàng.")
    if method == "counter":
        return {"customer_return_method": method}
    pickup = {name: (values.get(name) or "").strip()[:200] for name in PICKUP_FIELDS}
    pickup["pickup_phone"] = re.sub(r"[\s.-]", "", pickup["pickup_phone"])
    if not all(pickup.values()):
        raise UserError("Nhập đủ tên, số điện thoại và địa chỉ để GHN đến lấy hàng.")
    if not re.fullmatch(r"(?:0|\+84)\d{9}", pickup["pickup_phone"]):
        raise UserError("Số điện thoại lấy hàng chưa đúng. Nhập số Việt Nam gồm 10 chữ số.")
    return {"customer_return_method": method, **pickup}


class CustomerRequest(models.Model):
    _inherit = "refund.case"

    customer_return_method = fields.Selection(METHODS, string="Khách muốn trả hàng bằng", readonly=True, copy=False)
    pickup_name = fields.Char(string="Người gửi", readonly=True, copy=False)
    pickup_phone = fields.Char(string="Điện thoại lấy hàng", readonly=True, copy=False)
    pickup_address = fields.Char(string="Số nhà, đường", readonly=True, copy=False)
    pickup_ward = fields.Char(string="Phường / xã", readonly=True, copy=False)
    pickup_province = fields.Char(string="Tỉnh / thành phố", readonly=True, copy=False)
    pickup_display = fields.Char(string="Địa chỉ lấy hàng", compute="_compute_pickup_display")
    complaint_count = fields.Integer(string="Số lần khiếu nại", readonly=True, copy=False)
    cancel_reason = fields.Text(string="Lý do khách xin hủy", readonly=True, copy=False)
    cancel_answer = fields.Text(string="Lý do không đồng ý hủy", readonly=True, copy=False)
    evidence_added_at = fields.Datetime(string="Lần gửi thêm ảnh gần nhất", readonly=True, copy=False)
    portal_request_key = fields.Char(readonly=True, copy=False)
    can_decide_cancel = fields.Boolean(compute="_compute_can_decide_cancel")
    _portal_request_unique = models.Constraint(
        "UNIQUE(partner_id, portal_request_key)", "Lần gửi này đã có Ticket.")

    @api.depends(*PICKUP_FIELDS)
    def _compute_pickup_display(self):
        for case in self:
            case.pickup_display = " · ".join(filter(None, [
                case.pickup_name, case.pickup_phone,
                ", ".join(filter(None, [case.pickup_address, case.pickup_ward, case.pickup_province]))]))

    @api.depends("state", "cancel_hold", "return_method", "shipping_status", "line_ids.received_qty",
                 "line_ids.serial_status", "return_picking_id")
    @api.depends_context("uid", "company")
    def _compute_can_decide_cancel(self):
        manager = self.env.user.has_group("refund_agent.group_refund_manager")
        for case in self:
            case.can_decide_cancel = (manager and case.cancel_hold == "requested"
                                      and case.company_id == self.env.company and case._cancel_ready())

    def _cancel_ready(self) -> bool:
        """Đủ điều kiện để Quản lý quyết định: hàng còn ở khách, hoặc kho đã nhận và kiểm xong."""
        return self._goods_with_customer() or self.state in HELD_STATES

    def _complaints_exhausted(self) -> bool:
        """Đã khiếu nại đủ số lần mà khách vẫn không đồng ý."""
        return self.customer_choice == "decline" and self.complaint_count >= MAX_COMPLAINTS

    def _cancel_pending(self) -> bool:
        """Yêu cầu hủy còn chờ xử lý. Ticket đã kết thúc vẫn giữ cancel_hold làm dấu vết."""
        return self.cancel_hold == "requested" and self.state not in ("paid", "closed", "cancelled")

    def _pickup_defaults(self) -> dict:
        """Điền sẵn cách trả khách đã chọn, tiếp nhận kiểm lại rồi mới đặt GHN."""
        if self.customer_return_method != "ghn":
            return {"default_method": "counter"}
        # Form đặt vận đơn chọn tỉnh từ danh sách, tên khách gõ khớp thì chọn sẵn.
        def plain(name):  # "TP Hồ Chí Minh", "Thành phố Hồ Chí Minh" và "Hồ Chí Minh" là một
            return re.sub(r"^(tp\.?|thành phố|tỉnh)\s*", "", unicodedata.normalize("NFC", name or "").strip().casefold())

        states = self.env["res.country.state"].search([("country_id.code", "=", "VN")])
        state = states.filtered(lambda s: plain(s.name) == plain(self.pickup_province))[:1]
        values = {"default_" + name: self[name] for name in PICKUP_FIELDS}
        if state:
            values.update(default_pickup_province_id=state.id, default_pickup_province=state.name)
        return {"default_method": "ghn", **values}

    def _evidence_open(self) -> bool:
        return self.state in ("verified", "waiting_return", "received", *HELD_STATES) and not (
            self.checking_payment or self.customer_choice == "decline")

    def _hold_from_portal(self, typed: dict[int, list[str]]) -> None:
        """FR17: khách gửi hợp lệ thì giữ hàng ngay. Người gọi đã kiểm đúng chủ đơn và số còn trả được.

        ``typed`` là sê-ri khách nhập theo id dòng bán, để trống được.
        """
        case = self.sudo()
        for line in case.line_ids:
            source = line.sale_line_id or line.pos_line_id
            if source.product_id.tracking != "serial":
                continue
            spare = case._available_lots(line).mapped("name")
            # Khách hay gõ chữ thường, nên đưa về đúng cách viết của mã trong kho trước khi đối chiếu.
            exact = {name.casefold(): name for name in spare}
            names = [name if name in spare else exact.get(name.casefold(), name)
                     for name in typed.get(source.id) or []]
            if names:
                if len(names) != line.requested_qty or len(set(names)) != len(names) or set(names) - set(spare):
                    raise UserError(f"{line.return_product}: sê-ri không đúng với đơn này. "
                                    f"Nhập đủ {line.requested_qty} mã hoặc để trống.")
            elif len(spare) == line.requested_qty:
                names = spare
            if names:
                line.write({"reserved_serials": "\n".join(names)})
        try:
            with self.env.cr.savepoint():
                case._prepare_receipt()
                if case.customer_return_method == "counter":
                    case.write({"return_method": "counter"})
                case._transition_state("verified", "waiting_return", rule_code="D31",
                                       reason="Khách gửi trên trang trả hàng")
        except UserError as error:
            # Ví dụ hàng giao nhiều đợt: giữ ở Đã xác minh để Tiếp nhận xử lý, không chặn khách gửi.
            _logger.info("Ticket %s chưa tự giữ hàng được: %s", case.name, error)

    def _needs_pickup_booking(self) -> bool:
        """Khách chọn GHN và hàng đã giữ, còn chờ Tiếp nhận đặt vận đơn."""
        return (self.state == "waiting_return" and self.customer_return_method == "ghn"
                and not self.return_method and not any(self.line_ids.mapped("received_qty"))
                and not self._serial_pending())

    def _fault_not_found(self) -> bool:
        row = self.current_assessment_id
        if row and row.route == "reject" and row.case_version == self.version:
            return False
        return self.state == "inspected" and any(
            line.reason_code == "damaged" and line.condition_code in ("khong_loi", "fault_not_reproduced")
            for line in self.line_ids)

    def _add_evidence(self, files) -> None:
        """Gắn ảnh, video của khách vào Ticket. Không đổi phiên bản vì chưa đổi kết quả kiểm."""
        self.env["ir.attachment"].create([
            {"name": name, "raw": data, "mimetype": kind, "res_model": self._name,
             "res_id": self.id, "public": False} for name, data, kind in files])

    def _complaint_open(self) -> bool:
        """Có phương án hoặc bị từ chối, và chưa chi."""
        row = self.current_assessment_id
        if not row or row.case_version != self.version or self.cancel_hold == "requested" or self.checking_payment:
            return False
        return (self.state in ("waiting_confirm", "waiting_approval")
                or (self.state == "approved" and self.cancel_hold == "none")
                or (self.state == "inspected" and row.route == "reject" and self.customer_choice != "decline"))

    def _customer_can_cancel(self) -> bool:
        return (self.cancel_hold != "requested"
                and self.state in ("draft", "verified", "waiting_return", "received", *HELD_STATES)
                # Hàng đang được trả lại thì không còn gì để hủy.
                and not (self.state == "inspected" and self.demo_unpaid))

    def _settlement_facts(self) -> SettlementState:
        return SettlementState(
            payout="reconciling" if self.checking_payment else None,
            shop_holds_item=any(self.line_ids.mapped("received_qty")),
            shipment_open=self.return_method == "ghn" and self.shipping_status not in ("cancelled", "delivered"),
            receiver_verified=self._has_customer_verification(),
        )

    def _customer_cancel(self, reason: str) -> None:
        """Khách xin hủy. Người gọi đã kiểm đúng chủ Ticket."""
        self._lock_decision()
        reason = (reason or "").strip()
        if self.cancel_hold == "requested" or self.state == "cancelled":
            return  # Bấm lại thì giữ nguyên kết quả đã ghi.
        if self.state in ("paid", "closed", "reopened"):
            raise UserError("Yêu cầu đã hoàn tiền hoặc đã kết thúc nên không hủy được.")
        if not self._customer_can_cancel():
            raise UserError("Yêu cầu này không hủy được lúc này. Hãy tải lại trang.")
        if not reason or len(reason) > 500:
            raise UserError("Nêu lý do hủy trong 500 ký tự.")
        if self.checking_payment:
            # Tiền có thể đã đi: chỉ ghi nhận, chờ đối soát (chính sách hủy, mục 1).
            self.write({"cancel_reason": reason, "cancel_answer": False})
            self._log_event("cancel_request", reason=reason, rule_code="K07")
            return
        self.write({"cancel_reason": reason, "cancel_answer": False})
        if self._goods_with_customer():
            self._transition_state(self.state, "cancelled", reason=f"Khách hủy · {reason}", rule_code="D31")
            return
        # Đang chờ món bổ sung thì bỏ món đó, để Quản lý quyết định được ngay với hàng đang giữ.
        self.sudo()._drop_waiting_lines(f"Khách xin hủy · {reason}")
        self._apply_cancel_decision("request", reason=reason, read_state=type(self)._settlement_facts,
                                    expected_version=self.version, owner_verified=True)

    def _check_cancel_decision(self, revision: int) -> None:
        if not self.env.user.has_group("refund_agent.group_refund_manager"):
            raise AccessError("Chỉ Quản lý được quyết định yêu cầu hủy.")
        self._lock_decision()
        if self.version != revision or not self.can_decide_cancel:
            raise UserError("Ticket đã thay đổi. Hãy tải lại trang.")

    def _accept_cancel(self, channel: str | bool, tracking: str | bool) -> None:
        case = self.sudo()
        held = any(case.line_ids.mapped("received_qty"))
        facts = case._settlement_facts()
        if held:
            case.write({"return_channel": channel, "outbound_tracking": tracking})
            case._return_goods(case.line_ids)
        case._transition_state(case.state, "cancelled", reason=f"Đồng ý hủy · {case.cancel_reason}", rule_code="K07",
                               settlement=SettlementState(
                                   cancel_hold="requested", cancel_version=case.cancel_version,
                                   previously_approved=case.previously_approved or bool(case.approved_assessment_id),
                                   shipment_open=facts.shipment_open, handoff_confirmed=held))

    def _refuse_cancel(self, reason: str) -> None:
        if not any(self.line_ids.mapped("received_qty")):
            raise UserError("Khách còn giữ hàng nên chỉ có thể đồng ý hủy.")
        self._apply_cancel_decision("withdraw", reason=reason, read_state=type(self)._settlement_facts,
                                    expected_version=self.version)
        case = self.sudo()
        case._reset_after_correction(f"Không đồng ý hủy · {reason}")
        case.write({"cancel_answer": reason})

    def action_decide_cancel(self) -> dict:
        self.ensure_one()
        self._check_cancel_decision(self.version)
        return {
            "type": "ir.actions.act_window", "name": "Xử lý yêu cầu hủy",
            "res_model": "refund.cancel.decision", "view_mode": "form", "target": "new",
            "context": {"default_case_id": self.id, "default_revision": self.version, "dialog_size": "medium"},
        }

    def action_release_cancel_hold(self) -> dict:
        """C6: gỡ giữ là bước riêng của Quản lý, sau khi khách xác nhận và duyệt lại."""
        self.ensure_one()
        self._lock_decision()
        self._apply_cancel_decision(
            "release", reason="Khách đã xác nhận và Quản lý đã duyệt lại", read_state=type(self)._settlement_facts,
            expected_version=self.version, confirmed_assessment_id=self.demo_confirmed_id.id)
        return {"type": "ir.actions.client", "tag": "reload"}

    def _next_step(self):
        step = "reserve" if self._needs_pickup_booking() else super()._next_step()
        return False if step and self._cancel_blocks(step) else step

    def _turn_role(self):
        if self._cancel_pending() and not self._next_step():
            return "manager"
        if self.cancel_hold == "withdrawn_hold" and self.state == "approved":
            return "manager"
        return super()._turn_role()

    def _next_hint(self):
        if self._cancel_pending():
            if self._cancel_ready():
                return "Khách xin hủy. Quản lý đồng ý hoặc không đồng ý hủy."
            if self._next_step() == "shipping":
                return "Khách xin hủy. Hủy vận đơn nếu chưa lấy hàng, đã lấy thì chờ hàng về kho."
            return "Khách xin hủy. Nhận và kiểm hàng để Quản lý trả lại khách."
        if self.cancel_hold == "withdrawn_hold" and self.state == "approved":
            return "Quản lý gỡ tạm dừng chi để Kế toán chi."
        if self.state == "inspected" and self.evidence_added_at and self.evidence_added_at >= max(
                self.line_ids.filtered("inspected_at").mapped("inspected_at"), default=self.evidence_added_at):
            return "Khách gửi thêm ảnh, video. Xem lại rồi yêu cầu Kho kiểm lại nếu cần."
        return super()._next_hint()


class CancelDecision(models.TransientModel):
    _name = "refund.cancel.decision"
    _description = "Xử lý yêu cầu hủy"

    case_id = fields.Many2one("refund.case", string="Ticket", required=True, readonly=True)
    revision = fields.Integer(required=True, readonly=True)
    cancel_reason = fields.Text(related="case_id.cancel_reason")
    goods_held = fields.Boolean(compute="_compute_goods_held")
    decision = fields.Selection([("accept", "Đồng ý hủy"), ("refuse", "Không đồng ý hủy")],
                                string="Quyết định", required=True, default="accept")
    return_channel = fields.Selection([("counter", "Khách đến lấy"), ("carrier", "Gửi qua vận chuyển")],
                                      string="Cách trả lại hàng")
    outbound_tracking = fields.Char(string="Mã vận đơn gửi lại")
    note = fields.Text(string="Lý do không đồng ý")

    @api.depends("case_id")
    def _compute_goods_held(self):
        for row in self:
            row.goods_held = any(row.case_id.line_ids.mapped("received_qty"))

    def action_apply(self) -> dict:
        self.ensure_one()
        case = self.case_id
        case._check_cancel_decision(self.revision)
        if self.decision == "accept":
            case._accept_cancel(self.return_channel, (self.outbound_tracking or "").strip() or False)
        else:
            note = (self.note or "").strip()
            if not note:
                raise UserError("Cần ghi lý do không đồng ý để báo khách.")
            case._refuse_cancel(note)
        return {"type": "ir.actions.client", "tag": "reload"}
