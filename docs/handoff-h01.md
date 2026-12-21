# H01 · Bàn giao triển khai contract và quy trình phát triển

[ITCP-148](https://thanhtanto1208.atlassian.net/browse/ITCP-148) · Hậu phụ trách · `feat/h01-service-contracts` → `staging`

Mục tiêu là để Tân, Quỳnh và Phong cùng làm việc trên một ví dụ trả hàng mà không phải đợi nhau viết xong logic. Tài liệu này là kế hoạch triển khai. Tên hàm dưới đây là đề xuất để nhóm review.

## 1. Hai tài liệu đã chốt

- `docs/contracts.md` hướng dẫn cách gọi từng service. Ghi người phụ trách, đầu vào, kết quả, lỗi, quyền đọc hoặc ghi và một ví dụ chung. Liên kết tới định nghĩa kiểu và chữ ký hàm trong code để tránh duy trì hai bản.
- `docs/development.md` hướng dẫn từ lúc nhận Jira đến khi kiểm tra tích hợp. Bao gồm cấu trúc repo, cài môi trường Python, tạo nhánh, đọc contract, dùng dữ liệu giả, chạy test, commit, PR, CI, review, merge, thay đổi contract và điều kiện hoàn thành. Phần Docker dẫn tới [README](../README.md) khi H02 bổ sung hướng dẫn.

## 2. Triển khai theo một ví dụ xuyên suốt

Dùng một đơn Sales có dòng số 7, mua hai chiếc, một chiếc đang được giữ. Tạo thêm dòng POS cùng ID để kiểm tra không lấy nhầm nguồn. Dùng cùng bộ dữ liệu giả cho ví dụ trong docs và test. Kết quả giả chỉ minh họa cách gọi.

| Bên phụ trách | Hàm dự kiến | Dữ liệu bàn giao |
| --- | --- | --- |
| Hậu · H05-A, H05 | `read_order_lines`, `read_order_snapshot` | Nguồn và mã đơn → dòng bán, giá sau giảm, số lượng đã trả và đang giữ. Bản đầy đủ bổ sung căn cứ thanh toán. |
| Tân · T02 | `lookup_order` | Mã đơn, hóa đơn hoặc SĐT → danh sách khớp theo quyền. Nhiều kết quả thì để người dùng chọn. |
| Quỳnh · Q02, Q03 | `get_policy`, `check_eligibility` | Đơn, dòng bán, lý do và hồ sơ → chính sách lúc mua, kết quả kiểm điều kiện và căn cứ. |
| Quỳnh · Q05 | `calculate_refund` | Hồ sơ, dữ liệu đơn và chính sách → tiền hoàn, bồi thường riêng, căn cứ và dữ liệu thiếu. Chỉ tính. |
| Tân · T05, T09 | `reserve_quantity`, `create_payout` | Ticket và phiên bản → kết quả giữ hàng. Đề xuất đã duyệt và mã yêu cầu → trạng thái chứng từ chi mô phỏng. |
| Hậu · H06, H08 | Công cụ agent | Giữ tên và quyền của [8 công cụ](integration.md). Hai công cụ ghi cần xác nhận. Agent không duyệt hoặc chi. |
| Phong · P03 | `run_case(initial, actions)` | Giữ giao diện [bộ test hiện có](../tests/test_refund_acceptance.py). P03 nối dịch vụ thật. H01 chưa tạo driver giả. |

Đối chiếu [kiến trúc](design/architecture.md), [model và trường](design/data-model.md), [quy tắc nghiệp vụ](design/business-contract.md) và [điểm còn mở](design/business-open-decisions.md) trước khi chốt kiểu dữ liệu. Nếu thay đổi contract, cập nhật bên gọi, dữ liệu mẫu, test và docs trong cùng PR.

## 3. Khung code H01

1. Trong `odoo_addons/refund_agent/services/`, khai báo kiểu dữ liệu dùng chung bằng dataclass và lỗi cần dùng. Mỗi hàm có type hint, docstring và báo `NotImplementedError` khi chưa có logic. Giữ phần tính toán import được bằng Python thuần.
2. Quy ước tiền là số nguyên VND, thời gian UTC. Phân biệt chưa biết với 0 đồng, thiếu dữ liệu với không đủ điều kiện. Dùng nguồn và ID dòng để nhận diện dòng bán. Lấy quyền và công ty từ phiên Odoo.
3. Ghi rõ hành vi khi thiếu quyền, phiên bản Ticket đã cũ và lần chi trước chưa rõ kết quả. Không lộ dữ liệu, không dùng đề xuất cũ, không tạo khoản chi thứ hai. Các task nghiệp vụ triển khai và kiểm tra hành vi thật.
4. Mô tả vai trò của `models/`, `services/`, `controllers/`, `views/`, `security/`, `tests/`. Chỉ tạo file có sử dụng. H02 phụ trách Docker, menu và nhóm quyền. H04 phụ trách model Ticket và lịch sử.

**Điểm cần thống nhất với H02.** [CI](../.github/workflows/ci.yml#L58) bật job Odoo ngay khi có thư mục addon, sau đó [kiểm tra manifest và cài thật](../.github/workflows/ci.yml#L100). Đề xuất đưa `__init__.py` và `__manifest__.py` tối thiểu vào PR H01 theo phiên bản và phụ thuộc của [H02](https://thanhtanto1208.atlassian.net/browse/ITCP-89). Không tắt job để bỏ qua lỗi.

## 4. Pipeline và nghiệm thu

Ví dụ Q05 · Nhận ITCP-159 → In Progress → tạo `feat/q05-refund-calculation` từ staging → đọc contract → viết logic và test với dữ liệu mẫu → chạy kiểm tra local → commit đúng file → mở PR vào staging → In Review → CI xanh và ít nhất một thành viên khác duyệt → merge → kiểm tra tích hợp → Done.

- [ ] Thêm `tests/test_contracts.py` kiểm tra import, kiểu dữ liệu mẫu, phân biệt Sales/POS, `None`/0 và gọi từng hàm khung với đầu vào hợp lệ để xác nhận `NotImplementedError`.
- [ ] Chạy các lệnh dưới đây sau khi có khung code. Ghi kết quả thực tế và các test bị bỏ qua trong PR. Cấu hình mypy hiện chỉ quét `src` và `tests`, cần kiểm tra cả service mới.

  ```powershell
  uv sync --locked
  uv run --locked python -m compileall -q src tests odoo_addons/refund_agent
  uv run --locked python -m mypy src tests odoo_addons/refund_agent/services
  uv run --locked python -m pytest -q -ra --strict-markers
  ```

- [ ] Xác minh CI cài được addon độc lập. PR chỉ sửa tài liệu không chứng minh bước này.
- [ ] Tân xác nhận gọi được phần đọc đơn, Quỳnh xác nhận đủ dữ liệu để tính và Phong xác nhận ánh xạ được ca kiểm thử. Ghi nhận trên PR H01 trước khi bàn giao H02, H04, H05-A, Q02 và P03-A.
