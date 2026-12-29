# Impossible vận hành như thế nào?

[Mục lục đặc tả](../README.md) · [Phạm vi](design/design-direction.md) · [Kiến trúc theo tính năng](design/architecture.md#từ-tính-năng-đến-mã-nguồn) · [Kịch bản nghiệm thu](acceptance-and-demo.md)

Khách mua laptop kèm chuột. Vài ngày sau, chuột bấm một lần thành hai. Khách muốn trả riêng chuột. Nhân viên cần tìm đúng giao dịch, biết kho đã nhận gì và giải thích vì sao cửa hàng hoàn **400.000đ** dù giá niêm yết là 450.000đ.

Impossible là module quản lý hỗ trợ sau bán hàng trên Odoo 19 Community, tập trung vào trả hàng và hoàn tiền. **Ticket** là hồ sơ theo suốt yêu cầu. Khi đổi người xử lý hoặc chuyển sang bảo hành, người tiếp nhận có thể xem khách đã báo gì, cửa hàng đã xác minh gì và còn việc nào chưa giải quyết.

Tài liệu này mô tả sản phẩm đích. Các màn hình minh họa cách sử dụng. Để biết một chức năng đã chạy được hay chưa, xem kết quả kiểm thử theo phiên bản và môi trường.

## Cửa hàng vận hành trên hai giao diện

| Người sử dụng | Nơi làm việc | Việc cần giải quyết |
| --- | --- | --- |
| Khách hàng | Chi tiết đơn trên website cửa hàng hoặc tại quầy | Chọn món cần hỗ trợ, gửi bằng chứng, xác nhận phương án và theo dõi tiến độ |
| Nhân viên tiếp nhận | Tra cứu đơn và danh sách Ticket trong Odoo | Xác minh giao dịch, ghi nhận vấn đề, chọn hướng xử lý và theo dõi người phụ trách |
| Nhân viên kho | Phiếu nhận trả và phần kiểm hàng trên Ticket | Xác nhận hàng thực nhận, serial, phụ kiện và tình trạng |
| Người duyệt | Hồ sơ trình duyệt | Xem phép tính, kiểm tra nguồn, duyệt đúng phương án hoặc ghi lý do từ chối |
| Người xác nhận chi | Chứng từ chi mô phỏng | Kiểm tra khoản phải chi, ghi nhận kết quả và đối soát giao dịch chưa rõ |
| Quản lý | Cấu hình và dashboard | Duyệt chính sách, cấp quyền, theo dõi hồ sơ tồn và truy ngược từng khoản chi |

Đây là các vai trò. Cửa hàng có thể cho một người kiêm nhiệm hoặc yêu cầu tách người lập, người duyệt và người chi. Mọi khoản hoàn đều cần con người duyệt.

### GocSetUp có gì trước và sau khi cài Impossible?

**Trước khi cài**, addon `gocsetup_demo` dựng cửa hàng minh họa với khách hàng, sản phẩm, lịch sử mua và trang chi tiết đơn. Bộ mẫu gồm 300 đơn, trong đó có 189 đơn bán qua Sales và 111 giao dịch tại quầy qua POS.

**Sau khi cài**, addon `refund_agent` bổ sung chức năng yêu cầu hỗ trợ trên đơn hàng và khu vực xử lý Ticket trong Odoo. Cửa hàng kiểm tra nguồn dữ liệu, thiết lập thời hạn, điều kiện nhận trả, khấu trừ, ưu đãi và phương thức hoàn. Người có quyền duyệt chính sách trước khi áp dụng. Đơn cũ vẫn cần căn cứ về chính sách lúc mua.

Một cửa hàng khác có thể cài riêng `refund_agent` và dùng dữ liệu của mình. Website DoAnJS hiện có được giữ nguyên. Xem [ranh giới hai addon](design/architecture.md#hai-addon).

## Theo một Ticket từ lúc khách hỏi đến khi đóng

### 1. Khách báo vấn đề

> Chuột mua tuần trước bấm một lần thành hai, bên shop hỗ trợ giúp mình.

Khách mở đơn, chọn chuột, mô tả lỗi và gửi bằng chứng. Tại quầy, nhân viên có thể tra mã hóa đơn hoặc số điện thoại. Nếu ảnh hóa đơn mờ, người dùng nhập mã bằng tay. Nếu có nhiều đơn khớp, hệ thống yêu cầu đối chiếu.

Khách có thể hỏi trước khi biết mình muốn hoàn tiền, đổi hàng hay bảo hành. Lúc chưa xác minh, hệ thống chỉ lưu thông tin tối thiểu, che dữ liệu riêng và chưa giữ số lượng. Khi có nhiều phương án hợp lệ, khách chọn. Yêu cầu ngoài chính sách được chuyển cho nhân viên.

### 2. Nhân viên xác minh và tiếp nhận trả hàng

Sau khi xác minh quyền đối với đơn, nhân viên chọn đúng dòng chuột. Khi khách gửi yêu cầu hoàn, Odoo kiểm tra số lượng còn được trả và giữ một chiếc cho Ticket này. Laptop vẫn nằm trên đơn gốc và không bị giữ.

Mỗi Ticket hoàn gồm **các dòng bán khách chọn trong một lần yêu cầu** trên cùng một đơn. Kho kiểm từng dòng, còn trạng thái, duyệt và chi là chung của Ticket. Nếu các dòng hưởng chung voucher, phép tính phải xét cả nhóm.

### 3. Cửa hàng nhận và kiểm hàng

Khách mang hàng đến quầy hoặc xác nhận thông tin để đặt Giao Hàng Nhanh (GHN) đến lấy. Nếu thiếu kết nối GHN, nhân viên có thể tiếp nhận tại quầy. Khi hãng vận chuyển báo đã giao, kho vẫn phải xác nhận đúng sản phẩm, số lượng, serial và tình trạng thực tế. Nếu sê-ri không đọc được hoặc không khớp, cửa hàng tạm giữ hàng, chưa nhập kho, và kho chuyển Quản lý xác minh.

Trong ca này, kho nhận một chuột và xác nhận lỗi. Nếu chưa tái hiện được lỗi, nhân viên ghi kết quả tạm thời và giữ hồ sơ mở để bổ sung bằng chứng.

### 4. Nhân viên xem đề xuất và hỏi agent

Đơn đã thu đủ, chính sách lúc mua cho phép trả chuột bị lỗi. Không có khoản hoàn trước đó, ưu đãi cần thu hồi hay khấu trừ khác.

| Khoản trên Ticket | Số tiền | Căn cứ |
| --- | ---: | --- |
| Giá chuột | 450.000đ | Dòng bán gốc |
| Giảm trực tiếp | −50.000đ | Chiết khấu của dòng chuột |
| Khấu trừ khi trả | 0đ | Chính sách và kết quả kiểm hàng |
| **Đề xuất hoàn** | **400.000đ** | Giá thực trả trong giới hạn đã thu |

Nhân viên hỏi **“Vì sao chỉ hoàn 400.000đ?”**. Agent đọc hồ sơ theo quyền, tra chính sách lúc mua và gọi phép tính Python mà biểu mẫu Odoo cũng sử dụng.

> Khách đã được giảm 50.000đ khi mua chuột nên thực trả 400.000đ. Kho đã xác nhận lỗi. Theo chính sách lúc mua, khách được hoàn đủ phần đã trả cho chuột. Bước tiếp theo là xác nhận phương án với khách.

Người dùng có thể mở dòng bán, kết quả kiểm hàng và điều khoản liên quan để kiểm tra. Khi thiếu dữ liệu, agent chỉ ra dữ kiện cần bổ sung. Nếu AI gián đoạn, nhân viên vẫn thao tác trên biểu mẫu với cùng phép tính và kiểm tra quyền.

### 5. Khách xác nhận, người có quyền duyệt, kế toán chi

Khách xác nhận số tiền và phương thức hoàn. Người duyệt xem đúng phiên bản khách đã đồng ý. Trước khi chi, Odoo kiểm tra lại quyền, số dư và hiệu lực của đề xuất. Người có quyền xác nhận khoản chi mô phỏng.

Kết quả cần thấy là một chứng từ 400.000đ, không còn chiếc chuột nào khả dụng để trả trên dòng đó và dòng laptop không thay đổi. Ticket chỉ đóng khi nghĩa vụ về hàng và tiền đã hoàn tất hoặc có bàn giao được xác nhận.

## Khi nào hồ sơ phải dừng hoặc đổi hướng?

Sơ đồ mô tả quyết định nghiệp vụ. Trạng thái kiểm hàng, xác nhận của khách và kết quả chi được theo dõi riêng.

```mermaid
flowchart TD
    A[Tiếp nhận] --> B{Đã xác minh và chọn hướng?}
    B -->|Chưa đủ căn cứ| C[Bổ sung và đối chiếu]
    C --> B
    B -->|Tư vấn, đổi hoặc bảo hành| D[Giải quyết hoặc bàn giao có xác nhận]
    B -->|Hoàn tiền| E[Giữ số lượng, nhận và kiểm hàng]
    E --> F{Đủ căn cứ tính tiền?}
    F -->|Chưa đủ| G[Giữ mở và xác minh phần thiếu]
    G --> F
    F -->|Đủ| H[Khách xác nhận phương án]
    H --> I{Người có quyền duyệt}
    I -->|Từ chối| J[Thông báo lý do và xử lý hàng còn giữ]
    I -->|Đồng ý| K[Kiểm tra lại và chi mô phỏng]
    K -->|Chưa rõ kết quả| L[Đối soát giao dịch cũ]
    L -->|Đã xác nhận thành công| M[Kiểm tra nghĩa vụ trước khi đóng]
    K -->|Thành công| M
    D --> M
    J --> M
```

### Các tình huống để đối chiếu khi triển khai

| Tình huống | Kết quả người dùng cần thấy | Ca kiểm tra |
| --- | --- | --- |
| Mua tại quầy, không có tài khoản | Có thể tra hóa đơn POS và xác minh tại quầy. Biết số điện thoại chưa đủ để xem chi tiết đơn. | P0-01, P0-02 |
| Khách đổi ý sau khi mở seal | Nếu chính sách yêu cầu nguyên seal và sản phẩm vốn có seal, chỉ rõ điều kiện không đạt. Phân biệt với trường hợp khách báo lỗi nhưng kho chưa tái hiện được. | D11b, P0-10 |
| Hai người cùng yêu cầu trả chiếc cuối | Chỉ một Ticket giữ được chiếc đó. Hủy hợp lệ giải phóng đúng một chiếc. Serial khác vẫn được xử lý. | P0-03, P0-04 |
| Đơn chưa thu tiền hoặc thiếu căn cứ thu | Đã biết chưa thu thì không lập chứng từ. Chưa biết đã thu bao nhiêu thì yêu cầu đối chiếu, không hiện 0đ thay cho dữ liệu thiếu. | P0-05 |
| Trả hai chiếc qua hai lần | Tổng 1.752.507đ được phân bổ 876.254đ và 876.253đ theo đơn vị gốc, dù trả theo thứ tự nào. | P0-06 |
| Trả một món làm mất voucher | A giá 600.000đ, B giá 400.000đ, giảm 100.000đ khi đủ một triệu. Với chính sách mẫu cho trừ chênh lệch, trả B được 300.000đ, trả tiếp A được 600.000đ nếu không có phí. | P0-07 |
| Khoản điều chỉnh lớn hơn giá món trả | Yêu cầu trả cả nhóm bị ảnh hưởng khi chính sách quy định. Nếu hàng giữ lại vẫn đạt ngưỡng, giữ ưu đãi và cho trả lẻ. | P0-08, P0-09 |
| Số lượng thay đổi sau duyệt | Tính lại và duyệt lại. Khi số tiền hoặc phương thức đổi, gửi phương án cũ và mới rồi chờ khách xác nhận. Gửi tin thành công chưa chứng minh khách đồng ý. | P0-11, P1-03 |
| Mất phản hồi khi chi | Giữ khoản tiền và số lượng trong lúc đối soát. Gửi lại yêu cầu không tạo khoản chi thứ hai. | P0-12 |
| AI ngừng hoạt động hoặc bị yêu cầu tự duyệt | Form vẫn dùng được. Quyền duyệt và chi thuộc về người có thẩm quyền. | P0-13 |
| Từ chối khi cửa hàng còn giữ hàng | Ghi lý do, theo dõi việc trả lại hàng hoặc bàn giao. Hồ sơ vẫn mở khi còn nghĩa vụ. | P1-04 |

Tra mã D trong [quy trình nghiệp vụ](design/business-baseline.md) và mã P trong [bộ nghiệm thu](acceptance-and-demo.md#các-ca-kiểm-tra-độc-lập).

## Nhân viên nhìn thấy gì mỗi ngày?

**Danh sách Ticket** giúp nhân viên tìm hồ sơ cần tiếp nhận, bổ sung, kiểm hàng hoặc duyệt. Mỗi hồ sơ cần cho biết đang chờ việc gì và ai phụ trách. Khách theo dõi phần tiến độ được phép xem trên website.

**Chi tiết Ticket** tập hợp các thông tin sau. Bố cục cụ thể có thể thay đổi theo giao diện Odoo.

| Khu vực | Câu hỏi cần trả lời |
| --- | --- |
| Mã hồ sơ, trạng thái và thao tác | Ai phụ trách? Người đang đăng nhập được làm gì tiếp theo? |
| Đơn hàng và khách | Đã xác minh chưa? Giao dịch thuộc Sales hay POS? Đã thu bao nhiêu? |
| Sản phẩm và bằng chứng | Khách báo gì? Kho nhận bao nhiêu? Có chênh lệch serial, phụ kiện hay tình trạng không? |
| Đề xuất và agent | Áp dụng chính sách nào? Từng khoản đến từ đâu? Còn thiếu căn cứ nào? |
| Xác nhận, giao dịch và lịch sử | Khách đồng ý phương án nào? Ai duyệt? Đã chi hay còn chờ đối soát? |

**Dashboard** giúp quản lý theo dõi Ticket tồn, thời gian xử lý, tỷ lệ trả theo sản phẩm và lý do. Tiền đã hoàn, bồi thường thêm, khoản chờ chi và khoản cần đối soát hiển thị riêng. Từ mỗi chỉ số, quản lý mở được các bản ghi nguồn trong phạm vi quyền.

## Phạm vi đồ án

- **P0** bao gồm luồng hoàn tiền chính trên Sales và POS, chính sách, kiểm hàng, tính tiền, chống trùng, agent tra cứu và giải thích, con người duyệt và xác nhận chi mô phỏng, lịch sử và dashboard cơ bản.
- **P1 vẫn thuộc sản phẩm tối thiểu**. Phần này gồm GHN, quét hóa đơn, ảnh và video, phiếu trả Odoo, một kênh email hoặc SMS, biểu mẫu thiết lập, nhóm quyền và bàn giao đổi hàng hoặc bảo hành.
- **P2 để sau đồ án** gồm chuyển tiền thật, ứng dụng độc lập, tích hợp ngoài Odoo và các mở rộng nêu trong [định hướng đã chốt](design/design-direction.md).

Khi trình diễn, ghi riêng phần chạy thật, phần mô phỏng và phần chưa kiểm chứng. [Kịch bản demo đầy đủ](acceptance-and-demo.md#demo-chính-trên-odoo-19-community) còn yêu cầu agent hỗ trợ chuẩn bị nháp và lập phiếu nhận trả sau xác nhận theo quyền. Chỉ hỏi đáp được số tiền chưa chứng minh hai thao tác này đã hoạt động.
