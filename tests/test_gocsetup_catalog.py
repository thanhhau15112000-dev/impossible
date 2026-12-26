"""Đối chiếu dữ liệu demo với danh mục gốc trước khi cài Odoo."""

import csv
import json
from collections import Counter
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "odoo_addons/gocsetup_demo/data"


def rows(name: str) -> list[dict[str, str]]:
    with (DATA / "mau" / name).open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def test_orders_and_refunds_use_original_catalog() -> None:
    catalog = json.loads((DATA / "gocsetup_catalog.json").read_text(encoding="utf8"))
    prices = {f"GS-{i:02}": p["price_vnd"] for i, p in enumerate(catalog["products"], 1)}
    orders = {r["ma_don"]: r for r in rows("orders.csv")}
    lines = rows("order_lines.csv")
    history = rows("refund_history.csv")
    assert (len(prices), len(orders), len(lines), len(history)) == (20, 300, 464, 21)
    assert {r["ma_sp"] for r in lines} == set(prices)
    totals: Counter[str] = Counter()
    for line in lines:
        price = 0 if line["la_qua"] == "1" else prices[line["ma_sp"]]
        assert int(line["don_gia"]) == price
        net = price * int(line["sl"]) - int(line["giam_dong"])
        assert net == int(line["thanh_tien"]) >= 0
        totals[line["ma_don"]] += net
    assert dict(totals) == {code: int(order["tong_tien"]) for code, order in orders.items()}
    for refund in history:
        code = refund["ma_don"]
        assert orders[code]["ma_kh"] == refund["ma_kh"]
        line, = [r for r in lines if r["ma_don"] == code and r["ma_sp"] == refund["ma_sp"]]
        qty = int(refund["sl"])
        assert 0 < qty <= int(line["sl"])
        assert round(int(line["thanh_tien"]) * qty / int(line["sl"])) == int(refund["so_tien"])


def test_demo_cases() -> None:
    orders = {r["ma_don"]: r for r in rows("orders.csv")}
    assert orders["SO001"]["tong_tien"] == "6330000"
    assert orders["SO003"]["thanh_toan"] == "chua_thu"
    assert int(orders["POS111"]["tong_tien"]) > 5_000_000
    lines = rows("order_lines.csv")
    assert any(r["ma_don"] == "SO187" and r["sl"] == "2" for r in lines)
    assert any(r["ma_don"] == "POS109" and r["la_qua"] == "1" for r in lines)
    assert any(r["ma_don"] == "POS093" and r["ma_sp"] == "GS-09" and r["sl"] == "2"
               for r in lines)
    assert any(r["ma_don"] == "POS093" and r["ma_sp"] == "GS-09" and r["sl"] == "1"
               for r in rows("refund_history.csv"))
