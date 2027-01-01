# Tích hợp agent với Odoo

> Tài liệu này theo bản D3. Quy tắc tự duyệt trong bản đó không còn áp dụng, mọi khoản hoàn đều do người có quyền duyệt. Bản đang dùng: [Agent và công cụ](https://github.com/thanhhau15112000-dev/impossible/blob/staging/docs/integration.md).

Tài liệu này mô tả cách agent nằm trong module Odoo `refund_agent`, cách agent đọc dữ liệu, gọi mô hình AI và ghi kết quả mà không vượt quyền của người đang dùng. Sơ đồ thành phần và sơ đồ tuần tự nằm ở [Kiến trúc](architecture.md).

Khách có thể mua hàng qua website bán hàng của cửa hàng hoặc tại quầy. Cả hai kênh đều do Odoo quản lý: đơn online là đơn bán hàng (`sale.order`) khách xem được trên cổng khách hàng (portal), đơn tại quầy là đơn POS (`pos.order`). Vì vậy, khi tài liệu nói "website", đó là trang web và cổng khách hàng chạy trên Odoo, không phải một hệ thống riêng.

## 1. Ai làm phần nào

**Module `refund_agent` trong Odoo** là phần đáng tin cậy. Module xác thực người dùng qua đăng nhập Odoo, lưu hồ sơ, kiểm tra quyền, tính số tiền hoàn theo [chính sách](../business/chinh-sach-doi-tra.md), quyết định tự duyệt hay chờ người duyệt, và tạo chứng từ chi tiền. Module cũng giữ trạng thái hội thoại và định nghĩa các công cụ mà agent được phép gọi.

**Mô hình AI (OpenAI hoặc Claude)** là dịch vụ bên ngoài và được coi là không tin cậy. Mô hình chỉ làm ba việc: hiểu ý định của người dùng, chọn công cụ cần gọi, và soạn câu trả lời. Mô hình không đọc database trực tiếp, không duyệt hồ sơ và không chi tiền.

**Nhân viên** xác nhận trường bắt buộc và chỉ sửa dữ liệu trong quyền hạn. Agent chỉ gọi công cụ ghi khi nhận yêu cầu tạo từ nhân viên sau khi dữ liệu được xác nhận. **Trưởng ca hoặc quản lý** duyệt hồ sơ cần xử lý tay. **Kế toán** chịu trách nhiệm xác nhận chứng từ chi.

## 2. Các công cụ agent được gọi

Mỗi công cụ là một hàm Python trong module. Khi mô hình AI yêu cầu gọi một công cụ, module kiểm tra tham số rồi chạy hàm bằng quyền của người dùng hiện tại, không dùng `sudo()`.

| Công cụ | Làm gì | Đọc hoặc ghi | Dữ liệu Odoo |
|---|---|---|---|
| `tim_don_hang` | Tìm theo mã đơn hoặc mã kết quả tra cứu đã đối chiếu trong Odoo | Đọc | `sale.order`, `pos.order`, `res.partner` |
| `doc_ho_so` | Đọc một hồ sơ hoàn tiền và trạng thái hiện tại | Đọc | `refund.case` |
| `tra_chinh_sach` | Lấy các quy định liên quan đến tình huống | Đọc | `refund.policy` |
| `tinh_de_xuat` | Tính kết quả, số tiền, mã quy định và điều kiện chưa đạt | Đọc, tính bằng code | Gọi hàm `quyet_dinh()` |
| `goi_y_thay_the` | Tìm mẫu tương đương còn hàng | Đọc | `product.product`, `stock.quant` |
| `tao_nhap_ho_so` | Tạo hồ sơ khi nhân viên yêu cầu và đã xác nhận đủ thông tin | Ghi sau khi Odoo kiểm quyền, trường bắt buộc và bằng chứng xác minh | `refund.case` |

Không có công cụ nào để duyệt hồ sơ hay chi tiền. Hai việc này chỉ thực hiện qua nút bấm trên giao diện Odoo, bởi người có quyền hoặc bởi quy tắc tự duyệt viết bằng code.

## 3. Dữ liệu trao đổi

**Hồ sơ hoàn tiền** (`refund.case`, model nhóm tạo mới) gồm mã hồ sơ, số phiên bản, đơn gốc, dòng hàng và số lượng trả, lý do khách nêu, tình trạng nhân viên kiểm, ảnh đính kèm, trạng thái và việc đang chờ.

**Đơn và thanh toán** lấy từ Odoo: dòng hàng (`sale.order.line` hoặc `pos.order.line`), số lượng, giá thực trả theo dòng, hóa đơn (`account.move`), các lần đã hoàn (hóa đơn điều chỉnh giảm hoặc đơn POS trả hàng).

**Đề xuất** do `tinh_de_xuat` trả về gồm kết quả, số tiền, kênh chi, các mã quy định áp dụng, các điều kiện tự duyệt chưa đạt và thông tin còn thiếu. Agent dùng kết quả này để viết tóm tắt cho nhân viên.

**Duyệt và chi** lưu người xác nhận dữ liệu, người duyệt, thời điểm, phiên bản hồ sơ, kênh tiếp nhận, phương thức hoàn khách chọn và chứng từ do kế toán xác nhận. Phương thức hoàn có thể khác phương thức thu tiền ban đầu.

## 4. Gửi gì và không gửi gì cho mô hình AI

Module chỉ gửi cho mô hình những gì cần để hiểu câu hỏi và trả lời: nội dung tin nhắn, mã hồ sơ, tên sản phẩm, số lượng, giá, số ngày từ khi nhận hàng, trạng thái hồ sơ và nội dung quy định liên quan.

Xác minh bằng email, số điện thoại và OTP được xử lý trong Odoo. Prompt và log của AI chỉ nhận thông tin đã lọc, loại API key, mật khẩu, OTP, thông tin liên hệ đầy đủ và tài khoản ngân hàng. Khi dùng OCR qua API ngoài, chỉ gửi ảnh mô phỏng hoặc ảnh đã che thông tin nhận diện. Tin nhắn và kết quả OCR được xử lý như dữ liệu.

## 5. Kiểm soát quyền và dữ liệu

- **Quyền theo người dùng.** Mọi công cụ chạy bằng quyền của người đang đăng nhập. Khách trên portal chỉ đọc được đơn của mình nhờ record rule. Nhân viên chỉ đọc và cập nhật dữ liệu trong quyền hạn, không tự duyệt hồ sơ mình tạo. Chức năng OTP là bước xác minh của Odoo.
- **Kiểm tra phiên bản.** Trước khi ghi đề xuất, module so số phiên bản của hồ sơ. Nếu nhân viên vừa sửa hồ sơ trong lúc agent đang xử lý, đề xuất cũ bị bỏ và hệ thống tính lại trên dữ liệu mới.
- **Tính lại trước khi chi.** Khi bấm tạo chứng từ chi, module tính lại số tiền một lần nữa và kiểm tra tổng tiền đã hoàn không vượt số tiền khách đã trả.
- **Chống chi trùng.** Với cùng một yêu cầu, module trả lại kết quả đã ghi nhận khi người dùng bấm lại. Với hai hồ sơ khác nhau cho cùng một dòng hàng, module kiểm tra phần số lượng và số tiền còn được hoàn theo đơn gốc, gồm cả các khoản đang xử lý. Thiết kế đồng thời được kiểm chứng bằng hai ca [POC4](../research/feasibility-poc.md).
- **Ghi nhật ký vừa đủ.** Lịch sử hồ sơ lưu ai làm gì và lúc nào, không lưu nguyên văn dữ liệu nhạy cảm.

## 6. Khi có lỗi

Nếu AI timeout, trả sai định dạng, gọi công cụ không hợp lệ, hoặc thiếu dữ kiện hay quyền, module dừng lượt thao tác và báo ngay cho nhân viên kèm lý do. Agent không tự thử lại, không tạo hồ sơ và không đổi trạng thái. Nhân viên có thể tiếp tục xử lý tay qua Odoo, nơi việc tính tiền và duyệt dùng quy tắc Python.

## 7. Lựa chọn thiết kế

Nhóm có hai cách cho agent gọi công cụ. Cách thứ nhất là viết công cụ ngay trong module Odoo, đơn giản và dùng luôn hệ thống phân quyền của Odoo. Cách thứ hai là tách công cụ ra một máy chủ MCP riêng, dễ thay agent khác nhưng phải tự làm thêm phần xác thực. Cho bản MVP, nhóm chọn cách thứ nhất. Addon mở thêm endpoint MCP chỉ đọc `/refund_agent/mcp` dùng chính các công cụ đó và key MCP riêng của từng người dùng, xem [Phần đã triển khai](../integration.md#phần-đã-triển-khai). Cách thứ hai và `Code Mode` để lại cho giai đoạn sau nếu còn thời gian, xem [Công nghệ sử dụng](../research/tech-stack.md).
