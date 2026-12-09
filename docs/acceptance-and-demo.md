# Nghiệm thu và demo

## Dữ liệu giả lập

Kịch bản chạy thử dùng một đơn hàng đã thanh toán gồm laptop và chuột. Sau khi nhận hàng, khách báo chuột bị lỗi và yêu cầu trả riêng con chuột. Để tái hiện luồng, cần tạo sẵn đơn hàng theo bảng dưới đây cùng một tài khoản khách hàng và một tài khoản nhân viên có quyền duyệt.

| Dữ liệu | Giá trị |
| --- | --- |
| Laptop | 15.000.000 đồng |
| Chuột | 400.000 đồng sau giảm giá |
| Số tiền thực thu | 15.400.000 đồng |
| Đã hoàn trước đó | 0 đồng |
| Chính sách mô phỏng | Chuột lỗi đủ điều kiện trả sau khi cửa hàng xác nhận; hoàn theo giá thực trả, phí 0 đồng. |
| Cách chi hoàn | Dịch vụ thanh toán giả lập; phương án chi thật sẽ chốt khi triển khai. |

## Kịch bản demo

1. **Gửi yêu cầu:** Đăng nhập tài khoản khách, mở đơn hàng và chọn trả 1 con chuột với lý do **Sản phẩm bị hỏng**. Kiểm tra hồ sơ vừa tạo có lưu đúng sản phẩm, số lượng và lý do.
2. **Nhận đề xuất:** Mở hồ sơ trên màn hình nhân viên. Agent trả về đề xuất hoàn 400.000 đồng theo chính sách mô phỏng, kèm điều kiện chờ cửa hàng xác nhận hàng thực nhận.
3. **Kiểm hàng và duyệt:** Cập nhật kết quả cửa hàng đã nhận và kiểm tra chuột, sau đó dùng tài khoản có thẩm quyền để duyệt khoản hoàn. Hồ sơ phải hiển thị số tiền, người duyệt và thời điểm duyệt.
4. **Chờ kết quả chi:** Cho dịch vụ thanh toán giả lập trả trạng thái đang xử lý. Kiểm tra lại ở tài khoản khách thấy trạng thái đang chờ nhận tiền; trên hồ sơ quản trị, xác nhận đã lưu mã chống gửi trùng (idempotency key).
5. **Xác nhận hoàn tiền:** Cho dịch vụ giả lập trả kết quả thành công. Đối chiếu hệ thống chỉ tạo đúng 1 khoản hoàn 400.000 đồng, bản ghi ghi rõ là kết quả giả lập và phía khách chuyển sang trạng thái "Đã hoàn tiền".

## Ca nghiệm thu bổ sung

| Ca kiểm tra | Kết quả cần quan sát |
| --- | --- |
| Khách dùng mã đơn của người khác | Website từ chối truy cập; agent nhận lỗi thiếu quyền và không đọc được dữ liệu đơn. |
| Đơn chưa thu tiền | Đi theo nhánh xử lý trả hàng phù hợp, không phát sinh lệnh chi hoàn. |
| Đã hoàn một phần trước đó | Đề xuất của agent phản ánh đúng số tiền còn lại; backend từ chối nếu khoản yêu cầu vượt quá phần còn được hoàn. |
| Hai yêu cầu đồng thời nhắm vào cùng một món | Chỉ tối đa một khoản chi được ghi nhận cho cùng phần tiền; hồ sơ còn lại báo lý do cần kiểm tra hoặc đã được xử lý. |
| Nhân viên sửa số lượng sau khi đã duyệt | Backend tính lại số tiền và yêu cầu duyệt lại phương án mới trước khi chi. |
| Cổng thanh toán hết thời gian chờ sau khi nhận yêu cầu | Hồ sơ chuyển sang chờ đối soát, tiếp tục tra cứu theo idempotency key đã lưu và chỉ xác nhận đúng một khoản chi khi đối soát xong. |
| Webhook/IPN cũ đến sau khi đã xác nhận thành công, hoặc IPN bị gửi lặp | Trạng thái đã xác nhận của hồ sơ được giữ nguyên; khách chỉ nhận một thông báo kết quả duy nhất. |
| Khách chưa gửi bằng chứng cần thiết | Agent liệt kê rõ bằng chứng còn thiếu và hồ sơ chuyển sang trạng thái chờ khách bổ sung. |

## Đánh giá đóng góp của agent

Chạy cùng một tập hồ sơ qua hai lượt: lượt thứ nhất nhân viên thao tác trực tiếp bằng biểu mẫu và quy tắc cố định; lượt thứ hai dùng agent chuẩn bị sẵn đề xuất. Cả hai lượt dùng chung bộ chính sách đổi trả và phân quyền duyệt.

| Chỉ số | Cách ghi nhận |
| --- | --- |
| Thời gian thao tác trực tiếp | Tổng thời gian nhân viên xử lý trên mỗi hồ sơ, tách riêng thời gian chờ kho kiểm hàng hoặc chờ cổng thanh toán. |
| Số lần chuyển tiếp | Số lần hồ sơ phải chuyển qua lại giữa các bộ phận hoặc nhân sự khác nhau. |
| Số lần phải sửa đề xuất | Số điểm nhân viên phải chỉnh lại trên đề xuất do agent tạo ra. |
| Độ chính xác cuối ca | Đối chiếu số khoản đã hoàn, số tiền thực chi và trạng thái cuối cùng của từng hồ sơ. |

Để đánh giá `Code Mode`, dùng cùng một model và cùng tập dữ liệu để so sánh trực tiếp với phương án gọi từng công cụ MCP. Các chỉ số đối chiếu gồm độ chính xác, thời gian xử lý, chi phí trên mỗi hồ sơ và số lượt gọi công cụ, ưu tiên các ca có nhiều nguồn dữ liệu hoặc lịch sử giao dịch phức tạp để xác định nhóm ca mà `Code Mode` mang lại lợi ích rõ rệt.
