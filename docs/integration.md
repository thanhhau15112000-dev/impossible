# Tích hợp website và agent

## Trách nhiệm của hai hệ thống

Khi khách gửi yêu cầu trả hàng, website tạo hồ sơ rồi gửi mã hồ sơ cùng thông tin về quyền truy cập cho agent Python. Agent dùng mã đó để tra yêu cầu, đơn hàng và chính sách qua MCP. Mỗi công cụ do website hoặc dịch vụ nghiệp vụ cung cấp đều kiểm tra quyền trên dữ liệu được yêu cầu.

Sau khi tra xong, agent trả đề xuất theo định dạng thống nhất để website ghi vào hồ sơ. Trong lúc agent chạy, nhân viên có thể vừa xác nhận nhận hàng hoặc sửa số lượng. Vì vậy, website so phiên bản hồ sơ trong đề xuất với phiên bản hiện tại. Nếu hồ sơ đã thay đổi, agent cần đánh giá lại trên dữ liệu mới.

Khi người có quyền hoặc quy tắc doanh nghiệp chấp thuận phương án, backend kiểm tra lần cuối rồi gửi khoản hoàn qua kênh đã chọn. Website lưu lịch sử duyệt và kết quả đã xác nhận để nhân viên và khách có thể tra lại.

## Hợp đồng dữ liệu đề xuất

| Dữ liệu | Trường cần có |
| --- | --- |
| Hồ sơ | Mã hồ sơ, phiên bản hồ sơ, mã đơn, món và số lượng yêu cầu trả, lý do, tham chiếu bằng chứng, trạng thái và việc đang chờ |
| Đơn và thanh toán | Mã từng dòng hàng, số lượng mua, đơn giá thực trả sau giảm giá, số tiền thực thu và tiền tệ, mã giao dịch, lịch sử hoàn và số tiền đang xử lý |
| Đề xuất | Hướng xử lý, các dòng hàng liên quan, số tiền dự kiến nếu tính được, phiên bản và điều khoản chính sách, tham chiếu dữ liệu, thông tin còn thiếu, bản nháp phản hồi |
| Phê duyệt và thực hiện | Người hoặc quy tắc duyệt, thời điểm, dữ liệu đã duyệt, mã thao tác, phương thức hoàn, trạng thái và tham chiếu bằng chứng kết quả |

Ba công cụ tra cứu dự kiến là `get_refund_case` để xem yêu cầu, `get_order_payment_summary` để tra đơn và số tiền đã thu, và `get_refund_policy` để lấy điều khoản áp dụng. Công cụ cần báo rõ đang thiếu dữ liệu, thiếu quyền hay nguồn tra cứu tạm gián đoạn, vì mỗi trường hợp đòi hỏi một bước xử lý khác.

Nội dung khách nhập, ảnh đính kèm và văn bản từ hệ thống khác là dữ liệu để agent đọc. Dịch vụ xác định quyền từ người gọi đã xác thực. Nhật ký giữ các mã cần cho việc truy vết. Thông tin nhận tiền được xử lý trong luồng chi của website.

## Python, MCP và Code Mode

Repo `impossible` dự kiến dùng Python 3.12, `uv`, một package trong `src/` và bộ kiểm thử với pytest. Phiên bản SDK được chốt sau khi kiểm tra khả năng kết nối giữa client và server. Khi phát triển local có thể dùng MCP qua `stdio`. Nếu cần triển khai MCP thành dịch vụ dùng chung, đánh giá Streamable HTTP cùng cơ chế xác thực của hệ thống. [MCP Python SDK](https://py.sdk.modelcontextprotocol.io/) · [MCP Transports](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports) · [uv — Cấu trúc dự án](https://docs.astral.sh/uv/concepts/projects/layout/)

Một hồ sơ có nhiều lần thanh toán hoặc nhiều khoản hoàn có thể cần vài lượt tra cứu mới đủ thông tin. Với Code Mode, agent sinh mã để gom các lượt đó và chỉ trả về phần cần dùng. Mã chạy trong môi trường cô lập, được giới hạn thời gian, số lượt gọi và kích thước kết quả, đồng thời chỉ dùng các công cụ đọc đã cấp. Backend giữ thông tin xác thực và quyền chi tiền. Có thể dùng nhóm hồ sơ này để so Code Mode với gọi MCP trực tiếp. [Anthropic — Code execution with MCP](https://www.anthropic.com/research/code-execution-with-mcp)

## Kiểm tra trên website trước khi triển khai

- Xác định nơi lưu từng dòng hàng, giá sau khuyến mãi, tiền đã thu và trạng thái thanh toán. Kiểm tra một đơn đã thanh toán và một đơn thu tiền khi giao hàng nếu website hỗ trợ.
- Xác định vai trò nào tra đơn, kiểm hàng, duyệt số tiền và xác nhận đã chi. Kiểm tra website đã có vai trò tương ứng hay cần bổ sung.
- Xác định cổng thanh toán hiện tại và khả năng tra cứu giao dịch. Nếu website phục vụ đồ án bằng thanh toán giả lập, ghi rõ kết quả giả lập trong cả màn hình vận hành và kịch bản demo.
- Xác định cách lưu hồ sơ, lịch sử và phiên bản chính sách. Chốt đường dẫn API và ánh xạ trạng thái sau khi đọc source của website.
