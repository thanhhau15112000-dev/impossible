# Tích hợp website và agent

## Trách nhiệm của hai hệ thống

Website giữ dữ liệu đơn hàng, quyền của khách và nhân viên, hồ sơ hoàn tiền và lịch sử phê duyệt. Website cũng lưu kết quả hoàn đã xác minh với hệ thống thanh toán hoặc người có quyền xác nhận chứng từ chi. Agent Python nhận mã hồ sơ từ website, lấy thông tin qua các công cụ được cấp quyền và trả về đề xuất có cấu trúc. Nhân viên xem đề xuất ngay tại hồ sơ.

Luồng đề xuất đi theo thứ tự sau.

1. Website tạo hồ sơ và chuyển mã hồ sơ cùng ngữ cảnh quyền truy cập cho dịch vụ agent.
2. Agent gọi các công cụ MCP để lấy yêu cầu, dữ liệu đơn và chính sách. Website hoặc dịch vụ nghiệp vụ kiểm tra phạm vi truy cập trên từng cuộc gọi.
3. Agent trả về đề xuất. Website kiểm tra cấu trúc và ghi đề xuất vào đúng hồ sơ. Nếu hồ sơ đã thay đổi trong khi agent chạy, website yêu cầu đánh giá lại trên phiên bản mới.
4. Khi hồ sơ đủ điều kiện, người có quyền duyệt hoặc quy tắc doanh nghiệp chuyển hồ sơ sang bước thực hiện. Backend kiểm tra lại dữ liệu, thực hiện theo kênh đã chọn và cập nhật kết quả.

## Hợp đồng dữ liệu đề xuất

| Dữ liệu | Trường cần có |
| --- | --- |
| Hồ sơ | Mã hồ sơ, phiên bản hồ sơ, mã đơn, món và số lượng yêu cầu trả, lý do, tham chiếu bằng chứng, trạng thái và việc đang chờ |
| Đơn và thanh toán | Mã từng dòng hàng, số lượng mua, đơn giá thực trả sau giảm giá, số tiền thực thu và tiền tệ, mã giao dịch, lịch sử hoàn và số tiền đang xử lý |
| Đề xuất | Hướng xử lý, các dòng hàng liên quan, số tiền dự kiến nếu tính được, phiên bản và điều khoản chính sách, tham chiếu dữ liệu, thông tin còn thiếu, bản nháp phản hồi |
| Phê duyệt và thực hiện | Người hoặc quy tắc duyệt, thời điểm, dữ liệu đã duyệt, mã thao tác, phương thức hoàn, trạng thái và tham chiếu bằng chứng kết quả |

Tool tra cứu đề xuất gồm `get_refund_case`, `get_order_payment_summary` và `get_refund_policy`. Tool cần trả lỗi rõ khi dữ liệu thiếu, người gọi thiếu quyền hoặc nguồn tạm thời gián đoạn. Quyền truy cập do dịch vụ xác thực và kiểm tra. Nội dung khách nhập, ảnh đính kèm và dữ liệu văn bản trả về từ các hệ thống được xử lý như dữ liệu đầu vào. Nhật ký chẩn đoán chỉ giữ thông tin cần thiết để truy vết, còn thông tin nhận tiền nằm trong luồng xử lý của website.

## Python, MCP và Code Mode

Repo `impossible` dự kiến dùng Python 3.12, `uv`, một package trong `src/` và bộ kiểm thử với pytest. Phiên bản SDK được chốt sau khi kiểm tra khả năng kết nối giữa client và server. Khi phát triển local có thể dùng MCP qua `stdio`. Nếu cần triển khai MCP thành dịch vụ dùng chung, đánh giá Streamable HTTP cùng cơ chế xác thực của hệ thống. [MCP Python SDK](https://py.sdk.modelcontextprotocol.io/) · [MCP Transports](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports) · [uv — Cấu trúc dự án](https://docs.astral.sh/uv/concepts/projects/layout/)

Code Mode là cách cho agent sinh mã để kết hợp nhiều lượt tra cứu. Thử nghiệm nên giới hạn ở các công cụ đọc được cấp phép và chạy trong môi trường cô lập, có giới hạn thời gian, số lượt gọi và kích thước dữ liệu trả về. Backend giữ thông tin xác thực và quyền thực thi khoản hoàn. So sánh Code Mode với gọi MCP trực tiếp khi gặp hồ sơ có nhiều lần thanh toán hoặc nhiều lần hoàn. [Anthropic — Code execution with MCP](https://www.anthropic.com/research/code-execution-with-mcp)

## Kiểm tra trên website trước khi triển khai

- Xác định nơi lưu từng dòng hàng, giá sau khuyến mãi, tiền đã thu và trạng thái thanh toán. Kiểm tra một đơn đã thanh toán và một đơn thu tiền khi giao hàng nếu website hỗ trợ.
- Xác định vai trò nào tra đơn, kiểm hàng, duyệt số tiền và xác nhận đã chi. Kiểm tra website đã có vai trò tương ứng hay cần bổ sung.
- Xác định cổng thanh toán hiện tại và khả năng tra cứu giao dịch. Nếu website phục vụ đồ án bằng thanh toán giả lập, ghi rõ kết quả giả lập trong cả màn hình vận hành và kịch bản demo.
- Xác định cách lưu hồ sơ, lịch sử và phiên bản chính sách. Chốt đường dẫn API và ánh xạ trạng thái sau khi đọc source của website.
