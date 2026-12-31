# 03 · Kiến trúc Impossible

[Tổng quan sản phẩm](../overview.md) · [Phạm vi](design-direction.md) · [Nghiệp vụ](business-baseline.md) · [Dữ liệu](data-model.md) · [Công cụ](../integration.md)

Addon nghiệp vụ Python `refund_agent` dùng giao diện, phân quyền, lớp truy cập dữ liệu (ORM) và cơ sở dữ liệu của Odoo 19 Community. Nghiệp vụ vẫn chạy bằng biểu mẫu khi mô hình AI gián đoạn.

## Hai addon

| Đường dẫn dự kiến | Trách nhiệm | Phụ thuộc |
| --- | --- | --- |
| `odoo_addons/gocsetup_demo/` | Nhận diện GocSetUp, dữ liệu giả lập, lịch sử và chi tiết đơn trên portal | Các module Odoo cần cho cửa hàng, cài được trước Impossible |
| `odoo_addons/refund_agent/` | Thêm nút hỗ trợ vào chi tiết đơn, form, theo dõi và xác nhận trên portal. Cung cấp toàn bộ nghiệp vụ, công cụ và dashboard nội bộ | Các module chuẩn Odoo cần thiết, không phụ thuộc `gocsetup_demo` |

Cả hai dùng chung hệ thống Odoo của merchant. Addon nghiệp vụ mở rộng giao diện portal chuẩn, không tham chiếu mẫu giao diện, mã dữ liệu hoặc tài khoản riêng của GocSetUp. Phần giao diện tùy chỉnh của shop cần giữ điểm mở rộng đó. Backend dùng chung quyền và dịch vụ Odoo cho cả giao diện mặc định lẫn tùy chỉnh. API công khai cho app ngoài Odoo nằm sau MVP.

## Thành phần và ranh giới

```mermaid
flowchart TD
    C[Khách hàng] --> P[Portal theo quyền khách]
    P --> S[Dịch vụ nghiệp vụ Odoo]
    N[Nhân viên] --> UI[Tra cứu, Ticket, dashboard]
    UI --> S
    UI --> A[Agent nội bộ]
    A <--> L[OpenAI hoặc Claude]
    A --> T[Công cụ theo quyền]
    T --> S
    S --> R[Python kiểm tra điều kiện và tính tiền]
    S --> O[ORM Odoo]
    O --> D[Sales, POS, kho, thanh toán và bản ghi refund]
    S --> I[GHN và một kênh thông báo]
```

- Odoo giữ dữ liệu và kiểm quyền. Python kiểm tra số lượng, phiên bản, chính sách và tiền. Agent chỉ nhận dữ liệu cần thiết đã lọc theo quyền, giải thích kết quả và gọi [công cụ được phép](../integration.md).
- Giao diện và công cụ dùng chung dịch vụ. Agent không có quyền ghi tùy ý, không truy cập trực tiếp cơ sở dữ liệu hay thông tin xác thực của tích hợp. Công cụ nằm trong addon, có thêm endpoint MCP chỉ đọc cho client ngoài. Máy chủ MCP tách riêng nằm ngoài luồng MVP.
- Khách tra cứu cơ bản trên giao diện Odoo. Chỉ hiển thị dữ liệu đã che theo D05. Phiên đã xác minh chỉ xem chi tiết đơn thuộc quyền. Nhân viên chịu giới hạn theo công ty, nhóm quyền và bản ghi.

## Từ tính năng đến mã nguồn

Mỗi dòng nối một thao tác của người dùng với nơi kiểm tra điều kiện và dữ liệu cần quan sát khi [nghiệm thu](../acceptance-and-demo.md). Tên bản ghi theo [mô hình dữ liệu](data-model.md). Tên công cụ theo [hợp đồng của agent](../integration.md). Các trách nhiệm dưới đây có thể nằm trong cùng addon Python.

