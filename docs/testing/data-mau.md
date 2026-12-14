# Dữ liệu mô phỏng cho kiểm thử và demo

Nhóm dùng dữ liệu mô phỏng do script sinh để kiểm thử và demo. Đơn hàng, khách hàng, sản phẩm và lịch sử hoàn trong repo đều là dữ liệu mẫu. Một số kịch bản giả định được nhóm viết trước để giữ nguyên kết quả mong đợi giữa các lần sinh dữ liệu.

Cửa hàng được mô phỏng bán đồ công nghệ, gồm laptop, điện thoại, máy tính bảng, màn hình, tai nghe, chuột, bàn phím, phụ kiện sạc, linh kiện máy tính và key phần mềm. Cửa hàng bán cả online lẫn tại quầy trong 120 ngày, tính đến ngày 15/12/2026.

## 1. Các script

Thư mục `tools/` có ba file chính.

`refund_rules.py` là bộ quy tắc tham chiếu để sinh dữ liệu mẫu. Hàm `quyet_dinh()` tính kết quả và số tiền dự kiến. Hàm `phan_loai()` sinh nhãn theo kịch bản. Phương thức hoàn trong CSV là lựa chọn mặc định của từng ca. Các ca chọn phương thức khác, OTP, quyền và xác nhận chứng từ được kiểm theo [chiến lược kiểm thử](test-strategy.md).

`gen_data.py` sinh tám file CSV vào thư mục `data/mau/`. Script chỉ dùng thư viện có sẵn của Python, không cần cài thêm gói nào. Cách chạy:

```bash
uv run python tools/gen_data.py
```

`import_odoo.py` nạp các file CSV vào Odoo 19. Trên Windows có sẵn file `import_odoo.bat` để chạy cho tiện. Cách dùng ở mục 4.

**Kiến thức nên biết.** Script dùng `random.Random(2026)`, tức là bộ sinh số ngẫu nhiên với hạt giống (seed) cố định bằng 2026. Cùng một seed thì luôn cho ra cùng một dãy số, nên ai chạy script cũng nhận được đúng những file giống nhau. Nhờ vậy cả nhóm kiểm thử trên cùng một bộ dữ liệu. Ngoài ra, cột kết quả mong đợi không gõ tay mà được tính bằng `refund_rules.py`. Khi nhóm đổi chính sách, chỉ cần sửa một chỗ rồi chạy lại script là kết quả mong đợi tự cập nhật.

## 2. Nội dung các file CSV

**products.csv** có 40 sản phẩm. Mỗi sản phẩm có tên, danh mục, hãng, giá niêm yết, thời hạn bảo hành, loại đặc thù (bình thường, key phần mềm, tai nghe nhét tai, hoặc thiết bị có tài khoản), có số serial hay không, phụ kiện đi kèm và số lượng tồn kho. Hai sản phẩm SP06 và SP14 được để tồn kho bằng 0 để kiểm thử trường hợp hết hàng khi khách muốn đổi.

**customers.csv** có 80 khách hàng với tên, số điện thoại, email và quận. Email đều dùng tên miền `example.com` để không trùng với địa chỉ có thật.

**orders.csv** có 300 đơn hàng, gồm 189 đơn online và 111 đơn tại quầy. Khách thanh toán bằng chuyển khoản, tiền mặt, thẻ, hoặc thanh toán khi nhận hàng (COD). Khoảng 15% đơn có dùng mã giảm giá.

**order_lines.csv** có 464 dòng hàng. Mỗi dòng ghi số lượng, đơn giá, số tiền được giảm và thành tiền. Số tiền giảm đã được chia sẵn cho từng sản phẩm. Dòng hàng có số serial nếu sản phẩm có serial. Đơn nào có laptop thì có thêm một dòng quà tặng là balo.

**refund_history.csv** có 21 lần hoàn tiền trước đây. Khách KH07 được sắp xếp có 3 lần hoàn trong 30 ngày gần nhất, để kiểm thử giới hạn số lần hoàn tiền.

