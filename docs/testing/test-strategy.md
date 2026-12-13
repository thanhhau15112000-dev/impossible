# Nghiệm thu và demo

## Dữ liệu dùng để kiểm thử

Nhóm dùng 300 đơn hàng mô phỏng do script sinh cho một cửa hàng đồ công nghệ giả định. Dữ liệu dùng để nạp vào database thử nghiệm Odoo 19. Cách sinh, nội dung từng file và cách nạp được mô tả trong [Dữ liệu mô phỏng](data-mau.md). Trước khi demo, cần có thêm một tài khoản khách hàng trên portal (gắn với khách KH01), một tài khoản nhân viên quầy và một tài khoản trưởng ca.

Ca demo chính dùng đơn SO001 của khách KH01: một laptop giá 15.000.000đ và một con chuột giá 450.000đ được giảm 50.000đ. Khách nhận hàng được một ngày thì chuột bị lỗi.

## Kịch bản demo

1. **Gửi yêu cầu.** Đăng nhập portal bằng tài khoản khách, mở đơn SO001 và gửi yêu cầu trả con chuột với lý do sản phẩm bị hỏng. Kiểm tra hồ sơ vừa tạo ghi đúng sản phẩm, số lượng và lý do.
2. **Nhận đề xuất.** Đăng nhập tài khoản nhân viên, mở hồ sơ. Agent đọc hồ sơ hoàn tiền, đối chiếu đơn gốc rồi gợi ý nhân viên kiểm tra sản phẩm.
3. **Kiểm tra sản phẩm.** Nhân viên ghi tình trạng là lỗi nhà sản xuất, đủ hộp và phụ kiện. Hệ thống tính ra 400.000đ, đạt cả bảy điều kiện và tự duyệt. Hồ sơ hiển thị số tiền, mã quy định CS-2.1 và CS-8.1.
4. **Chi tiền.** Hệ thống tạo hóa đơn điều chỉnh giảm 400.000đ và phiếu chi ở trạng thái nháp. Khách nhìn thấy trạng thái "Đang chờ nhận tiền".
5. **Xác nhận.** Kế toán xác nhận chứng từ. Kiểm tra hồ sơ ghi nhận đúng một lần hoàn 400.000đ với các chứng từ mô phỏng tương ứng, và phía khách chuyển sang "Đã hoàn tiền".

Sau ca chính, nhóm chạy thêm ca RC04 (chuột trên 500.000đ nên chờ trưởng ca duyệt) và ca RC03 (khách tại quầy, nhận tiền mặt) để cho thấy hai nhánh còn lại.

## Ca nghiệm thu bổ sung

| Ca kiểm tra | Kết quả cần quan sát |
| --- | --- |
| Khách dùng mã đơn của người khác | Odoo từ chối truy cập nhờ record rule trên portal; agent nhận lỗi thiếu quyền và không đọc được dữ liệu đơn. |
| Đơn chưa thu tiền | Đi theo nhánh xử lý trả hàng phù hợp, không phát sinh lệnh chi hoàn. |
| Đã hoàn một phần trước đó | Đề xuất của agent phản ánh đúng số tiền còn lại; module chặn nếu số lượng hoặc số tiền vượt phần còn được hoàn. |
| Hai hồ sơ khác nhau xin hoàn cho cùng phần tiền và được xử lý đồng thời | Chỉ một lần hoàn được ghi nhận cho phần tiền đó. Hồ sơ còn lại báo lý do cần kiểm tra hoặc phần tiền đã được xử lý. |
| Nhân viên sửa số lượng sau khi đã duyệt | Module tính lại số tiền và yêu cầu duyệt lại phương án mới trước khi chi. |
| Nhân viên bấm tạo chứng từ chi hai lần | Module trả về chứng từ đã có, không tạo chứng từ thứ hai. |
| Dịch vụ AI timeout, trả sai dữ liệu hoặc thiếu thông tin | Agent dừng, báo ngay cho nhân viên và không tạo hay đổi trạng thái hồ sơ. Nhân viên có thể tiếp tục xử lý tay. |
| Khách chưa gửi bằng chứng cần thiết | Agent liệt kê dữ liệu còn thiếu. Nhân viên xác nhận chuyển hồ sơ sang Chờ bổ sung. |
| Đơn online mang tới quầy hoặc đơn POS hoàn qua chuyển khoản | Kênh mua và kênh tiếp nhận được lưu riêng. Phương thức hoàn phản ánh lựa chọn đã xác nhận. Nếu nhận tiền mặt, kiểm tra người nhận, quỹ và hạn mức. |
| Khách mất hóa đơn | Nhân viên tra đơn qua liên hệ đã lưu, đối chiếu email mua hàng hoặc xác minh OTP. Sai thông tin hoặc OTP thất bại thì dừng và báo nhân viên. |
| Nhân viên nhờ agent tạo hồ sơ | Chỉ ghi hồ sơ sau yêu cầu rõ ràng, đủ trường bắt buộc và xác nhận của nhân viên có quyền. Lịch sử ghi người xác nhận và thời điểm. |

## Đánh giá đóng góp của agent

Chạy cùng một tập hồ sơ qua hai lượt: lượt thứ nhất nhân viên thao tác trực tiếp bằng biểu mẫu và quy tắc cố định; lượt thứ hai dùng agent chuẩn bị sẵn đề xuất. Cả hai lượt dùng chung bộ chính sách đổi trả và phân quyền duyệt.

| Chỉ số | Cách ghi nhận |
| --- | --- |
| Thời gian thao tác trực tiếp | Tổng thời gian nhân viên xử lý trên mỗi hồ sơ, tách riêng thời gian chờ kiểm hàng hoặc chờ kế toán xác nhận. |
| Số lần chuyển tiếp | Số lần hồ sơ phải chuyển qua lại giữa các bộ phận hoặc nhân sự khác nhau. |
| Số lần phải sửa đề xuất | Số điểm nhân viên phải chỉnh lại trên đề xuất do agent tạo ra. |
| Độ chính xác cuối ca | Đối chiếu số khoản đã hoàn, số tiền thực chi và trạng thái cuối cùng của từng hồ sơ. |

Nếu nhóm thử `Code Mode` sau MVP, dùng cùng một model và cùng tập dữ liệu để so sánh trực tiếp với phương án gọi từng công cụ MCP. Các chỉ số đối chiếu gồm độ chính xác, thời gian xử lý, chi phí trên mỗi hồ sơ và số lượt gọi công cụ, ưu tiên các ca có nhiều nguồn dữ liệu hoặc lịch sử giao dịch phức tạp để xác định nhóm ca mà `Code Mode` mang lại lợi ích rõ rệt.

## Phân tầng kiểm thử
| Tầng | Kiểm gì | Công cụ |
|---|---|---|
| Unit | 40 ca trong refund_cases_expected.csv: kết quả, số tiền, kênh chi | pytest / Odoo TransactionCase |
| Model/workflow Odoo | Chuyển trạng thái, version, record rule | Odoo test |
| Quyền | Khách A không đọc được hồ sơ khách B; bot nhận lỗi thiếu quyền | Odoo test với user khác nhau |
| Integration | Tool + LLM giả (mock) trả tool call cố định | pytest |
| AI | 80 phiếu mẫu trong tickets_phan_loai.csv: đúng nhóm, đúng định dạng JSON | Chạy thật, ghi bảng |
| E2E | Kịch bản demo 5 bước và các ca nghiệm thu bổ sung | Tay, có ảnh chụp |
| Lỗi | API AI timeout, output sai định dạng, bấm chi hai lần | Mock |
