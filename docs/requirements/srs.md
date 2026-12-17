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
| Nhân viên quầy/CSKH | Xác minh dữ liệu, tiếp nhận đơn online hoặc POS tại quầy, tạo hồ sơ hoặc yêu cầu agent tạo trong quyền hạn |
| Người duyệt | Duyệt hoặc từ chối phương án |
| Kế toán | Xác nhận chứng từ chi để hồ sơ chuyển sang Đã hoàn tiền |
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
| UC7 | Tạo hồ sơ tại quầy cho đơn mua online hoặc tại quầy | Nhân viên quầy |
| UC8 | Tra cứu chính sách hoàn tiền | Nhân viên |
| UC9 | Duyệt tự động ca thường | Hệ thống |
| UC10 | Phân loại ticket: hoàn tiền, đổi sản phẩm, sửa chữa, tư vấn hoặc chuyển nhân viên | Chatbot |
| UC11 | Đọc ảnh hóa đơn, tự điền form | Hệ thống + Chatbot |
| UC12 | Gom hồ sơ vào hàng đợi, nhân viên xem/sửa | Nhân viên |

## 4. Yêu cầu chức năng
| ID | Input | Xử lý | Output | UC | BR |
|---|---|---|---|---|---|
| FR1 | Mã đơn, món, SL, lý do (4 loại), ảnh | Kiểm khách là chủ đơn; SL ≤ SL đã mua | Hồ sơ mới, trạng thái "Mới" | UC1 | BR1, BR3 |
| FR2 | Mã hồ sơ | Chatbot gọi các công cụ đọc `doc_ho_so`, `tim_don_hang`, `tra_chinh_sach`, rồi `tinh_de_xuat` để lấy số tiền do code tính | Đề xuất có cấu trúc: món, số tiền, căn cứ, điều khoản, thông tin thiếu | UC3 | BR1, BR2, BR3, BR4, BR8 |
| FR3 | Đề xuất + version | Từ chối nếu version hồ sơ đã đổi | Đề xuất được lưu hoặc yêu cầu chạy lại | UC3 | BR6 |
| FR4 | Hồ sơ thiếu ảnh/thông tin | Chatbot liệt kê thiếu gì | Trạng thái "Chờ bổ sung" + nội dung cần bổ sung | UC3 | BR2, BR8 |
| FR5 | Câu hỏi của khách | Tìm hồ sơ theo đơn của chính khách, đọc trạng thái | Câu trả lời đúng trạng thái; không tìm thấy hoặc không có quyền thì báo rõ | UC2 | BR5 |
| FR6 | Số lượng thực nhận, tình trạng | Người kiểm hàng ghi kết quả và hệ thống tăng số phiên bản | Kết quả kiểm hàng để tính tiền và xét điều kiện duyệt | UC4 | BR6, BR8 |
| FR7 | Quyết định duyệt | Gắn với mã đơn, giao dịch, số tiền, kênh chi | "Đã duyệt" hoặc "Từ chối" + lý do | UC5 | BR6, BR7 |
| FR8 | Hồ sơ đã duyệt, phương thức hoàn đã xác nhận | Odoo kiểm quyền, số tiền, phần còn được phép hoàn và điều kiện phương thức chi. Ghi một lần hoàn kèm chứng từ mô phỏng theo đơn gốc và phương thức khách chọn. Gửi lại cùng yêu cầu thì trả kết quả đã ghi nhận | Hồ sơ "Đang chi"; chuyển "Đã hoàn tiền" khi kế toán xác nhận | UC6 | BR3, BR4, BR5, BR6 |
| FR9 | Mã đơn hoặc hóa đơn, thông tin xác minh, sản phẩm, số lượng, lý do và tình trạng | Nhân viên tiếp nhận cả đơn online và POS. Mất hóa đơn thì đối chiếu email hoặc xác minh OTP dùng thông tin liên hệ của đơn gốc. Chỉ tạo khi đủ trường bắt buộc. Agent gọi công cụ tạo hồ sơ nếu nhân viên yêu cầu sau khi xác nhận | Hồ sơ có kênh tiếp nhận "tại quầy", giữ kênh mua ban đầu | UC7 | BR3, BR8 |
| FR10 | Câu hỏi chính sách | Agent tìm điều khoản `refund.policy` | Câu trả lời + mã điều khoản; không có thì "chưa quy định" | UC8 | BR8 |
| FR11 | Hồ sơ đủ dữ liệu, có kết quả kiểm hàng và đề xuất | Kiểm A1–A7 bằng code | Đã duyệt nếu đạt. Nếu chưa đạt, đưa vào Chờ duyệt và ghi điều kiện trượt | UC9 | BR7 |
| FR12 | Ticket (mô tả + ảnh) | Agent hiểu ý định, code kiểm hạn. Yêu cầu thiếu căn cứ để phân loại được chuyển nhân viên theo quy trình | Một trong năm nhãn nghiệp vụ ở UC10, kèm lý do và gợi ý (JSON) | UC10 | BR8, BR10 |
| FR13 | Ảnh hóa đơn | OCR → JSON, tìm & đối chiếu đơn | Form điền sẵn, trường lệch tô đỏ | UC11 | BR9 |
| FR14 | Nhãn exchange/repair | Tìm sản phẩm thay thế còn tồn / thông tin bảo hành | ≤ 3 gợi ý | UC10 | BR8 |
| FR15 | Danh sách hồ sơ | Lọc theo trạng thái, kênh và điều kiện trượt. Nhân viên sửa trường trong quyền hạn, dữ liệu bắt buộc luôn được kiểm tra. Nếu thay đổi phương án đã duyệt, phải duyệt lại | Hàng đợi và lịch sử gồm nội dung sửa, người sửa, thời điểm, số phiên bản | UC12 | BR6 |

