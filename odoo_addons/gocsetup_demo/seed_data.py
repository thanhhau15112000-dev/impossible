"""Nạp bộ dữ liệu mẫu GocSetUp (80 khách, 20 sản phẩm, 189 Sales, 111 POS, 21 lịch sử hoàn)."""

import base64
import csv
import json
import os
from datetime import date, datetime, timedelta
from pathlib import Path

from odoo import Command, fields

MODULE_DIR = Path(__file__).resolve().parent
DATA_DIR = MODULE_DIR / "data" / "mau"
CATALOG_JSON = MODULE_DIR / "data" / "gocsetup_catalog.json"
IMG_DIR = MODULE_DIR / "static" / "src" / "img"
PRODUCT_IMG_DIR = IMG_DIR / "products"
BASE_ANCHOR_DATE = date(2026, 12, 15)
MODULE_NAME = "gocsetup_demo"
# KH01: có đơn RC01 (SO001) + 1 đơn POS; KH02: đối chứng chéo Sales; KH03: chỉ có đơn POS
PORTAL_CUSTOMER_CODES = ("KH01", "KH02", "KH03")

def _gocsetup_product_tags(env, prod: dict):
    # Không biến mô tả sản phẩm thành tag gắn lên ảnh card; giữ mô tả trong description_sale.
    # Ẩn mọi tag mô tả/thừa từng seed trước đó khỏi storefront.
    stale_names = [
        "Góc Setup",
        "Không dây",
        "Công thái học",
        "HyperWork",
        "Logitech",
        "Orbitkey",
        "Mặt kính",
        "Gỗ óc chó",
        "Kim loại & gỗ",
        "2 motor",
        "Trợ lực",
        "Nam châm",
        "Ngàm VESA",
        "Cảm ứng",
        "Âm bàn",
        "Kẹp bàn",
        "Size L",
        "Họp online",
    ]
    stale_tags = env["product.tag"].search([("name", "in", stale_names)])
    if stale_tags and "visible_to_customers" in env["product.tag"]._fields:
        stale_tags.write({"visible_to_customers": False})
    return []


def _compute_shift_days() -> int:
    raw = os.environ.get("REFUND_SHIFT", "auto").strip()
    if raw == "auto" or not raw:
        return (date.today() - BASE_ANCHOR_DATE).days
    return int(raw)