**refund_cases_expected.csv** có 40 ca hoàn tiền. Mỗi ca ghi kết quả mong đợi, số tiền hoàn, hình thức chi, các mã quy định áp dụng và các điều kiện tự duyệt chưa đạt. File này dùng để kiểm thử phần tính tiền và duyệt.

**tickets_phan_loai.csv** có 80 phiếu yêu cầu, mỗi phiếu là một đoạn khách viết kèm nhóm đúng: `consult` (21), `refund` (16), `exchange` (15), `escalate` (15) và `repair` (13) — mỗi nhóm đều có ít nhất 10 phiếu. Trong đó có cả phiếu chứa câu lệnh lạ nhằm thử xem agent có bị đánh lừa không. File này dùng để đo độ chính xác của bước phân loại.

**policy.csv** có 25 quy định, mỗi quy định có mã, nhóm và nội dung. File này dùng để nạp chính sách vào Odoo cho agent tra cứu.

Một phần dữ liệu được nhóm viết tay từ trước và giữ nguyên: 8 đơn SO001 đến SO004 và POS001 đến POS004, 10 ca RC01 đến RC10, và 30 phiếu TK01 đến TK30. Phần còn lại do script sinh.

## 3. Các ca kiểm thử đáng chú ý

Ca **RC01** là ca chính để demo. Khách mua chuột giá 450.000đ, được giảm 50.000đ, sau một ngày thì chuột bị lỗi. Hệ thống tự duyệt hoàn 400.000đ. Các ca RC03, RC11 và RC14 cũng được tự duyệt.

Các ca chờ **trưởng ca** duyệt là RC04, RC09, RC10, RC12, RC13, RC15, RC16, RC26, RC28, RC31, RC37 và RC40. Mỗi ca thiếu ít nhất một điều kiện tự duyệt, ví dụ số tiền từ 500.000đ trở lên hoặc khách trả vì đổi ý.

Các ca chờ **quản lý** duyệt là RC17, RC27, RC32, RC33, RC35, RC36 và RC38. Các ca này có số tiền từ 5 triệu trở lên, khách đã hoàn quá 3 lần, hoặc serial không khớp.

Các ca được **đổi sản phẩm** là RC02 và RC18 đến RC21. Các ca chuyển **sửa chữa** là RC06 và RC22 (bảo hành miễn phí), RC23 đến RC25 (sửa có phí).

Các ca bị **từ chối** là RC08 (key đã kích hoạt), RC29 (đổi ý khi đã quá 7 ngày) và RC30 (tai nghe nhét tai đã mở hộp).

Một số ca khác: RC05 và RC39 là đơn COD chưa thanh toán nên không hoàn tiền, RC07 là khách xin trả nhiều hơn số lượng còn được trả, RC34 là khách chưa đăng xuất iCloud.

Các ca có khấu trừ để kiểm tra phép tính: RC10 trừ 10% phí khấu hao, RC27 là laptop 13.990.000đ còn 12.591.000đ sau khấu hao, RC28 bị trừ 10% khấu hao và 2% thiếu hộp, RC32 bị trừ 5% vì thiếu sạc, RC33 bị trừ 390.000đ vì không trả balo tặng kèm.

### Bảng đối chiếu tính tay 40 ca hoàn tiền (RC01–RC40)

Bảng dưới tổng hợp phép tính tay theo [Chính sách đổi trả](../business/chinh-sach-doi-tra.md) (làm tròn xuống hàng nghìn đồng theo CS-4.4) để đối chiếu với cột kết quả mong đợi trong `data/mau/refund_cases_expected.csv`. Kết quả rà soát: **40/40 ca khớp 100%** giữa tính tay, `tools/refund_rules.py` và file CSV kỳ vọng.

