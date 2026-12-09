# Retail Refund Agent

Nhóm **Impossible**

## Khách muốn trả hàng để được hoàn tiền

Khách đã nhận hàng và muốn trả một món để được hoàn số tiền đã trả cho món đó. Để tiếp nhận yêu cầu, cửa hàng cần biết khách muốn trả món nào, số lượng bao nhiêu và vì sao muốn trả. Chẳng hạn, hàng bị hỏng thì cần xem tình trạng sản phẩm, còn giao sai hàng thì cần đối chiếu món khách nhận với món trên đơn.

Website lưu món cần trả và lý do khách chọn cùng với đơn gốc. Cửa hàng dùng hồ sơ này để ghi kết quả kiểm tra, người duyệt dùng giá thực trả để xác nhận khoản hoàn và khách có thể quay lại xem tiến độ.

## Khách gửi yêu cầu trả hàng thế nào?

Từ trang đơn hàng, khách chọn **Trả hàng**, chọn món và số lượng, rồi chọn một lý do trên form. Các lựa chọn dưới đây có sẵn trong DoanJS.

| Lý do khách chọn | Thông tin cần kiểm tra |
| --- | --- |
| Sản phẩm bị hỏng | Món nào bị hỏng và tình trạng khách mô tả. |
| Nhận sai sản phẩm | Món khách đã nhận và món ghi trên đơn. |
| Sản phẩm không như mô tả | Chi tiết nào của món đã nhận khác với thông tin khi đặt mua. |
| Lý do khác | Khách bổ sung mô tả để cửa hàng xác định cần kiểm tra gì. |

Sau khi khách gửi yêu cầu, agent tra đơn và chính sách theo lý do đã chọn. Nếu hồ sơ đủ dữ liệu, agent đề xuất số tiền dựa trên giá thực trả. Nếu cần kiểm hàng hoặc bổ sung thông tin, agent ghi rõ hồ sơ đang chờ gì. Người có quyền duyệt khoản hoàn trước khi chi. Website ghi “Đã hoàn tiền” khi đã xác nhận khoản chi thành công.

### Ví dụ: Trả hàng tại FPT Shop

Trong quy trình đổi trả FPT Shop công bố, nhân viên kiểm tra sản phẩm và trao đổi phương án với khách trước khi hoàn tất. Đây là một trường hợp thuộc luồng trả hàng sau khi nhận. Nếu phương án là trả hàng và hoàn tiền, khách nhận khoản hoàn theo phương thức được quy định trong chính sách thanh toán. [Quy trình đổi trả của FPT Shop](https://fptshop.com.vn/ho-tro/chinh-sach-doi-san-pham) · [Phương thức hoàn tiền của FPT Shop](https://fptshop.com.vn/ho-tro/chinh-sach-thanh-toan)

### Ví dụ: Trả chuột trong đơn mua laptop

Trong ca giả lập, khách mở đơn laptop, chọn trả một con chuột và chọn lý do **Sản phẩm bị hỏng**. Đơn ghi giá thực trả của chuột là 400.000 đồng sau giảm giá. Chính sách giả lập hoàn theo giá thực trả khi cửa hàng xác nhận hàng đủ điều kiện và không thu phí cho ca này. Agent đề xuất 400.000 đồng và ghi hồ sơ đang chờ kiểm hàng. Sau khi cửa hàng xác nhận, nhân viên duyệt và dịch vụ thanh toán giả lập báo thành công, website hiển thị “Đã hoàn tiền”.

## Tài liệu dự án

1. [Định hướng sản phẩm](docs/product-direction.md) — Quy trình đổi trả ở các nhà bán lẻ Việt Nam và phần việc agent có thể đảm nhận.
2. [Quy trình hoàn tiền](docs/refund-workflow.md) — Ai nhận hàng, ai duyệt tiền và xử lý thế nào khi chưa có kết quả chi.
3. [Tích hợp website và agent](docs/integration.md) — Website và agent trao đổi dữ liệu gì, dùng MCP ở đâu và cấp quyền thế nào.
4. [Nghiệm thu và demo](docs/acceptance-and-demo.md) — Dữ liệu giả lập, các bước chạy thử và kết quả cần kiểm tra.
5. [Tóm tắt kỹ thuật](docs/technical-abstract.md) — Một hồ sơ đi từ website qua agent đến lúc xác nhận đã hoàn tiền.
6. [Công nghệ sử dụng](docs/tech-stack.md) — Stack đề xuất, lý do chọn và những gì cần kiểm tra trên website cũ.

Trước khi tích hợp, cần kiểm tra website hiện có lưu giá thực trả theo từng món ở đâu, đã có quyền duyệt hoàn tiền chưa và lấy kết quả giao dịch từ hệ thống nào.
