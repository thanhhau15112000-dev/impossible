# Thử chính sách và đánh giá hoàn tiền Q02–Q10

## Dành cho người trình diễn

1. Dùng cơ sở dữ liệu thử Odoo 19. Cài hoặc nâng cấp Refund Agent. Cấp nhóm **Hoàn tiền / Quản trị** cho người thiết lập chính sách. Tài khoản đọc đơn cần quyền đối với đơn và dòng bán gốc.
2. Vào **Trả hàng và hoàn tiền → Cấu hình → Nhập mẫu**. Nhập mã `GOCSETUP-V1`, dán toàn bộ [file mẫu](design/sample-policies.json) rồi chọn **Tạo bản nháp**. Kiểm tra 26 điều khoản, công ty, ngày áp dụng, kênh bán, sản phẩm và danh mục trước khi duyệt. Mẫu nhập luôn bắt đầu ở nháp dù dữ liệu nguồn ghi đã duyệt.
3. Ở thẻ Tham số, chỉnh số ngày, tỷ lệ phí, voucher, thời hạn bằng chứng và tách người duyệt với người chi. Các tham số bổ sung như hạn mức, phương thức và tần suất hiện nhập dưới dạng JSON. Nếu thay đổi tham số, cập nhật cả lời văn điều khoản trước khi duyệt.
4. Chọn **Tạo phiên bản kế tiếp**. Hệ thống tăng số phiên bản, liên kết bản trước và cảnh báo nếu có khoảng trống. Khi duyệt, hệ thống chặn trùng thời gian trên cùng phạm vi. Ngày bắt đầu được tính, mốc kết thúc bị loại trừ. Bản đã duyệt chỉ có thể ngừng, đơn trước thời điểm ngừng vẫn tra được. Nếu cần chuyển ngay, ngừng bản cũ rồi đặt mốc bắt đầu bản mới bằng thời điểm ngừng.
5. Theo quyết định #24, chọn công ty TechMart trên cùng Odoo rồi nhập `TECHMART-V1` (10 điều khoản, hạn hoàn 15 ngày). Dùng đơn thuộc đúng công ty. Hai mẫu giữ chung ngày hiệu lực. Khi một dòng bán khớp nhiều bản trong cùng công ty, dừng và báo quản lý.
6. Mở **Cấu hình → Lịch sử đánh giá** bằng tài khoản tiếp nhận, kiểm định, duyệt hoặc chi. Dữ liệu xuất hiện khi dịch vụ Ticket gọi đánh giá. Cài mới chưa có Ticket nên danh sách trống. Bài thử Odoo tạo hai đánh giá và tự hoàn tác sau khi kiểm tra.

## Ghép giao diện Ticket với tra cứu, kiểm hàng và thực thu

Khi ghép vào `staging`, giữ các phần đã có của từng nhánh. Hai tệp đăng ký chỉ được nhập những mô-đun thực sự có trong bản ghép.

| PR | Phần cần giữ |
|---|---|
| #32 · H05 | `order_source` trong `models/__init__.py`, `test_order_source` trong `tests/__init__.py` và liên kết dòng nhập trả |
| #19 · T02 | Tra đơn, lập Ticket nháp và hai bộ thử `test_order_lookup`, `test_order_to_ticket` |
| #30 · T04 | Kiểm quyền, xác minh, kết luận kho, thứ tự chuyển bước và `test_ticket_flow` |
| #31 · T01 | Danh sách, chi tiết, che tên trước xác minh và `test_ticket_views` |
| #16 · Q02–Q10 | Giữ `assessment`, `policy` cùng các mô hình Ticket và `test_policy` cùng `test_refund_case`, `test_setup` |

Sau khi ghép, nâng cấp Refund Agent và thử một đơn POS đã giao, thu đủ 400.000đ, hàng lỗi còn hạn hoàn.

