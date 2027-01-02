# Q01 · Đối chiếu quy tắc nghiệp vụ D01–D35 và Sơ đồ trạng thái Ticket

[Định hướng và phạm vi](design-direction.md) · [Quy trình nghiệp vụ](business-baseline.md) · [Kiến trúc](architecture.md) · [Mô hình dữ liệu](data-model.md) · [Nghiệm thu](../acceptance-and-demo.md)

Tài liệu này là đầu ra của **Q01 (`ITCP-99`)**, dùng để khóa ánh xạ giữa từng quy tắc nghiệp vụ (`D01–D35`, bổ sung `D36` đã nêu trong `business-baseline.md`) với đầu việc triển khai (`H/T/Q`) và ca kiểm thử (`P0/P1`), đồng thời cung cấp sơ đồ trạng thái Ticket và bảng điều kiện chuyển bước để triển khai **T04 (`ITCP-150`)**.

## 1. Quy ước ký hiệu

- **`D01–D36`:** Mã quy tắc/quyết định nghiệp vụ (*Decision*) đã thống nhất cho sản phẩm Impossible trên Odoo 19 Community.
- **Mã đầu việc theo thành viên phụ trách trên Jira (`ITCP`):**
  - **`H01–H11` (Hậu):** Kiến trúc, khung addon Odoo, dữ liệu demo, đọc dữ liệu Odoo, công cụ & điều phối AI Agent, GHN/thông báo, khóa giao dịch.
  - **`T01–T13` (Tân):** Giao diện & luồng Ticket, tra cứu, portal, vòng đời trạng thái, giữ số lượng/serial, nhận & kiểm hàng, xác nhận/duyệt, bằng chứng/OCR, chứng từ chi & đối soát, dashboard.
  - **`Q01–Q12` (Quỳnh):** Đặc tả nghiệp vụ, phiên bản chính sách `refund.policy`, xét điều kiện hoàn, bộ chính sách mẫu & ca tính tay, tính tiền & đồng lẻ, voucher/trả cả nhóm, lưu đánh giá `refund.assessment`, phân loại hướng xử lý, quyết toán/bồi thường/khiếu nại, cấu hình phạm vi & tách quyền, báo cáo & bảo vệ.
  - **`P01–P13` (Phong):** Chiến lược kiểm thử, dữ liệu theo vai trò, cầu nối `refund_driver`, chạy và nghiệm thu các ca `P0-01..P0-18` và `P1-01..P1-04`.
- **`P0-01..P0-18`, `P1-01..P1-04`:** Mã ca nghiệm thu trong [Nghiệm thu và demo](../acceptance-and-demo.md) và `tests/test_refund_acceptance.py`.

---

## 2. Bảng đối chiếu quy tắc nghiệp vụ D01–D35 (và D36)

> **Lưu ý về nguồn mã:** Trong [business-baseline.md](business-baseline.md), 26 mã quy tắc được gắn nhãn `Dxx` trực tiếp (`D05`, `D10`, `D11a–c`, `D12a–c`, `D14–D20`, `D21a–b`, `D22–D24`, `D25a–b`, `D26–D29`, `D31–D36`). Mười mã nền tảng còn lại (`D01–D04`, `D06–D09`, `D13`, `D30`) đã được gộp thành văn xuôi trong [design-direction.md](design-direction.md) và [business-baseline.md](business-baseline.md); bảng dưới ánh xạ đầy đủ cả hai nhóm để không bỏ sót đầu việc và ca kiểm nào.

