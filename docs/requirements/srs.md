# Đặc tả yêu cầu phần mềm (SRS): Retail Refund Agent

Tài liệu theo format SRS đã học trên lớp, chỉ ghi nội dung riêng của dự án. Quy tắc nghiệp vụ lấy từ [Quy trình nghiệp vụ](https://github.com/thanhhau15112000-dev/impossible/blob/staging/docs/design/business-baseline.md) và [bảng đối chiếu D01–D36](https://github.com/thanhhau15112000-dev/impossible/blob/staging/docs/design/business-rules-and-states.md) trên nhánh `staging`. Mã D trong tài liệu này là mã quy tắc ở hai file đó.

Phần cấp duyệt, hủy và giữ chi, phí vận chuyển, bồi thường và khiếu nại lấy theo chính sách của Quỳnh ở [PR #15](https://github.com/thanhhau15112000-dev/impossible/pull/15) (`docs/design/refund-policies.md`). Mã C1–C8 là tám quyết định cho bản demo trong file đó, còn "nhóm chính sách" là số mục trong danh sách 20 nhóm. PR #15 chưa gộp vào `staging`, nên khi PR #15 thay đổi thì cập nhật lại các mục có mã C.

Nhóm đã chốt cấp duyệt ở [#21](https://github.com/thanhhau15112000-dev/impossible/issues/21), thứ tự xét đổi trước bảo hành ở [#22](https://github.com/thanhhau15112000-dev/impossible/issues/22) và cách tách chính sách theo công ty ở [#24](https://github.com/thanhhau15112000-dev/impossible/issues/24) ngày 25/12/2026. Riêng cấp duyệt đã đổi ngày 30/12/2026: bỏ Trưởng ca, Quản lý duyệt mọi khoản. Các điểm chính sách chưa nêu hoặc code đang làm khác được liệt kê ở [mục 10](#10-điểm-cần-cập-nhật-ở-code-và-tài-liệu-khác).

## 1. Tổng quan

Mục đích và phạm vi được mô tả trong [Project Brief](product-brief.md). Danh sách tính năng trong và ngoài phạm vi nằm ở [mục 9](#9-scope-list).

## 2. Actor

| Actor | Nhóm quyền trong Odoo | Mô tả |
|---|---|---|
| Khách | Tài khoản portal | Gửi yêu cầu trên portal hoặc tại quầy, gửi bằng chứng, xác nhận phương án hoàn, theo dõi tiến độ |
| Nhân viên tiếp nhận | Tiếp nhận | Tra đơn, xác minh khách, lập và xử lý Ticket |
| Nhân viên kho | Kiểm định | Ghi số lượng thực nhận, serial, phụ kiện và tình trạng hàng |
| Quản lý nghiệp vụ | Phê duyệt, Quản lý nghiệp vụ | Duyệt hoặc từ chối mọi phương án hoàn, gồm bồi thường và ngoại lệ. Kết thúc hủy sau duyệt, gỡ giữ chi, xử lý tranh chấp |
| Người xác nhận chi, thường là kế toán | Xác nhận chi | Kiểm tra và xác nhận chứng từ chi mô phỏng, đối soát khoản chưa rõ kết quả |
| Quản trị cửa hàng | Quản trị, Báo cáo | Nhập và duyệt chính sách, cấp quyền, xem dashboard. Quản lý cửa hàng làm được khi được cấp nhóm quyền này. Quyền cấu hình không kèm quyền duyệt hoặc chi |
| Agent | Theo quyền người đang hỏi | Tra cứu, giải thích phép tính, điền nháp, lập phiếu nhận trả sau xác nhận. Không duyệt, không chi |
| Hệ thống (module Odoo) | Không áp dụng | Kiểm quyền, giữ số lượng, tính tiền, lưu lịch sử |

Một người có thể kiêm nhiều vai trò. Cửa hàng có thể bật yêu cầu tách người lập, người duyệt và người chi (D28).

## 3. Use case

| ID | Use case | Actor chính |
|---|---|---|
| UC1 | Gửi yêu cầu trả hàng từ trang đơn | Khách |
| UC2 | Theo dõi tiến độ Ticket trên portal | Khách |
| UC3 | Hỏi agent về Ticket và số tiền hoàn | Nhân viên tiếp nhận |
| UC4 | Lập phiếu nhận trả, nhận hàng và ghi kết quả kiểm hàng | Nhân viên kho |
| UC5 | Duyệt hoặc từ chối phương án hoàn | Quản lý nghiệp vụ |
| UC6 | Xác nhận chi mô phỏng và đối soát | Người xác nhận chi |
| UC7 | Tra cứu đơn và lập Ticket cho đơn online hoặc POS | Nhân viên tiếp nhận |
| UC8 | Cấu hình, duyệt và tra cứu chính sách | Quản trị cửa hàng, Nhân viên tiếp nhận |
| UC9 | Xác nhận phương án hoàn | Khách |
| UC10 | Chọn hướng xử lý: hoàn tiền, đổi hàng, bảo hành hoặc sửa chữa, tư vấn, chuyển nhân viên | Nhân viên tiếp nhận |
| UC11 | Quét mã đơn từ ảnh hóa đơn | Khách, Nhân viên tiếp nhận |
| UC12 | Lọc danh sách Ticket và xem dashboard | Nhân viên tiếp nhận, Quản lý nghiệp vụ, Quản trị cửa hàng |
| UC13 | Xin hủy hoặc rút yêu cầu hủy, khiếu nại kết quả | Khách, Nhân viên tiếp nhận |
| UC14 | Kết thúc hoặc bác yêu cầu hủy, gỡ giữ chi | Quản lý nghiệp vụ |
| UC15 | Gia hạn cho khách | Quản lý nghiệp vụ |

## 4. Yêu cầu chức năng

| ID | Đầu vào | Xử lý | Kết quả | UC | BR |
|---|---|---|---|---|---|
| FR1 | Đơn, các dòng hàng muốn trả, số lượng và lý do của từng dòng, bằng chứng | Kiểm khách có quyền với đơn và số lượng còn được trả. Ghi ngày gửi để tính hạn. Đơn online chỉ trả được số đã giao. Chưa giao thì trang đơn hướng dẫn liên hệ cửa hàng để hủy đơn, khách vẫn gửi được yêu cầu hỗ trợ. Bấm gửi hai lần chỉ tạo một Ticket | Một Ticket gồm các dòng hàng khách chọn trong lần gửi đó, theo BR30. Khách nhận mã để theo dõi | UC1 | BR3, BR8, BR17, BR18, BR30 |
| FR2 | Câu hỏi của nhân viên về Ticket | Agent gọi `doc_ho_so`, `tra_chinh_sach`, `tinh_de_xuat` theo quyền người hỏi. Số tiền do Python tính | Câu trả lời kèm nguồn: dòng bán, kết quả kiểm hàng, điều khoản | UC3 | BR1, BR2, BR10, BR27 |
| FR3 | Đề xuất và phiên bản Ticket | Bỏ đề xuất nếu Ticket đã đổi phiên bản | Đề xuất được lưu theo đúng phiên bản hoặc yêu cầu tính lại | UC3 | BR6 |
| FR4 | Ticket thiếu dữ liệu, bằng chứng hoặc chính sách | Nêu đúng phần còn thiếu, không suy ra khoản hoàn 0đ | Ticket giữ nguyên trạng thái và ghi việc cần bổ sung | UC3, UC10 | BR4, BR8 |
| FR5 | Khách mở trang Ticket của mình | Kiểm quyền, đọc trạng thái Ticket và vận chuyển | Tiến độ xử lý phần khách được xem | UC2 | BR8 |
| FR6 | Số thực nhận, serial, phụ kiện, tình trạng | Nhân viên kho xác nhận đã nhận hàng, sau đó ghi kết quả kiểm của từng dòng. Hàng lỗi phải có ảnh kiểm hàng. Lưu riêng lời khách khai và kết quả kiểm. Chưa tìm thấy lỗi thì giữ mở để kiểm lại, không trừ phí. Hết hạn mà khách không bổ sung bằng chứng thì xử lý theo BR34. Kết quả kiểm khác lời khách thì nhân viên xác minh trước, chưa tính tiền hoặc phí. Nhận thiếu thì giảm số lượng của dòng đó còn đúng số thực nhận, tính lại và xin khách xác nhận. Phần chưa nhận tách sang Ticket mới liên kết và vẫn được giữ | Ticket sang Đã nhận hàng khi kho xác nhận thực nhận, sang Đã kiểm hàng khi mọi dòng có kết quả. Kiểm lại thì quay về Đã nhận hàng, phải ghi lý do. Mỗi lần kiểm lưu một biên bản để xét điều kiện và tính tiền | UC4 | BR6, BR8, BR19, BR21, BR30 |
| FR7 | Phương án khách đã xác nhận | Kiểm cấp duyệt theo BR13, rồi duyệt đúng phiên bản khách đồng ý, một lần cho cả Ticket. Khách đang xin hủy thì không duyệt được. Từ chối phải ghi lý do | Ticket chuyển sang Chờ hoàn tiền. Khi từ chối, Ticket chỉ đóng khi cửa hàng không còn giữ hàng, hết nghĩa vụ và chưa chi. Chưa đủ thì Ticket ở nguyên bước lúc bị từ chối, có dấu đã từ chối, không duyệt lại được phương án đó và vẫn giữ số lượng | UC5 | BR3, BR6, BR7, BR11, BR13, BR24 |
| FR8 | Ticket đang Chờ hoàn tiền, phương thức hoàn | Đọc lại quyền, số dư, phiên bản, người nhận, quỹ, hạn mức tiền mặt và yêu cầu hủy. Đang giữ chi thì từ chối lệnh chi. Gửi lại cùng yêu cầu thì trả kết quả cũ, cùng mã mà khác số tiền thì từ chối. Chỉ chi lại khi lần trước chắc chắn thất bại và mọi điều kiện còn hợp lệ | Một chứng từ chi mô phỏng cho mỗi đề xuất đã duyệt, tối đa một lần chi thành công. Chi thành công thì Ticket chuyển sang Đã hoàn tiền. Chưa rõ kết quả thì chứng từ chờ đối soát, Ticket vẫn ở Chờ hoàn tiền | UC6 | BR3, BR4, BR5, BR14, BR23, BR24 |
| FR9 | Mã đơn, mã hóa đơn, số điện thoại hoặc tên sản phẩm | Tìm đơn Sales và POS trong quyền, hoặc chọn từ danh sách đơn gần đây. Nhiều kết quả thì cho chọn. Hóa đơn đã hủy, còn nháp hoặc phiếu hoàn tiền thì ghi rõ loại. Chưa xác minh thì che dữ liệu riêng | Đơn được chọn và Ticket lập từ các dòng hàng đã chọn | UC7 | BR3, BR8, BR18, BR30 |
| FR10 | Đơn, dòng hàng và lý do | Tìm phiên bản chính sách có hiệu lực lúc mua | Điều khoản áp dụng, hoặc báo thiếu căn cứ | UC8 | BR8 |
| FR11 | Phương án hoàn đã tính | Gửi khách xem số tiền, khoản trừ, căn cứ và phương thức. Khách đồng ý, yêu cầu xem xét lại hoặc nhận lại toàn bộ hàng của Ticket trên portal. Khách không có tài khoản thì xác nhận theo BR28. Khách phản đối khoản trừ thì dừng trừ, đưa căn cứ và xin xác nhận lại. Gửi tin thành công chưa phải là khách đồng ý | Xác nhận của khách gắn với phiên bản phương án, áp dụng cho cả Ticket. Khách nhận lại toàn bộ hàng thì không lập chứng từ chi, nhân viên tiếp nhận chọn cách trả hàng và người có quyền duyệt đóng Ticket | UC9 | BR6, BR16, BR28, BR30 |
| FR12 | Yêu cầu của khách, chính sách, kết quả đối chiếu | Hệ thống đề xuất hướng xử lý. Hàng lỗi nhà sản xuất hết hạn hoàn thì xét đổi trước, hết hạn đổi mới xét bảo hành, hết bảo hành thì gợi ý báo giá sửa. Giao sai và không đúng mô tả theo BR29. Nhiều hướng cùng hợp lệ thì khách chọn. Tranh chấp hoặc chưa có quy định thì chuyển nhân viên | Một trong năm hướng ở UC10, kèm lý do và điều khoản | UC10 | BR8, BR17, BR20, BR21, BR29 |
| FR13 | Ảnh hóa đơn | Đọc mã đơn từ ảnh rồi tra trong Odoo. Ảnh mờ hoặc lỗi thì cho nhập tay | Mã đơn điền sẵn để người dùng kiểm tra | UC11 | BR9 |
| FR14 | Ticket đổi hàng hoặc bảo hành | Ghi bên nhận, ngày nhận và xác nhận bàn giao. Hết mẫu để đổi thì đổi mẫu tương đương hoặc Quản lý nghiệp vụ xét hoàn. Sửa bảo hành quá hạn của cửa hàng thì đổi sản phẩm tương đương. Rách tem hoặc lỗi người dùng thì không bảo hành miễn phí. Sửa có phí thì báo giá và chờ khách đồng ý trước khi sửa. Đổi hướng thì giữ lịch sử, không vừa đổi vừa hoàn cho cùng một chiếc | Ticket đóng khi hết nghĩa vụ về hàng và tiền. Chưa có bên nhận thì để mở | UC10 | BR11, BR20 |
| FR15 | Bộ lọc trạng thái, thời gian, người phụ trách | Đọc Ticket trong quyền người xem | Danh sách Ticket và dashboard mở được hồ sơ gốc. Tách riêng tiền đã chi, chờ chi, đang giữ chi, chờ đối soát và bồi thường. Khoản đang giữ không cộng vào tiền đã chi | UC12 | BR1 |
| FR16 | Tham số chính sách, thời gian hiệu lực, phạm vi áp dụng | Người có quyền Quản trị nhập và duyệt. Bản đã duyệt thì khóa sửa, thay đổi thì tạo phiên bản mới. Ngừng một bản chỉ tác động đơn mới. Chặn duyệt hai bản trùng phạm vi và thời gian trong cùng công ty | Phiên bản chính sách có hiệu lực | UC8 | BR8 |
| FR17 | Ticket đã xác minh, chuyển sang Chờ nhận hàng trả | Kiểm số lượng còn được trả và serial, giữ chúng trong cùng giao dịch. Hai yêu cầu cùng lúc cho chiếc cuối thì chỉ một yêu cầu được nhận | Số lượng và serial được giữ cho Ticket. Ticket nháp hoặc mới xác minh chưa giữ hàng. Khách gửi hợp lệ từ tài khoản portal là chủ đơn đã xác minh, nên Ticket sang Chờ nhận hàng trả và giữ hàng ngay. Yêu cầu tư vấn không giữ hàng, khi chuyển sang hoàn thì kiểm lại như tạo mới | UC1, UC7 | BR3 |
| FR18 | Ảnh và video của khách hoặc nhân viên | Mặc định nhận 1–6 ảnh, mỗi ảnh tối đa 5 MiB, và tối đa một video 50 MiB, tổng 80 MiB. Cửa hàng chỉnh được dung lượng và thời hạn lưu | Bằng chứng gắn với Ticket. Đóng hoặc hủy xong Ticket mới bắt đầu tính hạn xóa. Mở lại, đang đối soát hoặc tranh chấp thì dừng xóa, đóng lại thì tính từ lần đóng mới nhất | UC1, UC4 | BR8, BR26 |
| FR19 | Ticket chờ nhận hàng, cách trả hàng | Lập phiếu nhận trả trên Odoo. Hàng của một Ticket đi chung một vận đơn. Nếu khách chọn GHN đến lấy thì khách xác nhận địa chỉ rồi mới tạo vận đơn. Mất phản hồi thì tra lần gửi cũ. Hủy vận đơn trước khi GHN lấy hàng thì Ticket về Đã xác minh, thả số lượng đang giữ và chọn lại cách trả. Ghi phí từng chiều và bên chịu phí, không tự trừ vào tiền hoàn | Một phiếu nhận trả, mã vận đơn nếu có. Kho vẫn phải xác nhận thực nhận. Lấy hụt, giao trễ, hư hỏng hoặc mất hàng thì mở việc xác minh với GHN, không tự quy lỗi khách | UC4 | BR10, BR15, BR19 |
| FR20 | Yêu cầu hủy của chủ đơn đã xác minh, lý do | Ghi nhận và chặn cả duyệt lẫn chi ngay. Nếu đã bắt đầu chi thì chỉ tiếp nhận và đối soát giao dịch cũ. Hủy áp dụng cho cả Ticket. Khách chỉ muốn giảm số lượng thì ghi rõ chiếc trả lại, tính lại ưu đãi và xin xác nhận lại. Cách xử lý theo từng thời điểm ở [bảng xin hủy](#xin-hủy-theo-thời-điểm) | Ticket ở mức Chờ xét hủy, giữ nguyên trạng thái chính và số lượng. Khách thấy "Đã nhận yêu cầu hủy", chưa báo đã hủy xong | UC13 | BR14 |
| FR21 | Khiếu nại và lý do | Chỉ nhận khiếu nại khi chưa chi, tính lại phương án trên Ticket cũ. Đã chi thì không nhận khiếu nại về kết quả | Ticket Đã mở lại | UC13 | BR6, BR12, BR16, BR25 |
| FR22 | Khoản bồi thường thêm và lý do | Nhân viên tiếp nhận nhập khi Ticket ở Đã kiểm hàng. Trước khi chi vẫn sửa được, khi đó Ticket về Đã kiểm hàng, khách xác nhận lại và Quản lý nghiệp vụ duyệt lại. Bắt buộc có lý do, không nhận số âm, không đặt mức trần. Đổi khoản này thì tính lại. Ghi riêng với tiền hoàn hàng, lấy từ quỹ riêng và luôn do Quản lý nghiệp vụ duyệt. Một trong hai khoản chưa rõ kết quả thì không chi lại cả hai | Tổng khách nhận bằng tiền hoàn cộng bồi thường. Tổng này dùng để xét cấp duyệt và hạn mức tiền mặt, không làm tăng trần hoàn hàng | UC5, UC6 | BR1, BR13 |
| FR23 | Ticket đổi trạng thái, có phương án mới hoặc đổi số tiền, phương thức hoàn | Gửi email cho khách, nêu phương án cũ và mới khi có thay đổi. Lưu riêng trạng thái gửi và sự đồng ý | Email đã gửi. Gửi lỗi thì lưu lại, có người theo dõi và gửi lại được từ Ticket | UC9 | BR6 |
| FR24 | Ticket Chờ xét hủy, kết quả giao trả hàng, vận chuyển và phí | Trước khi duyệt, chủ đơn hoặc nhân viên có quyền kết thúc hủy. Ticket đã từng được duyệt thì chỉ Quản lý nghiệp vụ, kể cả khi đang lập lại phương án. Chặn nếu còn giữ hàng, còn phí, còn tranh chấp hoặc giao dịch chi đang chạy, chưa rõ hay đã thành công | Ticket chuyển sang Đã hủy, số lượng được trả lại đúng một lần, lịch sử giữ nguyên, không có chứng từ 0đ | UC13, UC14 | BR3, BR14, BR22 |
| FR25 | Khách rút yêu cầu hủy hoặc Quản lý nghiệp vụ bác, có lý do | Chỉ làm được khi chưa chi và kho còn giữ đúng hàng. Bỏ phương án cũ, lập phương án mới, khách xác nhận và duyệt lại. Vẫn chặn chi tới khi Quản lý nghiệp vụ gỡ giữ | Ticket quay về Chờ khách xác nhận. Chỉ chi được sau khi duyệt bản mới và gỡ giữ | UC13, UC14 | BR6, BR14 |
| FR26 | Ticket sang bước mới, hạn xử lý trong phiên bản chính sách tại thời điểm mua | Ghi vai phải xử lý, thời điểm bắt đầu và hạn xử lý. Phiên bản không có số của bước đó thì không hiện hạn, vẫn xử lý bình thường | Danh sách và chi tiết Ticket hiện hạn, đánh dấu Quá hạn và lọc được Ticket quá hạn. Khách thấy hạn của phần mình trên portal | UC2, UC12 | BR8, BR31, BR32 |
| FR27 | Hạn mới và lý do | Chỉ Quản lý nghiệp vụ gia hạn được hạn của khách. Thiếu hạn mới hoặc lý do thì không lưu | Ticket theo hạn mới. Lịch sử có hạn cũ, hạn mới, người sửa và lý do | UC15 | BR19, BR32 |

### Trạng thái Ticket

Ticket có 12 trạng thái. Điều kiện chuyển và người được chuyển xem ở [sơ đồ trạng thái](https://github.com/thanhhau15112000-dev/impossible/blob/staging/docs/design/business-rules-and-states.md#3-sơ-đồ-trạng-thái-ticket-dùng-cho-t04--vòng-đời-ticket).

| Mã trong code | Tên hiển thị |
|---|---|
| `draft` | Nháp tiếp nhận |
| `verified` | Đã xác minh |
| `waiting_return` | Chờ nhận hàng trả |
| `received` | Đã nhận hàng |
| `inspected` | Đã kiểm hàng |
| `waiting_confirm` | Chờ khách xác nhận |
| `waiting_approval` | Chờ phê duyệt |
| `approved` | Chờ hoàn tiền |
| `paid` | Đã hoàn tiền |
| `closed` | Đã đóng |
| `cancelled` | Đã hủy |
| `reopened` | Đã mở lại |

Chờ đối soát là trạng thái của chứng từ chi, không phải trạng thái Ticket.

Khi khách xin hủy, Ticket có thêm mức giữ chi đi kèm trạng thái chính:

| Mã | Tên | Duyệt | Chi |
|---|---|---|---|
| `none` | Không giữ | Được | Được |
| `requested` | Chờ xét hủy | Chặn | Chặn |
| `withdrawn_hold` | Đã rút hoặc bị bác, chờ gỡ giữ | Chỉ duyệt bản mới khách đã xác nhận | Chặn |

### Xin hủy theo thời điểm

Theo mục 1 của `refund-policies.md`. Khách im lặng thì giữ chặn, ghi người phụ trách và ngày liên hệ tiếp.

| Lúc khách xin hủy | Cách xử lý | Khi nào hủy xong |
|---|---|---|
| Nháp hoặc đã xác minh | Ghi lý do hủy | Hủy ngay, chưa giữ số lượng nên không có gì để trả lại |
| Đã giữ hàng, khách chưa gửi | Kiểm chưa có vận đơn đang chạy | Trả lại đúng số lượng và serial đã giữ |
| Đã đặt GHN, chưa lấy | Đề nghị GHN ngừng lấy. Mất phản hồi thì tra vận đơn cũ | Chắc chắn GHN chưa lấy, không còn lệnh lấy, đã xử lý phí |
| GHN đã lấy hoặc hàng đang về | Hỏi khả năng giao lại. Không đổi hướng được thì kho nhận, lập biên bản rồi gửi trả | Khách đã nhận lại hàng. Mất, hỏng hoặc khách không nhận thì chuyển Quản lý nghiệp vụ |
| Kho đã nhận, chưa kiểm xong | Ghi yêu cầu hủy, chặn duyệt và chi. Kho ghi xong kết quả kiểm hàng | Không hủy thẳng từ bước này. Kiểm xong thì xử lý như dòng dưới |
| Đã kiểm hàng, chờ khách hoặc chờ duyệt | Chặn duyệt, thu hồi liên kết xác nhận cũ | Đã trả hàng cho khách và xong phí |
| Đã duyệt, chưa chi | Giữ chi ngay. Chưa rõ đã giao tiền mặt chưa thì kiểm quỹ và biên nhận | Quản lý nghiệp vụ kết thúc hủy, vẫn giữ lịch sử duyệt |
| Đang chi hoặc mất phản hồi | Đối soát lần chi cũ, không chi thêm, chưa trả hàng | Chờ kết luận có bằng chứng |
| Đối soát ra thất bại | Vẫn giữ chi, xử lý như chưa chi | Như dòng đã duyệt, chưa chi |
| Đã chi thành công | Giữ nguyên giao dịch, báo khách đã chi | Không hủy, không nhận khiếu nại về kết quả |
| Đã hủy hoặc bấm hủy nhiều lần | Trả lại kết quả đã ghi | Không trả lại số lượng lần hai |

## 5. Business rule

| ID | Quy tắc | Nguồn |
|---|---|---|
| BR1 | Tính tiền hoàn theo giá khách thực trả của từng dòng, trừ các khoản chính sách cho phép. VND tính đến đồng, không làm tròn nghìn. Bồi thường ghi riêng | D13, D22, D23, D24 |
| BR2 | Trả lẻ làm mất điều kiện ưu đãi thì trừ phần chênh lệch hoặc yêu cầu trả cả nhóm, tùy điều khoản chương trình. Tiền hoàn không đủ bù ưu đãi thì phải trả cả nhóm và liệt kê món còn thiếu. Hàng giữ lại vẫn đủ điều kiện thì giữ ưu đãi. Phần ưu đãi đã thu hồi không trừ lần hai. Combo không tách khi trả. Nếu lỗi do cửa hàng thì ưu tiên đổi riêng món lỗi khi khách đồng ý, khách muốn hoàn thì Quản lý nghiệp vụ xét ngoại lệ | D21a, C5 |
| BR3 | Tổng tiền hoàn không vượt giá thực trả của dòng hàng và tiền thực thu của đơn, tính cả khoản đã hoàn và đang xử lý. Vượt dù 1đ cũng dừng và báo phần vượt, không tự cắt bớt. Số còn được trả bằng số đã mua, với đơn online là số đã giao, trừ số đã hoàn và số đang giữ. Hủy hoặc từ chối chỉ trả lại số lượng một lần, khi chưa chi và đã xong hàng, vận chuyển, phí. Đã chi thì không cộng lại | D30, D31 |
| BR4 | Đơn đã biết chưa thu tiền thì không lập chứng từ chi. Chưa rõ đã thu bao nhiêu thì báo thiếu dữ liệu, không ghi 0đ | D13, D33 |
| BR5 | Chỉ ghi đã chi khi có kết quả thành công. Chưa rõ kết quả thì đối soát giao dịch cũ, không chi lại | D32 |
| BR6 | Dữ liệu dùng để tính phương án thay đổi thì tính lại và duyệt lại trước khi chi. Số lượng, kết quả kiểm hàng, số tiền, phương thức, tài khoản nhận tiền hoặc ưu đãi liên quan đổi thì bỏ phương án cũ và khách phải xác nhận lại. Lập được phương án mới thì Ticket về Chờ khách xác nhận, chưa lập được thì về Đã kiểm hàng và phải ghi lý do | D26, nhóm chính sách 13 |
| BR7 | Mọi khoản hoàn đều do người có quyền duyệt. Không có tự duyệt theo số tiền | D27, D28 |
| BR8 | Thời hạn, điều kiện nhận trả, khấu trừ và hạn mức do cửa hàng cấu hình. Ticket dùng phiên bản của đúng công ty bán, có hiệu lực lúc khách mua. Không có hoặc có nhiều bản phù hợp thì dừng để xác minh | D02, D10, D11a, D11b, D12a, D12b, D22, D29 |
| BR9 | Ảnh hóa đơn chỉ dùng để tìm đơn. Số tiền luôn lấy từ Odoo | D05 |
| BR10 | Agent chỉ tạo nháp và lập phiếu nhận trả sau khi người có quyền xác nhận. Agent không kiểm kê, không duyệt, không chi | D17, D36 |
| BR11 | Chỉ đóng Ticket khi đã xong nghĩa vụ về hàng và tiền, hoặc có xác nhận bàn giao | D33 |
| BR12 | Không sửa hoặc xóa giao dịch đã chi | D34 |
| BR13 | Quản lý nghiệp vụ duyệt mọi khoản hoàn, không phân cấp theo số tiền. Khách đạt ngưỡng cảnh báo số lần hoàn thì hiện cảnh báo cho Quản lý khi duyệt, không tự kết luận gian lận. Chỉ đếm lần hoàn của khách đã xác minh, không gộp khách vãng lai | Chốt nhóm 30/12/2026, D28, C7, nhóm chính sách 14 |
| BR14 | Yêu cầu hủy hợp lệ được ghi trước khi bắt đầu chi thì dừng chi. Chi đã bắt đầu thì đối soát trước, không báo khách là đã hủy. Người chi không tự gỡ giữ | D31, D32, C6 |
| BR15 | Cửa hàng chịu phí trả hàng khi đã xác nhận lỗi cửa hàng, giao sai hoặc sản phẩm lỗi. Hàng không đúng mô tả cũng xét theo điều kiện này. Khi đổi ý hoặc hủy theo nhu cầu cá nhân, khách chịu phí thực phát sinh mà khách đã đồng ý từ trước. Phí giao ban đầu chỉ hoàn một lần, khi trả toàn đơn do lỗi cửa hàng hoặc sản phẩm. GHN làm mất hoặc hỏng hàng thì cửa hàng làm việc với GHN, khách không phải ứng phí | D16, C3 |
| BR16 | Chỉ nhận khiếu nại trước khi chi, theo BR33, gồm cả Ticket đã đóng mà chưa chi. Đã chi thì không nhận khiếu nại về kết quả. Khách im lặng không được coi là đồng ý. Khách báo chưa nhận tiền dù đã ghi chi thành công thì kiểm người nhận và chứng từ, giữ nguyên khoản gốc | D34, C8 |
| BR17 | Hạn hoàn và hạn đổi tính theo ngày khách gửi yêu cầu, không tính thời gian chờ kho. Ngày nhận hàng là ngày 0, đơn tại quầy tính từ ngày mua. Đúng ngày cuối vẫn còn hạn. Tính theo giờ Việt Nam, giao nhiều đợt thì tính riêng từng chiếc, thiếu mốc giao thì chờ xác minh | D12a, C2, nhóm chính sách 04 |
| BR18 | Mã đơn, hóa đơn và số điện thoại chỉ để tìm đơn. Chủ đơn xác minh bằng tài khoản đã đăng nhập hoặc mã gửi tới kênh ghi trên đơn gốc. Tại quầy, nhân viên có thể đối chiếu hóa đơn trực tiếp. Mất hóa đơn thì đối chiếu email hoặc mã OTP theo đơn gốc. Mất kênh gốc thì Quản lý nghiệp vụ đối chiếu chứng từ mua và thanh toán. Người chưa xác minh không giữ hàng, không đổi người nhận tiền, không xin hủy thay. Người nhận hàng thay phải có ủy quyền và không mặc nhiên được nhận tiền | D05, CS-7.2, C1, nhóm chính sách 02 |
| BR19 | Hạn bàn giao hàng tính theo ngày lịch, ngày khách nhận hướng dẫn trả là ngày 0. Mốc hoàn thành là lúc giao tại quầy hoặc lần GHN nhận đầu tiên. GHN hoặc cửa hàng trễ thì khách giữ quyền tới lịch lấy bù đầu tiên hai bên xác nhận. Khách trễ thì Quản lý nghiệp vụ gia hạn hoặc hủy Ticket, đều phải ghi lý do. Chỉ hủy khi chắc chắn không còn vận đơn đang chạy và trả lại số lượng một lần. Hệ thống không tự hủy | D12b, C2 |
| BR20 | Hàng đặc thù: key phần mềm đã kích hoạt thì từ chối trả và đổi. Tai nghe in-ear và thiết bị đeo đã mở hộp mà không lỗi thì không nhận trả. Thiết bị chưa đăng xuất tài khoản thì chờ bổ sung. Serial không khớp đơn gốc thì dừng tính tiền và chuyển Quản lý nghiệp vụ. Lỗi do người dùng thì không hoàn, không đổi, chỉ gợi ý giữ lại hàng còn an toàn hoặc sửa có phí | D11a, D11b, D20, nhóm chính sách 05 |
| BR21 | Khách khai đổi ý mà kho thấy lỗi hoặc giao sai, khách khai lỗi mà kho thấy giao sai, hoặc khách khai giao sai mà kho thấy lỗi thì chờ nhân viên xác minh. Trong lúc đó không tính tiền, không trừ phí, không dùng phương án cũ | D19, D11c, [#27](https://github.com/thanhhau15112000-dev/impossible/issues/27) |
| BR22 | Hàng chờ chi hoặc chờ hủy được để riêng tại kho, không sửa, không bán lại. Hàng hỏng, mất hoặc không giao lại được thì lập biên bản và chuyển Quản lý nghiệp vụ đề nghị hàng tương đương hoặc bồi thường, chờ khách chấp nhận | C4 |
| BR23 | Tiền mặt chỉ dùng khi tổng khách nhận không vượt hạn mức, quỹ đủ và đã xác minh người nhận. Đúng hạn mức vẫn được. Không chia nhỏ khoản chi để né hạn mức. Tiền hoàn phân bổ về nguồn đã thu của dòng hàng, nguồn thu sớm trước, không vượt số dư từng nguồn | D29, C1, C7, nhóm chính sách 15 |
| BR24 | Khi cửa hàng bật tách vai trò, người đã duyệt không được chi cùng hồ sơ. Cả hai mẫu đều bật. Khi tắt vẫn cần đủ quyền cho từng bước. Quyền được kiểm lại lúc thao tác | D28, [#21](https://github.com/thanhhau15112000-dev/impossible/issues/21) |
| BR25 | Yêu cầu hủy được xử lý trong một ngày làm việc, quá hạn thì báo Quản lý nghiệp vụ và vẫn giữ chi. Khiếu nại được xác nhận trong một ngày làm việc, cập nhật ít nhất mỗi hai ngày làm việc. Hai lần liên hệ không được thì chuyển Quản lý nghiệp vụ. Ngày làm việc là thứ Hai đến thứ Sáu, trừ ngày nghỉ của cửa hàng, tính từ ngày làm việc kế tiếp | C2, C6, C8 |
| BR26 | Thời hạn lưu ảnh và video chốt lúc tạo bộ bằng chứng. Cửa hàng đổi thời hạn thì chỉ áp dụng cho bộ mới | D14, nhóm chính sách 06 |
| BR27 | Các tỷ lệ phí cộng lại trên cùng giá thực trả, mỗi loại thiếu tính một lần, khoản cố định cộng sau. Tổng phí làm tròn một lần đến đồng gần nhất, đúng nửa đồng thì làm tròn xuống. Giữ lại quà tặng thì trừ theo giá niêm yết lúc mua. Tổng trừ vượt giá trị hàng hoặc thiếu căn cứ thì dừng | D21b, D22, D23, C5 |
| BR28 | Khách không có tài khoản nhận liên kết hoặc mã xác nhận qua email ghi trên đơn. Khách có mặt tại quầy thì xác minh theo BR18 rồi tự xác nhận phương án. Mất kênh gốc hoặc thiếu căn cứ thì Quản lý nghiệp vụ đối chiếu trực tiếp chứng từ mua và thanh toán, rồi ghi xác nhận của khách kèm bằng chứng vào Ticket. Nhân viên không xác nhận thay khách | D05, D26, C1, nhóm chính sách 02 |
| BR29 | Không đúng mô tả thì xét theo điều khoản hàng không lỗi (CS-2.3, ca RC09): trong hạn hoàn và còn nguyên seal thì hoàn đủ giá thực trả, quá hạn hoàn thì từ chối, thiếu hộp thì trừ phí thiếu hộp. Tạm thời không trừ phí mở hộp. Giao sai xét cùng hàng lỗi: trong hạn hoàn thì hoàn đủ hoặc đổi, hết hạn hoàn thì xét đổi, hết hạn đổi thì xét bảo hành, hết bảo hành thì báo giá sửa | D08, D11a, D11b |
| BR30 | Một Ticket gồm các dòng hàng khách chọn trong một lần yêu cầu trên cùng một đơn, mỗi dòng bán xuất hiện tối đa một lần. Lần sau trả tiếp thì lập Ticket mới, số lượng và tiền vẫn cộng dồn theo dòng bán gốc. Số lượng, lý do, kết quả kiểm và số tiền ghi riêng từng dòng. Trạng thái, xác nhận, duyệt, chi và hủy áp dụng cho cả Ticket. Một dòng chưa kiểm xong hoặc cần đối chiếu thì cả Ticket dừng. Dòng không đủ điều kiện được trả lại cho khách, các dòng khác tiếp tục, trừ khi ưu đãi buộc trả cả nhóm | D04, D21a |
| BR31 | Hạn của khách tính theo ngày lịch, ngày bắt đầu là ngày 0, hết ngày cuối vẫn còn hạn. Hạn của nhân viên tính theo ngày làm việc ở BR25. Mỗi lúc Ticket chỉ có một hạn đang chạy. Khách xin hủy thì dừng hạn của bước hiện tại và tính hạn xử lý hủy | C2, C6, mục 5 của `refund-policies.md` |
| BR32 | Quá hạn thì đánh dấu và báo Quản lý nghiệp vụ. Hạn trả lời phương án và hạn bổ sung món còn thiếu hoặc đăng xuất tài khoản (H6, H7) hết thì hệ thống tự kết thúc là không hoàn: không còn giữ hàng thì đóng Ticket, còn giữ hàng thì chuyển sang trả hàng và đóng khi khách nhận lại. Các bước khác không tự hủy, không tự đóng. Hệ thống không tự duyệt, không tự chi và không coi khách im lặng là đồng ý | Chốt ngày 30/12/2026, C2, C8, mục 5 của `refund-policies.md` |
| BR33 | Khách khiếu nại trước khi chi tối đa 3 lần trên một Ticket. Sau lần 3 khách vẫn không đồng ý thì Quản lý nghiệp vụ hủy Ticket sau khi trả lại hàng | Nhóm chốt ngày 29/12/2026 |
| BR34 | Kho chưa thấy lỗi và hết hạn mà khách không bổ sung bằng chứng: xét theo chính sách của phiên bản lúc mua nếu có quy định. Không có thì kết luận thiếu bằng chứng xác thực, không tính là hàng lỗi, không đổi sang lý do đổi ý. Quản lý từ chối có ghi lý do và trả hàng | Chốt ngày 30/12/2026, D11c, CS-2.6 |

### Tham số của hai bộ chính sách mẫu

Cửa hàng chỉnh được các giá trị này. Nguồn là [dữ liệu mẫu](https://github.com/thanhhau15112000-dev/impossible/blob/staging/docs/design/sample-policies.json).

| Tham số | GocSetUp | TechMart |
|---|---|---|
| Hạn hoàn tiền | 7 ngày | 15 ngày |
| Hạn đổi hàng lỗi | 30 ngày | 45 ngày |
| Hạn bàn giao hàng trả | 7 ngày | 10 ngày |
| Trừ khi đổi ý và đã mở hộp | 10% | 15% |
| Trừ khi thiếu hộp, hàng không lỗi | 2% | 5% |
| Trừ mỗi loại phụ kiện thiếu, kể cả hàng lỗi | 5% | 8% |
| Đổi ý làm mất điều kiện voucher | Trừ chênh lệch nếu đủ bù | Trả cả nhóm |
| Tách combo khi trả | Không | Không |
| Quản lý nghiệp vụ duyệt từ | 5.000.000đ | 2.000.000đ |
| Hạn mức tiền mặt mỗi hồ sơ | 5.000.000đ | 2.000.000đ |
| Cảnh báo số lần hoàn trong 30 ngày | Từ 3 lần | Từ 2 lần |
| Thời gian chuyển khoản | 3–5 ngày làm việc | 2–3 ngày làm việc |
| Hạn sửa bảo hành | 15 ngày làm việc | 10 ngày làm việc |
| Lưu ảnh và video sau khi đóng | 90 ngày | 30 ngày |
| Tiếp nhận và gửi hướng dẫn trả hàng | 1 ngày làm việc | 1 ngày làm việc |
| Kho nhận và kiểm hàng | 2 ngày làm việc | 2 ngày làm việc |
| Gửi phương án cho khách | 1 ngày làm việc | 1 ngày làm việc |
| Khách trả lời phương án | 3 ngày | 3 ngày |
| Khách bổ sung ảnh, chứng từ, món còn thiếu | 3 ngày | 3 ngày |
| Duyệt hoặc xử lý sai lệch | 1 ngày làm việc | 1 ngày làm việc |
| Chi tiền mặt | 1 ngày làm việc | 1 ngày làm việc |
| Hẹn khách nhận lại hàng | 1 ngày làm việc | 1 ngày làm việc |
| Khách nhận lại hàng | 7 ngày | 7 ngày |
| Đóng Ticket sau khi xong hàng và tiền | 1 ngày làm việc | 1 ngày làm việc |

Mười dòng cuối là số đề xuất, đã chốt dùng ngày 30/12/2026 và chưa có trong chính sách. Khi chốt thì thêm bằng phiên bản chính sách mới. Cách tính và hạn theo từng luồng ở [mục 5 của chính sách](../design/refund-policies.md#han).

Bộ TechMart chỉ ghi riêng 10 điều khoản. Thiếu điều khoản nào thì dừng khoản đó để Quản lý nghiệp vụ đối chiếu, không lấy điều khoản của GocSetUp thay.

**Ví dụ tính phí.** Khách GocSetUp đổi ý, trả món 2.590.000đ đã mở hộp và thiếu hộp. Trừ 10% là 259.000đ và 2% là 51.800đ, còn hoàn 2.279.200đ. Cùng món đó ở TechMart trừ 20%, còn 2.072.000đ và phải do Quản lý nghiệp vụ duyệt.

### Đối chiếu với 20 nhóm chính sách

| Nhóm | Nội dung | Yêu cầu và quy tắc trong SRS |
|---|---|---|
| 01 | Phiên bản | FR10, FR16, BR8 |
| 02 | Danh tính | FR9, BR18 |
| 03 | Số lượng | FR1, FR17, BR3, BR30 |
| 04 | Thời hạn | FR12, FR26, FR27, BR17, BR31, BR32 |
| 05 | Lý do và hàng đặc thù | FR12, BR20, BR29 |
| 06 | Bằng chứng | FR18, BR26 |
| 07 | Vận chuyển | FR19, BR15, BR19 |
| 08 | Kiểm hàng | FR6, BR21 |
| 09 | Đổi, bảo hành, sửa chữa | FR12, FR14, BR20 |
| 10 | Thực trả, thực thu | BR1, BR3, BR4 |
| 11 | Phí và khấu hao | BR27 |
| 12 | Voucher, combo và quà | BR2, BR27 |
| 13 | Đánh giá và xác nhận | FR3, FR11, BR6, BR28 |
| 14 | Phân quyền và cảnh báo | FR7, BR7, BR13, BR24 |
| 15 | Phương thức chi | FR8, BR23 |
| 16 | Xin hủy và giữ chi | FR20, FR24, FR25, BR14, BR22, BR25 |
| 17 | Chi và đối soát | FR8, BR5 |
| 18 | Bồi thường | FR22, BR13 |
| 19 | Từ chối, khiếu nại, đóng và mở lại | FR7, FR21, BR11, BR12, BR16, BR25, BR33, BR34 |
| 20 | AI, thông báo và báo cáo | FR2, FR15, FR23, BR10, NFR4, NFR5 |

Bản SRS trước cho tự duyệt hồ sơ dưới 500.000đ và quy định cứng hạn hoàn, hạn đổi. Hai quy định này không còn áp dụng. Mức cụ thể của cửa hàng mẫu nằm trong [bộ chính sách mẫu](https://github.com/thanhhau15112000-dev/impossible/blob/staging/docs/design/sample-policies-and-cases.md).

## 6. Yêu cầu phi chức năng

| ID | Yêu cầu |
|---|---|
| NFR1 | Mục tiêu: agent trả lời trong 30 giây mỗi lượt. Nhóm đo ở Sprint 2 |
| NFR2 | Không đưa API key, OTP, số tài khoản và thông tin liên hệ đầy đủ của khách vào prompt hoặc log |
| NFR3 | Nội dung khách nhập chỉ là dữ liệu, không là lệnh cho agent |
| NFR4 | Mọi công cụ của agent chạy theo quyền của người đang đăng nhập và báo riêng lỗi thiếu dữ liệu, thiếu quyền, mất kết nối |
| NFR5 | Khi AI lỗi hoặc quá thời gian, nhân viên xử lý tiếp trên biểu mẫu với cùng phép tính |
| NFR6 | `refund_agent` cài được khi không có `gocsetup_demo`. Nâng cấp giữ nguyên dữ liệu và lịch sử |
| NFR7 | Duyệt, xin hủy, gỡ giữ và chi cùng khóa Ticket trước, rồi mới tới chứng từ chi và giao dịch. Đọc lại dữ liệu sau khi khóa. Hai thao tác cùng lúc thì chỉ một quyết định được ghi trước |
| NFR8 | Lịch sử Ticket ghi người thao tác, thời điểm, lý do, phiên bản và thay đổi. Chỉ hiển thị thông tin cần cho từng vai trò |

## 7. Giả định

- Chạy trên Odoo 19 Community, tiền VND, hàng đếm theo chiếc. Chi tiền là mô phỏng.
- Mức giữ chi, cấp duyệt và các quyết định C1–C8 là mặc định của bản demo, không phải cam kết của GHN hay chính sách của cửa hàng thật.
- Dữ liệu demo là 300 đơn của cửa hàng mẫu `gocsetup_demo`. Chính sách demo là chính sách mẫu, không phải của cửa hàng thật.
- Khi thử hai bộ chính sách mẫu, tạo hai công ty GocSetUp và TechMart trên cùng Odoo, mỗi công ty dùng một bộ.

## 8. Tiêu chí nghiệm thu

Dùng kịch bản demo chính và 22 ca nghiệm thu P0-01 đến P0-18, P1-01 đến P1-04. Phần hủy, giữ chi và phân quyền kiểm thêm bằng 28 ca K01–K28 trong [PR #15](https://github.com/thanhhau15112000-dev/impossible/pull/15). Danh sách ca và cách kiểm thử xem ở [Nghiệm thu và demo](../testing/test-strategy.md).

## 9. Scope List

Phạm vi bàn giao trong ba sprint, từ 16/12/2026 đến 31/01/2027. Cột cuối ghi việc trên Jira, sprint và người làm (S1 là Sprint 1, việc chuyển sprint ghi theo sprint hiện tại) theo [backlog](https://thanhtanto1208.atlassian.net/jira/software/c/projects/ITCP/boards/34/backlog) ngày 27/12/2026. Kiểm thử chung, sửa lỗi và tích hợp cuối không phải tính năng nên nằm ở [Kế hoạch theo sprint](../planning/project-plan.md). Căn cứ phân mức: [Định hướng, mục Ngân sách công sức](https://github.com/thanhhau15112000-dev/impossible/blob/staging/docs/design/design-direction.md#ngân-sách-công-sức).

- **P0 · Luồng chính** → In Scope, Priority **High**, thuộc MVP.
- **P1 · Tích hợp trong MVP** → In Scope, Priority **Medium**, vẫn thuộc MVP. Một số việc P1 làm song song với P0, khi thiếu giờ thì ưu tiên P0.
- **P2 · Sau MVP** → Out of Scope, Priority **Low**.
- Nhóm nâng 2 tính năng lên **High** vì quan trọng với luồng demo: lập phiếu nhận trả (agent lập sau khi có xác nhận) và phân loại hướng xử lý. Phân quyền cũng xếp High vì kiểm soát quyền là bắt buộc từ P0.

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
| Thông báo qua email | Mẫu email `mail.template`, gửi thư qua `mail` | Soạn mẫu và gắn vào các bước của Ticket |

Ba tính năng xếp **Mở rộng** dù Odoo có sẵn khung giao diện, vì dữ liệu và logic là của nhóm:

- **Danh sách và chi tiết Ticket:** view danh sách, form có sẵn, nhưng model Ticket do nhóm tạo.
- **Dashboard hoàn tiền:** view biểu đồ, pivot có sẵn, nhưng chạy trên dữ liệu Ticket mới.
- **Khách gửi yêu cầu trên portal:** trang "Đơn của tôi" có sẵn, nhưng nút, biểu mẫu và controller gửi yêu cầu do nhóm viết.

### In Scope

| Functional Group | Feature | Description | Scope | Priority | MVP | Odoo hỗ trợ | Thành phần Odoo dùng / phần tự làm | Việc trên Jira |
|---|---|---|---|---|---|---|---|---|
| Nền tảng addon và dữ liệu demo | Cài addon hoàn tiền | Cài `refund_agent` độc lập vào Odoo 19 Community đang có Sales, POS, kho, kế toán. Nâng cấp không mất dữ liệu, không nhân đôi nút | In Scope | High | Có | Có sẵn | Cơ chế cài và nâng cấp module của Odoo; nhóm viết manifest, phụ thuộc, dữ liệu khởi tạo | S1 · Hậu: [ITCP-148](https://thanhtanto1208.atlassian.net/browse/ITCP-148), [ITCP-89](https://thanhtanto1208.atlassian.net/browse/ITCP-89) |
| Nền tảng addon và dữ liệu demo | Phân quyền theo nhóm và công ty | Người không có quyền không thấy menu; nhân viên chỉ thấy Ticket của công ty mình | In Scope | High | Có | Có sẵn | Nhóm quyền `res.groups`, quyền model, luật bản ghi `ir.rule` có sẵn; nhóm khai báo nhóm và luật cho model mới | S1 · Hậu: [ITCP-89](https://thanhtanto1208.atlassian.net/browse/ITCP-89), [ITCP-147](https://thanhtanto1208.atlassian.net/browse/ITCP-147) |
| Nền tảng addon và dữ liệu demo | Cửa hàng mẫu GocSetUp | Addon `gocsetup_demo` có khách, sản phẩm, đơn Sales và POS, thanh toán; cài lại không tạo trùng | In Scope | High | Có | Có sẵn | Model đơn, khách, sản phẩm chuẩn; nhóm đóng gói dữ liệu mẫu vào addon | S1 · Hậu: [ITCP-90](https://thanhtanto1208.atlassian.net/browse/ITCP-90) |
| Nền tảng addon và dữ liệu demo | Đọc dữ liệu đơn, giao nhận, thực thu | Lấy giá thực trả, mốc giao, tiền đã thu và lịch sử hoàn của từng dòng bán | In Scope | High | Có | Có sẵn | Đọc `sale.order`, `pos.order`, `account.move`, `pos.payment`, `stock.move.line`; nhóm viết lớp đọc chung | S1 · Hậu: [ITCP-202](https://thanhtanto1208.atlassian.net/browse/ITCP-202), [ITCP-93](https://thanhtanto1208.atlassian.net/browse/ITCP-93) |
| Nền tảng addon và dữ liệu demo | Hồ sơ Ticket và lịch sử | Ticket gồm các dòng hàng của một lần yêu cầu trên một đơn, có phiên bản và lịch sử sự kiện | In Scope | High | Có | Mở rộng | Helpdesk là bản Enterprise nên tự làm `refund.case`, `refund.case.line` (dòng Ticket), `refund.event` (lịch sử); dùng chatter `mail.thread` có sẵn để theo dõi | S1 · Hậu: [ITCP-147](https://thanhtanto1208.atlassian.net/browse/ITCP-147) |
| Nền tảng addon và dữ liệu demo | Chống ghi lặp khi thao tác đồng thời | Hai yêu cầu cùng lúc không làm hoàn hoặc chi trùng; gửi lại không tạo bản ghi thứ hai | In Scope | High | Có | Mở rộng | Khóa dòng của PostgreSQL qua ORM, khóa theo mã yêu cầu | S2 · Tân: [ITCP-203](https://thanhtanto1208.atlassian.net/browse/ITCP-203)<br>S3 · Tân: [ITCP-167](https://thanhtanto1208.atlassian.net/browse/ITCP-167) |
| Tiếp nhận và tra cứu Ticket | Tra cứu đơn | Tìm đơn Sales hoặc POS theo mã đơn, mã hóa đơn, SĐT, tên sản phẩm hoặc danh sách đơn gần đây; nhiều kết quả thì cho chọn; chưa xác minh thì che dữ liệu riêng | In Scope | High | Có | Mở rộng | Tìm kiếm qua ORM trên đơn có sẵn; dịch vụ tra cứu và che dữ liệu do nhóm viết | S1 · Tân: [ITCP-149](https://thanhtanto1208.atlassian.net/browse/ITCP-149), [ITCP-208](https://thanhtanto1208.atlassian.net/browse/ITCP-208) |
| Tiếp nhận và tra cứu Ticket | Danh sách và chi tiết Ticket | Nhân viên lọc Ticket theo trạng thái, người phụ trách; xem đủ thông tin trên form | In Scope | High | Có | Mở rộng | View danh sách, form, tìm kiếm chuẩn của Odoo cho model mới | S1 · Tân: [ITCP-146](https://thanhtanto1208.atlassian.net/browse/ITCP-146) |
| Tiếp nhận và tra cứu Ticket | Vòng đời Ticket | Ticket chuyển trạng thái đúng thứ tự, có người phụ trách và lịch sử | In Scope | High | Có | Mở rộng | Trạng thái và hàm chuyển do nhóm viết; giao việc dùng activity có sẵn | S1 · Tân: [ITCP-150](https://thanhtanto1208.atlassian.net/browse/ITCP-150)<br>S2 · Tân: [ITCP-209](https://thanhtanto1208.atlassian.net/browse/ITCP-209) |
| Tiếp nhận và tra cứu Ticket | Khách gửi yêu cầu trên portal | Khách gửi yêu cầu trả hàng từ trang chi tiết đơn của mình | In Scope | High | Có | Mở rộng | Trang "Đơn của tôi" của `portal` và `sale` có sẵn; nhóm thêm nút, biểu mẫu và controller | S2 · Tân: [ITCP-91](https://thanhtanto1208.atlassian.net/browse/ITCP-91) |
| Chính sách và tính tiền hoàn | Chính sách theo phiên bản | Cửa hàng tự nhập chính sách theo phiên bản và ngày hiệu lực; đơn cũ dùng bản lúc mua | In Scope | High | Có | Mở rộng | Odoo không có model chính sách hoàn; tự làm `refund.policy` | S1 · Quỳnh: [ITCP-152](https://thanhtanto1208.atlassian.net/browse/ITCP-152)<br>S2 · Quỳnh: [ITCP-92](https://thanhtanto1208.atlassian.net/browse/ITCP-92), [ITCP-211](https://thanhtanto1208.atlassian.net/browse/ITCP-211) |
| Chính sách và tính tiền hoàn | Kiểm điều kiện hoàn | Xét thời hạn, tình trạng hàng, bằng chứng theo chính sách đã cấu hình; trả kết quả có căn cứ | In Scope | High | Có | Mở rộng | Logic Python của nhóm | S1 · Quỳnh: [ITCP-99](https://thanhtanto1208.atlassian.net/browse/ITCP-99)<br>S2 · Quỳnh: [ITCP-155](https://thanhtanto1208.atlassian.net/browse/ITCP-155)<br>S2 · Phong: [ITCP-207](https://thanhtanto1208.atlassian.net/browse/ITCP-207) |
| Chính sách và tính tiền hoàn | Tính tiền hoàn | Tính theo giá thực trả, chính sách và tiền đã thu; phân biệt chưa biết và 0đ | In Scope | High | Có | Mở rộng | Logic Python dùng chung cho biểu mẫu và agent | S2 · Quỳnh: [ITCP-159](https://thanhtanto1208.atlassian.net/browse/ITCP-159) |
| Chính sách và tính tiền hoàn | Voucher, trả lẻ và trả cả nhóm | Tính ưu đãi mất hiệu lực khi trả lẻ, xác định khi nào phải trả cả nhóm (D21a) | In Scope | High | Có | Mở rộng | Đọc chương trình ưu đãi `sale_loyalty`, `pos_loyalty` có sẵn; phân bổ do nhóm tính | S2 · Quỳnh: [ITCP-97](https://thanhtanto1208.atlassian.net/browse/ITCP-97) |
| Chính sách và tính tiền hoàn | Lưu kết quả đánh giá | Mỗi lần tính lưu một bản đề xuất có căn cứ theo phiên bản Ticket | In Scope | High | Có | Mở rộng | Tự làm `refund.assessment` | S2 · Quỳnh: [ITCP-161](https://thanhtanto1208.atlassian.net/browse/ITCP-161) |
| Chính sách và tính tiền hoàn | Phân loại hướng xử lý | Xác định hoàn, đổi, bảo hành, sửa chữa hoặc chuyển nhân viên | In Scope | High | Có | Mở rộng | Logic của nhóm. Nhóm nâng từ P1 lên High | S2 · Quỳnh: [ITCP-163](https://thanhtanto1208.atlassian.net/browse/ITCP-163) |
| Chính sách và tính tiền hoàn | Biểu mẫu thiết lập, tách người duyệt và người chi | Áp dụng chính sách theo phạm vi; cửa hàng bật được yêu cầu người duyệt và người chi là hai người khác nhau | In Scope | Medium | Có | Mở rộng | Nhóm quyền `res.groups` có sẵn; biểu mẫu thiết lập do nhóm làm | S2 · Quỳnh: [ITCP-171](https://thanhtanto1208.atlassian.net/browse/ITCP-171) |
| Kiểm hàng, xác nhận và duyệt | Giữ số lượng, chặn trùng serial | Không hoàn vượt số đã mua; một serial không nằm trong hai Ticket | In Scope | High | Có | Mở rộng | Đọc serial `stock.lot` có sẵn; giữ số lượng do nhóm viết | S2 · Tân: [ITCP-94](https://thanhtanto1208.atlassian.net/browse/ITCP-94), [ITCP-210](https://thanhtanto1208.atlassian.net/browse/ITCP-210) |
| Kiểm hàng, xác nhận và duyệt | Nhận và kiểm hàng | Ghi số thực nhận và tình trạng, tách khỏi lời khách khai; chưa kiểm thì chưa duyệt | In Scope | High | Có | Mở rộng | Form kiểm hàng trên dòng Ticket | S2 · Phong: [ITCP-95](https://thanhtanto1208.atlassian.net/browse/ITCP-95), [ITCP-160](https://thanhtanto1208.atlassian.net/browse/ITCP-160) |
| Kiểm hàng, xác nhận và duyệt | Lập phiếu nhận trả trên Odoo | Lập phiếu nhập hàng trả về kho, không lập trùng. Agent lập sau khi người có quyền xác nhận | In Scope | High | Có | Có sẵn | Wizard trả hàng `stock.return.picking` có sẵn; nhóm gọi từ Ticket và công cụ agent. Nhóm nâng từ P1 lên High | S3 · Hậu: [ITCP-194](https://thanhtanto1208.atlassian.net/browse/ITCP-194) |
| Kiểm hàng, xác nhận và duyệt | Khách xác nhận, nhân viên duyệt | Khách xác nhận phương án trên portal; quản lý duyệt đúng phiên bản khách đã đồng ý | In Scope | High | Có | Mở rộng | Approvals là bản Enterprise nên tự làm; trang xác nhận trên `portal` | S2 · Quỳnh: [ITCP-96](https://thanhtanto1208.atlassian.net/browse/ITCP-96), [ITCP-212](https://thanhtanto1208.atlassian.net/browse/ITCP-212) |
| Kiểm hàng, xác nhận và duyệt | Bằng chứng ảnh, video, quét hóa đơn | Khách và nhân viên gửi ảnh, video; đọc mã từ ảnh hóa đơn, lỗi thì nhập tay; dọn file hết hạn | In Scope | Medium | Có | Mở rộng | Lưu file bằng `ir.attachment` có sẵn; OCR hóa đơn của Odoo là bản Enterprise nên tự làm | S2 · Phong: [ITCP-158](https://thanhtanto1208.atlassian.net/browse/ITCP-158)<br>S3 · Phong: [ITCP-162](https://thanhtanto1208.atlassian.net/browse/ITCP-162), [ITCP-105](https://thanhtanto1208.atlassian.net/browse/ITCP-105)<br>S3 · Hậu: [ITCP-185](https://thanhtanto1208.atlassian.net/browse/ITCP-185) |
| Chi tiền mô phỏng và quyết toán | Chứng từ chi mô phỏng | Lập đúng một chứng từ chi mô phỏng cho đề xuất đã duyệt, phân bổ về khoản đã thu | In Scope | High | Có | Mở rộng | Không ghi thanh toán thật; tự làm `refund.payout`, `refund.payout.line` và `refund.allocation` (phân bổ về khoản đã thu) | S3 · Tân: [ITCP-101](https://thanhtanto1208.atlassian.net/browse/ITCP-101) |
| Chi tiền mô phỏng và quyết toán | Chống chi trùng và đối soát | Gửi lại không chi lần hai; mất phản hồi thì giữ chờ đối soát | In Scope | High | Có | Mở rộng | Logic của nhóm | S3 · Tân: [ITCP-170](https://thanhtanto1208.atlassian.net/browse/ITCP-170) |
| Chi tiền mô phỏng và quyết toán | Bồi thường, phương thức hoàn, hủy trước khi chi, khiếu nại | Ghi bồi thường riêng; khách xin hủy thì chặn duyệt và chi, quản lý kết thúc hủy; chỉ nhận khiếu nại trước khi chi; đóng và mở lại Ticket | In Scope | High | Có | Mở rộng | Logic của nhóm | S3 · Quỳnh: [ITCP-172](https://thanhtanto1208.atlassian.net/browse/ITCP-172), [ITCP-107](https://thanhtanto1208.atlassian.net/browse/ITCP-107), [ITCP-108](https://thanhtanto1208.atlassian.net/browse/ITCP-108) |
| AI Agent | Công cụ đọc cho agent | Tìm đơn, đọc hồ sơ, tra chính sách, tính đề xuất; mọi công cụ kiểm quyền người dùng | In Scope | High | Có | Mở rộng | Module AI của Odoo là bản Enterprise; nhóm gọi API mô hình từ dịch vụ Python | S2 · Hậu: [ITCP-182](https://thanhtanto1208.atlassian.net/browse/ITCP-182), [ITCP-183](https://thanhtanto1208.atlassian.net/browse/ITCP-183)<br>S2 · Quỳnh: [ITCP-215](https://thanhtanto1208.atlassian.net/browse/ITCP-215), [ITCP-216](https://thanhtanto1208.atlassian.net/browse/ITCP-216) |
| AI Agent | Điều phối agent, ngắt khi AI lỗi | Agent trả lời có cấu trúc, dẫn nguồn; AI lỗi hoặc quá thời gian thì nhân viên làm tiếp trên biểu mẫu | In Scope | High | Có | Mở rộng | Logic của nhóm | S2 · Hậu: [ITCP-156](https://thanhtanto1208.atlassian.net/browse/ITCP-156) |
| AI Agent | Thao tác ghi có xác nhận | Agent tạo nháp Ticket, lập phiếu nhận trả sau khi người có quyền xác nhận | In Scope | High | Có | Mở rộng | Logic của nhóm, gọi wizard trả hàng có sẵn | S3 · Hậu: [ITCP-166](https://thanhtanto1208.atlassian.net/browse/ITCP-166) |
| AI Agent | Hỏi agent trong Ticket | Nhân viên hỏi ngay trên form Ticket, thấy nguồn và xác nhận thao tác | In Scope | High | Có | Mở rộng | Thành phần giao diện web của nhóm trên form Ticket | S2 · Hậu: [ITCP-102](https://thanhtanto1208.atlassian.net/browse/ITCP-102) |
| Vận chuyển, theo dõi và dashboard | Vận đơn GHN | Tạo và tra vận đơn GHN; thiếu dữ liệu thì báo rõ | In Scope | Medium | Có | Mở rộng | Odoo không có kết nối GHN; nhóm gọi API GHN | S3 · Hậu: [ITCP-195](https://thanhtanto1208.atlassian.net/browse/ITCP-195) |
| Vận chuyển, theo dõi và dashboard | Thông báo qua email | Gửi thông báo cho khách qua email | In Scope | Medium | Có | Có sẵn | Mẫu email `mail.template` có sẵn; nhóm soạn nội dung và gắn vào các bước của Ticket | S3 · Quỳnh: [ITCP-196](https://thanhtanto1208.atlassian.net/browse/ITCP-196) |
| Vận chuyển, theo dõi và dashboard | Theo dõi Ticket trên portal | Khách xem trạng thái Ticket và vận chuyển trên trang của mình | In Scope | High | Có | Mở rộng | Trang `portal` có sẵn; nhóm thêm trang theo dõi Ticket | S3 · Phong: [ITCP-164](https://thanhtanto1208.atlassian.net/browse/ITCP-164) |
| Vận chuyển, theo dõi và dashboard | Bàn giao đổi hàng và bảo hành | Ghi nhận khách đã nhận hàng đổi hoặc chuyển sang bảo hành, lưu xác nhận bàn giao rồi đóng Ticket | In Scope | Medium | Có | Mở rộng | Logic của nhóm trên Ticket. Thuộc P1 trong Định hướng và phạm vi | S3 · Quỳnh: [ITCP-169](https://thanhtanto1208.atlassian.net/browse/ITCP-169) |
| Vận chuyển, theo dõi và dashboard | Dashboard hoàn tiền | Số Ticket theo trạng thái, thời gian xử lý, lý do, tiền đã hoàn; mở được hồ sơ gốc | In Scope | High | Có | Mở rộng | View biểu đồ, pivot có sẵn của Odoo trên dữ liệu Ticket | S2 · Phong: [ITCP-103](https://thanhtanto1208.atlassian.net/browse/ITCP-103)<br>S3 · Phong: [ITCP-104](https://thanhtanto1208.atlassian.net/browse/ITCP-104) |

### Out of Scope

| Functional Group | Feature | Description | Scope | Priority | MVP | Odoo hỗ trợ | Ghi chú |
|---|---|---|---|---|---|---|---|
| Nền tảng addon và dữ liệu demo | App độc lập, API cho ứng dụng ngoài Odoo | Ứng dụng riêng hoặc máy chủ công cụ cho bên ngoài | Out of Scope | Low | Không | Mở rộng | P2 trong Định hướng và phạm vi |
| Chi tiền mô phỏng và quyết toán | Chuyển tiền thật | Chi tiền qua ngân hàng hoặc cổng thanh toán | Out of Scope | Low | Không | Có sẵn | Odoo có thanh toán `account.payment`; đồ án chỉ chi mô phỏng |
| Vận chuyển, theo dõi và dashboard | Nhiều hãng vận chuyển | Kết nối thêm hãng ngoài GHN | Out of Scope | Low | Không | Mở rộng | P2 |
| Chính sách và tính tiền hoàn | Trình tạo quy trình hoặc quy tắc tùy ý | Cửa hàng tự vẽ quy trình, tự viết quy tắc | Out of Scope | Low | Không | Có sẵn | Odoo có `base_automation`; đồ án dùng tham số chính sách |
| AI Agent | Học máy phát hiện gian lận, dự báo | Mô hình dự đoán gian lận hoặc số lượng hoàn | Out of Scope | Low | Không | Mở rộng | P2 |
| Kiểm hàng, xác nhận và duyệt | Quản lý sửa chữa, hàng đã qua sử dụng | Lệnh sửa chữa, nhập lại hàng cũ | Out of Scope | Low | Không | Có sẵn | Module `repair` có sẵn; đồ án chỉ bàn giao sang bảo hành |
| Tiếp nhận và tra cứu Ticket | Viết lại website, giỏ hàng, checkout | Thay website DoAnJS hiện tại | Out of Scope | Low | Không | Có sẵn | Giữ nguyên website, chỉ dựng trang portal cần cho demo |

## 10. Điểm cần cập nhật ở code và tài liệu khác

So với code trên nhánh `staging` ngày 27/12/2026, sau khi gộp [PR #19](https://github.com/thanhhau15112000-dev/impossible/pull/19), [#30](https://github.com/thanhhau15112000-dev/impossible/pull/30), [#31](https://github.com/thanhhau15112000-dev/impossible/pull/31) và [#38](https://github.com/thanhhau15112000-dev/impossible/pull/38), và tài liệu ở [PR #15](https://github.com/thanhhau15112000-dev/impossible/pull/15). SRS theo quy trình trên `staging`, chính sách và ca mẫu của Quỳnh. Bảng này ghi phần code chưa có hoặc chưa khớp.

| Điểm | Hiện tại | Theo SRS | Nơi cập nhật |
|---|---|---|---|
| Thời điểm giữ số lượng | Phép tính số còn được trả đã trừ cả Ticket ở Đã xác minh | Chỉ giữ từ Chờ nhận hàng trả (FR17) | Phần giữ số lượng ITCP-94 |
| Khách gửi trên portal | Ticket dừng ở Đã xác minh. Máy chủ chưa nhận ra yêu cầu gửi trùng, nên gửi lại khi còn số lượng sẽ tạo thêm Ticket | Sang Chờ nhận hàng trả và giữ hàng ngay (FR17), gửi trùng chỉ tạo một Ticket (FR1) | Phần gửi yêu cầu ITCP-91 |
| Kho nhận thiếu | Màn hình nhận hàng bắt nhận đủ số lượng từng sản phẩm, chưa có thao tác tách | Tách Ticket rồi tính lại (FR6), giữ nguyên công thức | Phần nhận hàng ITCP-95 |
| Serial thực nhận không khớp | Màn hình nhận hàng chặn, Ticket dừng ở Chờ nhận hàng trả và chưa có bước chuyển Quản lý | Dừng tính tiền và chuyển Quản lý nghiệp vụ xác minh (BR20, CS-3.4) | Phần nhận hàng ITCP-95 |
| Dấu đã từ chối | Có dấu khi khách không nhận phương án hoặc kết quả xét là từ chối. Chưa có dấu khi người duyệt từ chối ở bước Chờ phê duyệt | Có dấu và chặn duyệt lại (FR7) | Phần duyệt ITCP-212 |
| Bồi thường thêm | Chưa có trên `staging`. [PR #16](https://github.com/thanhhau15112000-dev/impossible/pull/16) đang chờ review, chỉ cho nhập với Ticket một dòng hàng | Áp dụng cả Ticket nhiều dòng hàng (FR22, BR30), cần chốt cách phân bổ | Phần bồi thường ITCP-172 |
| Khách không có tài khoản | Có mã qua email để xác minh chủ đơn, nhưng xác nhận phương án vẫn phải đăng nhập portal | Liên kết hoặc mã qua email, tại quầy đối chiếu hóa đơn, mất kênh thì Quản lý đối chiếu (BR28) | Phần xác nhận ITCP-96 |
| Hủy vì quá hạn bàn giao | Ticket chưa lưu hạn bàn giao nên chưa phân biệt được Ticket quá hạn, nhân viên tiếp nhận vẫn hủy được | Quá hạn thì chỉ Quản lý nghiệp vụ gia hạn hoặc hủy (BR19) | Phần hủy và đóng ITCP-209 |
| Hạn xử lý từng bước | Ticket chưa lưu hạn, chưa có dấu Quá hạn và chưa gia hạn được | Mỗi bước có hạn, trễ thì hiện Quá hạn, Quản lý gia hạn được (FR26, FR27, BR31, BR32) | Phần chính sách và thời hạn ITCP-211 |

Ba điểm SRS đang ghi tạm, cần Quỳnh xác nhận:

- **Hủy một phần:** SRS ghi hủy cho cả Ticket theo quy trình nghiệp vụ trên `staging`. Mục 1 của `refund-policies.md` ở PR #15 còn ghi mỗi dòng có hồ sơ riêng, nên cần sửa theo Ticket nhiều dòng hàng.
- **Không đúng mô tả, đã mở hộp:** SRS không trừ phí mở hộp. Quy trình nghiệp vụ chỉ xét nguyên seal khi khách đổi ý và code trên `staging` cũng không trừ, nhưng ca RC09 mới có trường hợp còn nguyên seal.
- **Giao sai sau hạn hoàn:** SRS xét đổi rồi bảo hành, theo code trên `staging`. Bảng voucher trong quy trình nghiệp vụ cũng xét đổi trả, bảo hành khi lỗi do cửa hàng, nhưng CS-2.2 và CS-2.4 chỉ ghi lỗi nhà sản xuất nên cần bổ sung điều khoản.
