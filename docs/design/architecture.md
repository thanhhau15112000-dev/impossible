# Kiến trúc và thiết kế tích hợp AI
```mermaid
flowchart LR
  U[Khách / Nhân viên] --> UI[Chat UI trong Odoo]
  UI --> C[Controller/Service module refund_agent]
  C --> ORM[(Odoo ORM + quyền: refund.case, sale, account, stock)]
  C <--> LLM[AI Provider - không tin cậy]
  C --> PAY[Chứng từ chi mô phỏng trong Odoo]
```
| Thành phần | Trách nhiệm | Ghi chú |
|---|---|---|
| Chat UI | Nhận tin nhắn, hiển thị đề xuất, nút xác nhận | |
| Controller/Service | Giữ state hội thoại, gọi LLM, chạy tool, **validate tham số + quyền** | Tin cậy |
| Odoo ORM | Lưu dữ liệu, áp access rights/record rules | Chạy với quyền user hiện tại |
| LLM | Hiểu ý định, chọn tool, soạn đề xuất | Output không tin cậy, chỉ đề xuất |
| Chứng từ chi | Hóa đơn điều chỉnh giảm, phiếu chi hoặc đơn POS trả hàng; mỗi hồ sơ chỉ một chứng từ | Mô phỏng trong Odoo, không chuyển tiền thật |

Xác thực: đăng nhập Odoo. Phân quyền: nhóm Odoo + record rule (khách chỉ thấy đơn của mình). Validate: service trước mọi tool call và trước khi ghi.
Trade-off: MCP tách riêng (dễ thay agent) vs gọi hàm trực tiếp trong Odoo (đơn giản, dùng sẵn quyền). Đề xuất MVP: gọi trực tiếp; MCP để sau.

## Sequence 1 request
```mermaid
sequenceDiagram
  actor K as Khách
  participant UI as Chat UI
  participant S as Service Odoo
  participant L as LLM
  participant O as ORM + quyền
  K->>UI: "Chuột trả rồi sao chưa có tiền?"
  UI->>S: tin nhắn + session
  S->>L: prompt + context + tool definitions
  L->>S: tool call find_cases_by_order(order)
  S->>S: validate tham số + quyền
  S->>O: đọc với quyền khách
  O-->>S: hồ sơ hoặc lỗi quyền
  S->>L: kết quả tool
  L-->>S: câu trả lời
  S-->>UI: trả lời (lỗi/timeout thì fallback: "nhân viên sẽ liên hệ")
```
Ghi dữ liệu (tạo hồ sơ, đề xuất): bot phải hỏi xác nhận trước; duyệt và chi **không bao giờ** đi qua LLM.
Gửi cho AI: mã hồ sơ, món, SL, giá, trạng thái, điều khoản. Không gửi: key, số tài khoản, thông tin đăng nhập.
