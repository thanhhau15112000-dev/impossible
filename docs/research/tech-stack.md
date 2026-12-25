# Công nghệ sử dụng

> Tài liệu này theo bản D3. Quy tắc tự duyệt trong bản đó không còn áp dụng, mọi khoản hoàn đều do người có quyền duyệt. Bản đang dùng: [Kiến trúc](https://github.com/thanhhau15112000-dev/impossible/blob/staging/docs/design/architecture.md).

Hệ thống chạy trên **Odoo 19 Community** (chốt 2026-12-10). Dữ liệu đơn, hóa đơn, kho, POS đều lấy từ Odoo; nhóm viết thêm module `refund_agent` và dịch vụ agent bằng Python. Không dùng website hay cổng thanh toán bên ngoài; chi tiền trong demo là **giả lập** (credit note + payment trong Odoo).

## Stack

| Lớp | Công nghệ | Ghi chú |
| --- | --- | --- |
| ERP | Odoo 19 CE: `sale_management`, `sale_stock`, `point_of_sale`, `account` + `l10n_vn`, `stock`, `portal`, `repair`, `mail` | Bảng module: [odoo-modules.md](odoo-modules.md) |
| Module riêng | `refund_agent` (Python + XML): `refund.case`, ticket, `refund.policy`, quy tắc A1–A7 | Code quy tắc tham chiếu: `tools/refund_rules.py` |
| Agent | Code Python 3.12 nằm trong module, gọi LLM (OpenAI hoặc Claude, chốt sau POC2); công cụ là hàm Python chạy qua ORM bằng quyền người dùng | Agent chỉ có công cụ đọc và công cụ tạo hồ sơ nháp |
| Kết nối Odoo | Bản MVP gọi ORM trực tiếp trong module. Nếu sau này tách công cụ ra máy chủ MCP thì dùng External JSON-2 API của Odoo 19 ([tài liệu](https://www.odoo.com/documentation/19.0/developer/reference/external_api.html)); XML-RPC đã bị đánh dấu ngừng hỗ trợ | Chỉ cần khi làm phần Could |
| CSDL | PostgreSQL (theo Odoo) | |
| Dữ liệu mẫu | `tools/gen_data.py` → `data/mau/*.csv` → `tools/import_odoo.py` | [data-mau.md](../testing/data-mau.md) |
| Test | `pytest` cho quy tắc; test Odoo (`odoo-bin --test-tags`) cho module | [test-strategy.md](../testing/test-strategy.md) |

## Model và tích hợp trong MVP

Agent cần một model hỗ trợ gọi công cụ (tool calling) và trả về định dạng có cấu trúc để module Odoo kiểm tra được. Đề xuất trả về phải nêu rõ món cần trả, số tiền dự kiến, căn cứ tính và thông tin còn thiếu. Nhóm chốt model và SDK sau POC trên các hồ sơ dễ nhầm sản phẩm, thiếu dữ liệu hoặc đã hoàn một phần. MVP kiểm tra luồng gọi công cụ Python trực tiếp từ module Odoo, dữ liệu trả về đúng cấu trúc và phương án xử lý lỗi.

## Mở rộng sau MVP

Nếu thử nghiệm tách công cụ sang MCP, phương án gọi từng công cụ MCP là cơ sở để so sánh với `Code Mode`. Với các đơn có nhiều lần thanh toán và nhiều đợt hoàn tiền, `Code Mode` cho phép agent viết một đoạn mã gom nhiều lượt tra cứu rồi chỉ trả về phần dữ liệu cần thiết (tham khảo [Anthropic: Code execution with MCP](https://www.anthropic.com/research/code-execution-with-mcp)).

Đoạn mã chạy trong môi trường cô lập, chỉ gọi được các công cụ đọc đã cấp quyền và bị giới hạn thời gian chạy, số lượt gọi cũng như kích thước đầu ra. Quyền duyệt, chi tiền và thông tin xác thực vẫn giữ hoàn toàn trong Odoo. `Code Mode` chỉ được đưa vào phương án triển khai nếu kết quả đo ở [Nghiệm thu và demo](../testing/test-strategy.md#đánh-giá-đóng-góp-của-agent) cho thấy nó rút ngắn thời gian hoặc giảm chi phí mà không làm giảm độ chính xác của đề xuất.

## Hạng mục cần xác minh trước khi triển khai

| Hạng mục | Nội dung cần xác minh |
| --- | --- |
| Giá thực trả theo dòng | Odoo lưu `price_unit`, `discount` theo dòng; mã giảm giá cả đơn (`sale_loyalty`) tạo dòng giảm riêng → cần phân bổ về từng món (BR2). Dữ liệu mẫu đã lưu sẵn `giam_dong` theo dòng |
| Serial | Bật theo dõi serial (`tracking`) trong Inventory hay chỉ lưu ở mô tả dòng (dữ liệu mẫu đang lưu ở mô tả) |
| Phân quyền | Nhóm quyền: nhân viên, trưởng ca, quản lý, kế toán; record rule cho khách trên portal |
| Chi hoàn trong demo | Credit note (`account.move.reversal`) + payment cho online; đơn POS refund cho tại quầy; hiển thị rõ nhãn "giả lập" |
| Lưu trữ hồ sơ | Model `refund.case` + chatter (`mail.thread`) lưu lịch sử sửa và version |
| Thông số triển khai | Model LLM, phiên bản SDK và danh sách công cụ trong module được chốt sau POC ([feasibility-poc.md](feasibility-poc.md)) |
