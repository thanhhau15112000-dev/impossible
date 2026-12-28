# Nghiên cứu AI & chatbot

> Tài liệu này theo bản D3 và chưa được cập nhật. Bản đang dùng: [Agent và công cụ](https://github.com/thanhhau15112000-dev/impossible/blob/staging/docs/integration.md).

| Mục | Quyết định / đề xuất | Trạng thái |
|---|---|---|
| Provider | OpenAI hoặc Claude API (slide 7) | Chốt sau POC2 |
| Năng lực cần | Tool calling + output có cấu trúc (JSON theo schema) ([tech-stack.md](tech-stack.md)) | |
| Prompt | Hỗ trợ tra cứu và đề xuất. Công cụ tạo hồ sơ chỉ được gọi theo yêu cầu đã xác nhận của nhân viên. Nội dung khách nhập được xử lý như dữ liệu | Nháp |
| Hội thoại | Lưu lịch sử theo hồ sơ/khách trong Odoo; mỗi lượt gửi kèm mã hồ sơ + tóm tắt trạng thái | Nháp |
| Tool | `tim_don_hang`, `doc_ho_so`, `tra_chinh_sach`, `tinh_de_xuat`, `goi_y_thay_the`, `tao_nhap_ho_so` (chi tiết ở [integration.md](../design/integration.md)) | Danh sách dự kiến để thử với POC |
| Kết nối tool | Gọi hàm Python trực tiếp trong module Odoo; tách ra máy chủ MCP để sau | Đã chọn cho MVP |

## Việc nào cần LLM, việc nào không
| LLM | Python/Odoo cố định |
|---|---|
| Hiểu câu hỏi khách, chọn tool | Kiểm quyền, kiểm chủ đơn |
| Soạn đề xuất có giải thích, soạn phản hồi | Tính tiền, phân bổ giảm giá, trần hoàn |
| Liệt kê thông tin còn thiếu | Đổi trạng thái, tính tiền, tạo chứng từ chi |

## Giới hạn và xử lý lỗi
| Rủi ro | Xử lý |
|---|---|
| Output sai schema hoặc thiếu dữ liệu | Dừng và báo ngay cho nhân viên. Nhân viên chọn bước xử lý tiếp theo |
| Timeout / API lỗi | Báo ngay cho nhân viên và giữ trạng thái hồ sơ để xử lý tay |
| Tính sai tiền | AI không tính tiền; module luôn tính bằng code Python |
| Nội dung đáng ngờ trong ghi chú khách | Xử lý như dữ liệu và chuyển nhân viên kiểm tra. Lệnh ghi yêu cầu xác nhận trực tiếp của nhân viên |
| Chi phí | Đo token/hồ sơ ở POC2 |
| Riêng tư | Xử lý OTP và thông tin liên hệ trong Odoo. Chỉ gửi đầu vào đã che thông tin nhận diện cho AI |
Khi nào chuyển người: thiếu căn cứ phân bổ giảm giá, chính sách không có quy tắc, khách khiếu nại.
