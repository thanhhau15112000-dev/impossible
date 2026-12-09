# Công nghệ sử dụng

Website của người bán là Góc Setup, mã nguồn nằm trong repo DoanJS. Repo đã có trang đơn hàng, biểu mẫu yêu cầu trả hàng và màn hình để nhân viên cập nhật yêu cầu. Các nhận định về hiện trạng dưới đây dựa trên mã nguồn DoanJS tại commit `5a378b4`.

[Website Góc Setup](https://goc-setup-store.thanhhau15112000.workers.dev) · [Repo DoanJS tại commit đã đọc](https://github.com/thanhhau15112000-dev/GocSetUp/tree/5a378b44544a0c1ea407f2d561b6019a764de862)

## Hiện trạng website

| Thành phần | Công nghệ hiện có | Dữ liệu hoặc chức năng dùng lại |
| --- | --- | --- |
| Website | JavaScript, Tailwind CSS. Backend chạy trên Cloudflare Workers khi triển khai và trên Node.js ở môi trường phát triển. | Trang **Đơn hàng của tôi**, biểu mẫu trả hàng và màn hình quản trị. [Cấu hình package](https://github.com/thanhhau15112000-dev/GocSetUp/blob/5a378b44544a0c1ea407f2d561b6019a764de862/package.json) · [Cấu hình Worker](https://github.com/thanhhau15112000-dev/GocSetUp/blob/5a378b44544a0c1ea407f2d561b6019a764de862/wrangler.jsonc) |
| Dữ liệu | PostgreSQL trên Supabase | Bảng `payment_orders` lưu mã đơn, danh sách món, tổng tiền và mã giao dịch thu. Bảng `customer_return_requests` lưu lý do, ghi chú và trạng thái của một yêu cầu trên mỗi đơn. [Schema đơn hàng](https://github.com/thanhhau15112000-dev/GocSetUp/blob/5a378b44544a0c1ea407f2d561b6019a764de862/supabase/migrations/20261110130316_initial_store_schema.sql#L35-L45) · [Schema yêu cầu trả hàng](https://github.com/thanhhau15112000-dev/GocSetUp/blob/5a378b44544a0c1ea407f2d561b6019a764de862/supabase/migrations/20261114190000_add_customer_return_requests.sql) |
| Thu tiền | Cổng thanh toán SePay, phương thức chuyển khoản | Khi thanh toán, website gửi mã hóa đơn sang SePay. Khi nhận thông báo `ORDER_PAID` qua `/api/sepay/ipn`, backend lưu mã giao dịch thu vào đơn. [Thanh toán và xử lý thông báo SePay](https://github.com/thanhhau15112000-dev/GocSetUp/blob/5a378b44544a0c1ea407f2d561b6019a764de862/src/server/payments.js) |

## Khoảng trống so với yêu cầu

Biểu mẫu trả hàng hiện lưu lý do và ghi chú ở cấp đơn, chưa ghi món và số lượng khách muốn trả. Bên cạnh đó, khi nhân viên quản trị chọn trạng thái `refunded`, handler chỉ cập nhật trạng thái hồ sơ mà không kèm bằng chứng chi tiền. Đây là hai phần cần bổ sung để demo được ca trả riêng con chuột trong đơn mua laptop.

[Handler gửi yêu cầu](https://github.com/thanhhau15112000-dev/GocSetUp/blob/5a378b44544a0c1ea407f2d561b6019a764de862/src/server/payments.js#L139-L163) · [Handler quản trị yêu cầu](https://github.com/thanhhau15112000-dev/GocSetUp/blob/5a378b44544a0c1ea407f2d561b6019a764de862/src/server/admin.js#L1152-L1172)

## Stack đề xuất cho agent

| Thành phần | Công nghệ đề xuất | Mục đích |
| --- | --- | --- |
| Dịch vụ agent | Python 3.12, một package trong `src/` | Nhận mã hồ sơ, gọi công cụ tra cứu và trả đề xuất theo định dạng thống nhất. Python đồng thời là môi trường chạy bộ kiểm thử cho lớp tích hợp agent. |
| Quản lý phụ thuộc | `uv`, `pyproject.toml` và `uv.lock` | Khai báo thư viện và khóa phiên bản để máy phát triển và môi trường kiểm thử cài cùng một bộ phụ thuộc. [Tài liệu uv](https://docs.astral.sh/uv/concepts/projects/sync/) |
| Kết nối công cụ | Model Context Protocol (MCP), SDK Python chính thức | Mỗi công cụ có đầu vào và kết quả được định nghĩa rõ, ví dụ tra hồ sơ, tóm tắt thanh toán, lấy điều khoản đổi trả. Dùng `stdio` khi chạy công cụ giả lập trên cùng máy; khi cần máy chủ công cụ dùng chung, xem xét Streamable HTTP có xác thực. [MCP Python SDK](https://py.sdk.modelcontextprotocol.io/) · [MCP Transports](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports) |
| Kiểm thử | pytest và dữ liệu đơn hàng giả lập | Kiểm tra kết quả trả về từ công cụ và cách agent xử lý dữ liệu thiếu. Bộ kiểm thử mô phỏng được các trạng thái đang xử lý, thành công và chưa rõ kết quả. [Tài liệu pytest](https://docs.pytest.org/en/stable/explanation/goodpractices.html) |

## Thanh toán và hoàn tiền qua SePay

Mã giao dịch website đang lưu lấy từ thông báo thanh toán của cổng thanh toán SePay. Trước khi gọi API hoàn tiền v2 cho một đơn thật, cần đối chiếu mã này với mã giao dịch mà API hoàn tiền yêu cầu. [Xử lý thông báo SePay trong DoanJS](https://github.com/thanhhau15112000-dev/GocSetUp/blob/5a378b44544a0c1ea407f2d561b6019a764de862/src/server/payments.js#L619-L680) · [API hoàn tiền theo giao dịch](https://developer.sepay.vn/vi/sepay-api/v2/hoan-tien/hoan-tien-giao-dich)

Quyền thu tiền qua SePay không đồng nghĩa với quyền chi hoàn qua API. Theo tài liệu SePay API v2, tính năng hoàn tiền hiện chỉ áp dụng cho tài khoản VietinBank doanh nghiệp đã được SePay bật quyền; môi trường thử nghiệm vẫn chạy được khi tài khoản thật chưa đủ điều kiện.

Nếu người bán đủ điều kiện, backend lưu mã thao tác chống gửi trùng và mã khoản hoàn SePay trả về để tra cứu đến khi có kết quả. Nếu chưa có quyền chi qua API, doanh nghiệp cần chốt cách chi khác và loại chứng từ dùng để cập nhật hồ sơ. [Tổng quan API hoàn tiền](https://developer.sepay.vn/en/sepay-api/v2/hoan-tien) · [Chống trùng và đối soát](https://developer.sepay.vn/vi/sepay-api/v2/hoan-tien/chong-trung-va-doi-soat)

## Model, runtime và Code Mode

Agent cần một model gọi được công cụ và trả kết quả theo cấu trúc mà website kiểm tra được. Đề xuất phải nêu món cần trả, số tiền dự kiến, căn cứ tính và phần còn thiếu. Model và SDK được chọn sau khi thử trên các hồ sơ có món dễ nhầm, dữ liệu thiếu và lịch sử hoàn một phần; phiên bản SDK được chốt khi cài được từ lockfile và chạy thông một lượt gọi MCP từ đầu đến cuối.

Gọi trực tiếp từng công cụ MCP là phương án cơ sở để so sánh. Với đơn có nhiều lần thanh toán và nhiều lần hoàn, Code Mode cho phép agent viết một đoạn mã gom các lượt tra cứu rồi chỉ trả về phần cần thiết. [Anthropic — Code execution with MCP](https://www.anthropic.com/research/code-execution-with-mcp)

Đoạn mã chạy trong môi trường cô lập, chỉ gọi được các công cụ đọc đã cấp và bị giới hạn thời gian, số lượt gọi và kích thước kết quả. Quyền gửi khoản hoàn và thông tin xác thực vẫn nằm ở backend. Code Mode chỉ được giữ trong thiết kế triển khai nếu phép đo tại [Nghiệm thu và demo](acceptance-and-demo.md#đánh-giá-đóng-góp-của-agent) cho thấy nó rút ngắn thời gian hoặc giảm chi phí mà không làm giảm độ đúng của đề xuất.

## Hạng mục cần xác minh trước khi triển khai

| Hạng mục | Nội dung cần xác minh |
| --- | --- |
| Dữ liệu đơn và thanh toán | Nơi lưu từng dòng hàng, giá sau khuyến mãi, tiền đã thu và trạng thái thanh toán. Kiểm tra trên một đơn đã thanh toán và một đơn thu tiền khi giao hàng nếu website hỗ trợ. |
| Mã giảm giá và giá thực trả | Website tính mã giảm giá trên tổng giỏ hàng; nếu mã không dùng chung với hàng đang giảm giá mà giỏ có món đang giảm giá, mã bị từ chối cho cả đơn. Khi thanh toán, website lưu giá từng món và tổng tiền sau giảm nhưng chưa lưu phần giảm theo mã của từng món. Để hoàn một phần, cần lưu thêm món nào được hưởng mã và được giảm bao nhiêu tại thời điểm mua. [Áp mã trong DoanJS](https://github.com/thanhhau15112000-dev/GocSetUp/blob/5a378b44544a0c1ea407f2d561b6019a764de862/src/server/sales.js#L162-L174) · [Tính giá và lưu đơn](https://github.com/thanhhau15112000-dev/GocSetUp/blob/5a378b44544a0c1ea407f2d561b6019a764de862/src/server/payments.js#L484-L542) |
| Phân quyền nhân viên | Vai trò nào tra đơn, kiểm hàng, duyệt số tiền và xác nhận đã chi; website đã có vai trò tương ứng hay cần bổ sung. |
| Cách chi hoàn trong demo | Dùng dịch vụ giả lập hay SePay. Nếu dùng SePay để chi thật, đối chiếu mã giao dịch và xác minh quyền hoàn tiền trên tài khoản người bán. Nếu dùng giả lập, ghi rõ kết quả giả lập trên màn hình vận hành và trong kịch bản demo. |
| Lưu trữ hồ sơ | Cách lưu hồ sơ, lịch sử thay đổi và phiên bản chính sách. |
| Thông số triển khai | Đường dẫn API, ánh xạ trạng thái, phiên bản SDK và model, chốt sau khi đọc mã nguồn và thử tích hợp với website. Các trường dữ liệu dự kiến nằm ở [Tích hợp website và agent](integration.md#hợp-đồng-dữ-liệu). |
