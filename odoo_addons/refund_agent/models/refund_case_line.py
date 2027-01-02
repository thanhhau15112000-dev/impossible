"""Model chi tiết dòng yêu cầu (refund.case.line) — quan hệ nhiều–một với refund.case."""

from typing import Any

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

from .refund_case import serialize_event_value

# Chỉ bước thêm món còn thiếu (D21a) được thêm dòng sau khi đã tạo Ticket.
_ADD_LINES = object()

# Các trường đầu vào ảnh hưởng xét điều kiện / tính tiền -> đổi sẽ tăng version trên refund.case
LINE_VERSION_TRIGGER_FIELDS: frozenset[str] = frozenset(
    {
        "sale_line_id",
        "pos_line_id",
        "requested_qty",
        "reason_code",
        "received_qty",
        "return_move_id",
        "eligible_qty",
        "inspection_state",
        "condition_code",
        "inspected_by_id",
        "inspected_at",
        "serial_status",
        "account_logout_status",
        "activation_status",
        "return_seal",
        "disposition",
        "inspection_note",
        "box_missing",
        "inspection_rule_ids",
        "missing_accessories",
        "missing_accessory_count",
        "gift_evidence",
    }
)


class RefundCaseLine(models.Model):
    """Dòng yêu cầu & kết quả kiểm hàng gắn 1–1 với refund.case."""

    _name = "refund.case.line"
    _description = "Dòng yêu cầu và kiểm hàng hoàn tiền"

    def init(self):
        super().init()
        self.env.cr.execute("ALTER TABLE refund_case_line DROP CONSTRAINT IF EXISTS refund_case_line_case_id_uniq")

    _case_sale = models.Constraint("UNIQUE(case_id, sale_line_id)", "Dòng Sales đã có trong Ticket.")
    _case_pos = models.Constraint("UNIQUE(case_id, pos_line_id)", "Dòng POS đã có trong Ticket.")

    _exactly_one_source_line = models.Constraint(
        "CHECK((sale_line_id IS NOT NULL) <> (pos_line_id IS NOT NULL))",
        "Phải chọn đúng một dòng bán gốc: Sales hoặc POS.",
    )
    _requested_qty_positive = models.Constraint(
        "CHECK(requested_qty > 0)",
        "Số lượng yêu cầu phải là số nguyên dương.",
    )

    case_id = fields.Many2one(
        "refund.case",
        string="Ticket",
        required=True,
        ondelete="cascade",
        index=True,
    )
    company_id = fields.Many2one(
        "res.company",
        string="Công ty",
        related="case_id.company_id",
        store=True,
        index=True,
    )
    sale_line_id = fields.Many2one(
        "sale.order.line",
        string="Dòng đơn Sales",
        ondelete="restrict",
        index=True,
    )
    pos_line_id = fields.Many2one(
        "pos.order.line",
        string="Dòng đơn POS",
        ondelete="restrict",
        index=True,
    )
    requested_qty = fields.Integer(
        string="Số lượng khách muốn trả",
        required=True,
        default=1,
    )
    reason_code = fields.Selection(
        [
            ("damaged", "Hỏng / lỗi"),
            ("wrong_item", "Giao sai"),
            ("not_as_described", "Không đúng mô tả"),
            ("change_of_mind", "Đổi ý"),
            ("other", "Khác"),
        ],
        string="Lý do trả hàng",
        required=True,
        default="other",
    )
    customer_note = fields.Text(
        string="Mô tả của khách",
        help="Sửa customer_note không tăng version nhưng vẫn ghi refund.event.",
    )

    # Nhóm trường kiểm hàng dành cho T06 (D11c dùng inspection_state = 'fault_not_reproduced')
    # D05: bộ lọc chỉ cần ID, không đọc tên dòng bán có thể kèm tên khách.
    return_sale_line_id = fields.Integer(compute="_compute_return_sale_line_id")

    @api.depends("sale_line_id")
    def _compute_return_sale_line_id(self) -> None:
        for item in self:
            item.return_sale_line_id = item.sale_line_id.id

    return_move_id = fields.Many2one(
        "stock.move", string="Dòng nhập trả Sales", copy=False, check_company=True,
        ondelete="restrict", help="Chọn đúng dòng kho đã nhận lại hàng của Ticket này.",
    )
    _return_move_unique = models.Constraint(
        "UNIQUE(return_move_id)", "Dòng nhập trả đã gắn với Ticket khác."
    )

    @api.constrains("return_move_id", "sale_line_id", "requested_qty", "received_qty", "case_id")
    def _check_return_move(self) -> None:
        for item in self.filtered("return_move_id"):
            # Đối chiếu dữ liệu, không phụ thuộc quyền kho của người ghi số thực nhận.
            move = item.return_move_id.sudo()
            sale = item.sale_line_id.sudo()
            if (
                not sale or move.company_id != item.company_id or move.state != "done"
                or move.origin_returned_move_id.sale_line_id != sale
                or move.location_id.usage != "customer" or move.product_id != sale.product_id
                or not 0 < item.received_qty <= item.requested_qty
                or move.product_uom._compute_quantity(
                    move.quantity, sale.product_uom_id, round=False
                ) != item.received_qty
            ):
                raise ValidationError("Dòng nhập trả phải khớp công ty, dòng bán và số thực nhận.")

    received_qty = fields.Integer(string="Số lượng kho đã nhận")
    eligible_qty = fields.Integer(string="SL đủ điều kiện")
    inspection_state = fields.Selection(
        [
            ("not_inspected", "Chưa kiểm"),
            ("inspected", "Đã kiểm"),
            ("fault_not_reproduced", "Chưa phát hiện lỗi"),
        ],
        string="Trạng thái kiểm hàng",
        required=True,
        default="not_inspected",
    )
    condition_code = fields.Char(string="Tình trạng thực tế")
    inspected_by_id = fields.Many2one("res.users", string="Người kiểm hàng")
    inspected_at = fields.Datetime(string="Thời điểm kiểm")
    serial_status = fields.Selection(
        [
            ("unknown", "Chưa rõ"),
            ("not_applicable", "Không áp dụng"),
            ("matched", "Khớp"),
            ("mismatched", "Không khớp"),
            ("unreadable", "Không đọc được"),
        ],
        string="Trạng thái serial",
        default="unknown",
    )
    account_logout_status = fields.Selection(
        [
            ("unknown", "Chưa rõ"),
            ("not_applicable", "Không áp dụng"),
            ("logged_out", "Đã đăng xuất"),
            ("not_logged_out", "Chưa đăng xuất"),
        ],
        string="Đăng xuất tài khoản",
        default="unknown",
    )
    activation_status = fields.Selection(
        [
            ("unknown", "Chưa rõ"),
            ("not_applicable", "Không áp dụng"),
            ("not_activated", "Chưa kích hoạt"),
            ("activated", "Đã kích hoạt"),
        ],
        string="Trạng thái kích hoạt",
        default="unknown",
    )
    inspection_rule_ids = fields.Many2many(
        "refund.inspection.rule", "refund_line_inspection_rule_rel", string="Điều khoản kho ghi nhận", copy=False,
    )
    box_missing = fields.Boolean(string="Thiếu hộp", default=False)
    missing_accessory_count = fields.Integer(string="Số loại phụ kiện thiếu", default=0)
    missing_accessories = fields.Text(string="Phụ kiện thiếu")
    gift_evidence = fields.Text(string="Căn cứ quà tặng")

    @api.constrains("sale_line_id", "pos_line_id", "requested_qty", "case_id")
    def _check_line_rules(self) -> None:
        for case in self.case_id:
            lines = case.line_ids
            if len(lines.sale_line_id.order_id) + len(lines.pos_line_id.order_id) != 1:
                raise ValidationError("Các sản phẩm phải thuộc cùng một đơn.")
        for line in self:
            if bool(line.sale_line_id) == bool(line.pos_line_id):
                raise ValidationError(
                    "Mỗi dòng yêu cầu phải liên kết đúng một dòng gốc: "
                    "chọn sale_line_id hoặc pos_line_id (không để trống cả hai và không chọn cả hai)."
                )
            if line.requested_qty <= 0:
                raise ValidationError("Số lượng yêu cầu (requested_qty) phải lớn hơn 0.")
            source_company = (
                line.sale_line_id.order_id.company_id
                if line.sale_line_id
                else line.pos_line_id.order_id.company_id
            )
            if source_company and line.case_id.company_id and source_company != line.case_id.company_id:
                raise ValidationError(
                    "Dòng bán gốc không thuộc cùng công ty với Ticket."
                )

    @api.model_create_multi
    def create(self, vals_list: list[dict[str, Any]]) -> "RefundCaseLine":
        for vals in vals_list:
            sale_id = vals.get("sale_line_id")
            pos_id = vals.get("pos_line_id")
            if bool(sale_id) == bool(pos_id):
                raise ValidationError(
                    "Phải chọn đúng một dòng bán gốc: sale_line_id hoặc pos_line_id."
                )
            qty = vals.get("requested_qty", 1)
            if qty is None or qty <= 0:
                raise ValidationError("Số lượng yêu cầu (requested_qty) phải lớn hơn 0.")
        records = super().create(vals_list)
        if self.env.context.get("refund_add_lines") is _ADD_LINES:
            return records
        for case in records.case_id:
            if case.state != "draft" or case.line_ids - records:
                raise ValidationError("Chỉ thêm dòng khi tạo Ticket.")
        return records

    def write(self, vals: dict[str, Any]) -> bool:
        if "case_id" in vals:
            raise UserError("Không được chuyển dòng yêu cầu sang Ticket khác.")

        tracked_keys = LINE_VERSION_TRIGGER_FIELDS.intersection(vals.keys())
        note_changed = "customer_note" in vals
        if not tracked_keys and not note_changed:
            return bool(super().write(vals))

        if tracked_keys:
            self.case_id._check_not_locked()
        before_map: dict[int, dict[str, Any]] = {
            line.id: {key: line[key] for key in tracked_keys} for line in self
        }
        before_notes: dict[int, Any] = {
            line.id: line.customer_note for line in self
        } if note_changed else {}

        res = bool(super().write(vals))

        for line in self:
            data_changes: dict[str, dict[str, Any]] = {}
            for key in tracked_keys:
                old_val = serialize_event_value(before_map[line.id][key])
                new_val = serialize_event_value(line[key])
                if old_val != new_val:
                    data_changes[key] = {"old": old_val, "new": new_val}

            if data_changes:
                line.case_id._bump_version_and_log(
                    event_type="line_updated",
                    changes=data_changes,
                    reason=" · ".join(filter(None, [
                        (line.sale_line_id or line.pos_line_id).sudo().product_id.display_name,
                        self.env.context.get("refund_change_reason"),
                    ])),
                )

            if note_changed:
                old_note = before_notes[line.id] or ""
                new_note = line.customer_note or ""
                if old_note != new_note:
                    line.case_id._log_event(
                        event_type="note_updated",
                        changes={"customer_note": {"old": old_note, "new": new_note}},
                        reason=" · ".join(filter(None, [
                            (line.sale_line_id or line.pos_line_id).sudo().product_id.display_name,
                            self.env.context.get("refund_change_reason"),
                        ])),
                    )
        return res

    def unlink(self) -> bool:
        if not self.env.is_superuser():
            raise UserError("Không được xóa dòng yêu cầu khỏi Ticket.")
        return bool(super().unlink())
