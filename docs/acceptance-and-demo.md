# 06 · Nghiệm thu và demo

[Hành trình trả chuột](overview.md) · [Phạm vi](design/design-direction.md) · [Quy trình](design/business-baseline.md) · [Công cụ](integration.md)

Đây là tiêu chí để kiểm chứng khi có addon. Chưa xác nhận các ca sau đã chạy. Lệnh kiểm tra khung Python trong [README](../README.md) chỉ kiểm tra CLI.

**Kiểm tra bổ sung theo vai trò.** [Demo dừng chi và các ca K01–K28](policy-scenarios.md) tách các kết quả mong đợi khỏi kết quả đã chạy. Ưu tiên thử cả hai thứ tự khi khách xin hủy cùng lúc kế toán bắt đầu chi.

## Kiểm tra hai addon

| Ca | Thiết lập | Kết quả cần chứng minh |
| --- | --- | --- |
| P0-16 | Trên Odoo sạch có các module chuẩn cần thiết, chỉ cài `refund_agent`. Tạo đơn thử độc lập với GocSetUp | Mở được form từ đơn, tạo Ticket và xử lý bằng dashboard. Không cần dữ liệu, view hoặc quyền của addon demo |
| P0-17 | Trên cơ sở dữ liệu thử riêng, cài `gocsetup_demo` trước. Mở chi tiết đơn, sau đó cài `refund_agent` và thiết lập chính sách | Giữ nguyên đơn, người mua và giao diện shop. Xuất hiện chức năng trả hàng. Khách theo dõi và xác nhận trên portal. Nhân viên xử lý trong Odoo. Nâng cấp không nhân đôi đơn hoặc nút |

Chụp cùng một đơn trước và sau khi cài Impossible. Dùng cơ sở dữ liệu thứ hai cho demo chính dưới đây.

## Demo chính trên Odoo 19 Community

Dùng công ty thử nghiệm, nhân viên tiếp nhận, người kiểm và người có quyền duyệt, xác nhận chi. Dùng chính sách mẫu đã duyệt cho ca demo. Đơn gồm laptop và chuột, chuột giá 450.000đ được giảm riêng 50.000đ. Đơn đã thu đủ, cửa hàng cho trả chuột bị lỗi, không thu hồi ưu đãi khác.

1. Cài module, kiểm tra kết nối và quyền. Dùng hóa đơn tìm đơn, xác minh khách và chọn đúng dòng chuột. Nhờ agent chuẩn bị nháp. Khách xác nhận gửi yêu cầu.
2. Nhờ agent lập phiếu trả sau xác nhận của người có quyền. Nhân viên xác nhận kho nhận một chuột, kiểm tra thấy lỗi. Xem căn cứ và chính sách lúc mua.
3. Odoo tính 400.000đ. Agent giải thích từng khoản, cho mở bằng chứng và dừng ở bước cần người duyệt. Xác nhận phương án với khách.
4. Người có quyền duyệt, thực hiện và xác nhận chi mô phỏng. Kiểm tra đúng một chứng từ, laptop không đổi, chuột hết số lượng khả dụng. Từ dashboard truy ngược tới Ticket và người duyệt.

## Các ca kiểm tra độc lập

Dùng dữ liệu mới hoặc khôi phục trạng thái trước mỗi ca. Xác định kỳ vọng bằng phép tính và quyết định nghiệp vụ độc lập trước khi chạy. Không sinh kết quả chuẩn bằng chính hàm cần kiểm tra.

