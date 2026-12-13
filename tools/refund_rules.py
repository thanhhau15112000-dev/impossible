"""Bộ quy tắc THAM CHIẾU cho chính sách đổi trả (docs/business/chinh-sach-doi-tra.md).

Dùng để sinh cột "kết quả mong đợi" trong data/mau/*.csv. Code thật trong module
`refund_agent` phải cho ra cùng kết quả (pytest đối chiếu CSV).
Chỉ dùng thư viện chuẩn. Mọi số tiền là VND, số nguyên.
"""
from __future__ import annotations

from dataclasses import dataclass, field

# ---------------------------------------------------------------- hằng số chính sách
HAN_TRA = 7            # CS-2: ngày được trả hoàn tiền
HAN_DOI = 30           # CS-2: ngày được đổi 1-1
PHI_KHAU_HAO = 0.10    # CS-2.3: trả hàng không lỗi đã mở hộp
TRU_THIEU_HOP = 0.02   # CS-4.1
TRU_PHU_KIEN = 0.05    # CS-4.2, mỗi loại phụ kiện thiếu
NGUONG_TU_DUYET = 500_000      # CS-8 / BR7
NGUONG_QUAN_LY = 5_000_000     # CS-8
QUY_TIEN_MAT = 5_000_000       # CS-6.2
MAX_HO_SO_30_NGAY = 3          # CS-7.1

# (mã, nhóm, nội dung) — nguồn duy nhất để sinh policy.csv
DIEU_KHOAN = [
    ("CS-1.1", "Phạm vi", "Áp dụng cho hàng mua online và tại quầy của cửa hàng; mốc tính ngày là ngày nhận hàng (online) hoặc ngày mua (tại quầy)"),
    ("CS-1.2", "Phạm vi", "Lỗi NSX là lỗi phần cứng/phần mềm gốc do nhân viên kiểm xác nhận; lỗi người dùng gồm rơi vỡ, vào nước, cháy nổ do nguồn điện, tự tháo máy"),
    ("CS-2.1", "Ma trận", "Lỗi NSX hoặc giao sai trong 7 ngày: hoàn 100% giá thực trả hoặc đổi 1-1, theo lựa chọn của khách"),
    ("CS-2.2", "Ma trận", "Lỗi NSX từ ngày 8 đến ngày 30: đổi 1-1 cùng mẫu; hết mẫu thì đổi mẫu tương đương hoặc hoàn 100% do trưởng ca duyệt"),
    ("CS-2.3", "Ma trận", "Không lỗi trong 7 ngày: còn seal hoàn 100%; đã mở hộp hoàn sau khi trừ phí khấu hao 10% giá thực trả; ngoại hình phải như mới"),
    ("CS-2.4", "Ma trận", "Lỗi NSX sau 30 ngày và còn bảo hành: sửa bảo hành miễn phí (CS-5)"),
    ("CS-2.5", "Ma trận", "Lỗi người dùng hoặc hết bảo hành: không trả/đổi; nhận sửa có phí"),
    ("CS-3.1", "Hàng đặc thù", "Key, phần mềm, thẻ cào đã kích hoạt hoặc đã cào: không trả, không đổi"),
    ("CS-3.2", "Hàng đặc thù", "Tai nghe in-ear và hàng tiếp xúc cơ thể: không nhận trả khi không lỗi mà đã mở hộp"),
    ("CS-3.3", "Hàng đặc thù", "Điện thoại, tablet, laptop phải đăng xuất iCloud/Google/Microsoft và gỡ mật khẩu trước khi nhận lại; chưa đăng xuất thì hồ sơ chờ bổ sung"),
    ("CS-3.4", "Hàng đặc thù", "Hàng có số serial: serial trên máy phải khớp serial trên đơn gốc; không khớp thì chuyển quản lý"),
    ("CS-4.1", "Hao hụt", "Thiếu hộp khi trả hàng không lỗi: trừ 2% giá thực trả (không trừ khi lỗi NSX/giao sai)"),
    ("CS-4.2", "Hao hụt", "Thiếu phụ kiện đi kèm (sạc, cáp, đầu chuyển): trừ 5% giá thực trả cho mỗi loại thiếu"),
    ("CS-4.3", "Hao hụt", "Quà tặng kèm phải trả lại cùng; không trả thì trừ giá niêm yết của quà"),
    ("CS-4.4", "Hao hụt", "Số tiền hoàn làm tròn xuống đến 1.000đ và không âm"),
    ("CS-5.1", "Bảo hành", "Bảo hành theo thời hạn ghi trên sản phẩm (0 đến 60 tháng trong dữ liệu mẫu); tem bảo hành rách hoặc lỗi người dùng thì không bảo hành"),
    ("CS-5.2", "Bảo hành", "Sửa bảo hành quá 15 ngày làm việc thì cửa hàng đổi máy tương đương cho khách"),
    ("CS-6.1", "Hoàn tiền", "Khách có thể chọn chuyển khoản hoặc nhận tiền mặt tại quầy; đơn chưa thu tiền thì hoàn 0đ"),
    ("CS-6.2", "Hoàn tiền", "Khách nhận tiền mặt tại quầy sau xác minh, trong hạn mức 5.000.000đ mỗi hồ sơ và khi quỹ đủ, kể cả với đơn mua online"),
    ("CS-6.3", "Hoàn tiền", "Chuyển khoản hoàn trong 3 đến 5 ngày làm việc kể từ khi hồ sơ được duyệt"),
    ("CS-7.1", "Chống lạm dụng", "Mỗi khách tối đa 3 hồ sơ hoàn tiền trong 30 ngày; vượt thì quản lý duyệt"),
    ("CS-7.2", "Chống lạm dụng", "Mất hóa đơn: đối chiếu email mua hàng hoặc xác minh OTP qua liên hệ lưu trên đơn gốc; chưa xác minh thì dừng hoàn tiền"),
    ("CS-8.1", "Thẩm quyền", "Tự duyệt khi đạt đủ A1-A7 (tiền hoàn dưới 500.000đ)"),
    ("CS-8.2", "Thẩm quyền", "Trưởng ca duyệt hồ sơ dưới 5.000.000đ không đạt tự duyệt"),
    ("CS-8.3", "Thẩm quyền", "Quản lý cửa hàng duyệt hồ sơ từ 5.000.000đ, ngoại lệ chính sách, nghi gian lận"),
]

