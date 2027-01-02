import re
from collections import Counter
from dataclasses import replace
from datetime import UTC, datetime
from types import SimpleNamespace

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import SQL

from ..services import calculate_refund, check_eligibility, read_order_lines, read_order_snapshot
from ..services.eligibility import (
    CHANGE_OF_MIND, DEFECT_OR_WRONG_ITEM, accessory_fee_enabled, finding_mismatch, inspection_mismatch,
)
from ..services.refund_calc import inspection_rates
from ..services.ticket_intake import available_quantity
from ..services.settlement import SettlementState
from ..services.contracts import InspectionResult, PermissionDeniedError, RefundServiceError, TicketSnapshot
from ..models.refund_case import _CASE_CORRECTION, LOCKED_STATES, serialize_event_value
from ..models.order_source import _refund_category


CONDITIONS = [
    ("giao_sai", "Giao sai sản phẩm"),
    ("loi_nsx", "Lỗi nhà sản xuất"),
    ("khong_loi", "Không phát hiện lỗi"),
]
FINDINGS = {
    **dict(CONDITIONS),
    "khong_loi_da_mo": "Không phát hiện lỗi, đã mở hộp",
    "activated": "Đã kích hoạt",
}
SEALS = [("intact", "Còn nguyên"), ("broken", "Đã mở"), ("not_applicable", "Không có niêm phong")]
DESTINATIONS = [
    ("stock", "Kho bán"), ("fault", "Kho lỗi"),
    ("warranty", "Chờ bảo hành"), ("liquidation", "Chờ thanh lý"),
]
STEPS = {
    "resolve": ("Xử lý chênh lệch", "intake"),
    "serial": ("Xác minh sê-ri", "manager"),
    "reserve": ("Chọn phương thức trả hàng", "intake"),
    "receive": ("Nhận hàng trả", "inspection"),
    "inspect": ("Ghi nhận kết quả kiểm hàng", "inspection"),
    "calculate": ("Tính tiền hoàn", "intake"),
    "cancel_shipping": ("Hủy vận đơn GHN", "intake"),
    "cancel": ("Hủy yêu cầu", "intake"),
}


# Việc nhân viên cần làm tiếp, hiện trên Ticket và phiếu nhập trả.
STEP_HINTS = {
    "verify": "Xác minh khách hàng.",
    "reserve": "Chọn cách khách trả hàng.",
    "shipping": "Cập nhật vận đơn đến khi hàng giao về kho.",
    "receive": "Xác nhận nhận hàng.",
    "inspect": "Ghi nhận kết quả kiểm hàng.",
    "calculate": "Tính tiền hoàn.",
    "resolve": "Chọn cách xử lý chênh lệch kiểm hàng.",
    "serial": "Quản lý xác minh sê-ri.",
}
STATE_HINTS = {
    "waiting_confirm": "Chờ khách xác nhận phương án.",
    "waiting_approval": "Duyệt phương án hoàn.",
    "approved": "Chi hoàn tiền.",
}

# Vai đang giữ việc tiếp theo, hiện trên đầu Ticket.
TURN_LABELS = {
    "intake": "Tiếp nhận", "inspection": "Kho", "manager": "Quản lý",
    "payout": "Kế toán chi", "customer": "Khách hàng",
}
STEP_ROLES = {
    "verify": "intake", "reserve": "intake", "shipping": "intake", "receive": "inspection",
    "inspect": "inspection", "serial": "manager", "calculate": "intake", "resolve": "intake",
}
STATE_ROLES = {"waiting_confirm": "customer", "waiting_approval": "manager", "approved": "payout"}

# Kho đã cầm hàng nhưng chưa đối chiếu được sê-ri, chờ Quản lý quyết định (CS-3.4).
FINDING_REASONS = {"loi_nsx": "damaged", "giao_sai": "wrong_item"}
SERIAL_PENDING = ("unreadable", "mismatched")

_CORRECTION = object()
INSPECTION_DETAILS = (
    "account_logout_status", "activation_status", "missing_accessory_count", "missing_accessories", "box_missing", "inspection_rule_ids",
)


def _inspection_category_for_line(line):
    source = line.sudo().sale_line_id or line.sudo().pos_line_id
    return _refund_category(source.product_id) if source else False


def _check_product_status(category: str | bool, logout: str | bool, activation: str | bool) -> None:
    if category == "account_device" and logout not in ("logged_out", "not_logged_out"):
        raise UserError("Chọn trạng thái đăng xuất tài khoản.")
    if category == "software_key" and activation not in ("activated", "not_activated"):
        raise UserError("Chọn trạng thái kích hoạt phần mềm.")


def _check_accessories(count: int, names: str | bool) -> None:
    if type(count) is not int or count < 0 or bool(count) != bool(names and str(names).strip()):
        raise UserError("Kiểm tra số loại và tên phụ kiện thiếu.")


def lock_source_lines(cr, channel: str, ids: list[int]) -> None:
    """Khóa dòng bán trước khi đọc số lượng còn lại, để hai yêu cầu không cùng giữ một chiếc."""
    table = "sale_order_line" if channel == "sales" else "pos_order_line"
    cr.execute(SQL("UPDATE %s SET id=id WHERE id IN %s", SQL.identifier(table), tuple(ids)))


def clean_reasons(explanation: str, seal: str | bool = False) -> list[str]:
    """Bỏ mã điều khoản và ghi chú nội bộ khỏi phần giải thích hiển thị cho người dùng."""
    reasons = []
    for entry in explanation.splitlines():
        if entry.startswith("D11a · Nhóm hàng:") or entry.startswith("D31 · Có thể xét"):
            continue
        if entry.startswith("D19 · Khách khai"):
            return [entry.split(" · ", 1)[1]]
        if entry.startswith(("D", "CS-")) and " · " in entry:
            entry = entry.split(" · ", 1)[1]
        if entry.startswith("Tình trạng niêm phong:"):
            code = seal or entry.split(":", 1)[1].strip(" .")
            labels = {"còn nguyên": "Còn nguyên", "đã mở": "Đã mở", "không áp dụng": "Không có niêm phong"}
            entry = "Niêm phong · " + dict(SEALS).get(code, labels.get(code, "Chưa rõ"))
        reasons.append(re.sub(r"(?<=\d),(?=\d{3}(?!\d))", ".", entry))
    return reasons


