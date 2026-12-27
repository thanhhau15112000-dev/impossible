# Project Brief: Retail Refund Agent

## Tổng quan

Retail Refund Agent là module `refund_agent` chạy trên Odoo 19 Community, có agent AI giúp nhân viên cửa hàng xử lý các yêu cầu sau bán hàng: trả hàng hoàn tiền, đổi sản phẩm, bảo hành và trả lời câu hỏi về chính sách. Module phục vụ một cửa hàng bán lẻ đồ công nghệ, bán cả qua website lẫn tại quầy.

## Người dùng

Người dùng chính là **nhân viên chăm sóc khách hàng và nhân viên quầy**. Ngoài ra còn có **nhân viên kho** kiểm hàng trả, **trưởng ca và quản lý** xét phương án hoàn theo ngưỡng của cửa hàng, **kế toán** xác nhận chứng từ chi, và **khách hàng** gửi yêu cầu, xác nhận phương án trên cổng khách hàng của Odoo.

## Vấn đề

Khi khách trả một món trong đơn có nhiều món, nhân viên cần biết giá khách thực trả cho món đó sau giảm giá, kết quả kiểm tra sản phẩm, và tiền đã chi cho khách chưa. Ba thông tin này nằm ở ba nơi khác nhau, nên mỗi lần khách hỏi tiến độ, nhân viên phải hỏi lại quầy, kho và kế toán. Thêm vào đó, chính sách đổi trả có nhiều trường hợp (hàng lỗi, hàng đổi ý, hàng đặc thù, thiếu phụ kiện), nên mỗi nhân viên dễ áp dụng một kiểu.

## Mục tiêu

- Mỗi yêu cầu có một hồ sơ chung, gắn với đúng các dòng hàng khách muốn trả trên một đơn.
- Số tiền hoàn được tính giống nhau cho mọi hồ sơ, theo phiên bản chính sách cửa hàng đã duyệt và có hiệu lực lúc khách mua.
- Người duyệt thấy đủ căn cứ, phép tính và cảnh báo trên một màn hình trước khi quyết định. Mọi khoản hoàn đều do người có quyền duyệt.
- Hồ sơ (Ticket) chỉ chuyển sang "Đã hoàn tiền" khi khoản chi mô phỏng được xác nhận thành công.

## Đóng góp của chatbot

Agent đọc yêu cầu của khách và hiểu khách muốn gì. Sau đó agent tìm đơn hàng, gợi ý một trong năm hướng xử lý (hoàn tiền, đổi, bảo hành hoặc sửa chữa, tư vấn, chuyển nhân viên), tra chính sách và giải thích đề xuất cho nhân viên kèm nguồn. Agent cũng trả lời nhân viên khi họ hỏi về chính sách. Agent không tính tiền và không duyệt. Số tiền do code Python trong module tính, còn việc duyệt do người có quyền thực hiện.

## Kết quả mong đợi

Demo chạy trọn ca chính: khách trả con chuột 400.000đ trong đơn gồm laptop và chuột, kho kiểm hàng, khách xác nhận, người có quyền duyệt và hệ thống ghi nhận đúng một lần chi mô phỏng. Ngoài ca chính, sản phẩm được kiểm bằng 22 ca nghiệm thu. Chi tiết ở [Nghiệm thu và demo](../testing/test-strategy.md).

## Phạm vi

| Trong phạm vi | Ngoài phạm vi và lý do |
|---|---|
| Trả hàng hoàn tiền cho đơn online và đơn tại quầy, một hoặc nhiều món trong đơn | Đơn từ sàn thương mại điện tử như Shopee, vì phải theo quy trình tranh chấp của sàn |
| Phân loại yêu cầu, gợi ý đổi sản phẩm và chuyển bảo hành | Tự động tạo đơn đổi hàng và hủy đơn; agent chỉ gợi ý, nhân viên thao tác |
| Tính tiền theo giá thực trả, khấu trừ theo chính sách, chống chi trùng | Agent tự duyệt hoặc tự chi tiền |
| Khách xác nhận phương án, người có quyền duyệt từng khoản hoàn | Chi tiền thật qua ngân hàng; demo dùng chứng từ mô phỏng trong Odoo |
| Đọc mã đơn từ ảnh hóa đơn, nhập tay khi ảnh lỗi | Trả hàng tại chi nhánh khác |

## Liên hệ với yêu cầu chính thức của mentor

| Yêu cầu (slide 7) | Cách nhóm đáp ứng |
|---|---|
| Chatbot nằm trong custom module Odoo Community cài đặt được | Module `refund_agent` cho Odoo 19 CE |
| Python, Odoo 19, OpenAI hoặc Claude API | Python 3.12; chọn provider sau POC2 và POC3 ([feasibility-poc.md](../research/feasibility-poc.md)) |
| Module phục vụ một nghiệp vụ cụ thể | Nghiệp vụ đổi trả và hoàn tiền sau bán hàng |
| Không commit API key | Key đọc từ biến môi trường, mẫu trong `.env.example` |
