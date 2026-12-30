# Quy ước làm việc trong dự án Impossible

> Quy trình nghiệp vụ đang áp dụng là [business-baseline](docs/design/business-baseline.md). Chính sách trong `docs/business/` và `tools/refund_rules.py` theo bản D3, còn quy tắc tự duyệt đã bỏ.

Impossible là đồ án môn Chuyên đề Python của nhóm, về xử lý đổi trả và hoàn tiền cho cửa hàng bán lẻ đồ công nghệ. Module `refund_agent` chạy trên Odoo 19 Community, hướng tới việc AI hỗ trợ nhân viên tìm đơn, phân loại yêu cầu, tra chính sách và đề xuất số tiền hoàn. Khi thay đổi nghiệp vụ, đối chiếu yêu cầu trong [quy trình hoàn tiền](docs/refund-workflow.md), [nghiệm thu](docs/acceptance-and-demo.md) và [SRS](docs/requirements/srs.md).

## Công nghệ và phiên bản

Python 3.12, Odoo 19 Community, PostgreSQL 16, OpenAI hoặc Claude API (chốt sau POC), quản lý môi trường bằng `uv`, kiểm thử bằng `pytest` và bộ test của Odoo.

## Cấu trúc thư mục

- `odoo_addons/`: `refund_agent` (nghiệp vụ hoàn tiền), `gocsetup_demo` (cửa hàng mẫu), `itc_return_demo` (luồng trả hàng chạy thử).
- `src/impossible/`: package Python.
- `tools/`: `refund_rules.py` là bản tham chiếu của chính sách D3, kèm test `test_refund_rules_ref.py`; `gen_data.py` sinh dữ liệu mẫu; `import_odoo.py` nạp dữ liệu vào Odoo; `setup_demo_users.py` đồng bộ bộ 5 tài khoản demo cục bộ.
- `data/mau/`: dữ liệu mô phỏng dạng CSV, sinh bằng `tools/gen_data.py`, không sửa tay.
- `tests/`: test `pytest` cho phần không cần Odoo, tên file theo mẫu `test_*.py`.
- `docs/`: tài liệu theo nhóm requirements, business, research, design, planning, testing. Trước khi code, đọc SRS và [kiến trúc](docs/design/architecture.md).

## Lệnh thường dùng

- Cài phụ thuộc: `uv sync --locked`
- Sinh dữ liệu mẫu: `uv run python tools/gen_data.py`
- Kiểm tra trước khi push: `uv run python -m compileall -q src tests`, `uv run python -m mypy`, `uv run python -m pytest`, `uv build`
- Đồng bộ 5 tài khoản demo cục bộ (`khach.demo`, `cskh.demo`, `kho.demo`, `quanly.demo`, `ketoan.demo`, không gắn mật khẩu mặc định vào addon): `py -3.12 tools/setup_demo_users.py --db gocsetup_demo --admin-password <admin_pw> --demo-password <demo_pw> --cleanup-old` (thêm `--dry-run` để xem trước)
- Chạy Odoo và test addon bằng Docker: xem [README](README.md#chạy-odoo-19-cục-bộ)

## Mã nguồn Python

- Theo PEP 8 và hướng dẫn viết code của Odoo, thụt lề bằng 4 dấu cách. Dùng `snake_case` cho hàm, biến và module, `PascalCase` cho lớp, `UPPER_CASE` cho hằng số. Khai báo kiểu tham số và giá trị trả về cho các hàm công khai. Model mới đặt tên dạng `refund.*`.
- Tính tiền, kiểm quyền và đổi trạng thái hồ sơ chỉ viết bằng code Python cố định. Mô hình AI không được quyết định các việc này, không được duyệt hồ sơ và không được tạo chứng từ chi.
- Mọi công cụ của agent chạy bằng quyền của người dùng hiện tại, không dùng `sudo()`. Kiểm tra tham số trước khi gọi ORM.
- Khi thêm hoặc gỡ thư viện, cập nhật tệp khai báo phụ thuộc. Tách công cụ kiểm thử khỏi thư viện cần khi chạy.
- Với thay đổi liên quan đến tiền hoàn, kiểm tra cả đơn chưa thu tiền, trường hợp số tiền vượt số đã thu, và trường hợp bấm tạo chứng từ chi hai lần. Với thao tác chi hoàn, kiểm tra thêm tình huống gửi lại yêu cầu khi giao dịch trước chưa rõ kết quả. Khi đổi chính sách, sửa code trong `refund_agent`, cập nhật test và tài liệu liên quan.

## Bảo mật

- Không commit `.env`, API key, mật khẩu hay token. Biến môi trường mẫu nằm trong `.env.example`.
- Không đưa API key, số tài khoản ngân hàng, số điện thoại đầy đủ hay địa chỉ của khách vào prompt hoặc log.

## Git và kiểm tra thay đổi

- Nhánh `main` để phát hành, nhánh `staging` để làm việc. Nhánh tính năng đặt tên `feat/<mo-ta-ngan>`. Không dùng tên nhánh bắt đầu bằng `codex`.
- Trước khi commit, chạy `git status`, chỉ định từng đường dẫn khi dùng `git add`, rồi đọc `git diff --cached` để kiểm tra đúng nội dung sẽ commit. Giữ thông tin xác thực, tệp `.env` và môi trường ảo ngoài Git.
- Trước khi push thay đổi Python, chạy các bước kiểm tra ở trên. Khi một bước bắt buộc chưa chạy được hoặc còn chưa thống nhất nội dung hay nhánh đích, báo rõ và chờ thống nhất trước khi push.

## Quy tắc cho AI coding agent

- Lập kế hoạch trước, giữ đúng phạm vi việc được giao và giải thích thay đổi khi bàn giao.
- Không bịa model, field hay method của Odoo. Kiểm tra trong mã nguồn Odoo 19 trước khi dùng.
- Với yêu cầu phân tích hoặc review, chỉ đọc và báo cáo. Chỉ sửa mã khi có yêu cầu triển khai rõ ràng.
- Sửa code thì cập nhật test và tài liệu liên quan. Khi bàn giao, nêu hành vi đã kiểm tra, trường hợp lỗi đã xét và phần chưa xác minh.
