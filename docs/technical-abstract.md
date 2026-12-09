# Tóm tắt kỹ thuật

## Vấn đề

Khi khách trả một món trong đơn có nhiều sản phẩm, website phải xác định giá thực trả của riêng món đó, biết chính sách có yêu cầu kiểm hàng hay không và theo dõi khoản hoàn đã đi đến bước nào. Tuy nhiên, website hiện tại chỉ lưu yêu cầu trả hàng ở cấp đơn và chưa ghi nhận bằng chứng chi tiền. Do đó, nhân viên không có một nơi duy nhất để biết món nào được hoàn, hoàn bao nhiêu và tiền đã đến tay khách hay chưa.

## Giải pháp

Dự án đưa ba thông tin trên vào một hồ sơ hoàn tiền gắn với từng món khách muốn trả. Một dịch vụ agent viết bằng Python nhận mã hồ sơ, tra đơn hàng, lịch sử thanh toán và điều khoản đổi trả qua MCP. Agent trả về đề xuất gồm số tiền dự kiến khi đủ dữ liệu và việc cần xác nhận tiếp theo.

Website kiểm tra phiên bản hồ sơ trước khi ghi đề xuất. Nhờ đó, đề xuất lập trên dữ liệu cũ bị loại khi nhân viên đã sửa hồ sơ trong lúc agent đang tra cứu. Sau khi người có quyền hoặc quy tắc duyệt tự động chấp thuận phương án, backend tính và kiểm tra lại số tiền rồi mới gửi yêu cầu chi.

## Kiểm soát trạng thái chi tiền

Trạng thái “Đã duyệt” chỉ cho biết phương án được chấp thuận. Trạng thái “Đã hoàn tiền” đòi hỏi kết quả từ cổng thanh toán hoặc chứng từ chi đã được xác nhận. Nếu cổng thanh toán không phản hồi sau khi nhận yêu cầu, hồ sơ giữ mã thao tác để đối soát và chỉ quyết định bước tiếp theo khi đã tra được kết quả, nhằm tránh chi trùng một khoản.

## Kiểm chứng

Ca demo dùng đơn laptop và chuột đã thanh toán; chuột lỗi được hoàn 400.000 đồng theo giá thực trả, không thu phí. Bộ kiểm thử đối chiếu số tiền, số khoản chi đã tạo và trạng thái khách nhìn thấy. Đóng góp của agent được đo bằng cách so thời gian xử lý và số đề xuất phải sửa giữa biểu mẫu thông thường và agent; Code Mode được đánh giá riêng trên các ca cần nhiều lượt tra cứu.

Toàn bộ ca kiểm thử dùng dữ liệu và kết quả thanh toán giả lập. Cách chi hoàn thật, kể cả qua SePay, được chốt khi triển khai sau khi xác minh quyền hoàn tiền của tài khoản người bán.

[Quy trình hoàn tiền](refund-workflow.md) · [Tích hợp website và agent](integration.md) · [Công nghệ sử dụng](tech-stack.md) · [Nghiệm thu và demo](acceptance-and-demo.md)
