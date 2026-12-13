"""Kiểm bản tham chiếu tools/refund_rules.py khớp CSV mong đợi.

Khi viết code module thật, copy test này và thay `R.quyet_dinh` bằng hàm của module.
Chạy: uv run pytest tests/test_refund_rules_ref.py -q
"""
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import gen_data as G  # noqa: E402
import refund_rules as R  # noqa: E402

CA = list(csv.DictReader(open(ROOT / "data/mau/refund_cases_expected.csv", encoding="utf-8")))


def test_du_40_ca():
    assert len(CA) == 40


def ca(ma):
    return next(x for x in CA if x["ma_ca"] == ma)


def test_demo_chinh_tu_duyet():
    assert (ca("RC01")["ket_qua_mong_doi"], int(ca("RC01")["tien_hoan_mong_doi"])) == ("tu_duyet", 400_000)


def test_khau_hao_10_phan_tram():
    assert int(ca("RC27")["tien_hoan_mong_doi"]) == 12_591_000  # laptop 13.990.000 x 90%


def test_csv_tai_lap():
    """Sinh lại dữ liệu phải ra đúng file đang có (seed cố định)."""
    import importlib
    import io
    import contextlib
    cu = (ROOT / "data/mau/refund_cases_expected.csv").read_bytes()
    importlib.reload(G)
    with contextlib.redirect_stdout(io.StringIO()):
        G.main()
    assert (ROOT / "data/mau/refund_cases_expected.csv").read_bytes() == cu


def test_nguong_tu_duyet():
    for r in CA:
        if r["ket_qua_mong_doi"] == "tu_duyet":
            assert int(r["tien_hoan_mong_doi"]) < R.NGUONG_TU_DUYET
