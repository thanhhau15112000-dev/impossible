# Nghiệm thu và demo

## Ca kiểm thử giả lập

Khách đã trả tiền cho một đơn gồm laptop và chuột. Sau khi nhận hàng, khách phát hiện chuột bị lỗi và chỉ muốn trả món đó. Để kiểm thử luồng này, tạo đơn theo bảng dưới đây rồi chuẩn bị tài khoản của khách và tài khoản nhân viên có quyền duyệt. Cách chi hoàn trong buổi demo sẽ được chọn khi triển khai.

| Dữ liệu giả lập | Giá trị |
| --- | --- |
| Laptop | 15.000.000 đồng |
| Chuột | 400.000 đồng sau giảm giá |
| Số tiền thực thu | 15.400.000 đồng |
| Đã hoàn trước đó | 0 đồng |
| Chính sách mô phỏng | Chuột lỗi đủ điều kiện trả sau khi cửa hàng xác nhận. Hoàn theo giá thực trả và áp dụng 0 đồng phí cho ca này. |

1. Đăng nhập bằng tài khoản khách, mở đơn, chọn trả một con chuột và chọn lý do **Sản phẩm bị hỏng**. Gửi yêu cầu rồi kiểm tra hồ sơ lưu đúng món, số lượng và lý do.
2. Mở hồ sơ từ màn hình nhân viên. Agent đề xuất hoàn 400.000 đồng theo chính sách giả lập, với điều kiện cửa hàng xác nhận đúng món đã nhận.
3. Ghi nhận đã nhận và kiểm tra chuột. Sau đó đăng nhập bằng tài khoản có quyền duyệt và duyệt khoản hoàn. Hồ sơ hiển thị số tiền, người duyệt và thời điểm duyệt.
4. Cho dịch vụ thanh toán giả lập trả kết quả đang xử lý. Mở lại đơn bằng tài khoản khách để kiểm tra trạng thái đang chờ. Trên hồ sơ, kiểm tra mã thao tác đã được lưu.
5. Cho dịch vụ giả lập xác nhận thành công. Kiểm tra có đúng một khoản hoàn 400.000 đồng, bản ghi ghi rõ kết quả giả lập và khách thấy trạng thái đã hoàn.

## Ca nghiệm thu bổ sung

| Ca kiểm tra | Kết quả cần quan sát |
| --- | --- |
| Khách dùng mã đơn của người khác | Website từ chối quyền truy cập và agent nhận lỗi mà không có dữ liệu đơn. |
| Đơn chưa thu tiền | Quy trình đi theo xử lý hủy hoặc trả hàng phù hợp. Số khoản chi bằng 0. |
| Một phần tiền đã hoàn trước đó | Đề xuất phản ánh phần tiền còn lại. Backend từ chối khoản vượt số dư còn có thể hoàn. |
| Hai yêu cầu đồng thời cho cùng một món | Hệ thống chỉ ghi nhận một khoản chi cho cùng phần tiền. Hồ sơ còn lại hiển thị lý do cần kiểm tra hoặc đã xử lý. |
| Nhân viên sửa số lượng sau khi đã duyệt | Khoản chi dựa trên phương án cập nhật sau khi được kiểm tra và duyệt lại nếu phương án thay đổi. |
| Cổng đã nhận yêu cầu nhưng trả timeout | Hồ sơ chờ đối soát. Tiếp tục theo mã thao tác đã lưu và xác nhận đúng một khoản chi sau đối soát. |
| Thông báo cũ đến sau xác nhận thành công hoặc thông báo được gửi lại | Trạng thái đã xác nhận được giữ đúng và khách chỉ nhận một thông báo cho cùng kết quả. |
| Khách chưa gửi bằng chứng cần thiết | Agent nêu rõ bằng chứng còn thiếu. Hồ sơ thể hiện đang chờ khách bổ sung. |

## Đánh giá phần đóng góp của agent

Chạy cùng một tập hồ sơ hai lần, một lần dùng biểu mẫu và quy tắc cố định, một lần cho agent chuẩn bị đề xuất. Dùng cùng chính sách và quyền duyệt ở cả hai lần. Với mỗi hồ sơ, ghi thời gian nhân viên trực tiếp xử lý, số lần chuyển sang người khác và chỗ phải sửa trong đề xuất. Cuối ca, mở hồ sơ và đối chiếu số khoản đã hoàn, số tiền và trạng thái. Ghi riêng thời gian chờ cửa hàng hoặc cổng thanh toán để biết phần nào agent có thể rút ngắn.

Nếu thử Code Mode, dùng cùng model và dữ liệu để so với gọi công cụ MCP trực tiếp. Ghi độ đúng, thời gian xử lý, chi phí mỗi hồ sơ và số lần gọi công cụ. Ưu tiên các ca có nhiều nguồn dữ liệu hoặc lịch sử giao dịch phức tạp để xem lợi ích xuất hiện ở đâu.
