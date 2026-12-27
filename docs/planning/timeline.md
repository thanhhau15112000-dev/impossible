# Timeline và năng lực nhóm

Số liệu lấy từ [backlog Jira ITCP](https://thanhtanto1208.atlassian.net/jira/software/c/projects/ITCP/boards/34/backlog) ngày 27/12/2026. Khi Jira và file này khác nhau, dùng Jira. Việc của từng người nằm ở [Kế hoạch theo sprint](project-plan.md).

## 1. Giờ làm dự kiến

Mỗi thành viên dành 10 giờ mỗi tuần cho dự án, cả nhóm 40 giờ mỗi tuần.

| Thành viên | Mảng phụ trách |
|---|---|
| Hậu | Nền tảng, cửa hàng mẫu GocSetUp, tích hợp và trợ lý AI |
| Tân | Tạo và quản lý yêu cầu trả hàng, chứng từ chi mô phỏng |
| Quỳnh | Chính sách, tính tiền hoàn, phê duyệt và chăm sóc khách |
| Phong | Kho, bằng chứng, báo cáo và điều phối kiểm thử chung |

## 2. Các mốc

| Sprint | Thời gian | Mục tiêu | Demo cuối sprint |
|---|---|---|---|
| 1 | 16/12–27/12/2026 | Tiếp nhận yêu cầu | Tìm đơn GocSetUp theo mã hoặc số điện thoại, xem danh sách và chi tiết Ticket, nhập và duyệt chính sách hoàn tiền. Phần chuyển trạng thái và kiểm điều kiện hoàn đạt kiểm thử tự động |
| 2 | 28/12/2026–10/01/2027 | Đánh giá và phê duyệt | Khách gửi yêu cầu trả chuột trên portal, kho nhận chuột lỗi, Odoo tính 450.000đ − 50.000đ = 400.000đ, agent giải thích, khách xác nhận, trưởng ca duyệt |
| 3 | 11/01–31/01/2027 | Chi hoàn, tích hợp và nghiệm thu | Lập đúng một chứng từ chi mô phỏng 400.000đ, laptop giữ nguyên, truy được người duyệt và người chi. Tuần cuối kiểm thử chung, sửa lỗi và chạy lại các ca P0 |
| Demo cuối kỳ | Khoảng 23/02/2027, sau Tết | Trình bày sản phẩm | Ngày chính thức theo lịch lớp |

Sprint 1 đã đóng trên Jira ngày 27/12/2026. Chín việc chưa xong được chuyển sang Sprint 2, danh sách ở [Kế hoạch theo sprint](project-plan.md).

Nhóm review cuối mỗi sprint, không có buổi review giữa kỳ riêng. Nhóm chưa rà lại phân công Sprint 3 nên các việc của sprint này còn có thể thay đổi. Từ 01/02 đến ngày demo cuối kỳ, Jira chưa có sprint nào.

```mermaid
gantt
  dateFormat YYYY-MM-DD
  axisFormat %d/%m
  section Phát triển
  Sprint 1 Tiếp nhận yêu cầu      :s1, 2026-12-16, 2026-12-28
  Sprint 2 Đánh giá và phê duyệt  :s2, 2026-12-28, 2027-01-11
  Sprint 3 Chi hoàn và nghiệm thu :s3, 2027-01-11, 2027-02-01
  section Kết thúc
  Demo cuối kỳ (dự kiến)          :milestone, 2027-02-23, 0d
```

## 3. Tiêu chí hoàn thành chung

- Tính năng chạy được trên Odoo 19 với dữ liệu GocSetUp và khớp phần nghiệm thu ghi trong việc trên Jira.
- Người làm tự kiểm thử chức năng của mình. CI xanh và PR được một thành viên khác duyệt trước khi gộp vào `staging`.
- Tài liệu liên quan được cập nhật, việc trên Jira có link PR.
- Cuối mỗi sprint có một lượt kiểm thử chung do Phong điều phối. Lỗi thuộc module nào thì người phụ trách module đó sửa.
