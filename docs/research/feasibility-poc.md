# Feasibility & POC
Không ghi "đã xác nhận" khi chưa chạy (slide 14).

| # | Câu hỏi | Giả thuyết | Thí nghiệm | Bằng chứng | Kết luận |
|---|---|---|---|---|---|
| POC1 | Odoo 19 CE có đủ dữ liệu giá thực trả từng dòng và tạo credit note theo dòng không? | Có, qua sale.order.line + credit note | Tạo đơn laptop + chuột có giảm giá, trả chuột, tạo credit note | Script nạp dữ liệu tạo được 15 hóa đơn điều chỉnh giảm chỉ cho đúng dòng hàng trả, bằng wizard `account.move.reversal` (13/12/2026). Giá thực trả lưu ở `price_unit` của dòng | Đạt phần hóa đơn. Còn phải thử trên giao diện và với dòng giảm giá của `sale_loyalty` |
| POC2 | Model chọn có gọi tool và trả JSON đúng schema ổn định không? | ≥ 9/10 lần đúng | Chạy 10 hồ sơ giả lập, đo đúng schema, thời gian, token | (chưa chạy) | |
| POC3 | Gọi AI từ module Odoo (controller Python) chạy được, key đọc từ env? | Được | Controller gọi API, trả lời 1 câu | (chưa chạy) | |
| POC4 | Hệ thống có tránh hoàn hai lần cho cùng một phần tiền khi xử lý đồng thời không? | Gửi lại cùng yêu cầu sẽ dùng kết quả đã ghi nhận. Hai hồ sơ khác nhau cùng xin hoàn cho một dòng hàng chỉ được xử lý trong phạm vi số lượng và tiền còn được hoàn | Ca A: gửi lại cùng một yêu cầu, đối chiếu chứng từ trả về. Ca B: tạo hai hồ sơ cùng xin hoàn cho cùng phần tiền và xử lý đồng thời, kiểm tra chỉ ghi nhận một lần hoàn và hồ sơ còn lại có lý do rõ ràng | Chưa chạy | Chờ kết quả cả hai ca |
| POC5 | Nạp dữ liệu mẫu vào Odoo 19 bằng script | 300 đơn + lịch sử hoàn vào được | Chạy `tools/import_odoo.py` trên database mới | 189 đơn online, 111 đơn POS, 21 lần hoàn được tạo trong khoảng 2 phút trên Odoo 19 CE có gói kế toán Việt Nam (13/12/2026) | Đạt |
