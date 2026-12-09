# Quy trình hoàn tiền

Quy trình áp dụng cho các trường hợp khách đã nhận hàng và muốn trả một hoặc nhiều sản phẩm mua trên website. Mỗi hồ sơ gắn với đúng món cần trả để các bộ phận dùng chung một đầu mối theo dõi việc nhận hàng, phê duyệt và chi tiền.

## Vai trò tham gia

| Vai trò | Trách nhiệm |
| --- | --- |
| Khách | Gửi yêu cầu trả hàng, bổ sung mô tả hoặc ảnh khi được yêu cầu và theo dõi tiến độ xử lý. |
| Agent | Tra cứu đơn hàng, giao dịch thanh toán và chính sách; đề xuất số tiền hoàn cùng bước tiếp theo; soạn phản hồi. Agent không có quyền duyệt hay gửi lệnh chi. |
| Cửa hàng hoặc kho | Ghi nhận số lượng và tình trạng thực tế của hàng nhận lại. |
| Người duyệt | Chấp thuận hoặc từ chối phương án hoàn tiền. Doanh nghiệp có thể dùng quy tắc duyệt tự động thay cho bước này ở các ca đủ điều kiện. |
| Kế toán | Thực hiện hoặc xác nhận chứng từ chi khi không hoàn tự động qua cổng thanh toán. |
| Backend | Kiểm tra quyền, tính lại số tiền, gửi yêu cầu chi và lưu kết quả xác nhận. |

## Các bước xử lý

### Tiếp nhận yêu cầu

Khách đăng nhập, mở đơn hàng, chọn **Trả hàng**, sau đó chọn sản phẩm, số lượng và một lý do trên biểu mẫu (có thể đính kèm mô tả hoặc ảnh). Website kiểm tra quyền sở hữu đơn hàng, cấp mã hồ sơ mới và hiển thị các yêu cầu đang mở thuộc đơn đó.

| Lý do trả hàng | Nội dung cần kiểm tra |
| --- | --- |
| Sản phẩm bị hỏng | Tình trạng hư hỏng thực tế so với mô tả hoặc ảnh khách gửi. |
| Nhận sai sản phẩm | Mã/tên sản phẩm khách nhận được so với mặt hàng ghi trên đơn gốc. |
| Sản phẩm không như mô tả | Điểm khác biệt giữa sản phẩm thực tế và thông số hiển thị lúc đặt mua. |
| Lý do khác | Lý do cụ thể trong phần mô tả của khách để xác định hướng kiểm tra phù hợp. |

