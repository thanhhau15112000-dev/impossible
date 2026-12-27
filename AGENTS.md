# Quy ước làm việc trong dự án Impossible

> Khi viết code hoặc sửa nghiệp vụ, dùng [AGENTS.md](https://github.com/thanhhau15112000-dev/impossible/blob/staging/AGENTS.md) và [quy trình nghiệp vụ](https://github.com/thanhhau15112000-dev/impossible/blob/staging/docs/design/business-baseline.md) trên nhánh `staging`. Chính sách trong `docs/business/` và `tools/refund_rules.py` ở nhánh `main` theo bản D3, còn quy tắc tự duyệt đã bỏ.

Impossible là đồ án môn Chuyên đề Python của nhóm, về xử lý đổi trả và hoàn tiền cho cửa hàng bán lẻ đồ công nghệ. Nhóm dự kiến xây module `refund_agent` trên Odoo 19 Community để AI hỗ trợ nhân viên tìm đơn, phân loại yêu cầu, tra chính sách và đề xuất số tiền hoàn. Khi thay đổi nghiệp vụ, đối chiếu với [chính sách đổi trả](docs/business/chinh-sach-doi-tra.md), [quy trình xử lý](docs/business/refund-workflow.md) và [SRS](docs/requirements/srs.md).

## Công nghệ và phiên bản

Python 3.12, Odoo 19 Community, PostgreSQL 17, OpenAI hoặc Claude API (chốt sau POC), quản lý môi trường bằng `uv`, kiểm thử bằng `pytest` và bộ test của Odoo.

## Cấu trúc thư mục

- `odoo_addons/refund_agent/`: đường dẫn dự kiến của module Odoo (models, views, controllers, security, tests).
- `tools/`: `refund_rules.py` là bản tham chiếu của chính sách; `gen_data.py` sinh dữ liệu mẫu; `import_odoo.py` nạp dữ liệu vào Odoo.
- `data/mau/`: dữ liệu mô phỏng dạng CSV, sinh bằng `tools/gen_data.py`, không sửa tay.
- `tests/`: test `pytest` cho phần không cần Odoo.
- `docs/`: tài liệu theo nhóm requirements, business, research, design, planning, testing. Trước khi code, đọc SRS và [kiến trúc](docs/design/architecture.md).

## Lệnh thường dùng

- Sinh dữ liệu mẫu: `uv run python tools/gen_data.py`
- Test quy tắc sau khi cài `pytest` theo README: `python -m pytest tests -q`

Các lệnh dưới đây dùng khi đã thiết lập Odoo, `odoo.conf` và module theo kế hoạch Sprint 1.

- Chạy Odoo: `python odoo/odoo-bin -c odoo.conf --addons-path=odoo/addons,odoo_addons`
- Test module: `python odoo/odoo-bin -c odoo.conf -d test_db -i refund_agent --test-enable --stop-after-init`

## Mã nguồn Python

- Theo PEP 8 và hướng dẫn viết code của Odoo, thụt lề bằng 4 dấu cách. Dùng `snake_case` cho hàm, biến và module, `PascalCase` cho lớp, `UPPER_CASE` cho hằng số. Khai báo kiểu tham số và giá trị trả về cho các hàm công khai. Model mới đặt tên dạng `refund.*`.
- Tính tiền, kiểm quyền và đổi trạng thái hồ sơ chỉ viết bằng code Python cố định. Mô hình AI không được quyết định các việc này, không được duyệt hồ sơ và không được tạo chứng từ chi.
- Mọi công cụ của agent chạy bằng quyền của người dùng hiện tại, không dùng `sudo()`. Kiểm tra tham số trước khi gọi ORM.
- Khi thêm hoặc gỡ thư viện, cập nhật tệp khai báo phụ thuộc. Tách công cụ kiểm thử khỏi thư viện cần khi chạy.
- Với thay đổi liên quan đến tiền hoàn, kiểm tra cả đơn chưa thu tiền, trường hợp số tiền vượt số đã thu, và trường hợp bấm tạo chứng từ chi hai lần. Khi đổi chính sách, sửa `tools/refund_rules.py`, chạy lại `gen_data.py` rồi cập nhật tài liệu chính sách.

## Bảo mật

- Không commit `.env`, API key, mật khẩu hay token. Biến môi trường mẫu nằm trong `.env.example`.
- Không đưa API key, số tài khoản ngân hàng, số điện thoại đầy đủ hay địa chỉ của khách vào prompt hoặc log.

## Git và kiểm tra thay đổi

- Nhánh `main` để phát hành, nhánh `staging` để làm việc. Nhánh tính năng đặt tên `feat/<mo-ta-ngan>`. Không dùng tên nhánh bắt đầu bằng `codex`.
- Trước khi commit, chạy `git status`, chỉ định từng đường dẫn khi dùng `git add`, rồi đọc `git diff --cached` để kiểm tra đúng nội dung sẽ commit. Giữ thông tin xác thực, tệp `.env` và môi trường ảo ngoài Git.
- Trước khi push thay đổi Python, chạy toàn bộ test. Khi một bước bắt buộc chưa chạy được hoặc còn chưa thống nhất nội dung hay nhánh đích, báo rõ và chờ thống nhất trước khi push.

## Quy tắc cho AI coding agent

- Lập kế hoạch trước, giữ đúng phạm vi việc được giao và giải thích thay đổi khi bàn giao.
- Không bịa model, field hay method của Odoo. Kiểm tra trong mã nguồn Odoo 19 trước khi dùng.
- Với yêu cầu phân tích hoặc review, chỉ đọc và báo cáo. Chỉ sửa mã khi có yêu cầu triển khai rõ ràng.
- Sửa code thì cập nhật test và tài liệu liên quan. Khi bàn giao, nêu hành vi đã kiểm tra, trường hợp lỗi đã xét và phần chưa xác minh.