| Mã quy tắc | Nội dung ngắn | Việc xử lý (H/T/Q) | Ca kiểm (P0/P1 & task P) | Ghi chú nguồn |
| --- | --- | --- | --- | --- |
| **D01** | Phát triển Impossible dưới dạng addon Odoo 19 CE độc lập (`refund_agent`), chạy được cùng hoặc không cần `gocsetup_demo`; ưu tiên KISS. | `H01`, `H02`, `H03`, `H11` | `P0-15`, `P0-16`, `P0-17` (`P04`, `P11`) | Gộp trong `design-direction.md` (Phạm vi & Merchant demo) |
| **D02** | Không gắn cứng chính sách vào lõi; cửa hàng cấu hình, duyệt chính sách theo phiên bản và áp dụng bản có hiệu lực lúc mua. | `Q02`, `Q04`, `H03` | `P0-14` (`P02`, `P06`, `P08`) | Gộp trong `design-direction.md` & `business-baseline.md` (Thiết lập nghiệp vụ) |
| **D03** | Khách dùng portal cửa hàng (form mặc định từ `refund_agent`, shop có thể tùy chỉnh); nhân viên dùng danh sách, chi tiết Ticket và dashboard trong Odoo. | `H03`, `T01`, `T03`, `T13` | `P0-16`, `P0-17` (`P05`, `P11`) | Gộp trong `business-baseline.md` (Giao diện khách hàng và nhân viên) |
| **D04** | Mỗi Ticket hoàn tiền gồm các dòng bán (`sale.order.line` hoặc `pos.order.line`) khách chọn trong 1 lần yêu cầu trên 1 đơn, mỗi dòng bán tối đa 1 lần; giữ mã Ticket xuyên suốt khi đổi hướng. | `H04`, `T01`, `T03`, `T04` | `P0-02`, `P0-18` (`P05`) | Gộp trong `business-baseline.md` & `data-model.md` mục 1 |
| **D05** | Tìm đơn theo mã đơn, SĐT, quét ảnh/camera hóa đơn không cần đăng nhập; che dữ liệu nhạy cảm khi chưa xác minh; tra cứu không cấp quyền sửa/nhận tiền. | `T02`, `T08`, `H05`, `H06` | `P0-01`, `P0-02`, `P1-02` (`P05`, `P12`) | Có nhãn `D05` trong `business-baseline.md` |
| **D06** | Từ chi tiết đơn, khách chọn sản phẩm và mô tả vấn đề ngay cả khi chưa biết muốn hoàn, đổi hay bảo hành. | `T03`, `Q08` | `P0-01`, `P0-02` (`P05`) | Gộp trong `business-baseline.md` (bước 2 · Gửi yêu cầu) |
| **D07** | Phân loại 5 hướng xử lý (hoàn tiền, đổi hàng, bảo hành/sửa chữa, tư vấn, chuyển nhân viên); tranh chấp hoặc thiếu quy định thì chuyển nhân viên. | `Q08`, `H06`, `H07`, `T13` | `P1-04` (`P10`, `P12`) | Gộp trong `business-baseline.md` (bước 3 · Chọn hướng xử lý) |
| **D08** | Xét lý do hoàn tiền (hỏng, giao sai, không đúng mô tả, đổi ý, khác) và điều kiện sản phẩm theo chính sách áp dụng. | `Q03`, `T03` | `P0-10`, `P0-14` (`P06`, `P08`) | Gộp trong `business-baseline.md` (bước 4 · Xét hoàn tiền) |
| **D09** | Nhờ agent hỗ trợ trong app (tra đơn, điền nháp, giải thích phép tính theo quyền) nhưng giữ đường xử lý thủ công khi AI lỗi. | `H06`, `H07`, `T11` | `P0-13`, Demo chính (`P10`) | Gộp trong `business-baseline.md` (Nhờ agent hỗ trợ) & `integration.md` |
| **D10** | Đơn vị xét hạn mức hoàn tiền do cửa hàng thiết lập theo chính sách. | `Q02`, `Q04`, `Q10` | `P0-05`, `P0-14` (`P06`, `P08`) | Có nhãn `D10` trong `business-baseline.md` (Nội dung cửa hàng thiết lập) |
| **D11a** | Kiểm tra điều kiện hoàn; nếu hết hạn hoàn thì hiển thị hướng bảo hành hoặc sửa chữa phù hợp. | `Q03`, `Q08`, `T13` | `P0-14`, `P1-04` (`P06`, `P12`) | Có nhãn `D11a` trong `business-baseline.md` |
| **D11b** | Đối chiếu yêu cầu nguyên seal khi đổi ý (nếu sản phẩm vốn có seal); với hàng không có seal ghi nhận tình trạng, dấu hiệu sử dụng và căn cứ khấu hao. | `Q03`, `Q04`, `T06` | `P0-10`, `P0-14` (`P06`, `P08`) | Có nhãn `D11b` trong `business-baseline.md` |
| **D11c** | **Chưa phát hiện lỗi** là trạng thái con tạm thời của yêu cầu báo lỗi; giữ Ticket mở để bổ sung và kiểm lại, không tự đổi lý do hay trừ phí. | `T04`, `T06`, `Q03` | `P0-10` (`P08`) | Có nhãn `D11c` trong `business-baseline.md` |
| **D12a** | Quy tắc chọn mốc xét hạn: ngày giao thành công/xác nhận nhận hàng (Sales) hoặc ngày mua `date_order` (POS); thiếu mốc trả `thiếu dữ liệu`. | `H05`, `Q02`, `Q03` | `P0-05`, `P0-14` (`P06`, `P08`) | Có nhãn `D12a` trong `business-baseline.md` |
| **D12b** | Hạn bàn giao hàng trả sau khi tiếp nhận yêu cầu do cửa hàng thiết lập trong chính sách. | `Q02`, `Q03`, `Q10` | `P1-01`, `P1-04` (`P12`) | Có nhãn `D12b` trong `business-baseline.md` (Nội dung cửa hàng thiết lập) |
| **D12c** | Đối chiếu thời điểm gửi yêu cầu theo quy định lúc mua của từng đơn; không bắt buộc mọi shop tách đơn như GocSetUp. | `Q02`, `Q03`, `H05` | `P0-14`, `P0-16` (`P08`, `P11`) | Có nhãn `D12c` trong `business-baseline.md` |
| **D13** | Xác định nguồn thu & giá thực trả theo từng dòng bán, thuế, chiết khấu; phân biệt tiền `unknown` (chưa rõ), `not_applicable` và `known` (0đ). | `H05`, `Q05` (`Q05.1`, `Q05.2`) | `P0-05` (`P06`) | Gộp trong `data-model.md` mục 2 & 3.2 (Tiền chưa biết khác 0đ) |
| **D14** | Bộ bằng chứng 1–6 ảnh (≤ 5 MiB/ảnh, JPG/PNG/WebP) + tối đa 1 video (≤ 50 MiB, MP4/MOV), tổng ≤ 80 MiB; chốt TTL lúc tạo bộ, xóa mềm khi đóng, tạm dừng xóa khi mở lại/tranh chấp/đối soát. | `T08`, `Q10`, `H04` | `P1-02` (`P12`) | Có nhãn `D14` trong `business-baseline.md`, `architecture.md`, `data-model.md` |
| **D15** | Trả tại quầy hoặc đặt GHN đến lấy: khách xác nhận địa chỉ lấy → tạo vận đơn GHN → lưu mã vận đơn; chống đặt trùng khi mất phản hồi. | `H09`, `T13` | `P1-01` (`P12`) | Có nhãn `D15` trong `business-baseline.md` & `architecture.md` |
| **D16** | Quy định bên chịu từng khoản phí vận chuyển do cửa hàng thiết lập trong chính sách. | `Q02`, `Q04`, `Q05` | `P1-01` (`P06`, `P12`) | Có nhãn `D16` trong `business-baseline.md` |
| **D17** | Lập phiếu nhận trả trên Odoo (agent chỉ lập phiếu chờ kho sau xác nhận của người có quyền); nhân viên kho xác nhận thực nhận, serial, seal, tem bảo hành, phụ kiện. | `H08`, `T06`, `H10` | `P1-01`, Demo chính (`P08`, `P12`) | Có nhãn `D17` trong `business-baseline.md` & `architecture.md` |
| **D18** | Chỉ quyết toán sau khi đã nhận hàng và kiểm kê đầy đủ; không hoàn tiền trước khi kiểm hàng. | `T06`, `T07`, `T09`, `Q05` | `P0-10`, `P0-11` (`P08`, `test_refund_acceptance.py`) | Có nhãn `D18` trong `business-baseline.md` |
| **D19** | Chênh lệch khi kiểm hàng / tranh chấp: lưu riêng mô tả khách và kết quả kiểm định; agent chỉ ra điểm khác biệt kèm nguồn để nhân viên quyết định. | `T06`, `H06`, `H07`, `Q07` | `P0-10`, `P0-13` (`P08`, `P10`) | Có nhãn `D19` trong `business-baseline.md` |
| **D20** | Hỗ trợ sau khi từ chối hoàn do lỗi khách: đề xuất giữ/nhận lại hàng an toàn hoặc bảo hành/sửa chữa có báo giá; phản đối kết luận thì chuyển theo D19. | `Q08`, `T06`, `T13` | `P1-04` (`P12`) | Có nhãn `D20` trong `business-baseline.md` |
| **D21a** | Cấu hình voucher, trả lẻ và trả cả nhóm: giữ ưu đãi nếu đủ ngưỡng; trừ phần ưu đãi mất trên hàng giữ lại; thiếu bù ưu đãi thì yêu cầu trả cả nhóm (không chi lẻ, không đóng bằng 0đ); trả nhiều lần đối chiếu số dư chung. | `Q06`, `Q05`, `H10` | `P0-07`, `P0-08`, `P0-09` (`P07`) | Có nhãn `D21a` trong `business-baseline.md` & `architecture.md` |
| **D21b** | Quyền tách combo và cách xử lý quà tặng đi kèm (đối chiếu dòng quà và căn cứ giá niêm yết) do cửa hàng thiết lập. | `Q02`, `Q04`, `Q05`, `Q06` | `P0-07`, `P0-08` (`P06`, `P07`) | Có nhãn `D21b` trong `business-baseline.md` & `data-model.md` |
| **D22** | Căn cứ và cách cộng dồn các khoản phí/khấu trừ do cửa hàng thiết lập theo chính sách. | `Q02`, `Q03`, `Q04`, `Q05` | `P0-05`, `P0-06` (`P06`) | Có nhãn `D22` trong `business-baseline.md` |
| **D23** | Độ chính xác tiền tệ: VND tính nguyên đến 1 đồng, phân bổ đồng lẻ một lần theo đơn vị gốc (không làm tròn nghìn), giữ tổng khớp qua nhiều lần trả. | `Q05` (`Q05.1`), `Q04` | `P0-06` (`P06`) | Có nhãn `D23` trong `business-baseline.md` |
| **D24** | Khoản bồi thường thêm (`extra_refund`) tách riêng khỏi tiền hoàn hàng; không làm tăng trần hoàn theo giá thực trả; tổng khách nhận = tiền hoàn + bồi thường. | `Q09`, `Q05`, `T09`, `T12` | `P0-14` (`P08`, `P09`) | Có nhãn `D24` trong `business-baseline.md` & `data-model.md` |
| **D25a** | Quy tắc cảnh báo tần suất hoàn tiền của khách (nếu cửa hàng bật). | `Q02`, `Q03`, `Q07` | `P0-14` (`P08`) | Có nhãn `D25a` trong `business-baseline.md` (Nội dung cửa hàng thiết lập) |
| **D25b** | Cách đếm lịch sử hoàn trong khoảng thời gian theo khách đã xác minh (không dùng chung khách vãng lai, không đếm số dòng nhật ký). | `H05`, `Q03`, `Q10` | `P0-14` (`P08`) | Có nhãn `D25b` trong `business-baseline.md` & `data-model.md` |
| **D26** | Thay đổi số tiền hoặc phương thức đã đồng ý: thông báo cũ & mới qua email/SMS, chờ khách xác nhận lại trước khi duyệt/chi; gửi tin thành công ≠ khách đã đồng ý. | `T07`, `H09`, `H04` | `P0-11`, `P1-03` (`P08`, `P12`) | Có nhãn `D26` trong `business-baseline.md`, `architecture.md`, `data-model.md` |
| **D27** | Hồ sơ trình duyệt tổng hợp căn cứ, phép tính, cảnh báo có mức ảnh hưởng (bắt buộc/quan trọng/tham khảo) + màu + nhãn + lý do; mọi khoản hoàn đều cần con người duyệt. | `Q07`, `H07`, `T07`, `T11` | `P0-13`, Demo chính (`P08`, `P10`) | Có nhãn `D27` trong `business-baseline.md`, `integration.md` |
| **D28** | Quyền bổ sung theo vai trò (tiếp nhận, kiểm định, duyệt, xác nhận chi, quản trị, báo cáo) và cấu hình tách người lập/duyệt/chi; không tự bỏ tách người khi thiếu nhân sự. | `H02`, `Q10`, `T07`, `T09` | `P0-01`, `P1-04` (`P02`, `P05`, `P12`) | Có nhãn `D28` trong `business-baseline.md` & `architecture.md` |
| **D29** | Phương thức chi được phép, điều kiện quỹ và hạn mức chi theo cấu hình cửa hàng. | `Q09`, `Q02`, `T09` | `P0-11`, `P0-14` (`P08`, `P09`) | Có nhãn `D29` trong `business-baseline.md` |
| **D30** | Kiểm soát trần hoàn: không hoàn vượt giá thực trả từng dòng sau điều chỉnh ưu đãi và không vượt tổng tiền thực thu của đơn qua nhiều lần trả. | `Q05` (`Q05.2`), `T09`, `H10` | `P0-05`, `P0-07`, `P0-12` (`P06`, `P09`) | Gộp trong `business-baseline.md` (Chính sách và giới hạn hoàn tiền) |
| **D31** | Chống trùng từ lúc tạo Ticket hoàn: nháp chưa xác minh không giữ SL; khóa dòng bán khi chuyển sang yêu cầu hoàn (`verified → waiting_return`) để giữ SL & chặn trùng serial; khi từ chối hoặc hủy, tiếp tục giữ nếu kho chưa trả hàng, còn nghĩa vụ hoặc đang chi/đối soát. Chỉ giải phóng một lần khi đủ điều kiện và chưa chi. Đã chi thì không cộng lại. | `T05`, `H10`, `H04`, `T04` | `P0-01`, `P0-03`, `P0-04` (`P05`) | Có nhãn `D31` trong `business-baseline.md`, `architecture.md`, `data-model.md` |
| **D32** | Chi tiền mô phỏng & đối soát: tách duyệt khỏi xác nhận chi; tạo mã yêu cầu ổn định chống chi trùng; chỉ ghi đã chi khi thành công; mất phản hồi thì đặt `refund.payout.state = reconciling`, không tự chi lại. | `T09`, `T10`, `H10` | `P0-12`, Demo chính (`P09`) | Có nhãn `D32` trong `business-baseline.md` & `architecture.md` |
| **D33** | Đóng Ticket: chỉ đóng khi hoàn tất nghĩa vụ hàng & tiền hoặc bàn giao có xác nhận; còn giữ hàng chờ trả khách thì giữ mở; COD chưa thu không tạo giao dịch 0đ để đóng. | `Q09`, `T04`, `T13` | `P0-05`, `P1-04` (`P06`, `P12`) | Có nhãn `D33` trong `business-baseline.md` |
| **D34** | Khiếu nại: trước khi chi thì xem xét lại phương án (tính lại, xác nhận lại theo D26); sau khi chi thì giữ nguyên giao dịch đã hoàn và tạo yêu cầu điều chỉnh liên kết Ticket gốc. | `Q09`, `T04`, `H04` | `P0-14` (`P08`) | Có nhãn `D34` trong `business-baseline.md` |
| **D35** | Dashboard trong module Refund: thống kê Ticket theo trạng thái, thời gian xử lý, tỷ lệ trả theo SP & lý do, tiền hoàn, bồi thường, chờ chi, cần đối soát; truy ngược bản ghi nguồn theo quyền. | `T12`, `H06` (`doc_bao_cao`) | `P0-14`, Demo chính (`P08`, `P11`) | Có nhãn `D35` trong `business-baseline.md` & `architecture.md` |
| **D36** | Quyền của agent: tra cứu, phân tích, đề xuất, điền biểu mẫu theo quyền phiên; chỉ tạo nháp (`tao_nhap_ho_so`) và lập phiếu trả (`lap_phieu_nhan_tra`) sau xác nhận của người có quyền; không kiểm kê, không duyệt, không chi. | `H06`, `H07`, `H08`, `T11` | `P0-13`, `P1-01`, Demo chính (`P10`, `P12`) | Có nhãn `D36` trong `business-baseline.md` (bổ sung ngoài mốc D35 để đủ 100%) |

