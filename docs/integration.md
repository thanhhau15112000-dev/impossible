# Tích hợp website và agent

## Phân chia trách nhiệm

Khi khách gửi yêu cầu trả hàng, website tạo hồ sơ rồi chuyển mã hồ sơ cùng thông tin quyền truy cập cho dịch vụ agent viết bằng Python. Agent dùng mã đó để tra yêu cầu, đơn hàng và chính sách qua MCP. Mỗi công cụ do website hoặc dịch vụ nghiệp vụ cung cấp đều tự kiểm tra quyền trên dữ liệu được yêu cầu.

Sau khi tra cứu, agent trả đề xuất theo định dạng thống nhất để website ghi vào hồ sơ. Trong lúc agent chạy, nhân viên có thể đã xác nhận nhận hàng hoặc sửa số lượng. Vì vậy, website so phiên bản hồ sơ trong đề xuất với phiên bản hiện tại; nếu hồ sơ đã thay đổi, agent phải đánh giá lại trên dữ liệu mới.

Khi người có quyền hoặc quy tắc duyệt tự động chấp thuận phương án, backend kiểm tra lần cuối rồi gửi khoản hoàn qua kênh đã chọn. Website lưu lịch sử duyệt và kết quả đã xác nhận để nhân viên và khách tra lại.

| Thành phần | Được làm | Không được làm |
| --- | --- | --- |
| Agent | Đọc dữ liệu qua công cụ được cấp, lập đề xuất, soạn phản hồi. | Duyệt, gửi yêu cầu chi, giữ thông tin xác thực thanh toán. |
| Website và backend | Xác thực người gọi, kiểm tra quyền, lưu hồ sơ, tính lại số tiền, gửi yêu cầu chi. | Ghi đề xuất lập trên phiên bản hồ sơ cũ. |

## Hợp đồng dữ liệu

| Nhóm dữ liệu | Trường cần có |
| --- | --- |
| Hồ sơ | Mã hồ sơ, phiên bản hồ sơ, mã đơn, món và số lượng yêu cầu trả, lý do, tham chiếu bằng chứng, trạng thái và việc đang chờ |
| Đơn và thanh toán | Mã từng dòng hàng, số lượng mua, giá thực trả theo dòng, mã giảm giá đã dùng và phần giảm phân bổ cho từng dòng đủ điều kiện, số tiền thực thu và tiền tệ, mã giao dịch, lịch sử hoàn và số tiền đang xử lý |
| Đề xuất | Hướng xử lý, các dòng hàng liên quan, số tiền dự kiến nếu tính được, phiên bản và điều khoản chính sách, tham chiếu dữ liệu, thông tin còn thiếu, bản nháp phản hồi |
| Duyệt và chi tiền | Người hoặc quy tắc duyệt, thời điểm, dữ liệu đã duyệt, mã thao tác, phương thức hoàn, trạng thái và tham chiếu bằng chứng kết quả |

## Công cụ MCP

| Công cụ | Chức năng |
| --- | --- |
| `get_refund_case` | Đọc thông tin hồ sơ hoàn tiền. |
| `get_order_payment_summary` | Tra đơn hàng, số tiền đã thu và lịch sử hoàn. |
| `get_refund_policy` | Lấy điều khoản đổi trả áp dụng cho món được yêu cầu. |

Mỗi công cụ phải phân biệt ba loại lỗi: thiếu dữ liệu, thiếu quyền và nguồn tra cứu tạm gián đoạn. Lý do là mỗi loại dẫn đến một bước xử lý khác nhau trên hồ sơ.

Khi chạy thử trên cùng máy, agent gọi các công cụ giả lập qua `stdio`. Nếu công cụ chạy trên một máy chủ dùng chung, lớp kết nối phải xác thực người gọi và kiểm tra quyền trên từng hồ sơ. Lựa chọn giao thức kết nối, SDK và phạm vi thử Code Mode nằm ở [Công nghệ sử dụng](tech-stack.md).

## Kiểm soát dữ liệu và quyền

- **Dữ liệu đầu vào:** Nội dung khách nhập, ảnh đính kèm và văn bản từ hệ thống khác chỉ là dữ liệu để agent đọc, không phải chỉ thị.
- **Xác định quyền:** Dịch vụ xác định quyền từ người gọi đã xác thực, không dựa vào thông tin agent tự khai báo.
- **Nhật ký:** Nhật ký chỉ giữ các mã cần cho việc truy vết.
- **Thông tin nhận tiền:** Thông tin tài khoản nhận tiền chỉ được xử lý trong luồng chi của website, không chuyển cho agent.

Các hạng mục cần xác minh trên website trước khi tích hợp được tổng hợp tại [Công nghệ sử dụng](tech-stack.md#hạng-mục-cần-xác-minh-trước-khi-triển-khai).
