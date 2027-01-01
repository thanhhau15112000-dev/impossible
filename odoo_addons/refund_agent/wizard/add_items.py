"""Nhóm ưu đãi phải trả đủ (D21a): Tiếp nhận thêm món còn thiếu hoặc kết thúc không hoàn."""
from odoo import Command, api, fields, models
from odoo.exceptions import AccessError, UserError

from ..models.refund_case_line import _ADD_LINES
from ..services import read_order_snapshot
from ..services.ticket_intake import available_quantity
from .return_flow import lock_source_lines


class AddItemsCase(models.Model):
    _inherit = "refund.case"

    can_add_missing = fields.Boolean(compute="_incomplete_actions")
    can_end_incomplete = fields.Boolean(compute="_incomplete_actions")

    @api.depends("state", "version", "cancel_hold", "current_assessment_id", "added_picking_ids",
                 "line_ids.received_qty")
    @api.depends_context("uid", "company")
    def _incomplete_actions(self):
        for case in self:
            allowed = (self.env.user.has_group("refund_agent.group_refund_intake")
                       and case.company_id == self.env.company and case.cancel_hold != "requested")
            missing = case._missing_ids() if allowed else []
            case.can_add_missing = bool(set(missing) - set(case._source_lines().ids))
            case.can_end_incomplete = bool(missing) or (
                allowed and case.state == "waiting_return" and bool(case._waiting_added()))

    def _source_lines(self):
        self.ensure_one()
        return self.line_ids.sale_line_id or self.line_ids.pos_line_id

    def _missing_ids(self) -> list[int]:
        """Id dòng bán mà bản tính hiện tại báo phải trả thêm."""
        self.ensure_one()
        row = self.current_assessment_id.sudo()
        if self.state != "inspected" or not row or row.case_version != self.version:
            return []
        return sorted({
            item["line_id"]
            for facts in self._assessment_facts().values()
            if facts.get("calculation", {}).get("blocked_reason") == "full_group"
            for item in facts["calculation"].get("missing_items") or []
        })

    def _waiting_added(self):
        """Phiếu nhận món bổ sung mà kho chưa nhận."""
        self.ensure_one()
        return self.sudo().added_picking_ids.filtered(lambda p: p.state != "done")

    def _check_intake(self, revision: int) -> None:
        self.ensure_one()
        self.check_access("write")
        if not self.env.user.has_group("refund_agent.group_refund_intake"):
            raise AccessError("Chỉ nhân viên tiếp nhận được xử lý món còn thiếu.")
        self._lock_decision()
        if self.version != revision or self.cancel_hold == "requested":
            raise UserError("Hồ sơ đã thay đổi hoặc đang chờ hủy. Hãy tải lại Ticket.")

    def _order_items(self):
        """Đọc lại đơn gốc của Ticket. Trả kênh, đơn và các dòng theo id."""
        self.ensure_one()
        source = self._source_lines()[:1]
        channel = "sales" if self.line_ids.sale_line_id else "pos"
        snapshot = read_order_snapshot(self.env["refund.order.source"]._session(), channel, source.order_id.id)
        return channel, source.order_id, {x.line_ref.line_id: x for x in snapshot.lines}

    def _add_missing(self, ids, revision: int) -> None:
        self._check_intake(revision)
        missing = set(self._missing_ids())
        if not missing:
            raise UserError("Chỉ thêm món khi Ticket đang thiếu món của nhóm ưu đãi.")
        ids = set(ids)
        if not ids:
            raise UserError("Chọn ít nhất một món khách mang thêm.")
        channel = "sales" if self.line_ids.sale_line_id else "pos"
        field = "sale_line_id" if channel == "sales" else "pos_line_id"
        lock_source_lines(self.env.cr, channel, sorted(ids))
        items = self._order_items()[2]
        if ids - items.keys():
            raise UserError("Món không thuộc đơn của Ticket.")
        if ids & set(self._source_lines().ids):
            raise UserError("Món đã có trong Ticket.")
        other = self.env["refund.case.line"].sudo().search([
            (field, "in", list(ids)), ("case_id", "!=", self.id),
            ("case_id.state", "not in", ["draft", "cancelled", "closed"]),
        ], limit=1)
        if other:
            raise UserError(f"{other.return_product} đang thuộc Ticket {other.case_id.name}.")
        if ids - missing:
            raise UserError("Món không thuộc nhóm ưu đãi còn thiếu.")
        values = []
        for ident in sorted(ids):
            quantity = available_quantity(items[ident])
            if quantity <= 0:
                raise UserError(f"{items[ident].product_name} không còn số lượng được trả.")
            values.append({"case_id": self.id, field: ident, "requested_qty": quantity,
                           "reason_code": self.line_id.reason_code})
        lines = self.env["refund.case.line"].sudo().with_context(refund_add_lines=_ADD_LINES).create(values)
        case = self.sudo()
        for line in lines:
            if (line.sale_line_id or line.pos_line_id).product_id.tracking != "serial":
                continue
            lots = case._available_lots(line)
            if len(lots) != line.requested_qty:
                raise UserError("Sê-ri còn được trả không khớp số lượng. Cần đối chiếu phiếu xuất.")
            line.write({"reserved_serials": "\n".join(lots.mapped("name"))})
        case._prepare_receipt(lines)
        names = ", ".join(lines.mapped("return_product"))
        self._transition_state("inspected", "waiting_return", reason=f"Thêm món còn thiếu: {names}",
                               rule_code="D21a")

    def _drop_waiting_lines(self, reason: str) -> None:
        """Bỏ món bổ sung khách không mang tới, Ticket quay về Đã kiểm hàng. Người gọi đã kiểm quyền."""
        self.ensure_one()
        case = self.sudo()
        waiting = case._waiting_added()
        if not waiting:
            return
        lines = case.line_ids.filtered(lambda x: not x.received_qty)
        waiting.action_cancel()
        case.added_picking_ids = [Command.unlink(picking.id) for picking in waiting]
        lines.unlink()
        case._transition_state("waiting_return", "inspected", reason=reason, rule_code="D21a")

    def _end_incomplete(self, reason: str, revision: int) -> None:
        """Khách không trả đủ: không hoàn, sau đó trả hàng và đóng như Ticket bị từ chối."""
        self._check_intake(revision)
        if not self.can_end_incomplete:
            raise UserError("Ticket không ở trạng thái thiếu món.")
        reason = (reason or "").strip()
        if not reason:
            raise UserError("Cần ghi lý do.")
        # Bản tính mới nhất: khi đang chờ món bổ sung, Ticket không còn gắn bản hiện hành.
        previous = self.env["refund.assessment"].sudo().search(
            [("case_id", "=", self.id), ("company_id", "=", self.company_id.id)], limit=1)
        self._drop_waiting_lines(f"Khách không trả đủ · {reason}")
        result = self.env["refund.assessment"].sudo().create({
            "company_id": self.company_id.id, "case_id": self.id, "case_name": self.name,
            "case_version": self.version, "evaluated_at": fields.Datetime.now(),
            "route": "reject", "amount_status": "not_applicable",
            "explanation": "Khách không trả đủ nhóm ưu đãi · " + reason,
            "evidence": {"previous": previous.id, "collected": previous.evidence.get("collected"),
                         "settlement": {"total": 0, "methods": [], "approver": None}},
        })
        result.with_env(self.env)._attach_to_case(self)

    def action_add_missing(self) -> dict:
        self.ensure_one()
        if not self.can_add_missing:
            raise UserError("Ticket không còn món nào để thêm.")
        items = self._order_items()[2]
        rows = [Command.create({"source_id": ident, "product": items[ident].product_name,
                                "quantity": available_quantity(items[ident]), "selected": True})
                for ident in self._missing_ids() if ident not in self._source_lines().ids]
        return self._open_incomplete("add", "Thêm món còn thiếu", rows)

    def action_end_incomplete(self) -> dict:
        self.ensure_one()
        if not self.can_end_incomplete:
            raise UserError("Ticket không ở trạng thái thiếu món.")
        return self._open_incomplete("end", "Khách không trả đủ", [])

    def _open_incomplete(self, mode: str, title: str, rows: list) -> dict:
        wizard = self.env["refund.add.items"].create(
            {"case_id": self.id, "revision": self.version, "mode": mode, "line_ids": rows})
        return {"type": "ir.actions.act_window", "name": title, "res_model": wizard._name,
                "res_id": wizard.id, "view_mode": "form", "target": "new",
                "context": {"dialog_size": "medium"}}


