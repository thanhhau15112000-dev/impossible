# Timeline & năng lực nhóm

## 1. Giờ làm dự kiến

Mỗi thành viên ước tính 10 giờ mỗi tuần cho dự án. Nhóm cập nhật lại sau Sprint 1 nếu số giờ thực tế khác nhiều.

| Thành viên | Vai trò | Giờ/tuần tập trung dự án |
|---|---|---|
| Tân | Leader, Quality, Odoo model | 10 |
| Quỳnh | Business & project, Odoo model | 10 |
| Hậu | Architecture | 10 |
| Phong | Quality | 10 |
| **Nhóm** | | **40h/tuần = 80h/sprint** |

Kế hoạch chỉ xếp **70% = 56h/sprint** (30% dự phòng họp, học, sửa lỗi). Sprint có lễ (Tết dương, Tết âm 6/2/2027) xếp 50%.

## 2. Mốc theo sprint và buổi học

Sprint phát triển trên Jira được lập theo chu kỳ hai tuần. Số buổi trong bảng dùng để đối chiếu thứ tự công việc với kế hoạch theo buổi.

Ngày 04/04/2027 là mốc kết thúc Sprint 8 theo kế hoạch nội bộ. Nếu lớp học mỗi tuần một buổi từ 01/12/2026 và nghỉ Tết hai tuần, buổi 19 dự kiến rơi vào 20/04/2027. Dùng lịch lớp đã xác nhận để chốt ngày review giữa kỳ và demo cuối.

| Sprint | Ngày | Buổi | Epic trong sprint | Goal | Review point |
|---|---|---|---|---|---|
| 0 | 10–13/12 | 4 | ITCP-1 | Nộp đủ docs D3 | Mentor chấm D3 |
| 1 | 14–27/12 | 5–6 | 1, 2, 3, 4, 6 | Module cài được, data mẫu, tính đúng tiền 10 ca | Demo cài module |
| 2 | 28/12–10/01 | 7–8 | 1, 2, 3, 4 | Tạo refund tại quầy + online; < 500k tự duyệt | |
| 3 | 11–24/01 | 9–10 | 2, 4, 5, 7 | Thử nối luồng tạo hồ sơ, đề xuất, duyệt và chi giả lập. Có thể dùng phản hồi AI và bước chi mô phỏng để kiểm tra luồng trước | |
| 4 | 25/01–07/02 | 11–12 | 1, 2, 5, 6 | Phân loại ticket, hàng đợi nhân viên và chuẩn bị ca thử OCR ở buổi 13 | **Giữa kỳ** (trùng Tết, cần hỏi) |
| 5 | 08–21/02 | 13–14 | 2, 5 | Kho xác nhận, version check, gợi ý đổi/sửa (Tết, nhẹ) | |
| 6 | 22/02–07/03 | 15–16 | 4, 7 | Chống chi trùng, chi tiền mặt, fallback AI | |
| 7 | 08–21/03 | 17–18 | 1, 6 | Regression toàn bộ + sửa lỗi | Test report |
| 8 | 22/03–04/04 | 19 | 1 | Cài từ clone mới, báo cáo, demo | Kết thúc Sprint 8. Ngày demo theo lịch buổi 19 |

```mermaid
gantt
  dateFormat YYYY-MM-DD
  axisFormat %d/%m
  section Research/Design
  S0 Docs D3            :s0, 2026-12-10, 4d
  section Nền + lõi
  S1 Module + data + tính tiền :s1, 2026-12-14, 14d
  S2 Tạo refund + tự duyệt     :s2, after s1, 14d
  section AI
  S3 Tra chính sách + đề xuất  :s3, after s2, 14d
  S4 Phân loại + hàng đợi + chuẩn bị OCR          :s4, after s3, 14d
  section Duyệt & chi
  S5 Kho + gợi ý đổi/sửa           :s5, after s4, 14d
  S6 Chi an toàn + fallback AI           :s6, after s5, 14d
  section Test & bàn giao
  S7 Regression + sửa lỗi               :s7, after s6, 14d
  S8 Báo cáo + demo            :s8, after s7, 14d
  Nộp D3        :milestone, 2026-12-13, 0d
  Giữa kỳ       :milestone, 2027-02-07, 0d
  Kết thúc Sprint 8 :milestone, 2027-04-04, 0d
```

Mỗi story có sub-task Test (người test ≠ người code); cuối mỗi sprint demo được. Nghi thức: đầu sprint planning (≤ 4h), giữa sprint refinement, cuối sprint review + retro. Backlog chi tiết trên Jira (space ITCP).

## 3. Tiêu chí hoàn thành chung (DoD)
- Code có test pytest/odoo test pass trên CI; PR được 1 người review.
- Tính năng chạy trên dữ liệu mẫu, khớp `refund_cases_expected.csv`.
- Docs liên quan cập nhật; task Jira có link PR.
