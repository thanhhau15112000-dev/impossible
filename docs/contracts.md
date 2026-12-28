# Hợp đồng dịch vụ hoàn tiền (H01)

[Handoff H01](handoff-h01.md) · [Kiến trúc](design/architecture.md) · [Mô hình dữ liệu](design/data-model.md) · [Nghiệm thu](acceptance-and-demo.md) · [8 công cụ agent](integration.md)

Tài liệu này hướng dẫn cách gọi các dịch vụ dùng chung giữa Hậu, Tân, Quỳnh và Phong. Định nghĩa kiểu dữ liệu, lỗi và chữ ký hàm nằm trực tiếp trong mã nguồn để tránh duy trì hai bản:

- Kiểu dữ liệu và lỗi: [contracts.py](../odoo_addons/refund_agent/services/contracts.py)
- Chữ ký hàm khung: [refund_services.py](../odoo_addons/refund_agent/services/refund_services.py)
- Bộ ca nghiệm thu: [test_refund_acceptance.py](../tests/test_refund_acceptance.py)
- Kiểm thử hợp đồng và dữ liệu mẫu: [test_contracts.py](../tests/test_contracts.py)

H05-A đọc đơn bằng phiên do Odoo tạo. `get_policy`, `check_eligibility` và `calculate_refund` đã có xử lý. Các hàm tra cứu, giữ số lượng và tạo khoản chi vẫn báo `NotImplementedError`. Xem [cách cung cấp dữ liệu Q02–Q10](refund-implementation.md). Các dịch vụ Python thuần chạy độc lập với Odoo.

## 1. Quy ước bắt buộc

- **Tiền tệ:** số nguyên VND (`int`), không dùng `float` hoặc `bool`.
- **Thời gian:** `datetime` có múi giờ UTC (`utcoffset() == 0`). Tách riêng các mốc:
  - `OrderSnapshot.purchased_at`: mốc mua (dùng cho POS).
  - `OrderSnapshot.received_at`: mốc giao/nhận hàng thành công (dùng cho Sales).
  - `TicketSnapshot.requested_at`: thời điểm khách gửi yêu cầu.
  - `evaluated_at` của `check_eligibility`: thời điểm xét duyệt.
