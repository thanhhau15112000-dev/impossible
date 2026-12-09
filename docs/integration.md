# Tích hợp website và agent

## Phân chia trách nhiệm

Khi khách gửi yêu cầu trả hàng, website tạo hồ sơ mới rồi chuyển mã hồ sơ cùng ngữ cảnh phân quyền của người gọi sang dịch vụ agent viết bằng Python. Agent dùng mã này để gọi các công cụ MCP đọc hồ sơ, đơn hàng và chính sách đổi trả. Mọi công cụ do website hoặc dịch vụ nghiệp vụ cung cấp đều tự kiểm tra quyền truy cập đối với dữ liệu được yêu cầu.

Agent trả về đề xuất theo một định dạng có cấu trúc để website lưu vào hồ sơ. Vì nhân viên có thể đã xác nhận nhận hàng hoặc sửa số lượng trong lúc agent đang chạy, website kiểm tra version của hồ sơ trước khi ghi đề xuất; nếu version đã thay đổi, đề xuất cũ bị từ chối để agent đánh giá lại trên dữ liệu mới nhất.

Khi người có quyền hoặc quy tắc duyệt tự động chấp thuận phương án, backend tính và kiểm tra lại số tiền lần cuối rồi mới gửi lệnh chi qua kênh thanh toán đã chọn, đồng thời lưu lịch sử duyệt và bằng chứng xác nhận để cả nhân viên lẫn khách hàng tra cứu.

| Thành phần | Phạm vi đảm nhận | Giới hạn |
| --- | --- | --- |
| Agent | Đọc dữ liệu qua công cụ MCP được cấp, lập đề xuất hoàn tiền, soạn phản hồi. | Không duyệt phương án, không gửi lệnh chi, không giữ thông tin xác thực thanh toán. |
| Website và backend | Xác thực người gọi, kiểm tra quyền, lưu hồ sơ, tính lại số tiền, gửi lệnh chi. | Không ghi đè đề xuất được lập trên version hồ sơ cũ. |

## Hợp đồng dữ liệu

| Nhóm dữ liệu | Trường cần có |
| --- | --- |
| Hồ sơ | Mã hồ sơ, version hồ sơ, mã đơn, sản phẩm và số lượng yêu cầu trả, lý do, mã hoặc link bằng chứng, trạng thái và việc đang chờ. |
| Đơn và thanh toán | Mã từng dòng hàng, số lượng mua, giá thực trả theo dòng, mã giảm giá đã dùng và phần giảm phân bổ cho từng dòng đủ điều kiện, số tiền thực thu, loại tiền tệ, mã giao dịch, lịch sử hoàn và số tiền đang xử lý. |
| Đề xuất | Hướng xử lý, các dòng hàng liên quan, số tiền dự kiến (nếu tính được), version và điều khoản chính sách áp dụng, nguồn dữ liệu đối chiếu, thông tin còn thiếu, bản nháp phản hồi. |
| Duyệt và chi tiền | Người duyệt hoặc quy tắc duyệt, thời điểm duyệt, nội dung phương án đã duyệt, idempotency key, phương thức hoàn, trạng thái chi và mã hoặc link bằng chứng kết quả. |

## Công cụ MCP

| Công cụ | Chức năng |
| --- | --- |
| `get_refund_case` | Đọc thông tin hồ sơ hoàn tiền. |
| `get_order_payment_summary` | Tra đơn hàng, số tiền đã thu và lịch sử hoàn. |
| `get_refund_policy` | Lấy điều khoản đổi trả áp dụng cho sản phẩm được yêu cầu. |

Mỗi công cụ cần phân biệt rõ ba loại lỗi gồm thiếu dữ liệu, thiếu quyền truy cập và nguồn tra cứu tạm gián đoạn, vì mỗi loại lỗi dẫn đến một bước xử lý khác nhau trên hồ sơ.

Khi chạy thử nghiệm cục bộ, agent gọi các công cụ giả lập qua `stdio`. Khi triển khai trên máy chủ dùng chung, lớp kết nối phải xác thực người gọi và kiểm tra quyền trên từng hồ sơ cụ thể. Chi tiết về giao thức, SDK và phạm vi thử nghiệm `Code Mode` được trình bày trong [Công nghệ sử dụng](tech-stack.md).

## Kiểm soát dữ liệu và quyền

- **Phân tách dữ liệu và chỉ thị:** Nội dung khách nhập, ảnh đính kèm và văn bản lấy từ hệ thống ngoài chỉ được xử lý như dữ liệu đầu vào để agent đọc, không xem là lệnh điều khiển.
- **Kiểm quyền từ phía gọi:** Dịch vụ xác định quyền hạn dựa trên danh tính người gọi đã xác thực ở lớp kết nối thay vì tin theo thông tin agent tự khai báo.
- **Giới hạn nội dung log:** Nhật ký hệ thống chỉ lưu các mã định danh cần thiết cho việc truy vết giao dịch và hồ sơ.
- **Cô lập thông tin nhận tiền:** Số tài khoản và thông tin nhận tiền của khách chỉ đi qua luồng chi trả của website, không đưa vào ngữ cảnh của agent.

Các hạng mục cần kiểm tra lại trên website trước khi tích hợp được liệt kê tại [Công nghệ sử dụng](tech-stack.md#hạng-mục-cần-xác-minh-trước-khi-triển-khai).
