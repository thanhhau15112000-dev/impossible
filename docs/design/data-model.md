# 04 · Mô hình dữ liệu

[Quy trình](business-baseline.md) · [Kiến trúc](architecture.md) · [Công cụ](../integration.md)

Các model và tên trường là thiết kế đề xuất cho addon Odoo 19 Community. Khi khách trả thêm một chiếc, hệ thống cần biết chiếc nào còn được trả, đề xuất nào đã được duyệt và khoản tiền nào đã chi.

## Dữ liệu demo và dữ liệu vận hành

`gocsetup_demo` tạo dữ liệu giả lập trong các model Odoo chuẩn cho khách, sản phẩm, đơn, giá, giao nhận và căn cứ thu tiền. Gắn mã ngoài ổn định cho dữ liệu mẫu để nâng cấp không tạo đơn trùng. Chỉ dùng dữ liệu đã ẩn danh hoặc tự tạo. `refund_agent` đọc cùng nguồn như khi cài ở shop khác và sở hữu các bản ghi `refund.*`. Không thêm trường bắt buộc chỉ có trong addon demo.

## 1. Một hồ sơ đại diện cho điều gì?

Nháp tiếp nhận chưa xác minh chỉ lưu tham chiếu tra cứu và mô tả tối thiểu. Khi đã xác định dòng, dùng một Ticket xuyên suốt. Trước khi xác minh, chưa buộc liên kết khách và chưa giữ số lượng. Khi chuyển sang yêu cầu hoàn, giữ nguyên mã Ticket và lịch sử. Mỗi Ticket hoàn tiền thuộc một công ty, một khách đã xác minh và một đơn, gồm các dòng bán khách chọn trong một lần yêu cầu. Mỗi dòng bán xuất hiện tối đa một lần trong Ticket và có thể trả nhiều đơn vị.

| Định danh | Cách dùng |
| --- | --- |
| `ticket_id` | Khóa chính duy nhất của Ticket. Trong thiết kế Odoo này dùng `refund.case.id`. Trường `name` là mã hiển thị cho người dùng. |
| `order_line_id` | Dòng bán gốc, thể hiện bằng đúng một trong hai trường `sale_line_id` hoặc `pos_line_id`. Nhiều Ticket có thể cùng tham chiếu một dòng. |
| `order_id`, `product_id` | Lấy từ dòng bán. Không đặt khóa duy nhất trên cặp đơn và sản phẩm vì một sản phẩm có thể xuất hiện ở nhiều dòng với giá khác nhau. |

Ticket có một hoặc nhiều `refund.case.line`, mỗi dòng giữ yêu cầu và kết quả kiểm hàng của một dòng bán. Quà tặng liên quan được tham chiếu làm căn cứ tính, không tạo dòng yêu cầu riêng.

```mermaid
erDiagram
    RES_COMPANY ||--o{ REFUND_CASE : owns
    RES_PARTNER |o--o{ REFUND_CASE : requests
    REFUND_CASE ||--|{ REFUND_CASE_LINE : contains
    SALE_ORDER_LINE |o--o{ REFUND_CASE_LINE : online
    POS_ORDER_LINE |o--o{ REFUND_CASE_LINE : counter
    REFUND_CASE ||--o{ REFUND_ASSESSMENT : evaluates
    REFUND_POLICY ||--o{ REFUND_ASSESSMENT : governs
    REFUND_ASSESSMENT ||--o| REFUND_PAYOUT : authorizes
    REFUND_PAYOUT ||--|{ REFUND_PAYOUT_LINE : includes
    REFUND_CASE_LINE ||--o{ REFUND_PAYOUT_LINE : consumes
    REFUND_PAYOUT_LINE ||--|{ REFUND_ALLOCATION : allocates
    REFUND_CASE ||--o{ REFUND_EVENT : records
```

