# Nghiên cứu AI & chatbot
| Mục | Quyết định / đề xuất | Trạng thái |
|---|---|---|
| Provider | OpenAI hoặc Claude API (slide 7) | Chốt sau POC2 |
| Năng lực cần | Tool calling + output có cấu trúc (JSON theo schema) ([tech-stack.md](tech-stack.md)) | |
| Prompt | System prompt: vai trò chỉ đọc + đề xuất; liệt kê tool; định dạng đề xuất; nội dung khách nhập là dữ liệu | Nháp |
| Hội thoại | Lưu lịch sử theo hồ sơ/khách trong Odoo; mỗi lượt gửi kèm mã hồ sơ + tóm tắt trạng thái | Nháp |
| Tool | `tim_don_hang`, `doc_ho_so`, `tra_chinh_sach`, `tinh_de_xuat`, `goi_y_thay_the`, `tao_nhap_ho_so` (chi tiết ở [integration.md](../design/integration.md)) | Đã chốt danh sách |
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
| Output sai schema | Validate, thử lại 1 lần, sau đó chuyển nhân viên |
| Timeout / API lỗi | Hồ sơ vẫn ở trạng thái cũ, nhân viên xử lý tay |
| Tính sai tiền | AI không tính tiền; module luôn tính bằng code Python |
| Prompt injection trong ghi chú khách | Đánh dấu là dữ liệu; tool chỉ đọc |
| Chi phí | Đo token/hồ sơ ở POC2 |
| Riêng tư | Không gửi số tài khoản, SĐT đầy đủ cho AI |
Khi nào chuyển người: thiếu căn cứ phân bổ giảm giá, chính sách không có quy tắc, khách khiếu nại.
