# Tóm tắt kỹ thuật

> Tài liệu này theo bản D3. Quy tắc tự duyệt trong bản đó không còn áp dụng, mọi khoản hoàn đều do người có quyền duyệt. Bản đang dùng: [Tổng quan](https://github.com/thanhhau15112000-dev/impossible/blob/staging/docs/overview.md).

## Vấn đề

Khi khách trả một sản phẩm trong đơn có nhiều món, cửa hàng cần biết ba điều: giá khách thực trả cho riêng món đó sau giảm giá, chính sách có cho trả không và phải kiểm tra gì, và tiền đã thực sự đến tay khách chưa. Ba thông tin này nằm ở ba nơi khác nhau là đơn hàng, quầy hoặc kho, và kế toán. Vì vậy nhân viên phải hỏi qua lại nhiều bộ phận mỗi khi khách hỏi tiến độ.

## Giải pháp

Nhóm xây dựng module `refund_agent` trên Odoo 19 Community. Module gom ba nhóm thông tin trên vào một hồ sơ hoàn tiền gắn với đúng dòng sản phẩm khách muốn trả, áp dụng cho cả đơn online và đơn tại quầy.

Trong module có một agent dùng mô hình AI (OpenAI hoặc Claude). Agent đọc yêu cầu của khách, tìm đơn hàng, phân loại yêu cầu và tra chính sách bằng các công cụ do module cung cấp. Phần tính tiền và quyết định duyệt không do AI làm mà do code Python theo [chính sách đổi trả](../business/chinh-sach-doi-tra.md). Agent chỉ trình bày kết quả đó cho nhân viên kèm mã quy định.

Trước khi ghi đề xuất, module kiểm tra phiên bản hồ sơ. Nếu nhân viên đã sửa hồ sơ trong lúc agent đang xử lý, đề xuất cũ bị bỏ để không ghi đè dữ liệu mới. Khi hồ sơ được duyệt, module tính lại số tiền một lần nữa rồi mới tạo chứng từ chi.

## Kiểm soát trạng thái chi tiền

Trạng thái "Đã duyệt" chỉ có nghĩa là phương án đã được chấp thuận. Hồ sơ chỉ chuyển sang "Đã hoàn tiền" khi kế toán xác nhận chứng từ trong Odoo. Khách có thể chọn nhận tiền mặt tại quầy trong hạn mức hoặc nhận qua chuyển khoản. Hệ thống ghi một lần hoàn theo phương thức đã thống nhất. Gửi lại cùng yêu cầu sẽ trả về kết quả đã ghi.

## Kiểm chứng

Ca demo chính là một đơn gồm laptop và chuột đã thanh toán. Chuột bị lỗi sau một ngày, hệ thống tự duyệt hoàn 400.000đ theo giá thực trả. Ngoài ca này, nhóm có 40 ca kiểm thử với kết quả mong đợi tính sẵn, 80 phiếu yêu cầu mẫu để đo độ chính xác phân loại, và script nạp 300 đơn hàng mô phỏng vào Odoo 19. Chi tiết ở [Dữ liệu mô phỏng](../testing/data-mau.md).

Đóng góp của agent được đánh giá bằng cách so sánh thời gian xử lý và số lần nhân viên phải sửa đề xuất, giữa cách làm tay và cách có agent hỗ trợ.

Toàn bộ việc chi tiền trong demo là mô phỏng bằng chứng từ trong Odoo. Chi tiền thật qua ngân hàng nằm ngoài phạm vi môn học.

[Quy trình xử lý](../business/refund-workflow.md) · [Tích hợp agent với Odoo](integration.md) · [Công nghệ sử dụng](../research/tech-stack.md) · [Nghiệm thu và demo](../testing/test-strategy.md)
