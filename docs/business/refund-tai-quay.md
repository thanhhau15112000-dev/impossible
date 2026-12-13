# Xử lý đổi trả tại quầy

Tài liệu này bổ sung cho [Quy trình xử lý](refund-workflow.md), áp dụng khi khách mang hàng trực tiếp đến cửa hàng. Khách có thể đã mua tại quầy và không có tài khoản trên website, hoặc đã mua online nhưng muốn mang hàng đến trả. Trong cả hai trường hợp, nhân viên quầy là người thao tác trên hệ thống, còn agent hỗ trợ tìm đơn, tra chính sách và tính tiền.

## 1. Khác biệt so với yêu cầu online

Với yêu cầu online, khách tự tạo yêu cầu sau khi đăng nhập, nên hệ thống biết ngay khách là chủ đơn. Tại quầy, nhân viên tạo hồ sơ thay khách và phải xác minh chủ đơn bằng hóa đơn giấy, ảnh hóa đơn hoặc số điện thoại lúc mua.

Với yêu cầu online, hàng được gửi về kho rồi mới kiểm tra. Tại quầy, nhân viên kiểm tra sản phẩm ngay trước mặt khách và ghi lại tình trạng.

Với yêu cầu online, tiền được hoàn bằng chuyển khoản. Tại quầy, khách có thể nhận tiền mặt nếu đơn mua tại quầy và số tiền không quá 5.000.000đ, theo quy định CS-6.2. Khoản chi tiền mặt cần trưởng ca hoặc kế toán xác nhận.

Về dữ liệu, đơn online nằm trong ứng dụng Sales của Odoo (`sale.order`), còn đơn tại quầy nằm trong ứng dụng Point of Sale (`pos.order`). Odoo 19 Community có sẵn chức năng trả hàng cho đơn POS, thể hiện qua trường `is_refund` và `refunded_order_id` trong [mã nguồn nhánh 19.0](https://github.com/odoo/odoo/blob/19.0/addons/point_of_sale/models/pos_order.py). Hướng dẫn sử dụng xem tại [tài liệu POS của Odoo 19](https://www.odoo.com/documentation/19.0/applications/sales/point_of_sale/use.html). Script nạp dữ liệu mẫu đã dùng chức năng này để tạo 6 đơn trả hàng tại quầy.

## 2. Các bước tại quầy

```mermaid
flowchart TD
  K[Khách mang hàng và hóa đơn đến quầy] --> N[Nhân viên mở màn hình tạo yêu cầu tại quầy]
  N --> F{Khách có số hóa đơn không?}
  F -- Có --> T[Nhập hoặc quét mã đơn]
  F -- Chỉ có ảnh hóa đơn --> O[Tải ảnh lên, OCR tự điền mã đơn]
  T --> M[Hệ thống tìm đơn gốc và đối chiếu số điện thoại]
  O --> M
  M -- Không khớp --> X[Báo sai lệch, nhân viên xử lý tay]
  M -- Khớp --> C[Agent phân loại yêu cầu]
  C -- Đổi, sửa hoặc tư vấn --> TV[Agent gợi ý cách xử lý]
  C -- Hoàn tiền --> KH[Nhân viên kiểm tra sản phẩm tại quầy]
  KH --> P[Hệ thống tính số tiền và mã quy định]
  P --> D{Đạt đủ 7 điều kiện tự duyệt?}
  D -- Đạt --> A[Tự duyệt]
  D -- Chưa đạt --> Q[Chờ trưởng ca hoặc quản lý duyệt]
  Q --> CHI[Chi tiền mặt hoặc chuyển khoản]
  A --> CHI
  CHI --> XN[Trưởng ca hoặc kế toán xác nhận, hồ sơ chuyển sang Đã hoàn tiền]
```

## 3. Nhân viên làm gì, agent làm gì

Đầu tiên, nhân viên chọn đơn hàng bằng mã đơn, số điện thoại hoặc ảnh hóa đơn. Agent gợi ý những đơn khớp với thông tin đã nhập và báo cho nhân viên biết nếu đơn này đang có một hồ sơ khác chưa xử lý xong.

Tiếp theo, nhân viên chọn sản phẩm khách muốn trả, số lượng và lý do. Agent kiểm tra số lượng khách trả không vượt quá số lượng đã mua trừ đi số đã trả trước đó.

Sau đó, nhân viên ghi lại tình trạng sản phẩm và chụp ảnh. Nếu còn thiếu ảnh hoặc thông tin nào, agent nhắc nhân viên bổ sung.

Khi đã đủ thông tin, agent đưa ra đề xuất gồm số tiền hoàn, cách tính và mã quy định áp dụng. Nhân viên xem lại, sửa nếu cần, rồi bấm gửi duyệt. Agent không có quyền duyệt hay chi tiền.

Mọi chỉnh sửa của nhân viên đều được ghi vào lịch sử hồ sơ. Mỗi lần sửa, hồ sơ được tăng số phiên bản và hệ thống tính lại số tiền.

## 4. Tình huống thường gặp tại quầy

**Khách mất hóa đơn nhưng nhớ số điện thoại.** Nhân viên tìm đơn theo số điện thoại và ngày mua. Nếu có nhiều đơn khớp, nhân viên chọn đơn đúng và ghi chú lý do chọn.

**Khách không có hóa đơn và cũng không tìm được đơn qua số điện thoại.** Cửa hàng không hoàn tiền theo quy định CS-7.2. Nếu tra được số serial của máy, cửa hàng vẫn hỗ trợ bảo hành.

**Ảnh hóa đơn bị mờ và OCR đọc sai.** Những ô OCR đọc không chắc chắn được đánh dấu để nhân viên kiểm tra và sửa tay.

**Số tiền hoàn trên 5.000.000đ, hoặc quỹ tiền mặt của ca không đủ.** Cửa hàng chuyển khoản cho khách, hoặc khách chờ trưởng ca xử lý.
