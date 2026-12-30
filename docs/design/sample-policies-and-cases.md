# Q04 · Bộ chính sách mẫu và Bảng ca tính tay

[Định hướng](design-direction.md) · [Quy trình D01–D35](business-baseline.md) · [Đối chiếu Q01](business-rules-and-states.md) · [Nghiệm thu](../acceptance-and-demo.md) · [Dữ liệu JSON](sample-policies.json)

Tài liệu này là đầu ra của **Q04 (`ITCP-152`)**, cung cấp **hai bộ chính sách có tham số khác nhau** (để Hậu nạp vào `H03 · gocsetup_demo` và chứng minh hệ thống không viết cứng quy định) cùng **bảng ca tính tay độc lập** (để dùng làm chuẩn đối chiếu cho `Q03`, `Q05` và `P06`).

> **Nguyên tắc tính tay theo đặc tả hiện hành ([acceptance-and-demo.md](../acceptance-and-demo.md)):**
> 1. **Không tự duyệt (`D27`, `P0-13`):** Mọi khoản hoàn đều cần con người duyệt (bỏ nhãn `tu_duyet` của bộ mẫu cũ).
> 2. **Tính nguyên VND đến 1 đồng (`D23`, `P0-06`):** Không làm tròn xuống hàng nghìn (`RC28` ra `2.279.200đ`, không phải `2.279.000đ`).
> 3. **Chưa phát hiện lỗi không trừ phí (`D11c`, `P0-10`):** Báo lỗi nhưng kho chưa tái hiện được (`RC10`) phải giữ mở, khấu trừ `0đ`, không tự chuyển sang đổi ý trừ 10%.
> 4. **Phân biệt tiền `unknown` với `0đ` (`P0-05`, `data-model.md`):** Thiếu căn cứ/sai serial/chưa đăng xuất là `unknown` (`None`), không hiển thị `0đ`. Chỉ đơn COD đã xác minh chưa thu mới là `known = 0đ` (nhưng không lập chứng từ chi).

---

> Nhóm đã chốt ngày 30/12/2026: bỏ Trưởng ca, Quản lý duyệt mọi khoản. Chỗ ghi "Trưởng ca" trong các bảng dưới đây khớp với code và test hiện tại, sẽ đổi cùng code ở ITCP-212.

## 1. So sánh hai bộ chính sách mẫu

