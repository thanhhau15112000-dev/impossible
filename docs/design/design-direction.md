# 01 · Định hướng và phạm vi đồ án

**Đã khóa.** Chỉ sửa khi chủ dự án yêu cầu rõ việc thay đổi định hướng. Duyệt một ca nghiệp vụ không mở khóa tài liệu này.

- **Phạm vi.** Phát triển Impossible riêng và phân phối dưới dạng module cài vào hệ thống Odoo 19 Community hiện có. App độc lập và tích hợp ngoài Odoo nằm ngoài MVP.
- **Khả năng tích hợp.** Dùng chung lõi hoàn tiền cho nhiều loại cửa hàng. Tách phần tùy chỉnh của cửa hàng khỏi lõi. Cửa hàng bổ sung kết nối, dữ liệu hoặc hạ tầng còn thiếu cho tính năng cần dùng.
- **Độ ổn định.** Module phải hoạt động cùng các module hiện có, giữ dữ liệu khi nâng cấp và cho phép nhân viên tiếp tục xử lý khi AI gặp lỗi.
- **KISS.** Chọn cách đơn giản nhất đáp ứng yêu cầu đã duyệt. Không gắn cứng chính sách của một cửa hàng vào lõi.

## Mục tiêu và điểm dừng

Đồ án Chuyên đề Python cần chứng minh một nhân viên có thể dùng agent để tìm đúng giao dịch, kiểm tra căn cứ, hiểu phép tính và tự quyết định. Demo trên Odoo 19 Community với đơn Sales và điểm bán (POS), tiền VND, hàng đếm theo chiếc và chi mô phỏng. Cửa hàng quyết định chính sách thương mại. Bộ mẫu phải được duyệt trước khi dùng.

## Merchant demo

Phát triển hai addon trong cùng repo Impossible. `refund_agent` là sản phẩm dùng chung. `gocsetup_demo` là cửa hàng minh họa, có thể cài trước khi thêm Impossible. Dùng lại nhận diện và dựng các trang cần cho demo trên portal Odoo. Giữ nguyên website DoAnJS hiện tại. Không triển khai đồng bộ liên tục, viết lại giỏ hàng, checkout hoặc trang quản trị riêng.

## Ngân sách công sức

| Mức | Phải đạt | Giới hạn |
| --- | --- | --- |
| P0 · Luồng chính | Cài addon, thiết lập chính sách mẫu, tìm đơn theo mã hoặc SĐT, Ticket nhiều dòng theo đơn, kiểm hàng, tính hoàn lẻ và voucher, chống trùng, agent tra cứu bằng công cụ và giải thích, con người duyệt và xác nhận chi, lịch sử và dashboard cơ bản | Ưu tiên một luồng hoàn chỉnh có bằng chứng và đường xử lý thủ công khi AI lỗi |
| P1 · Tích hợp trong MVP | Một kết nối GHN tạo và tra vận đơn, quét ảnh hoặc camera, lưu và dọn media, lập phiếu trả trên Odoo, một kênh email hoặc SMS, biểu mẫu thiết lập, nhóm quyền Odoo, bàn giao đổi hàng và bảo hành | Chỉ triển khai luồng cơ bản và báo rõ khi tích hợp thiếu dữ liệu. Quyền truy cập, kiểm kê và kiểm soát tiền của P0 luôn bắt buộc |
| P2 · Sau MVP | App độc lập, kết nối ngoài Odoo, chuyển tiền thật, nhiều hãng vận chuyển, trình tạo quy trình hoặc quy tắc tùy ý, học máy phát hiện gian lận, dự báo, quản lý sửa chữa và hàng đã qua sử dụng | DoAnJS là ví dụ merchant. Chỉ tách máy chủ MCP khi có nhu cầu dùng công cụ từ ứng dụng ngoài |

Ưu tiên hoàn thành P0 trước khi mở rộng P1. P1 vẫn thuộc phạm vi đồ án. Ghi riêng tính năng đã chạy thật, đã mô phỏng hoặc chưa kiểm chứng. Chưa gọi MVP hoàn tất nếu còn thiếu phần tích hợp đã cam kết.

## Khi phát sinh tình huống mới

1. Xử lý ngay nếu sai tiền, sai quyền, mất dữ liệu, hoàn trùng hoặc chặn luồng demo chính.
2. Tận dụng chức năng Odoo, tham số hoặc phương án nghiệp vụ đã có. Chỉ viết phần mở rộng khi có nhu cầu cụ thể.
3. Thiếu dữ liệu thì yêu cầu bổ sung. Thiếu chính sách hoặc có mâu thuẫn thì nêu căn cứ và chuyển nhân viên. Ghi nhu cầu đặc thù vào backlog nếu luồng hiện tại đã bàn giao được an toàn.
4. Tránh thêm dịch vụ riêng, màn hình quản trị hoặc nhánh tự động hóa chỉ để xử lý một giả định. Ưu tiên thời gian cho độ ổn định và chất lượng giải thích của agent.

[Quy trình nghiệp vụ](business-baseline.md) quy định hành vi. [Nghiệm thu](../acceptance-and-demo.md) xác định bằng chứng cần có. SRS, báo cáo và slide được biên soạn từ sáu phần trong [mục lục](../../README.md).