| Tính năng | Thành phần chịu trách nhiệm | Kết quả cần quan sát |
| --- | --- | --- |
| Cài đặt và thiết lập cửa hàng | Giao diện đơn hàng chuẩn của Odoo cung cấp điểm mở rộng. `refund_agent` thêm thao tác hỗ trợ. `refund.policy` lưu phiên bản theo phạm vi và thời gian hiệu lực. | Cài độc lập hoặc cùng cửa hàng mẫu đều mở được Ticket. Nâng cấp giữ lịch sử và không nhân đôi nút. P0-14 đến P0-17. |
| Tìm giao dịch | Portal dùng quyền khách. Biểu mẫu nội bộ và `tim_don_hang` đọc Sales hoặc POS theo phiên và công ty. | Kết quả giữ đúng nguồn và dòng bán. Tra cứu công khai che thông tin riêng. P0-01, P0-02. |
| Tiếp nhận và giữ số lượng | `refund.case` giữ mã và lịch sử qua `refund.event`. Khi chuyển sang hoàn, dịch vụ kiểm tra từng dòng `refund.case.line` và giữ số lượng trong cùng giao dịch. | Nháp chưa xác minh không giữ hàng. Hai yêu cầu cho chiếc cuối chỉ có một yêu cầu thành công. P0-03, P0-04. |
| Nhận trả và kiểm hàng | Dịch vụ vận chuyển đối chiếu mã yêu cầu GHN. Phiếu trả Odoo ghi nhận luồng kho. Dòng Ticket tách số yêu cầu, thực nhận và đủ điều kiện. | Không lập trùng phiếu. Lời khách, trạng thái giao hàng và kết luận kiểm hàng vẫn phân biệt được. P0-10, P1-01, P1-02. |
| Tính và giải thích tiền hoàn | Lớp đọc dữ liệu đối chiếu giao dịch, thanh toán, lịch sử và `refund.policy`. Python tính theo từng đơn vị và nhóm ưu đãi. Dịch vụ đánh giá lưu `refund.assessment` theo phiên bản Ticket. | Mỗi khoản có căn cứ. Phân biệt chưa biết và 0đ. Tổng các lần hoàn khớp giới hạn. P0-05 đến P0-09. |
| Hỏi agent về Ticket | `doc_ho_so`, `tra_chinh_sach` và `tinh_de_xuat` dùng cùng dữ liệu được phép xem và phép tính của biểu mẫu. Hai thao tác ghi giới hạn cần xác nhận riêng. | Agent giải thích được con số, không tự duyệt hoặc chi. Khi AI lỗi, biểu mẫu vẫn dùng được. P0-13 và demo chính. |
| Xác nhận và duyệt | Dịch vụ đối chiếu phiên bản hồ sơ, phương án khách xác nhận và đề xuất người duyệt chọn. `refund.event` ghi người thao tác và thời điểm. | Thông báo đã gửi không thay thế sự đồng ý. Thay đổi dữ liệu làm mất hiệu lực kết quả cũ. P0-11, P1-03. |
| Chi và đối soát | `refund.payout` nhận diện lần chi, `refund.payout.line` ghi các khoản và `refund.allocation` liên kết nguồn thu. Dịch vụ kiểm tra lại số dư trước khi ghi. | Gửi lại cùng yêu cầu không sinh khoản chi thứ hai. Khi chưa rõ kết quả, khoản tiền vẫn được giữ. P0-12. |
| Đóng hồ sơ và báo cáo | Ticket giữ kết quả bàn giao. Dashboard và `doc_bao_cao` dùng chung bộ lọc, quyền và nguồn số liệu. | Không đóng khi còn nghĩa vụ. Truy được khoản hoàn và bồi thường riêng về hồ sơ gốc. P0-14, P1-04. |

### Vì sao biểu mẫu và agent phải trả cùng số tiền?

Trong [ca trả chuột](../overview.md), hai điểm vào đều yêu cầu Odoo tính cho cùng dòng bán, số lượng, phiên bản Ticket và phương thức dự kiến. Odoo đọc lại căn cứ theo quyền. Python tính 450.000đ trừ 50.000đ. Agent được giải thích kết quả và dẫn nguồn. Lời nhắn của nhân viên không sửa được phép tính.

| Thao tác | Dữ liệu trả về hoặc ghi nhận | Giới hạn |
| --- | --- | --- |
| Xem thử qua `tinh_de_xuat` | Số tiền, các khoản điều chỉnh, căn cứ, cảnh báo và dữ kiện thiếu | Chỉ đọc và tính. Thiếu căn cứ thu thì báo chưa xác định. |
| Ghi nhận lần đánh giá | Một `refund.assessment` mới liên kết Ticket, phiên bản đầu vào và chính sách | Giữ kết quả trước đó để đối chiếu. Bản tóm tắt AI không thay thế kết quả đã lưu. |
| Duyệt và chi | Tham chiếu đúng đánh giá đã duyệt, chứng từ và các khoản phân bổ | Nếu số lượng đổi, phải đánh giá lại. Nếu nguồn thu thay đổi dù Ticket vẫn cùng phiên bản, phải kiểm tra lại trước khi chi. |

## Thiết lập và tích hợp

