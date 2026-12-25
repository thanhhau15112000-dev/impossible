# Chính sách đổi trả, hoàn tiền và bảo hành

> Tài liệu này theo bản D3. Quy tắc tự duyệt trong bản đó không còn áp dụng, mọi khoản hoàn đều do người có quyền duyệt. Bản đang dùng: [bộ chính sách mẫu](https://github.com/thanhhau15112000-dev/impossible/blob/staging/docs/design/sample-policies-and-cases.md).

Đây là chính sách mô phỏng của một cửa hàng bán đồ công nghệ, vừa bán qua website vừa bán tại quầy. Nhóm soạn chính sách này để có quy định cụ thể cho việc kiểm thử và chạy demo. Cách trình bày tham khảo chính sách công khai của [FPT Shop](https://fptshop.com.vn/ho-tro/chinh-sach-doi-san-pham), [CellphoneS](https://cellphones.com.vn/quy-che-hoat-dong-ung-dung-cellphones/chinh-sach-doi-tra) và [Thế Giới Di Động](https://www.thegioididong.com/chinh-sach-bao-hanh-san-pham). Các con số như số ngày, mức phí và ngưỡng duyệt là do nhóm tự chọn, không lấy từ các cửa hàng trên.

Mỗi quy định có một mã trong ngoặc, ví dụ (CS-2.1). Khi trả lời nhân viên, agent sẽ ghi kèm mã này để người đọc kiểm tra lại được. Danh sách mã đầy đủ nằm trong file `data/mau/policy.csv`.

## Điều 1. Phạm vi áp dụng

Chính sách áp dụng cho mọi sản phẩm khách mua tại cửa hàng, dù mua qua website hay mua trực tiếp tại quầy. (CS-1.1)

Thời hạn đổi trả được tính từ ngày khách nhận hàng nếu mua online, hoặc từ ngày mua nếu mua tại quầy. Ngày nhận hàng hoặc ngày mua được tính là ngày thứ 0. Ví dụ, khách nhận hàng ngày 10 thì đến hết ngày 17 vẫn còn trong hạn 7 ngày. (CS-1.1)

## Điều 2. Giải thích từ ngữ

**Lỗi nhà sản xuất** là lỗi có sẵn từ khi xuất xưởng, ví dụ máy không lên nguồn, màn hình có điểm chết, loa rè. Lỗi này phải được nhân viên kiểm tra và xác nhận. (CS-1.2)

**Giao sai** là trường hợp khách nhận được sản phẩm khác với đơn đặt, ví dụ sai màu, sai mẫu hoặc sai cấu hình.

**Lỗi người dùng** là hư hỏng do cách sử dụng, gồm rơi vỡ, vào nước, cháy nổ do nguồn điện không ổn định, hoặc khách tự tháo máy. (CS-1.2)

**Giá thực trả** là số tiền khách thực sự trả cho một sản phẩm, sau khi đã trừ phần giảm giá áp cho sản phẩm đó. Mọi khoản phí và khấu trừ trong chính sách này đều tính trên giá thực trả, không tính trên giá niêm yết.

## Điều 3. Đổi trả theo tình trạng sản phẩm và thời gian

Bảng dưới đây cho biết khách được hoàn tiền, đổi sản phẩm hay sửa chữa, tùy vào tình trạng sản phẩm và số ngày kể từ khi nhận hàng.

| Tình trạng sản phẩm | Trong 7 ngày đầu | Từ ngày 8 đến ngày 30 | Sau 30 ngày, còn bảo hành | Đã hết bảo hành |
|---|---|---|---|---|
| Lỗi nhà sản xuất hoặc giao sai | Hoàn 100% hoặc đổi sản phẩm mới, khách chọn | Đổi sản phẩm mới cùng mẫu | Bảo hành miễn phí | Sửa có tính phí |
| Không lỗi, còn nguyên seal | Hoàn 100% | Không nhận trả | Không nhận trả | Không nhận trả |
| Không lỗi, đã mở hộp | Hoàn tiền sau khi trừ 10% phí khấu hao | Không nhận trả | Không nhận trả | Không nhận trả |
| Lỗi người dùng | Không đổi trả, chỉ nhận sửa có tính phí | Không đổi trả, chỉ nhận sửa có tính phí | Không bảo hành, chỉ nhận sửa có tính phí | Sửa có tính phí |

Một số điểm cần lưu ý thêm:

- Nếu sản phẩm lỗi trong 7 ngày đầu, khách được chọn giữa nhận lại tiền và đổi sản phẩm mới. (CS-2.1)
- Từ ngày 8 đến ngày 30, cửa hàng đổi sản phẩm mới cùng mẫu. Nếu mẫu đó đã hết hàng, cửa hàng đề nghị một mẫu tương đương. Nếu khách không đồng ý, trưởng ca có thể duyệt hoàn 100%. (CS-2.2)
- Khi khách trả hàng không lỗi đã mở hộp, sản phẩm phải còn hình thức như mới, không trầy xước, không móp méo. (CS-2.3)
- Sau 30 ngày, sản phẩm lỗi nhà sản xuất được bảo hành miễn phí theo Điều 7. (CS-2.4)
- Với lỗi người dùng hoặc sản phẩm đã hết bảo hành, cửa hàng không đổi trả nhưng vẫn nhận sửa và báo giá trước cho khách. (CS-2.5)

Ví dụ: Khách mua chuột giá 450.000đ, được giảm 50.000đ, nên giá thực trả là 400.000đ. Đến ngày thứ 2 chuột bị liệt nút và khách muốn trả. Khách được hoàn đủ 400.000đ.

## Điều 4. Sản phẩm có quy định riêng

Một số loại sản phẩm có quy định khác với Điều 3, vì đặc thù sử dụng hoặc vì lý do vệ sinh, bảo mật.

**Key phần mềm và thẻ cào.** Key đã kích hoạt hoặc thẻ đã cào thì không được trả và không được đổi. Key còn nguyên seal, chưa kích hoạt thì áp dụng như hàng không lỗi còn seal. (CS-3.1)

**Tai nghe nhét tai và thiết bị đeo trên người.** Vì lý do vệ sinh, cửa hàng không nhận trả các sản phẩm này nếu không lỗi mà đã mở hộp. Nếu sản phẩm bị lỗi nhà sản xuất thì vẫn áp dụng Điều 3 như bình thường. (CS-3.2)

**Điện thoại, máy tính bảng và laptop.** Trước khi trả máy, khách phải đăng xuất các tài khoản như iCloud, Google, Microsoft và gỡ mật khẩu màn hình. Nếu khách chưa làm việc này, hồ sơ sẽ tạm dừng cho đến khi khách bổ sung. (CS-3.3)

**Sản phẩm có số serial.** Số serial trên máy khách mang tới phải trùng với số serial ghi trên đơn hàng gốc. Nếu hai số không trùng, nhân viên không tự xử lý mà chuyển hồ sơ cho quản lý cửa hàng. (CS-3.4)

## Điều 5. Khấu trừ khi thiếu hộp, phụ kiện hoặc quà tặng

Khi khách trả hàng không lỗi mà không còn hộp, cửa hàng trừ 2% giá thực trả. Khoản này không áp dụng khi sản phẩm bị lỗi nhà sản xuất hoặc giao sai. (CS-4.1)

Khi khách trả hàng mà thiếu phụ kiện đi kèm, chẳng hạn bộ sạc, dây cáp hay đầu chuyển, cửa hàng trừ 5% giá thực trả cho mỗi loại phụ kiện bị thiếu. Khoản này áp dụng cả khi sản phẩm bị lỗi. (CS-4.2)

Nếu sản phẩm được tặng kèm quà, khách cần trả lại quà cùng sản phẩm. Nếu không trả lại quà, cửa hàng trừ giá niêm yết của món quà đó. Ví dụ, khách mua laptop được tặng balo trị giá 390.000đ. Khi trả laptop mà giữ lại balo, số tiền hoàn bị trừ 390.000đ. (CS-4.3)

Sau khi trừ các khoản trên, số tiền hoàn được làm tròn xuống đến hàng nghìn đồng và không bao giờ nhỏ hơn 0. (CS-4.4)

## Điều 6. Cách tính số tiền hoàn

Số tiền hoàn được tính theo ba bước:

1. Lấy giá thực trả của sản phẩm nhân với số lượng khách trả.
2. Trừ phí khấu hao 10% nếu hàng không lỗi đã mở hộp (Điều 3).
3. Trừ các khoản thiếu hộp, thiếu phụ kiện, thiếu quà tặng (Điều 5).

Số lượng khách trả không được vượt quá số lượng đã mua trừ đi số lượng đã trả ở các lần trước. Tổng số tiền đã hoàn cho một đơn cũng không được vượt quá số tiền khách đã thanh toán cho đơn đó.

Ví dụ: Khách mua laptop giá 13.990.000đ. Đến ngày thứ 3, khách đổi ý. Máy không lỗi nhưng đã mở hộp, nên cửa hàng trừ 10% phí khấu hao là 1.399.000đ. Khách nhận lại 12.591.000đ. Nếu khách làm mất thêm bộ sạc, cửa hàng trừ tiếp 5% là 699.500đ, và khách nhận lại 11.891.000đ sau khi làm tròn.

## Điều 7. Bảo hành

Thời hạn bảo hành của từng sản phẩm được ghi trên phiếu bảo hành, từ 0 đến 60 tháng tùy loại. Sản phẩm bị rách tem bảo hành hoặc hư do lỗi người dùng thì không được bảo hành miễn phí. (CS-5.1)

Nếu việc sửa chữa kéo dài quá 15 ngày làm việc, cửa hàng sẽ đổi cho khách một sản phẩm tương đương để khách không phải chờ thêm. (CS-5.2)

## Điều 8. Hình thức và thời gian hoàn tiền

Khách có thể chọn hoàn qua chuyển khoản hoặc nhận tiền mặt tại quầy. Nhân viên ghi phương thức đã thống nhất vào hồ sơ. Phương thức hoàn có thể khác phương thức thanh toán ban đầu và kênh tiếp nhận. Với đơn thanh toán khi nhận hàng (COD) mà khách chưa trả tiền, cửa hàng chỉ nhận hàng hoặc hủy đơn, không phát sinh khoản hoàn. (CS-6.1)

Cửa hàng chỉ giao tiền mặt tại quầy sau khi nhân viên xác minh người nhận và kiểm tra quỹ. Hạn mức là 5.000.000đ mỗi hồ sơ, áp dụng cho cả đơn mua online và đơn mua tại quầy. Nếu vượt hạn mức hoặc quỹ không đủ, nhân viên thống nhất với khách về chuyển khoản. (CS-6.2)

Với hình thức chuyển khoản, khách nhận được tiền trong vòng 3 đến 5 ngày làm việc kể từ khi hồ sơ được duyệt. Trong bản demo, việc chi tiền được mô phỏng bằng chứng từ trong Odoo, không chuyển tiền thật. (CS-6.3)

## Điều 9. Giới hạn số lần hoàn tiền

Mỗi khách được hoàn tiền tối đa 3 lần trong 30 ngày. Từ lần thứ 4, hồ sơ phải do quản lý cửa hàng duyệt. Quy định này nhằm hạn chế trường hợp mua rồi trả liên tục. (CS-7.1)

Nếu khách mất hóa đơn, nhân viên dùng email hoặc số điện thoại đã lưu để tra đơn. Nhân viên có thể đối chiếu email xác nhận mua hàng hoặc xác minh qua OTP gửi đến email hoặc số điện thoại gắn với đơn gốc. Địa chỉ email hay số điện thoại do khách đọc chỉ giúp tìm đơn. Nếu chưa xác minh được quyền yêu cầu hoàn, nhân viên giữ hồ sơ để bổ sung thông tin. Nếu tra được serial, cửa hàng vẫn có thể hướng dẫn bảo hành. (CS-7.2)

## Điều 10. Ai được duyệt hoàn tiền

Hệ thống được tự duyệt những hồ sơ đơn giản và có số tiền nhỏ. Các hồ sơ còn lại do người có thẩm quyền duyệt theo bảng sau.

| Người duyệt | Loại hồ sơ |
|---|---|
| Hệ thống tự duyệt | Hồ sơ đạt đủ bảy điều kiện ở dưới. (CS-8.1) |
| Trưởng ca | Hồ sơ dưới 5.000.000đ nhưng không đạt đủ điều kiện tự duyệt. (CS-8.2) |
| Quản lý cửa hàng | Hồ sơ từ 5.000.000đ trở lên, hồ sơ của khách đã hoàn quá 3 lần trong 30 ngày, hồ sơ có serial không khớp, và các trường hợp chính sách chưa quy định. (CS-8.3) |

Một hồ sơ chỉ được hệ thống tự duyệt khi đạt cả bảy điều kiện sau:

- **A1.** Số tiền hoàn dưới 500.000đ.
- **A2.** Khách nêu lý do là sản phẩm hỏng hoặc giao sai. Các lý do khác như đổi ý hay "không giống mô tả" phải có người xem xét.
- **A3.** Yêu cầu nằm trong 7 ngày đầu.
- **A4.** Kết quả kiểm hàng của nhân viên khớp với lý do khách nêu. Ví dụ, khách nói hàng hỏng thì nhân viên phải xác nhận có lỗi nhà sản xuất.
- **A5.** Đơn hàng đã được thanh toán, và sản phẩm đó không có hồ sơ hoàn tiền nào khác đang xử lý.
- **A6.** Khách chưa vượt giới hạn 3 lần hoàn tiền trong 30 ngày.
- **A7.** Hồ sơ không có khoản khấu trừ nào, và phần giảm giá đã được tính sẵn cho từng sản phẩm.

Nếu hồ sơ không đạt dù chỉ một điều kiện, hồ sơ sẽ chuyển sang hàng chờ của người duyệt. Agent ghi rõ hồ sơ không đạt điều kiện nào để người duyệt xem nhanh. Việc kiểm tra bảy điều kiện do code Python thực hiện và có unit test. Mô hình AI không tham gia quyết định duyệt. Quản trị viên có thể tắt chức năng tự duyệt trong phần cấu hình module.

## Khi nhân viên hỏi về chính sách

Nhân viên có thể hỏi agent bằng câu thông thường, ví dụ "Khách mua AirPods 5 ngày, đã mở hộp, giờ muốn trả thì sao?". Agent trả lời dựa trên chính sách này và ghi kèm mã quy định, trong ví dụ trên là CS-3.2. Nếu chính sách không có quy định cho tình huống được hỏi, agent phải nói rõ là chưa có quy định và đề nghị nhân viên hỏi quản lý. Agent không được tự suy ra quy định mới.

## Ghi chú cho người phát triển

`tools/refund_rules.py` là bộ quy tắc tham chiếu cho dữ liệu mô phỏng. Phương thức chi trong CSV là phương án mặc định của từng ca mẫu. Việc chọn phương thức khác, xác minh OTP, phân quyền và xác nhận chứng từ thuộc thiết kế module Odoo. Khi đổi chính sách, cập nhật nội dung tại đây và đồng bộ dữ liệu tham chiếu bằng `tools/gen_data.py`.

Hàm `quyet_dinh()` trả về một trong các kết quả sau: `tu_duyet` (tự duyệt), `cho_truong_ca` và `cho_quan_ly` (chờ người duyệt), `exchange` (đổi sản phẩm), `repair` (bảo hành miễn phí), `repair_co_phi` (sửa có tính phí), `tu_choi` (không nhận theo chính sách), `hoan_0d` (đơn chưa thanh toán nên không hoàn tiền), `chan_sl` (số lượng trả vượt số lượng còn được trả), `cho_bo_sung` (còn thiếu thông tin hoặc điều kiện).
