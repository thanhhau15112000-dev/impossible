"""Truy vết từ lần giao gốc đến vị trí chờ kiểm, tách khỏi tồn bán được."""
from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import UserError

# Chỉ bước nhận hàng của Ticket mang dấu này; RPC không truyền được một object.
_RECEIPT = object()

# Bước cần vai trò riêng; người khác đọc phiếu chỉ cần biết đang chờ ai.
_WAITING = {
    "shipping": ("refund_agent.group_refund_intake", "Chờ nhân viên tiếp nhận cập nhật vận đơn."),
    "receive": ("refund_agent.group_refund_inspection", "Chờ kho nhận hàng."),
    "inspect": ("refund_agent.group_refund_inspection", "Chờ kho kiểm hàng."),
    "serial": ("refund_agent.group_refund_manager", "Chờ Quản lý xác minh sê-ri."),
}


class ReturnProduct(models.Model):
    _inherit = "product.product"

    return_length = fields.Integer(string="Dài kiện (cm)")
    return_width = fields.Integer(string="Rộng kiện (cm)")
    return_height = fields.Integer(string="Cao kiện (cm)")


class ReturnStock(models.Model):
    _inherit = "refund.case"

    return_picking_id = fields.Many2one("stock.picking", string="Phiếu nhập trả", copy=False,
                                        readonly=True, ondelete="restrict", check_company=True)
    credit_id = fields.Many2one("account.move", string="Chứng từ giảm trừ", copy=False,
                                readonly=True, ondelete="restrict", check_company=True)
    payment_id = fields.Many2one("account.payment", string="Thanh toán hoàn", copy=False,
                                 readonly=True, ondelete="restrict", check_company=True)
    pos_refund_id = fields.Many2one("pos.order", string="Đơn POS hoàn", copy=False,
                                    readonly=True, ondelete="restrict", check_company=True)
    added_picking_ids = fields.Many2many(
        "stock.picking", "refund_case_added_picking_rel", "case_id", "picking_id",
        string="Phiếu nhập món bổ sung", copy=False, readonly=True)
    _unique_receipt = models.Constraint("UNIQUE(return_picking_id)", "Phiếu đã thuộc Ticket khác.")

    def _outgoing(self, line=None):
        self.ensure_one()
        line = line or self.line_id
        source = line.sale_line_id or line.pos_line_id
        moves = source.move_ids if line.sale_line_id else source.order_id.picking_ids.move_ids
        return moves.filtered(lambda m: m.company_id == self.company_id and m.state == "done"
                              and m.product_id == source.product_id and not m.origin_returned_move_id
                              and m.location_dest_id.usage == "customer")

    def _receipts(self):
        """Phiếu nhập trả gốc và phiếu của các món bổ sung."""
        self.ensure_one()
        return self.return_picking_id | self._added_receipts()

    def _added_receipts(self):
        # Vai không có quyền kho vẫn mở được Ticket; quyền trên phiếu giữ như phiếu nhập gốc.
        return self.sudo().added_picking_ids.sudo(self.env.su)

    def _pending_receipt(self):
        """Phiếu kho đang phải nhận."""
        self.ensure_one()
        return self._added_receipts().filtered(lambda p: p.sudo().state != "done")[:1] or self.return_picking_id

    def _pending_lines(self):
        """Dòng kho chưa nhận. Đã nhận hết thì là mọi dòng."""
        self.ensure_one()
        return self.line_ids.filtered(lambda x: not x.received_qty) or self.line_ids

    def _receipt_move(self, line):
        """Dòng nhập trả của một sản phẩm trên phiếu do chính Ticket lập."""
        self.ensure_one()
        return self._receipts().move_ids.filtered(lambda m: m.origin_returned_move_id == self._outgoing(line))

    def _available_lots(self, line=None):
        self.ensure_one()
        line = line or self.line_id
        source = line.sale_line_id or line.pos_line_id
        if not source or source.product_id.tracking != "serial":
            return self.env["stock.lot"]
        moves = self._outgoing(line)
        lots = moves.move_line_ids.lot_id - moves.returned_move_ids.filtered(
            lambda m: m.state == "done" and not m.returned_move_ids.filtered(lambda r: r.state == "done")
        ).move_line_ids.lot_id
        if line.pos_line_id:
            sold = set(source.pack_lot_ids.mapped("lot_name"))
            lots = lots.filtered(lambda lot: lot.name in sold)
        used = self._serial_holders(line)
        return lots.filtered(lambda lot: lot.name not in used)

    def _serial_holders(self, line):
        """Sê-ri của dòng bán đang thuộc Ticket khác, kèm Ticket đó.

        Không cần xét đơn khác: Odoo không cho giao một sê-ri đang ở chỗ khách.
        """
        self.ensure_one()
        source = line.sale_line_id or line.pos_line_id
        holders = {}
        for row in self.env["refund.case.line"].sudo().search([
            ("id", "!=", line.id), ("reserved_serials", "!=", False),
            ("sale_line_id" if line.sale_line_id else "pos_line_id", "=", source.id),
            ("case_id.state", "not in", ["draft", "verified", "cancelled"]),
        ]):
            case = row.case_id
            if case.state != "closed" or not case.return_picking_id:
                holders.update(dict.fromkeys(row.reserved_serials.splitlines(), case))
        return holders

    def _taken_serials(self, line, lots):
        """Câu báo sê-ri nào đang thuộc Ticket nào, hoặc chuỗi rỗng."""
        holders = self._serial_holders(line)
        return "\n".join(f"Sê-ri {lot.name} đang thuộc Ticket {holders[lot.name].name}."
                         for lot in lots if lot.name in holders)

    def _prepare_receipt(self, added=None):
        """Lập phiếu nhập trả. ``added`` là các dòng bổ sung sau khi đã có phiếu đầu."""
        self.ensure_one()
        if added is None and self.return_picking_id:
            raise UserError("Ticket đã có phiếu nhập trả.")
        quantities = {}
        for line in self.line_ids if added is None else added:
            origin = self._outgoing(line)
            if len(origin) != 1 or origin.id in quantities:
                raise UserError("Cần xác định duy nhất một dòng xuất cho từng sản phẩm.")
            quantities[origin.id] = line.requested_qty
        if len(self.env["stock.move"].browse(list(quantities)).picking_id) != 1:
            raise UserError("Các sản phẩm giao khác đợt cần lập phiếu trả riêng.")
        wizard = self.env["stock.return.picking"].with_context(
            active_model="stock.picking", active_id=origin.picking_id.id,
            active_ids=origin.picking_id.ids,
        ).create({})
        for row in wizard.product_return_moves:
            row.quantity = quantities.get(row.move_id.id, 0)
        receipt = wizard._create_return()
        if set(receipt.move_ids.origin_returned_move_id.ids) != set(quantities):
            raise UserError("Phiếu trả không khớp với dòng đã bán.")
        warehouse = origin.picking_id.picking_type_id.warehouse_id
        if not warehouse:
            raise UserError("Chưa xác định được kho nhận.")
        location = self.env["stock.location"].search([
            ("location_id", "=", warehouse.view_location_id.id),
            ("name", "=", "Chờ kiểm hàng trả"), ("usage", "=", "internal"),
        ], limit=1)
        if not location:
            location = self.env["stock.location"].create({
                "name": "Chờ kiểm hàng trả", "location_id": warehouse.view_location_id.id,
                "company_id": self.company_id.id, "usage": "internal",
            })
        receipt.write({"location_dest_id": location.id, "origin": f"{self.name} / {origin.picking_id.name}"})
        receipt.move_ids.location_dest_id = location
        if added is None:
            self.return_picking_id = receipt
        else:
            self.added_picking_ids = [fields.Command.link(receipt.id)]
        self._log_event("return_picking", reason=receipt.name, rule_code="D17")

    def _validate_receipt(self):
        self.ensure_one()
        lines = self._pending_lines()
        picking = self._pending_receipt()
        if not picking:
            self._prepare_receipt()
            picking = self.return_picking_id
        if len(picking.move_ids) != len(lines) or picking.state == "cancel":
            raise UserError("Kiểm tra lại phiếu nhập trả.")
        for line in lines:
            move = picking.move_ids.filtered(lambda m: m.origin_returned_move_id == self._outgoing(line))
            if len(move) != 1 or move.product_uom_qty != line.requested_qty:
                raise UserError("Cần đối chiếu phiếu nhập trả gốc.")
            serials = (line.reserved_serials or "").splitlines()
            if picking.state == "done":
                continue
            if serials:
                lots = move.origin_returned_move_id.move_line_ids.lot_id.filtered(lambda l: l.name in serials)
                if len(lots) != len(serials):
                    raise UserError("Sê-ri không khớp phiếu xuất.")
                move.move_line_ids = [fields.Command.clear()] + [
                    fields.Command.create(dict(product_id=move.product_id.id, product_uom_id=move.product_uom.id,
                                               location_id=move.location_id.id, location_dest_id=move.location_dest_id.id,
                                               quantity=1, lot_id=lot.id)) for lot in lots
                ]
            else:
                move.quantity = line.requested_qty
            move.picked = True
        if picking.state != "done":
            picking.with_context(skip_sms=True, skip_backorder=True, refund_receipt=_RECEIPT).button_validate()
        for line in lines:
            move = picking.move_ids.filtered(lambda m: m.origin_returned_move_id == self._outgoing(line))
            if (picking.state != "done" or move.quantity != line.requested_qty
                    or sorted(move.move_line_ids.lot_id.mapped("name")) != sorted((line.reserved_serials or "").splitlines())):
                raise UserError("Kho chưa xác nhận đủ số lượng và sê-ri.")