class ReturnLine(models.Model):
    _inherit = "refund.case.line"

    return_product = fields.Char(compute="_product_name", string="Sản phẩm")

    assessed_policy = fields.Json(compute="_compute_assessed_policy", string="Chính sách đã áp dụng")

    @api.depends("case_id.current_assessment_id")
    @api.depends_context("uid", "company")
    def _compute_assessed_policy(self):
        # Use the saved per-line assessment, even if a newer policy is active.
        for case in self.case_id:
            facts = case._assessment_facts() if case.current_assessment_id.has_access("read") else {}
            for line in self.filtered(lambda item: item.case_id == case):
                saved = facts.get(line.id, {}).get("policy") or {}
                line.assessed_policy = False
                if not saved.get("policy_id"):
                    continue
                policy = self.env["refund.policy"].browse(saved["policy_id"]).exists()
                if policy and policy.has_access("read") and policy.company_id == case.company_id:
                    line.assessed_policy = {
                        "label": f"{policy.name} · {policy.code} · Phiên bản {policy.version}",
                        "url": f"/odoo/action-{self.env.ref('refund_agent.policy_action').id}/{policy.id}",
                    }
        for line in self.filtered(lambda item: not item.case_id):
            line.assessed_policy = False

    def _product_name(self):
        for line in self:
            line.conclusion = FINDINGS.get(line.condition_code, "Chưa kiểm")
            # Nhóm Quản lý, Xác nhận chi, Báo cáo không có quyền mở đơn bán.
            source = line.sudo().sale_line_id or line.sudo().pos_line_id
            line.return_product = source.product_id.display_name

    inspection_photo = fields.Image(string="Ảnh kiểm hàng", max_width=1600, max_height=1600, copy=False)
    inspection_note = fields.Text(string="Ghi chú kiểm hàng", copy=False)
    disposition = fields.Selection(DESTINATIONS, string="Kho nhận hàng nếu chấp nhận trả", copy=False)
    conclusion = fields.Char(compute="_product_name", string="Kết luận")
    reserved_serials = fields.Text(string="Số sê-ri đăng ký trả", readonly=True, copy=False)

    @api.model_create_multi
    def create(self, vals_list):
        if any(vals.get("reserved_serials") for vals in vals_list):
            raise UserError("Chỉ ghi sê-ri khi tiếp nhận.")
        if not self.env.su and (self.env.context.get("default_serial_status") not in (None, "unknown")
                                or any(vals.get("serial_status", "unknown") != "unknown" for vals in vals_list)):
            raise AccessError("Trạng thái sê-ri chỉ ghi ở bước nhận hàng.")
        return super().create(vals_list)

    edit_info = fields.Json(compute="_edit_info", string="Cập nhật")
    review_error = fields.Char(compute="_review_error")

    def _source_options(self):
        source = self.sale_line_id or self.pos_line_id
        lines = read_order_lines(self.env["refund.order.source"]._session(),
                                 "sales" if self.sale_line_id else "pos", source.order_id.id)
        key = "sale_line_id" if self.sale_line_id else "pos_line_id"
        taken = (self.case_id.line_ids - self).mapped(key).ids
        return {str(x.line_ref.line_id): x for x in lines if x.line_ref.line_id not in taken}

    @api.depends("case_id.state", "case_id.version", "customer_note", "reason_code", "requested_qty",
                 "condition_code", "return_seal", "disposition", "case_id.cancel_hold", *INSPECTION_DETAILS)
    @api.depends_context("uid", "company")
    def _edit_info(self):
        for line in self:
            case = line.case_id
            info = {}
            if (case.state in ("draft", "verified", "waiting_return", "received", "inspected",
                               "waiting_confirm", "waiting_approval", "approved")
                    and case.cancel_hold == "none" and case.company_id == self.env.company
                    and not getattr(case, "checking_payment", False)
                    and not case.payment_id and not case.credit_id and not case.pos_refund_id):
                keys = []
                if self.env.user.has_group("refund_agent.group_refund_intake"):
                    keys.extend(["reason_code", "customer_note"])
                    if case.state in ("draft", "verified") and not case.return_picking_id:
                        keys.append("requested_qty")
                        source = line.sale_line_id or line.pos_line_id
                        options = [[key, x.product_name] for key, x in line._source_options().items()
                                   if available_quantity(x) or key == str(source.id)]
                        if len(options) > 1:
                            info["product"] = {"value": str(source.id), "label": "Sản phẩm cùng đơn", "options": options}
                has_report = bool(
                    line.id and self.env["refund.inspection.report"].sudo().search_count([("line_id", "=", line.id)])
                )
                if (self.env.user.has_group("refund_agent.group_refund_inspection")
                        and line.inspected_at and line.inspection_state == "inspected"
                        and not has_report):
                    keys.extend(["condition_code", "return_seal", "disposition", "box_missing",
                                 "missing_accessory_count", "missing_accessories", "inspection_note"])
                    category = _inspection_category_for_line(line)
                    if category == "account_device":
                        keys.append("account_logout_status")
                    elif category == "software_key":
                        keys.append("activation_status")
                for key in keys:
                    field = line._fields[key]
                    options = CONDITIONS if key == "condition_code" else (
                        field._description_selection(self.env) if field.type == "selection" else [])
                    if field.type == "boolean":
                        val = bool(line[key])
                    elif field.type == "integer":
                        val = line[key]
                    else:
                        val = line[key] or ""
                    info[key] = {
                        "value": val,
                        "label": field.string,
                        "options": options,
                        "type": field.type,
                    }
                if (self.env.user.has_group("refund_agent.group_refund_inspection")
                        and line.inspected_at and line.inspection_state == "inspected"
                        and not has_report):
                    info["inspection_photo"] = {
                        "value": "",
                        "label": "Ảnh kiểm hàng",
                        "options": [],
                        "type": "image",
                        "has_photo": bool(line.inspection_photo),
                    }
            line.edit_info = info

    @api.depends("case_id.current_assessment_id", "case_id.version", "case_id.state",
                 "condition_code", "inspection_state", "reason_code")
    def _review_error(self):
        for line in self:
            case = line.case_id
            row = case.current_assessment_id
            conflict = inspection_mismatch(SimpleNamespace(
                reason_code=line.reason_code,
                inspection=SimpleNamespace(state=line.inspection_state, condition_code=line.condition_code),
            ))
            if row and row.sudo().case_version == case.version:
                conflict = line.id in case._mismatch_ids()
            line.review_error = False
            if conflict and case.state in ("inspected", "received"):
                reason = dict(line._fields["reason_code"].selection)[line.reason_code]
                line.review_error = f"Khách báo «{reason}», kho ghi «{line.conclusion}». Đối chiếu lại kết luận."

    def apply_correction(self, revision: int, original: dict, changes: dict, reason: str) -> bool:
        self.ensure_one()
        self.check_access("write")
        case = self.case_id
        case.check_access("read")
        self.env.cr.execute("SELECT id FROM refund_case WHERE id=%s FOR UPDATE", [case.id])
        case.invalidate_recordset()
        self.invalidate_recordset()
        allowed = self.edit_info or {}
        if (revision != case.version or not isinstance(changes, dict) or not changes
                or not isinstance(original, dict) or not changes.keys() <= allowed.keys()
                or any(k != "inspection_photo" and original.get(k) != allowed[k]["value"] for k in changes)):
            raise UserError("Ticket đã thay đổi hoặc trường này đã khóa. Hãy tải lại trang.")
        if not isinstance(reason, str) or not reason.strip():
            raise UserError("Cần ghi lý do chỉnh sửa.")
        if "product" in changes or "requested_qty" in changes:
            source = self.sale_line_id or self.pos_line_id
            item = self._source_options().get(str(changes.get("product", source.id)))
            qty = changes.get("requested_qty", self.requested_qty)
            if (not item or type(qty) is not int
                    or not 0 < qty <= available_quantity(item)):
                raise UserError("Sản phẩm đã chọn hoặc số lượng vượt mức còn có thể trả.")
        for key, value in changes.items():
            if key in ("requested_qty", "missing_accessory_count"):
                if type(value) is not int:
                    raise UserError("Giá trị số không hợp lệ.")
            elif key == "box_missing":
                if not isinstance(value, bool):
                    raise UserError("Giá trị thiếu hộp không hợp lệ.")
            elif key == "inspection_photo":
                if not isinstance(value, str) or not value or len(value) > 7_000_000:
                    raise UserError("Ảnh kiểm hàng không hợp lệ hoặc vượt quá 5 MB.")
            elif (
                not isinstance(value, str)
                or (key not in ("customer_note", "missing_accessories", "inspection_note")
                    and value not in dict(allowed[key]["options"]))
            ):
                raise UserError("Giá trị cập nhật không hợp lệ.")
        new_photo = changes.get("inspection_photo")
        updates = {
            k: v for k, v in changes.items()
            if k != "inspection_photo" and v != allowed[k]["value"]
        }
        if "product" in updates:
            updates["sale_line_id" if self.sale_line_id else "pos_line_id"] = int(updates.pop("product"))
        if not updates and not new_photo:
            raise UserError("Chưa thay đổi dữ liệu.")
        if {"condition_code", "return_seal", "disposition", "box_missing",
            "inspection_note", *INSPECTION_DETAILS} & updates.keys():
            _check_product_status(
                _inspection_category_for_line(self),
                updates.get("account_logout_status", self.account_logout_status),
                updates.get("activation_status", self.activation_status),
            )
            _check_accessories(
                updates.get("missing_accessory_count", self.missing_accessory_count),
                updates.get("missing_accessories", self.missing_accessories),
            )
            if (updates.get("condition_code", self.condition_code) == "loi_nsx"
                    and updates.get("disposition", self.disposition) == "stock"):
                raise UserError("Hàng lỗi không thể chuyển vào kho bán.")
            updates.update(inspected_by_id=self.env.uid, inspected_at=fields.Datetime.now())
        if case.state in ("waiting_approval", "approved") and getattr(case, "outbound_tracking", False):
            raise UserError("Cần đối chiếu vận đơn gửi trả trước khi điều chỉnh.")
        if new_photo:
            had_photo = bool(self.inspection_photo)
            self.with_context(correction=_CORRECTION).write({"inspection_photo": new_photo})
            case.record_evidence_change(
                {"inspection_photo": {
                    "old": "ảnh cũ" if had_photo else None,
                    "new": "đã cập nhật ảnh",
                }},
                reason=f"{self.return_product} · {reason.strip()}",
            )
            if not updates:
                return True
        self.with_context(correction=_CORRECTION, refund_creating_case=False,
                          refund_change_reason=reason.strip()).write(updates)
        if set(updates) <= {"customer_note"}:
            return True
        if case.state in ("waiting_confirm", "waiting_approval", "approved", "inspected"):
            case.sudo()._reset_after_correction(reason.strip())
            if updates.get("condition_code") == "loi_nsx" and not self.inspection_photo:
                # Lỗi nhà sản xuất cần ảnh: trả dòng về bước kiểm hàng để chụp bổ sung.
                self.sudo().write({"inspected_at": False, "inspection_state": "not_inspected"})
                case.sudo()._transition_state("inspected", "received", reason=reason.strip(), rule_code="D18")
                return True
            if case.has_access("write") and self.env.user.has_group("refund_agent.group_refund_intake"):
                flow = self.env["refund.flow"].new({"step": "calculate"})
                rows = [(x, flow._evaluate(case, x, x.sale_line_id or x.pos_line_id))
                        for x in case.line_ids.sorted(lambda x: (x.sale_line_id or x.pos_line_id).id)]
                flow._finish(case, rows)
            case.invalidate_recordset(["review_summary"])
            case._log_event("correction", reason=f"{self.return_product} · {reason.strip()} · {self.review_error or 'Đánh giá lại phương án'}")
        return True

    def write(self, vals):
        if self.env.context.get("correction") is _CORRECTION:
            return super().write(vals)
        if not self.env.su and any(x.case_id.state != "draft" for x in self):
            if {"reason_code", "customer_note"} & vals.keys():
                raise UserError("Hãy dùng Chỉnh sửa và ghi lý do.")
            if ({"condition_code", "return_seal", "received_qty", "eligible_qty",
                 *INSPECTION_DETAILS} & vals.keys()
                    and any(x.case_id.state not in ("received", "waiting_return") for x in self)):
                raise UserError("Kết quả đã ghi nhận. Hãy dùng Chỉnh sửa.")

        if set(INSPECTION_DETAILS).intersection(vals) and not self.env.su:
            if not self.env.user.has_group("refund_agent.group_refund_inspection"):
                raise AccessError("Chỉ nhân viên kiểm định được ghi kết quả kiểm hàng.")
        if {"inspection_photo", "inspection_note", "disposition"} & vals.keys() and not self.env.su:
            if (not self.env.user.has_group("refund_agent.group_refund_inspection")
                    or any(x.case_id.state != "received" for x in self)):
                raise AccessError("Chỉ ghi bằng chứng ở bước kiểm hàng.")
        if "reserved_serials" in vals and not self.env.su:
            raise UserError("Không được sửa sê-ri đã giữ.")
        if "serial_status" in vals and not self.env.su:
            raise AccessError("Trạng thái sê-ri chỉ ghi ở bước nhận hàng.")
        if {"sale_line_id", "pos_line_id", "requested_qty"} & vals.keys():
            if any(line.case_id.state != "draft" for line in self):
                raise UserError("Không đổi dòng hoặc số lượng sau khi xác minh.")
        return super().write(vals)

    return_seal = fields.Selection(SEALS, string="Niêm phong", copy=False)


