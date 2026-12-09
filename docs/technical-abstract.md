# Tóm tắt kỹ thuật

Khi khách trả một món trong đơn có nhiều sản phẩm, website phải xác định khoản thực trả cho riêng món đó, xem chính sách có yêu cầu kiểm hàng hay không và biết giao dịch hoàn đã đi đến đâu. Dự án đưa ba việc này vào một hồ sơ hoàn tiền trên website bán đồ công nghệ. Một dịch vụ agent viết bằng Python đọc yêu cầu, tra dữ liệu qua MCP và gửi đề xuất về hồ sơ để nhân viên xử lý.

Website tạo hồ sơ gắn với từng món khách muốn trả. Từ mã hồ sơ, agent tra đơn, lịch sử thanh toán và điều khoản đổi trả. Đề xuất ghi số tiền dự kiến khi đủ dữ liệu và nêu rõ việc cần xác nhận tiếp theo. Nếu nhân viên sửa hồ sơ trong lúc agent đang tra cứu, website kiểm tra phiên bản trước khi ghi đề xuất để tránh dùng dữ liệu cũ. Sau khi người có quyền hoặc quy tắc doanh nghiệp chấp thuận phương án, backend tính và kiểm tra lại số tiền có thể hoàn rồi mới gửi yêu cầu chi.

Trạng thái “Đã duyệt” cho biết phương án được chấp thuận. Trạng thái “Đã hoàn tiền” cần kết quả từ cổng thanh toán hoặc chứng từ chi được xác nhận. Ví dụ, nếu cổng không phản hồi sau khi website gửi yêu cầu, hồ sơ giữ mã thao tác để đối soát. Chỉ sau khi tra được kết quả, hệ thống mới xác định có cần thực hiện bước tiếp theo hay không. Cách này giúp tránh gửi thêm một khoản chi khi giao dịch trước có thể đã được tiếp nhận.

Ca trình diễn dùng đơn có laptop và chuột đã thanh toán. Theo chính sách mô phỏng, chuột lỗi được hoàn theo giá thực trả là 400.000 đồng nếu cửa hàng xác nhận đủ điều kiện và ca này không thu phí. Bộ kiểm thử đối chiếu số tiền, số khoản đã tạo và trạng thái khách nhìn thấy. Để đo phần việc agent có thể giảm, chạy cùng tập hồ sơ với biểu mẫu thường và với agent, rồi so thời gian nhân viên xử lý và số đề xuất cần sửa. Code Mode được đánh giá riêng trên các ca cần nhiều lượt tra cứu.

Ca kiểm thử dùng dữ liệu và kết quả thanh toán giả lập. Cách chi hoàn trong demo sẽ được chọn khi triển khai. Nếu nối với SePay để chi thật, cần xác nhận quyền duyệt, quyền hoàn của tài khoản merchant và nguồn dùng để xác nhận khoản tiền đã chi. [Công nghệ sử dụng](tech-stack.md) · [Tích hợp website và agent](integration.md) · [Nghiệm thu và demo](acceptance-and-demo.md)