1. Nhân viên tiếp nhận có quyền POS tra đơn và lập Ticket. Khi chưa xác minh, tên khách phải được che.
2. Ghi căn cứ, người và thời điểm xác minh. Chuyển qua Đã xác minh, Chờ nhận hàng trả. Kho bấm **Nhận hàng trả** để chuyển sang **Đã nhận hàng**, sau đó **Kiểm hàng** và ghi kết luận lỗi, thực nhận và đủ điều kiện đều là 1. Kiểm tra trạng thái **Đã kiểm hàng**. Với đơn Sales đã có phiếu nhập trả, gắn đúng dòng kho của Ticket để tránh tính trùng.
3. Nhân viên tiếp nhận bấm **Tính tiền hoàn** trên Ticket, xem kết quả 400.000đ và cấp duyệt Quản lý. Phương án đủ dữ liệu chuyển sang **Chờ khách xác nhận**.
4. Trên một Ticket thử tương đương ở bước **Đã kiểm hàng**, vào **Bồi thường và lịch sử**, thêm 200.000đ với lý do giao trễ rồi lưu và tính. Tiền hàng vẫn là 400.000đ, tổng nhận 600.000đ, trình Quản lý. Mở **Lịch sử đánh giá** để xem căn cứ. Ticket nhiều dòng tính chung theo D04, chặn nhập bồi thường khi chưa có cách phân bổ.
5. Trong bản mô phỏng `itc_return_demo`, nhân viên tiếp nhận bấm **Sửa bồi thường** trước khi chi, nhập số mới và lý do. Thử cả khi khách đã xác nhận và Quản lý đã duyệt. Ticket phải trở về **Đã kiểm hàng**, xóa hiệu lực của xác nhận và duyệt cũ, giữ lịch sử. Bấm **Tính tiền hoàn**, khách xác nhận lại và Quản lý duyệt lại nếu còn bồi thường. Đang xin hủy, đã ghi chi hoặc chờ đối soát thì chặn sửa.
6. Trước khi chi, Kế toán thấy tổng tiền, người nhận và người đã duyệt trên Ticket. Chi xong thì bấm vào mã chứng từ để mở, chỉ xem, không sửa. Đơn tại quầy cần thêm quyền POS của Odoo. Kế toán kiểm tra hai khoản trên cùng Ticket. Ví dụ hàng trả 2.439.000đ và bồi thường 200.000đ thì khách nhận 2.639.000đ. Chứng từ hoàn tại quầy hoặc hóa đơn giảm trừ trực tuyến chỉ ghi 2.439.000đ. Phiếu chi bồi thường riêng ghi 200.000đ, không gắn với dòng bán. Không có bồi thường thì không tạo phiếu phụ. Mất phản hồi thì đối soát đủ hai khoản, không chi lại.
7. [Kiểm thử C7 và D24](../odoo_addons/itc_return_demo/tests/test_compensation.py) dùng đơn bán mẫu của cả hai kênh để thử trả đủ, trả hai chiếc ở hai lần khác nhau, đổi ý có phí, sửa trước chi và đối soát. Đây là chứng từ mô phỏng trong Odoo. Không có lệnh chuyển khoản ra ngân hàng.

## Đầu vào và kết quả để ghép với nhóm