class ReturnCase(models.Model):
    _inherit = "refund.case"

    can_cancel = fields.Boolean(compute="_can_cancel")
    case_edit_info = fields.Json(compute="_compute_case_edit_info", string="Chỉnh sửa Ticket")
    can_change_return_method = fields.Boolean(compute="_compute_can_change_return_method")

    @api.depends(
        "state", "version", "cancel_hold", "refund_method", "intake_channel",
        "verification_method", "verification_ref", "extra_refund", "extra_refund_reason",
        "approved_assessment_id", "payment_id", "credit_id", "pos_refund_id", "line_ids",
    )
    @api.depends_context("uid", "company")
    def _compute_case_edit_info(self):
        for case in self:
            info = {}
            editable = (
                self.env.user.has_group("refund_agent.group_refund_intake")
                and case.state not in LOCKED_STATES
                and case.cancel_hold == "none"
                and case.company_id == self.env.company
                and not getattr(case, "checking_payment", False)
                and not case.payment_id and not case.credit_id and not case.pos_refund_id
            )
            if editable:
                keys = ["refund_method"]
                if case.state in ("draft", "verified"):
                    keys.extend(["intake_channel", "verification_method", "verification_ref"])
                if (
                    case.state in ("inspected", "waiting_confirm", "waiting_approval")
                    and not case.approved_assessment_id
                    and len(case.line_ids) == 1
                ):
                    keys.extend(["extra_refund", "extra_refund_reason"])
                for key in keys:
                    field = case._fields[key]
                    options = (
                        field._description_selection(self.env)
                        if field.type == "selection" else []
                    )
                    if field.type == "integer":
                        val = case[key]
                    else:
                        val = case[key] or ""
                    info[key] = {
                        "value": val,
                        "label": field.string,
                        "options": options,
                        "type": field.type,
                    }
            case.case_edit_info = info

    @api.depends(
        "state", "cancel_hold", "return_method", "return_picking_id",
        "line_ids.received_qty", "line_ids.serial_status",
    )
    @api.depends_context("uid", "company")
    def _compute_can_change_return_method(self):
        for case in self:
            case.can_change_return_method = (
                self.env.user.has_group("refund_agent.group_refund_intake")
                and case.state == "waiting_return"
                and case.return_method == "counter"
                and case.cancel_hold == "none"
                and case.company_id == self.env.company
                and not any(case.line_ids.mapped("received_qty"))
                and not case._serial_pending()
                and case.return_picking_id.sudo().state != "done"
            )

    def apply_case_correction(self, revision: int, original: dict, changes: dict, reason: str) -> bool:
        self.ensure_one()
        self.check_access("write")
        if not self.env.user.has_group("refund_agent.group_refund_intake"):
            raise AccessError("Chỉ nhân viên tiếp nhận được chỉnh sửa thông tin Ticket.")
        self.env.cr.execute("SELECT id FROM refund_case WHERE id=%s FOR UPDATE", [self.id])
        self.invalidate_recordset()
        allowed = self.case_edit_info
        if (
            revision != self.version or not isinstance(changes, dict) or not changes
            or not isinstance(original, dict) or not changes.keys() <= allowed.keys()
            or any(original.get(k) != allowed[k]["value"] for k in changes)
        ):
            raise UserError("Ticket đã thay đổi hoặc trường này đã khóa. Hãy tải lại trang.")
        if not isinstance(reason, str) or not reason.strip():
            raise UserError("Cần ghi lý do chỉnh sửa.")
        reason_text = reason.strip()

        updates = {}
        for key, value in changes.items():
            if key == "extra_refund":
                if type(value) is not int or value < 0:
                    raise UserError("Tiền bồi thường phải là số nguyên không âm.")
            elif allowed[key]["type"] == "selection":
                if value != "" and value not in dict(allowed[key]["options"]):
                    raise UserError("Giá trị cập nhật không hợp lệ.")
                value = value or False
            else:
                if not isinstance(value, str):
                    raise UserError("Giá trị cập nhật không hợp lệ.")
                value = value.strip() or False
            if key == "verification_method" and self.state == "verified" and not value:
                raise UserError("Ticket đã xác minh không được để trống cách xác minh.")
            if value != (self[key] or (0 if allowed[key]["type"] == "integer" else False)):
                updates[key] = value
        if not updates:
            raise UserError("Chưa thay đổi dữ liệu.")

        next_extra = updates.get("extra_refund", self.extra_refund)
        next_extra_reason = updates.get("extra_refund_reason", self.extra_refund_reason)
        if next_extra and not (next_extra_reason or "").strip():
            raise UserError("Cần nhập lý do bồi thường.")

        # intake_channel không ảnh hưởng phép tính tiền -> ghi log thay đổi, không tăng version.
        if "intake_channel" in updates:
            new_channel = updates.pop("intake_channel")
            if not new_channel:
                raise UserError("Cần chọn kênh tiếp nhận.")
            old_channel = self.intake_channel
            super(ReturnCase, self).write({"intake_channel": new_channel})
            self._log_event(
                event_type="data_updated",
                changes={"intake_channel": {"old": serialize_event_value(old_channel), "new": serialize_event_value(new_channel)}},
                reason=reason_text,
            )

        if updates:
            self.with_context(
                refund_case_correction=_CASE_CORRECTION,
                refund_change_reason=reason_text,
            ).write(updates)
            if (
                {"extra_refund", "extra_refund_reason", "refund_method"} & updates.keys()
                and self.state in ("waiting_confirm", "waiting_approval", "approved")
            ):
                self.sudo()._reset_after_correction(reason_text)
        return True

    def action_reset_return_method(self, revision: int, reason: str) -> bool:
        self.ensure_one()
        self.check_access("write")
        if not self.env.user.has_group("refund_agent.group_refund_intake"):
            raise AccessError("Cần quyền tiếp nhận để đổi cách trả hàng.")
        if not isinstance(reason, str) or not reason.strip():
            raise UserError("Cần ghi lý do đổi cách trả hàng.")
        self.env.cr.execute("SELECT id FROM refund_case WHERE id=%s FOR UPDATE", [self.id])
        self.invalidate_recordset()
        if revision != self.version or not self.can_change_return_method:
            raise UserError("Không thể đổi cách trả hàng lúc này. Hãy tải lại Ticket.")
        self.line_ids.sudo().write({"reserved_serials": False})
        self._transition_state("waiting_return", "verified", reason=reason.strip(), rule_code="D31")
        self.sudo().write({
            "return_method": False, "shipping_mode": False,
            "shipping_status": False, "shipping_client": False, "tracking_code": False,
        })
        return True
    flow_step = fields.Char(compute="_flow_display")
    rule_review = fields.Boolean(compute="_flow_display")
    next_hint = fields.Char(compute="_flow_display")
    turn_hint = fields.Char(string="Lượt xử lý", compute="_flow_display",
                            help="Ai đang giữ việc tiếp theo của Ticket, tính theo tài khoản đang đăng nhập.")
    turn_mine = fields.Boolean(compute="_flow_display")
    assessment_reasons = fields.Text(compute="_assessment_reasons", compute_sudo=False)
    assessment_money = fields.Char(string="Số tiền đề xuất", compute="_assessment_reasons", compute_sudo=False,
                                   help="Số tiền của lần tính gần nhất. Đây chưa phải số đã chi.")
    flow_product = fields.Char(compute="_flow_display")
    flow_order = fields.Char(compute="_flow_display")
    flow_amount = fields.Char(compute="_flow_display")
    amount_label = fields.Char(compute="_flow_display")
    flow_message = fields.Text(compute="_flow_display")
    received_count = fields.Integer(compute="_flow_display")
    finding = fields.Char(compute="_flow_display", string="Kết luận kho")
    request_note = fields.Text(compute="_flow_display")

    serial_report_read = fields.Char(string="Sê-ri kho đọc được", readonly=True, copy=False)
    serial_report_note = fields.Text(string="Ghi chú của kho", readonly=True, copy=False)
    serial_report_photo = fields.Image(string="Ảnh sê-ri trên hàng", max_width=1600, max_height=1600,
                                       readonly=True, copy=False)
    serial_expected = fields.Char(string="Sê-ri đã giữ", compute="_serial_info")
    serial_mismatched = fields.Boolean(compute="_serial_info")

    no_collection = fields.Char(compute="_payment_hint")

    @api.depends("line_ids.reserved_serials", "line_ids.serial_status")
    def _serial_info(self):
        for case in self:
            case.serial_expected = ", ".join(
                code for line in case.line_ids for code in (line.reserved_serials or "").splitlines())
            case.serial_mismatched = "mismatched" in case.line_ids.mapped("serial_status")

    def _serial_pending(self) -> bool:
        return self.state == "waiting_return" and bool(
            set(SERIAL_PENDING) & set(self.line_ids.mapped("serial_status")))

    def _is_holding_goods(self) -> bool:
        # D33: hàng chờ xác minh sê-ri chưa vào kho nhưng cửa hàng đang giữ.
        return self._serial_pending() or super()._is_holding_goods()

    @api.depends("current_assessment_id", "version")
    def _payment_hint(self):
        for case in self:
            case.no_collection = False
            row = case.current_assessment_id.sudo()
            if not row or row.case_version != case.version:
                continue
            facts = case._assessment_facts()
            if facts and all(x.get("collected") == 0 for x in facts.values()):
                order = case.line_id.sale_line_id.order_id
                cod = order and order.has_access("read") and (order.client_order_ref or "").split("/")[0].strip().lower() == "cod"
                case.no_collection = ("Đơn COD chưa thu tiền" if cod else "Đơn chưa thu tiền") + " · Không phát sinh hoàn tiền"

    def _assessment_facts(self):
        row = self.current_assessment_id.sudo()
        evidence = row.evidence or {}
        if "parts" in evidence:
            return {part["line"]: row.browse(part["assessment"]).evidence for part in evidence["parts"]}
        return {self.line_id.id: evidence}

    review_summary = fields.Json(compute="_compute_review_summary")

    @api.depends("line_ids.review_error", "state", "version")
    def _compute_review_summary(self):
        for case in self:
            changed = case.state == "waiting_confirm" and bool(self.env["refund.event"].search_count([
                ("case_id", "=", case.id), ("version", "=", case.version), ("event_type", "=", "correction")
            ], limit=1))
            case.review_summary = {"errors": len(case.line_ids.filtered("review_error")), "confirm": changed}

    def _reset_after_correction(self, reason):
        if self.state != "inspected":
            self._transition_state(self.state, "inspected", reason=reason, rule_code="D26")
        self.write({"current_assessment_id": False, "approved_assessment_id": False})

    def _mismatch_ids(self):
        return [key for key, data in self._assessment_facts().items()
                if data.get("calculation", {}).get("blocked_reason") in (
                    "inspection_mismatch", "inspection_rule_review", "deduction_policy",
                )]

    def _needs_rule_review(self):
        return any(data.get("calculation", {}).get("blocked_reason") in (
            "inspection_rule_review", "deduction_policy",
        ) for data in self._assessment_facts().values())

    def _next_step(self):
        row = self.current_assessment_id
        if self.state == "inspected" and row and row.case_version == self.version:
            if row.route in ("reject", "unpaid"):
                return False
            if self._mismatch_ids():
                return "resolve"
        if self.state == "waiting_confirm" and self.current_assessment_id.case_version != self.version:
            return "calculate"
        if self.state == "received":
            return "inspect"
        if self.state == "waiting_return":
            if self._serial_pending():
                return "serial"
            if self.line_ids and all(self.line_ids.mapped("received_qty")):
                return "inspect"
            if self.return_method == "ghn" and self.shipping_status != "delivered":
                return "shipping"
            return "receive"
        return {"draft": "verify", "verified": "reserve", "inspected": "calculate"}.get(self.state)

    def _next_hint(self) -> str | bool:
        step = self._next_step()
        if step == "shipping" and self.shipping_status == "failed":
            return "Đơn vị vận chuyển lấy hàng thất bại. Cập nhật để hẹn lấy lại, hoặc hủy vận đơn."
        if step == "calculate" and self.current_assessment_id:
            row = self.current_assessment_id
            if row.has_access("read") and row.case_version == self.version:
                if row.route == "review":
                    return "Chưa đủ căn cứ để tính. Xem lý do bên dưới. Nếu kết quả kiểm chưa đúng, Kho sửa rồi Tiếp nhận tính lại."
                if row.route == "exchange":
                    return ("Đổi hàng cho khách ngoài hệ thống. Bản này chưa có bước đổi hàng nên Ticket giữ nguyên trạng thái."
                            " Chỉ tính lại khi có thông tin mới.")
                if any(f.get("calculation", {}).get("blocked_reason") == "full_group"
                       for f in self._assessment_facts().values()):
                    if set(self._missing_ids()) - set(self._source_lines().ids):
                        return ("Chưa được hoàn riêng. Khách mang thêm món thì bấm Thêm món còn thiếu, "
                                "không trả đủ thì bấm Khách không trả đủ.")
                    # Thiếu số lượng của món đã có trong Ticket thì chưa thêm được.
                    return ("Chưa được hoàn riêng. Chưa thêm được số lượng vào món đã có, "
                            "bấm Khách không trả đủ rồi lập Ticket mới đủ số lượng.")
        if step in ("shipping", "receive") and self.sudo()._pending_receipt().state == "done":
            prefix = "Cập nhật vận đơn đến khi giao xong, rồi bấm" if step == "shipping" else "Bấm"
            return f"{prefix} Xác nhận nhận hàng để đối chiếu sê-ri. Phiếu kho đã Done nhưng Ticket chưa ghi nhận."
        if step:
            return STEP_HINTS.get(step, False)
        if self.state == "inspected":
            return "Không phát sinh hoàn tiền. Bàn giao lại hàng bị từ chối (nếu có) rồi đóng Ticket."
        return STATE_HINTS.get(self.state, False)

    def _turn_role(self) -> str | bool:
        """Vai đang giữ việc tiếp theo, False nếu không còn ai phải làm."""
        step = self._next_step()
        if step:
            return STEP_ROLES.get(step, False)
        return STATE_ROLES.get(self.state, False)

    def _turn_mine(self, role: str) -> bool:
        return role != "customer" and self.env.user.has_group(f"refund_agent.group_refund_{role}")

    @api.depends("assessment_details", "assessment_amount")
    @api.depends_context("uid")
    def _assessment_reasons(self):
        for case in self:
            case.assessment_reasons = "\n".join(clean_reasons(case.assessment_details or ""))
            case.assessment_money = (case.assessment_amount or "").replace(",", ".") or False

    @api.depends("state", "version", "shipping_status", "return_method", "current_assessment_id", "line_ids.received_qty",
                 "line_ids.condition_code", "line_ids.customer_note", "line_ids.serial_status",
                 "payment_id", "pos_refund_id", "verification_ref", "verified_at", "cancel_hold")
    @api.depends_context("uid")
    def _flow_display(self):
        for case in self:
            line = case.line_id
            source = line.sudo().sale_line_id or line.sudo().pos_line_id
            case.received_count = sum(case.line_ids.mapped("received_qty"))
            case.flow_step = case._next_step() if line else False
            case.rule_review = case.flow_step == "resolve" and case._needs_rule_review()
            case.next_hint = ("Đối chiếu điều khoản đã đánh dấu và yêu cầu kho kiểm lại."
                              if case.rule_review else case._next_hint()) if line else False
            role = case._turn_role() if line else False
            case.turn_mine = bool(role) and case._turn_mine(role)
            if case.state in ("closed", "cancelled"):
                case.turn_hint = "Đã kết thúc"
            elif role:
                case.turn_hint = "Đến lượt bạn" if case.turn_mine else f"Đang chờ: {TURN_LABELS[role]}"
            else:
                case.turn_hint = False
            case.flow_product = ", ".join(case.line_ids.mapped("return_product"))
            case.flow_order = case.verification_ref if case.verified_at else (source.order_id.name if source else False)
            case.request_note = "\n".join(filter(None, case.line_ids.mapped("customer_note")))
            case.finding = ", ".join(FINDINGS.get(x.condition_code, "Chưa kiểm") for x in case.line_ids)
            case.flow_amount = case.flow_message = False
            case.amount_label = "Số tiền đề xuất hoàn"
            row = case.current_assessment_id
            if not row or not row.has_access("read"):
                continue
            if row.case_version != case.version:
                case.flow_message = "Thông tin đã thay đổi. Cần tính lại."
                continue
            if case.flow_step == "resolve":
                continue
            paid = bool(case.payment_id or case.pos_refund_id) and not getattr(case, "checking_payment", False)
            if paid:
                case.amount_label = "Số tiền đã hoàn"
            refused = (case.state == "cancelled" or row.route == "reject"
                       or getattr(case, "customer_choice", False) == "decline")
            if row.amount_status == "known" and (paid or not refused):
                case.flow_amount = row._customer_total_display()
            if not paid and getattr(case, "customer_choice", False) == "decline":
                # Lý do của phương án cũ còn ghi số tiền, để lại sẽ gây hiểu nhầm.
                case.flow_message = "Khách không đồng ý phương án và nhận lại toàn bộ hàng. Không hoàn tiền."
                continue
            if len(case.line_ids) > 1:
                case.flow_message = "\n".join(clean_reasons(row.explanation))
                continue
            case.flow_message = "\n".join(clean_reasons(row.explanation, line.return_seal))

    remaining_info = fields.Text(compute="_compute_remaining_info", string="Số lượng còn trả được")

    @api.depends("state", "version", "line_ids.requested_qty")
    def _compute_remaining_info(self):
        """Số còn trả được của từng dòng bán, sau khi trừ mọi Ticket đang giữ (D31)."""
        for case in self:
            # Người duyệt, người chi xem được Ticket nhưng không có quyền mở đơn bán.
            lines = case.sudo().line_ids
            channel = "sales" if lines.sale_line_id else "pos"
            sources = lines.sale_line_id or lines.pos_line_id
            case.remaining_info = False
            if not sources:
                continue
            reader = self.env["refund.order.source"].sudo().with_company(case.company_id)
            try:
                items = read_order_lines(reader._session(), channel, sources.order_id.id)
            except RefundServiceError:
                case.remaining_info = "Cần đối chiếu chứng từ trả hàng để biết số còn lại."
                continue
            case.remaining_info = "\n".join(
                f"{item.product_name}: đã mua {item.ordered_qty}, "
                + (f"còn trả được {available_quantity(item)}" if item.delivered_qty else "chưa xác nhận giao hàng")
                for item in items if item.line_ref.line_id in sources.ids) or False

    @api.depends("state", "cancel_hold", "return_method", "shipping_status", "return_picking_id",
                 "line_ids.received_qty", "line_ids.serial_status")
    @api.depends_context("company")
    def _can_cancel(self):
        """Chỉ hủy khi cửa hàng chưa nhận hàng và không còn vận đơn đang chạy."""
        for case in self:
            case.can_cancel = (case.cancel_hold == "none" and case.company_id == self.env.company
                               and case._goods_with_customer())

    def _goods_with_customer(self) -> bool:
        """Hàng còn ở chỗ khách và không có vận đơn đang chạy."""
        return (self.state in ("draft", "verified", "waiting_return")
                and not any(self.line_ids.mapped("received_qty"))
                and not self._serial_pending()
                and self.return_picking_id.sudo().state != "done"
                and not (self.return_method == "ghn" and self.shipping_status != "cancelled"))

    def _cancel_blocks(self, step: str) -> bool:
        """K05: đang xin hủy thì chỉ nhận và kiểm hàng để trả lại khách, không tính tiền tiếp."""
        return self.cancel_hold == "requested" and step not in ("shipping", "cancel_shipping", "receive", "serial", "inspect")

    def action_cancel_request(self) -> dict:
        self.ensure_one()
        self.check_access("write")
        if not self.env.user.has_group("refund_agent.group_refund_intake") or not self.can_cancel:
            raise UserError("Không thể hủy yêu cầu này. Hãy tải lại Ticket.")
        return {
            "type": "ir.actions.act_window", "res_model": "refund.flow",
            "view_mode": "form", "target": "new", "name": STEPS["cancel"][0],
            "context": {"default_case_id": self.id, "default_step": "cancel",
                        "default_revision": self.version, "dialog_size": "medium"},
        }

    def action_flow(self) -> dict:
        self.ensure_one()
        self.check_access("read")
        step = self._next_step()
        if step not in STEPS or not self.line_ids:
            raise UserError("Cần một dòng yêu cầu hợp lệ.")
        if step == "calculate":
            # Không có gì để nhập: tính ngay, action_apply vẫn kiểm quyền và khóa hồ sơ.
            return self.env["refund.flow"].create(
                {"case_id": self.id, "step": step, "revision": self.version}).action_apply()
        defaults = ({"default_quantity": sum(self._pending_lines().mapped("requested_qty"))}
                    if step == "receive" else {})
        if step == "serial":
            defaults = {"default_serial_decision": self.env.context.get("serial_decision")}
        if step == "resolve":
            defaults = {"default_resolution": self.env.context.get("resolution"),
                        "default_assessment": self.current_assessment_id.id}
        if step == "reserve":
            source = self.line_id.sale_line_id or self.line_id.pos_line_id
            partner = source.order_id.partner_id
            address = source.order_id.partner_shipping_id if self.line_id.sale_line_id else partner
            products = self.line_ids.sale_line_id.product_id or self.line_ids.pos_line_id.product_id
            state = address.state_id if (address.state_id and address.state_id.country_id.code == "VN") else self.env["res.country.state"]
            if "vn_ward_id" in address._fields and address.vn_ward_id:
                pickup_ward = address.vn_ward_id.name
            elif "vn_ward_id" in address._fields:
                city = (address.city or "").strip()
                pickup_ward = city if city and city.lower() != (state.name or "").strip().lower() else False
            else:
                pickup_ward = address.street2 or False
            defaults = {
                "default_pickup_name": address.name or partner.name,
                "default_pickup_phone": address.phone or partner.phone,
                "default_pickup_address": address.street,
                "default_pickup_province_id": state.id or False,
                "default_pickup_ward": pickup_ward,
                "default_pickup_province": state.name or address.city,
                "default_grams": round(sum((x.sale_line_id or x.pos_line_id).product_id.weight * x.requested_qty for x in self.line_ids) * 1000),
                "default_length": max(products.mapped("return_length")),
                "default_width": max(products.mapped("return_width")),
                "default_height": sum((x.sale_line_id or x.pos_line_id).product_id.return_height * x.requested_qty for x in self.line_ids),
            }
        return {
            "type": "ir.actions.act_window", "res_model": "refund.flow",
            "view_mode": "form", "target": "new", "name": STEPS[step][0],
            "context": {"default_case_id": self.id, "default_step": step,
                        "default_revision": self.version, "dialog_size": "medium", **defaults},
        }


