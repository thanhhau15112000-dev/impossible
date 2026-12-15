---
name: kiss
description: Áp dụng KISS khi thiết kế, triển khai hoặc review addon refund_agent của Impossible trên Odoo 19 Community. Dùng khi cân nhắc phụ thuộc, khả năng tích hợp, nâng cấp và độ ổn định của luồng hoàn tiền.
---

# KISS cho Impossible

Chọn cách đơn giản nhất đáp ứng nghiệp vụ đã duyệt và giữ được tính đúng đắn khi có lỗi. Tôn trọng phạm vi yêu cầu hiện tại, chỉ đọc khi đang review.

## Trước khi chọn giải pháp

- Đọc [nghiệp vụ đã chốt](../../../docs/design/business-baseline.md). Đối chiếu [các mục còn mở](../../../docs/design/business-open-decisions.md) khi quyết định ảnh hưởng quyền, tiền hoặc trạng thái. Không biến đề xuất hoặc số liệu demo thành mặc định áp cho mọi cửa hàng.
- Sản phẩm MVP là addon phát triển riêng và cài vào hệ thống Odoo 19 Community hiện hữu. Ưu tiên model, ORM, quyền và giao diện sẵn có của Odoo. Giữ luồng nghiệp vụ dùng chung cho biểu mẫu và agent.
- Giải quyết nhu cầu hiện tại bằng cấu hình hoặc điểm mở rộng có sẵn trước khi thêm model, addon, thư viện hay dịch vụ. Chỉ thêm khi nêu được tình huống cụ thể chưa xử lý được. App độc lập và kết nối hệ thống ngoài Odoo thuộc giai đoạn sau.

## Kiểm tra phương án

- **Tích hợp.** Nêu module và dữ liệu tối thiểu. Giữ mã nguồn Odoo và ứng dụng của cửa hàng nguyên vẹn khi cài đặt chuẩn. Nếu nguồn tùy chỉnh đổi nghĩa trường hoặc thiếu dữ liệu, chỉ rõ phần cần ánh xạ và chức năng bị ảnh hưởng.
- **Ổn định.** Giữ kiểm quyền, kiểm phiên bản, liên kết dòng gốc, trần tiền và chống hoàn trùng. Nếu thiếu căn cứ, dừng bước liên quan. Nếu AI hoặc bộ đọc hóa đơn gặp lỗi, nhân viên vẫn có đường xử lý thủ công theo cùng quy tắc.
- **Kiểm chứng.** Với thay đổi liên quan, chọn ca cài mới, nâng cấp giữ dữ liệu, chạy cùng addon tùy chỉnh hoặc gửi lại yêu cầu. Dùng môi trường thử nghiệm. Xem [tiêu chí kiến trúc](../../../docs/design/architecture.md) và [hợp đồng nghiệp vụ](../../../docs/design/business-contract.md). Nêu rõ ca đã chạy và phần chưa xác minh.