**Cách nạp demo theo [#24](https://github.com/thanhhau15112000-dev/impossible/issues/24#issuecomment-7993505139).** Trên cùng Odoo, tạo hai công ty. Chọn GocSetUp khi nhập `GOCSETUP-V1`, chuyển sang TechMart trước khi nhập `TECHMART-V1`. Kiểm tra tên công ty trên từng bản nháp trước khi duyệt. Giữ ngày hiệu lực gốc của cả hai mẫu. Mỗi dòng bán chỉ khớp một bản theo công ty của đơn, ngày mua, kênh và sản phẩm. Không có bản hoặc có nhiều bản phù hợp thì dừng để xác minh. Thử ngày 10 ở cả hai công ty để đối chiếu kết quả.

File máy đọc được nằm ở [sample-policies.json](sample-policies.json) để Hậu nạp trực tiếp vào `H03` (`gocsetup_demo`) và dùng cho `pytest` ở `Q03` / `P06`.

| Tham số cấu hình | Bộ 1: `GOCSETUP-V1` (Mẫu chuẩn) | Bộ 2: `TECHMART-V1` (Đối chứng) | Ý nghĩa kiểm chứng |
| --- | --- | --- | --- |
| Hạn hoàn tiền (`refund_window_days`) | **7 ngày** | **15 ngày** | Ca ngày 10 (`RC02`, `P0-14`) đổi hướng giữa `exchange` và `refund`. |
| Hạn đổi lỗi NSX (`exchange_window_days`) | **30 ngày** | **45 ngày** | Ca ngày 40 (`RC06`) đổi hướng giữa `repair` và `exchange`. |
| Hạn bàn giao hàng (`return_handover_days`) | 7 ngày | 10 ngày | Kiểm tham số `D12b`. |
| Khấu hao đổi ý đã mở hộp (`opened_box_restocking_pct`) | **10%** | **15%** | Ca `RC27`, `RC28` cho số tiền hoàn khác nhau. |
| Phí thiếu hộp khi không lỗi (`missing_box_deduction_pct`) | **2%** | **5%** | Ca `RC28` cộng dồn 12% vs 20%. |
| Phí thiếu mỗi phụ kiện (`missing_accessory_deduction_pct_each`) | **5%** (áp cả lỗi NSX) | **8%** (áp cả lỗi NSX) | Ca `RC32` ra `14.250.000đ` vs `13.800.000đ`. |
| Chế độ voucher trả lẻ (`voucher_partial_return_mode`) | **`recover_difference`** (trừ chênh lệch) | **`return_full_group`** (trả cả nhóm) | Ca `P0-07` trả lẻ `300.000đ` vs yêu cầu trả cả nhóm. |
| Hạn mức tiền mặt tại quầy (`cash_counter_max_amount_vnd`) | **5.000.000đ** | **2.000.000đ** | Ca `RC16` (`2.790.000đ`) tại quầy đổi phương thức chi. |
| Ngưỡng duyệt Trưởng ca / Quản lý | `< 5.000.000đ` / `≥ 5.000.000đ` | `< 2.000.000đ` / `≥ 2.000.000đ` | Ca `RC16`, `RC28` đổi cấp người duyệt. |
| Cảnh báo tần suất (`D25a`) | **3 lần / 30 ngày** | **2 lần / 30 ngày** | Kiểm cảnh báo lịch sử hoàn `D25a/b`. |
| Thời hạn lưu bằng chứng (`media_retention_days`) | **90 ngày** | **30 ngày** | Khớp kịch bản đổi TTL `90 → 30` ở `P1-02`. |
| Yêu cầu con người duyệt (`require_human_approval`) | `true` | `true` | Luôn bắt buộc theo `D27`, `P0-13`. |
| Đơn vị làm tròn (`rounding_unit_vnd`) | `1` (nguyên VND) | `1` (nguyên VND) | Luôn giữ chính xác đến đồng (`D23`). |

---

## 2. Bảng ca tính tay 40 ca (`RC01–RC40`) trên bộ `GOCSETUP-V1`

Dữ liệu đầu vào lấy từ bộ mẫu tại commit `41ec0d0` (`data/mau/order_lines.csv`, `refund_cases_expected.csv`), tính tay độc lập theo đặc tả mới `D01–D35`. Cột **Chênh lệch với CSV cũ** giúp `Q05.3` và `P06` đối chiếu ngay không bị nhầm chuẩn cũ.

> **Lưu ý dựng dữ liệu cho `P06`:** Mỗi ca chạy trên bản sao dữ liệu độc lập theo [acceptance-and-demo.md](../acceptance-and-demo.md): `RC10` chạy tách biệt với `RC01` (vì `SO001` chỉ có 1 chuột `SP02`); `RC37` dùng biến thể `SO187` có `2` chiếc `SP08`; `AC-11` dùng `SO187` gốc có `1` chiếc `SP08`. Với các đơn Sales cần kiểm thu tiền (`data-model.md` mục 4), bộ ca kiểm thử đảm bảo đã có đủ chứng từ thu tiền hợp lệ (trừ `RC05`, `RC39` là COD chưa thu).

| Mã ca | Đầu vào (Đơn · SP · Giá thực trả · Ngày · Lý do · Kiểm hàng) | Phép tính tay (VND) | `amount_status` | Tiền hoàn (VND) | Hướng xử lý & duyệt | Căn cứ | Chênh lệch với CSV cũ (`41ec0d0`) |
| --- | --- | --- | --- | ---: | --- | --- | --- |
| **RC01** | `SO001` · `SP02` · 450.000 − 50.000 = 400.000 · 1 ngày · hỏng · lỗi NSX | 400.000 − 0 = 400.000 | `known` | 400.000 | Hoàn tiền · Chờ Trưởng ca duyệt (`bank_transfer`) | `CS-2.1`, `CS-8.1`, `D27` | Cũ: `tu_duyet` → Mới: cần người duyệt |
| **RC02** | `SO002` · `SP06` · 4.500.000 · 10 ngày · hỏng · lỗi NSX | Quá hạn hoàn 7 ngày, trong hạn đổi 30 ngày | `not_applicable` | — | Đổi sản phẩm (`exchange`) | `CS-2.2`, `D11a` | Khớp hướng; `amount_status` rõ `not_applicable` |
| **RC03** | `POS001` · `SP04` · 350.000 · 2 ngày · sai SP · giao sai | 350.000 − 0 = 350.000 | `known` | 350.000 | Hoàn tiền · Chờ Trưởng ca duyệt (`cash_counter`) | `CS-2.1`, `CS-6.2`, `CS-8.1` | Cũ: `tu_duyet` → Mới: cần người duyệt |
| **RC04** | `POS002` · `SP03` · 1.200.000 · 5 ngày · hỏng · lỗi NSX | 1.200.000 − 0 = 1.200.000 | `known` | 1.200.000 | Hoàn tiền · Chờ Trưởng ca duyệt (`bank_transfer` / `cash_counter`) | `CS-2.1`, `CS-8.1` | Khớp tiền & cấp duyệt |
| **RC05** | `SO003` · `SP02` · 450.000 · 1 ngày · hỏng · lỗi NSX · **COD chưa thu** | Đã xác minh chưa thu → 0đ, chặn chứng từ | `known` | 0 | Không chi tiền (`unpaid`), xử lý hàng rồi đóng | `CS-6.1`, `D13`, `D33`, `P0-05` | Khớp (nhấn mạnh không lập chứng từ 0đ) |
| **RC06** | `POS003` · `SP08` · 480.000 · 40 ngày · hỏng · lỗi NSX (BH 12T) | Quá hạn đổi 30 ngày, còn bảo hành | `not_applicable` | — | Bảo hành miễn phí (`repair`) | `CS-2.4`, `CS-5.1`, `D11a` | Khớp |
| **RC07** | `SO004` · `SP04` · mua `2` chiếc, đã hoàn `1` chiếc trong lịch sử (`SL khả dụng = 1`) · bước chọn giới hạn SL tối đa `1`, **gửi yêu cầu `SL = 2`** tới máy chủ | SL khả dụng = 2 − 1 = 1 < 2 → máy chủ từ chối (`accepted = False`, `new_tickets = 0`) | `not_applicable` | — | Chặn vượt số lượng (`D31`) | `D31`, `P0-03` | Làm rõ chặn từ chọn SP & máy chủ |
| **RC08** | `POS004` · `SP07` · 900.000 · 6 ngày · key đã kích hoạt | Key đã kích hoạt không nhận trả/đổi | `not_applicable` | — | Từ chối (`CS-3.1`) | `CS-3.1` | Khớp |
| **RC09** | `POS001` · `SP05` · SL 2 × 150.000 = 300.000 · 2 ngày · không như mô tả · còn seal | 2 × 150.000 = 300.000 | `known` | 300.000 | Hoàn tiền · Chờ Trưởng ca duyệt (`cash_counter`) | `CS-2.3`, `CS-8.1` | Khớp |
| **RC10** | `SO001` · `SP02` *(chạy độc lập với `RC01`)* · 400.000 · 1 ngày · **báo hỏng** · **kho chưa thấy lỗi (đã mở hộp)** | Không đổi lý do, không khấu trừ 10% | **`unknown`** | **—** | **Giữ mở `fault_not_reproduced` chờ bổ sung/kiểm lại** | **`CS-2.6`, `D11c`, `P0-10`** | **Khác lớn:** Cũ trừ 10% ra `360.000đ`; mới giữ mở, khấu trừ `0đ` |
| **RC11** | `SO171` · `SP08` · 480.000 · 4 ngày · sai SP · giao sai | 480.000 − 0 = 480.000 | `known` | 480.000 | Hoàn tiền · Chờ Trưởng ca duyệt (`bank_transfer`) | `CS-2.1`, `CS-8.1` | Cũ: `tu_duyet` → Mới: cần người duyệt |
| **RC12** | `SO172` · `SP31` · 590.000 · 5 ngày · sai SP · giao sai | 590.000 − 0 = 590.000 | `known` | 590.000 | Hoàn tiền · Chờ Trưởng ca duyệt (`bank_transfer`) | `CS-2.1`, `CS-8.1` | Khớp |
| **RC13** | `POS101` · `SP23` (in-ear) · 690.000 · 2 ngày · hỏng · lỗi NSX | In-ear bị lỗi NSX vẫn áp CS-2.1 → 690.000 | `known` | 690.000 | Hoàn tiền · Chờ Trưởng ca duyệt | `CS-2.1`, `CS-3.2`, `CS-8.1` | Khớp |
| **RC14** | `POS102` · `SP30` · 120.000 · 2 ngày · hỏng · lỗi NSX | 120.000 − 0 = 120.000 | `known` | 120.000 | Hoàn tiền · Chờ Trưởng ca duyệt (`cash_counter`) | `CS-2.1`, `CS-8.1` | Cũ: `tu_duyet` → Mới: cần người duyệt |
| **RC15** | `SO173` · `SP27` · 690.000 · 7 ngày (đúng ngày cuối) · hỏng · lỗi NSX | Ngày 7 ≤ 7 → đủ hạn, hoàn 690.000 | `known` | 690.000 | Hoàn tiền · Chờ Trưởng ca duyệt (`bank_transfer`) | `CS-1.1`, `CS-2.1`, `CS-8.1` | Khớp |
| **RC16** | `POS103` · `SP19` · 2.790.000 · 3 ngày · hỏng · lỗi NSX | 2.790.000 ≤ 5.000.000 → đủ hạn tiền mặt | `known` | 2.790.000 | Hoàn tiền · Chờ Trưởng ca duyệt (`cash_counter`) | `CS-2.1`, `CS-6.2`, `CS-8.1` | Khớp |
| **RC17** | `SO174` · `SP13` · 22.990.000 · 5 ngày · hỏng · lỗi NSX | 22.990.000 ≥ 5.000.000 | `known` | 22.990.000 | Hoàn tiền · Chờ Quản lý duyệt (`bank_transfer`) | `CS-2.1`, `CS-8.2` | Khớp |
| **RC18** | `SO175` · `SP10` · 13.990.000 · 6 ngày · hỏng · lỗi NSX · **muốn đổi** | Khách chọn đổi 1-1 trong 7 ngày | `not_applicable` | — | Đổi sản phẩm (`exchange`) | `CS-2.1` | Khớp |
| **RC19** | `POS104` · `SP02` · 450.000 · 7 ngày · hỏng · lỗi NSX · **muốn đổi** | Khách chọn đổi 1-1 trong 7 ngày | `not_applicable` | — | Đổi sản phẩm (`exchange`) | `CS-2.1` | Khớp |
| **RC20** | `SO176` · `SP15` · 5.290.000 · 12 ngày · hỏng · lỗi NSX | Ngày 12 ∈ [8, 30] → đổi cùng mẫu | `not_applicable` | — | Đổi sản phẩm (`exchange`) | `CS-2.2`, `D11a` | Khớp |
| **RC21** | `POS105` · `SP18` · 9.990.000 · 10 ngày · hỏng · lỗi NSX | Ngày 10 ∈ [8, 30] → đổi cùng mẫu | `not_applicable` | — | Đổi sản phẩm (`exchange`) | `CS-2.2`, `D11a` | Khớp |
| **RC22** | `SO177` · `SP35` · 1.290.000 · 65 ngày · hỏng · lỗi NSX (còn BH) | Quá 30 ngày, còn bảo hành | `not_applicable` | — | Bảo hành miễn phí (`repair`) | `CS-2.4`, `CS-5.1` | Khớp |
| **RC23** | `SO178` · `SP30` · 120.000 · 95 ngày · hỏng · lỗi NSX (hết BH 3T) | Quá hạn bảo hành | `not_applicable` | — | Sửa có phí / báo giá (`repair_paid`, `D20`) | `CS-2.5`, `D20` | Khớp |
| **RC24** | `POS106` · `SP15` · 5.290.000 · 28 ngày · hỏng · **lỗi người dùng** | Lỗi người dùng không đổi trả | `not_applicable` | — | Từ chối hoàn, đề xuất giữ/sửa có phí (`D20`) | `CS-2.5`, `D20` | Khớp |
| **RC25** | `SO179` · `SP04` · 350.000 · 5 ngày · khai hỏng · **kiểm thấy vào nước** | Lỗi người dùng không đổi trả | `not_applicable` | — | Từ chối hoàn, đề xuất giữ/sửa có phí (`D20`) | `CS-1.2`, `CS-2.5`, `D20` | Khớp |
| **RC26** | `SO180` · `SP08` · 480.000 · 3 ngày · đổi ý · không lỗi còn seal | 480.000 − 0 = 480.000 | `known` | 480.000 | Hoàn tiền · Chờ Trưởng ca duyệt (`bank_transfer`) | `CS-2.3`, `CS-8.1` | Khớp |
| **RC27** | `SO181` · `SP10` · 13.990.000 · 3 ngày · đổi ý · không lỗi đã mở hộp | 13.990.000 − 10% (1.399.000) = 12.591.000 | `known` | 12.591.000 | Hoàn tiền · Chờ Quản lý duyệt (`bank_transfer`) | `CS-2.3`, `CS-8.2` | Khớp |
| **RC28** | `POS107` · `SP28` · 2.590.000 · 0 ngày · đổi ý · đã mở + **thiếu hộp** | 2.590.000 − 10% (259.000) − 2% (51.800) = **2.279.200** | `known` | **2.279.200** | Hoàn tiền · Chờ Trưởng ca duyệt (`cash_counter`) | `CS-2.3`, `CS-4.1`, `CS-4.4`, `D23` | **Khác 200đ:** Cũ làm tròn nghìn thành `2.279.000đ`; mới giữ nguyên `2.279.200đ` |
| **RC29** | `SO182` · `SP08` · 480.000 · 27 ngày · đổi ý · còn seal | Đổi ý quá hạn 7 ngày | `not_applicable` | — | Từ chối (`CS-2.3`) | `CS-2.3` | Khớp |
| **RC30** | `SO183` · `SP21` (in-ear) · 3.490.000 · 6 ngày · đổi ý · đã mở hộp | In-ear không lỗi đã mở hộp | `not_applicable` | — | Từ chối (`CS-3.2`) | `CS-3.2`, `D11b` | Khớp |
| **RC31** | `POS108` · `SP39` (key) · 2.990.000 · 5 ngày · đổi ý · **chưa kích hoạt, còn seal** | 2.990.000 − 0 = 2.990.000 | `known` | 2.990.000 | Hoàn tiền · Chờ Trưởng ca duyệt (`cash_counter`) | `CS-2.3`, `CS-3.1`, `CS-8.1` | Khớp |
| **RC32** | `SO184` · `SP01` · 15.000.000 · 6 ngày · hỏng · lỗi NSX · **thiếu 1 phụ kiện (sạc)** | 15.000.000 − 5% (750.000) = 14.250.000 | `known` | 14.250.000 | Hoàn tiền · Chờ Quản lý duyệt (`bank_transfer`) | `CS-2.1`, `CS-4.2`, `CS-8.2` | Khớp |
| **RC33** | `POS109` · `SP12` · 17.490.000 · 6 ngày · hỏng · lỗi NSX · **giữ balo quà `SP40` (390.000đ)** | 17.490.000 − 390.000 = 17.100.000 | `known` | 17.100.000 | Hoàn tiền · Chờ Quản lý duyệt (`bank_transfer`) | `CS-2.1`, `CS-4.3`, `CS-8.2` | Khớp |
| **RC34** | `POS110` · `SP13` · 22.990.000 · 2 ngày · hỏng · lỗi NSX · **chưa đăng xuất iCloud** | Thiếu điều kiện bắt buộc trước khi quyết toán | **`unknown`** | **—** | Tạm giữ chờ khách bổ sung (`CS-3.3`) | `CS-3.3`, `D27` | Cũ ghi `0đ` → Mới: `unknown` (không hiện `0đ`) |
| **RC35** | `SO185` · `SP15` · 5.290.000 · 5 ngày · hỏng · lỗi NSX · **serial không khớp** | Sai lệch serial → dừng tính, trình Quản lý | **`unknown`** | **—** | Chuyển Quản lý xác minh (`CS-3.4`) | `CS-3.4`, `D19`, `data-model.md` | Cũ ghi `0đ` → Mới: `unknown` (không hiện `0đ`) |
| **RC36** | `SO186` · `SP30` · 120.000 · 5 ngày · hỏng · lỗi NSX · **đã hoàn 3 lần/30 ngày** | 120.000 − 0 = 120.000 (cảnh báo tần suất) | `known` | 120.000 | Hoàn tiền · Chờ Quản lý duyệt (`bank_transfer`) | `CS-2.1`, `CS-7.1`, `CS-8.2` | Khớp |
| **RC37** | **Biến thể `SO187`** mua **`2` chiếc `SP08`** (`480.000đ/chiếc`, tổng thực trả `960.000đ`, `41ec0d0` gốc chỉ có `1` chiếc) · Ticket #1 đang giữ `1` chiếc `SP08` · 1 ngày · hỏng · lỗi NSX | Tại bước chọn SP, chiếc đã giữ không cho chọn (SL còn lại `= 1`); chọn `1` chiếc còn lại tạo Ticket #2, xét hoàn `480.000` (cảnh báo đơn có hồ sơ mở) | `known` | 480.000 | Hoàn tiền · Chờ Trưởng ca duyệt (`bank_transfer`) | `CS-2.1`, `D31`, `CS-8.1` | Dùng biến thể `SO187` 2 chiếc theo review Hậu; xem ca khóa hết SL ở `AC-11` |
| **RC38** | `POS111` · `SP20` · 6.290.000 · 5 ngày · hỏng · lỗi NSX · tại quầy | 6.290.000 > hạn mức tiền mặt 5.000.000 → chuyển khoản | `known` | 6.290.000 | Hoàn tiền · Chờ Quản lý duyệt (`bank_transfer`) | `CS-2.1`, `CS-6.2`, `CS-8.2` | Khớp |
| **RC39** | `SO188` · `SP02` · 450.000 · 0 ngày · đổi ý · còn seal · **COD chưa thu** | Đã xác minh chưa thu → 0đ, chặn chứng từ | `known` | 0 | Không chi tiền (`unpaid`), xử lý hàng rồi đóng | `CS-6.1`, `D13`, `D33`, `P0-05` | Khớp (nhấn mạnh không lập chứng từ 0đ) |
| **RC40** | `SO189` · `SP38` (đồng hồ) · 990.000 · 4 ngày · hỏng · lỗi NSX | Thiết bị đeo bị lỗi NSX vẫn áp CS-2.1 → 990.000 | `known` | 990.000 | Hoàn tiền · Chờ Trưởng ca duyệt (`bank_transfer`) | `CS-2.1`, `CS-3.2`, `CS-8.1` | Khớp |

**RC35 trên Ticket.** Kho phát hiện ở bước nhận hàng trả và chuyển Quản lý xác minh. Ticket giữ ở **Chờ nhận hàng trả**, hàng chưa nhập kho và chưa có đề xuất nên không hiện số tiền. Sê-ri khác thì Quản lý chỉ được từ chối nhận, trả hàng lại cho khách và hủy Ticket. Tem không đọc được thì Quản lý được xác nhận đúng chiếc, sau đó kiểm hàng và tính tiền như thường.

---

## 3. Bảng 10 ca đối chứng trên bộ chính sách thứ 2 (`TECHMART-V1`)

Dùng cho **`Q03`** (`test_eligibility_policies.py`) và **`P06`** để chứng minh cùng đầu vào nhưng đổi bộ chính sách cho ra kết quả khác nhau đúng theo tham số cấu hình:

| Mã đối chứng | Ca gốc / đầu vào | Kết quả trên `GOCSETUP-V1` | Kết quả tính tay trên `TECHMART-V1` | Lý do khác biệt |
| --- | --- | --- | --- | --- |
| **TM-01** | `RC02` (`SP06`, 4.500.000đ, lỗi NSX ngày **10**) | `exchange` (hạn hoàn 7 ngày) | **`refund` · `4.500.000đ`** (Chờ Quản lý duyệt, `TM-2.1`, `TM-8.1`) | `TECHMART-V1` có hạn hoàn **15 ngày**. |
| **TM-02** | `RC20` (`SP15`, 5.290.000đ, lỗi NSX ngày **12**) | `exchange` (hạn hoàn 7 ngày) | **`refund` · `5.290.000đ`** (Chờ Quản lý duyệt, `TM-2.1`) | Ngày 12 ≤ 15 ngày. |
| **TM-03** | `RC06` (`SP08`, 480.000đ, lỗi NSX ngày **40**) | `repair` (hạn đổi 30 ngày) | **`exchange`** (`TM-2.2`) | `TECHMART-V1` có hạn đổi **45 ngày**. |
| **TM-04** | `RC27` (`SP10`, 13.990.000đ, đổi ý đã mở hộp ngày 3) | `12.591.000đ` (−10%) | **`11.891.500đ`** (13.990.000 − 15% = 2.098.500, `TM-2.3`) | Khấu hao mở hộp tăng từ 10% lên **15%**. |
| **TM-05** | `RC28` (`SP28`, 2.590.000đ, đổi ý đã mở + thiếu hộp) | `2.279.200đ` (−10% − 2%) · Trưởng ca · tiền mặt | **`2.072.000đ`** (−15% = 388.500, −5% = 129.500) · **Quản lý** · **`bank_transfer`** (`TM-2.3`, `TM-4.1`, `TM-6.2`, `TM-8.1`) | Tổng trừ 20% (`518.000đ`); `2.072.000đ > 2.000.000đ` nên đổi cấp duyệt và vượt hạn mức tiền mặt. |
| **TM-06** | `RC32` (`SP01`, 15.000.000đ, lỗi NSX, thiếu 1 sạc) | `14.250.000đ` (−5%) | **`13.800.000đ`** (15.000.000 − 8% = 1.200.000, `TM-4.2`) | Phí thiếu phụ kiện tăng từ 5% lên **8%**. |
| **TM-07** | `RC16` (`SP19`, 2.790.000đ, lỗi NSX tại quầy) | `2.790.000đ` · Trưởng ca · `cash_counter` | **`2.790.000đ` · Quản lý · `bank_transfer`** (`TM-6.2`, `TM-8.1`) | Vượt ngưỡng `2.000.000đ` của `TECHMART-V1`. |
| **TM-08** | `P0-07` (A 600k, B 400k, giảm 100k, ngưỡng 1tr, trả riêng B) | Hoàn lẻ B = **`300.000đ`** (`recover_difference`) | **Chặn trả lẻ, yêu cầu trả cả nhóm A + B (`900.000đ`)** (`return_full_group`, `TM-4.5`) | Đổi chế độ xử lý voucher `D21a`. |
| **TM-09** | Đơn POS/Sales có khách đã hoàn **2 lần** trong 30 ngày, trả `400.000đ` | Không vượt ngưỡng cảnh báo 3 lần → Trưởng ca duyệt | **Gắn cảnh báo tần suất (`TM-7.1`) → Quản lý duyệt** | Ngưỡng tần suất giảm từ 3 xuống **2 lần / 30 ngày**. |
| **TM-10** | Đơn mua ngày 1 lúc áp `TECHMART-V1` (15 ngày), ngày 5 shop đổi sang `GOCSETUP-V1` (7 ngày), ngày 10 khách trả lỗi `400.000đ` | Nếu áp sai bản mới → từ chối/đổi | **Áp bản lúc mua (`TECHMART-V1`, 15 ngày) → Hoàn `400.000đ`** (`P0-14`, `D02`) | Chứng minh chọn đúng phiên bản chính sách tại thời điểm mua. |

---

## 4. Bảng ca tính tay bổ sung cho nghiệm thu `P0-05` đến `P0-09` và `P0-14`

Các ca dưới đây bổ sung cho những kịch bản mà 40 ca `RC` chưa phủ (đồng lẻ, thiếu căn cứ thu, voucher nhóm, bồi thường tách riêng), khớp trực tiếp với [tests/test_refund_acceptance.py](../../tests/test_refund_acceptance.py):

| Mã ca | Đầu vào | Phép tính tay & kỳ vọng | `amount_status` | Tiền hoàn (VND) | Căn cứ |
| --- | --- | --- | --- | ---: | --- |
| **AC-01** (`P0-05a`) | Dòng `400.000đ`, `collected = None` (chưa rõ đã thu tiền chưa) | Chặn tính tự động, báo `unknown_payment`, `payout_count = 0` | `unknown` | — | `D13`, `P0-05` |
| **AC-02** (`P0-05b`) | `collected = 400.000đ`, `line_paid = None` (chưa phân bổ giá dòng) | Chặn tính tự động, báo `unknown_allocation`, `payout_count = 0` | `unknown` | — | `D13`, `P0-05` |
| **AC-03** (`P0-05c`) | `collected = 399.999đ`, đề xuất `400.000đ` (vượt tiền đã thu 1đ) | Dừng báo `exceeds_collected` (vượt `1đ`), không tự cắt trần im lặng | `unknown` | — | `D30`, `P0-05` |
| **AC-04** (`P0-06`) | 1 dòng mua SL 2, tổng thực thu `1.752.507đ`, `remainder_unit = 1`. Trả lần 1 chiếc #1 rồi chiếc #2 (và ngược lại) | Phân bổ cố định theo đơn vị gốc: chiếc #1 = `876.254đ`, chiếc #2 = `876.253đ`. Tổng = `1.752.507đ` ở cả hai thứ tự trả | `known` | `876.254` / `876.253` | `D23`, `P0-06` |
| **AC-05** (`P0-07a`) | A `600.000đ`, B `400.000đ`, voucher −`100.000đ` (ngưỡng 1tr, `recover_difference`), phân bổ A `540.000đ` / B `360.000đ`, thực thu `900.000đ`. Trả B trước, rồi trả A (phí 0) | Trả B: `360.000 − 60.000 (ưu đãi mất trên A) = 300.000đ`. Trả tiếp A: `900.000 − 300.000 = 600.000đ`. Tổng = `900.000đ` | `known` | `300.000` rồi `600.000` | `D21a`, `P0-07` |
| **AC-06** (`P0-07b`) | Giống `AC-05`, nhưng khi trả tiếp A bị khấu hao `50.000đ` | Lần 1 (B): `300.000đ`. Lần 2 (A): `600.000 − 50.000 = 550.000đ`. Tổng 2 lần = `850.000đ` | `known` | `300.000` rồi `550.000` | `D21a`, `P0-07` |
| **AC-07** (`P0-08`) | A `950.000đ`, B `50.000đ`, voucher −`100.000đ`, món ngoài nhóm C `200.000đ`, thực thu `1.100.000đ`. Chỉ trả B, rồi trả thêm A | Trả riêng B: `50.000 < 100.000` → chưa đủ nhóm nên **chưa phát sinh giao dịch chi** (`payout_count = 0`, `missing_items = [A]`, không phải hoàn `0đ`). Khi trả đủ A + B → hoàn `900.000đ`, C ngoài nhóm vẫn giữ nguyên | `not_applicable` → `known` | — (chưa phát sinh giao dịch chi) → `900.000` | `D21a`, `P0-08` |
| **AC-08** (`P0-09a`) | A `1.000.000đ`, B `200.000đ`, voucher −`100.000đ` (ngưỡng 1tr), phân bổ A `900.000đ` / B `200.000đ`, thực thu `1.100.000đ`. Trả B | A giữ lại đạt đúng ngưỡng `1.000.000đ` (inclusive) → giữ ưu đãi `100.000đ` trên A, hoàn B `200.000đ` | `known` | `200.000` | `D21a`, `P0-09` |
| **AC-09** (`P0-09b`) | A `900.000đ`, B `200.000đ`, C `200.000đ`, voucher −`100.000đ` (ngưỡng 1tr), thực thu `1.200.000đ`. B và C trả đồng thời | Trả 1 món giữ được ngưỡng (`900k + 200k ≥ 1tr`) → món 1 hoàn `200.000đ`; món 2 mất ngưỡng → tính lại và xin xác nhận lại (`D26`), hoàn `100.000đ` (tổng `300.000đ`) | `known` | `200.000` rồi `100.000` | `D21a`, `D26`, `P0-09` |
| **AC-10** (`P0-14`) | Hoàn chuột `400.000đ` kèm bồi thường thêm `extra_refund = 20.000đ` | Tiền hoàn hàng = `400.000đ`, bồi thường riêng = `20.000đ`, tổng khách nhận = `420.000đ`; dashboard tách 2 chỉ số riêng | `known` | `400.000` (+ `20.000` bồi thường) | `D24`, `D35`, `P0-14` |
| **AC-11** (`P0-03 / D31`) | **Giữ nguyên `SO187` gốc** (`1` chiếc `SP08`, `480.000đ`); Ticket #1 đã giữ chiếc `SP08` duy nhất (`SL khả dụng = 1 − 1 = 0`) | Bảng chọn SP hiển thị `SP08` đang được xử lý và **khóa ô chọn**. Nếu yêu cầu trùng vẫn gửi tới máy chủ, máy chủ từ chối (`accepted = False`, `new_tickets = 0`), không tạo thêm Ticket | `not_applicable` | — | `D31`, `P0-03` |

---

## 5. Điểm bàn giao cho tuần 1

1. **Hậu (`H03 · ITCP-90` / `ITCP-176`):** Dùng trực tiếp bộ `GOCSETUP-V1` trong [sample-policies.json](sample-policies.json) để nạp chính sách mẫu vào `gocsetup_demo` cùng đơn demo laptop + chuột (`450.000đ − 50.000đ = 400.000đ`).
2. **Phong (`P06 · ITCP-160`):** Dùng 40 ca ở mục 2, 10 ca đối chứng `TECHMART-V1` ở mục 3 và 11 ca `AC-01..AC-11` ở mục 4 làm đáp án chuẩn độc lập cho `P0-05`, `P0-06` và đối chiếu 2 bộ chính sách.