---

## 3. Sơ đồ trạng thái Ticket (dùng cho T04 · Vòng đời Ticket)

Bộ trạng thái dưới đây theo mô tả **T04 (`ITCP-150`)** và **Vòng đời Ticket** trong [business-baseline.md](business-baseline.md), gồm **12 trạng thái chính** trên `refund.case`: `draft`, `verified`, `waiting_return`, `received`, `inspected`, `waiting_confirm`, `waiting_approval`, `approved`, `paid`, `closed`, `cancelled`, `reopened`. Trạng thái chờ đối soát (`D32`) đặt trên chứng từ chi `refund.payout.state`, còn trạng thái con chưa phát hiện lỗi (`D11c`) đặt trên kết quả kiểm hàng của dòng Ticket (`refund.case.line`).

```mermaid
stateDiagram-v2
    [*] --> draft : Tạo nháp tiếp nhận (D05, chưa giữ SL)

    draft --> verified : Xác minh quyền đơn gốc (D05, chưa giữ SL)
    draft --> cancelled : Hủy nháp (bắt buộc lý do)

    verified --> waiting_return : Chọn hướng hoàn tiền -> khóa dòng giữ SL/serial (D15, D17, D31)
    verified --> closed : Hướng tư vấn / đổi / bảo hành bàn giao có xác nhận (D07, D33)
    verified --> cancelled : Khách/NV hủy trước khi giữ SL (bắt buộc lý do)

    waiting_return --> received : Kho xác nhận đã nhận hàng, hoặc Quản lý xác nhận đúng chiếc (D17, CS-3.4)
    waiting_return --> verified : Hủy vận đơn GHN trước khi lấy hàng (D15, D31)
    waiting_return --> cancelled : Hủy khi chưa nhận hàng, hoặc Quản lý từ chối sê-ri và đã trả hàng (bắt buộc lý do, giải phóng SL)

    received --> inspected : Kho ghi kết quả kiểm hàng (D18)

    inspected --> received : Kiểm lại hàng (bắt buộc lý do)
    inspected --> waiting_return : Thêm món còn thiếu của nhóm ưu đãi (bắt buộc ghi món thêm, D21a)
    waiting_return --> inspected : Khách không mang món bổ sung (bắt buộc lý do, D21a)
    inspected --> waiting_confirm : Đủ căn cứ tính tiền, tạo refund.assessment (D18, Q05, Q07; chặn nếu D11c)
    inspected --> closed : Từ chối / đơn COD chưa thu đã xử lý xong hàng & hết nghĩa vụ (D13, D20, D33)
    inspected --> cancelled : Hủy hợp lệ khi không còn giữ hàng của khách (bắt buộc lý do, giải phóng SL)

    waiting_confirm --> waiting_approval : Khách xác nhận phương án (D26, P1-03)
    waiting_confirm --> waiting_confirm : Lập được phương án mới sau khi sửa -> gửi xác nhận lại (D26)
    waiting_confirm --> inspected : Bỏ phương án cũ, chưa lập được phương án mới (bắt buộc lý do, D26)
    waiting_confirm --> closed : Hủy hướng hoàn / bàn giao hướng khác, hết nghĩa vụ hàng (D33)
    waiting_confirm --> cancelled : Hủy trước khi chi, hết nghĩa vụ hàng (bắt buộc lý do, giải phóng SL)

    waiting_approval --> approved : Người có quyền duyệt đồng ý (D27, D28)
    waiting_approval --> waiting_confirm : Lập được phương án mới sau khi sửa -> xin xác nhận lại (D26)
    waiting_approval --> inspected : Bỏ phương án cũ, chưa lập được phương án mới (bắt buộc lý do, D26)
    waiting_approval --> closed : Người duyệt từ chối và đã hết nghĩa vụ hàng (D20, D33)
    waiting_approval --> cancelled : Hủy trước khi chi, hết nghĩa vụ hàng (bắt buộc lý do, giải phóng SL)

    approved --> waiting_confirm : Lập được phương án mới sau khi sửa -> xin xác nhận và duyệt lại (D26, P0-11)
    approved --> inspected : Bỏ phương án cũ, chưa lập được phương án mới (bắt buộc lý do, D26)
    approved --> paid : Chứng từ chi refund.payout thành công (D28, D32)
    approved --> cancelled : Chỉ Quản lý kết thúc hủy khi xác minh chưa chi, đã xong hàng, vận chuyển, phí và đối soát (bắt buộc lý do, giải phóng SL)

    paid --> closed : Hoàn tất nghĩa vụ hàng và tiền (D33)
    closed --> reopened : Khiếu nại hoặc cần đối soát lại (D14 dừng xóa media, D34)
    reopened --> waiting_confirm : Khiếu nại TRƯỚC khi chi -> tính lại, xác nhận và duyệt lại (D26, D34)
    reopened --> closed : Khiếu nại SAU khi chi (đã xong yêu cầu điều chỉnh liên kết) hoặc hết nghĩa vụ hàng & tiền (D33, D34)
```

