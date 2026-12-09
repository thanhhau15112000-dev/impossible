# Nghiệm thu và demo

## Ca trình diễn chính

Tạo một đơn giả lập thanh toán thành công gồm laptop và một chuột. Chọn tài khoản khách sở hữu đơn và tài khoản nhân viên có quyền duyệt.

| Dữ liệu giả lập | Giá trị |
| --- | --- |
| Laptop | 15.000.000 đồng |
| Chuột | 400.000 đồng sau giảm giá |
| Số tiền thực thu | 15.400.000 đồng |
| Đã hoàn trước đó | 0 đồng |
| Chính sách mô phỏng | Chuột lỗi đủ điều kiện trả sau khi cửa hàng xác nhận. Hoàn theo giá thực trả và áp dụng 0 đồng phí cho ca này. |

1. Khách mở đơn, chọn chuột và gửi yêu cầu với lý do sản phẩm lỗi.
2. Agent nhận ra yêu cầu chỉ liên quan đến chuột, tra đơn và chính sách rồi hiển thị đề xuất 400.000 đồng có điều kiện. Hồ sơ vẫn chờ cửa hàng xác nhận.
3. Nhân viên xác nhận đã nhận đúng chuột và người có quyền duyệt phương án. Website ghi nhận số tiền, người duyệt và thời điểm duyệt.
4. Dịch vụ thanh toán giả lập trả kết quả đang xử lý. Khách thấy trạng thái đang chờ, và hồ sơ giữ mã thao tác.
5. Dịch vụ giả lập xác nhận thành công. Kiểm tra chỉ có một khoản hoàn 400.000 đồng và khách thấy giao dịch đã hoàn. Bản ghi ghi rõ đây là thanh toán giả lập.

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

Cho cùng tập hồ sơ đi qua hai cách xử lý. Cách thứ nhất dùng biểu mẫu và quy tắc cố định. Cách thứ hai cho agent phân tích yêu cầu và chuẩn bị đề xuất, với cùng chính sách và quyền phê duyệt. Đo thời gian nhân viên trực tiếp xử lý, tỷ lệ đề xuất cần sửa và số lần hồ sơ phải chuyển tay. Kiểm tra thêm số khoản hoàn, số tiền và trạng thái thực tế của từng hồ sơ. Giữ thời gian chờ kiểm hàng và chờ cổng thanh toán thành chỉ số riêng để thấy phần nào agent có thể tác động.

Nếu thử Code Mode, dùng cùng model và dữ liệu để so với gọi công cụ MCP trực tiếp. Ghi độ đúng, thời gian xử lý, chi phí mỗi hồ sơ và số lần gọi công cụ. Ưu tiên các ca có nhiều nguồn dữ liệu hoặc lịch sử giao dịch phức tạp để xem lợi ích xuất hiện ở đâu.
