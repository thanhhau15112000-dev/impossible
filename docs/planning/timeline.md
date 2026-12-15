# Timeline & năng lực nhóm

## 1. Lịch học và thời gian còn lại

Theo slide buổi 1 và buổi 3 của lớp, môn có 19 buổi, học **Thứ Ba và Thứ Năm** 13:30–17:30. Buổi 1–4 chuẩn bị, buổi 5–19 làm sản phẩm. Buổi 3 là Thứ Ba 08/12/2026, nên buổi 5 là Thứ Ba **15/12/2026**. Kỳ nghỉ Tết dự kiến 01/02–22/02/2027. Lịch này vẫn là dự kiến, chờ lịch chính thức của nhà trường.

Nhóm chỉ còn **6 tuần làm việc, từ 14/12/2026 đến hết 24/01/2027** (buổi 5–16). Hai buổi 26/01 và 28/01 (buổi 17, 18) không xếp việc, giữ làm dự phòng. Ngày của buổi 19 và ngày demo cuối theo lịch chính thức; nếu đếm theo lịch Thứ Ba, Thứ Năm thì buổi 19 rơi vào 02/02/2027, trùng kỳ nghỉ Tết, nên cần hỏi mentor.

## 2. Giờ làm dự kiến

Mỗi thành viên ước tính 10 giờ mỗi tuần cho dự án, trong đó có 8 giờ ở hai buổi học. Nhóm cập nhật lại sau Sprint 1 nếu số giờ thực tế khác nhiều.

| Thành viên | Vai trò | Giờ/tuần tập trung dự án |
|---|---|---|
| Tân | Leader, Quality, Odoo model | 10 |
| Quỳnh | Business & project, Odoo model | 10 |
| Hậu | Architecture | 10 |
| Phong | Quality | 10 |
| **Nhóm** | | **40h/tuần** |

Kế hoạch chỉ xếp **70%** (28h/tuần), 30% còn lại dành cho họp, học, sửa lỗi. Sprint có Tết dương (Sprint 2) xếp 50%.

| Sprint | Số tuần | Giờ gộp | Giờ xếp việc |
|---|---|---|---|
| 1 | 2 | 80 | 56 |
| 2 | 2 | 80 | 40 |
| 3 | 1 | 40 | 28 |
| 4 | 1 | 40 | 28 |
| **Tổng** | **6** | **240** | **152** |

## 3. Mốc theo sprint và buổi học

| Sprint | Ngày | Buổi (ngày học) | Goal | Review point |
|---|---|---|---|---|
| 0 | 10–13/12 | 4 (10/12) | Nộp đủ docs D3 | Mentor chấm D3 |
| 1 | 14–27/12 | 5 (15/12), 6 (17/12), 7 (22/12), 8 (24/12) | Module cài được, dữ liệu mẫu, tính đúng tiền 40 ca | Demo cài module và tính tiền |
| 2 | 28/12–10/01 | 9 (29/12), 10 (31/12), 11 (05/01), 12 (07/01) | Tạo hồ sơ online và POS, kiểm hàng, duyệt, tự duyệt dưới 500.000đ | Demo luồng chưa có AI |
| 3 | 11–17/01 | 13 (12/01), 14 (14/01) | Agent đọc dữ liệu, gọi LLM đề xuất, chứng từ chi mô phỏng | Demo ca chuột 400.000đ chạy trọn luồng |
| 4 | 18–24/01 | 15 (19/01), 16 (21/01) | Chống chi trùng, xử lý lỗi AI, test, README, báo cáo, slide demo | Test report, nghiệm thu |
| Dự phòng | 25–31/01 | 17 (26/01), 18 (28/01) | Không xếp việc; sửa lỗi và tập demo nếu cần | |
| Cuối | theo lịch chính thức | 19 | Demo trực tiếp, giải thích code, nộp báo cáo | Ngày theo lịch buổi 19 |

```mermaid
gantt
  dateFormat YYYY-MM-DD
  axisFormat %d/%m
  section Chuẩn bị
  S0 Docs D3                         :s0, 2026-12-10, 4d
  section Nền + lõi
  S1 Module, dữ liệu mẫu, tính tiền  :s1, 2026-12-14, 14d
  S2 Hồ sơ, kiểm hàng, duyệt         :s2, after s1, 14d
  section AI và chi
  S3 Agent + chứng từ chi mô phỏng   :s3, after s2, 7d
  S4 Chống chi trùng, test, bàn giao :s4, after s3, 7d
  Hết 6 tuần :milestone, 2027-01-24, 0d
  Nghỉ Tết   :milestone, 2027-02-01, 0d
```

Mỗi story có sub-task Test (người test khác người code); cuối mỗi sprint demo được. Nghi thức: đầu sprint planning, giữa sprint refinement, cuối sprint review và retro. Backlog chi tiết trên Jira (space ITCP). Giờ ước tính từng task xem [project-plan.md](project-plan.md).

## 4. Tiêu chí hoàn thành chung (DoD)
- Code có test pytest/odoo test pass trên CI; PR được 1 người review.
- Tính năng chạy trên dữ liệu mẫu, khớp `refund_cases_expected.csv`.
- Docs liên quan cập nhật; task Jira có link PR.