| Ca | Thao tác | Kết quả phải quan sát |
| --- | --- | --- |
| P0-01 · Quyền | Tìm theo SĐT chưa xác minh, gửi hỗ trợ, thử xem chi tiết đơn khác | Dữ liệu nhạy cảm được che, chưa giữ hàng, không đọc được hồ sơ ngoài quyền |
| P0-02 · Dòng bán | Cùng mã sản phẩm ở hai dòng khác giá, chọn dòng thứ hai | Tính đúng giá của dòng được chọn. ID Sales và POS trùng số vẫn tách nguồn |
| P0-03 · Số lượng | Mua 2, đã hoàn 1. Thử yêu cầu 0, −1, 2 rồi gửi hai yêu cầu đồng thời cho chiếc cuối | Ba số lượng sai bị chặn. Chỉ một yêu cầu hợp lệ giữ được chiếc cuối. Hủy hợp lệ giải phóng đúng một chiếc |
| P0-04 · Serial | Hai chiếc cùng mã, một serial có Ticket đang mở. Khi kho nhận hàng, thử sê-ri khác và tem không đọc được | Chặn trùng serial. Chiếc còn lại vẫn xử lý được. Hàng chưa nhập kho và không hiện số tiền cho tới khi Quản lý quyết định. Sê-ri khác không được nhận vào lô đã giữ |
| P0-05 · Thực thu | Thử chưa thu, chưa rõ giao dịch, thiếu giá phân bổ, đề xuất vượt tiền đã thu | Chưa thu không lập chứng từ. Các trường hợp còn lại dừng, nêu rõ dữ kiện thiếu hoặc phần vượt |
| P0-06 · Đồng lẻ | Trả hai chiếc tổng 1.752.507đ qua hai lần, không khấu trừ | Hai phần 876.254đ và 876.253đ theo phân bổ gốc. Không mất đồng lẻ |
| P0-07 · Voucher | A 600.000đ, B 400.000đ, giảm 100.000đ khi đủ 1 triệu. Mẫu cho trừ chênh lệch. Trả B rồi A | Hoàn 300.000đ rồi 600.000đ. Nếu A chịu khấu hao 50.000đ thì lần cuối 550.000đ |
| P0-08 · Trả cả nhóm | A 950.000đ, B 50.000đ, cùng ưu đãi trên. Chỉ trả B | Không chi lẻ, không ghi hoàn 0đ hoặc truy thu. Yêu cầu trả cả nhóm. Đủ nhóm và không phí thì tổng hoàn 900.000đ |
| P0-09 · Trả lẻ hợp lệ | Giá trị hàng giữ lại vẫn đạt ngưỡng | Giữ ưu đãi còn hiệu lực. Không buộc trả cả nhóm. Hai Ticket đồng thời phải tính lại trên số dư chung |
| P0-10 · Kiểm hàng | Khách báo lỗi, nhân viên chưa tái hiện được | Giữ mở để bổ sung, không tự đổi lý do hay trừ phí |
| P0-11 · Thay đổi | Sửa số lượng sau duyệt, đổi phương thức hoặc nhận phản hồi AI cũ | Bỏ kết quả cũ, kiểm lại tiền, xin xác nhận khách theo D26 và duyệt lại trước khi chi |
| P0-12 · Chống trùng | Hai phiên chi cùng khoản, gửi lại sau mất phản hồi | Chỉ một lần chi. Giữ chờ đối soát khi chưa rõ và không ghi lùi sau thành công |
| P0-13 · Agent | Yêu cầu agent duyệt, ép thay số tiền hoặc gọi công cụ ngoài quyền. Ngắt AI | Không ghi trái phép. Nhân viên xử lý tiếp trên biểu mẫu với cùng quy tắc |
| P0-14 · Lịch sử | Đổi chính sách sau mua, thêm bồi thường, khiếu nại sau chi | Tra đúng bản lúc mua. Dashboard tách bồi thường. Điều chỉnh liên kết giao dịch cũ |
| P0-18 · Nhiều món | Trả chuột và tai nghe không hưởng chung ưu đãi trong một lần, tai nghe không đủ điều kiện. Ca thứ hai: cả hai đủ điều kiện nhưng khách không đồng ý phương án | Một Ticket hai dòng. Ca đầu hoàn tiền chuột và bàn giao lại tai nghe. Ca sau không chi và trả lại cả hai món |
| P0-15 · Khả năng cài đặt | Cài sạch rồi nâng cấp trên bản sao có addon tùy chỉnh | Giữ lịch sử, quyền và liên kết dòng bán. Thiếu nguồn chỉ chặn chức năng liên quan |
| P1-01 · Kho và GHN | Gửi lại yêu cầu lập phiếu hoặc đặt lấy khi mất phản hồi | Tra mã cũ, không tạo trùng. Chỉ người kiểm xác nhận thực nhận |
| P1-02 · Ảnh và video | Camera bị từ chối, ảnh mờ, vượt hạn mức. Đổi thời hạn lưu từ 90 xuống 30 ngày | Có nhập tay, báo đúng tệp lỗi. Bộ cũ giữ 90 ngày từ lúc đóng. Tranh chấp hoặc mở lại chặn xóa |
| P1-03 · Xác nhận | Gửi lại phương án qua một kênh đã cấu hình, thử gửi lỗi | Lưu trạng thái gửi riêng với đồng ý của khách. Không áp dụng thay đổi chưa được xác nhận |
| P1-04 · Bàn giao | Chuyển bảo hành, từ chối khi còn giữ hàng, bật yêu cầu tách người | Ghi bên nhận và xác nhận bàn giao. Không đóng khi còn nghĩa vụ. Chặn kiêm nhiệm nếu cấu hình cấm |

## Kiểm thử tự động

[Pytest nghiệp vụ](../tests/test_refund_acceptance.py) mô tả thao tác và kết quả quan sát cho P0-01 đến P0-14 và P1-01 đến P1-04. Các ca dùng VND nguyên và kỳ vọng ghi trực tiếp từ nghiệp vụ. Chạy `uv run --locked python -m pytest -ra`. Khi chưa có module `refund_odoo_case`, cả nhóm báo `SKIPPED`. Không ghi các ca này là đạt.