> **Quy ước thiết kế cho T04 (`refund.case`) và `refund.payout`:**
> - **12 trạng thái của `refund.case.state`:** `draft`, `verified`, `waiting_return`, `received`, `inspected`, `waiting_confirm`, `waiting_approval`, `approved`, `paid`, `closed`, `cancelled`, `reopened`.
> - **Trạng thái chờ đối soát (`D32`) đặt trên `refund.payout.state`:** gồm 4 giá trị `processing` (đang xử lý), `reconciling` (chờ đối soát), `succeeded` (thành công), `failed` (thất bại). Trên `refund.case` dùng **trường tính toán** (ví dụ `has_open_payout` / `is_reconciling`) đọc từ `refund.payout` đang mở để hiển thị, lọc và **chặn sửa, hủy, đóng, tính lại hoặc chi lại** khi đang có chứng từ `processing` hoặc `reconciling`.
>   - **Phân biệt Mã chứng từ (`refund.payout`) — Mã yêu cầu (idempotency) — Mã giao dịch (`TXN`):** Một đề xuất đã duyệt chỉ sinh **tối đa 1 chứng từ chi** (`refund.payout`, vd `PAY-001`). Trên cùng chứng từ đó có thể có nhiều lần thực hiện giao dịch (`TXN-001`, `TXN-002`...) nhưng tối đa 1 giao dịch thành công, và lưu đủ lịch sử từng lần thực hiện.
>   - Gửi lại cùng yêu cầu chi do mất phản hồi phải dùng **mã yêu cầu cũ** để kiểm tra kết quả (không tạo giao dịch mới). Khi chưa rõ kết quả giao dịch trước, chặn thực hiện lần chi mới.
>   - Chứng từ chuyển `reconciling → succeeded` thì Ticket chuyển `approved → paid` (hoặc hoàn tất khoản điều chỉnh sau khiếu nại).
>   - Chứng từ chuyển `reconciling → failed` thì Ticket **vẫn giữ ở `approved`** với `approved_assessment_id` cũ. Chỉ sau khi đã xác nhận giao dịch trước thất bại hẳn (`failed`) mới cho phép thực hiện giao dịch mới (`TXN-002`) trên **chính chứng từ `refund.payout` cũ**.
> - **Khi người duyệt từ chối (`action_reject` ở `waiting_approval`):** Bắt buộc ghi lý do từ chối. Chỉ đóng hồ sơ từ chối khi đã trả hàng (hoặc chưa nhận hàng), hết nghĩa vụ và xác minh chưa chi. Nếu cửa hàng **vẫn đang giữ hàng** (`P1-04`, `D33`) thì Ticket **giữ mở** ở `inspected` (hoặc `waiting_approval` với cờ từ chối) cho tới khi hoàn tất bàn giao/trả hàng rồi mới cho `action_close()`.
> - **D11c (Chưa phát hiện lỗi):** Không tạo trạng thái chính mới và không thêm trường `inspection_substate` trên `refund.case`; thống nhất dùng trường `inspection_state` hiện có trên **`refund.case.line`** với giá trị **`fault_not_reproduced`**. Ticket giữ trạng thái `inspected`, hiển thị *"Chưa phát hiện lỗi – Chờ bổ sung bằng chứng hoặc kiểm tra lại"*, không trừ phí; khi khách bổ sung bằng chứng, nhân viên kiểm tra lại, lưu lịch sử từng lần kiểm và chuyển tiếp khi đủ căn cứ.
> - **D34 (Khiếu nại):** tách hai nhánh:
>   - **Trước khi chi** (chưa có `refund.payout` `succeeded`): tính lại phương án trên Ticket gốc (`reopened → waiting_confirm`), gửi khách xác nhận lại (`D26`) và duyệt lại.
>   - **Sau khi đã chi** (đã `paid` `400.000đ`): **giữ nguyên giao dịch `400.000đ` đã hoàn**, mà **tạo một yêu cầu điều chỉnh riêng cho phần chênh lệch `50.000đ` liên kết về Ticket gốc**.

