"""Nạp data/mau/*.csv vào Odoo 19 CE (chạy trong `odoo-bin shell`, biến `env` có sẵn).

Cách chạy: xem docs/testing/data-mau.md §3. Tóm tắt:
    Windows : tools\\import_odoo.bat <ten_db>
    Linux   : REFUND_DATA=data/mau python odoo-bin shell -d <db> ... < tools/import_odoo.py
Biến môi trường:
    REFUND_DATA   thư mục CSV (mặc định data/mau)
    REFUND_SHIFT  "auto" (mặc định) = dời mọi ngày sao cho 2026-12-15 thành hôm nay (giữ nguyên "số ngày" của ca test);
                  số nguyên = dời đúng số ngày đó; "0" = giữ ngày gốc.
Chạy lại an toàn: bản ghi đã có (theo mã) thì bỏ qua.
Yêu cầu module: sale_management, sale_stock, point_of_sale, account, stock.
Giới hạn: không gán thuế (giá trong CSV là giá đã gồm VAT), không theo dõi serial trong kho (serial nằm ở
mô tả dòng hàng), lịch sử hoàn online chỉ tạo credit note (không tạo phiếu nhập trả kho).
"""
import csv
import os
from datetime import date, datetime, timedelta
from pathlib import Path

from odoo import Command, fields

DATA = Path(os.environ.get("REFUND_DATA", "data/mau"))
NGAY_CHOT = date(2026, 12, 15)
_shift = os.environ.get("REFUND_SHIFT", "auto").strip()
SHIFT = (date.today() - NGAY_CHOT).days if _shift == "auto" else int(_shift or 0)