- **Chưa biết khác 0 đồng:** dùng `AmountStatus` (`"known"`, `"unknown"`, `"not_applicable"`). Khi `"unknown"` hoặc `"not_applicable"`, trường số tiền phải là `None`. Chỉ đọc số tiền như giá trị thật khi `"known"`. Áp dụng tương tự cho lịch sử hoàn trên `OrderSnapshot`: `refund_history_status="unknown"` (`already_refunded_amount=None`, `pending_refund_amount=None`) khác với đã xác minh chưa hoàn lần nào (`refund_history_status="known"`, cả hai bằng `0`). Không đặt `refund_history_status="known"` khi có `RefundHistoryEntry` mang `amount_status="unknown"`.
- **Thiếu dữ liệu khác không đủ điều kiện:** `EligibilityResult` tách `status="missing_data"` (`eligible=None`) khỏi `status="ineligible"` (`eligible=False`).
- **Tình trạng khách khai, kiểm hàng và seal (D11c, D17):** `OrderLineData.product_category` lưu danh mục hàng. `TicketSnapshot` giữ `claimed_condition` và `claimed_seal_status` tách khỏi kết quả kho xác minh `inspection: InspectionResult | None` (`None` khi kho chưa kiểm). Dùng `SealStatus` để phân biệt hàng vốn không có seal (`"not_applicable"`) với chưa biết tình trạng seal (`"unknown"`), tách biệt khỏi `"intact"` và `"broken"`.
- **Lịch sử hoàn và phân bổ nguồn thu (H05 → Q05):** `PaymentEvidence.line_ref` cho phép một `source_key` phân bổ cho nhiều `OrderLineRef`. `RefundHistoryEntry` gắn từng khoản đã hoàn (`"refunded"`) hoặc đang giữ/chờ đối soát (`"pending"`, `"reconciling"`) với `payment_source_key` và `line_ref`, đồng thời tách `refund_amount` khỏi `extra_refund` (D24).
- **Phiếu nhập trả Sales (T06 → H05):** Khi kho nhận hàng, ghi số thực nhận và chọn dòng nhập đã hoàn tất ở `refund.case.line.return_move_id` (bước “Nhận hàng trả” của `itc_return_demo` tự ghi trường này). Chỉ gắn một Ticket cho mỗi dòng nhập, đúng công ty, dòng bán, sản phẩm và số lượng. Đơn vị đang giữ được tính trong `held_qty`, không cộng lại vào `returned_qty` khi phiếu nhập đã gắn với cùng Ticket. Không ghép theo số lượng. Ticket chưa chi đã ghi số thực nhận mà chưa gắn dòng nhập, trong khi dòng bán còn dòng nhập chưa thuộc Ticket nào, thì dừng để đối chiếu. Với chứng từ hoàn đã ghi sổ, gắn `refund_stock_move_id` qua nút “Gắn dòng nhập trả”. Nếu dữ liệu vượt số bán hoặc xung đột chứng từ, dừng để đối chiếu.
- **Đơn không đọc được trên cổng khách hàng:** Đơn làm `read_order_lines` ném `ValidationError` (khác VND, hoặc dữ liệu cần đối chiếu) hiện riêng trên `/my/returns` kèm câu báo liên hệ cửa hàng và không có biểu mẫu gửi yêu cầu. Các đơn và yêu cầu khác vẫn hiển thị. Câu lỗi chi tiết nằm trong log.
- **Trạng thái chi duy nhất (T09, D32):** `PayoutResult` chỉ dùng `status` (`"pending"`, `"reconciling"`, `"succeeded"`, `"failed"`); không có cờ `reconciling` riêng. Dùng `status == "reconciling"` để nhận biết giao dịch cần đối soát.
- **Nhận diện dòng đơn hàng:** luôn dùng `OrderLineRef(source, order_id, line_id)` với `source` là `"sales"` hoặc `"pos"`. Không dùng riêng `line_id` hoặc `product_code`.
- **Từ tính tiền đến lập phương án chi (Q05 → Q09).** `calculate_refund()` gắn `ticket_id`, `ticket_version`, `line_ref`, `policy_id` và `policy_version` vào mọi `RefundCalculation`. Truyền nguyên kết quả này cho `plan()`. Nếu thiếu trường định danh hoặc có giá trị khác với Ticket và chính sách đang xét, `plan()` trả cảnh báo `stale_context` và không đề xuất chi.
- **Trước khi chi.** `payment_block()` đối chiếu lại năm trường trên phương án chi. Nếu không khớp, hàm trả `stale_plan`. Khi gặp `stale_context` hoặc `stale_plan`, đọc lại dữ liệu và tính lại từ đầu. Không điền định danh hiện tại vào kết quả cũ.
- **Phiên và công ty:** lấy `SessionContext` từ phiên Odoo. Không tin danh tính, công ty hoặc quyền do prompt AI hay client tự truyền.
- **Chính sách lúc mua:** không hardcode ngưỡng ngày trả, tỷ lệ phí hoặc TTL của một cửa hàng vào lõi. Mọi tham số đến từ `PolicySnapshot`.

## 2. Danh sách dịch vụ và phân quyền

