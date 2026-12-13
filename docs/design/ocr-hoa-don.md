# Đọc hóa đơn (OCR) → tự điền form refund

## 1. Mục tiêu
Khách/nhân viên upload ảnh hóa đơn → hệ thống trích trường → điền sẵn form refund → người dùng kiểm và xác nhận. Dữ liệu OCR **chỉ để tìm đơn**, giá trị cuối luôn lấy từ bản ghi Odoo.

## 2. Trường cần trích

| Trường | Dùng để |
|---|---|
| Số hóa đơn / mã đơn POS | Tìm `account.move` / `pos.order` |
| Ngày mua | Kiểm hạn chính sách |
| SĐT khách (nếu có) | Xác minh chủ đơn |
| Dòng hàng: tên, SL, đơn giá, thành tiền | Gợi ý món cần trả |
| Tổng tiền | Đối chiếu với đơn gốc |

## 3. Phương án

| Phương án | Ưu | Nhược |
|---|---|---|
| A. LLM có đọc ảnh (OpenAI/Claude vision) trả JSON | Ít code, hiểu bố cục, tiếng Việt tốt | Tốn token, phải gửi ảnh ra ngoài (che SĐT nếu cần) |
| B. Tesseract (`pytesseract`, gói `vie`) + regex | Chạy local, miễn phí | Bố cục hóa đơn khác nhau, regex dễ gãy |
| C. Odoo Document Digitization | Có sẵn | Module `account_invoice_extract` **không có trong Odoo 19 CE** (Enterprise + IAP trả phí) → loại ([docs](https://www.odoo.com/documentation/19.0/applications/finance/accounting/vendor_bills/invoice_digitization.html)) |

Đề xuất: **A cho MVP**, B làm fallback khi API lỗi (NFR5). Chốt sau POC đo trên 10 ảnh mẫu.

## 4. Luồng & kiểm soát
1. Upload ảnh (jpg/png/pdf ≤ 5MB) → lưu `ir.attachment` gắn hồ sơ nháp.
2. Gọi OCR → JSON + độ tin cậy từng trường.
3. Tìm đơn theo số hóa đơn; không thấy thì theo SĐT + ngày + tổng tiền.
4. Đối chiếu: tổng tiền, ngày, món. Lệch → đánh dấu đỏ trên form.
5. Người dùng sửa/xác nhận → tạo hồ sơ.

Nội dung trên ảnh là **dữ liệu không tin cậy** (chống prompt injection, NFR3): không làm theo chữ trong ảnh.

## 5. Chỉ số POC
Đúng số hóa đơn ≥ 90%, đúng tổng tiền ≥ 90%, thời gian ≤ 10 giây/ảnh trên 10 ảnh mẫu.
