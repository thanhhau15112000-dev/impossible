# Kế hoạch buổi 5–19

Bảng dưới là các mốc theo buổi học. Mỗi mốc có đầu ra kiểm tra được và một người chịu trách nhiệm chính. Task chi tiết, người test và tiêu chí hoàn thành nằm trong [Backlog Jira ITCP](https://thanhtanto1208.atlassian.net/jira/software/c/projects/ITCP/boards/34/backlog), từ Epic ITCP-1 đến ITCP-7. Sprint tương ứng xem ở [timeline.md](timeline.md).

| Buổi | Mốc | Đầu ra kiểm được | Người chịu trách nhiệm |
|---|---|---|---|
| 5 | Khung module Odoo 19 cài được, có `.env.example`, CI chạy pytest | Module hiện trong Apps, CI xanh | Hậu |
| 6 | Model hồ sơ hoàn trả, view, phân quyền; import dữ liệu mẫu 300 đơn | Tạo hồ sơ bằng tay được, dữ liệu mẫu có trong Odoo | Quỳnh, Tân |
| 7 | Tạo hồ sơ từ đơn online và đơn tại quầy (FR1, FR9) | Ca SO001 và POS001 tạo được hồ sơ | Quỳnh |
| 8 | Tính tiền theo chính sách đổi trả bằng code, có test | 40 ca trong `refund_cases_expected.csv` khớp kết quả | Tân |
| 9 | Duyệt tự động ca thường dưới 500.000đ (BR7, điều kiện A1–A7) | Ca RC01 tự duyệt, ca 500.000đ trở lên chờ người duyệt | Tân |
| 10 | Công cụ đọc của agent: tìm đơn, đọc hồ sơ, tra chính sách; kiểm quyền | Nhân viên không có quyền bị chặn | Hậu |
| 11 | Gọi LLM, agent đề xuất có căn cứ điều khoản (FR2) | Đề xuất đúng cấu trúc, số tiền do code tính | Hậu |
| 12 | Phân loại yêu cầu (hoàn tiền, đổi, sửa, tư vấn, chuyển người) và hàng đợi nhân viên | Đúng ít nhất 64/80 phiếu mẫu. Mọi ca cần chuyển nhân viên đều vào hàng đợi | Quỳnh, Hậu (**review giữa kỳ**) |
| 13 | OCR hóa đơn giấy để điền sẵn hồ sơ | Ảnh hóa đơn mẫu điền đúng mã đơn | Hậu |
| 14 | Kho xác nhận hàng nhận lại, duyệt, kiểm phiên bản đề xuất (FR3, FR6, FR7) | Demo bước kiểm hàng và duyệt | Quỳnh |
| 15 | Tạo chứng từ chi, chống chi trùng, chi tiền mặt tại quầy (FR8) | Gửi lại cùng yêu cầu và xử lý đồng thời hai hồ sơ cho cùng phần tiền đều chỉ phát sinh một lần hoàn | Tân |
| 16 | Xử lý lỗi AI, phương án dự phòng, chống prompt injection; đánh giá agent | Bảng chỉ số đánh giá | Phong |
| 17 | Chạy lại toàn bộ ca nghiệm thu, sửa lỗi | Test report | Phong, Tân |
| 18 | Hướng dẫn cài đặt từ clone mới, báo cáo, slide | Người ngoài nhóm cài được theo README | Tân |
| 19 | Demo trực tiếp | Demo đủ luồng 7 bước | Cả nhóm |
