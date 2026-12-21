# Quy trình phát triển (H01)

[Handoff H01](handoff-h01.md) · [Hợp đồng dịch vụ](contracts.md) · [Nghiệm thu](acceptance-and-demo.md) · [README](../README.md)

Tài liệu này mô tả quy trình làm việc từ lúc nhận task Jira đến khi kiểm tra tích hợp và đóng task.

## 1. Cấu trúc repo

```text
src/impossible/                 # Khung CLI Python hiện có (python -m impossible)
odoo_addons/
  refund_agent/                 # Addon nghiệp vụ dùng chung trên Odoo 19 Community
    __init__.py                 # Khởi tạo addon (tối thiểu ở H01)
    __manifest__.py             # Manifest Odoo 19 tối thiểu (H02 cập nhật thêm)
    services/                   # Hợp đồng dữ liệu, lỗi và dịch vụ Python thuần
tests/
  test_cli.py                   # Kiểm thử CLI hiện có
  test_contracts.py             # Kiểm thử hợp đồng dữ liệu và chữ ký hàm H01
  test_refund_acceptance.py     # Bộ ca nghiệm thu P0-01..P1-04 (chờ refund_driver.py ở P03)
docs/                           # Đặc tả, hợp đồng, quy trình phát triển và handoff
.github/workflows/ci.yml        # Pipeline CI Python 3.12 và Odoo 19
```

### Vai trò các thư mục bên trong `odoo_addons/refund_agent/`

Chỉ tạo thư mục/file khi thực sự có mã sử dụng; không tạo sẵn thư mục rỗng.

| Thư mục | Vai trò | Ghi chú phân công |
| --- | --- | --- |
| `services/` | Kiểu dữ liệu dùng chung, lỗi, logic kiểm tra điều kiện và tính tiền Python thuần | H01 tạo khung; Q02/Q03/Q05/H05/T02/T05/T09 triển khai |
| `models/` | Các model `refund.*` và mở rộng cần thiết trên ORM Odoo | H04 phụ trách model Ticket và lịch sử |
| `controllers/` | Điểm vào portal và HTTP có kiểm quyền theo phiên | Tạo khi có luồng portal/API cụ thể |
| `views/` | Giao diện biểu mẫu, danh sách, dashboard và portal | H02 phụ trách menu; các task UI bổ sung sau |
| `security/` | Nhóm quyền, `ir.model.access.csv` và record rules | H02 phụ trách nhóm quyền |
| `tests/` | Kiểm thử Odoo (`TransactionCase` / `HttpCase`) chạy qua `--test-tags /refund_agent` | Bổ sung theo từng task chạm ORM/quyền |

## 2. Cài môi trường Python

Cần Python 3.12 và `uv`. Chạy từ thư mục gốc repo:

```powershell
uv sync --locked
uv run --locked python -m impossible --help
```

Phần môi trường Docker và chạy Odoo 19 cục bộ dẫn tới [README](../README.md) sau khi H02 bổ sung hướng dẫn.

## 3. Luồng làm việc từ Jira đến Done

Ví dụ với **Q05** ([ITCP-159](https://thanhtanto1208.atlassian.net/browse/ITCP-159)):

1. **Nhận task:** chuyển Jira sang **In Progress**.
2. **Tạo nhánh từ `staging`:** luôn cập nhật `staging` trước khi tách nhánh. Dùng tiền tố `feat/<mo-ta-ngan>`, ví dụ `feat/q05-refund-calculation`. Cấm đặt tên nhánh bắt đầu bằng `codex`.
3. **Đọc contract:** kiểm tra [docs/contracts.md](contracts.md), [services/contracts.py](../odoo_addons/refund_agent/services/contracts.py) và [services/refund_services.py](../odoo_addons/refund_agent/services/refund_services.py).
4. **Dùng dữ liệu giả:** tái sử dụng ví dụ Sales/POS dòng số 7 trong [tests/test_contracts.py](../tests/test_contracts.py) và các ca nghiệp vụ trong [tests/test_refund_acceptance.py](../tests/test_refund_acceptance.py). Không dùng dữ liệu khách thật.
5. **Triển khai và viết test:** giữ đúng chữ ký hàm và quy ước VND nguyên, UTC, `None` khác `0`. Viết kiểm thử cho cả trường hợp biên, thiếu dữ liệu và thiếu quyền.
6. **Chạy kiểm tra local:**
   ```powershell
   uv sync --locked
   uv run --locked python -m compileall -q src tests odoo_addons/refund_agent
   uv run --locked python -m mypy src tests odoo_addons/refund_agent/services
   uv run --locked python -m pytest -q -ra --strict-markers
   ```
   Cấu hình `[tool.mypy]` trong [pyproject.toml](../pyproject.toml) hiện chỉ quét `src` và `tests`, nên cần truyền thêm `odoo_addons/refund_agent/services` khi kiểm tra cục bộ.
7. **Commit đúng file:** chạy `git status`, chỉ định từng đường dẫn với `git add <file>`, đọc lại `git diff --cached`. Không commit `.env`, thông tin xác thực hoặc môi trường ảo.
8. **Mở PR vào `staging`:** chuyển Jira sang **In Review**. Mô tả rõ phạm vi thay đổi, kết quả các lệnh kiểm tra và những ca còn `SKIPPED` hoặc chưa chạy (ví dụ thiếu Odoo cục bộ).
9. **Chờ CI và review:**
   - CI ([ci.yml](../.github/workflows/ci.yml)) chạy job `Python 3.12`.
   - Khi có `odoo_addons/refund_agent/` hoặc `odoo_addons/gocsetup_demo/`, CI tự bật job `Odoo 19` để kiểm tra manifest và cài độc lập addon trên PostgreSQL 16. Không tắt job để bỏ qua lỗi.
   - Cần CI xanh và ít nhất một thành viên khác approve.
10. **Merge và kiểm tra tích hợp:** sau khi merge vào `staging`, xác nhận luồng liên quan chạy ổn cùng các phần đã merge. Dọn nhánh công việc đã merge. Chuyển Jira sang **Done**.

## 4. Thay đổi contract

Mỗi khi thay đổi schema dữ liệu, tên hàm, tham số hoặc hành vi lỗi trong `odoo_addons/refund_agent/services/`:

- Nêu rõ lý do và tác động trong mô tả PR.
- Cập nhật đồng bộ bên gọi, dữ liệu mẫu, `tests/test_contracts.py` và [docs/contracts.md](contracts.md) trong cùng một PR.
- Báo các thành viên bị ảnh hưởng (Hậu, Tân, Quỳnh, Phong) review trước khi merge.

## 5. Điều kiện hoàn thành (Definition of Done)

- [ ] Code tuân thủ PEP 8, có type hint đầy đủ cho hàm công khai và đáp ứng hợp đồng tại [docs/contracts.md](contracts.md).
- [ ] Có test cho luồng chính và các trường hợp lỗi/biên trong phạm vi task.
- [ ] `compileall`, `mypy` (gồm `odoo_addons/refund_agent/services`) và `pytest` chạy đạt; ghi rõ các test bị `SKIPPED`.
- [ ] Không để lọt file tạm, bí mật, hoặc thay đổi ngoài phạm vi task.
- [ ] PR vào `staging` được ít nhất một thành viên khác duyệt và CI xanh.
- [ ] Nếu thay đổi liên quan cài đặt/model/view Odoo, đã xác minh job CI `Odoo 19` cài độc lập thành công.
- [ ] Đã kiểm tra tích hợp sau khi merge và cập nhật trạng thái Jira.
