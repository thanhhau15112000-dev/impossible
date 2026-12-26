# Module Odoo 19 CE dùng cho flow refund

> Tài liệu này theo bản D3. Quy tắc tự duyệt trong bản đó không còn áp dụng, mọi khoản hoàn đều do người có quyền duyệt. Bản đang dùng: [Kiến trúc](https://github.com/thanhhau15112000-dev/impossible/blob/staging/docs/design/architecture.md).

Căn cứ: kiểm `addons/<module>/__manifest__.py` trên nhánh 19.0 của github.com/odoo/odoo (11/12/2026). "Không có trong CE" = file không tồn tại ở repo Community.

| Bước flow | Module CE (tên kỹ thuật) | Dùng gì sẵn có | Phần nhóm tự làm |
|---|---|---|---|
| Đơn online | Sales `sale_management`, eCommerce `website_sale`, Customer Portal `portal` | Đơn hàng, khách xem đơn trên portal | Nút/form "Trả hàng" trên portal |
| Đơn tại quầy | Point of Sale `point_of_sale`, `pos_sale` | `pos.order` có `is_refund`, `refunded_order_id` | Liên kết đơn POS vào `refund.case` |
| Hóa đơn, credit note | Invoicing `account`, `l10n_vn` | Wizard `account.move.reversal` tạo credit note | Gọi wizard khi hồ sơ Đã duyệt |
| Thanh toán / chi hoàn | `account_payment`, `payment_custom` | Payment, đối soát | Ghi một lần hoàn mô phỏng và lưu các chứng từ theo phương thức đã xác nhận |
| Nhận hàng trả | Inventory `stock`, `sale_stock`, `stock_account` | Wizard `stock.return.picking` | Kho xác nhận tình trạng → hồ sơ |
| Sửa chữa / bảo hành | Repairs `repair` | Lệnh sửa chữa | Nhãn `repair` → gợi ý/tạo lệnh sửa |
| Khuyến mãi | `sale_loyalty`, `pos_loyalty` | Mã giảm giá | Phân bổ giảm theo dòng (BR2) |
| Chatter, thông báo | Discuss `mail`, `sms` | Chatter, activity, gửi tin | Ghi log sửa hồ sơ |
| Chat với khách | Live Chat `im_livechat`, `website_livechat` | Cửa sổ chat website | Nối bot (Could) |
| Quy tắc tự động | Automation Rules `base_automation` | Trigger khi đổi trạng thái | Có thể dùng, nhưng A1–A7 viết Python để test |
| Form ticket | Website `website`, CRM `website_crm`, Project `project` | Form liên hệ → lead/task | Form ticket riêng trong module (nhẹ hơn) |

## Không có trong CE 19 (Enterprise) → phải tự làm trong `refund_agent`

| Module EE | Thay thế |
|---|---|
| Helpdesk `helpdesk` | Model ticket + phân loại trong module |
| Document Digitization `account_invoice_extract` | OCR riêng (ocr-hoa-don.md) |
| Knowledge `knowledge` | Model `refund.policy` |
| Approvals `approvals` | Trạng thái + quyền người duyệt trong `refund.case` |
| AI `ai` | Gọi API OpenAI/Claude từ service |
| Documents `documents` | `ir.attachment` gắn hồ sơ |

`depends` đề xuất cho manifest: `sale_management, sale_stock, point_of_sale, account, stock, portal, mail`. Thêm `repair`, `im_livechat` khi làm tới tính năng tương ứng (giữ module nhẹ).
