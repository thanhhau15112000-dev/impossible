# Công nghệ sử dụng

Website bán đồ công nghệ đã có đơn hàng và tài khoản khách. Phần cần bổ sung là hồ sơ hoàn tiền trên website và dịch vụ agent trong repo `impossible`. Stack dưới đây là phương án triển khai. Framework và cơ sở dữ liệu của website sẽ được xác nhận khi đọc repo cũ.

## Thành phần và lý do chọn

| Thành phần | Công nghệ đề xuất | Dùng để làm gì |
| --- | --- | --- |
| Website bán hàng | Framework, cơ sở dữ liệu và cơ chế đăng nhập hiện có | Khách gửi yêu cầu từ trang đơn. Cửa hàng ghi kết quả kiểm hàng, nhân viên duyệt và khách xem tiến độ tại đây. Dùng lại dữ liệu đơn và tài khoản giúp đối chiếu đúng người, đúng món và đúng số tiền đã thu. |
| Dịch vụ agent | Python 3.12, một package trong `src/` | Nhận mã hồ sơ, gọi công cụ tra cứu và trả đề xuất theo định dạng thống nhất. Python cũng là môi trường chạy bộ kiểm thử cho lớp tích hợp agent. |
| Quản lý phụ thuộc | `uv`, `pyproject.toml` và `uv.lock` | Khai báo thư viện và khóa phiên bản để máy phát triển và môi trường kiểm thử cài cùng bộ phụ thuộc. [Tài liệu uv](https://docs.astral.sh/uv/concepts/projects/sync/) |
| Kết nối công cụ | Model Context Protocol (MCP), dùng SDK Python chính thức | Công cụ có đầu vào và kết quả được định nghĩa rõ cho từng việc, chẳng hạn tra hồ sơ, tóm tắt thanh toán hoặc lấy điều khoản đổi trả. Dùng `stdio` khi chạy công cụ giả lập cùng máy. Khi cần một máy chủ công cụ dùng chung, xem xét Streamable HTTP với xác thực. [MCP Python SDK](https://py.sdk.modelcontextprotocol.io/) · [MCP Transports](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports) |
| Thanh toán | Kênh xử lý thanh toán của website, kèm dịch vụ giả lập cho demo | Nơi thực hiện và xác nhận khoản hoàn. Dịch vụ giả lập cần mô phỏng được kết quả đang xử lý, thành công và chưa rõ kết quả để kiểm tra cách website cập nhật hồ sơ. |
| Kiểm thử | pytest và dữ liệu đơn hàng giả lập | Kiểm tra kết quả trả về từ công cụ, cách agent xử lý dữ liệu thiếu và việc website ghi nhận đúng khoản hoàn. Các ca kiểm tra nghiệp vụ nằm trong [Nghiệm thu và demo](acceptance-and-demo.md). [Tài liệu pytest](https://docs.pytest.org/en/stable/explanation/goodpractices.html) |

## Model, runtime và Code Mode

Agent cần một model có khả năng gọi công cụ và trả kết quả theo cấu trúc mà website kiểm tra được. Đề xuất phải nêu món cần trả, khoản dự kiến, căn cứ và phần còn thiếu. Chọn model và SDK sau khi thử trên các hồ sơ có món dễ nhầm, dữ liệu thiếu và lịch sử hoàn một phần. Chốt phiên bản SDK khi đã cài được từ lockfile và kiểm thử được một lượt gọi MCP từ đầu đến cuối.

Gọi từng công cụ MCP là phương án dùng để so sánh. Với một đơn có nhiều lần thanh toán và nhiều lần hoàn, Code Mode cho phép agent viết một đoạn mã để gom các lượt tra rồi trả về phần cần thiết. Mã chạy trong môi trường cô lập, chỉ gọi được công cụ đọc đã cấp và có giới hạn thời gian, số lượt gọi và kích thước kết quả. Quyền gửi khoản hoàn và thông tin xác thực nằm ở backend. Giữ Code Mode trong thiết kế triển khai khi phép thử cho thấy nó rút ngắn thời gian hoặc giảm chi phí mà vẫn giữ độ đúng của đề xuất. [Anthropic — Code execution with MCP](https://www.anthropic.com/research/code-execution-with-mcp)

## Cần xác nhận trước khi chốt

- **Website** — Framework, cơ sở dữ liệu, cách đăng nhập và nơi lưu quyền của nhân viên. Những thông tin này quyết định cách website gọi agent và kiểm quyền khi tra đơn.
- **Dữ liệu giao dịch** — Cách website lưu giá thực trả theo từng món, số tiền đã thu, các lần hoàn trước và khoản đang xử lý. Nếu thiếu giá thực trả của từng món, cần chốt quy tắc phân bổ giảm giá trước khi tính khoản hoàn một phần.
- **Cổng thanh toán** — Nhà cung cấp, cách gửi yêu cầu hoàn và cách tra cứu kết quả. Cần kiểm tra kênh đang dùng mới chốt được ánh xạ trạng thái và cách đối soát.
- **Triển khai** — Địa chỉ API, phiên bản SDK và model được chốt sau khi thử tích hợp với website. Xem các trường dữ liệu dự kiến trong [Tích hợp website và agent](integration.md).
