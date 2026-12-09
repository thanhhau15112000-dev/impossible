# Quy trình hoàn tiền

Một hồ sơ hoàn tiền gắn với đơn gốc, các món khách yêu cầu trả, chính sách áp dụng và bằng chứng xử lý. Hồ sơ cần cho biết ai đang giữ việc và bước tiếp theo là gì. Quy trình dưới đây áp dụng cho đơn bán trực tiếp trên website.

## Từ lúc tiếp nhận đến khi hoàn tất

1. **Tiếp nhận.** Khách đăng nhập, mở đơn và chọn món, số lượng, lý do cần trả. Khách có thể bổ sung ảnh hoặc mô tả. Website kiểm tra quyền truy cập đơn, cấp mã hồ sơ và cho khách xem những yêu cầu đã mở.
2. **Xác minh.** Agent đọc yêu cầu, tra từng dòng hàng, số tiền thực thu, lịch sử hoàn và chính sách áp dụng. Nếu thiếu dữ liệu, hồ sơ ghi rõ ai cần cung cấp. Với ca phải thu hồi hàng, cửa hàng hoặc kho xác nhận số lượng và tình trạng thực nhận.
3. **Tính và duyệt.** Backend tính khoản có thể hoàn dựa trên dòng hàng đủ điều kiện, số lượng đã xác nhận, giá thực trả sau giảm giá, khoản hoàn trước và các khoản phí theo chính sách. Khi cần nhân viên duyệt, hồ sơ phải hiển thị căn cứ, số tiền và phương thức hoàn. Nếu dữ liệu dùng để duyệt thay đổi trước khi chi, kiểm tra lại và yêu cầu duyệt lại khi phương án đổi.
4. **Thực hiện.** Backend kiểm tra lại quyền, số tiền còn có thể hoàn và hồ sơ đang xử lý trên cùng giao dịch. Hệ thống ghi mã thao tác trước khi gửi yêu cầu hoặc giao việc chi tiền cho bộ phận được phân quyền. Phê duyệt áp dụng cho đúng đơn, giao dịch, số tiền, tiền tệ và phương thức đã duyệt.
5. **Theo dõi kết quả.** Website hiển thị tiến độ dựa trên hệ thống xử lý thanh toán hoặc chứng từ chi được người có quyền xác nhận. Sau khi có kết quả, hệ thống cập nhật hồ sơ và phản hồi khách. Nếu kết quả chưa rõ, hồ sơ chuyển sang chờ đối soát và giữ mã thao tác gốc.

## Trạng thái hiển thị

| Hồ sơ nghiệp vụ | Giao dịch hoặc khoản chi |
| --- | --- |
| Đã tiếp nhận, chờ bổ sung, chờ nhận hoặc kiểm hàng | Chưa gửi yêu cầu hoàn |
| Chờ duyệt, đã duyệt, từ chối | Chưa gửi yêu cầu hoàn |
| Đã giao việc chi hoặc đã gửi qua cổng | Đang xử lý hoặc chưa rõ kết quả |
| Hoàn tất hoặc cần người xử lý tiếp | Thành công, thất bại hoặc chờ đối soát |

Khách có thể thấy “đã duyệt hoàn tiền” trong khi khoản chi vẫn đang xử lý. Bản ghi xác nhận từ cổng thanh toán hoặc chứng từ chi là căn cứ để hiển thị “đã hoàn tiền”.

## Tình huống cần xử lý

| Tình huống | Cách xử lý |
| --- | --- |
| Đơn chưa thu tiền | Kiểm tra điều kiện hủy hoặc trả hàng theo trạng thái giao hàng. Số tiền hoàn bằng 0. |
| Đã hoàn một phần | Tính lại phần còn có thể hoàn theo món, số lượng và tổng số tiền thực thu. |
| Hai hồ sơ cùng nhắm vào một phần tiền | Kiểm tra đồng thời theo giao dịch và tính cả khoản đang xử lý. Mỗi phần tiền chỉ được ghi nhận một lần. |
| Cổng thanh toán hết thời gian chờ | Giữ trạng thái chưa rõ kết quả. Tra cứu qua kênh đối soát của nhà cung cấp trước khi quyết định thao tác tiếp theo. |
| Đơn chưa xác định được chủ sở hữu | Yêu cầu xác minh theo quy trình hỗ trợ. Chỉ trả thông tin đơn sau khi kiểm tra quyền. |
| Chính sách thiếu quy tắc tính phí hoặc giảm giá | Chuyển người có thẩm quyền quyết định. Hồ sơ nêu rõ khoản nào chưa thể tính. |
