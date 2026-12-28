# Nghiên cứu kỹ thuật Odoo 19 Community

> Tài liệu này theo bản D3. Quy tắc tự duyệt trong bản đó không còn áp dụng, mọi khoản hoàn đều do người có quyền duyệt. Bản đang dùng: [Mô hình dữ liệu](https://github.com/thanhhau15112000-dev/impossible/blob/staging/docs/design/data-model.md).

Tài liệu này ghi lại dữ liệu nào của Odoo được dùng cho nghiệp vụ đổi trả, nằm ở model nào, và nhóm đã kiểm chứng bằng cách nào. Mọi field và method trong bảng đã được đối chiếu với mã nguồn Odoo nhánh 19.0 (commit `fd2d3ff0`, ngày 13/12/2026). Đường dẫn trong cột "Nguồn" là file trong repo [odoo/odoo](https://github.com/odoo/odoo/tree/19.0). Danh sách module có và không có trong bản Community nằm ở [odoo-modules.md](odoo-modules.md). Các mục thử nạp trong bảng dùng dữ liệu mô phỏng và được ghi nhận theo [bàn giao POC](feasibility-poc.md).

## 1. Dữ liệu cần dùng

| Nhu cầu nghiệp vụ | Model | Field hoặc method | Nguồn | Đã chạy thử |
|---|---|---|---|---|
| Đơn bán online và dòng hàng | `sale.order`, `sale.order.line` | `product_uom_qty`, `price_unit`, `discount`, `price_subtotal`, `qty_delivered`, `qty_invoiced`, `invoice_ids` | [`addons/sale/models/sale_order_line.py`](https://github.com/odoo/odoo/blob/19.0/addons/sale/models/sale_order_line.py), [`sale_order.py`](https://github.com/odoo/odoo/blob/19.0/addons/sale/models/sale_order.py) | Có, script nạp 189 đơn |
| Phiếu giao hàng của đơn | `stock.picking` | `picking_ids` trên đơn bán, `state`, `date_done`, `button_validate()` | [`addons/sale_stock/models/sale_order.py`](https://github.com/odoo/odoo/blob/19.0/addons/sale_stock/models/sale_order.py), [`addons/stock/models/stock_picking.py`](https://github.com/odoo/odoo/blob/19.0/addons/stock/models/stock_picking.py) | Có |
| Hóa đơn và tiền đã thu | `account.move` | `move_type`, `payment_state`, `amount_residual` | [`addons/account/models/account_move.py`](https://github.com/odoo/odoo/blob/19.0/addons/account/models/account_move.py) | Có |
| Hoàn tiền đơn online | Wizard `account.move.reversal` tạo hóa đơn điều chỉnh giảm, liên kết qua `reversed_entry_id` | `reason`, `date`, `journal_id`, `refund_moves()` | [`addons/account/wizard/account_move_reversal.py`](https://github.com/odoo/odoo/blob/19.0/addons/account/wizard/account_move_reversal.py) | Có, 15 lần, giữ lại đúng một dòng hàng |
| Ghi nhận chi tiền | `account.payment` qua wizard `account.payment.register` | `amount`, `journal_id`, `state`, `payment_type` | [`addons/account/models/account_payment.py`](https://github.com/odoo/odoo/blob/19.0/addons/account/models/account_payment.py) | Có |
| Nhận hàng trả lại | Wizard `stock.return.picking` | `action_create_returns()`; phiếu trả có `return_id` trỏ về phiếu gốc | [`addons/stock/wizard/stock_picking_return.py`](https://github.com/odoo/odoo/blob/19.0/addons/stock/wizard/stock_picking_return.py) | Chưa |
| Đơn tại quầy và trả hàng tại quầy | `pos.order`, `pos.order.line` | `is_refund`, `refunded_order_id`, `refund()`, `refunded_orderline_id`, `refunded_qty` | [`addons/point_of_sale/models/pos_order.py`](https://github.com/odoo/odoo/blob/19.0/addons/point_of_sale/models/pos_order.py) | Có, 111 đơn và 6 lần trả |
| Sửa chữa, bảo hành | `repair.order` | `under_warranty`, `lot_id`, `sale_order_id` | [`addons/repair/models/repair.py`](https://github.com/odoo/odoo/blob/19.0/addons/repair/models/repair.py) | Chưa |
| Số serial | `product.template`, `stock.move.line` | `tracking`, `lot_id` | [`addons/stock/models/product.py`](https://github.com/odoo/odoo/blob/19.0/addons/stock/models/product.py), [`stock_move_line.py`](https://github.com/odoo/odoo/blob/19.0/addons/stock/models/stock_move_line.py) | Chưa |
| Khách xem đơn trên portal | Controller cổng khách hàng | `portal_my_orders()`, `portal_order_page()` | [`addons/sale/controllers/portal.py`](https://github.com/odoo/odoo/blob/19.0/addons/sale/controllers/portal.py) | Chưa |
| Hồ sơ hoàn tiền | Model mới `refund.case` trong module `refund_agent` | Đơn gốc, dòng hàng, số lượng, lý do, tình trạng kiểm, ảnh, trạng thái, số phiên bản, đề xuất | Nhóm tự thiết kế | Chưa |

## 2. Những điều phát hiện khi chạy thử

- **`refunded_order_id` của đơn POS là field tính toán, không lưu trong database.** Vì vậy không tìm kiếm trực tiếp theo field này được. Muốn tìm các lần trả của một đơn POS, phải tìm theo dòng hàng, tức `lines.refunded_orderline_id.order_id`.
- **Odoo không cho xác nhận hóa đơn có ngày trong tương lai.** Hóa đơn sẽ bị chuyển sang chế độ tự ghi sổ vào ngày đó. Script nạp dữ liệu phải dời ngày tháng cho phù hợp.
- **Sản phẩm cần quản lý tồn kho phải có `type = 'consu'` và `is_storable = True`.** Đây là cách khai báo mới từ Odoo 18 trở đi.
- **Đơn POS tạo bằng code không tự sinh phiếu kho.** Phải gọi thêm `_create_order_picking()` thì tồn kho mới giảm.
- Trên Odoo 18 ở máy nhóm, wizard trả hàng chỉ chạy khi phiếu giao đã hoàn tất, và nút Validate có thể hiện hộp thoại gửi SMS. Hai điểm này cần kiểm lại trên giao diện Odoo 19.

## 3. Quyền truy cập

| Vai trò | Cách cấu hình trong Odoo |
|---|---|
| Khách hàng | Người dùng portal. Odoo đã có record rule để khách chỉ thấy đơn của mình; module thêm record rule tương tự cho `refund.case` |
| Nhân viên quầy, chăm sóc khách hàng | Nhóm mới trong module, được tra đơn, tạo và sửa các trường hồ sơ trong quyền hạn. Chịu trách nhiệm xác nhận thông tin và không tự duyệt hồ sơ |
| Trưởng ca, quản lý | Hai nhóm mới, được duyệt theo ngưỡng tiền ở Điều 10 của chính sách |
| Kế toán | Dùng nhóm kế toán có sẵn của Odoo để xác nhận chứng từ chi |

Quyền theo model khai báo trong `security/ir.model.access.csv`, quyền theo bản ghi khai báo bằng `ir.rule`, nhóm khai báo bằng `res.groups`.

## 4. Điểm mở rộng

- Model mới `refund.case` (kế thừa `mail.thread` để có lịch sử thay đổi) và `refund.policy`.
- Kế thừa view đơn bán và trang đơn trên portal để thêm nút "Yêu cầu trả hàng".
- Thêm nút trên đơn POS ở giao diện quản trị để nhân viên tạo hồ sơ tại quầy.
- Controller cho khung chat, gọi mô hình AI và chạy công cụ bằng quyền người dùng hiện tại.

## 5. Câu hỏi còn mở

Khách trên portal được tự tạo hồ sơ, hay chỉ gửi yêu cầu để nhân viên tạo thay. Nhóm sẽ quyết định sau khi làm thử giao diện portal ở buổi 5.