def _read_csv(filename: str) -> list[dict[str, str]]:
    with (DATA_DIR / filename).open(encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def _shift_date(value: str, shift_days: int):
    return date.fromisoformat(value) + timedelta(days=shift_days) if value else False


def _shift_datetime_utc(value: str, shift_days: int):
    """10:00 sáng giờ VN (UTC+7) tương ứng 03:00 UTC (naive datetime theo ORM Odoo)."""
    d = _shift_date(value, shift_days)
    return datetime(d.year, d.month, d.day, 3, 0) if d else False


def _format_vnd(amount: str | int) -> str:
    return f"{int(amount):,}đ".replace(",", ".")


def _line_description(row: dict[str, str], product) -> str:
    text = product.display_name
    if int(row["giam_dong"]):
        text += f" | Giá niêm yết {_format_vnd(row['don_gia'])}, giảm {_format_vnd(row['giam_dong'])}"
    if row["la_qua"] == "1":
        text += " | QUÀ TẶNG"
    return text


def _unit_net_price(row: dict[str, str]) -> float:
    return int(row["thanh_tien"]) / int(row["sl"])


def _register_xmlid(env, name: str, record) -> None:
    existing = env["ir.model.data"].sudo().search(
        [("module", "=", MODULE_NAME), ("name", "=", name)],
        limit=1,
    )
    if existing:
        if existing.res_id != record.id or existing.model != record._name:
            existing.write({"model": record._name, "res_id": record.id, "noupdate": True})
        return
    env["ir.model.data"].sudo().create(
        {
            "module": MODULE_NAME,
            "name": name,
            "model": record._name,
            "res_id": record.id,
            "noupdate": True,
        }
    )


def _get_by_xmlid(env, name: str):
    return env.ref(f"{MODULE_NAME}.{name}", raise_if_not_found=False)


def _seed_customers(env):
    Partner = env["res.partner"]
    customers = {}
    for row in _read_csv("customers.csv"):
        code = row["ma_kh"]
        xmlid = f"customer_{code.lower()}"
        partner = _get_by_xmlid(env, xmlid)
        if not partner:
            partner = Partner.search([("ref", "=", code)], limit=1)
            if not partner:
                partner = Partner.create(
                    {
                        "name": row["ten"],
                        "ref": code,
                        "phone": row["sdt"],
                        "email": row["email"],
                        "city": "TP. Hồ Chí Minh",
                        "street": row["quan"],
                        "customer_rank": 1,
                        "comment": f"Kênh chính: {row['kenh_chinh']}",
                    }
                )
            _register_xmlid(env, xmlid, partner)
        customers[code] = partner
    return customers


def _seed_portal_users(env, customers) -> None:
    """Tạo tài khoản portal chuẩn (không đặt mật khẩu mặc định) cho khách mẫu H03.5."""
    Users = env["res.users"].with_context(no_reset_password=True)
    portal_group = env.ref("base.group_portal")

    for code in PORTAL_CUSTOMER_CODES:
        partner = customers.get(code)
        if not partner or not partner.email:
            continue
        xmlid = f"portal_user_{code.lower()}"
        user = _get_by_xmlid(env, xmlid)
        if user:
            continue
        user = Users.search(
            [("login", "=", partner.email)],
            limit=1,
        )
        if not user:
            user = Users.create(
                {
                    "name": partner.name,
                    "login": partner.email,
                    "email": partner.email,
                    "partner_id": partner.id,
                    "group_ids": [Command.set([portal_group.id])],
                }
            )
        _register_xmlid(env, xmlid, user)


def _register_payment(env, move, payment_date) -> None:
    env["account.payment.register"].with_context(
        active_model="account.move",
        active_ids=move.ids,
    ).create({"payment_date": payment_date}).action_create_payments()


def _seed_sales_orders(
    env,
    orders: list[dict[str, str]],
    lines_by_order: dict[str, list[dict[str, str]]],
    products,
    customers,
    pricelist,
    shift_days: int,
) -> None:
    SO = env["sale.order"]
    for order_row in orders:
        if order_row["kenh"] != "online":
            continue
        order_code = order_row["ma_don"]
        xmlid = f"order_{order_code.lower()}"
        if _get_by_xmlid(env, xmlid):
            continue
        existing = SO.search([("name", "=", order_code)], limit=1)
        if existing:
            _register_xmlid(env, xmlid, existing)
            continue

        order_vals = {
            "name": order_code,
            "partner_id": customers[order_row["ma_kh"]].id,
            "date_order": _shift_datetime_utc(order_row["ngay_mua"], shift_days),
            "client_order_ref": (
                f"{order_row['kenh_tt']}"
                f"{' / ' + order_row['ma_giam'] if order_row['ma_giam'] else ''}"
            ),
            "order_line": [
                Command.create(
                    {
                        "product_id": products[ln["ma_sp"]].id,
                        "name": _line_description(ln, products[ln["ma_sp"]]),
                        "product_uom_qty": int(ln["sl"]),
                        "price_unit": _unit_net_price(ln),
                        "tax_ids": [Command.clear()],
                    }
                )
                for ln in lines_by_order[order_code]
            ],
        }
        if pricelist:
            order_vals["pricelist_id"] = pricelist.id

        so = SO.create(order_vals)
        so.action_confirm()
        for move in so.picking_ids.move_ids:
            if move.product_id.tracking != "serial":
                continue
            row = next(r for r in lines_by_order[order_code] if r["ma_sp"] == move.product_id.default_code)
            lots = env["stock.lot"].search([("product_id", "=", move.product_id.id), ("name", "in", row["serials"])])
            move._do_unreserve()
            move.move_line_ids = [Command.create({
                "product_id": move.product_id.id, "product_uom_id": move.product_uom.id,
                "location_id": move.location_id.id, "location_dest_id": move.location_dest_id.id,
                "lot_id": lot.id, "quantity": 1,
            }) for lot in lots]
        so.date_order = _shift_datetime_utc(order_row["ngay_mua"], shift_days)

        if order_row["ngay_nhan"]:
            delivered_dt = _shift_datetime_utc(order_row["ngay_nhan"], shift_days)
            for picking in so.picking_ids:
                for move in picking.move_ids:
                    move.quantity = move.product_uom_qty
                    move.picked = True
                picking.with_context(skip_backorder=True, skip_sms=True).button_validate()
                picking.date_done = delivered_dt
            invoice = so._create_invoices()
            invoice.invoice_date = _shift_date(order_row["ngay_mua"], shift_days)
            invoice.action_post()
            if order_row["thanh_toan"] == "da_thu":
                _register_payment(env, invoice, _shift_date(order_row["ngay_nhan"], shift_days))

        _register_xmlid(env, xmlid, so)


def _get_or_open_pos_session(env, pos_config):
    session = env["pos.session"].search(
        [("config_id", "=", pos_config.id), ("state", "!=", "closed")],
        limit=1,
    )
    if not session:
        session = env["pos.session"].create({"config_id": pos_config.id, "user_id": env.uid})
        session.action_pos_session_open()
    return session


def _complete_pos_payment(order, payment_method, amount: float, payment_dt) -> None:
    order.add_payment(
        {
            "pos_order_id": order.id,
            "amount": amount,
            "payment_method_id": payment_method.id,
            "payment_date": payment_dt,
        }
    )
    order.action_pos_order_paid()
    order._create_order_picking()


def _seed_pos_orders(
    env,
    orders: list[dict[str, str]],
    lines_by_order: dict[str, list[dict[str, str]]],
    products,
    customers,
    pos_config,
    shift_days: int,
):
    PO = env["pos.order"]
    pm_map = {
        ("tien_mat" if pm.is_cash_count else "khac"): pm
        for pm in pos_config.payment_method_ids
    }
    session = None

    for order_row in orders:
        if order_row["kenh"] != "quay":
            continue
        order_code = order_row["ma_don"]
        xmlid = f"order_{order_code.lower()}"
        if _get_by_xmlid(env, xmlid):
            continue
        existing = PO.search([("name", "=", order_code)], limit=1)
        if existing:
            _register_xmlid(env, xmlid, existing)
            continue

        if session is None:
            session = _get_or_open_pos_session(env, pos_config)

        order_lines = lines_by_order[order_code]
        total = float(sum(int(ln["thanh_tien"]) for ln in order_lines))
        order_dt = _shift_datetime_utc(order_row["ngay_mua"], shift_days)
        order = PO.create(
            {
                "name": order_code,
                "session_id": session.id,
                "partner_id": customers[order_row["ma_kh"]].id,
                "date_order": order_dt,
                "internal_note": f"Mã đơn {order_code}",
                "amount_tax": 0.0,
                "amount_total": total,
                "amount_paid": 0.0,
                "amount_return": 0.0,
                "lines": [
                    Command.create(
                        {
                            "product_id": products[ln["ma_sp"]].id,
                            "full_product_name": _line_description(ln, products[ln["ma_sp"]]),
                            "qty": int(ln["sl"]),
                            "pack_lot_ids": [Command.create({"lot_name": sn}) for sn in ln["serials"]],
                            "price_unit": _unit_net_price(ln),
                            "price_subtotal": float(ln["thanh_tien"]),
                            "price_subtotal_incl": float(ln["thanh_tien"]),
                            "tax_ids": [Command.clear()],
                        }
                    )
                    for ln in order_lines
                ],
            }
        )
        pm = pm_map["tien_mat"] if order_row["kenh_tt"] == "tien_mat" else pm_map["khac"]
        _complete_pos_payment(order, pm, total, order_dt)
        _register_xmlid(env, xmlid, order)

    return session


def _seed_refund_history(env, pos_config, shift_days: int) -> bool:
    PO, SO = env["pos.order"], env["sale.order"]
    created_pos_refund = False

    for hist in _read_csv("refund_history.csv"):
        order_code = hist["ma_don"]
        product_code = hist["ma_sp"]
        xmlid = f"refund_{order_code.lower()}_{product_code.lower()}"
        if _get_by_xmlid(env, xmlid):
            continue

        tag = f"[HOAN-LS] {order_code} {product_code}"
        if order_code.startswith("POS"):
            origin = PO.search([("name", "=", order_code)], limit=1)
            if not origin:
                continue
            existing = PO.search(
                [("lines.refunded_orderline_id.order_id", "=", origin.id)],
                limit=1,
            )
            if existing:
                _register_xmlid(env, xmlid, existing)
                continue

            _get_or_open_pos_session(env, pos_config)
            refund_order = origin._refund()
            refund_order.lines.filtered(
                lambda line: line.product_id.default_code != product_code
            ).unlink()
            refund_order.lines.write({"qty": -int(hist["sl"])})
            refund_order.lines.pack_lot_ids[int(hist["sl"]):].unlink()
            refund_order.lines._onchange_amount_line_all()
            refund_order._compute_prices()
            refund_dt = _shift_datetime_utc(hist["ngay"], shift_days)
            refund_order.write({"date_order": refund_dt, "internal_note": tag})
            _complete_pos_payment(
                refund_order,
                origin.payment_ids[:1].payment_method_id,
                refund_order.amount_total,
                refund_dt,
            )
            _register_xmlid(env, xmlid, refund_order)
            created_pos_refund = True
        else:
            so = SO.search([("name", "=", order_code)], limit=1)
            if not so:
                continue
            existing_cn = so.invoice_ids.filtered(lambda m: m.move_type == "out_refund")[:1]
            if existing_cn:
                _register_xmlid(env, xmlid, existing_cn)
                continue
            invoice = so.invoice_ids.filtered(
                lambda m: m.move_type == "out_invoice" and m.state == "posted"
            )[:1]
            if not invoice:
                continue

            refund_date = _shift_date(hist["ngay"], shift_days)
            wizard = env["account.move.reversal"].with_context(
                active_model="account.move",
                active_ids=invoice.ids,
            ).create(
                {
                    "reason": tag,
                    "date": refund_date,
                    "journal_id": invoice.journal_id.id,
                }
            )
            res = wizard.refund_moves()
            credit_note = env["account.move"].browse(res["res_id"])
            credit_note.invoice_line_ids.filtered(
                lambda line: line.product_id and line.product_id.default_code != product_code
            ).unlink()
            credit_note.invoice_line_ids.filtered(lambda line: line.product_id).write(
                {"quantity": int(hist["sl"])}
            )
            sale_line = credit_note.invoice_line_ids.filtered(lambda l: l.product_id).sale_line_ids
            outbound = sale_line.move_ids.filtered(lambda m: m.location_dest_id.usage == "customer")
            ret = env["stock.return.picking"].with_context(
                active_id=outbound.picking_id.id, active_ids=outbound.picking_id.ids,
                active_model="stock.picking",
            ).create({})
            for row in ret.product_return_moves:
                row.quantity = int(hist["sl"]) if row.move_id == outbound else 0
            back = ret._create_return()
            move = back.move_ids
            if outbound.product_id.tracking == "serial":
                move.move_line_ids = [Command.clear()] + [Command.create({
                    "product_id": move.product_id.id, "product_uom_id": move.product_uom.id,
                    "location_id": move.location_id.id, "location_dest_id": move.location_dest_id.id,
                    "lot_id": lot.id, "quantity": 1,
                }) for lot in outbound.move_line_ids.lot_id[:int(hist["sl"])]]
            else:
                move.quantity = int(hist["sl"])
            move.picked = True
            back.with_context(skip_sms=True).button_validate()
            if back.state != "done":
                raise ValueError(order_code)
            back.date_done = _shift_datetime_utc(hist["ngay"], shift_days)
            if "refund_stock_move_id" in env["account.move.line"]._fields:
                credit_note.invoice_line_ids.filtered(lambda l: l.product_id).refund_stock_move_id = move
            credit_note.action_post()
            _register_payment(env, credit_note, refund_date)
            _register_xmlid(env, xmlid, credit_note)

    return created_pos_refund


# Trọng lượng đóng gói mẫu (kg) theo thứ tự danh mục GS-01..20.
WEIGHTS = (1, .65, .7, .25, .9, .6, .4, .45, .15, 2, 4, 1.3, 35, 18, .4, .7, .9, .3, 1.4, .12)


def _receive_stock(env, warehouse, product, qty, serials):
    supplier = env.ref("stock.stock_location_suppliers")
    target = warehouse.lot_stock_id
    picking = env["stock.picking"].create({
        "picking_type_id": warehouse.in_type_id.id, "origin": "GocSetUp / Nhập kho đầu kỳ",
        "location_id": supplier.id, "location_dest_id": target.id,
        "move_ids": [Command.create({
            "product_id": product.id, "product_uom_qty": qty, "product_uom": product.uom_id.id,
            "location_id": supplier.id, "location_dest_id": target.id,
        })],
    })
    picking.action_confirm()
    move = picking.move_ids
    if product.tracking == "serial":
        names = serials + [f"{product.default_code}-STOCK-{n:04}" for n in range(qty - len(serials))]
        lots = env["stock.lot"].create([dict(name=n, product_id=product.id, company_id=env.company.id) for n in names])
        move.move_line_ids = [Command.clear()] + [Command.create({
            "product_id": product.id, "product_uom_id": product.uom_id.id,
            "location_id": supplier.id, "location_dest_id": target.id,
            "lot_id": lot.id, "quantity": 1,
        }) for lot in lots]
    else:
        move.quantity = qty
    move.picked = True
    picking.with_context(skip_sms=True).button_validate()
    if picking.state != "done":
        raise ValueError(f"Chưa nhập được {product.default_code}")
    picking.date_done = fields.Datetime.now() - timedelta(days=180)


def _seed_gocsetup_catalog(env, warehouse, lines):
    """Dùng cùng danh mục cho website, Sales và POS."""
    products = {}
    sold = {}
    for line in lines:
        code = line["ma_sp"]
        sold[code] = sold.get(code, 0) + int(line["sl"])
    for refund in _read_csv("refund_history.csv"):
        sold[refund["ma_sp"]] -= int(refund["sl"])
    catalog = json.loads(CATALOG_JSON.read_text(encoding="utf-8"))
    Cat = env["product.category"]
    PubCat = env["product.public.category"]
    Tmpl = env["product.template"]

    root_cat = Cat.search([("name", "=", "Góc Setup")], limit=1) or Cat.create(
        {"name": "Góc Setup"}
    )

    pub_cats = {}
    int_cats = {}
    for seq, cat in enumerate(catalog.get("categories", []), start=1):
        cid = cat["id"]
        slug_key = cid.replace("-", "_")
        pub_xmlid = f"gs_cat_{slug_key}"
        pub_cat = _get_by_xmlid(env, pub_xmlid)
        if not pub_cat:
            pub_cat = PubCat.search([("name", "=", cat["name"])], limit=1)
            if not pub_cat:
                pub_cat = PubCat.create({"name": cat["name"], "sequence": seq})
            _register_xmlid(env, pub_xmlid, pub_cat)
        pub_cats[cid] = pub_cat

        int_cat = Cat.search(
            [("name", "=", cat["name"]), ("parent_id", "=", root_cat.id)],
            limit=1,
        ) or Cat.create({"name": cat["name"], "parent_id": root_cat.id})
        int_cats[cid] = int_cat

    for idx, prod in enumerate(catalog.get("products", []), start=1):
        pid = prod["id"]
        slug_key = pid.replace("-", "_")
        xmlid = f"gs_prod_{slug_key}"
        code = f"GS-{idx:02d}"
        pub_cat = pub_cats.get(prod["category_id"])
        int_cat = int_cats.get(prod["category_id"], root_cat)

        img_path = PRODUCT_IMG_DIR / prod.get("image_file", "")
        img_b64 = base64.b64encode(img_path.read_bytes()) if img_path.is_file() else None
        tag_records = _gocsetup_product_tags(env, prod)

        highlights = prod.get("highlights") or []
        desc_parts = [prod.get("description", "").strip()]
        if highlights:
            desc_parts.append("\n" + "\n".join(f"• {h}" for h in highlights))
        description_sale = "\n".join(p for p in desc_parts if p).strip()

        tmpl = _get_by_xmlid(env, xmlid)
        if not tmpl:
            tmpl = Tmpl.search([("default_code", "=", code)], limit=1)
            if not tmpl:
                vals = {
                    "name": prod["name"],
                    "default_code": code,
                    "list_price": float(prod["price_vnd"]),
                    "type": "consu",
                    "is_storable": True,
                    "weight": WEIGHTS[idx - 1],
                    "tracking": "serial" if any(r["serials"] for r in lines if r["ma_sp"] == code) else "none",
                    "categ_id": int_cat.id,
                    "product_tag_ids": [Command.set([t.id for t in tag_records])],
                    "website_published": False,
                    "sale_ok": True,
                    "available_in_pos": True,
                    "taxes_id": [Command.clear()],
                    "description_sale": description_sale,
                }
                if pub_cat:
                    vals["public_categ_ids"] = [Command.set([pub_cat.id])]
                if img_b64:
                    vals["image_1920"] = img_b64
                tmpl = Tmpl.create(vals)
                qty = int(prod.get("stock", 0)) + sold.get(code, 0)
                if qty and warehouse:
                    serials = [sn for row in lines if row["ma_sp"] == code for sn in row["serials"]]
                    _receive_stock(env, warehouse, tmpl.product_variant_id, qty, serials)
            _register_xmlid(env, xmlid, tmpl)

        sync_vals = {}
        if not tmpl.website_published:
            sync_vals["website_published"] = True
        if pub_cat and pub_cat not in tmpl.public_categ_ids:
            sync_vals["public_categ_ids"] = [Command.link(pub_cat.id)]
        if img_b64 and not tmpl.image_1920:
            sync_vals["image_1920"] = img_b64
        target_tag_ids = [t.id for t in tag_records]
        if set(tmpl.product_tag_ids.ids) != set(target_tag_ids):
            sync_vals["product_tag_ids"] = [Command.set(target_tag_ids)]
        if sync_vals:
            tmpl.write(sync_vals)
        products[code] = tmpl.product_variant_id
    return products


def load_demo_data(env, pricelist=None, pos_config=None) -> None:
    """Nạp toàn bộ dữ liệu mẫu H03.3 + đơn demo RC01 (SO001) idempotent."""
    fast_env = env(
        context={
            **env.context,
            "mail_create_nosubscribe": True,
            "mail_create_nolog": True,
            "tracking_disable": True,
            "no_reset_password": True,
        }
    )
    company = fast_env.company
    if pricelist is None:
        pricelist = fast_env["product.pricelist"].search(
            [("company_id", "=", company.id)],
            limit=1,
        )
    if pos_config is None:
        pos_config = fast_env["pos.config"].search(
            [("name", "=", "Quầy GocSetUp"), ("company_id", "=", company.id)],
            limit=1,
        )
    warehouse = fast_env["stock.warehouse"].search(
        [("company_id", "=", company.id)],
        limit=1,
    )

    shift_days = _compute_shift_days()
    orders = _read_csv("orders.csv")
    all_lines = _read_csv("order_lines.csv")
    lines_by_order: dict[str, list[dict[str, str]]] = {}
    for ln in all_lines:
        # Chỉ theo dõi serial cho thiết bị. Dòng có nhiều chiếc cần từng mã riêng.
        tracked = int(ln["ma_sp"][3:]) in (1, 4, 7, 11, 12, 13, 14)
        ln["serials"] = [
            ln["serial"] if i == 0 and ln["serial"] else f"{ln['ma_sp']}-{ln['ma_don']}-{i+1}"
            for i in range(int(ln["sl"]))
        ] if tracked else []
        lines_by_order.setdefault(ln["ma_don"], []).append(ln)

    products = _seed_gocsetup_catalog(fast_env, warehouse, all_lines)
    customers = _seed_customers(fast_env)
    _seed_portal_users(fast_env, customers)
    _seed_sales_orders(fast_env, orders, lines_by_order, products, customers, pricelist, shift_days)
    pos_session = _seed_pos_orders(
        fast_env, orders, lines_by_order, products, customers, pos_config, shift_days
    )
    created_pos_refund = _seed_refund_history(fast_env, pos_config, shift_days)

    if pos_session or created_pos_refund:
        open_sessions = fast_env["pos.session"].search(
            [("config_id", "=", pos_config.id), ("state", "!=", "closed")]
        )
        for sess in open_sessions:
            sess.action_pos_session_closing_control()
