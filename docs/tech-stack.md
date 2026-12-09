# Công nghệ sử dụng

Website merchant là Góc Setup. Repo DoanJS đã có trang đơn hàng, form yêu cầu trả hàng và màn hình để nhân viên cập nhật yêu cầu. Kết quả dưới đây dựa trên source DoanJS tại commit `5a378b4`. [Website merchant](https://goc-setup-store.thanhhau15112000.workers.dev) · [Repo DoanJS tại commit đã đọc](https://github.com/thanhhau15112000-dev/GocSetUp/tree/5a378b44544a0c1ea407f2d561b6019a764de862)

## Công nghệ và dữ liệu đã có ở DoanJS

| Thành phần | Công nghệ hiện có | Dữ liệu hoặc chức năng dùng lại |
| --- | --- | --- |
| Website | JavaScript, Tailwind CSS. Cloudflare Workers chạy backend khi triển khai, Node.js chạy môi trường phát triển local. | Trang **Đơn hàng của tôi**, form trả hàng và màn hình quản trị. [Cấu hình package](https://github.com/thanhhau15112000-dev/GocSetUp/blob/5a378b44544a0c1ea407f2d561b6019a764de862/package.json) · [Cấu hình Worker](https://github.com/thanhhau15112000-dev/GocSetUp/blob/5a378b44544a0c1ea407f2d561b6019a764de862/wrangler.jsonc) |
| Dữ liệu | PostgreSQL trên Supabase | Bảng `payment_orders` lưu mã đơn, danh sách món, tổng tiền và mã giao dịch thu. Bảng `customer_return_requests` lưu lý do, ghi chú và trạng thái của một yêu cầu trên mỗi đơn. [Schema đơn hàng](https://github.com/thanhhau15112000-dev/GocSetUp/blob/5a378b44544a0c1ea407f2d561b6019a764de862/supabase/migrations/20261110130316_initial_store_schema.sql#L35-L45) · [Schema yêu cầu trả hàng](https://github.com/thanhhau15112000-dev/GocSetUp/blob/5a378b44544a0c1ea407f2d561b6019a764de862/supabase/migrations/20261114190000_add_customer_return_requests.sql) |
| Thu tiền | Cổng thanh toán SePay, phương thức chuyển khoản trong source | Checkout gửi mã hóa đơn của website sang SePay. Khi nhận thông báo `ORDER_PAID`, backend lưu mã giao dịch thu vào đơn. [Checkout và xử lý thông báo SePay](https://github.com/thanhhau15112000-dev/GocSetUp/blob/5a378b44544a0c1ea407f2d561b6019a764de862/src/server/payments.js) |

Form trả hàng hiện lưu lý do và ghi chú ở cấp đơn. Khi admin chọn `refunded`, handler cập nhật trạng thái hồ sơ. Dữ liệu hiện có chưa ghi món và số lượng của yêu cầu trả, còn thao tác đổi trạng thái đó chưa cung cấp bằng chứng chi tiền. Hai điểm này xác định phần cần bổ sung để demo được ca trả riêng chuột trong đơn mua laptop. [Handler gửi yêu cầu](https://github.com/thanhhau15112000-dev/GocSetUp/blob/5a378b44544a0c1ea407f2d561b6019a764de862/src/server/payments.js#L139-L163) · [Handler quản trị yêu cầu](https://github.com/thanhhau15112000-dev/GocSetUp/blob/5a378b44544a0c1ea407f2d561b6019a764de862/src/server/admin.js#L1152-L1172)

## Stack đề xuất cho agent hoàn tiền

| Thành phần | Công nghệ đề xuất | Dùng để làm gì |
| --- | --- | --- |
| Dịch vụ agent | Python 3.12, một package trong `src/` | Nhận mã hồ sơ, gọi công cụ tra cứu và trả đề xuất theo định dạng thống nhất. Python cũng là môi trường chạy bộ kiểm thử cho lớp tích hợp agent. |
| Quản lý phụ thuộc | `uv`, `pyproject.toml` và `uv.lock` | Khai báo thư viện và khóa phiên bản để máy phát triển và môi trường kiểm thử cài cùng bộ phụ thuộc. [Tài liệu uv](https://docs.astral.sh/uv/concepts/projects/sync/) |
| Kết nối công cụ | Model Context Protocol (MCP), dùng SDK Python chính thức | Công cụ có đầu vào và kết quả được định nghĩa rõ cho từng việc, chẳng hạn tra hồ sơ, tóm tắt thanh toán hoặc lấy điều khoản đổi trả. Dùng `stdio` khi chạy công cụ giả lập cùng máy. Khi cần một máy chủ công cụ dùng chung, xem xét Streamable HTTP với xác thực. [MCP Python SDK](https://py.sdk.modelcontextprotocol.io/) · [MCP Transports](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports) |
| Kiểm thử | pytest và dữ liệu đơn hàng giả lập | Kiểm tra kết quả trả về từ công cụ và cách agent xử lý dữ liệu thiếu. Trong kiểm thử, có thể mô phỏng trạng thái đang xử lý, thành công và chưa rõ kết quả. [Nghiệm thu và demo](acceptance-and-demo.md) · [Tài liệu pytest](https://docs.pytest.org/en/stable/explanation/goodpractices.html) |

## Thanh toán và hoàn tiền qua SePay

Mã giao dịch DoanJS lưu hiện lấy từ thông báo thanh toán của Cổng thanh toán SePay. Cần đối chiếu mã này với mã giao dịch mà API hoàn tiền v2 nhận trước khi gọi API cho một đơn thật. [Xử lý thông báo SePay trong DoanJS](https://github.com/thanhhau15112000-dev/GocSetUp/blob/5a378b44544a0c1ea407f2d561b6019a764de862/src/server/payments.js#L619-L680) · [API hoàn tiền theo giao dịch](https://developer.sepay.vn/vi/sepay-api/v2/hoan-tien/hoan-tien-giao-dich)

Việc nhận tiền qua SePay và việc tài khoản có quyền chi hoàn cần kiểm tra riêng. Theo tài liệu SePay API v2, tính năng hoàn tiền hiện áp dụng cho tài khoản VietinBank doanh nghiệp đã được SePay bật quyền. Môi trường thử nghiệm có thể chạy được khi tài khoản thật chưa đủ điều kiện. Nếu merchant đủ điều kiện, backend lưu khóa chống gửi trùng và mã khoản hoàn SePay trả về để tra đến khi có kết quả. Nếu chưa có quyền chi qua API, doanh nghiệp cần xác nhận cách chi khác và bằng chứng dùng để cập nhật hồ sơ. [Tổng quan API hoàn tiền](https://developer.sepay.vn/en/sepay-api/v2/hoan-tien) · [Chống trùng và đối soát](https://developer.sepay.vn/vi/sepay-api/v2/hoan-tien/chong-trung-va-doi-soat)

## Model, runtime và Code Mode

Agent cần một model có khả năng gọi công cụ và trả kết quả theo cấu trúc mà website kiểm tra được. Đề xuất phải nêu món cần trả, khoản dự kiến, căn cứ và phần còn thiếu. Chọn model và SDK sau khi thử trên các hồ sơ có món dễ nhầm, dữ liệu thiếu và lịch sử hoàn một phần. Chốt phiên bản SDK khi đã cài được từ lockfile và kiểm thử được một lượt gọi MCP từ đầu đến cuối.

Gọi từng công cụ MCP là phương án dùng để so sánh. Với một đơn có nhiều lần thanh toán và nhiều lần hoàn, Code Mode cho phép agent viết một đoạn mã để gom các lượt tra rồi trả về phần cần thiết. Mã chạy trong môi trường cô lập, chỉ gọi được công cụ đọc đã cấp và có giới hạn thời gian, số lượt gọi và kích thước kết quả. Quyền gửi khoản hoàn và thông tin xác thực nằm ở backend. Giữ Code Mode trong thiết kế triển khai khi phép thử cho thấy nó rút ngắn thời gian hoặc giảm chi phí mà vẫn giữ độ đúng của đề xuất. [Anthropic — Code execution with MCP](https://www.anthropic.com/research/code-execution-with-mcp)

## Việc cần kiểm tra khi triển khai

- **Quyền của nhân viên** — Xác định quyền nào được dùng để duyệt số tiền và quyền nào được dùng để xác nhận đã chi.
- **Mã giảm giá và giá thực trả** — DoanJS tính mã trên tổng giỏ hàng. Ví dụ, nếu mã không dùng chung với hàng đang sale và giỏ có món sale, code từ chối mã cho cả đơn. Checkout lưu giá từng món và tổng tiền sau giảm, chưa lưu phần giảm theo mã cho từng món. Khi bổ sung hoàn một phần, cần giữ lại món nào được hưởng mã và được giảm bao nhiêu tại thời điểm mua. Tổng tiền hoàn vẫn đối chiếu với khoản thực thu trên hóa đơn cuối. [Áp mã trong DoanJS](https://github.com/thanhhau15112000-dev/GocSetUp/blob/5a378b44544a0c1ea407f2d561b6019a764de862/src/server/sales.js#L162-L174) · [Tính giá và lưu đơn](https://github.com/thanhhau15112000-dev/GocSetUp/blob/5a378b44544a0c1ea407f2d561b6019a764de862/src/server/payments.js#L484-L542)
- **Cách chi hoàn trong demo** — Chọn khi triển khai. Nếu dùng SePay để chi thật, đối chiếu mã giao dịch và xác minh quyền hoàn tiền trên tài khoản merchant.
- **Triển khai** — Địa chỉ API, phiên bản SDK và model được chốt sau khi thử tích hợp với website. Xem các trường dữ liệu dự kiến trong [Tích hợp website và agent](integration.md).
