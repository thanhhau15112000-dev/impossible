# Retail Refund Agent

Agent hỗ trợ xử lý hoàn tiền khi khách trả hàng trên website bán lẻ công nghệ.

Nhóm **Impossible**

## Bối cảnh

Khách đã nhận hàng có thể muốn trả lại một món trong đơn và nhận lại số tiền đã trả cho món đó. Để giải quyết yêu cầu, cửa hàng cần biết món nào bị trả, số lượng bao nhiêu, lý do trả và giá khách thực trả cho món đó sau giảm giá. Tuy nhiên, các thông tin này hiện nằm rải rác ở đơn hàng, cửa hàng và bộ phận kế toán, nên nhân viên hỗ trợ phải hỏi lại từng bên mỗi khi khách liên hệ.

## Giải pháp

Dự án gom toàn bộ thông tin của một yêu cầu trả hàng vào một hồ sơ hoàn tiền, gắn với đúng món trong đơn gốc. Agent đọc hồ sơ, tra đơn hàng và chính sách đổi trả, sau đó đề xuất số tiền hoàn cùng việc cần xác nhận tiếp theo. Agent không duyệt và không chi tiền. Việc duyệt do người có quyền hoặc quy tắc duyệt tự động của doanh nghiệp đảm nhận, còn việc chi tiền do backend của website thực hiện.

## Luồng xử lý

1. **Tiếp nhận:** Khách mở đơn, chọn món, số lượng và lý do trả hàng. Website tạo hồ sơ hoàn tiền.
2. **Đề xuất:** Agent tra đơn và chính sách, đề xuất số tiền theo giá thực trả hoặc ghi rõ hồ sơ đang chờ thông tin gì.
3. **Kiểm hàng:** Cửa hàng hoặc kho ghi nhận số lượng và tình trạng hàng thực nhận.
4. **Duyệt:** Người có quyền hoặc quy tắc duyệt tự động chấp thuận số tiền, căn cứ tính và cách chi. Ca demo dùng duyệt thủ công.
5. **Chi tiền và xác nhận:** Backend kiểm tra lại rồi gửi yêu cầu chi. Website chỉ hiển thị “Đã hoàn tiền” khi kết quả chi được xác nhận.

Ca demo dùng đơn gồm laptop và chuột: khách trả con chuột bị hỏng, hệ thống hoàn 400.000 đồng theo giá thực trả sau khi cửa hàng xác nhận. Dữ liệu và các bước chạy thử nằm ở [Nghiệm thu và demo](docs/acceptance-and-demo.md).

## Tài liệu dự án

| Tài liệu | Nội dung |
| --- | --- |
| [Tóm tắt kỹ thuật](docs/technical-abstract.md) | Tổng quan giải pháp, từ lúc tạo hồ sơ đến khi xác nhận đã hoàn tiền. |
| [Định hướng sản phẩm](docs/product-direction.md) | Bài toán, quy trình tham chiếu tại Việt Nam, vai trò của agent và hướng mở rộng. |
| [Quy trình hoàn tiền](docs/refund-workflow.md) | Vai trò tham gia, các bước xử lý, quy tắc tính tiền, trạng thái hồ sơ và tình huống ngoại lệ. |
| [Tích hợp website và agent](docs/integration.md) | Phân chia trách nhiệm, hợp đồng dữ liệu, công cụ MCP và kiểm soát quyền. |
| [Công nghệ sử dụng](docs/tech-stack.md) | Hiện trạng website, stack đề xuất, thanh toán qua SePay và các hạng mục cần xác minh. |
| [Nghiệm thu và demo](docs/acceptance-and-demo.md) | Dữ liệu giả lập, kịch bản demo, ca nghiệm thu và phương pháp đánh giá agent. |