| Hàm | Bên phụ trách | Quyền | Đầu vào chính | Kết quả | Ghi chú |
| --- | --- | --- | --- | --- | --- |
| `read_order_lines` | Hậu · H05-A | Đọc | `session`, `source`, `order_id` | `tuple[OrderLineData, ...]` | Đọc từng dòng đơn hàng, thành tiền sau giảm giá (gồm thuế), số lượng đã trả và đang xử lý |
| `read_order_snapshot` | Hậu · H05 | Đọc | `session`, `source`, `order_id` | `OrderSnapshot` | Bổ sung `PaymentEvidence` (gắn `line_ref`), tổng thực thu và `refund_history` (`already_refunded_amount`, `pending_refund_amount`, `refund_history_status`) |
| `lookup_order` | Tân · T02 | Đọc | `session`, `query`, `matched_by` | `tuple[OrderLookupResult, ...]` | Che dữ liệu riêng khi chưa xác minh (D05); nhiều kết quả thì để người dùng chọn. `invoices` là các chứng từ của đơn (`InvoiceInfo`: mã, trạng thái nháp, đã vào sổ hoặc đã hủy, có phải phiếu hoàn tiền không), trống nếu đơn chưa có. Mã hóa đơn đã hủy và mã phiếu hoàn tiền gõ đủ vẫn dẫn về đơn gốc, giao diện ghi rõ loại và trạng thái. Lấy phiên từ `env["refund.order.lookup"]._lookup_session()`, phiên khác bị từ chối. Chỉ tìm ở nguồn (Sales, POS) người dùng có quyền xem |
| `get_policy` | Quỳnh · Q02 | Đọc | `session`, `line_ref`, `reason_code`, `purchased_at` | `PolicySnapshot` | Báo `missing_data` khi không xác định được bản lúc mua |
| `check_eligibility` | Quỳnh · Q03 | Python thuần | `ticket`, `order`, `policy`, `evaluated_at` | `EligibilityResult` | Không chạm ORM; trả từng `CriterionResult` theo D27 |
| `calculate_refund` | Quỳnh · Q05 | Python thuần | `ticket`, `order`, `policy`, `eligibility` | `RefundCalculation` | Chỉ tính; tách `extra_refund` (D24); ghi `missing_items` khi D21a yêu cầu trả cả nhóm |
| `reserve_quantity` | Tân · T05 | Ghi | `session`, `ticket_id`, `expected_version`, `line_ref`, `quantity` | `ReservationResult` | Khóa dòng đơn hàng trong cùng giao dịch (D31) |
| `create_payout` | Tân · T09 | Ghi | `session`, `ticket_id`, `expected_version`, `assessment_id`, `request_key`, `refund_method`, `extra_refund` | `PayoutResult` | Chỉ tạo chứng từ chi mô phỏng cho đề xuất đã duyệt; chống trùng theo `request_key` và đề xuất |

## 3. Lỗi và hành vi bắt buộc khi xử lý

Các lớp lỗi được định nghĩa tại [contracts.py](../odoo_addons/refund_agent/services/contracts.py).

| Lỗi / Tình huống | Hành vi yêu cầu |
| --- | --- |
| `PermissionDeniedError` | Từ chối ngay khi thiếu quyền, khác công ty hoặc khác chủ đơn. Không lộ thông tin bản ghi ngoài quyền. |
| `NotFoundError` | Không tìm thấy bản ghi trong phạm vi được phép xem. |
| `ValidationError` | Sai kiểu tiền (không phải `int` VND), `datetime` thiếu UTC, lệch `amount_status` với `None`, hoặc tham số không hợp lệ. |
| `StaleVersionError` | `expected_version` không khớp `version` hiện tại của Ticket. Không ghi đè, không dùng đề xuất cũ; yêu cầu đọc và tính lại. |
| `ReconciliationRequiredError` | Lần chi trước chưa rõ kết quả hoặc đang đối soát (`status == "reconciling"`). Giữ nguyên trạng thái chờ đối soát và số lượng đang xử lý; khi gửi lại yêu cầu lúc chưa rõ kết quả phải tra cứu giao dịch cũ theo D32, cấm tạo khoản chi thứ hai kể cả khi đổi `request_key`. |
| Thiếu dữ liệu hoặc căn cứ thu | Không ném lỗi giả định thành 0 đồng. Trả `amount_status="unknown"`, `refund_amount=None` (hoặc `status="missing_data"`) kèm danh sách `missing_data`. |

## 4. Công cụ agent và driver nghiệm thu

### Công cụ agent (Hậu · H06, H08)

Giữ nguyên tên và giới hạn của 8 công cụ trong [docs/integration.md](integration.md). Hai công cụ ghi chỉ chạy sau khi người có quyền xác nhận đúng nội dung xem trước.

| Nhóm | Tên công cụ | Giới hạn |
| --- | --- | --- |
| Đọc | `tim_don_hang`, `doc_ho_so`, `tra_chinh_sach`, `tinh_de_xuat`, `goi_y_thay_the`, `doc_bao_cao` | Chỉ đọc theo quyền phiên Odoo; không ghi dữ liệu |
| Ghi có xác nhận | `tao_nhap_ho_so`, `lap_phieu_nhan_tra` | Cần mã xác nhận gắn với người dùng, nội dung xem trước và mã yêu cầu chống trùng |