| Mã ca | Đơn / SP | Giá thực trả × SL | Điều kiện chính | Phép tính tay | Tiền hoàn | Kết quả & kênh chi | Quy định / Trượt |
|---|---|---|---|---|---:|---|---|
| RC01 | SO001 / SP02 | 400.000 × 1 | 1 ngày, online CK, lỗi NSX (450k − 50k) | `400.000 × 1 = 400.000đ` (< 500k) | 400.000đ | `tu_duyet` / `chuyen_khoan` | CS-2.1; CS-8.1 |
| RC02 | SO002 / SP06 | 4.500.000 × 1 | 10 ngày (ngày 8–30), lỗi NSX | Hết hạn trả 7 ngày, trong hạn đổi 30 ngày | 0đ | `exchange` | CS-2.2 |
| RC03 | POS001 / SP04 | 350.000 × 1 | 2 ngày, tại quầy tiền mặt, giao sai | `350.000 × 1 = 350.000đ` (< 500k) | 350.000đ | `tu_duyet` / `tien_mat` | CS-2.1; CS-8.1 |
| RC04 | POS002 / SP03 | 1.200.000 × 1 | 5 ngày, tại quầy CK, lỗi NSX | `1.200.000 × 1 = 1.200.000đ` (≥ 500k) | 1.200.000đ | `cho_truong_ca` / `chuyen_khoan` | CS-2.1; CS-8.2 (trượt A1) |
| RC05 | SO003 / SP02 | 450.000 × 1 | 1 ngày, COD chưa thu tiền, lỗi NSX | Đơn chưa thu tiền → hoàn 0đ | 0đ | `hoan_0d` | CS-6.1 |
| RC06 | POS003 / SP08 | 480.000 × 1 | 40 ngày (> 30 ngày), còn BH 12 tháng | Ngoài hạn đổi, còn bảo hành | 0đ | `repair` | CS-2.4; CS-5.1 |
| RC07 | SO004 / SP04 | 350.000 × 2 | 2 ngày, đã hoàn 1/2 cái, xin trả 2 | SL yêu cầu 2 > SL còn lại 1 | 0đ | `chan_sl` | BR3 |
| RC08 | POS004 / SP07 | 900.000 × 1 | 6 ngày, key đã kích hoạt | Key đã kích hoạt → không trả/đổi | 0đ | `tu_choi` | CS-3.1 |
| RC09 | POS001 / SP05 | 150.000 × 2 | 2 ngày, quầy tiền mặt, `khong_nhu_mo_ta`, còn seal | `150.000 × 2 = 300.000đ` (lý do khác A2) | 300.000đ | `cho_truong_ca` / `tien_mat` | CS-2.3; CS-8.2 (trượt A2) |
| RC10 | SO001 / SP02 | 400.000 × 1 | 1 ngày, khai hỏng nhưng kiểm không lỗi, đã mở | `400.000 − 10% (40.000) = 360.000đ` | 360.000đ | `cho_truong_ca` / `chuyen_khoan` | CS-2.3; CS-8.2 (trượt A4; A7) |
| RC11 | SO171 / SP08 | 480.000 × 1 | 4 ngày, online CK, giao sai | `480.000 × 1 = 480.000đ` (< 500k) | 480.000đ | `tu_duyet` / `chuyen_khoan` | CS-2.1; CS-8.1 |
| RC12 | SO172 / SP31 | 590.000 × 1 | 5 ngày, online CK, giao sai | `590.000 × 1 = 590.000đ` (≥ 500k) | 590.000đ | `cho_truong_ca` / `chuyen_khoan` | CS-2.1; CS-8.2 (trượt A1) |
| RC13 | POS101 / SP23 | 690.000 × 1 | 2 ngày, quầy CK, tai nghe in-ear lỗi NSX | `690.000 × 1 = 690.000đ` (≥ 500k) | 690.000đ | `cho_truong_ca` / `chuyen_khoan` | CS-2.1; CS-8.2 (trượt A1) |
| RC14 | POS102 / SP30 | 120.000 × 1 | 2 ngày, quầy tiền mặt, lỗi NSX | `120.000 × 1 = 120.000đ` (< 500k) | 120.000đ | `tu_duyet` / `tien_mat` | CS-2.1; CS-8.1 |
| RC15 | SO173 / SP27 | 690.000 × 1 | 7 ngày, online CK, lỗi NSX | `690.000 × 1 = 690.000đ` (≥ 500k) | 690.000đ | `cho_truong_ca` / `chuyen_khoan` | CS-2.1; CS-8.2 (trượt A1) |
| RC16 | POS103 / SP19 | 2.790.000 × 1 | 3 ngày, quầy tiền mặt, lỗi NSX | `2.790.000 × 1 = 2.790.000đ` (≥ 500k, < 5tr) | 2.790.000đ | `cho_truong_ca` / `tien_mat` | CS-2.1; CS-8.2 (trượt A1) |
| RC17 | SO174 / SP13 | 22.990.000 × 1 | 5 ngày, online CK, lỗi NSX | `22.990.000 × 1 = 22.990.000đ` (≥ 5tr) | 22.990.000đ | `cho_quan_ly` / `chuyen_khoan` | CS-2.1; CS-8.3 (trượt A1) |
| RC18 | SO175 / SP10 | 13.990.000 × 1 | 6 ngày, lỗi NSX, khách chọn đổi (`doi`) | Trong 7 ngày, khách chọn đổi 1-1 | 0đ | `exchange` | CS-2.1 |
| RC19 | POS104 / SP02 | 450.000 × 1 | 7 ngày, lỗi NSX, khách chọn đổi (`doi`) | Trong 7 ngày, khách chọn đổi 1-1 | 0đ | `exchange` | CS-2.1 |
| RC20 | SO176 / SP15 | 5.290.000 × 1 | 12 ngày (ngày 8–30), lỗi NSX | Hết hạn trả 7 ngày, trong hạn đổi 30 ngày | 0đ | `exchange` | CS-2.2 |
| RC21 | POS105 / SP18 | 9.990.000 × 1 | 10 ngày (ngày 8–30), lỗi NSX | Hết hạn trả 7 ngày, trong hạn đổi 30 ngày | 0đ | `exchange` | CS-2.2 |
| RC22 | SO177 / SP35 | 1.290.000 × 1 | 65 ngày (> 30 ngày), còn BH 24 tháng | Ngoài hạn đổi, còn bảo hành | 0đ | `repair` | CS-2.4; CS-5.1 |
| RC23 | SO178 / SP30 | 120.000 × 1 | 95 ngày (> BH 3 tháng = 90 ngày), lỗi NSX | Hết hạn bảo hành → sửa có phí | 0đ | `repair_co_phi` | CS-2.5 |
| RC24 | POS106 / SP15 | 5.290.000 × 1 | 28 ngày, lỗi người dùng | Lỗi người dùng → sửa có phí | 0đ | `repair_co_phi` | CS-2.5 |
| RC25 | SO179 / SP04 | 350.000 × 1 | 5 ngày, khai hỏng nhưng kiểm lỗi người dùng | Lỗi người dùng → sửa có phí | 0đ | `repair_co_phi` | CS-2.5 |
| RC26 | SO180 / SP08 | 480.000 × 1 | 3 ngày, online COD đã thu, đổi ý, còn seal | `480.000 × 1 = 480.000đ` (đổi ý → trượt A2) | 480.000đ | `cho_truong_ca` / `chuyen_khoan` | CS-2.3; CS-8.2 (trượt A2) |
| RC27 | SO181 / SP10 | 13.990.000 × 1 | 3 ngày, đổi ý, đã mở hộp | `13.990.000 − 10% (1.399.000) = 12.591.000đ` | 12.591.000đ | `cho_quan_ly` / `chuyen_khoan` | CS-2.3; CS-8.3 (trượt A1; A2; A7) |
| RC28 | POS107 / SP28 | 2.590.000 × 1 | 0 ngày, quầy tiền mặt, đổi ý, đã mở, thiếu hộp | `2.590.000 − 10% (259.000) − 2% (51.800) = 2.279.200đ` → làm tròn `2.279.000đ` | 2.279.000đ | `cho_truong_ca` / `tien_mat` | CS-2.3; CS-4.1; CS-8.2 (trượt A1; A2; A7) |
| RC29 | SO182 / SP08 | 480.000 × 1 | 27 ngày (> 7 ngày), đổi ý, còn seal | Quá hạn 7 ngày trả hàng không lỗi | 0đ | `tu_choi` | CS-2.3 |
| RC30 | SO183 / SP21 | 3.490.000 × 1 | 6 ngày, tai nghe in-ear, đổi ý, đã mở | Tai nghe in-ear không lỗi đã mở → từ chối | 0đ | `tu_choi` | CS-3.2 |
| RC31 | POS108 / SP39 | 2.990.000 × 1 | 5 ngày, quầy tiền mặt, key chưa kích hoạt, còn seal | `2.990.000 × 1 = 2.990.000đ` | 2.990.000đ | `cho_truong_ca` / `tien_mat` | CS-2.3; CS-8.2 (trượt A1; A2) |
| RC32 | SO184 / SP01 | 15.000.000 × 1 | 6 ngày, lỗi NSX, thiếu 1 phụ kiện (sạc) | `15.000.000 − 5% (750.000) = 14.250.000đ` | 14.250.000đ | `cho_quan_ly` / `chuyen_khoan` | CS-2.1; CS-4.2; CS-8.3 (trượt A1; A7) |
| RC33 | POS109 / SP12 | 17.490.000 × 1 | 6 ngày, quầy tiền mặt, lỗi NSX, thiếu quà balo SP40 | `17.490.000 − 390.000 = 17.100.000đ` (> 5tr → CK) | 17.100.000đ | `cho_quan_ly` / `chuyen_khoan` | CS-2.1; CS-4.3; CS-8.3 (trượt A1; A7) |
| RC34 | POS110 / SP13 | 22.990.000 × 1 | 2 ngày, lỗi NSX, chưa đăng xuất iCloud | Chưa đăng xuất tài khoản → chờ bổ sung | 0đ | `cho_bo_sung` | CS-3.3 |
| RC35 | SO185 / SP15 | 5.290.000 × 1 | 5 ngày, lỗi NSX, serial không khớp | Serial không khớp đơn gốc → chuyển quản lý | 0đ | `cho_quan_ly` | CS-3.4 |
| RC36 | SO186 / SP30 | 120.000 × 1 | 5 ngày, lỗi NSX, KH07 đã hoàn 3 lần/30 ngày | `120.000 × 1 = 120.000đ` (vượt 3 lần/30 ngày) | 120.000đ | `cho_quan_ly` / `chuyen_khoan` | CS-2.1; CS-8.3 (trượt A6) |
| RC37 | SO187 / SP08 | 480.000 × 1 | 1 ngày, lỗi NSX, đơn có hồ sơ mở khác | `480.000 × 1 = 480.000đ` (đang có hồ sơ mở) | 480.000đ | `cho_truong_ca` / `chuyen_khoan` | CS-2.1; CS-8.2 (trượt A5) |
| RC38 | POS111 / SP20 | 6.290.000 × 1 | 5 ngày, quầy tiền mặt, lỗi NSX | `6.290.000 × 1 = 6.290.000đ` (> hạn mức 5tr → CK) | 6.290.000đ | `cho_quan_ly` / `chuyen_khoan` | CS-2.1; CS-8.3 (trượt A1) |
| RC39 | SO188 / SP02 | 450.000 × 1 | 0 ngày, đổi ý còn seal, COD chưa thu | Đơn chưa thu tiền → hoàn 0đ | 0đ | `hoan_0d` | CS-6.1 |
| RC40 | SO189 / SP38 | 990.000 × 1 | 4 ngày, đồng hồ (`in_ear`), lỗi NSX | `990.000 × 1 = 990.000đ` (hàng lỗi vẫn xét hoàn) | 990.000đ | `cho_truong_ca` / `chuyen_khoan` | CS-2.1; CS-8.2 (trượt A1) |

