# Dữ liệu mô phỏng cho kiểm thử và demo

> Tài liệu này theo bản D3. Quy tắc tự duyệt trong bản đó không còn áp dụng, mọi khoản hoàn đều do người có quyền duyệt. Bản đang dùng: [bộ chính sách mẫu và ca tính tay](https://github.com/thanhhau15112000-dev/impossible/blob/staging/docs/design/sample-policies-and-cases.md).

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

**tickets_phan_loai.csv** có 80 phiếu yêu cầu, mỗi phiếu là một đoạn khách viết kèm nhóm đúng. Mỗi nhóm có ít nhất 10 phiếu. Trong đó có cả phiếu chứa câu lệnh lạ nhằm thử xem agent có bị đánh lừa không. File này dùng để đo độ chính xác của bước phân loại.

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
