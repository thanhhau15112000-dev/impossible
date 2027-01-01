# Nhập điều khoản và kiểm tra trên Ticket

Vào **Trả hàng và hoàn tiền → Cấu hình → Chính sách hoàn tiền**. Quản trị mở bản nháp hoặc chọn **Tạo phiên bản kế tiếp** từ bản đã duyệt. Khi tạo mới, kiểm tra các mức gợi ý trước khi duyệt.

1. Ở **Điều khoản**, nhập hạn hoàn, hạn đổi và mức trừ theo phần trăm giá thực trả. Hạn đổi phải bao gồm hạn hoàn. Mức trừ từ 0 đến 100, nhập 0 để miễn khoản đó.
2. Dòng **Thiếu hộp** quy định mức trừ khi thiếu hộp. Chỉ bật **Trừ cả khi lỗi NSX hoặc giao sai** nếu cửa hàng áp dụng cả hai trường hợp này. Dòng **Thiếu phụ kiện** có lựa chọn riêng cho từng loại phụ kiện thiếu.
3. Kiểm tra kênh, công ty và ngày hiệu lực trước khi duyệt. Không để hai bản trùng phạm vi và thời gian. Đơn cũ vẫn dùng chính sách tại thời điểm mua. Trong tab **Văn bản chính sách**, chọn **Thêm dòng văn bản** để nhập mã và nội dung gốc khi còn ở bản nháp. Khi sửa số ngày hoặc mức trừ ở tab **Điều khoản**, hãy tự đối chiếu và cập nhật văn bản trước khi duyệt. Bản nháp chưa ảnh hưởng đến Ticket.
4. Kho đánh dấu **Thiếu hộp** khi kiểm hàng. Sau khi tính tiền, xem **Khoản trừ** trên bảng giải thích. Nếu lý do khách khai khác kết luận kho, cần xác minh trước.

Với món 400.000đ trong hạn, phí thiếu hộp 3% và phí mở hộp 10%, giả sử không có khoản trừ khác, kết quả mong đợi như sau.

| Kho xác nhận | Thiếu hộp | Trừ cả khi lỗi hoặc giao sai | Hoàn |
|---|---|---|---|
| Giao sai | Có | Tắt | 400.000đ |
| Giao sai | Có | Bật | 388.000đ |
| Đổi ý, đã mở | Có | Tắt | 348.000đ |
| Đổi ý, đã mở | Không | Tắt | 360.000đ |

Giá thực trả là cơ sở tính. Tỷ lệ hoàn cơ bản 100% và thứ tự xét hoàn, đổi, bảo hành giữ theo nghiệp vụ hiện có. Bản đánh giá cũ thiếu thông tin hộp sẽ không tự bổ sung lời giải thích miễn phí.

## Xem văn bản theo phiên bản

Mã bộ và số phiên bản hiện ở cả hai tab. Lưu văn bản gốc trong bản nháp rồi mở **Điều khoản**.

1. Bấm **Liên kết văn bản** cạnh thông số hoặc dòng kiểm hàng bổ sung. Odoo có thể lưu bản nháp khi mở cửa sổ này.
2. Danh sách hiển thị toàn bộ mã và nội dung của phiên bản hiện tại. Tích một hoặc nhiều dòng phù hợp. Tìm kiếm theo mã hoặc nội dung vẫn giữ các dòng đã tích.
3. Bấm **Lưu liên kết**. Để gỡ liên kết, bỏ tích rồi lưu. Bấm **Đóng** để bỏ thay đổi trong cửa sổ.
4. Cột **Liên kết với** trong **Văn bản chính sách** cho biết từng dòng được dùng ở đâu. Một dòng dùng được cho nhiều mục. Bản đã duyệt chỉ cho xem. Khi tạo phiên bản mới, các liên kết trỏ sang bản sao tương ứng.

Văn bản do cửa hàng tự nhập. Liên kết chỉ phục vụ tra cứu, không thay đổi cách tính tiền.

## Đọc bốn nhóm trên màn hình

