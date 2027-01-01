"""Biên bản kiểm hàng bất biến theo từng lần kiểm, khớp đúng chính sách lúc mua."""

from odoo import api, fields, models
from odoo.exceptions import UserError


class RefundInspectionReport(models.Model):
    _name = "refund.inspection.report"
    _description = "Biên bản kiểm hàng trả"
    _order = "inspected_at desc, id desc"

    name = fields.Char(string="Mã biên bản", required=True, readonly=True)
    case_id = fields.Many2one(
        "refund.case", string="Ticket", required=True, readonly=True, ondelete="restrict", index=True,
    )
    line_id = fields.Many2one(
        "refund.case.line", string="Dòng sản phẩm", required=True, readonly=True, ondelete="restrict",
    )
    company_id = fields.Many2one(
        "res.company", string="Công ty", related="case_id.company_id", store=True, index=True,
    )
    round_no = fields.Integer(string="Lần kiểm", required=True, readonly=True, default=1)
    inspected_by_id = fields.Many2one(
        "res.users", string="Nhân viên kiểm", required=True, readonly=True,
    )
    inspected_at = fields.Datetime(string="Thời điểm kiểm", required=True, readonly=True)
    policy_id = fields.Many2one("refund.policy", string="Chính sách áp dụng", readonly=True, ondelete="restrict")
    policy_label = fields.Char(string="Phiên bản chính sách", readonly=True)

    product_name = fields.Char(string="Sản phẩm", readonly=True)
    requested_qty = fields.Integer(string="SL yêu cầu", readonly=True)
    received_qty = fields.Integer(string="SL thực nhận", readonly=True)
    reason_code = fields.Selection(
        [
            ("damaged", "Hỏng / lỗi"),
            ("wrong_item", "Giao sai"),
            ("not_as_described", "Không đúng mô tả"),
            ("change_of_mind", "Đổi ý"),
            ("other", "Khác"),
        ],
        string="Lý do khách khai",
        readonly=True,
    )
    condition_code = fields.Selection(
        [
            ("giao_sai", "Giao sai sản phẩm"),
            ("loi_nsx", "Lỗi nhà sản xuất"),
            ("khong_loi", "Không phát hiện lỗi"),
        ],
        string="Kết luận kiểm hàng",
        readonly=True,
    )
    return_seal = fields.Selection(
        [("intact", "Còn nguyên"), ("broken", "Đã mở"), ("not_applicable", "Không có niêm phong")],
        string="Niêm phong",
        readonly=True,
    )
    disposition = fields.Selection(
        [
            ("stock", "Kho bán"), ("fault", "Kho lỗi"),
            ("warranty", "Chờ bảo hành"), ("liquidation", "Chờ thanh lý"),
        ],
        string="Kho đề xuất nhập",
        readonly=True,
    )
    box_missing = fields.Boolean(string="Thiếu hộp", readonly=True)
    missing_accessory_count = fields.Integer(string="Số loại phụ kiện thiếu", readonly=True)
    missing_accessories = fields.Text(string="Phụ kiện thiếu", readonly=True)
    account_logout_status = fields.Char(string="Đăng xuất tài khoản", readonly=True)
    activation_status = fields.Char(string="Trạng thái kích hoạt", readonly=True)
    checked_rules_text = fields.Text(string="Các mục chính sách đã ghi nhận", readonly=True)
    checklist_json = fields.Json(string="Chi tiết checklist", readonly=True)
    inspection_photo = fields.Image(string="Ảnh kiểm hàng", max_width=1600, max_height=1600, readonly=True)
    inspection_note = fields.Text(string="Ghi chú kiểm hàng", readonly=True)
    preview_refund_display = fields.Char(string="Tiền hoàn dự kiến lúc kiểm", readonly=True)

    _unique_round = models.Constraint(
        "UNIQUE(line_id, round_no)", "Số lần kiểm trên mỗi dòng phải duy nhất.",
    )

    def write(self, vals: dict) -> bool:
        if not self.env.is_superuser():
            raise UserError("Biên bản kiểm hàng chỉ được lập thêm, không được sửa.")
        return bool(super().write(vals))

    def unlink(self) -> bool:
        if not self.env.is_superuser():
            raise UserError("Biên bản kiểm hàng chỉ được lập thêm, không được xóa.")
        return bool(super().unlink())


class RefundCaseInspectionReports(models.Model):
    _inherit = "refund.case"

    inspection_report_ids = fields.One2many(
        "refund.inspection.report", "case_id", string="Biên bản kiểm hàng", readonly=True,
    )
    inspection_report_count = fields.Integer(compute="_compute_inspection_report_count")
    latest_report_id = fields.Many2one(
        "refund.inspection.report", string="Biên bản gần nhất", compute="_compute_inspection_report_count",
    )
    latest_report_policy = fields.Char(string="Chính sách lúc kiểm", compute="_compute_inspection_report_count")
    latest_report_rules = fields.Text(string="Mục chính sách đã ghi nhận", compute="_compute_inspection_report_count")
    latest_report_by_id = fields.Many2one(
        "res.users", string="Người kiểm", compute="_compute_inspection_report_count",
    )
    latest_report_at = fields.Datetime(string="Thời điểm kiểm", compute="_compute_inspection_report_count")

    @api.depends("inspection_report_ids")
    def _compute_inspection_report_count(self) -> None:
        for case in self:
            reports = case.inspection_report_ids.sorted(lambda r: (r.round_no, r.id), reverse=True)
            latest = reports[:1]
            case.inspection_report_count = len(reports)
            case.latest_report_id = latest
            case.latest_report_policy = latest.policy_label if latest else False
            case.latest_report_rules = latest.checked_rules_text if latest else False
            case.latest_report_by_id = latest.inspected_by_id if latest else False
            case.latest_report_at = latest.inspected_at if latest else False

    def action_view_inspection_reports(self) -> dict:
        self.ensure_one()
        self.check_access("read")
        action = {
            "type": "ir.actions.act_window",
            "name": f"Biên bản kiểm hàng · {self.name}",
            "res_model": "refund.inspection.report",
            "domain": [("case_id", "=", self.id)],
            "context": {"create": False, "edit": False, "delete": False},
        }
        if self.inspection_report_count == 1:
            action.update({"view_mode": "form", "res_id": self.inspection_report_ids.id})
        else:
            action.update({"view_mode": "list,form"})
        return action
