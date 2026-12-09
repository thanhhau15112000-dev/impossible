# Retail Refund Agent

## Vì sao cần hồ sơ hoàn tiền?

Trong quy trình đổi trả của FPT Shop, nhân viên kiểm tra sản phẩm trước khi đưa ra phương án xử lý. Nếu khách đồng ý với phương án trả hàng, FPT Shop có thể hoàn tiền tại quầy, qua chuyển khoản hoặc về nguồn thanh toán ban đầu theo chính sách. Vì khoản hoàn được thực hiện sau khi kiểm hàng và thống nhất phương án, việc cửa hàng đã nhận hàng chưa cho biết khách đã nhận tiền hay chưa. [Quy trình đổi trả của FPT Shop](https://fptshop.com.vn/ho-tro/chinh-sach-doi-san-pham) · [Phương thức hoàn tiền của FPT Shop](https://fptshop.com.vn/ho-tro/chinh-sach-thanh-toan)

Dự án dùng một hồ sơ để lưu kết quả kiểm hàng và kết quả chi, cùng với đơn gốc và số tiền đã duyệt. Khi khách hỏi tiến độ, nhân viên có thể mở hồ sơ để xem ai đang xử lý yêu cầu.

## Yêu cầu hoàn tiền được xử lý thế nào?

Khách chọn món cần trả ngay trên đơn. Agent tra giá khách đã trả cho món đó và kiểm tra điều kiện đổi trả để đề xuất số tiền. Nếu chính sách yêu cầu kiểm hàng, cửa hàng phải ghi kết quả trước khi người có quyền duyệt khoản hoàn. Website cập nhật trạng thái theo kết quả chi đã xác nhận.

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