Hai quan hệ Sales và POS loại trừ nhau. Tên in hoa trong sơ đồ tương ứng với tên model Odoo dùng dấu chấm. Các model bắt đầu bằng `refund.` là đề xuất cho addon. Chưa có migration hay bảng triển khai trong database thử.

## 2. Nguồn dữ liệu có sẵn

| Cần biết | Đơn Sales | Đơn tại quầy (POS) |
| --- | --- | --- |
| Khách, công ty và kênh mua | Từ `sale.order.line.order_id` đến `sale.order` | Từ `pos.order.line.order_id` đến `pos.order` |
| Số lượng và giá trị bán | `product_uom_qty`, `qty_delivered`, `price_total` | `qty`, `price_subtotal_incl` của dòng bán gốc |
| Mốc xét hạn | Ngày khách nhận món theo bằng chứng giao nhận. Lần theo `move_ids` và phiếu giao liên quan | Ngày mua theo `date_order` của đơn gốc |
| Căn cứ thu tiền | `invoice_lines` → `account.move.line` → hóa đơn và thanh toán đã đối soát | `pos.payment.pos_order_id`, `amount` và trạng thái đơn, đối chiếu tổng theo lần bán |
| Lịch sử hoàn | Hóa đơn điều chỉnh giảm `out_refund`, liên kết dòng qua `sale_line_ids`, đối chiếu hóa đơn và tình trạng thanh toán | Dòng trả tham chiếu dòng bán qua `refunded_orderline_id`, đối chiếu phiếu và khoản thanh toán POS |
| Serial gốc | `stock.move.line.lot_id` hoặc bằng chứng bán hàng đã xác minh | `pos.order.line.pack_lot_ids` hoặc bằng chứng bán hàng đã xác minh |

Các trường giá là điểm bắt đầu đối chiếu. Chỉ dùng làm giá thực trả sau khi xác định thuế, khoản giảm riêng và khoản giảm phân bổ. Hóa đơn đã ghi sổ chưa chứng minh khách đã trả đủ. Một phiếu xuất kho có thể chỉ ghi thời điểm xuất. Nếu giao nhiều đợt, phải xác định lần giao liên quan đến phần trả. Không lấy ngày giao cuối của cả đơn để suy ra hạn của mọi món.

Khi một chứng từ gộp nhiều dòng bán, một đơn có nhiều lần thu hoặc một lần thu trả cho nhiều đơn, phải xác định được phần phân bổ. Nếu chưa có căn cứ, chặn tính tự động cho phần liên quan. MVP dùng VND và hàng đếm theo chiếc như bộ mẫu. Dữ liệu khác đơn vị hoặc tiền tệ cần quy tắc quy đổi trước khi xử lý.

## 3. Các bản ghi do Impossible quản lý

Tên trường bên dưới là đề xuất để nhóm thống nhất trước khi viết mã. `Many2one` là liên kết đến một bản ghi Odoo. `Selection` giới hạn giá trị theo danh sách. `Monetary` luôn đi cùng `currency_id`. Tiền khi trao đổi giữa các hàm dùng số nguyên VND, thời điểm lưu theo UTC và đổi sang múi giờ cửa hàng khi tính ngày.

### 3.1. Hồ sơ và dòng yêu cầu