- **Q02 và Q10.** Dùng `get_policy(env["refund.policy"]._session(), ref, reason, purchased_at)` trong mã máy chủ. Bộ đọc kiểm tra dòng Sales hoặc POS, công ty hiện tại, ngày mua, sản phẩm và danh mục chính xác. Không tự chọn bản khi trùng. Bên gọi phải chặn đơn nháp, đơn hủy và đơn ngoài quyền trước khi xét. Không nhận hàm đọc từ khách hoặc AI.
- **Q03 và Q08.** Gọi `check_eligibility(ticket, order, policy, evaluated_at)`. Sales dùng ngày nhận và POS dùng ngày mua, tính theo ngày Việt Nam. Truyền lý do `defect`, `wrong_item`, `change_of_mind`, `not_as_described` hoặc mã tương ứng của mẫu. Dùng nhóm đặc thù `software_key`, `in_ear`, `wearable`, `account_device` nếu có. Kho cung cấp tình trạng kiểm, sai lệch, phụ kiện và hạn bảo hành đã xác minh. Trường `held_by_ticket` chỉ bao gồm số lượng đang giữ cho chính hồ sơ này. Q03 có thể đánh giá sơ bộ nhưng Q05 chờ kết quả kiểm và đủ số lượng.
- **Q05 và Q06.** Gọi `calculate_refund(ticket, order, policy, eligibility)` với cùng phiên bản. H05 cung cấp thực thu, số đã phân bổ cho dòng theo từng nguồn, lịch sử cả đã chi và đang giữ cùng tổng tương ứng. `unit_indices` là vị trí chiếc gốc bắt đầu từ 0. Với dòng lẻ đồng cần chỉ rõ vị trí khi trả từng phần. `retained_gift_value` dùng giá quà lịch sử, truyền None khi thiếu căn cứ. `extra_refund` là đề xuất bồi thường riêng chờ quản lý duyệt.
- **Nhóm ưu đãi.** Truyền `Promotion` từ số dư đã kiểm tra của cùng lần hưởng ưu đãi. Cung cấp giá hàng giữ trước giảm, ngưỡng, phần ưu đãi trên hàng giữ, đã thu hồi, thực trả cả nhóm, tiền đã dùng hoặc giữ, khấu trừ trước đó và danh sách dòng còn giữ. Khi trả hết nhóm, tiền hoàn bằng số dư sau các lần trả và phí. H10 cần khóa và đọc lại nhóm ngay trước duyệt và chi. Dịch vụ chỉ tính từ dữ liệu đã cung cấp.
- **Q07 và H04 (#25).** Khóa Ticket bằng `_lock_decision()`, kiểm quyền, đọc dữ liệu và gọi `env["refund.assessment"]._record_from_snapshots(ticket, order, cash_balance)` rồi `row._attach_to_case(case)` trong cùng giao dịch. Mỗi lần tính tạo bản mới. Trên Ticket, `current_assessment_id` trỏ bản hiện hành và `approved_assessment_id` trỏ bản đã duyệt. Chiều ngược lại, `refund.assessment.case_id` là số. Đánh giá mới bỏ duyệt cũ, thay đổi dữ liệu tăng phiên bản và bỏ cả hai liên kết. Giữ bản cũ và sự kiện để truy vết.
- **Duyệt (#21).** Sau khi kiểm khách đã xác nhận đúng bản và phương thức, T07 gọi `row._attach_to_case(case, approved=True)`. Nhóm Phê duyệt xét ca thường dưới ngưỡng. Nhóm Quản lý nghiệp vụ kế thừa quyền duyệt và xử lý ca từ ngưỡng, bồi thường hoặc cảnh báo yêu cầu quản lý. Quản trị cấu hình không tự có quyền duyệt. T09 gọi `case._check_payout_assessment(assessment_id, total)` và `payment_block()` trước khi ghi chi, cùng giao dịch khóa. Đã duyệt 400.000đ không cho chi 600.000đ. Các hàm này chưa thay thế giao diện xác nhận và quy trình chi của T07/T09.
- **D19 và D11c (#27).** Giữ riêng `reason` và `inspection` trong bằng chứng. Khách khai đổi ý nhưng kho thấy lỗi/giao sai, hoặc hai bên ghi nhận lỗi và giao sai khác nhau thì chuyển nhân viên xác minh. Kho chưa tái hiện lỗi thì giữ mở. Chưa được dùng phương án cũ. Sau xác minh, ghi nhận căn cứ, lập bản mới, xin xác nhận và duyệt lại.
- **Q09 và Q10.** [Quy tắc quyết toán](../odoo_addons/refund_agent/services/settlement.py) dùng `plan` để tính tổng nhận, cấp duyệt và phương thức đủ điều kiện. Số lần hoàn phải được H05 đếm theo khách đã xác minh trong kỳ chính sách. T04/T09 phải gọi `request_cancel` và lưu kết quả giữ chi ngay khi xác minh yêu cầu hủy. Gọi `payment_block` dưới cùng khóa với bước ghi bắt đầu chi. Nếu kết quả khác None thì dừng. Đã gửi lệnh thì tra giao dịch cũ. `release_hold` đòi quản lý, bản mới đã xác nhận lại và hàng còn ở kho. `dispute_target` chỉ hướng xử lý cùng mã hồ sơ gốc. `delete_after` tính hạn từ lúc đóng theo số ngày đã lưu lúc tạo bằng chứng.

## Hợp đồng hủy và duyệt lại theo PR #15

- **K07 (#26).** Ticket lưu `cancel_hold`, `cancel_version`, `previously_approved`, `refund_approver_id` và các liên kết đánh giá. Nhật ký `refund.event` giữ người thao tác, giờ, lý do, phiên bản và thay đổi. Trạng thái giao dịch, tình trạng giữ hàng, phí, tranh chấp, người nhận và xác nhận của khách phải lấy lại từ nguồn nghiệp vụ. Không nhận các cờ này từ trình duyệt hay AI.
- T04/T09 gọi riêng `case._apply_cancel_decision(action, reason=..., read_state=..., expected_version=...)`. Hàm khóa Ticket rồi mới gọi `read_state(case)` để bên tích hợp khóa chứng từ, giao dịch và dựng `SettlementState` theo dữ liệu mới nhất. `request` cần chủ đơn đã xác minh. `withdraw` cần chủ đơn đã xác minh hoặc quản lý, tăng phiên bản và bỏ duyệt. `release` cần quản lý và mã đánh giá khách xác nhận lấy từ T07. `reconcile` khi đã chi thành công chuyển hướng điều chỉnh D34. Kết quả thất bại không tự gỡ chặn. Chưa có luồng lưu chứng từ T09 trong nhánh này.
- **D31/D33 (#23).** T05 phải khóa dòng bán và đọc xem phần giữ còn tồn tại. Khi từ chối, gọi `release_on_rejection()` với tình trạng thực tế. Chỉ giải phóng phần còn giữ sau khi đã xử lý xong nghĩa vụ và xác minh chưa chi. T05 ghi giải phóng trong cùng giao dịch. Hàm quyết định không tự sửa tồn kho.
- **K05.** Gọi `request_cancel` với phiên bản hiện tại sau khi xác minh chủ đơn. Ghi `requested` ngay cả khi chờ đối soát. Chặn duyệt qua `approval_block` và chặn chi qua `payment_block`. Chỉ `finish_cancel` mới xét kết thúc. Sau duyệt bắt buộc là quản lý, đã xử lý hết hàng, vận chuyển, phí và không còn tranh chấp hoặc giao dịch chưa rõ. Bên gọi ghi trạng thái kết thúc và giải phóng số lượng đúng một lần.
- **K11.** Chủ đơn rút hoặc quản lý bác có lý do thì `reassess_cancel` chuyển sang `withdrawn_hold`. Tăng phiên bản Ticket, ghi xác nhận khách và duyệt lại theo T07. Chỉ sau khi đọc lại phê duyệt mới đã lưu thì quản lý mới được gọi `release_hold`. Không cấp quyền chi ngay khi duyệt. Truyền quyền từ phiên máy chủ. Khi chi đã thành công, chuyển sang xử lý điều chỉnh riêng.
- **C7.** Mọi bồi thường dương cần quản lý duyệt. Hoàn hàng 4.990.000đ cộng 20.000đ làm tổng 5.010.000đ vượt ngưỡng tiền mặt GocSetUp. Trần hoàn hàng vẫn là 4.990.000đ. T07 chịu trách nhiệm kiểm tra đúng cấp duyệt từ kết quả `plan`.

## Việc khách tự làm trên trang trả hàng (ITCP-96)

Trang `/my/returns` của `itc_return_demo`. Mỗi thao tác đều kiểm khách đang đăng nhập đúng là chủ Ticket.

| Việc | Cách hệ thống xử lý |
|---|---|
| Chọn cách trả | Tự mang đến cửa hàng hoặc GHN đến lấy. Chọn GHN thì bắt buộc đủ người gửi, số điện thoại Việt Nam và địa chỉ. Tiếp nhận thấy điền sẵn khi đặt vận đơn |
| Gửi thêm ảnh, video | Nhận khi Ticket đã tiếp nhận và chưa chi. Giới hạn 6 ảnh, 1 video, 80 MB tính trên cả Ticket |
| Xin hủy, hàng còn ở khách | Hủy ngay, phiếu nhập trả chưa nhận bị hủy theo |
| Xin hủy, cửa hàng đã giữ hàng hoặc vận đơn đang chạy | Ghi `requested`, chặn duyệt và chi. Kho vẫn nhận và kiểm hàng. Quản lý đồng ý (trả lại hàng rồi hủy) hoặc không đồng ý (tính lại, khách xác nhận, duyệt lại, Quản lý gỡ tạm dừng chi) |
| Xin hủy khi đang đối soát chi | Chỉ ghi nhận yêu cầu, chờ kết quả giao dịch |
| Khiếu nại | Trước khi chi, có lý do, tối đa 3 lần cho một Ticket. Ticket quay về Đã nhận hàng để kiểm lại. Hết 3 lần mà khách vẫn không đồng ý và nhận lại hàng thì Quản lý trả hàng rồi hủy Ticket |
| Gửi trùng | Bấm gửi hai lần chỉ ra một Ticket. Số lượng đang nằm trong Ticket chờ xử lý không chọn lại được trên trang khách |

Chưa làm: khiếu nại trên Ticket đã đóng mà chưa chi, ghi người nhận và phí khi giao lại hàng.

## Kiểm tra và phần chưa nghiệm thu

### Đợt kiểm tra #28 ngày 23/12/2026

Dùng [ma trận PR #20 tại e2837c0](https://github.com/thanhhau15112000-dev/impossible/blob/e2837c0/docs/testing/test-matrix.md) để đối chiếu. Kết quả dưới đây chỉ áp dụng cho bước đã thực hiện trên nhánh PR #16.

1. **SO001 · BLOCKED khi nghiệm thu toàn luồng.** Trên Odoo 19, dùng Ticket mẫu đã kiểm hàng. Tính và gắn đánh giá cho đúng dòng chuột, thu được 400.000đ, không thay đổi laptop. Chưa chứng minh tạo mới từ cổng khách, nhận hàng, xác nhận, duyệt, chi một lần và đóng trên cùng hồ sơ. Chờ T03–T07, T09 và luồng đóng hồ sơ. Chưa có chứng từ chi.
2. **Kiểm từng phần trong khi chờ tích hợp.** Dữ liệu thử trên SO001 được hoàn tác. Không tính các bước này là PASS toàn bộ ca P0/P1.

| Ca đối chiếu | Bằng chứng chạy được | Còn chờ |
|---|---|---|
| P0-05/06/07 | Python kiểm thực thu, đồng lẻ và trả B rồi A được 300.000đ rồi 600.000đ | Đối soát chứng từ và khóa nhóm ưu đãi thật |
| P0-10, #27 | SO001 thử hai chiều giao sai/lỗi và đổi ý gặp lỗi đều chờ xác minh, không có số tiền. D11c chặn phương án cũ trong kiểm thử Python | Kiểm kho và xác minh trên giao diện |
| P0-11, #25–26 | Odoo kiểm 400.000đ không dùng cho 600.000đ, giữ lịch sử khi đổi bản, rút hủy phải duyệt lại và gỡ giữ riêng | Hai phiên đồng thời, phản hồi chi muộn và điều chỉnh thực tế |
| P0-14, #21–24 | Hai công ty thử cùng ngày hiệu lực trả đúng hạn 7/15 ngày. SO001 mô phỏng ngày 7 hoàn, ngày 8 đổi. Kiểm ngưỡng duyệt ở cả hai bộ | Chi bồi thường và báo cáo liên kết |
| P1-04, #23 | Kiểm quyết định giữ khi chưa trả hàng, không cộng lại sau chi | T05 thực hiện giữ và giải phóng đúng một lần trên dòng gốc |

Khi SO001 thông suốt, chạy lại các ngoại lệ rồi ghi từng ca K01–K28 theo mẫu bằng chứng của Phong. Không đóng các ca còn BLOCKED.

### Phân công đề xuất #29

Quỳnh chuẩn bị hai công cụ chỉ đọc điều khoản và số tiền trên Ticket (ITCP-215/216), thông báo trạng thái (ITCP-196). Hậu nối Agent. Tân cung cấp chuyển trạng thái. Phong phụ trách kho, bằng chứng và điều phối nghiệm thu. Mỗi người kiểm thử phần mình và xử lý lỗi của phần đó. Email không phải xác nhận của khách. Giữ nguyên ước lượng và kết quả đã có. Việc chuyển người và lịch trên Jira cần nhóm thực hiện riêng.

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

## Thiếu món trong nhóm ưu đãi (ITCP-244)

Khi bản tính báo phải trả cả nhóm, Ticket có hai nút cho Tiếp nhận:

- **Thêm món còn thiếu**: chọn món khách mang tới. Ticket quay về chờ nhận hàng, có phiếu nhập trả bổ sung. Kho nhận, kiểm món thêm rồi Tiếp nhận tính lại cả Ticket.
- **Khách không trả đủ**: ghi lý do, không hoàn tiền. Người duyệt trả hàng đang giữ và đóng Ticket, giống Ticket bị từ chối.

Chưa làm: món đã có trong Ticket nhưng thiếu số lượng (ví dụ mua 2, mới trả 1) thì không tăng số lượng được, chọn **Khách không trả đủ** rồi tạo Ticket mới đủ số lượng. Món bổ sung sai sê-ri thì Kho không nhận.

## Quản lý duyệt và từ chối (ITCP-212)

- Quản lý duyệt mọi khoản hoàn.
- Ở bước **Chờ phê duyệt**, Quản lý có nút **Từ chối**, bắt buộc ghi lý do. Ticket về **Đã kiểm hàng**, không chi; Tiếp nhận chọn cách trả hàng rồi Quản lý đóng Ticket.
- Khi khách và Kho ghi khác nhau, Quản lý tự từ chối được, không cần quyền Tiếp nhận.
- Khách báo hỏng mà Kho không thấy lỗi: Quản lý có nút **Từ chối, không thấy lỗi** khi khách không bổ sung được bằng chứng. Phải ghi lý do, sau đó trả hàng rồi đóng như Ticket bị từ chối.
- Số lượng, số tiền hoặc cách hoàn đổi sau khi khách đồng ý: trang khách và Ticket hiện phương án cũ, mới (ITCP-235). Khách đồng ý lại thì mới duyệt được. Chưa gửi email.

## Việc cần làm theo vai (Hoạt động của Odoo)

Ticket đến lượt vai nào thì mỗi người thuộc vai đó (cùng công ty) có một "Xử lý Ticket hoàn tiền" ở biểu tượng hoạt động trên thanh trên cùng. Xong bước thì việc tự gỡ, không gửi email.

| Quy tắc | Cách làm |
| --- | --- |
| Ai được giao | Cùng nguồn với dòng "Đến lượt bạn / Đang chờ" trên màn hình Ticket |
| Lượt của khách, Ticket đóng hoặc hủy | Không giao ai |
| Chi hoàn | Bỏ người đã duyệt khoản đó |
| Nâng cấp | `-u refund_agent` (19.0.1.7.0 giao việc cho Ticket đang mở), addon cần thêm `mail` |
