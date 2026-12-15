# Kế hoạch buổi 5–16 (6 tuần)

Nhóm làm sản phẩm từ buổi 5 (15/12/2026) đến hết buổi 16 (21/01/2027). Hai buổi 17 và 18 (26/01, 28/01) giữ làm dự phòng, buổi 19 theo lịch chính thức của lớp. Sprint, giờ làm và nghỉ lễ xem [timeline.md](timeline.md). Task chi tiết, người test và tiêu chí hoàn thành nằm trong [Backlog Jira ITCP](https://thanhtanto1208.atlassian.net/jira/software/c/projects/ITCP/boards/34/backlog), từ Epic ITCP-1 đến ITCP-7.

## 1. Mốc theo buổi học

| Buổi | Ngày | Mốc | Đầu ra kiểm được | Người chịu trách nhiệm |
|---|---|---|---|---|
| 5 | 15/12 | Khung module Odoo 19 cài được, có `.env.example`, CI chạy pytest | Module hiện trong Apps, CI xanh | Hậu, Phong |
| 6 | 17/12 | Model hồ sơ hoàn trả và chính sách, view, phân quyền | Tạo hồ sơ bằng tay được | Tân, Quỳnh, Hậu |
| 7 | 22/12 | Nạp dữ liệu mẫu 300 đơn; sửa 5 chỗ lệch nặng giữa docs và code | Dữ liệu mẫu có trong Odoo, có log chạy | Phong, Quỳnh |
| 8 | 24/12 | Tính tiền theo chính sách đổi trả bằng code, có test | 40 ca trong `refund_cases_expected.csv` khớp kết quả | Tân, Phong |
| 9 | 29/12 | Tạo hồ sơ từ đơn online và đơn tại quầy (FR1, FR9) | Ca SO001 và POS001 tạo được hồ sơ | Quỳnh, Hậu |
| 10 | 31/12 | Kiểm hàng và duyệt hoặc từ chối (FR6, FR7) | Demo bước kiểm hàng và duyệt theo quyền | Quỳnh, Tân |
| 11 | 05/01 | Duyệt tự động ca thường dưới 500.000đ (BR7, A1–A7); POC3 gọi AI từ module | Ca RC01 tự duyệt, ca 500.000đ trở lên chờ người duyệt | Tân, Hậu |
| 12 | 07/01 | Test luồng chưa có AI, review Sprint 2 | Luồng hồ sơ, kiểm hàng, duyệt chạy trên dữ liệu mẫu | Phong |
| 13 | 12/01 | Công cụ đọc của agent, gọi LLM, đề xuất có căn cứ (FR2, FR3, FR4, FR10) | Nhân viên không có quyền bị chặn; đề xuất đúng cấu trúc, số tiền do code tính | Hậu, Tân |
| 14 | 14/01 | Giao diện chat tối thiểu, chứng từ chi mô phỏng (FR8 cơ bản) | Ca chuột 400.000đ chạy trọn luồng, kế toán xác nhận chứng từ | Quỳnh, Phong |
| 15 | 19/01 | Chống chi trùng, xử lý lỗi AI, chống prompt injection | Gửi lại cùng yêu cầu và xử lý đồng thời hai hồ sơ cho cùng phần tiền đều chỉ phát sinh một lần hoàn; AI lỗi thì dừng và báo nhân viên | Tân, Hậu, Phong |
| 16 | 21/01 | Chạy lại ca nghiệm thu, test report, README cài từ clone mới, báo cáo, slide demo | Người ngoài nhóm cài được theo README; test report | Cả nhóm |
| 17–18 | 26/01, 28/01 | Dự phòng: sửa lỗi, tập demo | | Cả nhóm |
| 19 | theo lịch chính thức | Demo trực tiếp, giải thích code, nộp báo cáo | Demo đủ luồng 7 bước | Cả nhóm |

## 2. Giờ ước tính theo sprint

Giờ là ước tính ban đầu, nhóm chỉnh lại sau Sprint 1 theo giờ thực tế. Người test khác người làm.

### Sprint 1 (14–27/12): 56h

| Task | Giờ | Người làm |
|---|---|---|
| Khung module cài được, `.env.example`, README cài đặt | 8 | Hậu |
| CI chạy pytest | 3 | Phong |
| Model hồ sơ và dòng hàng (đơn gốc, số lượng, 5 lý do, 9 trạng thái, version) | 7 | Tân |
| Model chính sách, nạp `policy.csv` | 3 | Quỳnh |
| View form, list, search, menu | 6 | Quỳnh |
| Nhóm quyền và record rule | 5 | Hậu |
| Nạp 300 đơn mẫu vào Odoo, ghi log chạy | 6 | Phong |
| Chuyển quy tắc tính tiền vào module | 7 | Tân |
| Test 40 ca tính tiền khớp kết quả mong đợi | 6 | Phong |
| Chốt và sửa 5 chỗ lệch nặng giữa docs và code | 5 | Quỳnh |

### Sprint 2 (28/12–10/01): 40h

| Task | Giờ | Người làm |
|---|---|---|
| Tạo hồ sơ từ đơn online (FR1) | 6 | Quỳnh |
| Tạo hồ sơ từ đơn tại quầy, xác minh email hoặc số điện thoại (FR9) | 6 | Hậu |
| Kiểm hàng, tăng số phiên bản (FR6) | 4 | Quỳnh |
| Duyệt hoặc từ chối theo quyền (FR7) | 5 | Tân |
| Tự duyệt dưới 500.000đ, điều kiện A1–A7 (FR11) | 5 | Tân |
| POC3: gọi AI từ module, khóa đọc từ biến môi trường | 4 | Hậu |
| Test luồng hồ sơ, kiểm hàng, duyệt | 7 | Phong |
| Chuẩn bị 10 hồ sơ giả lập cho POC2 | 3 | Phong |

### Sprint 3 (11–17/01): 28h

| Task | Giờ | Người làm |
|---|---|---|
| Công cụ đọc của agent và kiểm quyền (FR10) | 4 | Hậu |
| Chạy POC2: 10 hồ sơ, đo đúng schema, thời gian, token | 2 | Hậu |
| Gọi LLM, đề xuất, liệt kê thông tin thiếu, lọc dữ liệu gửi AI (FR2, FR4) | 6 | Tân |
| Kiểm phiên bản đề xuất (FR3) | 2 | Tân |
| Giao diện chat tối thiểu trong Odoo | 3 | Quỳnh |
| Chứng từ chi mô phỏng, kế toán xác nhận (FR8 cơ bản) | 4 | Quỳnh |
| Test công cụ đọc, đề xuất và ca chuột 400.000đ chạy trọn luồng | 7 | Phong |

### Sprint 4 (18–24/01): 28h

| Task | Giờ | Người làm |
|---|---|---|
| Chống chi trùng, hai ca POC4 | 7 | Tân |
| Xử lý lỗi AI, chống prompt injection, không lộ khóa trong log | 5 | Hậu |
| README và cài thử từ bản clone mới | 3 | Hậu |
| Test chống chi trùng, lỗi AI, prompt injection | 4 | Phong |
| Chạy lại ca nghiệm thu, test report | 2 | Phong |
| Báo cáo: thiết kế, công nghệ, kết quả | 4 | Quỳnh |
| Slide, kịch bản demo, chuẩn bị giải thích code | 3 | Quỳnh |

Tổng 152h. Thời gian sửa lỗi nằm trong 30% dự phòng, không xếp riêng.

## 3. Phạm vi trong 6 tuần

| Làm | Không làm trong 6 tuần |
|---|---|
| FR1–FR4, FR6–FR11 và xử lý lỗi, bảo mật tối thiểu | OCR hóa đơn (FR13) |
| Chứng từ chi mô phỏng, chống chi trùng | Gợi ý đổi hoặc sửa (FR14) |
| Chat nội bộ cho nhân viên | Agent trả lời tiến độ cho khách (FR5) |
| | Khách tự tạo hồ sơ trên cổng khách hàng (nhân viên tạo thay) |
| | Máy chủ MCP riêng, chi tiền thật |

Phân loại 5 nhóm (FR12) và hàng đợi nhân viên (FR15) không xếp lịch, chỉ làm khi sprint trước dư giờ. `docs/design/mvp-scope.md` cần cập nhật theo bảng này sau khi nhóm thống nhất.