| Model | Trường chính | Điều kiện |
| --- | --- | --- |
| `refund.case` | `name` (mã), `company_id`, `partner_id`, `currency_id`, `created_by_id`, `requested_at` | Mã duy nhất trong công ty. Ghi nguồn tiếp nhận và người thao tác theo phiên. Để trống khách khi chưa xác minh, không gán tài khoản công cộng làm chủ đơn. |
| | `purchase_channel`, `intake_channel`, `refund_method` (Selection) | Kênh mua suy ra từ nguồn. Nơi tiếp nhận là portal hoặc quầy. Phương thức hoàn do khách xác nhận, có thể để trống trước bước duyệt. |
| | `verification_method`, `verified_by_id`, `verified_at`, `verification_ref` | Gắn với khách và đơn đã kiểm tra. Chỉ lưu bằng chứng xác minh cần thiết. Không lưu OTP trong hồ sơ, lời nhắc hay nhật ký. |
| | `state`, `version` (số nguyên), `current_assessment_id`, `approved_assessment_id` | Hai liên kết đề xuất có thể trống. Nếu có, chúng phải thuộc hồ sơ này. Chỉ dịch vụ nghiệp vụ được cập nhật. |
| `refund.case.line` | `case_id`, `sale_line_id`, `pos_line_id`, `requested_qty`, `reason_code`, `customer_note` | `case_id` bắt buộc. Cặp Ticket và dòng bán là duy nhất. Tạo Ticket và các dòng trong cùng giao dịch. Mỗi dòng có đúng một liên kết dòng gốc. Số lượng yêu cầu nguyên dương. Ảnh dùng `ir.attachment` gắn với đúng bản ghi có kiểm quyền. |
| | `received_qty`, `eligible_qty`, `inspection_state`, `condition_code`, `inspected_by_id`, `inspected_at` | Tách lý do khách khai khỏi tình trạng kiểm tra. Trạng thái kiểm phân biệt chưa kiểm với đã kiểm và nhận 0 món. Ghi thực nhận kể cả khi lệch, chặn duyệt phần chưa đối chiếu. |
| | `serial_status`, `account_logout_status`, `activation_status`, `box_missing`, `missing_accessories`, `gift_evidence` | `serial_status` gồm `unknown`, `not_applicable`, `matched`, `mismatched` (sê-ri khác) và `unreadable` (tem không đọc được); chỉ bước nhận hàng trả được ghi. Trạng thái kiểm đặc thù phân biệt chưa biết, không áp dụng và kết quả đã xác minh. Ghi loại phụ kiện, dòng quà gốc và căn cứ giá niêm yết dùng để trừ. |

**D17 · Sê-ri không đối chiếu được.** `refund.case` lưu `serial_report_read` (mã kho đọc được), `serial_report_note` và `serial_report_photo` do kho gửi Quản lý. Quyết định của Quản lý và căn cứ ghi trong `refund.event`.

