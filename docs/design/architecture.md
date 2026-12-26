# Kiến trúc và thiết kế tích hợp AI

> Tài liệu này theo bản D3 và chưa được cập nhật. Bản đang dùng: [Kiến trúc](https://github.com/thanhhau15112000-dev/impossible/blob/staging/docs/design/architecture.md).

```mermaid
flowchart LR
  U[Nhân viên] --> UI[Chat nội bộ trong Odoo]
  KH[Cổng khách hàng] --> C[Service của module refund_agent]
  UI --> C
  C --> ORM[(Odoo ORM và quyền truy cập)]
  C <--> LLM[OpenAI hoặc Claude API]
  C --> PAY[Chứng từ hoàn mô phỏng trong Odoo]
```

| Thành phần | Trách nhiệm |
|---|---|
| Giao diện nhân viên | Hiện đề xuất, cảnh báo và cho nhân viên xác nhận dữ liệu trước khi yêu cầu tạo hồ sơ. |
| Controller/Service | Xác thực người dùng, kiểm dữ liệu bắt buộc và quyền trước khi gọi các công cụ trong module. |
| Odoo ORM và quy tắc Python | Đối chiếu đơn, lưu hồ sơ, xác minh OTP, tính tiền và áp điều kiện duyệt. |
| Mô hình AI | Hiểu yêu cầu và gợi ý. Odoo kiểm tra dữ liệu trả về trước khi thực hiện yêu cầu đã xác nhận. |
| Chứng từ hoàn | Ghi nhận một lần hoàn mô phỏng theo phương thức khách chọn. Kế toán xác nhận chứng từ. |

MVP gọi các công cụ Python trực tiếp trong module để dùng cơ chế phân quyền Odoo. Tách công cụ sang MCP là hướng mở rộng.

## Sequence một yêu cầu của nhân viên

```mermaid
sequenceDiagram
  actor NV as Nhân viên
  participant UI as Chat Odoo
  participant S as Service Odoo
  participant L as Mô hình AI
  participant O as Odoo ORM
  NV->>UI: Yêu cầu tra đơn và gợi ý
  UI->>S: Tin nhắn và thông tin đã lọc
  S->>L: Ngữ cảnh và định nghĩa công cụ
  L->>S: tim_don_hang
  S->>O: Kiểm quyền và đọc đơn
  O-->>S: Đơn gốc hoặc lỗi
  alt Có lỗi hoặc thiếu dữ kiện
    S-->>UI: Báo ngay cho nhân viên, dừng thao tác
  else Dữ liệu hợp lệ
    S-->>UI: Trả gợi ý để nhân viên kiểm tra
    NV->>UI: Xác nhận dữ liệu và yêu cầu tạo hồ sơ
    UI->>S: Yêu cầu tạo đã xác nhận
    S->>O: tao_nhap_ho_so sau khi kiểm quyền và trường bắt buộc
    O-->>UI: Mã hồ sơ hoặc cảnh báo
  end
```

OTP và thông tin liên hệ dùng cho xác minh được giữ trong Odoo. Mô hình AI nhận ngữ cảnh đã lọc. Luồng chat trực tiếp cho khách nằm ngoài phạm vi MVP.
