# Công nghệ sử dụng

Website bán hàng là Góc Setup, mã nguồn nằm tại repo GocSetUp. Hiện repo đã có trang đơn hàng, biểu mẫu yêu cầu trả hàng và màn hình quản trị để nhân viên cập nhật yêu cầu. Các đánh giá hiện trạng dưới đây đối chiếu theo commit `5a378b4` của repo này.

Tham khảo: [Website Góc Setup](https://goc-setup-store.thanhhau15112000.workers.dev) · [Repo GocSetUp (commit 5a378b4)](https://github.com/thanhhau15112000-dev/GocSetUp/tree/5a378b44544a0c1ea407f2d561b6019a764de862)

## Hiện trạng website

| Thành phần | Công nghệ hiện có | Phần dùng lại |
| --- | --- | --- |
| Website | JavaScript, Tailwind CSS; backend chạy trên Cloudflare Workers (production) và Node.js (local). | Trang **Đơn hàng của tôi**, biểu mẫu trả hàng và màn hình quản trị ([package.json](https://github.com/thanhhau15112000-dev/GocSetUp/blob/5a378b44544a0c1ea407f2d561b6019a764de862/package.json), [wrangler.jsonc](https://github.com/thanhhau15112000-dev/GocSetUp/blob/5a378b44544a0c1ea407f2d561b6019a764de862/wrangler.jsonc)). |
| Dữ liệu | PostgreSQL trên Supabase. | Bảng `payment_orders` lưu mã đơn, danh sách sản phẩm, tổng tiền và mã giao dịch thu ([schema đơn hàng](https://github.com/thanhhau15112000-dev/GocSetUp/blob/5a378b44544a0c1ea407f2d561b6019a764de862/supabase/migrations/20261110130316_initial_store_schema.sql#L35-L45)); bảng `customer_return_requests` lưu lý do, ghi chú và trạng thái yêu cầu theo đơn ([schema trả hàng](https://github.com/thanhhau15112000-dev/GocSetUp/blob/5a378b44544a0c1ea407f2d561b6019a764de862/supabase/migrations/20261114190000_add_customer_return_requests.sql)). |
| Thu tiền | Cổng thanh toán SePay (chuyển khoản). | Khi thanh toán, website gửi mã hóa đơn sang SePay; khi nhận IPN `ORDER_PAID` tại `/api/sepay/ipn`, backend lưu mã giao dịch thu vào đơn ([xử lý thanh toán SePay](https://github.com/thanhhau15112000-dev/GocSetUp/blob/5a378b44544a0c1ea407f2d561b6019a764de862/src/server/payments.js)). |

## Khoảng trống so với yêu cầu

Biểu mẫu trả hàng hiện chỉ lưu lý do và ghi chú ở cấp độ cả đơn ([handler gửi yêu cầu](https://github.com/thanhhau15112000-dev/GocSetUp/blob/5a378b44544a0c1ea407f2d561b6019a764de862/src/server/payments.js#L139-L163)), chưa ghi nhận riêng món hàng và số lượng khách muốn trả. Ở phía quản trị, khi nhân viên đổi trạng thái sang `refunded`, handler chỉ cập nhật trạng thái hồ sơ mà chưa lưu kèm bằng chứng chi tiền ([handler quản trị](https://github.com/thanhhau15112000-dev/GocSetUp/blob/5a378b44544a0c1ea407f2d561b6019a764de862/src/server/admin.js#L1152-L1172)). Đây là hai phần bắt buộc phải bổ sung để chạy được kịch bản trả riêng chuột trong đơn mua kèm laptop.

## Stack đề xuất cho agent

| Thành phần | Công nghệ đề xuất | Mục đích |
| --- | --- | --- |
| Dịch vụ agent | Python 3.12 (package trong `src/`). | Nhận mã hồ sơ, gọi công cụ tra cứu và trả đề xuất theo định dạng cố định; đồng thời dùng làm môi trường chạy kiểm thử tích hợp cho agent. |
| Quản lý dependency | `uv`, `pyproject.toml` và `uv.lock`. | Khai báo và khóa phiên bản thư viện để máy phát triển và môi trường kiểm thử cài cùng một bộ thư viện phụ thuộc ([tài liệu uv](https://docs.astral.sh/uv/concepts/projects/sync/)). |
| Kết nối công cụ | Model Context Protocol (MCP), SDK Python chính thức. | Định nghĩa rõ đầu vào/đầu ra cho từng công cụ tra hồ sơ, lịch sử thanh toán và chính sách. Dùng `stdio` khi chạy công cụ giả lập cục bộ; khi dùng máy chủ chung, xem xét Streamable HTTP có xác thực ([MCP Python SDK](https://py.sdk.modelcontextprotocol.io/), [MCP Transports](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports)). |
| Kiểm thử | `pytest` và dữ liệu đơn hàng giả lập. | Kiểm tra đầu ra của công cụ và cách agent xử lý khi thiếu dữ liệu; mô phỏng các trạng thái đang xử lý, thành công và chưa rõ kết quả ([tài liệu pytest](https://docs.pytest.org/en/stable/explanation/goodpractices.html)). |

## Thanh toán và hoàn tiền qua SePay

Mã giao dịch website đang lưu được lấy từ IPN thanh toán của SePay ([xử lý IPN trong GocSetUp](https://github.com/thanhhau15112000-dev/GocSetUp/blob/5a378b44544a0c1ea407f2d561b6019a764de862/src/server/payments.js#L619-L680)). Trước khi gọi [API hoàn tiền theo giao dịch v2](https://developer.sepay.vn/vi/sepay-api/v2/hoan-tien/hoan-tien-giao-dich) cho đơn thật, cần đối chiếu xem mã này có khớp với mã giao dịch mà API hoàn tiền yêu cầu hay không.

Quyền thu tiền qua SePay không mặc nhiên đi kèm quyền chi hoàn qua API. Theo tài liệu [Tổng quan API hoàn tiền](https://developer.sepay.vn/en/sepay-api/v2/hoan-tien), tính năng này hiện chỉ áp dụng cho tài khoản VietinBank doanh nghiệp đã được SePay bật quyền; môi trường sandbox vẫn chạy thử được khi tài khoản thật chưa đủ điều kiện.

Khi tài khoản người bán đủ điều kiện chi hoàn qua API, backend phải lưu idempotency key (mã chống gửi trùng) cùng mã khoản hoàn SePay trả về để tra cứu cho đến khi có kết quả cuối, theo hướng dẫn [Chống trùng và đối soát](https://developer.sepay.vn/vi/sepay-api/v2/hoan-tien/chong-trung-va-doi-soat). Nếu chưa có quyền chi qua API, doanh nghiệp cần chốt kênh chi thay thế và loại chứng từ dùng để cập nhật hồ sơ.

## Model, runtime và Code Mode

Agent cần một model hỗ trợ gọi công cụ (tool calling) và trả về định dạng có cấu trúc để website kiểm tra được. Đề xuất trả về phải nêu rõ món cần trả, số tiền dự kiến, căn cứ tính và thông tin còn thiếu. Việc chọn model và phiên bản SDK sẽ chốt sau khi chạy thử trên các hồ sơ dễ nhầm sản phẩm, thiếu dữ liệu hoặc đã hoàn một phần, đồng thời đảm bảo cài đặt sạch từ lockfile và chạy thông luồng MCP end-to-end.

Phương án gọi trực tiếp từng công cụ MCP đóng vai trò làm baseline để so sánh. Với các đơn có nhiều lần thanh toán và nhiều đợt hoàn tiền, `Code Mode` cho phép agent viết một đoạn mã gom nhiều lượt tra cứu rồi chỉ trả về phần dữ liệu cần thiết (tham khảo [Anthropic: Code execution with MCP](https://www.anthropic.com/research/code-execution-with-mcp)).

Đoạn mã chạy trong môi trường cô lập, chỉ gọi được các công cụ đọc đã cấp quyền và bị giới hạn thời gian chạy, số lượt gọi cũng như kích thước đầu ra. Quyền gửi lệnh chi và thông tin xác thực vẫn giữ hoàn toàn ở backend. `Code Mode` chỉ được đưa vào phương án triển khai nếu kết quả đo ở [Nghiệm thu và demo](acceptance-and-demo.md#đánh-giá-đóng-góp-của-agent) cho thấy nó rút ngắn thời gian hoặc giảm chi phí mà không làm giảm độ chính xác của đề xuất.

## Hạng mục cần xác minh trước khi triển khai

| Hạng mục | Nội dung cần xác minh |
| --- | --- |
| Dữ liệu đơn và thanh toán | Nơi lưu chi tiết từng dòng hàng, giá sau khuyến mãi, số tiền đã thu và trạng thái thanh toán; kiểm tra cả trên đơn đã thanh toán trước lẫn đơn thu tiền khi giao hàng (nếu có). |
| Mã giảm giá và giá thực trả | Website hiện áp mã giảm giá trên tổng giỏ (từ chối mã cho cả đơn nếu không dùng chung với hàng đang giảm giá) và mới lưu giá từng món cùng tổng tiền sau giảm, chưa lưu phần giảm phân bổ cho từng món ([áp mã trong GocSetUp](https://github.com/thanhhau15112000-dev/GocSetUp/blob/5a378b44544a0c1ea407f2d561b6019a764de862/src/server/sales.js#L162-L174), [tính giá và lưu đơn](https://github.com/thanhhau15112000-dev/GocSetUp/blob/5a378b44544a0c1ea407f2d561b6019a764de862/src/server/payments.js#L484-L542)). Cần bổ sung lưu vết món nào được hưởng mã và số tiền giảm tương ứng lúc mua để tính hoàn một phần. |
| Phân quyền nhân viên | Xác định vai trò nào được phép tra đơn, kiểm hàng, duyệt số tiền và xác nhận đã chi; đối chiếu xem website đã có sẵn các vai trò này hay phải tạo thêm. |
| Cách chi hoàn trong demo | Chốt dùng dịch vụ giả lập hay SePay. Nếu chi thật qua SePay, phải đối chiếu mã giao dịch và xác minh quyền hoàn tiền trên tài khoản người bán; nếu dùng giả lập, phải hiển thị rõ nhãn giả lập trên giao diện vận hành và trong kịch bản demo. |
| Lưu trữ hồ sơ | Cấu trúc bảng lưu hồ sơ hoàn tiền, lịch sử chỉnh sửa và version chính sách đổi trả. |
| Thông số triển khai | Đường dẫn API, bảng ánh xạ trạng thái, phiên bản SDK và model; chốt sau khi đọc thêm mã nguồn và thử tích hợp theo các trường ở [Tích hợp website và agent](integration.md#hợp-đồng-dữ-liệu). |