Nguồn danh sách lý do trên website: [biểu mẫu tài khoản trong GocSetUp](https://github.com/thanhhau15112000-dev/GocSetUp/blob/5a378b44544a0c1ea407f2d561b6019a764de862/src/client/components/account-page.js#L180-L187).

### Tra cứu và đề xuất

Agent đối chiếu số tiền đã thu, các lần hoàn trước đó và điều khoản đổi trả áp dụng cho sản phẩm được chọn. Nếu đủ dữ liệu, agent đề xuất mức hoàn theo giá thực trả; nếu thiếu ảnh hoặc thông tin xác minh, agent nêu rõ ai cần bổ sung nội dung gì.

### Kiểm hàng

Khi chính sách yêu cầu kiểm hàng, hồ sơ chuyển sang chờ cửa hàng hoặc kho ghi nhận số lượng và tình trạng hàng thực nhận. Đây là căn cứ để người duyệt xác định món hàng nào đủ điều kiện hoàn tiền.

### Duyệt

Người duyệt xem xét số tiền hoàn, căn cứ tính toán và phương thức chi. Quyết định duyệt gắn chặt với đúng mã đơn, giao dịch, số tiền, loại tiền tệ và kênh chi tại thời điểm duyệt. Nếu số lượng hoặc dữ liệu hồ sơ thay đổi trước khi chi, backend phải tính lại và yêu cầu duyệt lại phương án mới.

### Chi tiền và xác nhận kết quả

Trước khi gửi lệnh chi, backend kiểm tra lại quyền hạn, số dư còn có thể hoàn và các khoản đang xử lý trên cùng giao dịch, đồng thời lưu mã chống gửi trùng (idempotency key) rồi mới chuyển yêu cầu sang cổng thanh toán hoặc kế toán.

Khi cổng thanh toán báo thành công hoặc kế toán xác nhận chứng từ chi, website ghi nhận kết quả vào hồ sơ và cập nhật cho khách. Trường hợp cổng thanh toán không trả phản hồi, hồ sơ giữ nguyên idempotency key để tra cứu trạng thái ở bước đối soát.

## Quy tắc tính số tiền hoàn

- **Giá thực trả theo món:** Tiền hoàn bằng giá thực trả của từng sản phẩm nhân với số lượng đủ điều kiện trả.
- **Phân bổ mã giảm giá:** Phần giảm của mã khuyến mãi chỉ phân bổ cho những món thực sự được áp mã lúc mua; nếu hóa đơn đã lưu sẵn số tiền giảm theo từng dòng hàng thì dùng trực tiếp giá trị đó.
- **Hóa đơn cũ chỉ lưu tổng giảm:** Kiểm tra dữ liệu đơn hàng gốc để xem có đủ căn cứ phân bổ tự động về từng món hay không; nếu thiếu căn cứ thì chuyển nhân viên kiểm tra thủ công.
- **Trần hoàn tiền:** Tổng số tiền đã hoàn, đang xử lý và sắp gửi không được vượt quá số tiền thực thu cuối cùng trên hóa đơn.

## Trạng thái hồ sơ

| Trạng thái | Ý nghĩa nội bộ | Hiển thị cho khách |
| --- | --- | --- |
| Đã tiếp nhận | Hồ sơ mới tạo, agent đang tra cứu dữ liệu. | Yêu cầu đã được tiếp nhận. |
| Chờ bổ sung | Thiếu ảnh, mô tả hoặc thông tin cần thiết từ khách. | Nội dung cần bổ sung. |
| Chờ kiểm hàng | Đang chờ cửa hàng hoặc kho ghi nhận tình trạng hàng nhận lại. | Đang chờ kiểm tra sản phẩm. |
| Chờ duyệt | Đã có đề xuất hoàn tiền, chờ người duyệt hoặc quy tắc duyệt tự động. | Đang xem xét. |
| Từ chối | Phương án hoàn tiền không được chấp thuận. | Lý do từ chối. |
| Đã duyệt | Phương án đã được chấp thuận, chưa gửi lệnh chi. | Số tiền dự kiến và cách nhận. |
| Đang chi | Đã gửi lệnh sang cổng thanh toán hoặc giao kế toán, chưa có kết quả cuối. | Đang chờ nhận tiền. |
| Chờ đối soát | Cổng thanh toán hết thời gian chờ, đang tra cứu theo idempotency key. | Đang chờ nhận tiền. |
| Cần xử lý tiếp | Lệnh chi thất bại hoặc phát hiện sai lệch khi đối soát. | Đang xử lý. |
| Đã hoàn tiền | Kết quả chi tiền đã được xác nhận. | Đã hoàn tiền. |

Website chỉ hiển thị "Đã hoàn tiền" sau khi kết quả chi đã được xác nhận, không dựa trên trạng thái "Đã duyệt".

## Tình huống ngoại lệ

| Tình huống | Cách xử lý |
| --- | --- |
| Đơn chưa thu tiền | Số tiền hoàn bằng 0 (không phát sinh khoản chi); chỉ xử lý trả hoặc hủy hàng theo trạng thái giao hàng. |
| Đã hoàn một phần | Tính lại phần tiền còn được hoàn dựa trên món trả, số lượng và tổng tiền thực thu ban đầu. |
| Hai hồ sơ cùng nhắm vào một khoản tiền | Kiểm tra đồng thời theo giao dịch gốc, tính gộp cả các khoản đang xử lý để mỗi phần tiền chỉ được chi tối đa một lần. |
| Cổng thanh toán hết thời gian chờ | Giữ trạng thái chờ đối soát và tra cứu kết quả giao dịch qua kênh đối soát của cổng thanh toán trước khi thao tác tiếp. |
| Chưa xác định được chủ sở hữu đơn | Yêu cầu khách xác minh theo quy trình hỗ trợ; chỉ tra cứu và cung cấp thông tin đơn sau khi qua bước kiểm tra quyền. |
| Chính sách thiếu quy tắc tính phí hoặc giảm giá | Hồ sơ nêu rõ phần chưa tính được để chuyển người có thẩm quyền quyết định. |
