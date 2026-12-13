# Đặc tả yêu cầu phần mềm (SRS)
Tài liệu theo format SRS đã học trên lớp, chỉ ghi nội dung riêng của dự án.

## 1. Tổng quan
Mục đích, phạm vi và những gì nằm ngoài phạm vi được mô tả trong [Project Brief](product-brief.md).

## 2. Actor
| Actor | Mô tả |
|---|---|
| Khách | Tạo yêu cầu trả hàng, hỏi tiến độ |
| Chatbot (agent) | Tra cứu, đề xuất, soạn phản hồi. Không duyệt, không chi |
| Kho hoặc nhân viên quầy | Ghi số lượng và tình trạng sản phẩm nhận lại |
| Nhân viên quầy/CSKH | Tạo refund thay khách (tại quầy, đơn POS), tra cứu chính sách, xử lý hàng đợi |
| Người duyệt | Duyệt hoặc từ chối phương án |
| Kế toán | Xác nhận chứng từ chi khi chi tay |
| Hệ thống (module Odoo) | Kiểm quyền, tính lại tiền, tạo chứng từ chi, lưu kết quả |

## 3. Use case
| ID | Use case | Actor chính |
|---|---|---|
| UC1 | Tạo yêu cầu trả hàng | Khách |
| UC2 | Hỏi tiến độ hoàn tiền qua chatbot | Khách |
| UC3 | Lập đề xuất hoàn tiền | Chatbot |
| UC4 | Ghi kết quả kiểm hàng | Kho |
| UC5 | Duyệt / từ chối | Người duyệt |
| UC6 | Tạo chứng từ chi và xác nhận kết quả | Hệ thống, Kế toán |
| UC7 | Tạo refund tại quầy / cho khách không mua qua app | Nhân viên quầy |
| UC8 | Tra cứu chính sách hoàn tiền | Nhân viên |
| UC9 | Duyệt tự động ca thường | Hệ thống |
| UC10 | Phân loại ticket: hoàn tiền, đổi sản phẩm, sửa chữa, tư vấn hoặc chuyển nhân viên | Chatbot |
| UC11 | Đọc ảnh hóa đơn, tự điền form | Hệ thống + Chatbot |
| UC12 | Gom hồ sơ vào hàng đợi, nhân viên xem/sửa | Nhân viên |

## 4. Yêu cầu chức năng
| ID | Input | Xử lý | Output | UC |
|---|---|---|---|---|
| FR1 | Mã đơn, món, SL, lý do (4 loại), ảnh | Kiểm khách là chủ đơn; SL ≤ SL đã mua | Hồ sơ mới, trạng thái "Mới" | UC1 |
| FR2 | Mã hồ sơ | Chatbot gọi các công cụ đọc `doc_ho_so`, `tim_don_hang`, `tra_chinh_sach`, rồi `tinh_de_xuat` để lấy số tiền do code tính | Đề xuất có cấu trúc: món, số tiền, căn cứ, điều khoản, thông tin thiếu | UC3 |
| FR3 | Đề xuất + version | Từ chối nếu version hồ sơ đã đổi | Đề xuất được lưu hoặc yêu cầu chạy lại | UC3 |
| FR4 | Hồ sơ thiếu ảnh/thông tin | Chatbot liệt kê thiếu gì | Trạng thái "Chờ bổ sung" + nội dung cần bổ sung | UC3 |
| FR5 | Câu hỏi của khách | Tìm hồ sơ theo đơn của chính khách, đọc trạng thái | Câu trả lời đúng trạng thái; không tìm thấy hoặc không có quyền thì báo rõ | UC2 |
| FR6 | SL thực nhận, tình trạng | Lưu, tăng version | "Chờ duyệt" | UC4 |
| FR7 | Quyết định duyệt | Gắn với mã đơn, giao dịch, số tiền, kênh chi | "Đã duyệt" hoặc "Từ chối" + lý do | UC5 |
| FR8 | Hồ sơ đã duyệt | Kiểm quyền, tính lại tiền và phần còn được hoàn. Ghi nhận một lần hoàn kèm chứng từ tương ứng: hóa đơn điều chỉnh giảm và phiếu chi cho đơn online hoặc đơn POS trả hàng tại quầy. Gửi lại cùng yêu cầu thì trả kết quả đã ghi nhận | Hồ sơ "Đang chi"; chuyển "Đã hoàn tiền" khi kế toán xác nhận | UC6 |
| FR9 | Mã đơn POS/số hóa đơn hoặc SĐT, món, SL, lý do, tình trạng | Nhân viên tạo hồ sơ thay khách; xác minh bằng hóa đơn + SĐT | Hồ sơ kênh "tại quầy" | UC7 |
| FR10 | Câu hỏi chính sách | Agent tìm điều khoản `refund.policy` | Câu trả lời + mã điều khoản; không có thì "chưa quy định" | UC8 |
| FR11 | Hồ sơ "Chờ duyệt" | Kiểm A1–A7 bằng code | Tự duyệt hoặc vào hàng đợi + điều kiện trượt | UC9 |
| FR12 | Ticket (mô tả + ảnh) | Agent hiểu ý định, code kiểm hạn. Yêu cầu thiếu căn cứ để phân loại được chuyển nhân viên theo quy trình | Một trong năm nhãn nghiệp vụ ở UC10, kèm lý do và gợi ý (JSON) | UC10 |
| FR13 | Ảnh hóa đơn | OCR → JSON, tìm & đối chiếu đơn | Form điền sẵn, trường lệch tô đỏ | UC11 |
| FR14 | Nhãn exchange/repair | Tìm sản phẩm thay thế còn tồn / thông tin bảo hành | ≤ 3 gợi ý | UC10 |
| FR15 | Danh sách hồ sơ | Lọc theo trạng thái, kênh, điều kiện trượt | Hàng đợi; sửa → tăng version, ghi chatter | UC12 |