## 4. Nạp dữ liệu vào Odoo 19

**Chuẩn bị.** Cài Odoo 19 Community, tạo một database mới và chọn quốc gia là Vietnam để Odoo dùng hệ thống tài khoản Việt Nam và tiền VND. Sau đó cài bốn ứng dụng Sales, Inventory, Point of Sale và Invoicing.

**Chạy trên Windows.** Mở cmd tại thư mục repo và chạy lệnh dưới đây. Thay `refund_demo` bằng tên database của bạn, và thay đường dẫn bằng thư mục chứa `odoo-bin` và `venv` của Odoo 19.

```bat
tools\import_odoo.bat refund_demo "D:\odoo19"
```

**Chạy trên Linux hoặc macOS.**

```bash
REFUND_DATA=data/mau python odoo-bin shell -d refund_demo < tools/import_odoo.py
```

Script lần lượt tạo danh mục và sản phẩm kèm tồn kho ban đầu, tạo khách hàng, tạo đơn online (xác nhận đơn, giao hàng, xuất hóa đơn, ghi nhận thanh toán), tạo đơn tại quầy trong một phiên bán hàng tên "Quầy Refund Demo", tạo các lần hoàn tiền trong lịch sử, rồi đóng phiên bán hàng. Trên máy thử của nhóm, toàn bộ quá trình mất khoảng 2 phút. Chạy lại script nhiều lần cũng không bị tạo trùng, vì bản ghi nào đã có thì script bỏ qua.

