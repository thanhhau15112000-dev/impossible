# Agent hậu mãi cho nhà bán lẻ công nghệ

Dự án tích hợp một agent Python vào website bán đồ công nghệ có sẵn để xử lý yêu cầu hoàn tiền. Website quản lý đơn hàng và hồ sơ hoàn tiền. Agent đọc yêu cầu của khách, đối chiếu dữ liệu qua các công cụ MCP và chuẩn bị phương án để nhân viên xử lý. Khi có kết quả thanh toán, khách có thể theo dõi ngay trên website.

Ca minh họa xuyên suốt là khách mua laptop và chuột cùng đơn, sau đó trả riêng chuột bị lỗi. Hồ sơ đi từ lúc khách gửi yêu cầu, qua bước kiểm tra hàng và duyệt số tiền, đến lúc hệ thống ghi nhận kết quả hoàn tiền.

## Tài liệu

1. [Định hướng sản phẩm](docs/product-direction.md) giải thích bài toán, nghiệp vụ tham chiếu tại Việt Nam và hướng mở rộng trong ngành bán lẻ công nghệ.
2. [Quy trình hoàn tiền](docs/refund-workflow.md) trình bày các bước, quyền quyết định và cách xử lý ngoại lệ.
3. [Tích hợp website và agent](docs/integration.md) mô tả trách nhiệm của từng hệ thống, hợp đồng dữ liệu đề xuất và phạm vi Code Mode.
4. [Nghiệm thu và demo](docs/acceptance-and-demo.md) cung cấp dữ liệu giả lập, kịch bản trình diễn và tiêu chí đánh giá.

Bộ tài liệu mô tả thiết kế đề xuất. Cấu trúc đơn hàng, quyền nội bộ và phương thức thanh toán của website hiện có cần được xác minh trước khi triển khai.