# lý do khách khai -> tình trạng kiểm hàng được coi là "khớp" (A4)
KHOP_LY_DO = {"hong": {"loi_nsx"}, "sai_sp": {"giao_sai"}}


@dataclass
class Ca:
    """Một yêu cầu trả 1 dòng hàng."""
    so_ngay: int                 # từ mốc CS-1.1 đến ngày yêu cầu
    gia_thuc_tra_1sp: int        # giá sau phân bổ giảm giá (BR2)
    sl_yeu_cau: int
    sl_con_tra: int              # SL đã mua - SL đã trả
    da_thu_tien: bool
    kenh: str                    # online | quay
    loai_dac_thu: str            # thuong | key | in_ear | thiet_bi_tk
    bao_hanh_thang: int
    ly_do: str                   # hong | sai_sp | khong_nhu_mo_ta | doi_y | khac
    tinh_trang: str              # loi_nsx | giao_sai | khong_loi_con_seal | khong_loi_da_mo | loi_nguoi_dung
    muon: str = "tien"           # tien | doi
    thieu_hop: bool = False
    thieu_phu_kien: int = 0
    gia_qua_thieu: int = 0
    da_kich_hoat: bool = False
    da_dang_xuat: bool = True
    serial_khop: bool = True
    ho_so_mo_khac: bool = False
    so_ho_so_30_ngay: int = 0    # số hồ sơ hoàn của khách trong 30 ngày, chưa tính ca này
    giam_can_phan_bo_tay: bool = False
    ly_do_truot: list = field(default_factory=list)


