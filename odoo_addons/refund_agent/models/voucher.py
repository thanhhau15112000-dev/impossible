"""D21a. Only the sales integration supplies historical promotion terms."""

from dataclasses import asdict

from odoo import SUPERUSER_ID, fields, models
from odoo.exceptions import UserError

from ..services import read_order_snapshot
from ..services.contracts import Promotion, RefundServiceError
from ..services.refund_calc import unit_value


class SaleOrder(models.Model):
    _inherit = "sale.order"

    refund_vouchers = fields.Json(copy=False, readonly=True, groups="base.group_system")


class PosOrder(models.Model):
    _inherit = "pos.order"

    refund_vouchers = fields.Json(copy=False, readonly=True, groups="base.group_system")


def voucher_terms(order):
    """Validated input keyed by voucher occurrence, never inferred from a price cut."""
    raw = order.sudo().refund_vouchers or {}
    if not isinstance(raw, dict):
        raise UserError("Cần đối chiếu dữ liệu voucher.")
    terms = {}
    for key, data in raw.items():
        if (not key or not isinstance(data, dict) or type(data.get("threshold")) is not int
                or data["threshold"] < 0 or type(data.get("combo", False)) is not bool
                or not isinstance(data.get("lines"), dict) or not data["lines"]):
            raise UserError("Thiếu điều kiện voucher lúc mua.")
        for line, values in data["lines"].items():
            if (not isinstance(line, str) or not line.isascii() or not line.isdecimal()
                    or str(int(line)) != line or int(line) in terms or not isinstance(values, list)
                    or len(values) != 2 or not all(type(v) is int for v in values)
                    or not 0 < values[1] <= values[0]):
                raise UserError("Cần đối chiếu dòng và giá gốc của nhóm ưu đãi.")
            terms[int(line)] = (key, data)
    return terms


def _portion(total, qty, start, count):
    return unit_value(total, qty, tuple(range(start, start + count))) if count else 0


