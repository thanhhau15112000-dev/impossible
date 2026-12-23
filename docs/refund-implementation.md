# Thử chính sách và đánh giá hoàn tiền Q02–Q10

## Dành cho người trình diễn

1. Dùng cơ sở dữ liệu thử Odoo 19. Cài hoặc nâng cấp Refund Agent. Cấp nhóm **Hoàn tiền / Quản trị** cho người thiết lập chính sách. Tài khoản đọc đơn cần quyền đối với đơn và dòng bán gốc.
2. Vào **Trả hàng và hoàn tiền → Nhập mẫu**. Nhập mã `GOCSETUP-V1`, dán toàn bộ [file mẫu](design/sample-policies.json) rồi chọn **Tạo bản nháp**. Kiểm tra 26 điều khoản, công ty, ngày áp dụng, kênh bán, sản phẩm và danh mục trước khi duyệt. Mẫu nhập luôn bắt đầu ở nháp dù dữ liệu nguồn ghi đã duyệt.
3. Ở thẻ Tham số, chỉnh số ngày, tỷ lệ phí, voucher, thời hạn bằng chứng và tách người duyệt với người chi. Các tham số bổ sung như hạn mức, phương thức và tần suất hiện nhập dưới dạng JSON. Nếu thay đổi tham số, cập nhật cả lời văn điều khoản trước khi duyệt.
4. Sao chép bản để tạo phiên bản tiếp theo, đặt số phiên bản mới và khoảng hiệu lực không trùng. Ngày bắt đầu được tính, mốc kết thúc bị loại trừ. Bản đã duyệt chỉ có thể ngừng, đơn trước thời điểm ngừng vẫn tra được. Nếu cần chuyển ngay, ngừng bản cũ rồi đặt mốc bắt đầu bản mới bằng thời điểm ngừng.
5. Dùng `TECHMART-V1` trong cơ sở dữ liệu hoặc công ty thử khác, hoặc giới hạn phạm vi để không trùng. Kỳ vọng 10 điều khoản và hạn hoàn 15 ngày thay vì 7 ngày. Nếu cả hai cùng khớp, hệ thống yêu cầu quản lý xác minh.
6. Mở **Lịch sử đánh giá** bằng tài khoản tiếp nhận, kiểm định, duyệt hoặc chi. Dữ liệu xuất hiện khi dịch vụ Ticket gọi đánh giá. Cài mới chưa có Ticket nên danh sách trống. Bài thử Odoo tạo hai đánh giá và tự hoàn tác sau khi kiểm tra.

## Đầu vào và kết quả để ghép với nhóm

- **Q02 và Q10.** Dùng `get_policy(env["refund.policy"]._session(), ref, reason, purchased_at)` trong mã máy chủ. Bộ đọc kiểm tra dòng Sales hoặc POS, công ty hiện tại, ngày mua, sản phẩm và danh mục chính xác. Không tự chọn bản khi trùng. Bên gọi phải chặn đơn nháp, đơn hủy và đơn ngoài quyền trước khi xét. Không nhận hàm đọc từ khách hoặc AI.
- **Q03 và Q08.** Gọi `check_eligibility(ticket, order, policy, evaluated_at)`. Sales dùng ngày nhận và POS dùng ngày mua, tính theo ngày Việt Nam. Truyền lý do `defect`, `wrong_item`, `change_of_mind`, `not_as_described` hoặc mã tương ứng của mẫu. Dùng nhóm đặc thù `software_key`, `in_ear`, `wearable`, `account_device` nếu có. Kho cung cấp tình trạng kiểm, sai lệch, phụ kiện và hạn bảo hành đã xác minh. Trường `held_by_ticket` chỉ bao gồm số lượng đang giữ cho chính hồ sơ này. Q03 có thể đánh giá sơ bộ nhưng Q05 chờ kết quả kiểm và đủ số lượng.
- **Q05 và Q06.** Gọi `calculate_refund(ticket, order, policy, eligibility)` với cùng phiên bản. H05 cung cấp thực thu, số đã phân bổ cho dòng theo từng nguồn, lịch sử cả đã chi và đang giữ cùng tổng tương ứng. `unit_indices` là vị trí chiếc gốc bắt đầu từ 0. Với dòng lẻ đồng cần chỉ rõ vị trí khi trả từng phần. `retained_gift_value` dùng giá quà lịch sử, truyền None khi thiếu căn cứ. `extra_refund` là đề xuất bồi thường riêng chờ quản lý duyệt.
- **Nhóm ưu đãi.** Truyền `Promotion` từ số dư đã kiểm tra của cùng lần hưởng ưu đãi. Cung cấp giá hàng giữ trước giảm, ngưỡng, phần ưu đãi trên hàng giữ, đã thu hồi, thực trả cả nhóm, tiền đã dùng hoặc giữ, khấu trừ trước đó và danh sách dòng còn giữ. Khi trả hết nhóm, tiền hoàn bằng số dư sau các lần trả và phí. H10 cần khóa và đọc lại nhóm ngay trước duyệt và chi. Dịch vụ chỉ tính từ dữ liệu đã cung cấp.
- **Q07.** Sau khi kiểm quyền trên hồ sơ, dịch vụ Ticket gọi `env["refund.assessment"]._record_from_snapshots(ticket, order, cash_balance)`. Luôn tính lại trên máy chủ, lưu bản riêng cho từng lần. Không cấp quyền tạo, sửa hay xóa qua biểu mẫu. Khi H04 có `refund.case`, gọi `row._attach_to_case(case)` dưới khóa để trỏ bản hiện hành. Chỉ gọi với `approved=True` tại T07 sau khi xác nhận khách, kiểm tra cấp duyệt và phiên bản. Hiện mã hồ sơ được lưu dạng số, chưa có liên kết cơ sở dữ liệu với H04.
- **Q09 và Q10.** [Quy tắc quyết toán](../odoo_addons/refund_agent/services/settlement.py) dùng `plan` để tính tổng nhận, cấp duyệt và phương thức đủ điều kiện. Số lần hoàn phải được H05 đếm theo khách đã xác minh trong kỳ chính sách. T04/T09 phải gọi `request_cancel` và lưu kết quả giữ chi ngay khi xác minh yêu cầu hủy. Gọi `payment_block` dưới cùng khóa với bước ghi bắt đầu chi. Nếu kết quả khác None thì dừng. Đã gửi lệnh thì tra giao dịch cũ. `release_hold` đòi quản lý, bản mới đã xác nhận lại và hàng còn ở kho. `dispute_target` chỉ hướng xử lý cùng mã hồ sơ gốc. `delete_after` tính hạn từ lúc đóng theo số ngày đã lưu lúc tạo bằng chứng.

