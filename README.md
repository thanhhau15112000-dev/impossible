# Retail Refund Agent

## Vì sao cần hồ sơ hoàn tiền?

Khách mua laptop và chuột trong cùng một đơn, sau đó trả riêng con chuột bị lỗi. Khi khách hỏi bao giờ nhận được tiền, nhân viên hỗ trợ phải mở đơn để xem khách đã trả bao nhiêu cho con chuột, hỏi cửa hàng đã nhận lại hàng chưa và kiểm tra với bộ phận thanh toán xem khoản hoàn đã được chi hay chưa.

## Yêu cầu hoàn tiền được xử lý thế nào?

Khách mở yêu cầu ngay trên đơn và website tạo hồ sơ cho món cần trả. Agent tra giá thực trả và chính sách đổi trả để dự tính số tiền hoàn. Nếu chính sách yêu cầu kiểm hàng, hồ sơ chờ cửa hàng ghi kết quả trước khi nhân viên duyệt. Khi bộ phận thanh toán xác nhận đã chi, website cập nhật kết quả để khách xem trên đơn.

## Tài liệu dự án

1. [Định hướng sản phẩm](docs/product-direction.md) — Quy trình đổi trả ở các nhà bán lẻ Việt Nam và phần việc agent có thể đảm nhận.
2. [Quy trình hoàn tiền](docs/refund-workflow.md) — Ai nhận hàng, ai duyệt tiền và xử lý thế nào khi chưa có kết quả chi.
3. [Tích hợp website và agent](docs/integration.md) — Website và agent trao đổi dữ liệu gì, dùng MCP ở đâu và cấp quyền thế nào.
4. [Nghiệm thu và demo](docs/acceptance-and-demo.md) — Dữ liệu giả lập, các bước chạy thử và kết quả cần kiểm tra.

Trước khi tích hợp, cần kiểm tra website hiện có lưu giá thực trả theo từng món ở đâu, đã có quyền duyệt hoàn tiền chưa và lấy kết quả giao dịch từ hệ thống nào.