class ReturnReceipt(models.Model):
    """Phiếu nhập trả dẫn nhân viên về đúng Ticket để làm bước tiếp."""

    _inherit = "stock.picking"

    refund_case_id = fields.Many2one("refund.case", string="Ticket hoàn tiền", compute="_refund_guide")
    refund_guide = fields.Html(compute="_refund_guide")
    refund_next_step = fields.Char(compute="_refund_guide")
    refund_ship_mode = fields.Char(compute="_refund_guide")
    refund_ship_status = fields.Char(compute="_refund_guide")
    refund_ship_ghn_status = fields.Char(compute="_refund_guide")

    def _action_done(self):
        # Nhận thẳng trên phiếu sẽ bỏ qua đối chiếu sê-ri và làm Ticket lệch với kho.
        if self.env.context.get("refund_receipt") is not _RECEIPT and self.env["refund.case"].sudo().search_count(
                ["|", ("return_picking_id", "in", self.ids), ("added_picking_ids", "in", self.ids)], limit=1):
            raise UserError("Phiếu này thuộc Ticket hoàn tiền. Cần nhận hàng trên Ticket để đối chiếu sê-ri.")
        return super()._action_done()

    @api.depends("state")
    @api.depends_context("uid")
    def _refund_guide(self):
        cases = self.env["refund.case"]
        for picking in self:
            # Nhân viên kho không có quyền Ticket vẫn mở được phiếu như bình thường.
            case = cases.has_access("read") and cases.search(
                ["|", ("return_picking_id", "=", picking.id), ("added_picking_ids", "=", picking.id)], limit=1)
            picking.refund_case_id = case or False
            picking.refund_guide = picking.refund_next_step = False
            picking.refund_ship_mode = picking.refund_ship_status = picking.refund_ship_ghn_status = False
            if not case:
                continue
            # Chỉ lấy tên bước; quyền xem Ticket đã kiểm ở trên.
            step = picking.refund_next_step = case.sudo()._next_step()
            if step == "shipping":
                picking.refund_ship_mode = case.sudo().shipping_mode
                picking.refund_ship_status = case.sudo().shipping_status
                picking.refund_ship_ghn_status = case.sudo().shipping_ghn_label
            picking.refund_guide = picking._refund_guide_html(case, step)

    def _refund_guide_html(self, case, step):
        """Việc đã xong, việc còn lại và thao tác cần làm ngay trên phiếu nhập trả."""
        group, waiting = _WAITING.get(step, (None, None))
        if not group or self.env.user.has_group(group):
            waiting = None
        returned = self.sudo().move_ids.origin_returned_move_id
        got = case.sudo().line_ids.filtered(lambda x: x.received_qty and case.sudo()._outgoing(x) in returned)
        if got:
            count = sum(got.mapped("received_qty"))
            hint = case.sudo()._next_hint()
            todo = Markup(" Tiếp theo: %s") % (hint[0].lower() + hint[1:]) if hint else ""
            if waiting:
                todo = Markup(" %s") % waiting
            return Markup('<div class="fw-bold">✓ Đã nhận %s sản phẩm.%s</div>') % (count, todo)
        parts = []
        if case.return_method == "ghn":
            status = dict(case._fields["shipping_status"]._description_selection(self.env)).get(case.shipping_status)
            delivered = case.shipping_status == "delivered"
            label = Markup("Vận đơn giao về kho")
            if not delivered:
                label += Markup(" (hiện: <b>%s</b>)") % (status or "chưa có")
            parts.append((delivered, label))
        parts.append((False, Markup("Xác nhận nhận hàng, đối chiếu số lượng và sê-ri")))
        rows = Markup("").join(
            Markup('<li class="%s">%s %s. %s</li>') % (
                "text-success" if done else "", "✓" if done else "○", number, label)
            for number, (done, label) in enumerate(parts, 1))
        sync = "Cập nhật từ GHN" if case.sudo().shipping_mode == "sandbox" else "nút Mô phỏng"
        action = {"shipping": f"Bấm {sync} cho đến khi bước 1 có dấu ✓.",
                  "receive": "Bấm Xác nhận nhận hàng rồi nhập số sê-ri trên hàng."}.get(step) or case.sudo()._next_hint()
        note = Markup('<div class="text-muted">Phiếu kho đã Done nhưng Ticket chưa ghi nhận hàng.</div>') if self.state == "done" else ""
        todo = Markup("<div>%s</div>") % waiting if waiting else Markup("<div><b>Việc cần làm:</b> %s</div>") % (action or "")
        return Markup('<div class="fw-bold">Chưa nhận xong: còn %s bước</div><ul class="list-unstyled mb-1">%s</ul>%s%s') % (
            sum(not done for done, _ in parts), rows, todo, note)

    def action_receive_refund(self):
        self.ensure_one()
        return self.refund_case_id.action_flow()

    def action_sync_refund_shipping(self):
        self.ensure_one()
        return self.refund_case_id.action_shipping_sync()

    def action_cancel_refund_shipping(self):
        self.ensure_one()
        return self.refund_case_id.action_shipping_cancel()

    def action_open_refund_case(self):
        self.ensure_one()
        return {"type": "ir.actions.act_window", "res_model": "refund.case",
                "res_id": self.refund_case_id.id, "views": [(False, "form")]}
