# MVP và phạm vi

Danh sách đầy đủ từng tính năng, việc trên Jira và người làm nằm ở [SRS mục 9](../requirements/srs.md#9-scope-list). File này tóm tắt phạm vi theo mức ưu tiên. Căn cứ là [Định hướng và phạm vi](https://github.com/thanhhau15112000-dev/impossible/blob/staging/docs/design/design-direction.md) trên nhánh `staging`.

## Luồng nhỏ nhất chứng minh sản phẩm chạy được

Khách mua laptop và chuột, chuột bị lỗi nên muốn trả riêng chuột. Nhân viên tìm đúng đơn và lập Ticket cho dòng chuột. Kho nhận và kiểm hàng. Odoo tính 450.000đ − 50.000đ = 400.000đ, agent giải thích số tiền. Khách xác nhận phương án, người có quyền duyệt, sau đó người xác nhận chi ghi nhận một chứng từ chi mô phỏng 400.000đ. Dòng laptop không thay đổi.

## Ba mức phạm vi

| Mức | Gồm | Thuộc MVP |
|---|---|---|
| P0 · Luồng chính | Cài addon, chính sách theo phiên bản, tìm đơn Sales và POS, Ticket gồm các dòng hàng của một đơn, kiểm hàng, tính tiền và voucher, chống trùng, agent tra cứu và giải thích, con người duyệt và xác nhận chi, lịch sử, dashboard cơ bản | Có |
| P1 · Tích hợp | Vận đơn GHN, ảnh và video, quét hóa đơn, phiếu nhận trả trên Odoo, phân loại hướng xử lý, thông báo qua email, biểu mẫu thiết lập, nhóm quyền, bàn giao đổi hàng và bảo hành | Có. Khi thiếu giờ thì ưu tiên P0 |
| P2 · Sau MVP | Ứng dụng độc lập, kết nối ngoài Odoo, chuyển tiền thật, nhiều hãng vận chuyển, quản lý sửa chữa, học máy phát hiện gian lận | Không |

Trong nhóm P1, nhóm xếp ưu tiên cao cho phiếu nhận trả, phân loại hướng xử lý và phân quyền.

## Thay đổi so với bản D3

| Bản D3 | Hiện tại |
|---|---|
| Tự duyệt hồ sơ dưới 500.000đ khi đạt bảy điều kiện | Mọi khoản hoàn đều do người có quyền duyệt |
| Một chính sách cố định viết trong code | Cửa hàng tự cấu hình chính sách theo phiên bản |
| Quét hóa đơn chờ kết quả thử nghiệm mới quyết định | Thuộc P1, làm ở Sprint 3, luôn có cách nhập tay |
| Khách xem tiến độ là phần làm thêm | Khách gửi yêu cầu, xác nhận và theo dõi trên portal |