**Về ngày tháng.** Odoo không cho xuất hóa đơn vào một ngày trong tương lai. Vì vậy, mặc định script dời toàn bộ ngày tháng sao cho ngày 15/12/2026 trùng với ngày bạn chạy script. Số ngày giữa các mốc vẫn giữ nguyên, nên kết quả các ca kiểm thử không đổi. Nếu muốn giữ đúng ngày gốc, đặt biến `REFUND_SHIFT=0` trước khi chạy.

**Cách tìm lại dữ liệu trong Odoo.** Đơn online có số đơn là SO001, SO002 và tiếp tục như vậy. Đơn tại quầy có số đơn là POS001, POS002 và tiếp tục như vậy. Khách hàng có mã tham chiếu KH01, KH02 và tiếp tục như vậy. Sản phẩm có mã nội bộ SP01, SP02 và tiếp tục như vậy.

**Một số điểm khác với thực tế.** Giá trên mỗi dòng hàng là giá khách thực trả, tức đã trừ giảm giá. Giá niêm yết, số tiền giảm và số serial được ghi trong phần mô tả của dòng hàng. Script không tính thuế. Số tồn kho sau khi nạp bằng tồn kho trong file cộng với hàng của các đơn COD chưa giao và hàng khách đã trả lại tại quầy. Ví dụ SP02 có tồn kho 29 trong file, cộng 2 chiếc chưa giao và 1 chiếc khách trả, nên Odoo hiển thị 32.

