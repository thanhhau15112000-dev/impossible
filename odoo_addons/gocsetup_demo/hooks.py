"""Khởi tạo cấu hình cửa hàng mẫu GocSetUp theo hướng idempotent."""

from odoo import Command

COMPANY_NAME = "GocSetUp"
PRICELIST_NAME = "Bảng giá GocSetUp (VND)"
# Odoo lấy bảng giá đầu tiên theo sequence, bảng giá "Mặc định" tự sinh có sequence 10.
PRICELIST_SEQUENCE = 1
POS_CONFIG_NAME = "Quầy GocSetUp"
CASH_PM_NAME = "Tiền mặt (GocSetUp)"
BANK_PM_NAME = "Chuyển khoản/Thẻ (GocSetUp)"


def _ensure_vn_and_vnd(env, company):
    vn_country = env.ref("base.vn", raise_if_not_found=False)
    vnd = env.ref("base.VND", raise_if_not_found=False)
    if vnd and not vnd.active:
        vnd.active = True

    vals = {}
    if company.name in ("My Company", "YourCompany", ""):
        vals["name"] = COMPANY_NAME
    if vn_country and not company.country_id:
        vals["country_id"] = vn_country.id

    has_moves = bool(
        env["account.move"].search_count([("company_id", "=", company.id)], limit=1)
    )
    if vnd and company.currency_id != vnd and not has_moves:
        vals["currency_id"] = vnd.id

    if vals:
        company.write(vals)
    return vnd


def _ensure_chart_of_accounts(env, company):
    if company.chart_template:
        return
    env["account.chart.template"].try_loading(
        "vn",
        company=company,
        install_demo=False,
    )


def _ensure_pricelist(env, company, vnd):
    if not vnd:
        return None
    pricelist = env["product.pricelist"].search(
        [("name", "=", PRICELIST_NAME), ("company_id", "=", company.id)],
        limit=1,
    )
    if not pricelist:
        pricelist = env["product.pricelist"].create(
            {
                "name": PRICELIST_NAME,
                "currency_id": vnd.id,
                "company_id": company.id,
            }
        )
    pricelist.sequence = PRICELIST_SEQUENCE
    return pricelist


def _ensure_journal(env, company, journal_type, name, code):
    journal = env["account.journal"].search(
        [("type", "=", journal_type), ("company_id", "=", company.id)],
        limit=1,
    )
    if not journal:
        journal = env["account.journal"].create(
            {
                "name": name,
                "type": journal_type,
                "code": code,
                "company_id": company.id,
            }
        )
    return journal


def _ensure_pos_payment_method(env, company, name, journal, is_cash_count):
    pm = env["pos.payment.method"].search(
        [("name", "=", name), ("company_id", "=", company.id)],
        limit=1,
    )
    if not pm:
        pm = env["pos.payment.method"].create(
            {
                "name": name,
                "journal_id": journal.id,
                "is_cash_count": is_cash_count,
                "company_id": company.id,
            }
        )
    return pm


def _ensure_pos_config(env, company, payment_methods, pricelist):
    pos_config = env["pos.config"].search(
        [("name", "=", POS_CONFIG_NAME), ("company_id", "=", company.id)],
        limit=1,
    )
    if not pos_config:
        vals = {
            "name": POS_CONFIG_NAME,
            "company_id": company.id,
            "payment_method_ids": [Command.set([pm.id for pm in payment_methods])],
        }
        if pricelist:
            vals["pricelist_id"] = pricelist.id
            vals["available_pricelist_ids"] = [Command.set([pricelist.id])]
            vals["use_pricelist"] = True
        pos_config = env["pos.config"].create(vals)
    return pos_config


def setup_store(env):
    """Thiết lập cửa hàng mẫu và nạp bộ dữ liệu 300 đơn + ca demo RC01 (SO001)."""
    from .seed_data import load_demo_data

    company = env.company
    vnd = _ensure_vn_and_vnd(env, company)
    _ensure_chart_of_accounts(env, company)
    pricelist = _ensure_pricelist(env, company, vnd)

    cash_journal = _ensure_journal(env, company, "cash", "Tiền mặt GocSetUp", "GSTM")
    bank_journal = _ensure_journal(env, company, "bank", "Ngân hàng GocSetUp", "GSNH")

    pm_cash = _ensure_pos_payment_method(env, company, CASH_PM_NAME, cash_journal, True)
    pm_bank = _ensure_pos_payment_method(env, company, BANK_PM_NAME, bank_journal, False)
    pos_config = _ensure_pos_config(env, company, [pm_cash, pm_bank], pricelist)
    load_demo_data(env, pricelist=pricelist, pos_config=pos_config)


def post_init_hook(env):
    """Hook chạy một lần khi cài mới addon gocsetup_demo.

    Trên DB sạch cài chung với `account`, Odoo 19 gắn `_auto_install_template`
    để tự nạp `generic_coa` (USD) sau khi mọi module tải xong. Thay hook này
    bằng `setup_store` để nạp thẳng `vn` (VND) và tránh bị ghi đè/xóa POS config.
    """
    if hasattr(env.registry, "_auto_install_template"):
        env.registry._auto_install_template = setup_store
        return
    setup_store(env)