1. Kiểm tra Sales, POS, kho, nguồn thu, dữ liệu chính sách và quyền trên hệ thống cửa hàng. Đánh dấu từng chức năng sẵn sàng, cần cấu hình hoặc cần đối chiếu thủ công. Thiếu kết nối tùy chọn không chặn nghiệp vụ độc lập.
2. Nhập điều kiện đã có hoặc đề xuất mẫu. Người quản trị chọn các tham số và phương án, xem ca minh họa, duyệt phiên bản có ngày hiệu lực. Phải tìm được chính sách khách nhận lúc mua. Thiếu thì dừng bước liên quan.
3. Dùng nhóm quyền bổ sung theo D28. Kiểm tra người lập, kiểm hàng, duyệt và xác nhận chi theo cấu hình kiêm nhiệm. Không tự bỏ điều kiện tách người nếu thiếu nhân sự.
4. Khi shop đổi ý nghĩa trường hoặc nguồn dữ liệu, addon phụ của shop ánh xạ về cùng hợp đồng đọc đơn, giao nhận, giá sau giảm và tiền thực thu. Không sửa lõi Odoo. Kiểm thử cài mới, chạy cùng addon khác và nâng cấp giữ lịch sử.

## Từ lúc tra cứu đến quyết toán

| Bước | Hành vi và điểm dừng |
| --- | --- |
| D05 · Tra cứu | Nhập mã, SĐT hoặc đọc mã từ ảnh và camera bằng nhận dạng ký tự (OCR). Nếu ảnh mờ hoặc nhiều đơn khớp, yêu cầu đối chiếu. Ảnh không tự chứng minh quyền nhận tiền. |
| D31 · Tạo yêu cầu | Ghi nhu cầu chưa xác minh riêng về trạng thái. Sau xác minh, khóa dòng bán và kiểm tra phần còn trả trong giao dịch tạo hoặc chuyển Ticket sang hoàn. |
| D15 · Gửi trả | Khách xác nhận địa chỉ lấy và thông tin liên hệ. Dịch vụ tạo vận đơn GHN về địa chỉ nhận trả của shop. Lưu mã yêu cầu, mã vận đơn, trạng thái và kết quả tra cứu. Mất phản hồi thì đối chiếu lần cũ trước. Không tự đặt lại. Nếu thiếu kết nối, báo rõ và hỗ trợ tại quầy. |
| D17–D20 · Nhận và kiểm | Liên kết phiếu trả Odoo, nhân viên kho xác nhận số lượng và tình trạng. Không lập lại phiếu nếu POS đã nhận. Chênh lệch hoặc tranh chấp chuyển người xử lý. |
| D21a–D24 · Tính | Tách tiền chưa biết, chưa thu và đã thu. Kiểm tra nhóm ưu đãi, hạn mức, khấu trừ và bồi thường riêng. Thiếu dữ liệu thì không đưa số tiền giả định. |
| D26–D28 · Xác nhận | Lưu phương án theo phiên bản. Nếu đổi tiền hoặc phương thức, gửi nội dung cũ và mới qua email hoặc SMS đã cấu hình. Gửi lỗi thì ghi lỗi và bàn giao. Chỉ tiếp tục sau xác nhận hợp lệ, rồi người có quyền duyệt. |
| D32–D34 · Kết thúc | Lập chứng từ mô phỏng, xác nhận kết quả theo quyền. Ghi lịch sử, xử lý bàn giao và khiếu nại theo Ticket gốc. Chỉ đóng khi đủ điều kiện D33. |

### D21a · Kiểm tra nhóm hưởng ưu đãi

Trước khi trình duyệt và khi quyết toán, dịch vụ Odoo đối chiếu điều khoản lúc mua, các dòng tham gia và lịch sử trả cùng nhóm. Tính khoản hoàn và ưu đãi mất hiệu lực trên cùng cơ sở giá, loại trừ khoản đã thu hồi. Nếu khoản hoàn nhỏ hơn số cần thu hồi, dừng trả lẻ và hiển thị các món còn phải trả. Thiếu căn cứ xác định nhóm thì chuyển nhân viên xác minh.

Các dòng khách trả trong cùng lần nằm trên một Ticket. Khi bắt buộc trả cả nhóm, chỉ quyết toán khi đã đối chiếu đủ số lượng của cả nhóm, kể cả phần đã trả trước. Khi tính lại, trừ tiền đã chi và các khoản khấu trừ hợp lệ một lần. Kiểm tra lại số dư chung trong giao dịch ghi để tránh hai Ticket cùng dùng kết quả cũ. Nếu phương án thay đổi, áp dụng D26 và duyệt lại.

## Ghi chứng từ và chống hoàn trùng

- Tạo một mã ổn định cho một lần chi đã duyệt. Gửi lại cùng mã và nội dung trả chứng từ cũ. Nếu nội dung khác, từ chối. Mã mới không vượt qua giới hạn một khoản chi đang xử lý hoặc thành công trên cùng đề xuất.
- Khóa theo thứ tự ổn định các dòng liên quan, nhóm ưu đãi và nguồn thu trong giao dịch ghi. Đọc lại phiên bản, số dư, các khoản đã chi và đang chi. Nếu kết quả đổi, dừng và trình lại. Ghi thay đổi và sự kiện cùng giao dịch.
- Không giữ giao dịch cơ sở dữ liệu trong lúc chờ AI hoặc dịch vụ ngoài. Bỏ kết quả cũ khi dữ liệu đổi. Khi chưa rõ kết quả chi, giữ trạng thái chờ đối soát và phần đã dùng. Không tự chi lại.

