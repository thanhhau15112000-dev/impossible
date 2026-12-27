# Xử lý đổi trả tại quầy

> Tài liệu này theo bản D3. Quy tắc tự duyệt trong bản đó không còn áp dụng, mọi khoản hoàn đều do người có quyền duyệt. Bản đang dùng: [Quy trình nghiệp vụ](https://github.com/thanhhau15112000-dev/impossible/blob/staging/docs/design/business-baseline.md).

Nhân viên quầy tiếp nhận cả đơn mua tại quầy và đơn mua online mà khách mang tới trả. Agent hỗ trợ tìm đơn, đối chiếu chính sách và gợi ý phương án. Xem thêm [Quy trình xử lý](refund-workflow.md).

## 1. Xác minh người yêu cầu

- Có hóa đơn hoặc ảnh hóa đơn: nhân viên tra đơn gốc, đối chiếu thông tin mua hàng và kiểm tra quyền yêu cầu hoàn.
- Mất hóa đơn: dùng email hoặc số điện thoại đã lưu để tìm đơn. Nhân viên có thể đối chiếu email xác nhận mua hàng hoặc dùng OTP gửi về email hoặc số điện thoại gắn với đơn gốc. Chỉ dùng thông tin liên hệ để tìm đơn nếu chưa đủ bằng chứng xác minh.
- Không xác minh được, OTP lỗi hoặc thông tin không khớp: báo ngay cho nhân viên, giữ hồ sơ để bổ sung. Nếu tra được serial, nhân viên vẫn có thể hướng dẫn bảo hành theo CS-7.2.

## 2. Tiếp nhận và chọn phương thức hoàn

1. Nhân viên chọn đơn gốc và xác nhận sản phẩm, số lượng, lý do trả. Với sản phẩm có serial, đối chiếu serial khi kiểm hàng.
2. Nhân viên nhập kết quả kiểm tra. Sau khi các trường bắt buộc đã đủ, nhân viên có thể yêu cầu agent tạo hồ sơ. Mọi sửa đổi được lưu theo người thao tác và thời điểm.
3. Khách chọn chuyển khoản hoặc tiền mặt. Đơn mua tại quầy có thể hoàn qua chuyển khoản. Đơn mua online cũng có thể nhận tiền mặt khi khách đến quầy, được xác minh, quỹ đủ và khoản hoàn không quá 5.000.000đ.
4. Odoo tính tiền và áp điều kiện A1–A7. Hồ sơ cần duyệt tay được chuyển đúng người có thẩm quyền. Nếu đổi dữ liệu đã duyệt, phải duyệt lại trước khi chi.
5. Hệ thống ghi chứng từ mô phỏng theo đơn gốc và phương thức hoàn. Nhân viên quầy ghi nhận giao tiền mặt nếu có. Kế toán xác nhận chứng từ để hồ sơ chuyển sang **Đã hoàn tiền**.

## 3. Đơn gốc trong Odoo

Đơn mua online nằm ở `sale.order`, còn đơn mua tại quầy nằm ở `pos.order`. Phiếu trả POS có thể lần về đơn gốc qua `refunded_order_id` hoặc các dòng `refunded_orderline_id`. Kênh mua của đơn giữ nguyên khi khách đổi kênh tiếp nhận hoặc phương thức hoàn. Xem [mã nguồn POS Odoo 19](https://github.com/odoo/odoo/blob/19.0/addons/point_of_sale/models/pos_order.py) và [nghiên cứu Odoo](../research/odoo.md).