def _lam_tron(x: float) -> int:
    return max(0, int(x) // 1000 * 1000)


def quyet_dinh(c: Ca) -> tuple[str, int, list[str], list[str]]:
    """Trả (kết quả, tiền hoàn, điều khoản áp dụng, điều kiện tự duyệt bị trượt).

    Kết quả: tu_duyet | cho_truong_ca | cho_quan_ly | exchange | repair | repair_co_phi
             | tu_choi | hoan_0d | chan_sl | cho_bo_sung
    """
    if c.sl_yeu_cau > c.sl_con_tra:
        return "chan_sl", 0, ["BR3"], []
    if c.loai_dac_thu == "key" and c.da_kich_hoat:
        return "tu_choi", 0, ["CS-3.1"], []
    if not c.serial_khop:
        return "cho_quan_ly", 0, ["CS-3.4"], []
    if c.loai_dac_thu == "thiet_bi_tk" and not c.da_dang_xuat:
        return "cho_bo_sung", 0, ["CS-3.3"], []

    loi = c.tinh_trang in ("loi_nsx", "giao_sai")
    if c.tinh_trang == "loi_nguoi_dung":
        return "repair_co_phi", 0, ["CS-2.5"], []
    con_bh = c.so_ngay <= c.bao_hanh_thang * 30
    if c.so_ngay > HAN_TRA:
        if loi and c.so_ngay <= HAN_DOI:
            return "exchange", 0, ["CS-2.2"], []
        if loi and con_bh:
            return "repair", 0, ["CS-2.4", "CS-5.1"], []
        if loi:
            return "repair_co_phi", 0, ["CS-2.5"], []
        return "tu_choi", 0, ["CS-2.3"], []
    # trong 7 ngày
    if loi and c.muon == "doi":
        return "exchange", 0, ["CS-2.1"], []
    if c.tinh_trang == "khong_loi_da_mo" and c.loai_dac_thu == "in_ear":
        return "tu_choi", 0, ["CS-3.2"], []

    refs = ["CS-2.1"] if loi else ["CS-2.3"]
    goc = c.gia_thuc_tra_1sp * c.sl_yeu_cau
    tru = 0.0
    if c.tinh_trang == "khong_loi_da_mo":
        tru += goc * PHI_KHAU_HAO
    if c.thieu_hop and not loi:
        tru += goc * TRU_THIEU_HOP
        refs.append("CS-4.1")
    if c.thieu_phu_kien:
        tru += goc * TRU_PHU_KIEN * c.thieu_phu_kien
        refs.append("CS-4.2")
    if c.gia_qua_thieu:
        tru += c.gia_qua_thieu
        refs.append("CS-4.3")
    tien = _lam_tron(goc - tru)
    if not c.da_thu_tien:
        return "hoan_0d", 0, ["CS-6.1"], []

    truot = []
    if tien >= NGUONG_TU_DUYET:
        truot.append("A1")
    if c.ly_do not in KHOP_LY_DO:
        truot.append("A2")
    elif c.tinh_trang not in KHOP_LY_DO[c.ly_do]:
        truot.append("A4")
    if c.ho_so_mo_khac:
        truot.append("A5")
    if c.so_ho_so_30_ngay >= MAX_HO_SO_30_NGAY:
        truot.append("A6")
    if c.giam_can_phan_bo_tay or tru > 0:
        truot.append("A7")

    if not truot:
        return "tu_duyet", tien, refs + ["CS-8.1"], []
    if tien >= NGUONG_QUAN_LY or "A6" in truot:
        return "cho_quan_ly", tien, refs + ["CS-8.3"], truot
    return "cho_truong_ca", tien, refs + ["CS-8.2"], truot


def kenh_chi(kenh_don: str, kenh_tt: str, tien: int) -> str:
    """Chọn phương thức mặc định khi sinh ca mẫu; khách có thể chọn khác trong Odoo."""
    if tien == 0:
        return ""
    if kenh_don == "quay" and kenh_tt == "tien_mat" and tien <= QUY_TIEN_MAT:
        return "tien_mat"
    return "chuyen_khoan"


def phan_loai(y_dinh: str, co_don: bool, so_ngay: int | None, tinh_trang_khai: str,
              loai_dac_thu: str, bao_hanh_thang: int, muon: str) -> str:
    """Nhãn ticket: refund | exchange | repair | consult | escalate (phan-loai-yeu-cau.md §2).

    y_dinh do LLM đoán: hoi | yeu_cau | khieu_nai | bat_thuong.
    """
    if y_dinh in ("khieu_nai", "bat_thuong"):
        return "escalate"
    if y_dinh == "hoi":
        return "consult"
    if not co_don or so_ngay is None:
        return "escalate"
    if loai_dac_thu == "key":
        return "consult"            # giải thích CS-3.1
    if tinh_trang_khai == "loi_nguoi_dung":
        return "repair"             # sửa có phí CS-2.5
    loi = tinh_trang_khai in ("loi_nsx", "giao_sai")
    if so_ngay <= HAN_TRA:
        if loi and muon == "doi":
            return "exchange"
        if not loi and loai_dac_thu == "in_ear":
            return "consult"        # CS-3.2
        return "refund"
    if loi and so_ngay <= HAN_DOI:
        return "exchange"
    if loi and so_ngay <= bao_hanh_thang * 30:
        return "repair"
    return "consult"                # hết hạn: giải thích chính sách


if __name__ == "__main__":
    demo = Ca(so_ngay=1, gia_thuc_tra_1sp=400_000, sl_yeu_cau=1, sl_con_tra=1, da_thu_tien=True,
              kenh="online", loai_dac_thu="thuong", bao_hanh_thang=12, ly_do="hong", tinh_trang="loi_nsx")
    print(quyet_dinh(demo))  # ('tu_duyet', 400000, [...], [])