## Hợp đồng hủy và duyệt lại theo PR #15

- **K07.** H04 lưu `cancel_hold` (mặc định `none`), `cancel_version` và dấu vết `previously_approved`. T04, T07, T09, T10 và H10 phải khóa `refund.case` trước khi đọc hoặc ghi yêu cầu hủy, rồi khóa `refund.payout` và giao dịch TXN theo thứ tự đó. Đọc lại dữ liệu và ghi quyết định trong cùng giao dịch. Khi chưa có chứng từ, khóa hồ sơ vẫn bắt buộc. Hàm Python thuần không tự giữ khóa.
- **K05.** Gọi `request_cancel` với phiên bản hiện tại sau khi xác minh chủ đơn. Ghi `requested` ngay cả khi chờ đối soát. Chặn duyệt qua `approval_block` và chặn chi qua `payment_block`. Chỉ `finish_cancel` mới xét kết thúc. Sau duyệt bắt buộc là quản lý, đã xử lý hết hàng, vận chuyển, phí và không còn tranh chấp hoặc giao dịch chưa rõ. Bên gọi ghi trạng thái kết thúc và giải phóng số lượng đúng một lần.
- **K11.** Chủ đơn rút hoặc quản lý bác có lý do thì `reassess_cancel` chuyển sang `withdrawn_hold`. Tăng phiên bản Ticket, ghi xác nhận khách và duyệt lại theo T07. Chỉ sau khi đọc lại phê duyệt mới đã lưu thì quản lý mới được gọi `release_hold`. Không cấp quyền chi ngay khi duyệt. Truyền quyền từ phiên máy chủ. Khi chi đã thành công, chuyển sang xử lý điều chỉnh riêng.
- **C7.** Mọi bồi thường dương cần quản lý duyệt. Hoàn hàng 4.990.000đ cộng 20.000đ làm tổng 5.010.000đ vượt ngưỡng tiền mặt GocSetUp. Trần hoàn hàng vẫn là 4.990.000đ. T07 chịu trách nhiệm kiểm tra đúng cấp duyệt từ kết quả `plan`.

## Kiểm tra và phần chưa nghiệm thu

```powershell
uv sync --locked
uv run --locked python -m pytest -q -ra --strict-markers
uv run --locked python -m mypy src tests odoo_addons/refund_agent/services
docker compose run --rm odoo odoo -d refund_test -i refund_agent --test-tags /refund_agent --stop-after-init
docker compose run --rm odoo odoo -d refund_test -u refund_agent --test-tags /refund_agent --stop-after-init
```

- [40 ca gốc và chênh lệch](q05-comparison.md) dùng bảng tính tay Q04. TM-01–07 nằm trong bài đối chứng, TM-08 kiểm voucher, TM-09 kiểm tần suất và TM-10 kiểm phiên bản. [Các phép thử tiền](../tests/test_refund_money.py) bao phủ quy tắc AC-01–11 ở mức tính toán. Chưa thử đồng thời trên hai phiên hoặc kiểm ô chọn ngoài giao diện.
- [Kiểm tra quyết toán](../tests/test_settlement.py) và [điều kiện biên](../tests/test_policy_boundaries.py) thử các quyết định hủy, giữ chi, duyệt lại và tách vai trò. Các ca K01–K28 trong PR #15 còn cần chạy tích hợp. Chưa có lưu lệnh chi, đặt GHN, gửi thư, xóa tệp hay tạo yêu cầu điều chỉnh thật trong phần này.
- Bộ nghiệm thu chung vẫn chờ P03 nối `refund_driver.py`. Không suy ra số ca nghiệm thu đạt từ số bài pytest. Dùng bằng chứng từng ca khi bàn giao cho Phong.