Trạng thái hồ sơ dùng chung theo [bảng trạng thái trong quy trình hoàn tiền](../business/refund-workflow.md#4-trạng-thái-của-hồ-sơ-hoàn-tiền).

## 5. Business rule
| ID | Quy tắc | Nguồn |
|---|---|---|
| BR1 | Tiền hoàn = giá thực trả từng món × SL đủ điều kiện | refund-workflow › Quy tắc tính |
| BR2 | Giảm giá chỉ phân bổ cho món được áp mã; thiếu căn cứ thì chuyển người kiểm | như trên |
| BR3 | Đã hoàn + đang xử lý + sắp gửi ≤ số tiền thực thu | như trên |
| BR4 | Đơn chưa thu tiền thì hoàn 0đ, không phát sinh lệnh chi | refund-workflow › Ngoại lệ |
| BR5 | Chỉ "Đã hoàn tiền" khi kế toán xác nhận chứng từ chi trong Odoo | technical-abstract |
| BR6 | Dữ liệu đổi sau khi duyệt thì phải tính lại và duyệt lại | refund-workflow › Duyệt |
| BR7 | Duyệt tự động khi tiền hoàn **< 500.000đ** (chốt 10/12) và đạt A2–A7 | chinh-sach-doi-tra.md CS-8 |
| BR8 | Ma trận tình trạng × thời gian: hoàn 7 ngày (đổi ý đã mở trừ 10%), đổi 30 ngày, sau đó bảo hành; hàng đặc thù và hao hụt theo CS-3, CS-4 | chinh-sach-doi-tra.md CS-2..CS-4 |
| BR9 | Dữ liệu OCR chỉ để tìm đơn; số tiền luôn lấy từ Odoo | ocr-hoa-don.md |
| BR10 | Phân loại quyết định hạn/điều kiện bằng code; LLM chỉ hiểu ý định | phan-loai-yeu-cau.md |

## 6. Yêu cầu phi chức năng
| ID | Yêu cầu |
|---|---|
| NFR1 | Chatbot trả đề xuất trong ≤ 30 giây/hồ sơ (giả định, đo ở POC) |
| NFR2 | Không đưa API key, số tài khoản khách vào prompt/log |
| NFR3 | Nội dung khách nhập chỉ là dữ liệu, không là lệnh (chống prompt injection) |
| NFR4 | Mỗi tool phân biệt 3 lỗi: thiếu dữ liệu / thiếu quyền / nguồn gián đoạn |
| NFR5 | API AI lỗi hoặc timeout thì hồ sơ vẫn xử lý tay được |

## 7. Giả định
- Chạy trên Odoo 19 CE; chi tiền mô phỏng bằng chứng từ trong Odoo; chính sách đổi trả mô phỏng ([chinh-sach-doi-tra.md](../business/chinh-sach-doi-tra.md)); dữ liệu mẫu ([data-mau.md](../testing/data-mau.md)).

## 8. Acceptance criteria
Dùng kịch bản demo 5 bước và 8 ca nghiệm thu ở [test-strategy.md](../testing/test-strategy.md), cùng 40 ca trong `data/mau/refund_cases_expected.csv` (mỗi ca có kết quả cần quan sát, test được).
