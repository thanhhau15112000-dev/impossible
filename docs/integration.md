# 05 · Agent và hợp đồng công cụ

[Kiến trúc](design/architecture.md) · [Mô hình dữ liệu](design/data-model.md) · [Nghiệm thu](acceptance-and-demo.md)

Nhân viên hỏi “Khách trả chuột trong đơn mua cùng laptop. Hoàn được bao nhiêu và vì sao?”. Agent tìm căn cứ, gọi hàm tính của Odoo và đưa ra đề xuất có thể kiểm tra. Bảng công cụ dưới đây là hợp đồng thiết kế. Phần đã chạy nêu ở [Phần đã triển khai](#phần-đã-triển-khai).

## Phần đã triển khai

Addon có một bộ công cụ chỉ đọc dùng chung cho hai lối vào: khung **Trợ lý** trên Ticket và endpoint MCP `POST /refund_agent/mcp`.

| Công cụ | Tham số | Ghi chú |
| --- | --- | --- |
| `tim_don_hang` | `ma`, `kieu` (`order_code` hoặc `invoice`) | Chưa tra theo số điện thoại. |
| `doc_ho_so` | `ma_ticket` | |
| `tra_chinh_sach` | `ma_ticket` | |
| `doc_de_xuat` | `ma_ticket` | Đọc số tiền và cách tính Odoo đã lưu trên Ticket. Chưa tính tạm khi Ticket chưa có đánh giá, khác `tinh_de_xuat` trong hợp đồng. |
| `viec_dang_cho` | không | Ticket đang đến lượt người gọi, tối đa 20. Chỉ hiện với Tiếp nhận, Kho, Người duyệt, Quản lý, Kế toán chi. |
| `tim_ticket` | `ma_don` | Ticket theo mã đơn đang hiển thị trên Ticket, tối đa 20. |

`goi_y_thay_the`, `doc_bao_cao`, `tao_nhap_ho_so` và `lap_phieu_nhan_tra` chưa có. Mỗi câu hỏi trong khung Trợ lý là một lượt riêng, không nhớ câu trước.

### Dùng trợ lý

Nút **Trợ lý** ở đầu Ticket mở khung bên phải, màn hình hẹp thì khung phủ toàn màn hình. Khung giữ câu hỏi theo từng Ticket cho tới khi tải lại trang, và báo khi Ticket đã đổi sau câu trả lời. Phím Esc đóng khung.

### Cấu hình trợ lý

Người thuộc nhóm **Hoàn tiền / Quản trị** vào **Trả hàng và hoàn tiền → Cấu hình → Trợ lý AI**, chọn nhà cung cấp, nhập API key rồi bấm **Lưu và kiểm tra kết nối**. Cấu hình lưu riêng cho từng công ty. Với OpenAI cần nhập tên model. Với Claude, để trống thì dùng `claude-opus-5-6`. Đổi nhà cung cấp phải nhập key mới.

Các biến `AI_*` trong `.env.example` chưa được code đọc.

### Kết nối MCP

Nhân viên thuộc nhóm hoàn tiền vào **Trả hàng và hoàn tiền → Kết nối MCP**, đặt tên ứng dụng, chọn hạn, bấm **Tạo key** và nhập lại mật khẩu. Màn hình hiện một lần lệnh `claude mcp add` cho Claude Code và cấu hình JSON cho ứng dụng khác. Cả hai đều chứa key, không commit vào Git.

Cách chính là đăng nhập trên trình duyệt (OAuth 2.1, PKCE). Đoạn chép ở đầu màn hình chỉ chứa địa chỉ. Lần kết nối đầu, ứng dụng mở trình duyệt, người dùng đăng nhập Odoo, nhập lại mật khẩu và bấm **Cho phép**. Token là key `refund_agent.mcp` hạn 7 ngày (hoặc ngắn hơn theo giới hạn của nhóm), hết hạn thì đăng nhập lại. Chỉ nhận địa chỉ trả về trên máy người dùng (`localhost`), nên ứng dụng chạy trên máy chủ từ xa không dùng được cách này. Chuẩn MCP đòi HTTPS khi truy cập từ máy khác.

Endpoint `POST /refund_agent/mcp` nhận JSON-RPC qua HTTP, không giữ phiên, và đòi header `Authorization: Bearer <key>`. Công cụ chạy bằng quyền của chủ key. Key tạo ở màn hình này chỉ dùng được cho MCP, không gọi được XML-RPC hay API khác của Odoo. Key API tạo trong **My Preferences (Tùy chọn của tôi) → Security (Bảo mật)** vẫn được endpoint nhận, nhưng key đó mở toàn bộ quyền của tài khoản nên không đưa cho ứng dụng AI.

Thu hồi: **My Preferences (Tùy chọn của tôi) → Security (Bảo mật)**, xóa key có tên bắt đầu bằng `MCP:`. Khách portal không dùng MCP.

## Phạm vi tích hợp

Cả portal và dashboard gọi dịch vụ của `refund_agent`. Công cụ nội bộ dùng quyền phiên nhân viên, không đòi cài `gocsetup_demo` hay đọc trực tiếp database DoAnJS. Khách dùng biểu mẫu portal với quyền khách. Không dùng quyền nhân viên để trả kết quả tra cứu công khai.

## Dữ liệu và quyền

Odoo lấy danh tính, công ty và quyền từ phiên hiện tại. Mọi công cụ kiểm tra quyền trên đối tượng và trường trước khi đọc hoặc ghi. Bảng dưới nêu đầu vào nghiệp vụ. Với hồ sơ đã có, dùng `ticket_id` và phiên bản `version`. Khi đổi đơn, dòng, số lượng hoặc bằng chứng, phải đối chiếu lại dữ liệu và xác nhận cũ.

| Công cụ | Đầu vào | Kết quả và giới hạn |
| --- | --- | --- |
| `tim_don_hang` | Mã trên hóa đơn, kết quả OCR hoặc SĐT | Danh sách khớp theo quyền. Che dữ liệu riêng khi chưa xác minh. Không tự chọn nếu có nhiều kết quả. |
| `doc_ho_so` | Ticket | Hướng xử lý, dòng gốc, kiểm hàng, lịch sử và bằng chứng được xem. |
| `tra_chinh_sach` | Đơn, dòng và lý do | Phiên bản áp dụng, điều khoản và phạm vi ưu đãi. Báo thiếu nếu không xác định được bản lúc mua. |
| `tinh_de_xuat` | Ticket, số lượng, phương thức dự kiến | Python trả bảng tính, trần tiền, khoản đã dùng, bồi thường riêng, cảnh báo và căn cứ. Chỉ tính. |
| `goi_y_thay_the` | Ticket và kết quả đối chiếu | Phương án được phép như trả cả nhóm, đổi, sửa, bảo hành hoặc chuyển nhân viên. |
| `doc_bao_cao` | Kỳ, chỉ số và bộ lọc được phép | Truy vấn cùng nguồn với dashboard, chỉ trả các bản ghi thuộc quyền. |
| `tao_nhap_ho_so` | Dòng bán, số lượng, lý do, bằng chứng, mã xác nhận và mã yêu cầu | Nhân viên có quyền tiếp nhận xác nhận bản xem trước. Trả mã nháp, chưa giữ số lượng. Khi gửi yêu cầu hoàn đã xác minh, Odoo áp dụng D31. |
| `lap_phieu_nhan_tra` | Ticket, phiên bản, mã xác nhận và mã yêu cầu | Người có quyền lập phiếu xác nhận. Trả phiếu chờ kho hoặc liên kết phiếu đã có. Agent không xác nhận số lượng thực nhận. |

Hai công cụ cuối có quyền ghi giới hạn. Odoo cấp xác nhận gắn với người dùng và đúng nội dung xem trước. Tin nhắn, ảnh và phản hồi mô hình không thay thế xác nhận. Gửi lại cùng mã và nội dung phải trả kết quả cũ, không tạo thêm bản ghi. Khách xác nhận đặt GHN trên biểu mẫu. Dịch vụ Odoo thực hiện đặt lấy hàng.

Agent không được ghi tùy ý, tự áp dụng chính sách, xác nhận thay khách, kiểm kê, duyệt, chi hay đánh dấu đã chi. Cả nhân viên có quyền duyệt cũng phải thực hiện bước đó trên giao diện Odoo.

## Kết quả trình duyệt

1. Nêu yêu cầu, số lượng và tình trạng xác minh. Phân biệt lời khách với kết luận của người kiểm.
2. Dẫn mã dòng gốc, bằng chứng, phiên bản chính sách và điều khoản cho từng kết luận. Cho phép mở nguồn khi có quyền.
3. Hiển thị phép tính của Odoo, phương thức, khoản đã hoàn, tiền hoàn lần này và bồi thường riêng. Phân biệt chưa biết, không áp dụng và 0đ.
4. Ghi mức ảnh hưởng của từng tiêu chí gồm bắt buộc, quan trọng hoặc tham khảo. Nhãn xanh là đạt, vàng là cần xem xét, đỏ là vướng điều kiện, xám là không áp dụng. Luôn kèm chữ và lý do. Không cho điểm tổng bù điều kiện bắt buộc.
5. Nêu việc cần làm tiếp, người xử lý và các phương án thay thế. Xem thử một phương án không làm đổi Ticket.

## Lỗi phải xử lý

| Tình huống | Kết quả |
| --- | --- |
| Thiếu quyền | Từ chối thao tác, không tiết lộ dữ liệu ngoài quyền. |
| Thiếu bằng chứng hoặc chính sách | Liệt kê đúng dữ kiện thiếu và chuyển người phù hợp. Không suy ra khoản hoàn 0đ. |
| Dữ liệu thay đổi khi agent đang trả lời | Bỏ đề xuất cũ, yêu cầu đọc và tính lại. |
| Mô hình trả sai tiền, nội dung sai cấu trúc hoặc hết thời gian | Dừng lượt agent. Hiển thị dữ liệu Odoo đã kiểm chứng và cho nhân viên tiếp tục trên biểu mẫu. |
| Công cụ ghi mất phản hồi | Tra kết quả cũ theo mã yêu cầu trước khi cho thực hiện lại. |