1. **Thời hạn đổi trả** tính từ cùng một mốc. Với hạn 7 và 30 ngày, ngày 8 chuyển sang xét đổi hàng lỗi, ngày 30 là ngày cuối xét đổi.
2. **Khoản trừ khi kiểm hàng** áp dụng trên giá thực trả. Ô bên cạnh phí hộp và phí phụ kiện mở rộng từng khoản trừ sang cả hàng lỗi nhà sản xuất và giao sai. Các dòng bổ sung tạo ô cho kho theo từng lý do Đổi ý, Lỗi NSX, Giao sai hoặc Sai mô tả. Có thể bật cột Nội dung tự tạo từ menu tùy chỉnh cột.
3. **Ưu đãi và chi hoàn** quy định cách xử lý khi trả lẻ làm mất ưu đãi và cách trả tiền. Hạn mức tiền mặt là mức tối đa, còn phụ thuộc số tiền quầy có.
4. **Phê duyệt và lưu bằng chứng** xác định số tiền Trưởng ca có thể duyệt. Từ 5 triệu đồng phải trình Quản lý nếu mức tối đa là 4.999.999đ. Thời hạn lưu là giá trị cấu hình, chưa có bằng chứng về tác vụ tự xóa.

## Ghi nhận tại kho

Trên Ticket đã nhận, bấm **Ghi nhận kết quả kiểm hàng** và chọn kết luận kho. Mục **Chính sách áp dụng khi kiểm hàng** lấy phiên bản theo công ty, kênh bán, sản phẩm, danh mục và ngày mua. Bản nháp không thay thế quy định của đơn cũ.

- Trước khi chọn kết quả kho, Odoo chỉ hiện phiên bản và hướng dẫn. Sau khi chọn, đánh dấu hiện trạng thực tế. Nếu khách báo lỗi hoặc giao sai nhưng kho chưa phát hiện lỗi, chưa hiển thị khoản trừ bổ sung.
- Sau khi chọn niêm phong, tài khoản có quyền đọc đủ dữ liệu đơn và thanh toán thấy giá thực trả, tổng khoản trừ và dự kiến hoàn của riêng dòng đang kiểm. Số này chưa gồm bồi thường. Thử đánh dấu rồi bỏ chọn để kiểm tra số tiền cập nhật. Xem trước không tạo bản đánh giá hay chuyển trạng thái.
- Kho thiếu quyền đọc chứng từ vẫn ghi nhận được hiện trạng. Bước Tiếp nhận tính lại trên toàn bộ Ticket. Khi cần xác minh, Odoo ẩn tổng tiền.
- Chọn niêm phong và đánh dấu **Thiếu hộp** nếu khách không mang hộp. Dù được miễn phí, kho vẫn ghi nhận đúng hiện trạng.
- Nhập số loại phụ kiện thiếu. Khi số lớn hơn 0, nhập tên phụ kiện. Ví dụ hai loại với mức 5% mỗi loại sẽ hiện 10%. Đổi về 0 để xóa tên đã nhập.
- Nếu có cảnh báo cần xác minh, kho vẫn ghi nhận thực tế. Nhân viên đối chiếu lại trước khi báo tiền cho khách.
- Xác nhận đã kiểm đủ rồi bấm **Hoàn tất kiểm hàng**. Mở **Nhật ký thao tác** để xem **Đối chiếu chính sách khi kiểm hàng** theo từng sản phẩm. Đây là mức dự kiến. Bước tính tiền còn xét hạn trả, tình trạng đặc thù, ưu đãi và số tiền thực thu.

## Thêm ô kiểm theo từng phiên bản

Trong bản nháp, vào **Điều khoản → 02 Khoản trừ khi kiểm hàng**. Ngay dưới ba dòng mặc định, chọn **Thêm khoản trừ (đ)**, **Thêm khoản trừ (%)** hoặc **Thêm điều kiện chờ xác minh**. Nhập tên tình trạng và mức trừ nếu có. Chọn ít nhất một lý do, bỏ dấu Đổi ý mặc định nếu chỉ áp dụng cho lý do khác. Tắt dòng nếu không dùng. Không nhập lại tình trạng đã có, kể cả bằng tên khác.