### Bảng điều kiện chuyển trạng thái và tác động (cho các hàm `action_*` của T04)

| Chuyển trạng thái | Hàm đề xuất | Ai được thực hiện | Điều kiện bắt buộc (Guard) | Tác động dữ liệu & `refund.event` |
| --- | --- | --- | --- | --- |
| `[*] → draft` | `create()` | Khách / NV tiếp nhận / `tao_nhap_ho_so` | Không buộc liên kết khách nếu chưa xác minh (`D05`). | Chưa giữ số lượng (`D31`), `version = 1`, ghi `refund.event`. |
| `draft → verified` | `action_verify()` | NV tiếp nhận (hoặc phiên khách đã xác minh) | Đã đối chiếu đúng đơn gốc (`sale_line_id` hoặc `pos_line_id`) và công ty khớp (`D05`). **Chưa giữ số lượng** ở bước này. | Tăng `version`, ghi `verification_*` và `refund.event`. |
| `verified → waiting_return` | `action_request_return()` | NV tiếp nhận / kho / portal khách đã xác minh (`T03`) | Chọn hướng hoàn tiền (`Q08`), đã xác định cách trả (quầy hoặc GHN `D15`). Trong cùng giao dịch DB ngay lúc tiếp nhận thành công yêu cầu hoàn đã xác minh, kiểm tra SL khả dụng & serial chưa bị giữ (`D31`), tránh khoảng hở để Ticket khác chọn trùng. *(Khách đã đăng nhập trên portal gửi thẳng yêu cầu hoàn ở `T03` cũng chuyển nối vào bước giữ SL này trong cùng giao dịch).* | **Khóa dòng bán và giữ SL/serial (`D31`)**, tăng `version`, có thể liên kết mã GHN (`D15`) hoặc phiếu nhận trả (`D17`), ghi `refund.event`. |
| `waiting_return → received` | `action_receive()` | Nhân viên kho / kiểm định (`D28`); Quản lý khi tem không đọc được | Mọi dòng của Ticket đã ghi `received_qty`, serial thực nhận khớp serial đã giữ (`D17`). Nếu tem không đọc được thì cần Quản lý xác nhận đúng chiếc và ghi căn cứ (`CS-3.4`); serial khác không được nhập vào lô đã giữ. | Tăng `version`, liên kết phiếu nhập trả (đơn Sales), ghi `refund.event`. |
| `waiting_return` (chờ xác minh sê-ri) | Nút **Chuyển Quản lý xác minh** trên bước nhận hàng | Nhân viên kho / kiểm định (`D28`) | Đủ số lượng, thiếu ít nhất một sê-ri đã giữ, có ảnh và ghi chú (`CS-3.4`). Nhập mã lạ mà không chọn chuyển Quản lý thì chỉ báo lỗi, không lưu. | Giữ nguyên trạng thái, ghi `serial_status` = `unreadable` hoặc `mismatched`, cửa hàng tạm giữ hàng và chưa nhập kho. Khóa nhận hàng và hủy cho tới khi Quản lý quyết định, chưa lập đề xuất tiền. |
| `received → inspected` | `action_mark_inspected()` | Nhân viên kho / kiểm định (`D28`) | Mọi dòng của Ticket đã ghi `eligible_qty`, `condition_code`, `inspection_state`, kết quả seal/phụ kiện (`D17`). | Tăng `version`; nếu chưa tái hiện lỗi đặt `refund.case.line.inspection_state = 'fault_not_reproduced'` (`D11c`), giữ ở `inspected` không trừ phí; khi khách bổ sung bằng chứng cho phép kiểm lại và lưu lịch sử từng lần kiểm vào `refund.event`. |
| `inspected → received` | `action_recheck()` | NV tiếp nhận / kiểm định; khách yêu cầu kiểm lại trên portal | **Bắt buộc nhập lý do**; chặn nếu có `refund.payout` đang `processing`/`reconciling`. | Bỏ kết quả kiểm và đề xuất hiện hành, tăng `version`, ghi `refund.event`. |
| `inspected → waiting_return` | Nút **Thêm món còn thiếu** | NV tiếp nhận | Bản tính báo phải trả cả nhóm; món cùng đơn, chưa thuộc Ticket khác. | Thêm dòng, lập phiếu nhập trả bổ sung để Kho nhận và kiểm (`D21a`). |
| `waiting_return → inspected` | Nút **Khách không trả đủ** | NV tiếp nhận | **Bắt buộc nhập lý do**; chỉ khi món bổ sung chưa nhận. | Hủy phiếu nhập bổ sung, bỏ dòng chưa nhận, ghi kết luận từ chối để trả hàng và đóng. |
| `waiting_confirm / waiting_approval / approved → inspected` | `action_reopen_inspection()` | NV tiếp nhận / kiểm định; khách trên portal (từ `waiting_confirm`) | Phương án cũ không còn dùng được (sửa dữ liệu, khách yêu cầu xem lại hoặc từ chối) **và chưa có phương án mới**. **Bắt buộc nhập lý do**; chặn nếu có `refund.payout` đang `processing`/`reconciling`. | Vô hiệu hóa xác nhận khách và `approved_assessment_id` cũ, tăng `version`, ghi `refund.event`. |
| `waiting_return → verified` | `action_shipping_cancel()` | NV tiếp nhận | GHN xác nhận hủy vận đơn trước khi lấy hàng (`D15`). | Giải phóng SL/serial đang giữ (`D31`), ghi `refund.event`. |
| `inspected → waiting_confirm` | `action_propose()` | NV tiếp nhận / hệ thống gọi `Q05` + `Q07` | Đã kiểm kê xong (`D18`), `inspection_state != 'fault_not_reproduced'` (`D11c`), `amount_status == 'known'` (không thiếu căn cứ thu/giá/chính sách), không vi phạm trả cả nhóm `D21a`. | Tạo bản ghi `refund.assessment` mới gắn `case_version` hiện tại, cập nhật `current_assessment_id`, ghi `refund.event`. |
| `waiting_confirm → waiting_approval` | `action_customer_confirm()` | Khách hàng (portal) / NV ghi nhận xác nhận có bằng chứng | Có bằng chứng khách đồng ý đúng `current_assessment_id`, `version` và phương thức hoàn (`D26`); không tính việc gửi email/SMS thành công là đồng ý (`P1-03`). | Ghi sự kiện xác nhận của khách (`D26`) gắn đúng `version`, ghi `refund.event`. |
| `waiting_approval → approved` | `action_approve()` | Người duyệt (`D28`, tách người lập nếu bật) | Khóa và đọc lại hồ sơ. Chặn khi `requested` (K05). Với `withdrawn_hold` (K11) chỉ duyệt bản mới hơn bản lúc xin hủy, vẫn giữ chặn chi. Đã có xác nhận của khách cho đúng `current_assessment_id` và `version` (`D26`); phiên bản chưa đổi; đủ bằng chứng bắt buộc (`D27`). | Ghi `approved_assessment_id`, người duyệt, thời điểm, `refund.event`. |
| `waiting_approval → closed` (hoặc giữ mở nếu còn giữ hàng) | `action_reject()` | Người duyệt (`D28`) | **Bắt buộc nhập lý do từ chối** (`D27`). Kiểm tra nghĩa vụ hàng (`D33`, `P1-04`): nếu shop còn giữ hàng chưa bàn giao/trả lại khách thì **chặn đóng** và giữ Ticket mở chờ bàn giao. | Ghi quyết định từ chối + lý do vào `refund.event`; giữ mở và giữ nguyên số lượng, sê-ri khi chưa trả hàng hoặc còn nghĩa vụ. Khi đã bàn giao hoặc chưa nhận hàng, hết nghĩa vụ và xác minh chưa chi, đóng theo cùng quy tắc D31 của `action_close()`. |
| `waiting_approval / approved → waiting_confirm` | `action_reassess()` | NV / tự động khi dữ liệu thay đổi | Sửa số lượng, kết quả kiểm, phương thức hoàn hoặc phát sinh thay đổi ở Ticket cùng nhóm ưu đãi (`D21a`, `D26`, `P0-09`, `P0-11`), chưa lập được phương án mới thì về `inspected`. Bị chặn nếu có `refund.payout` đang `processing`/`reconciling`. | Tăng `version`, vô hiệu hóa xác nhận khách & `approved_assessment_id` cũ, tính lại, gửi thông báo cũ/mới chờ khách xác nhận lại (`D26`), ghi `refund.event`. |
| `approved → paid` (hoặc `refund.payout`: `processing` / `reconciling`) | `action_confirm_payout()` | Người xác nhận chi (`D28`, tách người duyệt nếu bật `Q10`) | Đọc lại trong giao dịch có khóa (`H10`): không có chặn chi hay yêu cầu hủy đang chờ, `version` khớp `approved_assessment_id`, số dư thực thu còn đủ (`D30`), chưa có `refund.payout` đang `processing`/`reconciling`/`succeeded` (`D32`), mã yêu cầu idempotency khớp nội dung. Gửi lại do mất phản hồi dùng **mã yêu cầu cũ** để kiểm tra kết quả (không tạo giao dịch mới). Chỉ tạo **mã giao dịch mới (`TXN`) trên cùng `refund.payout` cũ** sau khi giao dịch trước đã xác nhận `failed`. | Tạo chứng từ `refund.payout` (nếu chưa có) + dòng/phân bổ và ghi nhận giao dịch chi mới (`TXN`). Thành công (`succeeded`) → Ticket `paid`; mất phản hồi (`reconciling`) → Ticket giữ `approved` nhưng bị khóa sửa/hủy/chi lại qua trạng thái chứng từ; ghi `refund.event`. |
| `refund.payout: reconciling → succeeded` (Ticket `approved → paid`) | `action_reconcile_success()` | Người xác nhận chi / Quản lý (nút trên form Ticket/Payout) | Chứng từ `refund.payout` đang ở `reconciling` và đối soát xác nhận phía cổng/ngân hàng đã chuyển tiền thành công (`D32`). Không sửa số tiền hay tạo chứng từ mới. | Cập nhật `refund.payout.state = 'succeeded'`, chuyển Ticket `approved → paid` (hoặc hoàn tất khoản điều chỉnh sau khiếu nại), không ghi lùi khi có lỗi đến muộn (`P0-12`), ghi `refund.event`. |
| `refund.payout: reconciling → failed` (Ticket giữ `approved`) | `action_reconcile_failed()` | Người xác nhận chi / Quản lý (nút trên form Ticket/Payout) | Chứng từ `refund.payout` đang ở `reconciling` và đối soát xác nhận giao dịch cũ thất bại rõ ràng, chưa chuyển tiền (`D32`). | Cập nhật `refund.payout.state = 'failed'`; **Ticket giữ nguyên trạng thái `approved`** với `approved_assessment_id` cũ và chỉ được thử lại khi không còn yêu cầu hủy hoặc chặn chi, mọi điều kiện chi vẫn hợp lệ, ghi `refund.event`. |
| `paid / verified / inspected / waiting_confirm / waiting_approval → closed` | `action_close()` | NV / người có quyền | Đủ điều kiện `D33`: đã xong nghĩa vụ hàng & tiền, hoặc có xác nhận bàn giao (tư vấn/đổi/bảo hành/từ chối và đã trả lại hàng). Chặn đóng nếu shop còn giữ hàng chưa trả khách hoặc có `refund.payout` đang `processing`/`reconciling`. | D31 · Khóa dòng bán, chỉ giải phóng số lượng và sê-ri còn giữ đúng một lần nếu chưa chi, đã xong hàng, vận chuyển, phí và đối soát. Đã chi thành công thì ghi nhận đã hoàn, không cộng lại khi đóng hoặc mở lại. Đặt `closed_at`, tính `delete_after` cho bộ media (`D14` xóa mềm), ghi `refund.event`. |
| Trước chi hoặc chưa rõ kết quả | `action_request_cancel()` | Chủ đơn đã xác minh | Lý do bắt buộc. Đọc lại hồ sơ dưới khóa. | Ghi `requested` ngay, chặn duyệt và chi mới. Chưa kết thúc hủy hoặc giải phóng hàng. Nếu đang chi thì tra giao dịch cũ. |
| Trước chi → `cancelled` | `action_cancel()` | Trước duyệt do chủ đơn đã xác minh hoặc nhân viên có quyền. Sau duyệt chỉ quản lý | Không hủy trực tiếp khi đang `received`, phải qua kiểm hàng. Ticket đang chờ xác minh sê-ri tính là còn giữ hàng; Quản lý từ chối nhận và xác nhận đã trả lại hàng thì hủy theo `CS-3.4`. Đang `requested`, có lý do, hết nghĩa vụ hàng, vận chuyển và phí, hết tranh chấp. Không có giao dịch đang chạy, chưa rõ hoặc thành công. | Lưu kết quả, người xác nhận và thời điểm. Thu hồi chỉ thị chi và giải phóng phần chưa hoàn đúng một lần. |
| Rút hoặc bác yêu cầu → `waiting_confirm` | `action_reassess_cancel()` | Chủ đơn rút hoặc quản lý bác có lý do | Chưa chi, không còn đối soát và kho vẫn giữ đúng hàng. | Ghi `withdrawn_hold`, vô hiệu bản cũ, tăng phiên bản, xin xác nhận và duyệt lại. |
| `approved` → tiếp tục chờ kế toán | `action_release_hold()` | Chỉ quản lý | Đang `withdrawn_hold`, đủ điều kiện C6, khách xác nhận và người có quyền đã duyệt đúng bản mới. | Gỡ giữ về `none` và ghi lịch sử. Kế toán vẫn phải kiểm tra lại trước khi chi. |
| `closed → reopened` | `action_reopen()` | NV có quyền / Quản lý | Có lý do mở lại (khiếu nại `D34` hoặc đối soát). | Khôi phục hiển thị media và tạm dừng lịch xóa (`D14`). Nếu **đã chi trước đó** (`paid`), giữ nguyên chứng từ cũ đã hoàn và tạo **yêu cầu điều chỉnh riêng cho phần chênh lệch** liên kết về Ticket gốc (`D34`); ghi `refund.event`. |
| `reopened → waiting_confirm` | `action_reassess_reopened()` | NV có quyền / Quản lý | Chỉ áp dụng cho khiếu nại **trước khi chi** (chưa có `refund.payout` `succeeded` trên Ticket gốc). Chặn nếu Ticket gốc đã chi tiền để tránh hoàn thừa. | Tăng `version`, tính lại phương án mới (vd `400.000đ → 450.000đ`), gửi khách xác nhận lại (`D26`) và duyệt lại, ghi `refund.event`. |
| `reopened → closed` | `action_close_reopened()` | NV có quyền / Quản lý | Đã hoàn tất toàn bộ nghĩa vụ phát sinh về hàng và tiền sau khiếu nại (`D33`): đã xử lý xong yêu cầu điều chỉnh chênh lệch liên kết (nếu khiếu nại sau chi) hoặc hoàn tất bàn giao có xác nhận. | Cập nhật `closed_at` theo lần đóng mới nhất, tính lại `delete_after` bằng TTL gốc của bộ media (`D14`), ghi `refund.event`. |

