# Nghiệm thu và demo

## Dữ liệu giả lập

Khách đã thanh toán một đơn gồm laptop và chuột. Sau khi nhận hàng, khách phát hiện chuột bị lỗi và chỉ muốn trả món này. Để chạy thử, cần tạo đơn theo bảng dưới đây, cùng một tài khoản khách và một tài khoản nhân viên có quyền duyệt.

| Dữ liệu | Giá trị |
| --- | --- |
| Laptop | 15.000.000 đồng |
| Chuột | 400.000 đồng sau giảm giá |
| Số tiền thực thu | 15.400.000 đồng |
| Đã hoàn trước đó | 0 đồng |
| Chính sách mô phỏng | Chuột lỗi đủ điều kiện trả sau khi cửa hàng xác nhận. Hoàn theo giá thực trả, phí 0 đồng. |
| Cách chi hoàn | Dịch vụ thanh toán giả lập; cách chi thật được chốt khi triển khai. |

## Kịch bản demo

1. **Gửi yêu cầu:** Đăng nhập bằng tài khoản khách, mở đơn, chọn trả một con chuột với lý do **Sản phẩm bị hỏng**. Kiểm tra hồ sơ lưu đúng món, số lượng và lý do.
2. **Nhận đề xuất:** Mở hồ sơ từ màn hình nhân viên. Agent đề xuất hoàn 400.000 đồng theo chính sách giả lập, với điều kiện cửa hàng xác nhận đúng món đã nhận.
3. **Kiểm hàng và duyệt:** Ghi nhận đã nhận và kiểm tra chuột, sau đó đăng nhập bằng tài khoản có quyền duyệt để duyệt khoản hoàn. Hồ sơ hiển thị số tiền, người duyệt và thời điểm duyệt.
4. **Chờ kết quả chi:** Cho dịch vụ thanh toán giả lập trả kết quả đang xử lý. Mở lại đơn bằng tài khoản khách để kiểm tra trạng thái đang chờ nhận tiền; trên hồ sơ, kiểm tra mã thao tác đã được lưu.
5. **Xác nhận hoàn tiền:** Cho dịch vụ giả lập xác nhận thành công. Kiểm tra có đúng một khoản hoàn 400.000 đồng, bản ghi ghi rõ đây là kết quả giả lập và khách thấy trạng thái “Đã hoàn tiền”.

## Ca nghiệm thu bổ sung

| Ca kiểm tra | Kết quả cần quan sát |
| --- | --- |
| Khách dùng mã đơn của người khác | Website từ chối truy cập; agent nhận lỗi thiếu quyền và không nhận được dữ liệu đơn. |
| Đơn chưa thu tiền | Quy trình đi theo nhánh trả hàng phù hợp. Không phát sinh khoản chi. |
| Một phần tiền đã hoàn trước đó | Đề xuất phản ánh phần tiền còn lại. Backend từ chối khoản vượt số tiền còn được hoàn. |
| Hai yêu cầu đồng thời cho cùng một món | Chỉ một khoản chi được ghi nhận cho cùng phần tiền. Hồ sơ còn lại hiển thị lý do cần kiểm tra hoặc đã được xử lý. |
| Nhân viên sửa số lượng sau khi đã duyệt | Khoản chi dựa trên phương án mới, sau khi được tính lại và duyệt lại. |
| Cổng thanh toán đã nhận yêu cầu nhưng hết thời gian chờ | Hồ sơ chuyển sang chờ đối soát, tiếp tục theo mã thao tác đã lưu và chỉ xác nhận đúng một khoản chi sau đối soát. |
| Thông báo cũ đến sau khi đã xác nhận thành công, hoặc thông báo bị gửi lại | Trạng thái đã xác nhận được giữ nguyên; khách chỉ nhận một thông báo cho cùng một kết quả. |
| Khách chưa gửi bằng chứng cần thiết | Agent nêu rõ bằng chứng còn thiếu; hồ sơ ở trạng thái chờ khách bổ sung. |

## Đánh giá đóng góp của agent

Chạy cùng một tập hồ sơ hai lần: một lần nhân viên xử lý bằng biểu mẫu và quy tắc cố định, một lần agent chuẩn bị đề xuất trước. Hai lần dùng cùng chính sách và cùng quyền duyệt.

| Chỉ số | Cách ghi nhận |
| --- | --- |
| Thời gian xử lý trực tiếp | Thời gian nhân viên thao tác trên mỗi hồ sơ, tách riêng thời gian chờ cửa hàng hoặc cổng thanh toán. |
| Số lần chuyển tiếp | Số lần hồ sơ phải chuyển sang người khác. |
| Số chỗ phải sửa | Số điểm nhân viên phải sửa trong đề xuất của agent. |
| Độ đúng của kết quả | Cuối ca, đối chiếu số khoản đã hoàn, số tiền và trạng thái cuối của từng hồ sơ. |

Với Code Mode, dùng cùng model và cùng dữ liệu để so với gọi trực tiếp từng công cụ MCP. Các chỉ số cần ghi gồm độ đúng, thời gian xử lý, chi phí trên mỗi hồ sơ và số lần gọi công cụ. Tập so sánh ưu tiên các ca có nhiều nguồn dữ liệu hoặc lịch sử giao dịch phức tạp để xác định Code Mode mang lại lợi ích ở loại ca nào.