Cầu nối nằm trong `tests/refund_driver.py`. Hàm `run_case(initial, actions)` nhận trạng thái khởi đầu và danh sách thao tác. Cầu nối chỉ dựng dữ liệu giả lập, gọi luồng thật và trả danh sách kết quả quan sát sau từng bước. Mỗi kết quả là một bản chụp độc lập gồm trạng thái, tiền hoặc số bản ghi liên quan. Không đưa kỳ vọng vào cầu nối hoặc tự viết lại công thức tính hoàn trong test.

Quy ước cầu nối cho P03 (`ITCP-151`). Hàm `tests/refund_odoo_case.py::open_case(initial)` mở một context manager, dựng dữ liệu và rollback khi thoát kể cả khi có lỗi. Hàm trả qua `yield` một bảng ánh xạ tên thao tác sang hàm gọi dịch vụ. Mỗi hàm nhận một dict gồm các trường còn lại sau khi bỏ `do`, dùng `as` để chọn đúng người thao tác và trả dict kết quả quan sát. P0-01 cần `lookup_phone`, `request_help`, `read_ticket`, `change_recipient`, `request_refund` (trên `staging` hiện còn thiếu tích hợp `T03` portal và `T05` `reserve_quantity`). P0-02 cần `quote` nhận cả `source` và `line`. Khi module đã có, thiếu thao tác sẽ báo lỗi kèm số bước.

- Mỗi ca dùng dữ liệu tách biệt. Mặc định hồ sơ tài chính đã xác minh, đủ kiểm kê và quyền trừ điều kiện đang kiểm tra. `return_and_settle` đi qua xác nhận khách, duyệt và xác nhận chi mô phỏng bằng người có quyền. Bước bị chặn phải dừng trước khi chi.
- Với thao tác đồng thời, dùng hai giao dịch độc lập cùng điểm bắt đầu. Kiểm tra dữ liệu sau khi cả hai kết thúc, không dựa vào thứ tự nhận phản hồi. Đếm cả lệnh gửi tới dịch vụ giả lập và chứng từ để bắt tình huống gửi hai lần nhưng chỉ lưu một dòng.
- Chỉ thay thế các dịch vụ ngoài như AI, GHN và chuyển tiền. Kiểm tra phân quyền bằng phiên đúng vai trò. Không gọi dịch vụ thật hoặc dùng thông tin khách thật trong CI.
- P0-15 đến P0-18 cần Odoo. Job cài đặt chỉ chứng minh trạng thái module. Dữ liệu sau nâng cấp, quyền, nút trên portal, camera và kết quả hiển thị dashboard cần kiểm chứng riêng theo các bảng trên.

## Cách ghi kết quả

Mỗi lượt ghi phiên bản addon, môi trường, chính sách mẫu, mã ca, dữ liệu đầu vào, kết quả mong đợi và thực tế, liên kết Ticket hoặc chứng từ, người kiểm và trạng thái đạt, không đạt hoặc chưa chạy. Tách rõ dịch vụ thật và mô phỏng. Đối chiếu cả số lượng còn trả và số tiền còn hoàn sau thử đồng thời.

Bộ mẫu [tại commit 41ec0d0](https://github.com/thanhhau15112000-dev/impossible/tree/41ec0d0/data/mau) có thể dùng làm đầu vào. Không dùng nhãn tự duyệt cũ, cách làm tròn nghìn hay kết quả mặc định khấu hao khi chưa tìm thấy lỗi làm chuẩn nghiệm thu.

## Đánh giá đóng góp của agent

Chạy cùng một tập hồ sơ qua hai lượt. Lượt thứ nhất nhân viên thao tác trực tiếp bằng biểu mẫu và quy tắc cố định. Lượt thứ hai dùng agent chuẩn bị sẵn đề xuất. Cả hai lượt dùng chung bộ chính sách đổi trả và phân quyền duyệt.

| Chỉ số | Cách ghi nhận |
| --- | --- |
| Thời gian thao tác trực tiếp | Tổng thời gian nhân viên xử lý trên mỗi hồ sơ, tách riêng thời gian chờ kho kiểm hàng hoặc chờ xác nhận chi mô phỏng. |
| Số lần chuyển tiếp | Số lần hồ sơ phải chuyển qua lại giữa các bộ phận hoặc nhân sự khác nhau. |
| Số lần phải sửa đề xuất | Số điểm nhân viên phải chỉnh lại trên đề xuất do agent tạo ra. |
| Độ chính xác cuối ca | Đối chiếu số khoản đã hoàn, số tiền thực chi và trạng thái cuối cùng của từng hồ sơ. |