## Các luồng cần kiểm soát

### D17 · Lập phiếu nhận trả

1. Agent đọc Ticket và phiếu đã liên kết. Odoo hiển thị trước dòng giao gốc, số lượng, kho nhận và serial nếu có.
2. Sau khi người có quyền xác nhận, công cụ đề xuất `lap_phieu_nhan_tra` nhận mã Ticket, phiên bản và mã xác nhận gắn với nội dung. Odoo kiểm tra lại quyền người dùng, công ty, trạng thái, dòng gốc và số lượng còn được trả. Thiếu căn cứ hoặc dữ liệu đổi thì dừng.
3. Odoo chỉ lập phiếu chờ kho xác nhận. Gửi lại cùng yêu cầu trả phiếu cũ, chặn tạo trùng kể cả khi gửi đồng thời. Nếu đã có phiếu phù hợp thì đối chiếu trước khi lập.
4. Agent không có công cụ ghi tùy ý, xác nhận nhập kho, duyệt, chuyển tiền hoặc đánh dấu đã chi. Nhân viên kho xác nhận số lượng thực tế trên Odoo.

### D27, D32, D35 · Từ dashboard đến xác nhận chi

Từ chỉ số trên dashboard, mở danh sách rồi vào Ticket. Mỗi cảnh báo có nhãn, màu, mức ảnh hưởng, lý do và liên kết nguồn theo quyền. Thiếu bằng chứng bắt buộc thì dừng bước liên quan dù các tiêu chí khác đều đạt. Người duyệt xem phép tính từ dữ liệu Odoo và quyết định. Người có quyền xác nhận bước chuyển tiền riêng. Ghi người thao tác, thời điểm và phiên bản cho cả hai bước. Khi mất phản hồi, chỉ kiểm tra kết quả cũ. Đồ án dùng chứng từ mô phỏng.

### D31 · Kiểm tra khi tạo hoặc chuyển Ticket sang hoàn

Khóa dòng bán gốc, đọc lại số lượng và serial còn khả dụng rồi ghi yêu cầu trong cùng giao dịch. Khi cập nhật, loại phần chính Ticket đang giữ khỏi phép trừ và kiểm lại số mới. Khi chi vẫn kiểm tra trần tiền trên dòng và đơn. Không dùng mã sản phẩm làm khóa độc nhất.

### D14 · Vòng đời ảnh và video

- Khi tạo bộ media, lưu thời hạn áp dụng (TTL) ngay trên bộ đó. Tệp bổ sung cùng bộ dùng cùng thời hạn. Lúc đóng, tính ngày được xóa từ mốc đóng và TTL đã lưu. Nếu đổi từ 90 xuống 30 ngày, bộ cũ vẫn giữ 90 ngày. Đây là ví dụ, thời hạn do cửa hàng chọn.

- Khi đóng Ticket, ẩn tệp khỏi luồng thường dùng (xóa mềm). Chưa giải phóng dung lượng. Người có quyền vẫn có thể truy xuất để đối soát. Mở lại Ticket thì khôi phục hiển thị và dừng lịch xóa.
- Tác vụ định kỳ chỉ xóa vĩnh viễn sau hạn đã lưu. Khi đóng lại sau khi mở Ticket, tính từ lần đóng mới nhất bằng TTL gốc. Thiếu TTL đã lưu thì không tự xóa. Kiểm tra lại trước khi xóa, bỏ qua hồ sơ tranh chấp, đối soát, yêu cầu giữ bằng chứng hoặc tệp còn được hồ sơ khác dùng.
- Chỉ áp dụng với ảnh và video do module quản lý. Giữ Ticket, kết luận, phép tính, chứng từ và nhật ký xóa. Sau khi xóa vĩnh viễn, hiển thị thời điểm xóa thay vì liên kết hỏng.


## Dashboard

Từ bộ lọc công ty và thời gian, đếm Ticket theo trạng thái và đo thời gian từ tiếp nhận đến đóng cho hồ sơ đã đóng. Tỷ lệ trả theo sản phẩm dùng số lượng nhận trả trên số đã bán của cùng tập dòng bán, loại trừ dòng hủy. Khi mẫu số bằng 0, hiển thị chưa có dữ liệu. Tách lý do, tiền hoàn đã xác nhận, bồi thường, đang chi và cần đối soát. Mỗi chỉ số mở được tập bản ghi nguồn theo quyền. Không cộng một lần chi nhiều lần vì có nhiều sự kiện.
