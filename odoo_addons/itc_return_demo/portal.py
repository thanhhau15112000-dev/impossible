import logging

from odoo import Command, fields, http
from odoo.http import request
from odoo.exceptions import UserError
from odoo.addons.refund_agent.services import read_order_lines
from odoo.addons.refund_agent.services.contracts import ValidationError as OrderDataError
from odoo.addons.refund_agent.services.ticket_intake import available_quantity
from odoo.addons.refund_agent.wizard.return_flow import clean_reasons, lock_source_lines
from werkzeug.exceptions import Forbidden, NotFound


_logger = logging.getLogger(__name__)

# D14: giới hạn bằng chứng khách gửi kèm một yêu cầu.
IMAGE_LIMIT, IMAGE_BYTES = 6, 5 * 1024 * 1024
VIDEO_BYTES, TOTAL_BYTES = 50 * 1024 * 1024, 80 * 1024 * 1024
VIDEO_BRANDS = (b"isom", b"iso2", b"iso4", b"iso5", b"iso6", b"mp41", b"mp42", b"avc1", b"M4V ", b"qt  ")

STATUS = {
    "draft": ("Chờ xác minh", "Cửa hàng đang xác minh yêu cầu với bạn."),
    "verified": ("Đã tiếp nhận", "Cửa hàng sẽ liên hệ để chốt cách trả hàng. Hãy giữ nguyên hàng và phụ kiện."),
    "waiting_return": ("Chờ nhận hàng trả", "Hãy giao hàng cho cửa hàng theo cách đã hẹn."),
    "received": ("Đang kiểm hàng", "Cửa hàng đã nhận hàng và đang kiểm. Bạn chưa cần làm gì."),
    "inspected": ("Đang xử lý", "Cửa hàng đang tính số tiền hoàn. Bạn chưa cần làm gì."),
    "waiting_confirm": ("Chờ bạn xác nhận", "Xem số tiền đề xuất rồi chọn Đồng ý hoặc Tôi chưa đồng ý."),
    "waiting_approval": ("Chờ cửa hàng duyệt", "Cửa hàng đang duyệt, tiền chưa được chuyển. Bạn chưa cần làm gì."),
    "approved": ("Chờ hoàn tiền", "Cửa hàng đã duyệt và đang chuẩn bị hoàn tiền. Bạn chưa cần làm gì."),
    "paid": ("Đã hoàn tiền", "Cửa hàng đã ghi nhận hoàn tiền. Bạn không cần làm thêm gì."),
    "closed": ("Đã hoàn tất", "Yêu cầu đã kết thúc."),
    "cancelled": ("Đã hủy", "Yêu cầu này đã được hủy. Liên hệ cửa hàng nếu bạn cần biết lý do."),
    "reopened": ("Đã mở lại", "Cửa hàng đã mở lại yêu cầu và đang xem xét."),
}
# Cùng 5 bước với thanh tiến trình của nhân viên, gọi theo góc nhìn của khách.
STEPS = ("Gửi yêu cầu", "Trả hàng", "Kiểm hàng", "Xác nhận, duyệt", "Hoàn tiền")
# Đã kiểm hàng nhưng không đi tiếp sang hoàn tiền.
INSPECTED_NEXT = {
    "unpaid": "Đơn chưa thu tiền nên không có khoản hoàn. Cửa hàng sẽ hoàn tất yêu cầu.",
    "exchange": "Yêu cầu của bạn thuộc diện đổi hàng. Cửa hàng sẽ liên hệ để đổi.",
    "review": "Cửa hàng cần kiểm tra thêm trước khi quyết định. Bạn chưa cần làm gì.",
}
PHASES = {"draft": 0, "verified": 0, "waiting_return": 1, "received": 2, "inspected": 2,
          "waiting_confirm": 3, "waiting_approval": 3, "approved": 4, "paid": 4, "closed": 4}


def evidence_type(data: bytes) -> str | None:
    """Loại tệp theo nội dung, không tin tên tệp hay kiểu do trình duyệt gửi."""
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data[4:8] == b"ftyp" and data[8:12] in VIDEO_BRANDS:
        return "video/quicktime" if data[8:12] == b"qt  " else "video/mp4"
    return None


