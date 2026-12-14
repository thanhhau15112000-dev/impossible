"""Kiểm bản tham chiếu tools/refund_rules.py khớp CSV mong đợi.

Khi viết code module thật, copy test này và thay `R.quyet_dinh` bằng hàm của module.
Chạy: uv run pytest tests/test_refund_rules_ref.py -q
"""
import csv
import sys
from collections import Counter
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import gen_data as G  # noqa: E402
import refund_rules as R  # noqa: E402


def _doc_csv(ten_file: str) -> list[dict[str, str]]:
    with open(ROOT / "data/mau" / ten_file, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


CA = _doc_csv("refund_cases_expected.csv")


def test_du_40_ca() -> None:
    assert len(CA) == 40


def ca(ma: str) -> dict[str, str]:
    return next(x for x in CA if x["ma_ca"] == ma)


def test_demo_chinh_tu_duyet() -> None:
    assert (ca("RC01")["ket_qua_mong_doi"], int(ca("RC01")["tien_hoan_mong_doi"])) == ("tu_duyet", 400_000)


def test_khau_hao_10_phan_tram() -> None:
    assert int(ca("RC27")["tien_hoan_mong_doi"]) == 12_591_000  # laptop 13.990.000 x 90%


def test_csv_tai_lap() -> None:
    """Sinh lại dữ liệu phải ra đúng file đang có (seed cố định)."""
    import importlib
    import io
    import contextlib
    cu = (ROOT / "data/mau/refund_cases_expected.csv").read_bytes()
    importlib.reload(G)
    with contextlib.redirect_stdout(io.StringIO()):
        G.main()
    assert (ROOT / "data/mau/refund_cases_expected.csv").read_bytes() == cu


def test_nguong_tu_duyet() -> None:
    for r in CA:
        if r["ket_qua_mong_doi"] == "tu_duyet":
            assert int(r["tien_hoan_mong_doi"]) < R.NGUONG_TU_DUYET


def test_so_luong_du_lieu_mau() -> None:
    """Kiểm tra đủ số lượng bản ghi dữ liệu mô phỏng và phân bố 5 nhóm ticket."""
    assert len(_doc_csv("orders.csv")) == 300
    assert len(_doc_csv("products.csv")) == 40
    assert len(_doc_csv("customers.csv")) == 80
    assert len(_doc_csv("policy.csv")) == 25
    assert len(CA) == 40

    tickets = _doc_csv("tickets_phan_loai.csv")
    assert len(tickets) == 80
    dem_nhan = Counter(t["nhan_mong_doi"] for t in tickets)
    for nhan in ("refund", "exchange", "repair", "consult", "escalate"):
        assert dem_nhan[nhan] >= 10


def test_toan_bo_40_ca_khop_quy_tac() -> None:
    """Đối chiếu toàn bộ 40 ca trong CSV với bộ quy tắc tham chiếu refund_rules.py."""
    orders = {r["ma_don"]: r for r in _doc_csv("orders.csv")}
    lines = {(r["ma_don"], r["ma_sp"]): r for r in _doc_csv("order_lines.csv")}
    prods = {r["ma_sp"]: r for r in _doc_csv("products.csv")}
    hist = _doc_csv("refund_history.csv")

    for r in CA:
        o = orders[r["ma_don"]]
        ln = lines[(r["ma_don"], r["ma_sp"])]
        sp = prods[r["ma_sp"]]
        ngay_yc = date.fromisoformat(r["ngay_yeu_cau"])
        da_tra = sum(
            int(h["sl"])
            for h in hist
            if h["ma_don"] == r["ma_don"] and h["ma_sp"] == r["ma_sp"]
        )
        so_hs = sum(
            1
            for h in hist
            if h["ma_kh"] == o["ma_kh"] and (ngay_yc - date.fromisoformat(h["ngay"])).days <= 30
        )
        gia_qua = int(prods[r["ma_qua_thieu"]]["gia_niem_yet"]) if r["ma_qua_thieu"] else 0

        c = R.Ca(
            so_ngay=int(r["so_ngay"]),
            gia_thuc_tra_1sp=int(ln["thanh_tien"]) // int(ln["sl"]),
            sl_yeu_cau=int(r["sl_yeu_cau"]),
            sl_con_tra=int(ln["sl"]) - da_tra,
            da_thu_tien=o["thanh_toan"] == "da_thu",
            kenh=o["kenh"],
            loai_dac_thu=sp["loai_dac_thu"],
            bao_hanh_thang=int(sp["bao_hanh_thang"]),
            ly_do=r["ly_do"],
            tinh_trang=r["tinh_trang_kiem"],
            muon=r["muon"],
            thieu_hop=bool(int(r["thieu_hop"])),
            thieu_phu_kien=int(r["thieu_phu_kien"]),
            gia_qua_thieu=gia_qua,
            da_kich_hoat=bool(int(r["da_kich_hoat"])),
            da_dang_xuat=bool(int(r["da_dang_xuat"])),
            serial_khop=bool(int(r["serial_khop"])),
            ho_so_mo_khac=bool(int(r["ho_so_mo_khac"])),
            so_ho_so_30_ngay=so_hs,
        )
        kq, tien, refs, truot = R.quyet_dinh(c)
        kenh = R.kenh_chi(o["kenh"], o["kenh_tt"], tien) if tien > 0 else ""

        assert kq == r["ket_qua_mong_doi"], r["ma_ca"]
        assert tien == int(r["tien_hoan_mong_doi"]), r["ma_ca"]
        assert kenh == r["kenh_chi_mong_doi"], r["ma_ca"]
        assert ";".join(refs) == r["dieu_khoan"], r["ma_ca"]
        assert ";".join(truot) == r["dk_truot"], r["ma_ca"]


def test_don_chua_thu_tien_khong_hoan() -> None:
    for ma_ca in ("RC05", "RC39"):
        r = ca(ma_ca)
        assert (r["ket_qua_mong_doi"], int(r["tien_hoan_mong_doi"]), r["kenh_chi_mong_doi"]) == ("hoan_0d", 0, "")

    c = R.Ca(
        so_ngay=1,
        gia_thuc_tra_1sp=450_000,
        sl_yeu_cau=1,
        sl_con_tra=1,
        da_thu_tien=False,
        kenh="online",
        loai_dac_thu="thuong",
        bao_hanh_thang=12,
        ly_do="hong",
        tinh_trang="loi_nsx",
    )
    assert R.quyet_dinh(c) == ("hoan_0d", 0, ["CS-6.1"], [])


def test_khau_tru_va_lam_tron() -> None:
    assert int(ca("RC10")["tien_hoan_mong_doi"]) == 360_000
    assert int(ca("RC27")["tien_hoan_mong_doi"]) == 12_591_000
    assert int(ca("RC28")["tien_hoan_mong_doi"]) == 2_279_000
    assert int(ca("RC32")["tien_hoan_mong_doi"]) == 14_250_000
    assert int(ca("RC33")["tien_hoan_mong_doi"]) == 17_100_000

    # CS-4.4: khoản trừ vượt giá thực trả thì tiền hoàn không âm
    c = R.Ca(
        so_ngay=2,
        gia_thuc_tra_1sp=200_000,
        sl_yeu_cau=1,
        sl_con_tra=1,
        da_thu_tien=True,
        kenh="quay",
        loai_dac_thu="thuong",
        bao_hanh_thang=12,
        ly_do="hong",
        tinh_trang="loi_nsx",
        gia_qua_thieu=390_000,
    )
    kq, tien, _, _ = R.quyet_dinh(c)
    assert kq == "cho_truong_ca"
    assert tien == 0


def test_chan_so_luong_va_tham_quyen() -> None:
    assert (ca("RC07")["ket_qua_mong_doi"], ca("RC07")["dieu_khoan"]) == ("chan_sl", "BR3")
    assert (ca("RC36")["ket_qua_mong_doi"], ca("RC36")["dk_truot"]) == ("cho_quan_ly", "A6")
    assert (ca("RC37")["ket_qua_mong_doi"], ca("RC37")["dk_truot"]) == ("cho_truong_ca", "A5")
    assert (ca("RC38")["ket_qua_mong_doi"], ca("RC38")["kenh_chi_mong_doi"]) == ("cho_quan_ly", "chuyen_khoan")


def test_hang_dac_thu() -> None:
    assert (ca("RC08")["ket_qua_mong_doi"], ca("RC08")["dieu_khoan"]) == ("tu_choi", "CS-3.1")
    assert (ca("RC30")["ket_qua_mong_doi"], ca("RC30")["dieu_khoan"]) == ("tu_choi", "CS-3.2")
    assert (ca("RC31")["ket_qua_mong_doi"], int(ca("RC31")["tien_hoan_mong_doi"])) == ("cho_truong_ca", 2_990_000)
    assert (ca("RC34")["ket_qua_mong_doi"], ca("RC34")["dieu_khoan"]) == ("cho_bo_sung", "CS-3.3")
    assert (ca("RC35")["ket_qua_mong_doi"], ca("RC35")["dieu_khoan"]) == ("cho_quan_ly", "CS-3.4")
