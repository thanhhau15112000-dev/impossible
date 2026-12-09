# Retail Refund Agent

## Vì sao cần hồ sơ hoàn tiền?

Khi khách nhắn “tôi muốn lấy lại tiền”, nhân viên cần biết khách muốn mở yêu cầu mới hay đang hỏi về khoản hoàn đã có. Với yêu cầu mới, đơn hàng cho biết đã thu bao nhiêu tiền, còn lý do yêu cầu quyết định cần xác minh gì. Với khoản đã gửi, nhân viên phải tra giao dịch hoàn để biết tiền đang được xử lý hay đã chi.

Hồ sơ liên kết yêu cầu với đơn gốc, khoản đã thu, điều kiện đang chờ xác nhận và kết quả xử lý. Nhờ đó, khi khách liên hệ lại, nhân viên có thể tiếp tục từ bước đang dở. Nếu hệ thống thanh toán chưa trả kết quả, mã thao tác đã lưu cũng giúp đối soát trước khi quyết định có gửi lại hay không.

## Yêu cầu hoàn tiền được xử lý thế nào?

Agent đọc yêu cầu, tìm đúng đơn và tra xem đã có khoản hoàn liên quan chưa. Từ đó, nó đề xuất bước tiếp theo dựa trên lý do khách liên hệ và dữ liệu đã xác minh.

| Tình huống | Cần xác nhận gì để xử lý tiếp? |
| --- | --- |
| Khách hủy đơn trước khi giao | Kiểm tra đơn đã được hủy và có khoản nào đã thu. Nếu đã thu tiền, xác định số tiền cần hoàn. Nếu chưa thu, xử lý hủy đơn theo chính sách. |
| Khách trả hàng sau khi nhận | Xác định món cần trả và giá thực trả. Nếu chính sách yêu cầu kiểm hàng, chờ cửa hàng hoặc kho xác nhận trước khi duyệt khoản hoàn. |
| Khách hỏi về khoản hoàn đã gửi | Tra kết quả theo mã giao dịch hoàn. Nếu kết quả chưa rõ, chuyển hồ sơ sang đối soát. |

Khi có đề xuất hoàn mới, backend kiểm tra quyền và số tiền trước khi thực hiện. Website ghi “Đã hoàn tiền” khi có kết quả chi được xác nhận.

### Ví dụ: Trả hàng tại FPT Shop

Trong quy trình đổi trả FPT Shop công bố, nhân viên kiểm tra sản phẩm và trao đổi phương án với khách trước khi hoàn tất. Đây là một trường hợp thuộc luồng trả hàng sau khi nhận. Nếu phương án là trả hàng và hoàn tiền, khách nhận khoản hoàn theo phương thức được quy định trong chính sách thanh toán. [Quy trình đổi trả của FPT Shop](https://fptshop.com.vn/ho-tro/chinh-sach-doi-san-pham) · [Phương thức hoàn tiền của FPT Shop](https://fptshop.com.vn/ho-tro/chinh-sach-thanh-toan)

### Ví dụ: Trả chuột trong đơn mua laptop

Trong ca giả lập của dự án, khách đã trả 400.000 đồng cho con chuột sau giảm giá. Theo chính sách mô phỏng, chuột bị lỗi được hoàn theo giá thực trả nếu cửa hàng xác nhận đủ điều kiện, và ca này không thu phí. Vì vậy, agent đề xuất hoàn 400.000 đồng và ghi rõ cần chờ cửa hàng kiểm tra. Sau khi cửa hàng xác nhận và nhân viên duyệt, website đưa khoản hoàn sang bước thanh toán. Khi dịch vụ thanh toán giả lập xác nhận thành công, khách mới thấy “Đã hoàn tiền” trên đơn.

## Tài liệu dự án

1. [Định hướng sản phẩm](docs/product-direction.md) — Quy trình đổi trả ở các nhà bán lẻ Việt Nam và phần việc agent có thể đảm nhận.
2. [Quy trình hoàn tiền](docs/refund-workflow.md) — Ai nhận hàng, ai duyệt tiền và xử lý thế nào khi chưa có kết quả chi.
3. [Tích hợp website và agent](docs/integration.md) — Website và agent trao đổi dữ liệu gì, dùng MCP ở đâu và cấp quyền thế nào.
4. [Nghiệm thu và demo](docs/acceptance-and-demo.md) — Dữ liệu giả lập, các bước chạy thử và kết quả cần kiểm tra.
5. [Tóm tắt kỹ thuật](docs/technical-abstract.md) — Một hồ sơ đi từ website qua agent đến lúc xác nhận đã hoàn tiền.
6. [Công nghệ sử dụng](docs/tech-stack.md) — Stack đề xuất, lý do chọn và những gì cần kiểm tra trên website cũ.

Trước khi tích hợp, cần kiểm tra website hiện có lưu giá thực trả theo từng món ở đâu, đã có quyền duyệt hoàn tiền chưa và lấy kết quả giao dịch từ hệ thống nào.