**D14 · Bộ bằng chứng.** Đề xuất lưu `retention_days` chụp tại lúc tạo bộ, `closed_at`, `delete_after` và `purged_at`. Không tham chiếu động cấu hình hiện tại để tính hạn xóa. Kiểm tra quyền tải cả khi tệp bị ẩn. Chỉ xóa tệp đủ điều kiện theo [vòng đời media](architecture.md#d14--vòng-đời-ảnh-và-video).

**D31 · Đơn vị được trả.** Gắn serial nếu có với dòng gốc. Nếu thiếu serial, kiểm soát tổng số lượng trên dòng. Tách số đang yêu cầu khỏi số đã hoàn, chuyển trạng thái một lần để không trừ hai lần. Xem [kiểm tra khi tạo Ticket](architecture.md#d31--kiểm-tra-khi-tạo-hoặc-chuyển-ticket-sang-hoàn).

Đối chiếu công ty và khách của Ticket với đơn gốc. Nếu người mua POS chưa có thông tin định danh, không gán khách theo số điện thoại tự khai hoặc dùng chung một khách vãng lai để tính lịch sử 30 ngày. Chuyển nhân viên xác minh trước khi tạo hồ sơ tài chính. Tệp đính kèm phải kiểm quyền cả khi tải trực tiếp.

**Tiếp nhận và bàn giao.** Mỗi Ticket giữ hướng xử lý, trạng thái con (kể cả chưa phát hiện lỗi), người hoặc nhóm đang phụ trách, tham chiếu yêu cầu ban đầu và xác nhận bàn giao. Khiếu nại sau chi liên kết lần xử lý gốc. Dùng `refund.event` để truy lịch sử chuyển hướng, đóng và mở lại.

**D15, D17.** Lưu trên Ticket hoặc qua liên kết Odoo thông tin lấy hàng đã xác nhận, mã yêu cầu GHN, mã vận đơn, trạng thái, thời điểm tra cứu, lỗi cuối và tham chiếu phiếu nhận trả. Chỉ người có quyền xem thông tin liên hệ. Mỗi lần đặt lấy có mã riêng để truy vấn lại sau gián đoạn.

### 3.2. Chính sách, đề xuất và lịch sử

| Model | Nội dung cần lưu | Quy tắc |
| --- | --- | --- |
| `refund.policy` | Công ty, mã bộ chính sách, phiên bản, khoảng hiệu lực, các điều khoản có mã và tham số tính | Một bản ghi là một phiên bản. Không sửa đè phiên bản đã được viện dẫn. Nếu nhiều phiên bản cùng áp dụng hoặc không rõ mốc chọn, chuyển quản lý. |
| `refund.assessment` | `case_id`, `case_version`, `policy_id`, `evaluated_at`, căn cứ theo dòng, tham chiếu nguồn, kết quả, trạng thái xác định tiền, số tiền, mã điều khoản, các tiêu chí chưa đạt và dữ liệu thiếu | Mỗi lần đánh giá tạo bản ghi mới. Giữ ảnh chụp giá trị đã dùng cùng mã nguồn để giải thích quyết định sau này. Bản tóm tắt của AI không thay đổi số liệu. |
| `refund.event` | Hồ sơ, phiên bản, loại sự kiện, người thực hiện hoặc quy tắc, thời điểm, thay đổi, lý do và liên kết đến đề xuất hoặc chứng từ | Ghi cùng giao dịch với thay đổi. Duyệt phải trỏ đúng đề xuất, kênh chi và căn cứ giao dịch thu. Từ chối phải có lý do. Sửa sai bằng sự kiện mới, không sửa lịch sử từ giao diện. |

`version` là phiên bản **dữ liệu đầu vào**. Tăng khi sửa dòng, xác minh, kiểm hàng, bằng chứng hay phương thức hoàn. Đổi trạng thái cũng phải so trạng thái hiện hành trong giao dịch. Chỉ ghi thêm nhật ký không làm hết hiệu lực đề xuất. Khi nguồn ngoài hồ sơ thay đổi, phải đọc lại trước khi chi dù phiên bản vẫn khớp.

- **Thiết lập.** Mỗi phiên bản lưu trạng thái nháp, đã duyệt hoặc ngừng áp dụng, người duyệt, thời điểm và phạm vi. Đơn hoặc dòng bán liên kết phiên bản khách nhận lúc mua hay bằng chứng tương đương. Đề xuất không dùng chính sách nháp.
- **D26.** Gắn sự kiện thông báo và xác nhận với mã đề xuất, phiên bản, số tiền, phương thức, kênh, người xác nhận, thời điểm, kết quả gửi và tham chiếu bằng chứng. Gửi thành công và đồng ý là hai sự kiện riêng.
- **D27.** Mỗi tiêu chí trong đánh giá có mã, mức ảnh hưởng, kết quả, nhãn màu, lý do, tham chiếu nguồn và điều khoản. Người duyệt được lưu riêng với kết quả agent. Không lưu tỷ lệ tin cậy do AI tự ước lượng.

**Tiền chưa biết khác 0đ.** Dùng `amount_status` với các giá trị `unknown`, `not_applicable` và `known`. Chỉ đọc số tiền khi là `known`. Ví dụ, serial không khớp cần quản lý xác minh, yêu cầu đổi hàng chưa phát sinh đề xuất tiền, còn đơn đã xác minh chưa thu có số tiền hoàn xác định bằng 0. Giá trị mặc định 0 của trường số không được quyết định nhánh.

**D21a · Căn cứ tính theo nhóm ưu đãi.** Trên từng đề xuất, lưu hoặc tham chiếu phiên bản điều khoản lúc mua, mã lần áp dụng ưu đãi trên đơn, các dòng gốc và số lượng thuộc nhóm, phần giảm từng dòng, phần đã thu hồi, phần cần thu hồi thêm và các lần trả liên quan. Phân biệt kết quả yêu cầu trả cả nhóm với khoản hoàn 0đ. Khi không đủ bù ưu đãi, lưu danh sách món còn thiếu và chặn chi lẻ. Dùng cùng định danh nhóm giữa các Ticket, không gộp Ticket hoặc dùng chung mã voucher để nối các đơn khác nhau.

### 3.3. Chứng từ mô phỏng và phần tiền đã sử dụng

- **D24.** Ghi `refund_amount` và `extra_refund` riêng trên phương án và kết quả chi. Lưu lý do bồi thường, căn cứ duyệt và nguồn chi riêng. Chỉ phần hoàn hàng phân bổ vào nguồn thu đơn gốc. Tổng khách nhận bằng tổng hai khoản.
- `refund.payout` lưu công ty, đề xuất đã duyệt, mã yêu cầu, nội dung yêu cầu dùng để nhận diện lần gửi lại, phương thức đã chọn, số tiền, tiền tệ, trạng thái, mã chứng từ mô phỏng, người và thời điểm xác nhận. Mỗi đề xuất đã duyệt chỉ sinh tối đa một chứng từ. Chỉ cho phép một chứng từ đang xử lý hoặc đã xác nhận cho một hồ sơ, kể cả khi đổi mã yêu cầu.
- `refund.payout.line` lưu `payout_id`, `case_line_id`, `qty` và `amount`. Cặp chứng từ và dòng hồ sơ là duy nhất. Chỉ ghi số lượng tại đây. Tổng tiền các dòng hoàn hàng bằng `refund_amount`.
- `refund.allocation` lưu `payout_line_id`, khóa nguồn thu và `amount` dương. Mỗi cặp dòng chi và nguồn thu chỉ xuất hiện một lần. Tổng phân bổ bằng tiền của dòng chi, cùng công ty và tiền tệ. Ví dụ hoàn một món 400.000đ từ hai khoản thu 150.000đ và 250.000đ tạo một dòng chi số lượng 1 và hai phân bổ. Cộng số lượng sau khi nối với bảng phân bổ sẽ sai thành 2.
- Mỗi nguồn tiền cần khóa ổn định gồm công ty, loại nguồn và tham chiếu giao dịch đã xác minh. Lưu liên kết Odoo có kiểu rõ ràng với chứng từ hoặc thanh toán liên quan. Mã tham chiếu do mô hình AI cung cấp không phải bằng chứng.
- Lịch sử có trước khi cài addon vẫn được tính từ Sales và POS. Khi một lần chi mô phỏng có thêm chứng từ kế toán hoặc phiếu trả POS, nối chúng với cùng lần hoàn. Nếu không xác định được liên kết thì dừng đối soát, không cộng hai lần hoặc tự loại theo số tiền trùng nhau.

| Kiểm soát | Nơi thực hiện |
| --- | --- |
| Đúng một dòng Sales hoặc POS, số lượng yêu cầu dương, mã yêu cầu duy nhất theo công ty, một chứng từ mỗi đề xuất | Ràng buộc cơ sở dữ liệu, bổ sung kiểm tra nghiệp vụ để báo lỗi dễ hiểu. |
| Cùng đơn, quyền trên dòng và công ty, dữ liệu kiểm hàng, phiên bản, trạng thái, trần hoàn | Dịch vụ Odoo kiểm lại ngay trong giao dịch ghi. Xem [quy tắc đồng thời](architecture.md#ghi-chứng-từ-và-chống-hoàn-trùng). |
| Tra cứu lịch sử theo khách và khoảng thời gian áp dụng, theo dòng bán, theo nguồn thu | Lập chỉ mục cho công ty và khách cùng thời gian xác nhận, liên kết dòng gốc và khóa nguồn. Không đếm số dòng nhật ký thay cho số lần hoàn. |
| Lưu hồ sơ và bằng chứng | Không xóa dây chuyền hồ sơ đã có quyết định hoặc chứng từ khi lưu trữ đơn hay chính sách. Giới hạn đọc theo công ty, vai trò và chủ đơn. |

**Tích hợp kho và kế toán.** Liên kết hồ sơ với phiếu nhận trả hoặc dịch chuyển kho đã có khi áp dụng. Ghi nhận hàng thực nhận và xác nhận chi là hai sự kiện riêng. Không tạo dịch chuyển kho thứ hai cho món đã được POS nhập lại. Khi chỉ chạy demo, chứng từ `refund.payout` phải ghi rõ là mô phỏng. Không tự sinh bút toán thực từ kết quả chatbot.

<a id="h04-cancel"></a>
### H04 · Yêu cầu hủy và giữ chi

Bổ sung trên `refund.case` trường `cancel_hold` bắt buộc, mặc định `none`, hai mức giữ `requested` và `withdrawn_hold`. Lưu `cancel_version` tại thời điểm xin hủy và dấu vết đã duyệt trước đó để không mất yêu cầu quản lý xác nhận khi phương án bị vô hiệu. Đây là dữ liệu phụ, không thay đổi 12 trạng thái chính.

Ghi từng lần xin, rút, bác, kết thúc hủy và gỡ giữ vào `refund.event` với người thực hiện, thời điểm, lý do, phiên bản, trạng thái trước/sau và chứng từ liên quan. Thao tác lặp không ghi lại kết quả hay giải phóng số lượng lần hai. Khóa và đọc lại theo thứ tự `refund.case` → yêu cầu hủy → `refund.payout` → `TXN`, cùng giao dịch với quyết định. Nếu chi thành công sau khi xin hủy, ghi kết quả và chuyển sang điều chỉnh D34, không hủy giao dịch gốc.

## 4. Các điểm cần thử trên dữ liệu của doanh nghiệp

| Ca | Dữ liệu quan sát được trong `refund_demo` | Điều phải chứng minh trước khi dùng thật |
| --- | --- | --- |
| Hai kênh | `SO001` và `POS001` cùng có ID 1. Trong 464 dòng, mọi cặp mã đơn và mã sản phẩm đều duy nhất. | Thử thêm hai dòng cùng sản phẩm trên một đơn, khác giá hoặc serial. Bộ mẫu hiện tại sẽ không phát hiện lỗi chọn dòng đầu tiên. |
| Serial | 158 dòng có serial trong CSV. Odoo ghi trong mô tả của 100 dòng Sales và 58 dòng POS. Hai bảng `stock_lot` và `pos_pack_operation_lot` đều trống. | Thử thiết bị có serial quản lý bằng kho và POS. Chuỗi mô tả chỉ giúp tìm kiếm, không tự xác nhận serial khớp. |
| Quà tặng | 33 dòng SP40 bán với giá 0đ. Trong ca RC33, giá niêm yết balo là 390.000đ. | Phải biết quà đi cùng món nào và giá áp dụng. Không suy ra mọi dòng giá 0 đều là quà, không dùng lại giá hiện tại khi không rõ căn cứ lịch sử. |
| Giá và thanh toán | 37 dòng đã giảm có giá sau giảm. Sáu đơn Sales chưa có hóa đơn đã ghi sổ, bốn trong số đó được CSV đánh dấu đã thu. | Thử giảm giá theo đơn, thanh toán từng phần và giao nhiều lần. Xác minh nguồn thu riêng trước khi xét 0đ. |

Các quan sát lấy từ [bộ mẫu tại 41ec0d0](https://github.com/thanhhau15112000-dev/impossible/tree/41ec0d0961341021c6f5886ef717851af1d4319e/data/mau) và PostgreSQL sau khi nhập. Tên, kiểu và quan hệ Odoo được đối chiếu qua `ir.model.fields` và các dòng chứng từ mẫu. Đây chưa phải kết quả cài hoặc chạy addon.