Hồ sơ có 9 trạng thái theo [bảng trạng thái trong quy trình hoàn tiền](../business/refund-workflow.md#4-trạng-thái-của-hồ-sơ-hoàn-tiền).

## 5. Business rule
| ID | Quy tắc | Nguồn |
|---|---|---|
| BR1 | Tiền hoàn = giá thực trả từng món × SL đủ điều kiện | refund-workflow › Quy tắc tính |
| BR2 | Giảm giá chỉ phân bổ cho món được áp mã; thiếu căn cứ thì chuyển người kiểm | như trên |
| BR3 | Đã hoàn + đang xử lý + sắp gửi ≤ số tiền thực thu | như trên |
| BR4 | Đơn chưa thu tiền thì hoàn 0đ, không phát sinh lệnh chi | refund-workflow › Ngoại lệ |
| BR5 | Chỉ "Đã hoàn tiền" khi kế toán xác nhận chứng từ chi trong Odoo | technical-abstract |
| BR6 | Nếu dữ liệu sau duyệt thay đổi, phải xác minh lại, tính lại nếu ảnh hưởng số tiền và duyệt lại trước khi chi | refund-workflow › Duyệt |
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
| NFR5 | Khi API lỗi, thiếu dữ liệu hoặc kết quả không hợp lệ, agent dừng thao tác và báo ngay cho nhân viên xử lý tay |

## 7. Giả định
- Chạy trên Odoo 19 CE; chi tiền mô phỏng bằng chứng từ trong Odoo; chính sách đổi trả mô phỏng ([chinh-sach-doi-tra.md](../business/chinh-sach-doi-tra.md)); dữ liệu mẫu ([data-mau.md](../testing/data-mau.md)).

## 8. Acceptance criteria
Dùng kịch bản demo 5 bước và các ca nghiệm thu ở [test-strategy.md](../testing/test-strategy.md), cùng 40 ca trong `data/mau/refund_cases_expected.csv` (mỗi ca có kết quả cần quan sát, test được).

## 9. Scope List

Phạm vi bàn giao trong 7 tuần (14/12/2026–31/01/2027), khớp 33 việc làm tính năng trên Jira (H01–H10, T01–T13, Q01–Q10). 16 việc còn lại không phải tính năng nên không liệt kê ở đây: tích hợp cuối H11, kiểm thử P01–P13, báo cáo Q11 và kịch bản bảo vệ Q12. Căn cứ phân mức: [01 Định hướng, mục Ngân sách công sức](https://github.com/thanhhau15112000-dev/impossible/blob/5faaf6e/docs/design/design-direction.md#L18-L26).

- **P0 · Luồng chính** → In Scope, Priority **High**, thuộc MVP.
- **P1 · Tích hợp trong MVP** → In Scope, Priority **Medium**, vẫn thuộc MVP (làm sau khi xong P0).
- **P2 · Sau MVP** → Out of Scope, Priority **Low**.
- Nhóm nâng 2 tính năng lên **High** vì quan trọng với luồng demo: lập phiếu nhận trả (agent lập sau khi có xác nhận) và phân loại hướng xử lý.

**Cột "Odoo hỗ trợ"** cho biết phần nào Odoo 19 Community đã có, phần nào nhóm phải tự thiết kế:

| Giá trị | Nghĩa |
|---|---|
| Có sẵn | Odoo 19 Community đã có chức năng này, nhóm chỉ cấu hình, nạp dữ liệu hoặc gọi lại |
| Mở rộng | Odoo Community chưa có, nhóm thiết kế và viết thêm trong `refund_agent` (model, logic, giao diện) |

**Tổng hợp:** In Scope có 34 tính năng (6 có sẵn, 28 mở rộng). Out of Scope có 7 tính năng (4 có sẵn, 3 mở rộng).

Các tính năng In Scope có sẵn trong Odoo:

| Tính năng | Odoo đã có gì | Nhóm làm gì |
|---|---|---|
| Cài addon hoàn tiền | Cơ chế cài và nâng cấp module | Viết manifest, khai báo phụ thuộc, dữ liệu khởi tạo |
| Phân quyền theo nhóm và công ty | Nhóm quyền `res.groups`, quyền model, luật bản ghi `ir.rule` | Khai báo nhóm và luật cho model mới |
| Cửa hàng mẫu GocSetUp | Model đơn, khách, sản phẩm, thanh toán chuẩn | Nạp dữ liệu mẫu qua addon `gocsetup_demo` |
| Đọc dữ liệu đơn, giao nhận, thực thu | `sale.order`, `pos.order`, `account.move`, `pos.payment`, `stock.move.line` | Viết lớp đọc chung cho Sales và POS |
| Lập phiếu nhận trả trên Odoo | Chức năng trả hàng của kho (`stock.return.picking`) | Gọi từ Ticket và từ công cụ agent, chặn lập trùng |
| Thông báo email hoặc SMS | Mẫu email `mail.template`, gửi thư qua `mail` | Soạn mẫu và gắn vào các bước của Ticket. SMS cần mua tín dụng dịch vụ của Odoo |

Ba tính năng xếp **Mở rộng** dù Odoo có sẵn khung giao diện, vì dữ liệu và logic là của nhóm:

- **Danh sách và chi tiết Ticket:** view danh sách, form có sẵn, nhưng model Ticket do nhóm tạo.
- **Dashboard hoàn tiền:** view biểu đồ, pivot có sẵn, nhưng chạy trên dữ liệu Ticket mới.
- **Khách gửi yêu cầu trên portal:** trang "Đơn của tôi" có sẵn, nhưng nút, biểu mẫu và controller gửi yêu cầu do nhóm viết.

### In Scope

| Functional Group | Feature | Description | Scope | Priority | MVP | Odoo hỗ trợ | Thành phần Odoo dùng / phần tự làm | Việc |
|---|---|---|---|---|---|---|---|---|
| Nền tảng addon và dữ liệu demo | Cài addon hoàn tiền | Cài `refund_agent` độc lập vào Odoo 19 Community đang có Sales, POS, kho, kế toán. Nâng cấp không mất dữ liệu, không nhân đôi nút | In Scope | High | Có | Có sẵn | Cơ chế cài và nâng cấp module của Odoo; nhóm viết manifest, phụ thuộc, dữ liệu khởi tạo | H01, H02 |
| Nền tảng addon và dữ liệu demo | Phân quyền theo nhóm và công ty | Người không có quyền không thấy menu; nhân viên chỉ thấy Ticket của công ty mình | In Scope | High | Có | Có sẵn | Nhóm quyền `res.groups`, quyền model, luật bản ghi `ir.rule` có sẵn; nhóm khai báo nhóm và luật cho model mới | H02, H04 |
| Nền tảng addon và dữ liệu demo | Cửa hàng mẫu GocSetUp | Addon `gocsetup_demo` có khách, sản phẩm, đơn Sales và POS, thanh toán; cài lại không tạo trùng | In Scope | High | Có | Có sẵn | Model đơn, khách, sản phẩm chuẩn; nhóm đóng gói dữ liệu mẫu vào addon | H03 |
| Nền tảng addon và dữ liệu demo | Đọc dữ liệu đơn, giao nhận, thực thu | Lấy giá thực trả, mốc giao, tiền đã thu và lịch sử hoàn của từng dòng bán | In Scope | High | Có | Có sẵn | Đọc `sale.order`, `pos.order`, `account.move`, `pos.payment`, `stock.move.line`; nhóm viết lớp đọc chung | H05 |
| Nền tảng addon và dữ liệu demo | Hồ sơ Ticket và lịch sử | Ticket theo từng dòng hàng, có phiên bản và lịch sử sự kiện | In Scope | High | Có | Mở rộng | Helpdesk là bản Enterprise nên tự làm `refund.case`, `refund.case.line` (dòng Ticket), `refund.event` (lịch sử); dùng chatter `mail.thread` có sẵn để theo dõi | H04 |
| Nền tảng addon và dữ liệu demo | Chống ghi lặp khi thao tác đồng thời | Hai yêu cầu cùng lúc không làm hoàn hoặc chi trùng; gửi lại không tạo bản ghi thứ hai | In Scope | High | Có | Mở rộng | Khóa dòng của PostgreSQL qua ORM, khóa theo mã yêu cầu | H10 |
| Tiếp nhận và tra cứu Ticket | Tra cứu đơn | Tìm đơn Sales hoặc POS theo mã đơn, SĐT; nhiều kết quả thì cho chọn; chưa xác minh thì che dữ liệu riêng | In Scope | High | Có | Mở rộng | Tìm kiếm qua ORM trên đơn có sẵn; dịch vụ tra cứu và che dữ liệu do nhóm viết | T02 |
| Tiếp nhận và tra cứu Ticket | Danh sách và chi tiết Ticket | Nhân viên lọc Ticket theo trạng thái, người phụ trách; xem đủ thông tin trên form | In Scope | High | Có | Mở rộng | View danh sách, form, tìm kiếm chuẩn của Odoo cho model mới | T01 |
| Tiếp nhận và tra cứu Ticket | Vòng đời Ticket | Ticket chuyển trạng thái đúng thứ tự, có người phụ trách và lịch sử | In Scope | High | Có | Mở rộng | Trạng thái và hàm chuyển do nhóm viết; giao việc dùng activity có sẵn | T04 |
| Tiếp nhận và tra cứu Ticket | Khách gửi yêu cầu trên portal | Khách gửi yêu cầu trả hàng từ trang chi tiết đơn của mình | In Scope | High | Có | Mở rộng | Trang "Đơn của tôi" của `portal` và `sale` có sẵn; nhóm thêm nút, biểu mẫu và controller | T03 |
| Chính sách và tính tiền hoàn | Chính sách theo phiên bản | Cửa hàng tự nhập chính sách theo phiên bản và ngày hiệu lực; đơn cũ dùng bản lúc mua | In Scope | High | Có | Mở rộng | Odoo không có model chính sách hoàn; tự làm `refund.policy` | Q02, Q04 |
| Chính sách và tính tiền hoàn | Kiểm điều kiện hoàn | Xét thời hạn, tình trạng hàng, bằng chứng theo chính sách đã cấu hình; trả kết quả có căn cứ | In Scope | High | Có | Mở rộng | Logic Python của nhóm | Q01, Q03 |
| Chính sách và tính tiền hoàn | Tính tiền hoàn | Tính theo giá thực trả, chính sách và tiền đã thu; phân biệt chưa biết và 0đ | In Scope | High | Có | Mở rộng | Logic Python dùng chung cho biểu mẫu và agent | Q05 |
| Chính sách và tính tiền hoàn | Voucher, trả lẻ và trả cả nhóm | Tính ưu đãi mất hiệu lực khi trả lẻ, xác định khi nào phải trả cả nhóm (D21a) | In Scope | High | Có | Mở rộng | Đọc chương trình ưu đãi `sale_loyalty`, `pos_loyalty` có sẵn; phân bổ do nhóm tính | Q06 |
| Chính sách và tính tiền hoàn | Lưu kết quả đánh giá | Mỗi lần tính lưu một bản đề xuất có căn cứ theo phiên bản Ticket | In Scope | High | Có | Mở rộng | Tự làm `refund.assessment` | Q07 |
| Chính sách và tính tiền hoàn | Phân loại hướng xử lý | Xác định hoàn, đổi, bảo hành, sửa chữa hoặc chuyển nhân viên | In Scope | High | Có | Mở rộng | Logic của nhóm. Nhóm nâng từ P1 lên High | Q08 |
| Chính sách và tính tiền hoàn | Biểu mẫu thiết lập, tách người duyệt và người chi | Áp dụng chính sách theo phạm vi; người duyệt và người chi là hai người khác nhau | In Scope | Medium | Có | Mở rộng | Nhóm quyền `res.groups` có sẵn; biểu mẫu thiết lập do nhóm làm | Q10 |
| Kiểm hàng, xác nhận và duyệt | Giữ số lượng, chặn trùng serial | Không hoàn vượt số đã mua; một serial không nằm trong hai Ticket | In Scope | High | Có | Mở rộng | Đọc serial `stock.lot` có sẵn; giữ số lượng do nhóm viết | T05 |
| Kiểm hàng, xác nhận và duyệt | Nhận và kiểm hàng | Ghi số thực nhận và tình trạng, tách khỏi lời khách khai; chưa kiểm thì chưa duyệt | In Scope | High | Có | Mở rộng | Form kiểm hàng trên dòng Ticket | T06 |
| Kiểm hàng, xác nhận và duyệt | Lập phiếu nhận trả trên Odoo | Lập phiếu nhập hàng trả về kho, không lập trùng. Agent lập sau khi người có quyền xác nhận | In Scope | High | Có | Có sẵn | Wizard trả hàng `stock.return.picking` có sẵn; nhóm gọi từ Ticket và công cụ agent. Nhóm nâng từ P1 lên High | T06, H08 |
| Kiểm hàng, xác nhận và duyệt | Khách xác nhận, nhân viên duyệt | Khách xác nhận phương án trên portal; người có quyền duyệt đúng phiên bản khách đã đồng ý | In Scope | High | Có | Mở rộng | Approvals là bản Enterprise nên tự làm; trang xác nhận trên `portal` | T07 |
| Kiểm hàng, xác nhận và duyệt | Bằng chứng ảnh, video, quét hóa đơn | Khách và nhân viên gửi ảnh, video; đọc mã từ ảnh hóa đơn, lỗi thì nhập tay; dọn file hết hạn | In Scope | Medium | Có | Mở rộng | Lưu file bằng `ir.attachment` có sẵn; OCR hóa đơn của Odoo là bản Enterprise nên tự làm | T08 |
| Chi tiền mô phỏng và quyết toán | Chứng từ chi mô phỏng | Lập đúng một chứng từ chi mô phỏng cho đề xuất đã duyệt, phân bổ về khoản đã thu | In Scope | High | Có | Mở rộng | Không ghi thanh toán thật; tự làm `refund.payout`, `refund.payout.line` và `refund.allocation` (phân bổ về khoản đã thu) | T09 |
| Chi tiền mô phỏng và quyết toán | Chống chi trùng và đối soát | Gửi lại không chi lần hai; mất phản hồi thì giữ chờ đối soát | In Scope | High | Có | Mở rộng | Logic của nhóm | T10 |
| Chi tiền mô phỏng và quyết toán | Bồi thường, phương thức hoàn, khiếu nại | Ghi bồi thường riêng; khiếu nại trước và sau khi chi xử lý khác nhau; đóng và mở lại Ticket | In Scope | High | Có | Mở rộng | Logic của nhóm | Q09 |
| AI Agent | Công cụ đọc cho agent | Tìm đơn, đọc hồ sơ, tra chính sách, tính đề xuất; mọi công cụ kiểm quyền người dùng | In Scope | High | Có | Mở rộng | Module AI của Odoo là bản Enterprise; nhóm gọi API mô hình từ dịch vụ Python | H06 |
| AI Agent | Điều phối agent, ngắt khi AI lỗi | Agent trả lời có cấu trúc, dẫn nguồn; AI lỗi hoặc quá thời gian thì nhân viên làm tiếp trên biểu mẫu | In Scope | High | Có | Mở rộng | Logic của nhóm | H07 |
| AI Agent | Thao tác ghi có xác nhận | Agent tạo nháp Ticket, lập phiếu nhận trả sau khi người có quyền xác nhận | In Scope | High | Có | Mở rộng | Logic của nhóm, gọi wizard trả hàng có sẵn | H08 |
| AI Agent | Hỏi agent trong Ticket | Nhân viên hỏi ngay trên form Ticket, thấy nguồn và xác nhận thao tác | In Scope | High | Có | Mở rộng | Thành phần giao diện web của nhóm trên form Ticket | T11 |
| Vận chuyển, theo dõi và dashboard | Vận đơn GHN | Tạo và tra vận đơn GHN; thiếu dữ liệu thì báo rõ | In Scope | Medium | Có | Mở rộng | Odoo không có kết nối GHN; nhóm gọi API GHN | H09 |
| Vận chuyển, theo dõi và dashboard | Thông báo email hoặc SMS | Gửi thông báo cho khách qua một kênh | In Scope | Medium | Có | Có sẵn | Mẫu email `mail.template` có sẵn; SMS của Odoo cần mua tín dụng dịch vụ | H09 |
| Vận chuyển, theo dõi và dashboard | Theo dõi Ticket trên portal | Khách xem trạng thái Ticket và vận chuyển trên trang của mình | In Scope | High | Có | Mở rộng | Trang `portal` có sẵn; nhóm thêm trang theo dõi Ticket | T13 |
| Vận chuyển, theo dõi và dashboard | Bàn giao đổi hàng và bảo hành | Ghi nhận khách đã nhận hàng đổi hoặc chuyển sang bảo hành, lưu xác nhận bàn giao rồi đóng Ticket | In Scope | Medium | Có | Mở rộng | Logic của nhóm trên Ticket. P1 trong 01 Định hướng | T13 |
| Vận chuyển, theo dõi và dashboard | Dashboard hoàn tiền | Số Ticket theo trạng thái, thời gian xử lý, lý do, tiền đã hoàn; mở được hồ sơ gốc | In Scope | High | Có | Mở rộng | View biểu đồ, pivot có sẵn của Odoo trên dữ liệu Ticket | T12 |

### Out of Scope

| Functional Group | Feature | Description | Scope | Priority | MVP | Odoo hỗ trợ | Ghi chú |
|---|---|---|---|---|---|---|---|
| Nền tảng addon và dữ liệu demo | App độc lập, API cho ứng dụng ngoài Odoo | Ứng dụng riêng hoặc máy chủ công cụ cho bên ngoài | Out of Scope | Low | Không | Mở rộng | P2 trong 01 Định hướng |
| Chi tiền mô phỏng và quyết toán | Chuyển tiền thật | Chi tiền qua ngân hàng hoặc cổng thanh toán | Out of Scope | Low | Không | Có sẵn | Odoo có thanh toán `account.payment`; đồ án chỉ chi mô phỏng |
| Vận chuyển, theo dõi và dashboard | Nhiều hãng vận chuyển | Kết nối thêm hãng ngoài GHN | Out of Scope | Low | Không | Mở rộng | P2 |
| Chính sách và tính tiền hoàn | Trình tạo quy trình hoặc quy tắc tùy ý | Cửa hàng tự vẽ quy trình, tự viết quy tắc | Out of Scope | Low | Không | Có sẵn | Odoo có `base_automation`; đồ án dùng tham số chính sách |
| AI Agent | Học máy phát hiện gian lận, dự báo | Mô hình dự đoán gian lận hoặc số lượng hoàn | Out of Scope | Low | Không | Mở rộng | P2 |
| Kiểm hàng, xác nhận và duyệt | Quản lý sửa chữa, hàng đã qua sử dụng | Lệnh sửa chữa, nhập lại hàng cũ | Out of Scope | Low | Không | Có sẵn | Module `repair` có sẵn; đồ án chỉ bàn giao sang bảo hành |
| Tiếp nhận và tra cứu Ticket | Viết lại website, giỏ hàng, checkout | Thay website DoAnJS hiện tại | Out of Scope | Low | Không | Có sẵn | Giữ nguyên website, chỉ dựng trang portal cần cho demo |
