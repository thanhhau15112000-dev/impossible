# Tóm tắt kỹ thuật

## Vấn đề

Khi khách trả một sản phẩm trong đơn có nhiều món, website cần xác định ba thông tin: giá thực trả của riêng món đó sau giảm giá, yêu cầu kiểm hàng theo chính sách đổi trả, và trạng thái xử lý của khoản chi hoàn. Website hiện tại mới lưu yêu cầu trả hàng ở cấp độ cả đơn và chưa ghi nhận bằng chứng chi tiền, nên nhân viên không có một đầu mối chung để biết món nào được hoàn bao nhiêu và tiền đã tới tay khách hay chưa.

## Giải pháp

Dự án gom ba nhóm thông tin trên vào một hồ sơ hoàn tiền gắn trực tiếp với từng dòng sản phẩm khách muốn trả. Một dịch vụ agent viết bằng Python nhận mã hồ sơ, sau đó tra cứu đơn hàng, lịch sử thanh toán và điều khoản đổi trả thông qua các công cụ MCP để trả về số tiền dự kiến (khi đủ dữ liệu) cùng các bước cần xác nhận tiếp theo.

Trước khi ghi đề xuất vào hệ thống, website kiểm tra version của hồ sơ. Nếu nhân viên đã sửa hồ sơ trong lúc agent đang tra cứu, đề xuất lập trên version cũ sẽ bị từ chối để tránh ghi đè dữ liệu mới. Sau khi người có quyền hoặc quy tắc duyệt tự động chấp thuận phương án, backend tự tính và kiểm tra lại số tiền trước khi gửi lệnh chi.

## Kiểm soát trạng thái chi tiền

Trạng thái "Đã duyệt" chỉ ghi nhận phương án đã được chấp thuận. Trạng thái "Đã hoàn tiền" chỉ được cập nhật khi có kết quả xác nhận từ cổng thanh toán hoặc chứng từ chi từ kế toán. Nếu cổng thanh toán hết thời gian chờ sau khi đã nhận yêu cầu, hồ sơ giữ lại mã chống gửi trùng (idempotency key) để đối soát kết quả trước khi quyết định bước tiếp theo, tránh chi trùng một khoản.

## Kiểm chứng

Kịch bản demo sử dụng một đơn hàng gồm laptop và chuột đã thanh toán; khi chuột bị lỗi, hệ thống hoàn 400.000 đồng theo giá thực trả và không thu phí. Bộ kiểm thử đối chiếu số tiền hoàn, số khoản chi được tạo và trạng thái hiển thị phía khách hàng.

Đóng góp của agent được đánh giá bằng cách so sánh thời gian xử lý và số đề xuất nhân viên phải sửa lại so với biểu mẫu nhập tay. Với các ca cần nhiều lượt tra cứu, tài liệu cũng đánh giá riêng `Code Mode` (cách agent tự viết một đoạn mã gom nhiều lượt đọc dữ liệu thay vì gọi từng công cụ MCP riêng lẻ).

Toàn bộ ca kiểm thử hiện tại dùng dữ liệu và kết quả thanh toán giả lập. Phương thức chi hoàn thực tế, bao gồm phương án qua SePay, sẽ được chốt khi triển khai sau khi xác minh quyền hoàn tiền trên tài khoản người bán.

[Quy trình hoàn tiền](refund-workflow.md) · [Tích hợp website và agent](integration.md) · [Công nghệ sử dụng](tech-stack.md) · [Nghiệm thu và demo](acceptance-and-demo.md)