**Những gì chưa làm.** Script chưa bật theo dõi số serial trong kho, và chưa tạo phiếu nhập kho cho các lần trả hàng online trong lịch sử.

Theo bàn giao, script được thử với bộ dữ liệu mô phỏng trên Odoo 19 Community và PostgreSQL 16. Kết quả ghi ở [POC1 và POC5](../research/feasibility-poc.md). Repo hiện ghi số liệu tổng hợp, chưa đính kèm log lần chạy.

## 5. Kiểm tra kết quả

File `tests/test_refund_rules_ref.py` kiểm tra rằng các kết quả mong đợi khớp với chính sách và script sinh dữ liệu luôn cho ra cùng một kết quả. Cách chạy:

```bash
uv run pytest tests/test_refund_rules_ref.py -q
```

Khi module Odoo có code thật, nhóm viết thêm test đọc `refund_cases_expected.csv` và so sánh kết quả, số tiền, hình thức chi với kết quả của module. Với bước phân loại, nhóm cho agent chạy qua 80 phiếu mẫu rồi xuất bảng đúng sai và tỉ lệ chính xác.

## 6. Ảnh hóa đơn cho OCR

Phần này chưa có. Nhóm cần chuẩn bị 10 ảnh hóa đơn: 6 ảnh in từ Odoo cho các đơn viết tay ở trên (gồm cả hóa đơn POS và hóa đơn PDF), 2 ảnh chụp nghiêng hoặc mờ để thử độ bền của OCR, và 2 ảnh hóa đơn không có trong hệ thống. Các ảnh lưu trong `data/mau/hoa-don/` và đặt tên theo mã đơn.