class ReturnFlow(models.TransientModel):
    _name = "refund.flow"
    _description = "Xử lý yêu cầu trả hàng"

    case_id = fields.Many2one("refund.case", required=True, ondelete="cascade")
    step = fields.Selection([(key, item[0]) for key, item in STEPS.items()], required=True)
    revision = fields.Integer(required=True)
    assessment = fields.Integer()
    resolution = fields.Selection([("accept", "Xác nhận theo kết quả kho"),
                                   ("recheck", "Yêu cầu kiểm tra lại"),
                                   ("reject", "Từ chối yêu cầu")], string="Cách xử lý")
    decision_note = fields.Text(string="Lý do quyết định",
        help='Ghi căn cứ để người sau xem lại được trong nhật ký.')
    product = fields.Char(compute="_show_products")
    inspection_line = fields.Many2one("refund.case.line", compute="_show_products")

    @api.depends("case_id", "step", "case_id.version")
    def _show_products(self):
        for w in self:
            lines = w.case_id.line_ids
            line = lines.filtered(lambda x: not x.inspected_at)[:1] if w.step == "inspect" else lines[:1]
            w.inspection_line = line
            w.requested = sum((w.case_id._pending_lines() if w.step == "receive" else lines).mapped("requested_qty"))
            pending = w.case_id._pending_lines() if w.step == "receive" else lines
            w.product = (f"{line.return_product} × {line.requested_qty}" if w.step == "inspect" and line
                         # Nhận món bổ sung thì chỉ ghi món đang chờ, không kể món đã nhận.
                         else ", ".join(pending.mapped("return_product")) if len(pending) < len(lines)
                         else w.case_id.flow_product)

    order_code = fields.Char(related="case_id.flow_order")
    requested = fields.Integer(compute="_show_products")
    reason = fields.Selection(related="inspection_line.reason_code")
    serials = fields.Text(string="Sê-ri trả hàng",
        help='Số sê-ri in trên sản phẩm, dùng để đối chiếu đúng chiếc đã bán.')
    serial_hint = fields.Char(compute="_serial_hint")
    quantity = fields.Integer(string="Số lượng thực nhận",
        help='Số món kho thực sự nhận được, đếm tại chỗ.')
    condition = fields.Selection(CONDITIONS, string="Kết quả kiểm hàng",
        help='Tình trạng kho thấy khi kiểm, không phải lý do khách khai.')
    seal = fields.Selection(SEALS, string="Niêm phong",
        help='Tem hoặc màng niêm phong của sản phẩm lúc nhận lại.')
    inspection_photo = fields.Image(string="Ảnh kiểm hàng", max_width=1600, max_height=1600)
    inspection_note = fields.Text(string="Ghi chú kiểm hàng")
    disposition = fields.Selection(DESTINATIONS, string="Kho nhận hàng nếu chấp nhận trả", default="fault",
        help="Kho sẽ chuyển món này đến đâu nếu yêu cầu được chấp nhận. Chưa chuyển ngay.")
    missing_box = fields.Boolean(string="Thiếu hộp")
    inspection_category = fields.Char(compute="_inspection_category")
    account_logout_status = fields.Selection(
        selection=lambda self: self.env["refund.case.line"].fields_get(["account_logout_status"])["account_logout_status"]["selection"],
        string="Đăng xuất tài khoản", default="unknown",
    )
    activation_status = fields.Selection(
        selection=lambda self: self.env["refund.case.line"].fields_get(["activation_status"])["activation_status"]["selection"],
        string="Trạng thái kích hoạt", default="unknown",
    )
    missing_accessory_count = fields.Integer(string="Số loại phụ kiện thiếu",
        help='Đếm số loại, không đếm số cái. Thiếu 2 dây cùng loại vẫn là 1.')
    missing_accessories = fields.Text(string="Phụ kiện thiếu")
    complete = fields.Boolean(string="Đã ghi nhận phụ kiện và xác nhận quà tặng, số sê-ri khớp",
        help='Tick khi đã đối chiếu phụ kiện, quà tặng và số sê-ri với đơn hàng.')

    available_rule_ids = fields.Many2many(
        "refund.inspection.rule", "refund_flow_available_rule_rel", compute="_preview_inspection",
    )
    inspection_rule_ids = fields.Many2many(
        "refund.inspection.rule", "refund_flow_selected_rule_rel", string="Tình trạng bổ sung",
    )
    policy_caption = fields.Char(compute="_preview_inspection")
    policy_warning = fields.Char(compute="_preview_inspection")
    seal_rule = fields.Char(compute="_preview_inspection")
    box_rule = fields.Char(compute="_preview_inspection")
    accessory_rule = fields.Char(compute="_preview_inspection")

    preview_base = fields.Char(compute="_inspection_totals")
    preview_fees = fields.Char(compute="_inspection_totals")
    preview_refund = fields.Char(compute="_inspection_totals")
    preview_note = fields.Char(compute="_inspection_totals")

    @api.depends("policy_warning", "inspection_rule_ids", "available_rule_ids", "condition", "seal",
                 "missing_box", "missing_accessory_count", "activation_status", "account_logout_status",
                 "inspection_line", "case_id.version", "step")
    def _inspection_totals(self):
        for w in self:
            w.preview_base = w.preview_fees = w.preview_refund = w.preview_note = False
            if w.step != "inspect" or not w.condition or w.policy_warning:
                continue
            if w.inspection_rule_ids - w.available_rule_ids:
                w.preview_note = "Kiểm tra lại các mục đã chọn sau khi đổi kết quả kho."
                continue
            if any(rule.kind == "review" for rule in w.inspection_rule_ids):
                w.preview_note = "Có dấu hiệu cần xác minh. Tạm dừng tính tiền."
                continue
            if not w.seal:
                w.preview_note = "Chọn niêm phong để xem tiền hoàn dự kiến."
                continue
            try:
                w._preview_line_amount()
            except (AccessError, PermissionDeniedError):
                w.preview_note = "Tài khoản không có quyền xem đủ dữ liệu thanh toán. Kho vẫn có thể ghi nhận hiện trạng."
            except (UserError, RefundServiceError):
                w.preview_note = "Chưa đọc được đầy đủ dữ liệu đơn hoặc thanh toán. Tiếp nhận sẽ kiểm tra khi tính tiền."

    def _preview_line_amount(self):
        # Read only, with the current user's access. No state change, lock or assessment.
        case, line = self.case_id, self.inspection_line
        if (not line or case.state != "received" or case.cancel_hold == "requested"
                or line.received_qty != line.requested_qty or line.serial_status in SERIAL_PENDING
                or line.gift_evidence or not case.requested_at):
            self.preview_note = "Cần đối chiếu hồ sơ và hàng đã nhận trước khi tính tiền."
            return
        policy = self._inspection_policy()
        source = line.sale_line_id or line.pos_line_id
        order = read_order_snapshot(self.env["refund.order.source"]._session(),
                                    "sales" if line.sale_line_id else "pos", source.order_id.id)
        item = next((x for x in order.lines if x.line_ref.line_id == source.id), None)
        if not policy or not item or not item.delivered_qty or item.held_qty < line.requested_qty:
            self.preview_note = "Cần đối chiếu số lượng đã giao và số lượng đang giữ."
            return
        ticket, order = self._calculation_inputs(case, line, source, order, item, preview=True)
        eligibility = check_eligibility(ticket, order, policy, datetime.now(UTC))
        result = calculate_refund(ticket, order, policy, eligibility)
        if result.blocked_reason or result.refund_amount is None:
            self.preview_note = {
                "unpaid": "Đơn chưa thu tiền. Không phát sinh chi hoàn.",
                "full_group": "Cần trả đủ nhóm sản phẩm trước khi tính tiền.",
                "deductions_exceed_price": "Tổng khoản trừ vượt giá thực trả. Cần kiểm tra lại.",
            }.get(result.blocked_reason, "Chưa đủ điều kiện đề xuất tiền hoàn. Tiếp nhận cần đối chiếu thêm.")
            return
        fees = sum(amount for _, amount in result.deductions)
        self.preview_base = f"{result.refund_amount + fees:,}đ".replace(",", ".")
        self.preview_fees = f"{fees:,}đ".replace(",", ".")
        self.preview_refund = f"{result.refund_amount:,}đ".replace(",", ".")

    @api.onchange("missing_accessory_count")
    def _clear_accessory_names(self):
        if self.missing_accessory_count == 0:
            self.missing_accessories = False

    def _inspection_policy(self):
        case = self.case_id
        line = self.inspection_line
        if (self.step != "inspect" or not line or not case.verified_at or not case.verified_by_id
                or case.company_id != self.env.company):
            return None
        source = line.sale_line_id or line.pos_line_id
        source.check_access("read")
        # Same restricted access to the verified Sales order as in action_apply.
        order = source.order_id.sudo() if line.sale_line_id else source.order_id
        if (order.company_id != case.company_id or order.name != case.verification_ref
                or order.partner_id != case.partner_id):
            return None
        return self.env["refund.policy"]._policy_at_purchase(
            source, "sales" if line.sale_line_id else "pos", order.date_order,
        )

    @api.onchange("condition")
    def _keep_applicable_rules(self):
        if self.step == "inspect":
            self.inspection_rule_ids = self.inspection_rule_ids & self.available_rule_ids

    @api.depends("step", "inspection_line", "reason", "condition", "seal",
                 "missing_box", "missing_accessory_count")
    def _preview_inspection(self):
        for w in self:
            w.available_rule_ids = False
            w.policy_caption = w.policy_warning = False
            w.seal_rule = w.box_rule = w.accessory_rule = False
            if w.step != "inspect":
                continue
            policy = w._inspection_policy()
            if not policy or policy.missing_data:
                w.policy_warning = "Chưa xác định được chính sách lúc mua. Ghi nhận hiện trạng, chưa tính phí."
                continue
            w.policy_caption = f"{policy.policy_code} · Bản {policy.version} · Hạn hoàn {policy.return_window_days} ngày"
            if not w.condition:
                w.policy_warning = "Chọn kết quả kiểm hàng để xem mức trừ."
                continue
            # A D19 acceptance will evaluate the warehouse finding, not the original claim.
            mismatch = finding_mismatch(w.reason, w.condition)
            reason = FINDING_REASONS.get(w.condition, w.reason) if mismatch else w.reason
            if w.reason == "other" or (w.reason in DEFECT_OR_WRONG_ITEM and w.condition == "khong_loi"):
                w.policy_warning = "Chưa xác nhận được lý do trả. Cần xác minh trước khi tính phí."
                continue
            w.available_rule_ids = self.env["refund.inspection.rule"].browse([
                r["id"] for r in policy.parameters["inspection_rules"] if reason in r["reasons"]
            ])
            if mismatch:
                w.policy_warning = "Kết quả kho khác lời khách. Ghi nhận theo thực tế và chờ xác minh trước khi tính phí."
                continue
            opened, box, accessory = inspection_rates(w.reason, policy)
            if w.reason in CHANGE_OF_MIND:
                w.seal_rule = (f"Đã mở · trừ {opened}%" if w.seal == "broken" else
                               "Không trừ phí mở hộp" if w.seal else f"Nếu đã mở · trừ {opened}%")
            else:
                w.seal_rule = "Không trừ phí mở hộp"
            if box is None:
                w.box_rule = "Miễn phí thiếu hộp do lỗi NSX hoặc giao sai"
            elif not box:
                w.box_rule = "Miễn phí thiếu hộp"
            else:
                w.box_rule = f"Trừ {box}%" if w.missing_box else f"Nếu thiếu · trừ {box}%"
            count = w.missing_accessory_count
            if count < 0:
                w.policy_warning = "Số loại phụ kiện thiếu không được âm."
            elif not accessory or not accessory_fee_enabled(w.reason, policy):
                w.accessory_rule = "Miễn phí phụ kiện thiếu"
            else:
                w.accessory_rule = (f"{count} × {accessory}% = {count * accessory}%" if count
                                    else f"Nếu thiếu · trừ {accessory}% mỗi loại")

    @api.depends("inspection_line", "inspection_line.sale_line_id.product_id.categ_id.name",
                 "inspection_line.pos_line_id.product_id.categ_id.name")
    def _inspection_category(self):
        for wizard in self:
            wizard.inspection_category = _inspection_category_for_line(wizard.inspection_line)

    available_lots = fields.Many2many("stock.lot", compute="_lot_options")
    selected_lots = fields.Many2many("stock.lot", "refund_flow_selected_lot_rel", string="Sê-ri cần trả")
    serial_escalate = fields.Boolean(string="Không đối chiếu được sê-ri, chuyển Quản lý xác minh")
    serial_photo = fields.Image(string="Ảnh chụp sê-ri", max_width=1600, max_height=1600)
    serial_note = fields.Text(string="Ghi chú cho Quản lý")
    serial_decision = fields.Selection([("accept", "Đúng chiếc đã giữ"),
                                        ("reject", "Không chấp nhận, trả lại khách")], string="Quyết định")
    handed_back = fields.Boolean(string="Đã trả lại hàng cho khách")
    serial_expected = fields.Char(related="case_id.serial_expected")
    serial_report_read = fields.Char(related="case_id.serial_report_read")
    serial_report_note = fields.Text(related="case_id.serial_report_note")
    serial_report_photo = fields.Image(related="case_id.serial_report_photo")
    serial_required = fields.Boolean(compute="_lot_options")
    needs_serial = fields.Boolean(compute="_lot_options")
    decided_serials = fields.Char(string="Sê-ri của chiếc đang giữ")
    choose_serial = fields.Boolean(compute="_lot_options")
    taken_note = fields.Text(compute="_compute_taken_note", string="Sê-ri đang ở Ticket khác")

    @api.depends("case_id", "step")
    def _compute_taken_note(self):
        for w in self:
            case = w.case_id
            lines = case.sudo().line_ids.filtered(
                lambda x: (x.sale_line_id or x.pos_line_id).product_id.tracking == "serial")
            notes = [case._taken_serials(x, case.sudo()._outgoing(x).move_line_ids.lot_id)
                     for x in lines] if w.step == "reserve" else []
            w.taken_note = "\n".join(filter(None, notes)) or False

    @api.depends("case_id", "step")
    def _lot_options(self):
        for w in self:
            lots = self.env["stock.lot"]
            for line in w.case_id.line_ids:
                # Đã giữ hàng rồi (khách tự gửi) thì chỉ còn đặt vận chuyển, không chọn lại sê-ri.
                if w.step == "reserve" and w.case_id.state == "verified":
                    options = w.case_id._available_lots(line)
                    if len(options) > line.requested_qty:
                        lots |= options
            # Gán cả tập rỗng cũng đòi quyền đọc lô; người không có quyền kho vẫn phải lưu được các bước khác.
            (w if lots else w.sudo()).available_lots = lots
            w.choose_serial = bool(lots)
            unknown = w._unknown_serial_lines() if w.case_id else w.env["refund.case.line"]
            w.serial_required = w.step == "receive" and bool(
                unknown or any(w.case_id.line_ids.mapped("reserved_serials")))
            w.needs_serial = w.step == "serial" and bool(unknown)

    def _unknown_serial_lines(self):
        """Dòng có sê-ri mà chưa biết chiếc nào, vì khách không nhập lúc gửi (FR17)."""
        return self.case_id.sudo()._pending_lines().filtered(
            lambda x: not x.reserved_serials and (x.sale_line_id or x.pos_line_id).product_id.tracking == "serial")

    def _assign_serials(self, case, codes: list[str]) -> None:
        """Ghi sê-ri cho dòng chưa biết chiếc nào, chỉ nhận sê-ri của đúng đơn và chưa ai giữ.

        Dòng không khớp đủ thì để trống, phần kiểm chênh lệch sẽ chặn hoặc chuyển Quản lý.
        """
        spare = set(codes) - set(self._expected_serials())
        for line in self._unknown_serial_lines():
            names = sorted(spare & set(case.sudo()._available_lots(line).mapped("name")))
            if len(names) == line.requested_qty:
                line.sudo().write({"reserved_serials": "\n".join(names)})
                spare -= set(names)

    def _entered_serials(self) -> list[str]:
        # Máy quét xuống dòng sau mỗi mã; gõ tay thường cách nhau bằng dấu phẩy.
        return [code.strip() for code in re.split(r"[,\n]", self.serials or "") if code.strip()]

    def _expected_serials(self) -> list[str]:
        return [code for line in self.case_id._pending_lines() for code in (line.reserved_serials or "").splitlines()]

    def _serial_gap(self) -> tuple[Counter, Counter]:
        """Sê-ri còn thiếu và sê-ri lạ so với số đã giữ."""
        actual, expected = Counter(self._entered_serials()), Counter(self._expected_serials())
        return expected - actual, actual - expected

    @staticmethod
    def _gap_text(missing: Counter, extra: Counter) -> str:
        return " ".join(filter(None, [
            missing and f"Thiếu: {', '.join(missing.elements())}.",
            extra and f"Thừa: {', '.join(extra.elements())}."]))

    @api.depends("case_id", "serials", "serial_escalate")
    def _serial_hint(self):
        for w in self:
            need = len(w._expected_serials()) + int(sum(w._unknown_serial_lines().mapped("requested_qty")))
            hint = need and (f"Mỗi mã một dòng hoặc cách nhau bằng dấu phẩy. "
                             f"Đã nhập {len(w._entered_serials())}/{need} mã.")
            if need and w.serial_escalate:
                missing, extra = w._serial_gap()
                outcome = ("Sẽ báo sê-ri khác, Quản lý chỉ được từ chối." if extra
                           else "Sẽ báo tem không đọc được." if missing else "")
                hint = " ".join(filter(None, [
                    hint, w._gap_text(missing, extra), outcome,
                    "Mã không đọc trọn thì để trống, ghi phần đọc được vào ghi chú."]))
            w.serial_hint = hint

    def _receive_note(self) -> str | None:
        """Ghi chú kèm sự kiện nhận hàng."""
        return None

    def action_apply(self) -> dict:
        self.ensure_one()
        self.check_access("read")
        case = self.case_id
        case.check_access("read")
        required_role = (
            "manager"
            if (self.step == "resolve" and self.resolution == "reject")
            else STEPS[self.step][1]
        )
        if not self.env.user.has_group("refund_agent.group_refund_" + required_role):
            raise AccessError("Thiếu quyền thực hiện bước này.")
        self.env.cr.execute("SELECT id FROM refund_case WHERE id=%s FOR UPDATE", [case.id])
        case.invalidate_recordset()
        if (case.company_id != self.env.company or case._cancel_blocks(self.step)
                or case.version != self.revision or not case.line_ids
                or (self.step not in ("cancel", "cancel_shipping") and case._next_step() != self.step)):
            raise UserError("Hồ sơ đã thay đổi hoặc đang chờ hủy. Hãy tải lại Ticket.")
        if self.step == "cancel":
            return self._cancel(case)
        if self.step == "cancel_shipping":
            return self._cancel_shipping(case)
        if self.step == "serial":
            return self._decide_serial(case)
        if self.step == "resolve" and self.resolution == "reject":
            return self._resolve(case)
        line = self.inspection_line
        line.check_access("read")
        source = line.sale_line_id or line.pos_line_id
        source.check_access("read")
        order = source.order_id
        if self.step in ("receive", "inspect") and line.sale_line_id:
            # Kho chỉ đối chiếu đơn gắn với dòng đã xác minh. Không cấp quyền xem đơn Sales.
            if not case.verified_at or not case.verified_by_id or not case.verification_ref:
                raise UserError("Cần xác minh đơn trước khi nhận hoặc kiểm hàng.")
            order = order.sudo()
        else:
            order.check_access("read")
        if order.company_id != case.company_id or (case.partner_id and case.partner_id != order.partner_id):
            raise UserError("Khách hàng hoặc công ty không khớp với đơn gốc.")
        if self.step in ("reserve", "calculate"):
            case.check_access("write")
        if (not case.verified_by_id or not case.verified_at
                or case.verification_ref != order.name):
            raise UserError("Cần đối chiếu lại đơn gốc và thông tin xác minh.")
        if self.step == "resolve":
            return self._resolve(case)
        if self.step == "reserve" and case.state == "waiting_return":
            # Khách tự gửi trên trang: hàng đã giữ, chỉ còn chốt cách trả.
            case.sudo()._start_return(self)
            return {"type": "ir.actions.client", "tag": "reload"}
        if self.step == "receive":
            if self.quantity != sum(case._pending_lines().mapped("requested_qty")):
                raise UserError("Cần nhận đủ số lượng từng sản phẩm.")
            if self.serial_escalate:
                return self._report_serial(case)
            self._assign_serials(case, self._entered_serials())
            missing, extra = self._serial_gap()
            if missing or extra:
                raise UserError("Sê-ri thực nhận chưa khớp với Ticket. " + self._gap_text(missing, extra))
            self._receive_goods(case, self._receive_note())
        elif self.step == "inspect":
            if not self.condition or not self.seal or not self.complete or line.received_qty != line.requested_qty:
                raise UserError("Cần kiểm đủ hàng, niêm phong và đối chiếu phụ kiện trước khi tiếp tục.")
            if not self.disposition or (self.condition == "loi_nsx" and self.disposition == "stock"):
                raise UserError("Chọn nơi nhận hàng. Sản phẩm lỗi không được nhập kho bán.")
            if self.condition == "loi_nsx" and not self.inspection_photo:
                raise UserError("Hàng lỗi cần có ảnh kiểm hàng.")
            category = _refund_category(source.sudo().product_id)
            _check_product_status(category, self.account_logout_status, self.activation_status)
            _check_accessories(self.missing_accessory_count, self.missing_accessories)
            if self.inspection_rule_ids - self.available_rule_ids:
                raise UserError("Điều khoản không áp dụng cho đơn này. Hãy mở lại phiếu kiểm hàng.")
            case._log_event("inspection_policy", rule_code="D18", reason=" · ".join(filter(None, [
                line.return_product, self.policy_caption, self.policy_warning, self.seal_rule,
                "Thiếu hộp" if self.missing_box else "Đủ hộp", self.box_rule if self.missing_box else None,
                f"Thiếu {self.missing_accessory_count} loại" if self.missing_accessory_count else "Đủ phụ kiện",
                self.missing_accessories, self.accessory_rule if self.missing_accessory_count else None,
                *self.inspection_rule_ids.mapped("display_name"),
                "Đã đối chiếu quà tặng và sê-ri",
            ])))
            now = fields.Datetime.now()
            line.write({"inspection_rule_ids": [fields.Command.set(self.inspection_rule_ids.ids)],
                        "missing_accessory_count": self.missing_accessory_count,
                        "missing_accessories": self.missing_accessories,
                        "account_logout_status": self.account_logout_status,
                        "activation_status": self.activation_status,
                        "inspection_photo": self.inspection_photo, "inspection_note": self.inspection_note,
                        "disposition": self.disposition, "condition_code": self.condition, "return_seal": self.seal,
                        "box_missing": self.missing_box, "inspected_by_id": self.env.uid,
                        "inspected_at": now, "inspection_state": "inspected",
                        "eligible_qty": line.received_qty})
            # Lưu 1 biên bản kiểm hàng bất biến theo đúng chính sách lúc mua để CSKH & Quản lý đối chiếu.
            policy = self._inspection_policy()
            report_model = self.env["refund.inspection.report"].sudo()
            round_no = report_model.search_count([("line_id", "=", line.id)]) + 1
            selected_ids = set(self.inspection_rule_ids.ids)
            checklist = [
                {"id": r.id, "label": r.display_name, "kind": r.kind, "checked": r.id in selected_ids}
                for r in self.available_rule_ids
            ]
            checked_lines = [
                item for item in (
                    self.seal_rule,
                    f"Thiếu hộp · {self.box_rule}" if self.missing_box else "Đủ hộp",
                    f"Thiếu {self.missing_accessory_count} loại phụ kiện: {self.missing_accessories}"
                    if self.missing_accessory_count else "Đủ phụ kiện",
                    *self.inspection_rule_ids.mapped("display_name"),
                ) if item
            ]
            report_model.create({
                "name": f"BB-{case.name}-{round_no}",
                "case_id": case.id,
                "line_id": line.id,
                "round_no": round_no,
                "inspected_by_id": self.env.uid,
                "inspected_at": now,
                "policy_id": policy.policy_id if policy and policy.policy_id else False,
                "policy_label": self.policy_caption or False,
                "product_name": line.return_product,
                "requested_qty": line.requested_qty,
                "received_qty": line.received_qty,
                "reason_code": line.reason_code,
                "condition_code": self.condition,
                "return_seal": self.seal,
                "disposition": self.disposition,
                "box_missing": self.missing_box,
                "missing_accessory_count": self.missing_accessory_count,
                "missing_accessories": self.missing_accessories or False,
                "account_logout_status": self.account_logout_status,
                "activation_status": self.activation_status,
                "checked_rules_text": "\n".join(checked_lines) or False,
                "checklist_json": checklist,
                "inspection_photo": self.inspection_photo,
                "inspection_note": self.inspection_note or False,
                "preview_refund_display": self.preview_refund or self.preview_note or False,
            })
            # Inspection has write access to the line only. Limit elevation to the fixed transition.
            if all(case.line_ids.mapped("inspected_at")):
                case.sudo()._transition_state(case.state, "inspected", rule_code="D18")
            else:
                return case.action_flow()
        else:
            try:
                rows = []
                for x in case.line_ids.sorted(lambda x: (x.sale_line_id or x.pos_line_id).id):
                    rows.append((x, self._evaluate(case, x, x.sale_line_id or x.pos_line_id)))
                if self.step == "reserve":
                    case.sudo()._prepare_receipt()
                    case._start_return(self)
                    case._transition_state("verified", "waiting_return", rule_code="D31")
                else:
                    self._finish(case, rows)
            except RefundServiceError as error:
                raise UserError(str(error)) from error
        return {"type": "ir.actions.client", "tag": "reload"}

    def _receive_goods(self, case, reason: str | None) -> None:
        """Nhập đúng lô đã giữ rồi ghi nhận hàng. Người gọi đã kiểm quyền và khóa Ticket."""
        case = case.sudo()
        lines = case._pending_lines()
        case._validate_receipt()
        for x in lines:
            values = {"received_qty": x.requested_qty}
            if x.sale_line_id:
                values["return_move_id"] = case._receipt_move(x).id
            if x.reserved_serials:
                values["serial_status"] = "matched"
            x.write(values)
        case._transition_state("waiting_return", "received", reason=reason, rule_code="D17")

    def _report_serial(self, case) -> dict:
        """Cửa hàng tạm giữ hàng, chưa nhập kho, chờ Quản lý quyết định."""
        if case.added_picking_ids:
            raise UserError("Món bổ sung sai sê-ri thì không nhận. Trả lại khách rồi Tiếp nhận ghi Khách không trả đủ.")
        self._assign_serials(case, self._entered_serials())
        missing, extra = self._serial_gap()
        unknown = self._unknown_serial_lines()
        unread = max(0, int(sum(unknown.mapped("requested_qty"))) - sum(extra.values()))
        if not missing and not unknown:
            raise UserError("Không thiếu sê-ri nào đã giữ. Xóa mã không đọc được khỏi ô sê-ri, "
                            "hoặc bỏ chọn chuyển Quản lý nếu hàng khớp.")
        if set(extra) & set(self._expected_serials()):
            raise UserError("Một mã sê-ri được nhập nhiều lần. Kiểm tra lại trước khi chuyển Quản lý.")
        note = (self.serial_note or "").strip()
        if not note or not self.serial_photo:
            raise UserError("Cần ảnh sê-ri trên hàng và ghi chú trước khi chuyển Quản lý.")
        # Đọc được một mã lạ nghĩa là có chiếc khác; còn lại là tem không đọc được.
        status = "mismatched" if extra else "unreadable"
        case.sudo().write({"serial_report_read": ", ".join(self._entered_serials()) or False,
                           "serial_report_note": note, "serial_report_photo": self.serial_photo})
        for line in case.line_ids:
            if Counter((line.reserved_serials or "").splitlines()) & missing or line.id in unknown.ids:
                line.sudo().write({"serial_status": status})
        label = "Sê-ri khác" if extra else "Không đọc được sê-ri"
        gap = " ".join(filter(None, [self._gap_text(missing, extra), unread and f"Chưa đọc được {unread} mã."]))
        case._log_event("serial_report", reason=f"{label} · {gap} {note}",
                        rule_code="CS-3.4")
        return {"type": "ir.actions.client", "tag": "reload"}

    def _decide_serial(self, case) -> dict:
        note = (self.decision_note or "").strip()
        if not self.serial_decision or not note:
            raise UserError("Cần chọn quyết định và ghi căn cứ.")
        label = dict(self._fields["serial_decision"].selection)[self.serial_decision]
        if self.serial_decision == "accept":
            if case.serial_mismatched:
                raise UserError("Sê-ri trên hàng khác số đã giữ, không được nhận vào lô này.")
            unknown = self._unknown_serial_lines()
            if unknown:
                codes = [c.strip() for c in re.split(r"[,\n]", self.decided_serials or "") if c.strip()]
                self._assign_serials(case, codes)
                if self._unknown_serial_lines() or set(codes) - set(self._expected_serials()):
                    raise UserError("Nhập đúng sê-ri của đơn này cho chiếc đang giữ.")
            case._log_event("serial_decision", reason=f"{label} · {note}", rule_code="CS-3.4")
            self._receive_goods(case, f"Quản lý xác nhận đúng chiếc · {note}")
        else:
            if not self.handed_back:
                raise UserError("Cần trả lại hàng cho khách trước khi hủy yêu cầu.")
            case._log_event("serial_decision", reason=f"{label} · {note}", rule_code="CS-3.4")
            # Đã trả hàng nên không còn giữ của khách; hủy để nhả sê-ri.
            case.sudo()._transition_state("waiting_return", "cancelled", reason=f"{label} · {note}",
                                          rule_code="CS-3.4",
                                          settlement=SettlementState(
                                              handoff_confirmed=True, cancel_hold=case.cancel_hold,
                                              cancel_version=case.cancel_version or None))
        return {"type": "ir.actions.client", "tag": "reload"}

    def _reserve_serials(self, line, source, returned):
        if source.product_id.tracking != "serial":
            return
        case = line.case_id
        delivered = case._outgoing(line).move_line_ids.lot_id
        available = case._available_lots(line)
        # Không tự đổi sang chiếc khác khi sê-ri nhân viên chọn vừa bị Ticket khác giữ.
        wanted = self.selected_lots & delivered
        if not wanted and len(available) < line.requested_qty:
            wanted = delivered
        if taken := case._taken_serials(line, wanted):
            raise UserError(taken)
        selected = available if len(available) == line.requested_qty else self.selected_lots & available
        if len(selected) != line.requested_qty or selected - available:
            raise UserError("Chọn đúng số sê-ri còn được trả từ phiếu xuất.")
        line.sudo().write({"reserved_serials": "\n".join(selected.mapped("name"))})

    def _compose_reason(self, quick_field: str, note: str | bool) -> str:
        text = (note or "").strip()
        quick = self[quick_field]
        if not quick or quick == "other":
            return text
        label = dict(self._fields[quick_field].selection).get(quick, "")
        return f"{label} · {text}" if text else label

    def _cancel_shipping(self, case):
        case.check_access("write")
        if case._next_step() != "shipping" or case.shipping_status not in ("ready", "failed"):
            raise UserError("Chỉ được hủy vận đơn khi đang chờ lấy hàng hoặc lấy thất bại.")
        reason = self._compose_reason("cancel_shipping_reason", self.decision_note)
        if not reason:
            raise UserError("Cần ghi lý do hủy vận đơn.")
        return case._shipping_update("cancel", reason=reason)

    def _cancel(self, case):
        case.check_access("write")
        if not case.can_cancel:
            raise UserError("Cửa hàng đã nhận hàng hoặc vận đơn còn hiệu lực. Không thể hủy yêu cầu.")
        reason = self._compose_reason("cancel_ticket_reason", self.decision_note)
        if not reason:
            raise UserError("Cần ghi lý do hủy.")
        # Trạng thái đã hủy không còn giữ số lượng; phiếu nhập trả chưa nhận bị hủy theo.
        case._transition_state(case.state, "cancelled", reason=reason, rule_code="D31")
        return {"type": "ir.actions.client", "tag": "reload"}

    def _resolve(self, case):
        rejected = self.resolution == "reject"
        if rejected:
            case.check_access("read")
            if not self.env.user.has_group("refund_agent.group_refund_manager"):
                raise AccessError("Cần quyền duyệt để từ chối yêu cầu.")
        else:
            case.check_access("write")
            if not self.env.user.has_group("refund_agent.group_refund_intake"):
                raise AccessError("Cần quyền tiếp nhận để xử lý chênh lệch.")
        row = case.current_assessment_id
        if row.id != self.assessment or case.state != "inspected" or row.case_version != case.version:
            raise UserError("Kết quả đã thay đổi. Mở lại Ticket.")
        if self.resolution == "accept" and case._needs_rule_review():
            raise UserError("Cần kiểm lại điều khoản đã đánh dấu trước khi tính tiền.")
        note = (self.decision_note or "").strip()
        if not self.resolution or (rejected and not note):
            raise UserError("Cần ghi lý do từ chối.")
        ids = case._mismatch_ids()
        if not ids or not set(ids).issubset(case.line_ids.ids):
            raise UserError("Không còn dòng cần đối chiếu.")
        label = dict(self._fields["resolution"].selection)[self.resolution]
        case._log_event("inspection_resolution", reason=f"{label} · {note or case.finding}", rule_code="D19")
        if self.resolution == "recheck":
            case.sudo().write({"current_assessment_id": False, "approved_assessment_id": False})
            case.line_ids.filtered(lambda x: x.id in ids).sudo().write(
                {"inspected_at": False, "inspection_state": "not_inspected"})
            case._transition_state("inspected", "received", reason=label, rule_code="D19")
        elif rejected:
            result = self.env["refund.assessment"].sudo().create({
                "company_id": case.company_id.id, "case_id": case.id, "case_name": case.name,
                "case_version": case.version, "evaluated_at": fields.Datetime.now(),
                "route": "reject", "amount_status": "not_applicable",
                "explanation": "Từ chối yêu cầu · " + note,
                "evidence": {"previous": row.id, "collected": row.sudo().evidence.get("collected"),
                             "settlement": {"total": 0, "methods": [], "approver": None}},
            })
            # Giữ quyền nội bộ: Quản lý không có quyền sửa Ticket nhưng được ghi quyết định này.
            result._attach_to_case(case)
        else:
            rows = []
            for line in case.line_ids.sorted(lambda x: (x.sale_line_id or x.pos_line_id).id):
                reason = line.reason_code
                if line.id in ids:
                    reason = FINDING_REASONS.get(line.condition_code)
                    if not reason:
                        raise UserError("Cần kiểm tra lại kết luận kho.")
                rows.append((line, self._evaluate(case, line, line.sale_line_id or line.pos_line_id, reason)))
            self._finish(case, rows)
        return {"type": "ir.actions.client", "tag": "reload"}

    def _evaluate(self, case, line, source, effective_reason=None):
        # REPEATABLE READ: tạo phiên bản dòng mới để giao dịch giữ đồng thời
        # phải đọc lại trên lần retry của Odoo, kể cả khi hai Ticket khác nhau.
        if self.step == "reserve":
            lock_source_lines(self.env.cr, "sales" if line.sale_line_id else "pos", source.ids)
        elif line.sale_line_id:
            self.env.cr.execute("SELECT id FROM sale_order_line WHERE id=%s FOR UPDATE", [source.id])
        else:
            self.env.cr.execute("SELECT id FROM pos_order_line WHERE id=%s FOR UPDATE", [source.id])
        session = self.env["refund.order.source"]._session()
        order = read_order_snapshot(session, "sales" if line.sale_line_id else "pos", source.order_id.id)
        item = next((x for x in order.lines if x.line_ref.line_id == source.id), None)
        if not item or not item.delivered_qty:
            raise UserError("Chưa có xác nhận giao hàng. Hãy kiểm tra phiếu giao của đơn gốc.")
        if self.step == "reserve":
            available = available_quantity(item)
            if not 0 < line.requested_qty <= available:
                raise UserError("Số lượng còn lại không đủ cho yêu cầu này.")
            self._reserve_serials(line, source, item.returned_qty)
            return
        if (line.condition_code or "").strip().lower() in ("", "unknown"):
            raise UserError("Thiếu kết quả kiểm hàng.")
        _check_accessories(line.missing_accessory_count, line.missing_accessories)
        if (not line.inspected_at or not line.return_seal
                or line.serial_status in SERIAL_PENDING or line.gift_evidence
                or line.inspection_state != "inspected" or item.held_qty < line.requested_qty):
            raise UserError("Cần đối chiếu kết quả kiểm hàng và số lượng trước khi tính.")
        if case.state == "waiting_confirm":
            case._transition_state("waiting_confirm", "inspected", reason="Tính lại phương án", rule_code="D26")
        if case.cancel_hold == "requested" or case.approved_assessment_id:
            raise UserError("Không tính lại khi đang xét hủy hoặc còn bản đã duyệt.")
        if case.extra_refund and len(case.line_ids) != 1:
            raise UserError("Cần phân bổ bồi thường trước khi tính Ticket nhiều dòng.")
        ticket, order = self._calculation_inputs(case, line, source, order, item, effective_reason)
        return self.env["refund.assessment"]._record_from_snapshots(
            ticket, order, compensation_reason=case.extra_refund_reason if case.extra_refund else None,
        )

    def _calculation_inputs(self, case, line, source, order, item, effective_reason=None, *, preview=False):
        facts = self if preview else line
        promotion = case._voucher_context(source, order)
        if promotion:
            order = replace(order, lines=tuple(
                replace(x, promo_group_id=promotion.group_id) if x == item else x for x in order.lines
            ))
        ticket = TicketSnapshot(
            promotion=promotion,
            unit_indices=tuple(range(item.returned_qty, item.returned_qty + line.requested_qty))
            if promotion else (),
            ticket_id=case.id, ticket_name=case.name, company_id=case.company_id.id,
            partner_id=order.partner_id, version=case.version, line_ref=item.line_ref,
            requested_qty=line.requested_qty, received_qty=line.received_qty,
            eligible_qty=line.received_qty if preview else line.eligible_qty, reason_code=effective_reason or line.reason_code, state=case.state,
            requested_at=case.requested_at.replace(tzinfo=UTC), held_by_ticket=line.requested_qty,
            inspection_rule_ids=tuple((self if preview else line).inspection_rule_ids.ids),
            missing_box=self.missing_box if preview else line.box_missing, extra_refund=case.extra_refund,
            missing_accessories=facts.missing_accessory_count,
            refund_method=case.refund_method or None,
            activated={"activated": True, "not_activated": False}.get(facts.activation_status),
            logged_out={"logged_out": True, "not_logged_out": False}.get(facts.account_logout_status),
            inspection=InspectionResult(
                "inspected", self.condition if preview else line.condition_code,
                self.seal if preview else line.return_seal,
                inspected_at=datetime.now(UTC) if preview else line.inspected_at.replace(tzinfo=UTC),
            ),
        )
        return ticket, order

    def _finish(self, case, rows):
        result = rows[0][1] if len(rows) == 1 else self.env["refund.assessment"]._combine(case, rows)
        result._attach_to_case(case)
        case._log_event("assessment", reason=result.amount_display, rule_code="D24")
        plan = result.sudo().evidence["settlement"]
        if (result.route == "refund" and result.amount_status == "known"
                and plan["approver"] and plan["methods"] and (plan["total"] or 0) > 0):
            if case.state == "inspected":
                case._transition_state("inspected", "waiting_confirm", rule_code="D26")