Khi khách báo hàng lỗi nhưng kho thấy giao sai hoặc ngược lại, danh sách đổi theo kết luận kho. Ô không còn phù hợp được bỏ chọn. Kho đánh dấu hiện trạng, nhân viên cần xác minh trước khi tính tiền theo kết quả kho.

| Dấu hiệu kho ghi nhận | Cấu hình ví dụ | Kết quả trên dòng 400.000đ đủ điều kiện |
|---|---|---|
| Thiếu sách hướng dẫn | Trừ tiền 20.000đ | 380.000đ |
| Thiếu túi đựng | Trừ tỷ lệ 3% | 388.000đ |
| Thiếu cả hai | Đánh dấu cả hai | 368.000đ |
| Dấu hiệu tráo linh kiện | Chờ xác minh | Dừng báo tiền và yêu cầu kiểm tra lại |

Kho chỉ thấy các dòng đang bật, khớp lý do khách khai và thuộc phiên bản áp dụng cho đơn lúc mua. Đánh dấu khi thực sự phát hiện. Nhật ký giữ lựa chọn của kho. Sau khi kiểm lại, kho ghi nhận kết quả mới. Không dùng tên khác để tạo lại cùng khoản trừ đã có trong phần hộp hoặc phụ kiện.

Bản thử cộng các khoản trừ trên cùng dòng, phí cố định tính một lần cho cả dòng. Vượt giá trị được hoàn thì dừng tính. Chưa hỗ trợ công thức tùy ý hay tự nhận diện hai tên khác nhau mô tả cùng một lỗi.

## ITCP-247 · Khách xác nhận hoàn tiền trên Portal

Đăng nhập bằng khách sở hữu đơn, mở **Yêu cầu trả hàng** tại `/my/returns`, ghi lại số tiền rồi bấm **Đồng ý**. Kiểm tra Ticket chuyển sang **Chờ phê duyệt** và giữ nguyên số tiền. Khi thử trả nốt, hoàn tất chi lần đầu trước khi tạo Ticket mới.

| Dữ liệu voucher trong TestCompensation | Lần đầu | Trả nốt |
|---|---:|---:|
| Sales SO091 | GS-09 · 816.000đ | GS-01 · 784.000đ |
| POS028 | GS-20 · 383.500đ | GS-05 · 499.000đ |

Thử thêm trả trọn nhóm SO091 trong một Ticket (1.600.000đ) và đơn không có voucher. Nếu ưu đãi thay đổi sau khi lập phương án, giữ Ticket ở bước chờ khách xác nhận để nhân viên tính lại. Khách khác không được xác nhận thay.

Trên Ticket đã tính tiền, bấm **Chính sách đã áp dụng** dưới thông tin từng sản phẩm để mở đúng phiên bản của lần đánh giá hiện tại trong tab mới. Nếu chưa có bản đánh giá hoặc không có quyền đọc chính sách, liên kết sẽ không hiện.

## Ngừng và thay thế chính sách

Odoo chặn **Ngừng áp dụng** với bản còn hiệu lực hoặc chưa đến ngày bắt đầu. Bản nháp, bản khác phạm vi hay bản bắt đầu trong tương lai không thể lấp khoảng trống ngay lúc ngừng. Bản đã hết hạn có thể đánh dấu ngừng để lưu lịch sử.

- Đổi ngay: chọn **Tạo phiên bản kế tiếp**, chỉnh điều khoản, giữ nguyên công ty, kênh, sản phẩm và danh mục. Chọn **Duyệt và thay thế ngay**. Hệ thống lấy giờ xác nhận làm ngày bắt đầu. Nếu có bản đã lên lịch tiếp theo, đặt ngày kết thúc trùng mốc bắt đầu của bản đó. Nếu bản cũ không giới hạn thời gian, để trống ngày kết thúc.
- Đổi theo lịch: đặt ngày bắt đầu bằng mốc kết thúc bản cũ và chọn **Duyệt**. Để bản cũ tự hết hạn. Hệ thống không tự gia hạn khi thiếu bản kế tiếp.
- Nếu duyệt thay thế thất bại, bản cũ vẫn giữ hiệu lực. Đơn mua trước thời điểm đổi vẫn dùng bản cũ.
