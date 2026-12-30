# Nghiệm thu và demo

Tiêu chí chi tiết của từng ca nằm ở [Nghiệm thu và demo](https://github.com/thanhhau15112000-dev/impossible/blob/staging/docs/acceptance-and-demo.md) trên nhánh `staging`. File này tóm tắt cách nhóm kiểm thử và kịch bản demo.

## Dữ liệu dùng để kiểm thử

Addon `gocsetup_demo` nạp 300 đơn mẫu vào Odoo, gồm 189 đơn Sales và 111 đơn POS. Kết quả mong đợi của các ca tính tiền lấy từ [bộ chính sách mẫu và ca tính tay](https://github.com/thanhhau15112000-dev/impossible/blob/staging/docs/design/sample-policies-and-cases.md).

Không dùng `data/mau/refund_cases_expected.csv` làm kết quả chuẩn. File này sinh theo quy tắc cũ, còn nhãn tự duyệt và cách làm tròn đến nghìn đồng.

## Kịch bản demo

Đơn gồm một laptop và một con chuột giá 450.000đ được giảm 50.000đ, đã thu đủ tiền. Chuột bị lỗi và khách muốn trả riêng chuột.

1. **Tiếp nhận.** Tìm đơn, xác minh khách, chọn đúng dòng chuột và lập Ticket.
2. **Kiểm hàng.** Kho xác nhận đã nhận một chuột và ghi kết quả kiểm lỗi.
3. **Tính tiền.** Odoo tính 400.000đ. Agent giải thích từng khoản và dẫn nguồn.
4. **Xác nhận và duyệt.** Khách xác nhận số tiền và phương thức. Trưởng ca duyệt đúng phương án đó, vì 400.000đ dưới ngưỡng 5.000.000đ của GocSetUp.
5. **Chi mô phỏng.** Người xác nhận chi ghi nhận kết quả. Kiểm tra chỉ có một chứng từ 400.000đ, dòng laptop không đổi và chuột không còn số lượng để trả.

Bản demo cuối còn cho agent chuẩn bị Ticket nháp ở bước 1 và lập phiếu nhận trả ở bước 2, sau khi người có quyền xác nhận. Hai thao tác này làm ở Sprint 3.

### Khách xin hủy lúc kế toán sắp chi

Vẫn là đơn trên, trưởng ca đã duyệt 400.000đ và chưa chi. Mở hai phiên riêng cho khách và kế toán. Phần này làm ở Sprint 3.

1. **Kế toán** mở màn hình chi, chưa xác nhận.
2. **Khách** xin hủy vì muốn lấy lại chuột. Khách thấy "Đã nhận yêu cầu hủy", chưa báo hủy xong.
3. **Kế toán** bấm chi từ màn hình đã mở. Lệnh bị từ chối, số lần chi vẫn là 0.
4. **Quản lý** thử kết thúc hủy khi kho chưa trả chuột. Hệ thống chặn.
5. **Kho** trả chuột cho khách và ghi bàn giao. Nhân viên tiếp nhận thử kết thúc hủy thì bị từ chối.
6. **Quản lý** kết thúc hủy. Số lượng được trả lại đúng một lần, không có chứng từ 0đ, laptop giữ nguyên.

Sau đó thử thứ tự ngược lại: kế toán chi trước, mất phản hồi, rồi khách xin hủy. Kết quả cần thấy là không có lần chi thứ hai.

## Các ca nghiệm thu

| Nhóm | Ca | Kiểm gì |
|---|---|---|
| Quyền và dòng hàng | P0-01, P0-02 | Che dữ liệu khi chưa xác minh, chọn đúng dòng bán |
| Chống trả trùng | P0-03, P0-04 | Số lượng còn được trả, serial, hai yêu cầu cùng lúc |
| Tính tiền | P0-05 đến P0-09 | Tiền thực thu, đồng lẻ, voucher, trả cả nhóm |
| Kiểm hàng và thay đổi | P0-10, P0-11 | Chưa tìm thấy lỗi, sửa dữ liệu sau khi duyệt |
| Chi và đối soát | P0-12 | Gửi lại yêu cầu, mất phản hồi |
| Agent | P0-13 | Không ghi ngoài quyền, biểu mẫu vẫn dùng được khi AI lỗi |
| Lịch sử và cài đặt | P0-14 đến P0-17 | Chính sách lúc mua, nâng cấp, cài riêng và cài cùng cửa hàng mẫu |
| Nhiều món | P0-18 | Một Ticket hai dòng hàng, một dòng không đủ điều kiện, khách không đồng ý phương án |
| Tích hợp | P1-01 đến P1-04 | GHN và kho, ảnh và video, xác nhận của khách, bàn giao |

Pytest trên `staging` đã mô tả các ca P0-01 đến P0-14 và P1-01 đến P1-04, nhưng đang bị bỏ qua vì chưa có phần nối với ứng dụng (`tests/refund_driver.py`). P0-15 đến P0-18 phải kiểm trên Odoo. Tính đến 27/12/2026, tài liệu trên `staging` chưa ghi ca nào trong 22 ca là đạt.

### Ca bổ sung về hủy, giữ chi và phân quyền

[Kiểm tra chính sách theo vai trò](https://github.com/thanhhau15112000-dev/impossible/blob/staging/docs/policy-scenarios.md) có 28 ca K01–K28. Quy tắc cấp duyệt, thời hạn và tách công ty đã kiểm tra, đạt. Thao tác theo từng tài khoản trên Ticket thì chưa thử. Các ca cần thử trước:

| Ca | Kiểm gì |
|---|---|
| K05, K06 | Khách xin hủy thì màn hình cũ của trưởng ca và kế toán không duyệt, không chi được |
| K07 | Khách hủy và kế toán chi gần cùng lúc, thử cả hai thứ tự |
| K09, K10 | Mất phản hồi khi chi rồi khách xin hủy, không có lần chi thứ hai |
| K11 | Khách rút yêu cầu hủy, vẫn chặn chi tới khi quản lý gỡ giữ |
| K21 | Cấp duyệt tại đúng ngưỡng 5.000.000đ của GocSetUp, tách người duyệt và người chi. Thử thêm ngưỡng 2.000.000đ của TechMart và ca bồi thường 1đ |

Các ca còn lại:

| Ca | Kiểm gì |
|---|---|
| K01, K02 | Người lạ xin hủy hoặc đổi tài khoản nhận tiền, hủy nháp hai lần |
| K03, K04 | Xin hủy khi GHN chưa lấy, vừa lấy hoặc mất phản hồi |
| K08 | Thu ngân đã chuẩn bị tiền mặt nhưng chưa rõ đã trao chưa |
| K12 đến K14 | Hủy một trong hai chiếc, hàng hỏng hoặc mất lúc chờ giao lại |
| K15 đến K17 | Chính sách lúc mua, ngày cuối của hạn, kho kiểm lại lỗi |
| K18 đến K20 | COD chưa thu, vượt thực thu 1đ, đồng lẻ, hai người xử lý cùng nhóm ưu đãi |
| K22, K23 | Đổi tài khoản sau khi duyệt, bồi thường và khiếu nại sau khi chi |
| K24 | Đổi thời hạn lưu bằng chứng, mở lại Ticket |
| K25, K28 | Agent xin gỡ chặn, người duyệt bị thu quyền khi đang mở hồ sơ |
| K26, K27 | Bảo hành có phí, cảnh báo số lần hoàn |

## Ai kiểm gì

| Tầng | Người làm | Cách làm |
|---|---|---|
| Từng chức năng | Người viết chức năng | Pytest hoặc test của Odoo, có cả ca đúng, sai quyền, thiếu dữ liệu và gửi lại |
| Tự động khi mở PR | GitHub Actions | Chạy pytest, cài và nâng cấp addon trên Odoo 19 |
| Kiểm thử chung | Phong điều phối | Một lượt cuối mỗi sprint trên giao diện Odoo, dùng cùng một đơn hàng |

Mỗi lượt kiểm ghi môi trường, dữ liệu, kết quả mong đợi, kết quả thực tế và trạng thái đạt, không đạt hoặc chưa chạy. Ca bị bỏ qua không tính là đạt.

## Đánh giá đóng góp của agent

Việc này ([ITCP-173](https://thanhtanto1208.atlassian.net/browse/ITCP-173)) chưa được xếp vào sprint nào. Khi làm, nhóm chạy cùng một tập hồ sơ hai lượt, một lượt chỉ dùng biểu mẫu và một lượt có agent chuẩn bị đề xuất.

| Chỉ số | Cách ghi nhận |
|---|---|
| Thời gian thao tác trực tiếp | Thời gian nhân viên xử lý mỗi hồ sơ, không tính lúc chờ kho hoặc chờ xác nhận chi |
| Số lần chuyển tiếp | Số lần hồ sơ chuyển qua lại giữa các bộ phận |
| Số lần phải sửa đề xuất | Số điểm nhân viên chỉnh lại trên đề xuất của agent |
| Độ chính xác cuối ca | So số khoản đã hoàn, số tiền đã chi và trạng thái cuối của hồ sơ |