Agent không có công cụ xác nhận nhập kho, duyệt hoàn tiền, chuyển tiền hoặc đánh dấu đã chi.

### Driver kiểm thử nghiệm thu (Phong · P03)

Giữ nguyên giao diện `run_case(initial, actions) -> list[dict[str, object]]` trong [test_refund_acceptance.py](../tests/test_refund_acceptance.py). H01 chưa tạo `tests/refund_driver.py` giả; bộ ca nghiệp vụ vẫn ở trạng thái `SKIPPED` cho tới khi P03 nối dịch vụ thật.

## 5. Ví dụ xuyên suốt (dữ liệu minh họa)

Dữ liệu dưới đây trùng khớp với bộ mẫu trong [test_contracts.py](../tests/test_contracts.py) để các thành viên thử cách gọi mà không phải chờ logic thật. Kết quả ví dụ chỉ minh họa hợp đồng, không phải đầu ra đã chạy từ nghiệp vụ.

- **Đơn Sales:** `OrderLineRef(source="sales", order_id=1, line_id=7)` — danh mục `"mouse"`, mua `2`, đang xử lý `1`, đã trả `0`, đã xác minh thu `800_000` VND (`collected_status="known"`), đã xác minh chưa hoàn lần nào (`refund_history_status="known"`, `already_refunded_amount=0`, `pending_refund_amount=0`).
- **Đơn POS trùng ID dòng:** `OrderLineRef(source="pos", order_id=1, line_id=7)` — mua `1`, đang xử lý `0`, đã trả `0`, đã xác minh thu `320_000` VND (`amount_status="known"`).
- Hai khóa này phải khác nhau khi so sánh và khi làm khóa tra cứu trong `dict`.
- Các ca biên bổ sung trong [test_contracts.py](../tests/test_contracts.py): hồ sơ gửi ngày thứ 7 / xét ngày thứ 10 khi kho chưa kiểm (`inspection=None`), đơn thu `1_000_000` đã hoàn `600_000` (kèm bồi thường riêng `50_000`), khoản đang chờ đối soát, một nguồn thu phân bổ cho hai dòng đơn hàng, và kiểm tra `PayoutResult` chỉ dùng `status`.

```python
from datetime import UTC, datetime

from refund_agent.services import (
    OrderLineRef,
    SessionContext,
    calculate_refund,
    check_eligibility,
    create_payout,
    get_policy,
    lookup_order,
    read_order_lines,
    read_order_snapshot,
    reserve_quantity,
)

session = SessionContext(
    user_id=10,
    company_id=1,
    is_authenticated=True,
    permissions=frozenset({"refund.read", "refund.reserve", "refund.payout"}),
)
sales_line_7 = OrderLineRef(source="sales", order_id=1, line_id=7)
pos_line_7 = OrderLineRef(source="pos", order_id=1, line_id=7)
assert sales_line_7 != pos_line_7

# Trong Odoo, dùng phiên của nhân viên hiện tại để đọc đơn.
# Trong Odoo dùng session = env["refund.policy"]._session() khi tra chính sách.
# Dữ liệu đơn và Ticket phải lấy từ bên gọi đã kiểm quyền.
# lookup_order(session, "SO001", "order_code")
# session = self.env["refund.order.source"]._session()
# lines = read_order_lines(session, "sales", 1)
# order = read_order_snapshot(session, "sales", 1)
# policy = get_policy(env["refund.policy"]._session(), sales_line_7, "defect", order.purchased_at)
# eligibility = check_eligibility(ticket, order, policy, datetime(2026, 12, 21, tzinfo=UTC))
# calc = calculate_refund(ticket, order, policy, eligibility)
# reserve_quantity(session, ticket.ticket_id, ticket.version, sales_line_7, 1)
# create_payout(session, ticket.ticket_id, ticket.version, 1, "req-001", "bank_transfer")
```

## 6. Thay đổi contract

Khi thay đổi bất kỳ kiểu dữ liệu, tên hàm, tham số hoặc hành vi lỗi nào trong `services/`, cập nhật đồng thời bên gọi, dữ liệu mẫu, `tests/test_contracts.py` và tài liệu này trong cùng một PR.
