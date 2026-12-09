# Quy trình hoàn tiền

Quy trình áp dụng khi khách đã nhận hàng và muốn trả một hoặc nhiều món mua trên website. Mỗi hồ sơ gắn với đúng món cần trả, nhờ đó các bộ phận theo dõi chung việc nhận hàng, duyệt và chi tiền.

## Vai trò tham gia

| Vai trò | Trách nhiệm |
| --- | --- |
| Khách | Gửi yêu cầu, bổ sung mô tả hoặc ảnh khi được yêu cầu, theo dõi tiến độ. |
| Agent | Tra cứu đơn, thanh toán và chính sách; đề xuất số tiền và việc cần làm tiếp; soạn phản hồi. Agent không duyệt và không chi tiền. |
| Cửa hàng hoặc kho | Ghi nhận số lượng và tình trạng hàng thực nhận. |
| Người duyệt | Chấp thuận hoặc từ chối phương án hoàn tiền. Doanh nghiệp có thể thay bước này bằng quy tắc duyệt tự động cho ca đủ điều kiện. |
| Kế toán | Thực hiện hoặc xác nhận khoản chi khi không chi qua cổng thanh toán. |
| Backend | Kiểm tra quyền, tính lại số tiền, gửi yêu cầu chi và ghi nhận kết quả. |

## Các bước xử lý

### Tiếp nhận yêu cầu

Khách đăng nhập, mở đơn, chọn **Trả hàng**, chọn món, số lượng và một lý do trên biểu mẫu. Khách có thể bổ sung mô tả hoặc ảnh. Website kiểm tra khách có quyền xem đơn, cấp mã hồ sơ và hiển thị các yêu cầu đang mở của đơn đó.

| Lý do trả hàng | Thông tin cần kiểm tra |
| --- | --- |
| Sản phẩm bị hỏng | Món bị hỏng và tình trạng khách mô tả. |
| Nhận sai sản phẩm | Món khách đã nhận so với món ghi trên đơn. |
| Sản phẩm không như mô tả | Chi tiết của món đã nhận khác với thông tin lúc đặt mua. |
| Lý do khác | Mô tả bổ sung của khách để cửa hàng xác định nội dung cần kiểm tra. |

[Danh sách lý do trên biểu mẫu của website](https://github.com/thanhhau15112000-dev/GocSetUp/blob/5a378b44544a0c1ea407f2d561b6019a764de862/src/client/components/account-page.js#L180-L187)

### Tra cứu và đề xuất

Agent tra số tiền đã thu, các lần hoàn trước và chính sách áp dụng cho món khách chọn. Nếu hồ sơ đủ dữ liệu, agent đề xuất số tiền theo giá thực trả. Nếu còn thiếu ảnh hoặc thông tin khác, agent ghi rõ ai cần bổ sung và bổ sung nội dung gì.

### Kiểm hàng

Nếu chính sách yêu cầu kiểm hàng, hồ sơ chờ cửa hàng hoặc kho ghi số lượng và tình trạng thực nhận. Kết quả kiểm hàng là căn cứ để người duyệt xác định món nào đủ điều kiện hoàn tiền.

### Duyệt

Người duyệt xem số tiền, căn cứ tính và cách chi. Quyết định duyệt gắn với đúng đơn, giao dịch, số tiền, tiền tệ và phương thức chi đã xem. Nếu dữ liệu thay đổi trước khi chi, backend tính lại và phương án thay đổi phải được duyệt lại.

### Chi tiền và xác nhận kết quả

Trước khi chi, backend kiểm tra lại quyền, phần tiền còn được hoàn và các khoản đang xử lý trên cùng giao dịch. Sau đó, backend lưu mã thao tác rồi mới gửi yêu cầu qua cổng thanh toán hoặc giao việc chi cho kế toán.

Khi cổng thanh toán xác nhận hoặc kế toán xác nhận chứng từ chi, website ghi kết quả vào hồ sơ và cập nhật cho khách. Nếu cổng thanh toán không trả kết quả, hồ sơ giữ mã thao tác cũ để tra cứu và chuyển sang chờ đối soát.

## Quy tắc tính số tiền hoàn

- **Giá thực trả theo món:** Số tiền hoàn tính theo giá thực trả của từng món nhân với số lượng đủ điều kiện.
- **Phân bổ mã giảm giá:** Phần giảm của mã chung chỉ tính vào các món đã hưởng mã lúc mua. Nếu hóa đơn đã lưu phần giảm của từng món thì dùng số đã lưu.
- **Hóa đơn cũ chỉ có tổng giảm:** Kiểm tra dữ liệu của đơn để xác định đủ căn cứ tính tự động hay phải chuyển nhân viên xem lại.
- **Trần hoàn tiền:** Tổng các khoản đã hoàn, đang xử lý và sắp gửi không vượt số tiền thực thu trên hóa đơn cuối sau giảm giá.

## Trạng thái hồ sơ

| Trạng thái | Ý nghĩa | Khách thấy |
| --- | --- | --- |
| Đã tiếp nhận | Hồ sơ vừa được tạo, agent đang tra cứu. | Yêu cầu đã được tiếp nhận. |
| Chờ bổ sung | Thiếu mô tả, ảnh hoặc thông tin khác. | Nội dung cần bổ sung. |
| Chờ kiểm hàng | Chờ cửa hàng hoặc kho xác nhận hàng thực nhận. | Đang chờ kiểm tra sản phẩm. |
| Chờ duyệt | Đã có đề xuất, chờ người duyệt hoặc quy tắc duyệt. | Đang xem xét. |
| Từ chối | Phương án không được chấp thuận. | Lý do từ chối. |
| Đã duyệt | Phương án được chấp thuận, chưa gửi yêu cầu chi. | Số tiền dự kiến và cách nhận. |
| Đang chi | Đã gửi qua cổng thanh toán hoặc đã giao kế toán, chưa có kết quả. | Đang chờ nhận tiền. |
| Chờ đối soát | Cổng thanh toán không trả kết quả, đang tra theo mã thao tác. | Đang chờ nhận tiền. |
| Cần xử lý tiếp | Khoản chi thất bại hoặc đối soát phát hiện sai lệch. | Đang xử lý. |
| Đã hoàn tiền | Kết quả chi đã được xác nhận. | Đã hoàn tiền. |

Nhãn “Đã hoàn tiền” chỉ xuất hiện khi kết quả chi đã được xác nhận, không dựa trên trạng thái “Đã duyệt”.

## Tình huống ngoại lệ

| Tình huống | Cách xử lý |
| --- | --- |
| Đơn chưa thu tiền | Xử lý trả hàng theo trạng thái giao hàng. Số tiền hoàn bằng 0. |
| Đã hoàn một phần | Tính lại phần còn được hoàn theo món, số lượng và tổng số tiền thực thu. |
| Hai hồ sơ cùng nhắm vào một phần tiền | Kiểm tra đồng thời theo giao dịch, tính cả khoản đang xử lý. Mỗi phần tiền chỉ được ghi nhận một lần. |
| Cổng thanh toán hết thời gian chờ | Giữ trạng thái chờ đối soát. Tra kết quả qua kênh đối soát của nhà cung cấp trước khi quyết định thao tác tiếp theo. |
| Chưa xác định được chủ sở hữu đơn | Yêu cầu xác minh theo quy trình hỗ trợ. Chỉ cung cấp thông tin đơn sau khi kiểm tra quyền. |
| Chính sách thiếu quy tắc tính phí hoặc giảm giá | Chuyển người có thẩm quyền quyết định. Hồ sơ nêu rõ khoản chưa thể tính. |