def read_evidence(uploads) -> list[tuple[str, bytes, str]]:
    files, total = [], 0
    for upload in uploads:
        if not upload.filename:
            continue
        if len(files) > IMAGE_LIMIT:
            raise UserError("Chỉ gửi tối đa 6 ảnh và 1 video.")
        data = upload.read(VIDEO_BYTES + 1)
        kind = evidence_type(data)
        if not kind:
            raise UserError(f"{upload.filename}: chỉ nhận ảnh JPEG, PNG, WebP hoặc video MP4, MOV.")
        if len(data) > (IMAGE_BYTES if kind.startswith("image/") else VIDEO_BYTES):
            raise UserError(f"{upload.filename}: vượt dung lượng cho phép.")
        total += len(data)
        files.append((upload.filename[-100:], data, kind))
    images = sum(kind.startswith("image/") for _, _, kind in files)
    if images > IMAGE_LIMIT or len(files) - images > 1:
        raise UserError("Chỉ gửi tối đa 6 ảnh và 1 video.")
    if total > TOTAL_BYTES:
        raise UserError("Tổng dung lượng vượt 80 MB.")
    return files


class CustomerReturns(http.Controller):
    def _card(self, case):
        status, next_step = STATUS[case.state]
        card = {"case": case, "status": status, "next": next_step, "amount": False,
                "amount_label": False, "reasons": [], "rejected": [],
                "files": request.env["ir.attachment"].sudo().search_count([
                    ("res_model", "=", "refund.case"), ("res_id", "=", case.id), ("res_field", "=", False)])}
        card.update(self._progress(case))
        declined = case.customer_choice == "decline"
        if declined:
            card["next"] = ("Hàng đã được bàn giao lại cho bạn." if case.state == "closed"
                            else "Bạn đã từ chối phương án. Hãy đến cửa hàng nhận lại hàng."
                            if case.return_channel == "counter"
                            else "Bạn đã từ chối phương án. Cửa hàng sẽ trả lại hàng.")
        elif case.customer_choice == "review" and case.state == "received":
            card["next"] = "Cửa hàng đã nhận yêu cầu kiểm lại."
        row = case.current_assessment_id
        if not row or row.case_version != case.version or declined or case.state == "cancelled":
            return card
        # Từ chối một phần: đánh dấu đúng món không được hoàn để khách biết trước khi đồng ý.
        card["rejected"] = [p["line"] for p in (row.evidence or {}).get("parts", []) if p["route"] == "reject"]
        if case.state == "inspected" and row.route in INSPECTED_NEXT:
            card["next"] = INSPECTED_NEXT[row.route]
        if row.route == "reject":
            card["next"] = "Yêu cầu không đủ điều kiện hoàn tiền. " + (
                "Hàng đã được bàn giao lại cho bạn." if case.state == "closed"
                else "Hãy đến cửa hàng nhận lại hàng." if case.return_channel == "counter"
                else "Cửa hàng sẽ trả lại hàng.")
        elif (row.route == "refund" and row.amount_status == "known"
              and case.state in ("waiting_confirm", "waiting_approval", "approved", "paid", "closed")):
            paid = bool(case.payment_id or case.pos_refund_id) and not case.checking_payment
            card["amount"] = row._customer_total_display()
            extra = row.evidence.get("calculation", {}).get("extra_refund")
            if extra:
                card["breakdown"] = (
                    f"Tiền hàng {row.amount_display} + bồi thường {extra:,}đ"
                ).replace(",", ".")
            card["amount_label"] = "Số tiền đã hoàn" if paid else "Số tiền đề xuất hoàn"
            if case.state == "paid" and case.has_rejected:
                card["next"] = "Đã hoàn tiền phần được chấp nhận. " + (
                    "Hãy đến cửa hàng nhận lại món không được hoàn." if case.return_channel == "counter"
                    else "Cửa hàng sẽ trả lại món không được hoàn.")
                card["mine"] = case.return_channel == "counter"
        else:
            return card
        parts = (row.evidence or {}).get("parts")
        rows = row.browse([p["assessment"] for p in parts]) if parts else row
        for index, part in enumerate(rows):
            evidence = part.evidence or {}
            criteria = evidence.get("eligibility", {}).get("criteria", [])
            text = [x["reason"] for x in criteria if x["code"] not in ("quantity", "category")]
            text += [f"Trừ {value:,}đ".replace(",", ".")
                     for _, value in evidence.get("calculation", {}).get("deductions", [])]
            title = ""
            if parts:
                line = case.line_ids.filtered(lambda x: x.id == parts[index]["line"])
                title = line.return_product
            card["reasons"].append((title, clean_reasons("\n".join(text))))
        return card

    def _progress(self, case):
        """Bước hiện tại, ai đang giữ việc và khách cần làm gì."""
        phase = PHASES.get(case.state)
        unpaid_close = case.state == "closed" and not (case.payment_id or case.pos_refund_id)
        steps = STEPS[:4] + ("Hoàn tất",) if unpaid_close else STEPS
        row = case.current_assessment_id
        returning = case.customer_choice == "decline" or bool(
            row and row.case_version == case.version and row.route == "reject")
        if returning and case.state in ("inspected", "closed"):
            phase, steps = 3, STEPS[:3] + ("Trả lại hàng",)
        out = {"step": phase, "steps": steps, "done": case.state in ("paid", "closed"), "mine": False}
        if returning and case.state == "inspected":
            out["status"] = "Chờ nhận lại hàng"
            if case.return_channel == "counter":
                out["mine"] = True
        if case.state == "waiting_confirm":
            row = case.current_assessment_id
            if row.case_version == case.version:
                out["mine"] = True
            else:
                out["next"] = "Cửa hàng đang cập nhật phương án. Bạn chưa cần làm gì."
        elif case.state == "waiting_return":
            if case.return_method != "ghn":
                out["mine"] = True
                out["next"] = "Mang hàng và phụ kiện đến cửa hàng."
            elif case.shipping_status == "failed":
                out["mine"] = True
                out["next"] = "Đơn vị vận chuyển chưa lấy được hàng. Cửa hàng sẽ hẹn lại, hãy giữ sẵn kiện hàng."
            elif case.shipping_status in (False, "ready"):
                out["mine"] = True
                out["next"] = "Đóng gói hàng và phụ kiện, chờ đơn vị vận chuyển đến lấy."
            elif case.shipping_status in ("picked", "transit"):
                out["next"] = "Hàng đang trên đường về cửa hàng. Bạn chưa cần làm gì."
            elif case.shipping_status == "delivered":
                out["next"] = "Hàng đã đến cửa hàng và đang chờ nhận vào kho. Bạn chưa cần làm gì."
            else:
                out["next"] = "Cửa hàng đang kiểm tra lại vận đơn. Bạn chưa cần làm gì."
        return out

    def _owner(self):
        if not request.env.user.has_group("base.group_portal"):
            raise Forbidden()
        return request.env.user.partner_id

    def _order(self, channel, order_id):
        partner = self._owner()
        if channel not in ("sales", "pos"):
            raise NotFound()
        domain = [("id", "=", order_id), ("partner_id", "=", partner.id),
                  ("company_id", "=", request.env.company.id)]
        order = request.env["sale.order" if channel == "sales" else "pos.order"].sudo().search(domain)
        if len(order) != 1:
            raise NotFound()
        return order

    def _case(self, case_id):
        partner = self._owner()
        case = request.env["refund.case"].sudo().search([
            ("id", "=", case_id), ("company_id", "=", request.env.company.id),
            ("partner_id", "=", partner.id),
        ])
        if not case or case._otp_order().partner_id != partner:
            raise NotFound()
        return case

    def _lines(self, channel, order):
        reader = request.env["refund.order.source"].with_user(1)
        return read_order_lines(reader._session(), channel, order.id)

    def _blocked_reason(self, channel, order, error: OrderDataError) -> str:
        """Câu lỗi của dịch vụ viết cho nhân viên nên chỉ ghi log, khách nhận câu riêng."""
        _logger.warning("Không đọc được đơn %s #%s để trả hàng: %s", channel, order.id, error)
        reason = ("Đơn không tính bằng VND." if order.currency_id.name != "VND"
                  else "Thông tin trả hàng của đơn cần cửa hàng đối chiếu lại.")
        return f"{reason} Liên hệ cửa hàng, báo mã đơn {order.name} để được hỗ trợ trả hàng."

    @http.route("/my/returns", type="http", auth="user", website=True, methods=["GET"])
    def returns(self, **kw):
        return self._render_returns(sent=kw.get("sent", ""), open_order=kw.get("order", ""))

    def _returns_data(self):
        """Yêu cầu và đơn còn trả được của khách đang đăng nhập."""
        partner = self._owner()
        domain = [("company_id", "=", request.env.company.id), ("partner_id", "=", partner.id)]
        cases = request.env["refund.case"].sudo().search(domain, order="id desc")
        items, blocked = [], []
        for channel, model, filters in (
            ("sales", "sale.order", [("state", "=", "sale")]),
            ("pos", "pos.order", [("state", "in", ["paid", "done"]), ("is_refund", "=", False)]),
        ):
            for order in request.env[model].sudo().search(domain + filters, order="date_order desc"):
                try:
                    lines = self._lines(channel, order)
                except OrderDataError as exc:
                    rows = order.order_line if channel == "sales" else order.lines
                    blocked.append((order, ", ".join(rows.product_id.mapped("name")),
                                    self._blocked_reason(channel, order, exc)))
                    continue
                lines = [(item, available_quantity(item)) for item in lines]
                lines = [entry for entry in lines if entry[1]]
                if lines:
                    items.append((channel, order, lines))
        cases = cases.filtered(lambda c: c._otp_order().partner_id == partner)
        return cases, items, blocked

    def _render_returns(self, error: str | None = None, open_order: str = "", sent: str = ""):
        cases, items, blocked = self._returns_data()
        if open_order and not error and open_order not in {f"{channel}-{order.id}" for channel, order, _ in items}:
            error = "Đơn bạn vừa chọn không còn sản phẩm nào trả được."
        return request.render("itc_return_demo.my_returns", {
            "items": items, "blocked": blocked, "cards": [self._card(c) for c in cases],
            "error": error, "open_order": open_order,
            "sent": sent if sent in cases.mapped("name") else "",
        })

    @http.route("/my/returns/request/<string:channel>/<int:order_id>",
                type="http", auth="user", website=True, methods=["POST"], csrf=True)
    def start(self, channel, order_id, **kw):
        order = self._order(channel, order_id)
        lines = order.order_line if channel == "sales" else order.lines
        lock_source_lines(request.env.cr, channel, lines.ids)
        try:
            source_lines = self._lines(channel, order)
        except OrderDataError as exc:
            reason = self._blocked_reason(channel, order, exc)
            return self._render_returns(f"Đơn {order.name} chưa trả hàng online được. {reason}")
        commands = []
        for line in source_lines:
            line_id = line.line_ref.line_id
            reason = kw.get(f"reason_{line_id}")
            qty = kw.get(f"qty_{line_id}", "0")
            if not reason:
                continue
            if (not qty.isdecimal() or len(qty) > 6 or not 1 <= int(qty) <= available_quantity(line)
                    or reason not in ("damaged", "wrong_item", "not_as_described", "change_of_mind")):
                return self._render_returns("Nhập số lượng từ 1 đến số còn có thể trả.", f"{channel}-{order_id}")
            commands.append(Command.create({
                "sale_line_id" if channel == "sales" else "pos_line_id": line_id,
                "requested_qty": int(qty), "reason_code": reason,
                "customer_note": kw.get(f"note_{line_id}", "").strip()[:500] or False,
            }))
        if not commands:
            return self._render_returns("Chọn lý do cho ít nhất một sản phẩm.", f"{channel}-{order_id}")
        try:
            files = read_evidence(request.httprequest.files.getlist("evidence"))
        except UserError as exc:
            return self._render_returns(str(exc), f"{channel}-{order_id}")
        case = request.env["refund.case"].sudo().create({
            "partner_id": order.partner_id.id, "intake_channel": "portal", "line_ids": commands,
        })
        case.write({"verification_method": "Tài khoản portal", "verification_ref": order.name,
                    "verified_at": fields.Datetime.now(), "verified_by_id": request.env.uid})
        case._transition_state("draft", "verified", rule_code="D05")
        request.env["ir.attachment"].sudo().create([
            {"name": name, "raw": data, "mimetype": kind, "res_model": "refund.case",
             "res_id": case.id, "public": False} for name, data, kind in files])
        return request.redirect(f"/my/returns?sent={case.name}")

    @http.route("/my/returns/confirm/<int:case_id>/<int:assessment_id>", type="http",
                auth="user", website=True, methods=["POST"], csrf=True)
    def confirm(self, case_id, assessment_id, choice="accept", note="", **kw):
        case = self._case(case_id)
        try:
            with request.env.cr.savepoint():
                if choice == "accept":
                    case._confirm_customer(assessment_id)
                else:
                    case._customer_reply(assessment_id, choice, note)
        except UserError as exc:
            # Giữ khách ở trang của họ với lời giải thích, không rơi vào trang lỗi 400.
            return self._render_returns(str(exc))
        return request.redirect("/my/returns")

