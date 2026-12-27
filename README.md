# Impossible · Trợ lý hoàn tiền cho Odoo 19 Community

Đồ án Chuyên đề Python. Khi khách trả riêng một món, nhân viên cần biết cửa hàng đã nhận gì, khách thực trả bao nhiêu và điều khoản nào áp dụng. Impossible tập hợp các căn cứ đó trong Ticket để người có quyền duyệt và xác nhận khoản chi mô phỏng.

**Đọc trước · [Impossible vận hành như thế nào?](docs/overview.md)** Theo dõi một yêu cầu trả chuột từ website GocSetUp đến khi kế toán xác nhận chi 400.000đ. Xem các màn hình, vai trò, tình huống ngoại lệ và phần thiết kế tương ứng.

**Hiện trạng.** Addon `refund_agent` có quản lý phiên bản chính sách, nhập bản mẫu và xem lịch sử đánh giá. [Hướng dẫn Q02–Q10](docs/refund-implementation.md) mô tả cách thử và phần chờ tích hợp Ticket, nguồn thu, kho và chi mô phỏng. Xem [đối chiếu 40 tình huống](docs/q05-comparison.md).

## Chạy Odoo 19 cục bộ

Cài Docker Desktop hoặc Docker Engine có Compose v2. Mở PowerShell tại thư mục gốc của repo. Nếu đã có `.env`, giữ nguyên tệp và thêm các biến còn thiếu từ [.env.example](.env.example). Mật khẩu mẫu chỉ dùng cho máy cá nhân. Chọn mật khẩu trước khi khởi tạo PostgreSQL vì sửa `.env` sau đó không đổi mật khẩu trong database đã tạo.

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
docker compose up -d
docker compose ps
docker compose logs --tail 50 odoo
```

Mở [Odoo](http://localhost:8069), tạo database `impossible`, lưu mật khẩu quản lý database và thông tin đăng nhập quản trị viên. Nếu cổng 8069 đã được dùng, đổi `ODOO_PORT` trong `.env`, chạy lại `docker compose up -d` và mở cổng mới.

Vào **Apps**, tìm **Refund Agent** và chọn **Activate**. Nếu chưa thấy addon, bật chế độ nhà phát triển và chọn **Apps → Update Apps List**. Trong **Settings → Users & Companies → Groups**, tìm “Hoàn tiền” để kiểm tra các nhóm theo [D28](docs/design/business-baseline.md#L107). Có thể thêm cùng một nhân viên vào nhiều nhóm. Việc kiểm tra quyền khi thao tác sẽ được triển khai cùng từng chức năng.

### Cập nhật và kiểm thử addon

Odoo đọc trực tiếp mã trong `odoo_addons`. Khi sửa Python, chạy `docker compose restart odoo`. Khi đổi XML hoặc manifest, dừng tiến trình web trước khi nâng cấp. Thay `impossible` nếu đã chọn tên database khác. Chỉ chạy kiểm thử trên database thử nghiệm.

```powershell
docker compose stop odoo
docker compose run --rm odoo odoo -d impossible -u refund_agent --stop-after-init
docker compose run --rm odoo odoo -d impossible_test -i refund_agent --test-tags /refund_agent --stop-after-init
docker compose up -d
```

Lần kiểm thử tiếp theo trên `impossible_test`, đổi `-i` thành `-u`. Xem dòng tổng kết test trong log để kiểm tra số ca đã chạy và số lỗi.

Chạy `docker compose down` để dừng và giữ dữ liệu. Chạy lại bằng `docker compose up -d`. **Chỉ dùng `docker compose down -v` khi muốn xóa toàn bộ database và tệp Odoo trong các volume của môi trường này.**

**Tra cứu theo vai trò.** Xem [20 nhóm chính sách, xử lý yêu cầu hủy và 8 quyết định dùng cho demo](docs/design/refund-policies.md) cùng [demo khách xin hủy khi kế toán chuẩn bị chi và 28 ca kiểm tra](docs/policy-scenarios.md). Xem [quy trình ba vai trò và bảng bàn giao Jira](docs/design/business-handoff.md). Đây là đặc tả, chưa xác minh trên Odoo.

## Demo tích hợp

Dự kiến cài `gocsetup_demo` để dựng cửa hàng mẫu trên Odoo, sau đó cài `refund_agent` để thêm chức năng trả hàng. Module hoàn tiền phải chạy được cả trên Odoo chưa cài cửa hàng mẫu. Xem [ranh giới hai addon](docs/design/architecture.md#hai-addon) và [ca kiểm tra tích hợp](docs/acceptance-and-demo.md#kiểm-tra-hai-addon).

## Sáu phần của đặc tả

| Phần | Đọc khi cần |
| --- | --- |
| [01 · Định hướng và phạm vi](docs/design/design-direction.md) | Chọn việc bắt buộc, giới hạn công sức và phần để sau |
| [02 · Quy trình nghiệp vụ](docs/design/business-baseline.md) | Theo một Ticket từ lúc khách hỏi đến khi đóng |
| [03 · Kiến trúc](docs/design/architecture.md) | Hiểu luồng dữ liệu, quyền và tích hợp |
| [04 · Mô hình dữ liệu](docs/design/data-model.md) | Xác định nguồn dữ liệu, quan hệ và ràng buộc |
| [05 · Agent và công cụ](docs/integration.md) | Biết agent được đọc, tính và ghi gì |
| [06 · Nghiệm thu và demo](docs/acceptance-and-demo.md) | Chọn kịch bản, kết quả mong đợi và bằng chứng |

## Chạy khung ứng dụng

Cài `uv` và Python 3.12, sau đó chạy từ thư mục gốc của repo.

```sh
uv sync --locked
uv run --locked python -m impossible --help
uv run --locked python -m pytest
```

Lệnh `--help` hiển thị trợ giúp. Xem [các ca nghiệm thu](docs/acceptance-and-demo.md) để phân biệt kiểm tra tự động và demo nghiệp vụ.

## CI kiểm tra gì?

GitHub Actions chạy trên PR và push vào `staging` hoặc `main`. Thay đổi chỉ liên quan tài liệu, báo cáo hoặc skill được bỏ qua. Có thể chạy thủ công. Lượt mới thay thế lượt đang chạy trên cùng PR.

- **Python 3.12** dùng cache theo `uv.lock`, kiểm tra biên dịch, kiểu, pytest và chạy wheel trong môi trường sạch.
- **Odoo 19** kiểm tra cài đặt, kiểm thử và nâng cấp từng addon độc lập. Khi đủ hai addon, CI kiểm tra thêm cài ghép và nâng cấp cùng nhau.
- **Nghiệp vụ** xem [cách chạy bộ ca hoàn tiền](docs/acceptance-and-demo.md#kiểm-thử-tự-động). Khi chưa có phần xử lý để gọi, pytest báo bỏ qua bộ này. Trạng thái CI thành công lúc đó chỉ xác nhận phần đã chạy.
