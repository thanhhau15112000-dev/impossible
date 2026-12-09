# Quy trình hoàn tiền

Quy trình dưới đây mô tả trường hợp khách đã nhận hàng và muốn trả một món mua trên website. Hồ sơ gắn với đúng món cần trả để nhân viên theo dõi việc nhận hàng, duyệt và chi tiền. Với yêu cầu hủy đơn trước khi giao, bước xác minh là kiểm tra trạng thái hủy và khoản đã thu. Với câu hỏi về khoản hoàn đã gửi, nhân viên mở hồ sơ có sẵn và tra kết quả giao dịch. Xem [các tình huống trong README](../README.md).

## Từ lúc tiếp nhận đến khi hoàn tất

### Khách mở yêu cầu

Khách đăng nhập, mở đơn và chọn **Trả hàng**. Sau khi chọn món và số lượng, khách chọn lý do phù hợp với tình trạng đã gặp. DoanJS hiện có bốn lựa chọn gồm **Sản phẩm bị hỏng**, **Nhận sai sản phẩm**, **Sản phẩm không như mô tả** và **Lý do khác**. Khách có thể bổ sung mô tả hoặc ảnh nếu cần. Website kiểm tra khách có quyền xem đơn, sau đó cấp mã hồ sơ và hiển thị các yêu cầu đã mở cho đơn đó. [Danh sách lý do trên form DoanJS](https://github.com/thanhhau15112000-dev/GocSetUp/blob/5a378b44544a0c1ea407f2d561b6019a764de862/src/client/components/account-page.js#L180-L187)

### Cửa hàng xác nhận hàng, nhân viên duyệt tiền

Sau khi nhận yêu cầu, agent tra số tiền đã thu, các lần hoàn trước và chính sách áp dụng cho món khách chọn. Nếu cần kiểm hàng, hồ sơ chờ cửa hàng hoặc kho ghi số lượng và tình trạng thực nhận. Nếu còn thiếu ảnh hay thông tin khác, agent ghi rõ cần ai bổ sung và bổ sung gì.

Backend đối chiếu với số tiền thực thu trên hóa đơn cuối sau khi áp dụng giảm giá. Tổng các khoản đã hoàn, đang xử lý và sắp gửi không được vượt số tiền thực thu.

Khi khách trả một món, backend dùng giá thực trả của món đó và số lượng đủ điều kiện. Nếu hóa đơn có mã giảm giá chung, phần giảm theo mã chỉ được tính vào các món đã hưởng mã lúc mua. Khi hóa đơn đã lưu phần giảm của từng món, dùng số đã lưu. Khi gặp hóa đơn cũ chỉ có tổng giảm, kiểm tra dữ liệu của đơn đó để xác định có đủ căn cứ tính tự động hay cần nhân viên xem lại.

Người duyệt xem số tiền, căn cứ tính và cách chi. Quyết định duyệt gắn với đúng đơn, giao dịch, số tiền, tiền tệ và phương thức đã xem. Nếu dữ liệu thay đổi trước khi chi, backend tính và kiểm tra lại. Phương án thay đổi phải được duyệt lại.

### Gửi khoản hoàn và chờ xác nhận

Trước khi chi, backend kiểm tra lại quyền, phần tiền còn được hoàn và khoản đang xử lý trên cùng giao dịch. Sau đó hệ thống lưu mã thao tác rồi mới gửi yêu cầu qua cổng hoặc chuyển việc chi tiền cho người có quyền.

Nếu cổng báo đang xử lý, khách vẫn thấy đơn đang chờ tiền. Khi có xác nhận từ cổng hoặc chứng từ được người có quyền xác nhận, website ghi kết quả vào hồ sơ và cập nhật cho khách. Nếu cổng không trả kết quả, hồ sơ giữ mã thao tác cũ để tra cứu và chuyển sang chờ đối soát.

## Trạng thái hiển thị

| Hồ sơ nghiệp vụ | Giao dịch hoặc khoản chi |
| --- | --- |
| Đã tiếp nhận, chờ bổ sung, chờ nhận hoặc kiểm hàng | Chưa gửi yêu cầu hoàn |
| Chờ duyệt, đã duyệt, từ chối | Chưa gửi yêu cầu hoàn |
| Đã giao việc chi hoặc đã gửi qua cổng | Đang xử lý hoặc chưa rõ kết quả |
| Hoàn tất hoặc cần người xử lý tiếp | Thành công, thất bại hoặc chờ đối soát |

Ở bước đã duyệt, website có thể cho khách biết số tiền dự kiến và cách sẽ nhận. Nhãn “Đã hoàn tiền” chỉ xuất hiện khi có kết quả chi đã được xác nhận.

## Tình huống cần xử lý

| Tình huống | Cách xử lý |
| --- | --- |
| Đơn chưa thu tiền | Kiểm tra điều kiện hủy hoặc trả hàng theo trạng thái giao hàng. Số tiền hoàn bằng 0. |
| Đã hoàn một phần | Tính lại phần còn có thể hoàn theo món, số lượng và tổng số tiền thực thu. |
| Hai hồ sơ cùng nhắm vào một phần tiền | Kiểm tra đồng thời theo giao dịch và tính cả khoản đang xử lý. Mỗi phần tiền chỉ được ghi nhận một lần. |
| Cổng thanh toán hết thời gian chờ | Giữ trạng thái chưa rõ kết quả. Tra cứu qua kênh đối soát của nhà cung cấp trước khi quyết định thao tác tiếp theo. |
| Đơn chưa xác định được chủ sở hữu | Yêu cầu xác minh theo quy trình hỗ trợ. Chỉ trả thông tin đơn sau khi kiểm tra quyền. |
| Chính sách thiếu quy tắc tính phí hoặc giảm giá | Chuyển người có thẩm quyền quyết định. Hồ sơ nêu rõ khoản nào chưa thể tính. |
