# Impossible · Trợ lý hoàn tiền cho Odoo 19 Community

Đồ án Chuyên đề Python. Khi khách trả riêng một món, nhân viên cần biết cửa hàng đã nhận gì, khách thực trả bao nhiêu và điều khoản nào áp dụng. Impossible tập hợp các căn cứ đó trong Ticket để người có quyền duyệt và xác nhận khoản chi mô phỏng.

**Đọc trước · [Impossible vận hành như thế nào?](docs/overview.md)** Theo dõi một yêu cầu trả chuột từ website GocSetUp đến khi kế toán xác nhận chi 400.000đ. Xem các màn hình, vai trò, tình huống ngoại lệ và phần thiết kế tương ứng.

**Hiện trạng.** Repo có khung Python, kiểm thử dòng lệnh và các tình huống nghiệm thu. Chưa có addon Odoo chạy được trên nhánh này. Các ca nghiệp vụ chờ cầu nối với ứng dụng. Tài liệu mô tả sản phẩm đích.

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
- **Odoo 19** chỉ khởi động PostgreSQL khi có addon. Kiểm tra cài độc lập, chạy test Odoo của addon nếu đã có. Khi đủ hai addon, kiểm tra thêm cài ghép và nâng cấp.
- **Nghiệp vụ** xem [cách chạy bộ ca hoàn tiền](docs/acceptance-and-demo.md#kiểm-thử-tự-động). Khi chưa có phần xử lý để gọi, pytest báo bỏ qua bộ này. Trạng thái CI thành công lúc đó chỉ xác nhận phần đã chạy.