def doc(ten):
    with open(DATA / ten, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def ngay(s):
    return date.fromisoformat(s) + timedelta(days=SHIFT) if s else False


def gio(s):  # 10:00 sáng giờ VN = 03:00 UTC
    d = ngay(s)
    return datetime(d.year, d.month, d.day, 3, 0) if d else False


def log(*a):
    print("[import]", *a)


# ---------------------------------------------------------------- danh mục, sản phẩm, tồn kho
def nap_san_pham(lines):
    Cat, Tmpl = env["product.category"], env["product.template"]
    goc = Cat.search([("name", "=", "Đồ công nghệ")], limit=1) or Cat.create({"name": "Đồ công nghệ"})
    sp = {}
    da_ban = {}
    for ln in lines:
        da_ban[ln["ma_sp"]] = da_ban.get(ln["ma_sp"], 0) + int(ln["sl"])
    for r in doc("products.csv"):
        cat = Cat.search([("name", "=", r["danh_muc"]), ("parent_id", "=", goc.id)], limit=1) \
            or Cat.create({"name": r["danh_muc"], "parent_id": goc.id})
        t = Tmpl.search([("default_code", "=", r["ma_sp"])], limit=1)
        if not t:
            t = Tmpl.create({
                "name": r["ten"], "default_code": r["ma_sp"], "list_price": float(r["gia_niem_yet"]),
                "type": "consu", "is_storable": True, "categ_id": cat.id, "sale_ok": True,
                "available_in_pos": True, "taxes_id": [Command.clear()],
                "description_sale": f"Bảo hành {r['bao_hanh_thang']} tháng. Loại: {r['loai_dac_thu']}. "
                                    f"Phụ kiện kèm: {r['phu_kien_kem'] or 'không'}",
            })
            # tồn đầu = tồn cuối mong muốn + số đã bán => sau khi giao hàng còn đúng ton_kho
            q = int(r["ton_kho"]) + da_ban.get(r["ma_sp"], 0)
            if q:
                env["stock.quant"].with_context(inventory_mode=True).create({
                    "product_id": t.product_variant_id.id,
                    "location_id": env.ref("stock.warehouse0").lot_stock_id.id,
                    "inventory_quantity": q,
                }).action_apply_inventory()
        sp[r["ma_sp"]] = t.product_variant_id
    log("sản phẩm:", len(sp))
    return sp


def nap_khach():
    P = env["res.partner"]
    kh = {}
    for r in doc("customers.csv"):
        p = P.search([("ref", "=", r["ma_kh"])], limit=1) or P.create({
            "name": r["ten"], "ref": r["ma_kh"], "phone": r["sdt"], "email": r["email"],
            "city": "TP. Hồ Chí Minh", "street": r["quan"], "customer_rank": 1,
            "comment": f"Kênh chính: {r['kenh_chinh']}",
        })
        kh[r["ma_kh"]] = p
    log("khách:", len(kh))
    return kh


def vnd(x):
    return f"{int(x):,}đ".replace(",", ".")


def mo_ta_dong(ln, sp):
    s = sp[ln["ma_sp"]].display_name
    if int(ln["giam_dong"]):
        s += f" | Giá niêm yết {vnd(ln['don_gia'])}, giảm {vnd(ln['giam_dong'])}"
    if ln["la_qua"] == "1":
        s += " | QUÀ TẶNG kèm laptop"
    if ln["serial"]:
        s += f" | Serial: {ln['serial']}"
    return s


def gia_thuc(ln):  # giá thực trả 1 sp (đã trừ giảm giá phân bổ - BR2)
    return int(ln["thanh_tien"]) / int(ln["sl"])


# ---------------------------------------------------------------- đơn online (sale.order)
def thanh_toan_hoa_don(inv, d):
    env["account.payment.register"].with_context(active_model="account.move", active_ids=inv.ids).create(
        {"payment_date": d}).action_create_payments()


def nap_don_online(don, dong, sp, kh):
    SO = env["sale.order"]
    n = 0
    for o in don:
        if o["kenh"] != "online" or SO.search_count([("name", "=", o["ma_don"])]):
            continue
        so = SO.create({
            "name": o["ma_don"], "partner_id": kh[o["ma_kh"]].id, "date_order": gio(o["ngay_mua"]),
            "client_order_ref": f"{o['kenh_tt']}{' / ' + o['ma_giam'] if o['ma_giam'] else ''}",
            "order_line": [Command.create({
                "product_id": sp[ln["ma_sp"]].id, "name": mo_ta_dong(ln, sp), "product_uom_qty": int(ln["sl"]),
                "price_unit": gia_thuc(ln), "tax_ids": [Command.clear()],
            }) for ln in dong[o["ma_don"]]],
        })
        so.action_confirm()
        so.date_order = gio(o["ngay_mua"])
        if o["ngay_nhan"]:
            for pk in so.picking_ids:
                for mv in pk.move_ids:
                    mv.quantity = mv.product_uom_qty
                    mv.picked = True
                pk.with_context(skip_backorder=True, skip_sms=True).button_validate()
                pk.date_done = gio(o["ngay_nhan"])
            inv = so._create_invoices()
            inv.invoice_date = ngay(o["ngay_mua"])
            inv.action_post()
            if o["thanh_toan"] == "da_thu":
                thanh_toan_hoa_don(inv, ngay(o["ngay_nhan"]))
        n += 1
    log("đơn online mới:", n)


# ---------------------------------------------------------------- đơn tại quầy (pos.order)
def pos_cau_hinh():
    cfg = env["pos.config"].search([("name", "=", "Quầy Refund Demo")], limit=1)
    if cfg:
        return cfg
    Journal, PM = env["account.journal"], env["pos.payment.method"]
    cash_j = Journal.search([("type", "=", "cash"), ("company_id", "=", env.company.id)], limit=1)
    bank_j = Journal.search([("type", "=", "bank"), ("company_id", "=", env.company.id)], limit=1)
    if not cash_j:
        cash_j = Journal.create({"name": "Tiền mặt", "type": "cash", "code": "TM01"})
    pm_cash = PM.create({"name": "Tiền mặt", "journal_id": cash_j.id, "is_cash_count": True})
    pm_bank = PM.create({"name": "Chuyển khoản/Thẻ", "journal_id": bank_j.id})
    return env["pos.config"].create({"name": "Quầy Refund Demo", "payment_method_ids": [Command.set([pm_cash.id, pm_bank.id])]})


def pos_phien(cfg):
    s = env["pos.session"].search([("config_id", "=", cfg.id), ("state", "!=", "closed")], limit=1)
    if not s:
        s = env["pos.session"].create({"config_id": cfg.id, "user_id": env.uid})
        s.action_pos_session_open()
    return s


def pos_tra_tien(order, pm, so_tien, d):
    order.add_payment({"pos_order_id": order.id, "amount": so_tien, "payment_method_id": pm.id,
                       "payment_date": d})
    order.action_pos_order_paid()
    order._create_order_picking()  # xuất/nhập kho như khi bán trên giao diện POS


def nap_don_quay(don, dong, sp, kh):
    PO = env["pos.order"]
    cfg = pos_cau_hinh()
    pm = {("tien_mat" if p.is_cash_count else "khac"): p for p in cfg.payment_method_ids}
    sess = pos_phien(cfg)
    n = 0
    for o in don:
        if o["kenh"] != "quay" or PO.search_count([("name", "=", o["ma_don"])]):
            continue
        lines = dong[o["ma_don"]]
        tong = sum(int(ln["thanh_tien"]) for ln in lines)
        order = PO.create({
            "name": o["ma_don"], "session_id": sess.id, "partner_id": kh[o["ma_kh"]].id,
            "date_order": gio(o["ngay_mua"]), "internal_note": f"Mã đơn {o['ma_don']}",
            "amount_tax": 0, "amount_total": tong, "amount_paid": 0, "amount_return": 0,
            "lines": [Command.create({
                "product_id": sp[ln["ma_sp"]].id, "full_product_name": mo_ta_dong(ln, sp), "qty": int(ln["sl"]),
                "price_unit": gia_thuc(ln), "price_subtotal": int(ln["thanh_tien"]),
                "price_subtotal_incl": int(ln["thanh_tien"]), "tax_ids": [Command.clear()],
            }) for ln in lines],
        })
        pos_tra_tien(order, pm["tien_mat"] if o["kenh_tt"] == "tien_mat" else pm["khac"], tong, gio(o["ngay_mua"]))
        n += 1
    log("đơn tại quầy mới:", n)
    return sess


# ---------------------------------------------------------------- lịch sử hoàn tiền
def nap_lich_su(sess):
    PO, SO = env["pos.order"], env["sale.order"]
    for h in doc("refund_history.csv"):
        tag = f"[HOAN-LS] {h['ma_don']} {h['ma_sp']}"
        if h["ma_don"].startswith("POS"):
            goc = PO.search([("name", "=", h["ma_don"])], limit=1)
            if PO.search_count([("lines.refunded_orderline_id.order_id", "=", goc.id)]):
                continue
            ref = goc._refund()
            ref.lines.filtered(lambda l: l.product_id.default_code != h["ma_sp"]).unlink()
            ref.lines.write({"qty": -int(h["sl"])})
            ref.lines._onchange_amount_line_all()
            ref._compute_prices()
            ref.write({"date_order": gio(h["ngay"]), "internal_note": tag})
            pos_tra_tien(ref, goc.payment_ids[:1].payment_method_id, ref.amount_total, gio(h["ngay"]))
        else:
            so = SO.search([("name", "=", h["ma_don"])], limit=1)
            inv = so.invoice_ids.filtered(lambda m: m.move_type == "out_invoice" and m.state == "posted")[:1]
            if not inv or so.invoice_ids.filtered(lambda m: m.move_type == "out_refund"):
                continue
            wiz = env["account.move.reversal"].with_context(active_model="account.move", active_ids=inv.ids).create({
                "reason": tag, "date": ngay(h["ngay"]), "journal_id": inv.journal_id.id})
            res = wiz.refund_moves()
            cn = env["account.move"].browse(res["res_id"])
            cn.invoice_line_ids.filtered(lambda l: l.product_id.default_code != h["ma_sp"]).unlink()
            cn.invoice_line_ids.write({"quantity": int(h["sl"])})
            cn.action_post()
            thanh_toan_hoa_don(cn, ngay(h["ngay"]))
    log("lịch sử hoàn: xong")


def main():
    log("dữ liệu:", DATA.resolve(), "| dời ngày:", SHIFT)
    if env.company.currency_id.name != "VND":
        log("CẢNH BÁO: tiền tệ công ty là", env.company.currency_id.name, "- nên dùng DB cài l10n_vn (VND)")
    don, dong = doc("orders.csv"), {}
    all_lines = doc("order_lines.csv")
    for ln in all_lines:
        dong.setdefault(ln["ma_don"], []).append(ln)
    sp = nap_san_pham(all_lines)
    kh = nap_khach()
    nap_don_online(don, dong, sp, kh)
    sess = nap_don_quay(don, dong, sp, kh)
    nap_lich_su(sess)
    sess.action_pos_session_closing_control()  # đóng phiên => sinh bút toán tổng hợp POS
    env.cr.commit()
    log("Xong, đã commit. Phiên POS demo đã đóng.")


main()
