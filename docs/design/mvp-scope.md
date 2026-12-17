# MVP và phạm vi

> Phạm vi trong file này đã cũ. Bản đang dùng là Scope List ở [SRS mục 9](../requirements/srs.md#9-scope-list) (cập nhật 17/12/2026).

## Luồng nhỏ nhất chứng minh sản phẩm chạy được

Khách gửi yêu cầu hoàn tiền cho một con chuột trong đơn gồm laptop và chuột. Agent đọc hồ sơ và chuẩn bị đề xuất. Nhân viên kiểm tra sản phẩm, hệ thống tính 400.000đ, tự duyệt nếu đạt A1–A7 và ghi nhận một lần hoàn mô phỏng. Hồ sơ chuyển sang "Đã hoàn tiền" sau khi kế toán xác nhận. Luồng này dùng yêu cầu hoàn tiền đã được xác định từ lúc tiếp nhận.

## Phân loại tính năng

| Mức | Tính năng | Lý do |
|---|---|---|
| Must | Module Odoo cài được, có chatbot gọi OpenAI hoặc Claude | Yêu cầu chính thức của mentor (slide 7) |
| Must | Tạo hồ sơ hoàn tiền theo từng dòng hàng (FR1) | Lõi của sản phẩm |
| Must | Agent đọc đơn, hồ sơ, chính sách qua công cụ và đưa đề xuất (FR2, FR4) | Giá trị chính cho nhân viên |
| Must | Kiểm tra sản phẩm, duyệt, tạo chứng từ chi mô phỏng, trạng thái hồ sơ (FR6 đến FR8) | Không có thì luồng không trọn |
| Must | Quyền: khách chỉ thấy đơn của mình; xử lý khi API AI lỗi | Bảo mật và an toàn tối thiểu |
| Must | Nhân viên tạo hồ sơ tại quầy cho đơn POS (FR9) | Nhóm chốt ngày 11/12 |
| Must | Tự duyệt hồ sơ dưới 500.000đ (FR11, BR7) | Nhóm chốt ngày 10/12 |
| Must | Tra cứu chính sách có mã quy định (FR10) | Hỗ trợ nhân viên trả lời đúng |
| Must | Dữ liệu mẫu và bảng kết quả mong đợi | Cần để kiểm thử và demo |
| Must | Kiểm tra trường bắt buộc, phiên bản hồ sơ và phần đã hoàn trước khi duyệt hoặc ghi chứng từ (FR3, BR3, BR6) | Giữ số tiền và trách nhiệm kiểm tra nhất quán |
| Should | Phân loại 5 nhóm và gợi ý đổi, sửa (FR12, FR14) | Giảm yêu cầu đi sai hướng |
| Should | OCR ảnh hóa đơn để tự điền mã đơn (FR13) | Chọn phương án sau POC. Luồng chính nhận thông tin nhập tay |
| Could | Agent trả lời tiến độ trực tiếp cho khách (FR5) | Nhóm chốt agent chủ yếu phục vụ nhân viên |
| Could | Tách công cụ ra máy chủ MCP, thử `Code Mode` | Chỉ làm khi luồng chính đã xong |
| Out | Chi tiền thật qua ngân hàng | Môn học không yêu cầu; demo dùng chứng từ mô phỏng trong Odoo |
| Out | Tự tạo đơn đổi hàng, hủy đơn, đơn từ sàn thương mại điện tử | Agent chỉ gợi ý đổi; đơn sàn đi theo quy trình của sàn |

## Ma trận giá trị và công sức

| | Công sức thấp | Công sức cao |
|---|---|---|
| **Giá trị cao** | Làm trước: tạo hồ sơ, tính tiền và tự duyệt bằng code, tra cứu chính sách, dữ liệu mẫu, quyền portal | Chia nhỏ và lên kế hoạch kỹ: chatbot gọi công cụ trong Odoo, tạo hồ sơ tại quầy cho đơn POS, phân loại 5 nhóm |
| **Giá trị thấp** | Làm nếu còn thời gian: agent trả lời tiến độ cho khách | Có thể làm sau MVP: máy chủ MCP riêng, `Code Mode`. Ngoài phạm vi dự án: chi tiền thật |

OCR hóa đơn có giá trị cao nhưng công sức và rủi ro đều cao, nên nhóm làm POC trước rồi mới quyết định đưa vào MVP.
