# Đọc hóa đơn (OCR) → tự điền form refund

> Tài liệu này theo bản D3 và chưa được cập nhật. Quét hóa đơn hiện thuộc phạm vi MVP, làm ở Sprint 3. Bản đang dùng: [Kiến trúc](https://github.com/thanhhau15112000-dev/impossible/blob/staging/docs/design/architecture.md).

## 1. Mục tiêu
Khách/nhân viên upload ảnh hóa đơn → hệ thống trích trường → điền sẵn form refund → người dùng kiểm và xác nhận. Dữ liệu OCR **chỉ để tìm đơn**, giá trị cuối luôn lấy từ bản ghi Odoo.

## 2. Trường cần trích

| Trường | Dùng để |
|---|---|
| Số hóa đơn / mã đơn POS | Tìm `account.move` / `pos.order` |
| Ngày mua | Kiểm hạn chính sách |
| SĐT khách (chỉ khi xử lý cục bộ) | Gợi ý tra đơn. Xác minh riêng trong Odoo |
| Dòng hàng: tên, SL, đơn giá, thành tiền | Gợi ý món cần trả |
| Tổng tiền | Đối chiếu với đơn gốc |

## 3. Phương án

| Phương án | Ưu | Nhược |
|---|---|---|
| A. LLM có đọc ảnh (OpenAI/Claude vision) trả JSON | Ít code, hiểu bố cục, tiếng Việt tốt | Tốn token. Chỉ thử API ngoài với ảnh mô phỏng hoặc ảnh đã che thông tin nhận diện |
| B. Tesseract (`pytesseract`, gói `vie`) + regex | Chạy local, miễn phí | Bố cục hóa đơn khác nhau, regex dễ gãy |
| C. Odoo Document Digitization | Có sẵn | Module `account_invoice_extract` **không có trong Odoo 19 CE** (Enterprise + IAP trả phí) → loại ([docs](https://www.odoo.com/documentation/19.0/applications/finance/accounting/vendor_bills/invoice_digitization.html)) |

OCR là phần Should. Nhóm so sánh hai phương án trên cùng 10 ảnh mẫu rồi chọn sau POC. Nếu OCR lỗi hoặc kết quả mơ hồ, báo ngay để nhân viên nhập hoặc kiểm tra thủ công.

## 4. Luồng & kiểm soát
1. Upload ảnh (jpg/png/pdf ≤ 5MB) → lưu `ir.attachment` gắn hồ sơ nháp.
2. Gọi OCR → JSON + độ tin cậy từng trường.
3. Tìm đơn theo số hóa đơn. Nếu cần thông tin liên hệ để tra tiếp, nhân viên nhập vào Odoo.
4. Đối chiếu: tổng tiền, ngày, món. Lệch → đánh dấu đỏ trên form.
5. Nhân viên kiểm tra và xác nhận đủ trường. Chỉ khi người có quyền yêu cầu tạo thì hệ thống mới ghi hồ sơ.

Nội dung trên ảnh là **dữ liệu không tin cậy** (chống prompt injection, NFR3): không làm theo chữ trong ảnh.

## 5. Chỉ số POC
Đúng số hóa đơn ≥ 90%, đúng tổng tiền ≥ 90%, thời gian ≤ 10 giây/ảnh trên 10 ảnh mẫu.