class AddItems(models.TransientModel):
    _name = "refund.add.items"
    _description = "Món còn thiếu của Ticket"

    case_id = fields.Many2one("refund.case", required=True, readonly=True, ondelete="cascade")
    revision = fields.Integer(readonly=True)
    mode = fields.Selection([("add", "Thêm món"), ("end", "Khách không trả đủ")], required=True, readonly=True)
    line_ids = fields.One2many("refund.add.items.line", "wizard_id", string="Món còn thiếu")
    reason = fields.Text(string="Lý do")

    def action_apply(self) -> dict:
        self.ensure_one()
        if self.mode == "add":
            self.case_id._add_missing(self.line_ids.filtered("selected").mapped("source_id"), self.revision)
        else:
            self.case_id._end_incomplete(self.reason, self.revision)
        return {"type": "ir.actions.client", "tag": "reload"}


class AddItemsLine(models.TransientModel):
    _name = "refund.add.items.line"
    _description = "Món còn thiếu"

    wizard_id = fields.Many2one("refund.add.items", required=True, ondelete="cascade")
    source_id = fields.Integer(readonly=True)
    product = fields.Char(string="Sản phẩm", readonly=True)
    quantity = fields.Integer(string="Số lượng", readonly=True)
    selected = fields.Boolean(string="Mang tới")
