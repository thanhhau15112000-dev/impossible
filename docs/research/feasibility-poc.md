# Feasibility & POC

> Tài liệu này theo bản D3 và chưa được cập nhật. Bản đang dùng: [Kiến trúc](https://github.com/thanhhau15112000-dev/impossible/blob/staging/docs/design/architecture.md).

POC dùng dữ liệu do nhóm sinh để kiểm tra khả năng kỹ thuật. Bảng phân biệt kết quả ghi nhận trong bàn giao, bằng chứng đang có và thử nghiệm chưa chạy.

| # | Câu hỏi | Giả thuyết | Thí nghiệm | Bằng chứng | Kết luận |
|---|---|---|---|---|---|
| POC1 | Odoo 19 CE có đủ dữ liệu giá thực trả từng dòng và tạo credit note theo dòng không? | Có, qua sale.order.line + credit note | Tạo đơn laptop + chuột có giảm giá, trả chuột, tạo credit note | Theo bàn giao, wizard `account.move.reversal` tạo 15 hóa đơn điều chỉnh giảm trên database thử với dữ liệu mô phỏng. Script nạp giá sau giảm vào `price_unit`. Repo chưa đính kèm log | Bằng chứng hiện tại giới hạn ở cách nạp giá của bộ mẫu. Còn cần thử với giảm giá `sale_loyalty` và đối chiếu chứng từ |
| POC2 | Model chọn có gọi tool và trả JSON đúng schema ổn định không? | ≥ 9/10 lần đúng | Chạy 10 hồ sơ giả lập, đo đúng schema, thời gian, token | (chưa chạy) | |
| POC3 | Gọi AI từ module Odoo (controller Python) chạy được, key đọc từ env? | Được | Controller gọi API, trả lời 1 câu | (chưa chạy) | |
| POC4 | Hệ thống có tránh hoàn hai lần cho cùng một phần tiền khi xử lý đồng thời không? | Gửi lại cùng yêu cầu sẽ dùng kết quả đã ghi nhận. Hai hồ sơ khác nhau cùng xin hoàn cho một dòng hàng chỉ được xử lý trong phạm vi số lượng và tiền còn được hoàn | Ca A: gửi lại cùng một yêu cầu, đối chiếu chứng từ trả về. Ca B: tạo hai hồ sơ cùng xin hoàn cho cùng phần tiền và xử lý đồng thời, kiểm tra chỉ ghi nhận một lần hoàn và hồ sơ còn lại có lý do rõ ràng | Chưa chạy | Chờ kết quả cả hai ca |
| POC5 | Nạp dữ liệu mẫu vào Odoo 19 bằng script | 300 đơn + lịch sử hoàn vào được | Chạy `tools/import_odoo.py` trên database mới | Theo bàn giao, đã nạp 189 đơn online, 111 đơn POS và 21 lần hoàn mô phỏng trên Odoo 19 CE trong khoảng 2 phút. Repo chưa đính kèm log lần chạy | Ghi nhận kết quả thử theo bàn giao. Cần log để kiểm tra thời gian và tái lập kết quả |
