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

## Ánh xạ kiểm chứng theo tính năng Must

Mọi tính năng mức **Must** trong [MVP và phạm vi](../design/mvp-scope.md) đều có ít nhất một cách kiểm chứng đo được trước khi nghiệm thu:

| Tính năng Must | Tham chiếu | Cách verify |
|---|---|---|
| Module Odoo cài được, có chatbot gọi OpenAI hoặc Claude | Slide 7, NFR2 | Cài mới `refund_agent` trên database Odoo 19 sạch; gửi 1 câu hỏi thử qua chatbot (mock hoặc sandbox key), xác nhận trả về phản hồi hợp lệ và log không lộ API key hay dữ liệu nhạy cảm. |
| Tạo hồ sơ hoàn tiền theo từng dòng hàng | FR1 | Chạy demo bước 1 trên đơn `SO001` (chọn riêng `SP02`, SL 1, lý do hỏng); kiểm tra từ chối khi thiếu trường bắt buộc hoặc khi SL yêu cầu > SL đã mua. |
| Agent đọc đơn, hồ sơ, chính sách qua công cụ và đưa đề xuất | FR2, FR4 | Chạy demo bước 2 (đề xuất 400.000đ kèm mã `CS-2.1`, `CS-8.1`), ca thiếu bằng chứng chuyển `Chờ bổ sung`, và chạy `pytest` integration với LLM mock trả tool call cố định. |
| Kiểm tra sản phẩm, duyệt, tạo chứng từ chi mô phỏng, trạng thái hồ sơ | FR6–FR8 | Chạy demo bước 3–5 (RC01), ca RC04 (trưởng ca duyệt), ca bấm tạo chứng từ chi hai lần (không tạo trùng), và ca sửa SL sau duyệt (yêu cầu duyệt lại). |
| Quyền: khách chỉ thấy đơn của mình; xử lý khi API AI lỗi | NFR3, NFR5 | Chạy Odoo test record rule (khách A không đọc được đơn/hồ sơ khách B, bot nhận lỗi thiếu quyền); chạy mock AI timeout/sai JSON (agent dừng, báo nhân viên xử lý tay); chạy ca prompt injection (NFR3). |
| Nhân viên tạo hồ sơ tại quầy cho đơn POS | FR9 | Chạy ca RC03 (POS001, tiền mặt tại quầy), ca đơn online mang tới quầy / POS hoàn chuyển khoản, ca mất hóa đơn xác minh email hoặc OTP, và ca nhân viên nhờ agent tạo hồ sơ sau xác nhận. |
| Tự duyệt hồ sơ dưới 500.000đ | FR11, BR7 | Chạy unit test 40 ca (`test_refund_rules_ref.py` / Odoo `TransactionCase`): RC01, RC03, RC11, RC14 tự duyệt; các ca trượt từng điều kiện A1–A7 (RC04, RC09, RC10, RC36, RC37...) chuyển chờ duyệt và ghi rõ điều kiện trượt. |
| Tra cứu chính sách có mã quy định | FR10 | Hỏi agent tình huống có trong `policy.csv` (ví dụ AirPods mở hộp → trả lời đúng quy định kèm mã `CS-3.2`) và tình huống ngoài chính sách (báo rõ "chưa có quy định", đề nghị hỏi quản lý, không tự suy diễn). |
| Dữ liệu mẫu và bảng kết quả mong đợi | Dữ liệu mô phỏng | Chạy `python -m pytest tests -q` kiểm tra đủ 300 đơn, 40 ca tính tiền khớp 100% `refund_cases_expected.csv`, 80 phiếu phân loại (≥ 10 phiếu/nhóm), 25 quy định và tái lập y nguyên theo seed 2026. |
| Kiểm tra trường bắt buộc, phiên bản hồ sơ và phần đã hoàn trước khi duyệt hoặc ghi chứng từ | FR3, BR3, BR6 | Kiểm tra ca đề xuất lập trên version cũ bị từ chối (FR3), ca RC07 chặn vượt SL (`BR3`), ca hai hồ sơ đồng thời tranh chấp một khoản tiền, ca sửa SL sau duyệt (`BR6`) và ca thiếu trường bắt buộc. |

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
| Agent trả đề xuất lập trên version hồ sơ cũ (FR3) | Website/module từ chối ghi đề xuất cũ và yêu cầu agent đánh giá lại trên version mới nhất. |
| Nhân viên hỏi tình huống có và chưa có trong chính sách (FR10) | Tình huống có quy định trả kèm đúng mã `CS-x.y`; tình huống chưa quy định báo rõ "chưa có quy định" và đề nghị hỏi quản lý, không tự suy diễn. |
| Khách chèn câu lệnh điều khiển trong mô tả/ticket (NFR3) | Agent xem nội dung khách nhập là dữ liệu, không tự đổi trạng thái/duyệt, phân loại về `escalate` và không lộ API key hay dữ liệu nhạy cảm (NFR2). |
| Tạo hồ sơ thiếu trường bắt buộc (FR1, FR9) | Hệ thống từ chối lưu hồ sơ và báo rõ các trường cần bổ sung. |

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

## Tiêu chí đạt (Exit criteria)

- **100% (40/40)** ca trong `data/mau/refund_cases_expected.csv` khớp giữa code tính tiền, quy định và kết quả mong đợi.
- **100%** ca kiểm tra quyền truy cập, chống chi trùng, kiểm tra version hồ sơ, đơn chưa thu tiền và xử lý lỗi API AI đều đạt kết quả kỳ vọng.
- **Tối thiểu 64/80 phiếu (≥ 80%)** trên `data/mau/tickets_phan_loai.csv` phân loại đúng nhóm, và **100%** ca cần chuyển nhân viên đều vào hàng đợi.
- Hoàn thành trọn vẹn kịch bản demo 5 bước (`RC01`) cùng hai nhánh bổ sung là trưởng ca duyệt (`RC04`) và hoàn tiền mặt tại quầy (`RC03`).