class RefundVoucher(models.Model):
    _inherit = "refund.case"

    def _voucher_context(self, source, snap):
        """Allocate the change on kept goods once, in original line order."""
        self.ensure_one()
        terms = voucher_terms(source.order_id)
        if source.id not in terms:
            return None
        key, data = terms[source.id]
        sales = source._name == "sale.order.line"
        if (snap.source != ("sales" if sales else "pos") or snap.order_id != source.order_id.id
                or snap.company_id != self.company_id.id or snap.pending_refund_amount != 0
                or snap.already_refunded_amount is None or snap.missing_data):
            raise UserError("Cần đối soát đơn và các khoản đã hoàn trước khi tính voucher.")
        selected = {(x.sale_line_id or x.pos_line_id).id: x.requested_qty for x in self.line_ids}
        lines = {x.line_ref.line_id: x for x in snap.lines}
        kept, totals = [], {}
        gross = paid = used = remaining = discount = prior_net = 0
        for ident in sorted(map(int, data["lines"])):
            item = lines.get(ident)
            before, net = data["lines"][str(ident)]
            if not item or item.net_paid_amount != net:
                raise UserError("Giá thực trả không khớp nhóm voucher lúc mua.")
            qty, returned, count = item.ordered_qty, item.returned_qty, selected.get(ident, 0)
            if returned + count > qty or item.held_qty < count:
                raise UserError("Cần đối chiếu số lượng của nhóm voucher.")
            if item.held_qty > count:
                # Older Ticket proceeds first. A later one must refresh after settlement.
                others = self.env["refund.case.line"].sudo().search([
                    ("sale_line_id" if sales else "pos_line_id", "=", ident),
                    ("case_id", "!=", self.id),
                    ("case_id.state", "not in", ["draft", "paid", "cancelled", "closed"]),
                ])
                if (sum(others.mapped("requested_qty")) != item.held_qty - count
                        or any(x.case_id.id < self.id for x in others)):
                    raise UserError("Cần xử lý Ticket trước cùng voucher rồi tính lại số dư.")
            history = [h for h in snap.refund_history if h.line_ref == item.line_ref]
            if bool(returned) != bool(history) or any(h.status != "refunded" for h in history):
                raise UserError("Chưa đủ chứng từ hoàn của nhóm voucher.")
            used += sum(h.refund_amount for h in history)
            prior_net += _portion(net, qty, 0, returned)
            gross += before
            paid += net
            if count:
                totals[ident] = _portion(net, qty, returned, count)
            left = qty - returned - count
            if left:
                kept.append(item.line_ref)
                value = _portion(before, qty, returned + count, left)
                remaining += value
                discount += value - _portion(net, qty, returned + count, left)
        if gross < data["threshold"]:
            raise UserError("Giá trị nhóm gốc không đạt ngưỡng voucher.")
        # Fees stay withheld. Only an evidenced voucher deduction may be released.
        recovered = 0
        if prior_net:
            field = "sale_line_id" if sales else "pos_line_id"
            prior = self.env["refund.case.line"].sudo().search([
                (field, "in", list(map(int, data["lines"]))), ("company_id", "=", self.company_id.id),
                ("case_id.state", "in", ["paid", "closed", "reopened"]),
            ])
            verified = 0
            for old in prior:
                if not self.env["refund.order.source"]._ticket_paid(old.case_id):
                    continue
                evidence = old.case_id._line_evidence(old)
                promo = evidence.get("promotion") or {}
                if promo.get("group_id") != key:
                    raise UserError("Thiếu lịch sử ưu đãi của Ticket đã chi.")
                verified += evidence["calculation"]["refund_amount"]
                recovered += promo["adjustment"]
            if verified != used or not 0 <= recovered <= prior_net - used:
                raise UserError("Cần đối chiếu số tiền đã chi và ưu đãi đã thu hồi.")
        lost = remaining < data["threshold"]
        delta = (discount if lost else 0) - recovered
        # Cumulative allocation avoids rounding drift for a multi-line Ticket.
        total = sum(totals.values())
        if not total:
            raise UserError("Không có giá trị trả trong nhóm voucher.")
        prefix = sum(v for k, v in totals.items() if k < source.id)
        share = delta * (prefix + totals[source.id]) // total - delta * prefix // total
        return Promotion(key, remaining, data["threshold"], discount, recovered, paid, used,
                         prior_net - used - recovered, tuple(kept), data.get("combo", False),
                         adjustment=share)

    def _line_evidence(self, line):
        evidence = self._assessment_facts().get(line.id)
        if evidence is None:
            raise UserError("Thiếu đánh giá dòng trả hàng.")
        return evidence

    def _verify_vouchers(self, snap=None):
        self.ensure_one()
        self = self.sudo()
        first = self.line_id
        order = (first.sale_line_id or first.pos_line_id).order_id
        if not order.sudo().refund_vouchers and not any(
                self._line_evidence(x).get("promotion") for x in self.line_ids):
            return
        if not snap:
            reader = self.env["refund.order.source"]
            if not self.env.user._is_internal():
                # sudo retains the portal UID. Only the order bound to this customer's
                # locked Ticket may be read internally, never a client-supplied ID.
                if (not self.env.user.has_group("base.group_portal")
                        or self.partner_id != self.env.user.partner_id or order.partner_id != self.partner_id
                        or order.company_id != self.company_id or self.company_id != self.env.company):
                    raise UserError("Không thể xác minh đơn hàng của bạn.")
                reader = reader.with_user(SUPERUSER_ID).with_company(self.company_id)
            try:
                snap = read_order_snapshot(reader._session(), "sales" if first.sale_line_id else "pos", order.id)
            except RefundServiceError as exc:
                raise UserError("Chưa đối chiếu được voucher. Vui lòng thử lại sau.") from exc
        for line in self.line_ids:
            promo = self._voucher_context(line.sale_line_id or line.pos_line_id, snap)
            current = asdict(promo) if promo else None
            if current:
                current["kept_lines"] = list(current["kept_lines"])
            if current != self._line_evidence(line).get("promotion"):
                raise UserError("Số dư voucher đã thay đổi. Hãy tính và xác nhận lại.")