---

### Quy ước demo cho T04, T09, T10 và H10 khi khách xin hủy

Áp dụng [bảng quyết định hủy](refund-policies.md#huy) trước khi duyệt, bắt đầu chi, thử lại và kết thúc hồ sơ. Đề nghị đã chuyển kế toán vẫn có thể ở bước `approved` và chưa có giao dịch. Lưu yêu cầu hủy riêng cùng người gửi, thời điểm, lý do, kết quả và người giải quyết. Không tạo thêm trạng thái Ticket. Trong [hợp đồng H01](../contracts.md), `pending` của kết quả chi tương ứng giai đoạn đang xử lý, không dùng để chỉ việc kế toán mới nhận đề nghị.

**K07 · Thứ tự khóa chung.** Cả xin hủy, duyệt, kết thúc hủy, gỡ giữ, chi và đối soát đều khóa dòng `refund.case` trước khi đọc hoặc ghi yêu cầu hủy, sau đó đến `refund.payout` rồi lần giao dịch `TXN` nếu có. Khi có nhiều hồ sơ thì khóa theo ID tăng dần trong mỗi nhóm. Đọc lại dữ liệu sau khi khóa. Không lấy khóa chứng từ trước hồ sơ. Khi chưa có chứng từ, khóa hồ sơ vẫn bảo vệ lần tạo đầu. Xem [dữ liệu H04](data-model.md#h04-cancel).

Kiểm tra yêu cầu hủy và ghi bắt đầu chi trong cùng giao dịch có khóa. Nếu đang chờ giải quyết hủy, chặn cả lần chi đầu và thử lại sau `failed`. Khi đã bắt đầu chi, chỉ ghi nhận đề nghị để theo dõi, không sửa giao dịch đang xử lý. Chờ đối soát rồi áp dụng D33 hoặc D34. Không giải phóng số lượng khi chưa bàn giao xong. Kiểm tra [K01–K14](../policy-scenarios.md).

## 4. Các ngoại lệ chính và nơi xử lý

| Tình huống ngoại lệ | Quy tắc | Cách hệ thống xử lý | Việc phụ trách |
| --- | --- | --- | --- |
| Tra cứu chưa đăng nhập hoặc chưa xác minh | `D05`, `D31` | Che dữ liệu cá nhân, cho phép ghi nhận nhu cầu ở `draft` nhưng **không giữ số lượng** và chặn xem chi tiết đơn người khác. | `T02`, `T05`, `H06` |
| Hai yêu cầu đồng thời cho chiếc cuối / trùng serial | `D31` | Khóa dòng bán trong cùng giao dịch DB; chỉ 1 yêu cầu giữ được SL/serial, yêu cầu còn lại bị chặn báo lỗi rõ ràng. | `T05`, `H10` |
| Sê-ri trên hàng trả không đọc được hoặc khác số đã giữ | `D17`, `D31`, `D33`, `CS-3.4` | Ticket giữ ở `waiting_return`, hàng tạm giữ ngoài tồn kho, không hiển thị số tiền. **Tem không đọc được:** Quản lý xác nhận đúng chiếc (ghi căn cứ) thì nhập đúng lô đã giữ và sang `received`, hoặc không chấp nhận. **Sê-ri khác:** chỉ được từ chối. Từ chối thì trả lại hàng, hủy Ticket, giải phóng sê-ri; khách mang đúng chiếc tới thì lập Ticket mới. Sau khi đúng chiếc, cấp duyệt tiền vẫn theo số tiền và tần suất. | `T04`, `T06`, `H08` |
| Báo lỗi nhưng kho chưa tái hiện được | `D11c`, `D19` | Ghi nhận `refund.case.line.inspection_state = 'fault_not_reproduced'` khi Ticket giữ ở `inspected`, giữ Ticket mở để bổ sung/kiểm tra lại (lưu lịch sử từng lần kiểm) và chặn chuyển sang `waiting_confirm`; không tự đổi lý do hay trừ phí. | `T04`, `T06`, `Q03` |
| Thiếu mốc giao, thiếu chính sách lúc mua, chưa rõ tiền thực thu | `D12a`, `D13`, `D27` | Trả `thiếu dữ liệu` / `amount_status = 'unknown'`, liệt kê đúng dữ kiện thiếu và chuyển nhân viên; **tuyệt đối không hiển thị 0đ**. | `H05`, `Q02`, `Q03`, `Q05` |
| Đơn COD đã xác minh chưa thu tiền | `D13`, `D33` | `amount_status = 'known'` với giá trị `0đ`, nhưng chặn tạo `refund.payout` 0đ; chỉ xử lý hoàn tất nghĩa vụ hàng rồi đóng. | `H05`, `Q05`, `T09`, `Q09` |
| Trả lẻ làm mất voucher hoặc tiền hoàn không đủ bù ưu đãi | `D21a` | Nếu thiếu bù ưu đãi thì chặn chi lẻ, không đóng bằng 0đ, yêu cầu trả cả nhóm hưởng ưu đãi và hiển thị các món còn thiếu. | `Q06`, `H10` |
| Khách đổi ý mở seal hoặc lỗi do khách bị từ chối hoàn | `D11b`, `D20`, `D33` | Giải thích căn cứ, đề xuất nhận lại hàng an toàn hoặc sửa chữa/bảo hành có báo giá; giữ Ticket mở nếu shop còn giữ hàng. | `Q03`, `Q08`, `T13`, `Q09` |
| Thay đổi số lượng, kiểm hàng hoặc phương thức sau khi khách đồng ý / sau duyệt | `D26` | Tăng `version`, vô hiệu hóa đề xuất cũ, tính lại, gửi thông báo cũ & mới qua email/SMS và chờ khách xác nhận lại rồi mới duyệt lại. | `H04`, `T07`, `H09` |
| Mất phản hồi khi tạo GHN, lập phiếu kho hoặc chi tiền | `D15`, `D17`, `D32` | Tra cứu kết quả cũ theo mã yêu cầu (idempotency); với chi tiền đặt `refund.payout.state = 'reconciling'` (Ticket giữ `approved`, khóa sửa/hủy/chi lại qua trường tính từ chứng từ), không tự gửi lần hai. | `H08`, `H09`, `H10`, `T10` |
| AI timeout, sai cấu trúc hoặc bị ép duyệt/chi/vượt quyền | `D36`, `P0-13` | Dừng lượt agent, không ghi trái phép; hiển thị dữ liệu Odoo đã kiểm chứng để nhân viên thao tác tiếp trên biểu mẫu. | `H07`, `H08`, `T11` |
| Khiếu nại trước và sau khi đã chi tiền | `D34`, `D14`, `D26` | **Trước khi chi:** tính lại phương án trên Ticket gốc, xin xác nhận lại (`D26`) và duyệt lại. **Sau khi đã chi:** giữ nguyên giao dịch đã hoàn, mở lại/tạo **yêu cầu điều chỉnh riêng phần chênh lệch** liên kết Ticket gốc, tạm dừng xóa media và chỉ đóng lại khi xong toàn bộ nghĩa vụ phát sinh. | `Q09`, `H04`, `T04` |

---

## 5. Điểm chốt và bàn giao giữa các task liên quan

1. **Tân (`T04 · ITCP-150`, `T09`, `T10`):** Đã thống nhất đủ 5 điểm triển khai: (1) `refund.case.state` có `waiting_approval`, (2) giữ SL ngay khi tiếp nhận yêu cầu hoàn đã xác minh (`verified → waiting_return`), (3) tối đa 1 `refund.payout` cho mỗi đề xuất đã duyệt và tách riêng mã giao dịch chi khi thử lại sau `failed`, (4) `reconciling` đặt trên `refund.payout.state`, (5) `D11c` dùng `refund.case.line.inspection_state = 'fault_not_reproduced'`.
2. **Hậu (`H01`, `H04`, `H10`):** Đồng bộ vào `docs/design/data-model.md` phần phân biệt **mã chứng từ (`refund.payout`) — mã yêu cầu — mã giao dịch**, và rà nhanh 10 mã gộp văn xuôi (`D01–D04`, `D06–D09`, `D13`, `D30`) nếu cần bổ sung ghi chú.
