# Kiểm tra chính sách theo vai trò

[Chính sách và quyền](design/refund-policies.md) · [Nghiệm thu chung](acceptance-and-demo.md) · [61 tình huống gốc](design/sample-policies-and-cases.md)

Các ca K01–K28 là kịch bản kiểm tra bổ sung. Kết quả đã chạy cho ba quyết định được ghi riêng bên dưới. Các bước giữ chi theo [quyết định C6](design/refund-policies.md#chot). Mỗi ca dùng bản sao độc lập, chi mô phỏng. Ghi mã ca, người thử, kết quả thực tế, bằng chứng đã che dữ liệu riêng và việc còn vướng. Nếu không đủ chức năng, ghi “chưa chạy”.

## Quy tắc áp dụng và ca nghiệm thu

[SRS đang review ở PR #33](https://github.com/thanhhau15112000-dev/impossible/pull/33) mô tả cấp duyệt tại FR7, BR13 và thứ tự xét quyền lợi tại FR12. Áp dụng các quy tắc dưới đây cho Jira và bản demo. Phạm vi tại BR8 được xác định riêng theo công ty của đơn hàng. Kết quả kiểm thử từng vai trò được ghi riêng.

| Phạm vi | Quy tắc | Cách kiểm tra |
|---|---|---|
| [#21](https://github.com/thanhhau15112000-dev/impossible/issues/21) · [ITCP-234](https://thanhtanto1208.atlassian.net/browse/ITCP-234) | Chỉ duyệt đúng phương án khách đã xác nhận. Chặn người thiếu quyền, kể cả gọi trực tiếp. Từ chối phải có lý do. Lưu người và thời điểm. | Quản lý duyệt được mọi khoản, gồm 400.000đ, 5.000.000đ và ca có bồi thường. Vai khác không duyệt, không từ chối được. |
| [#22](https://github.com/thanhhau15112000-dev/impossible/issues/22) · [ITCP-163](https://thanhtanto1208.atlassian.net/browse/ITCP-163) | Dùng hạn lúc mua. Hết hạn hoàn thì kiểm tra quyền lợi còn lại. Thiếu dữ liệu hoặc lời khách khác kết luận kho thì chờ xác minh. | Lỗi nhà sản xuất quá hạn hoàn thì xét đổi trước, hết hạn đổi mới xét bảo hành. Hết bảo hành thì báo giá sửa. Nếu nhiều phương án hợp lệ, khách chọn. Thử ngày 7/8 và 30/31 tại GocSetUp, ngày 15/16 và 45/46 tại TechMart. Thử hàng lỗi ngày 10 tại GocSetUp (đổi) và TechMart (hoàn). Ngày 40, GocSetUp xét bảo hành nếu còn hạn, TechMart vẫn xét đổi. |
| [#24](https://github.com/thanhhau15112000-dev/impossible/issues/24) · [ITCP-171](https://thanhtanto1208.atlassian.net/browse/ITCP-171) | Mỗi dòng đơn khớp đúng một chính sách tại ngày mua. Không khớp hoặc trùng thì dừng xác minh. | [Nạp hai mẫu ở hai công ty](design/sample-policies-and-cases.md) trên cùng Odoo, giữ ngày hiệu lực gốc. Thử từng công ty và cố tình nạp trùng phạm vi trong một công ty. Không dùng chính sách công ty khác. |

### Kết quả đối chiếu ba quyết định

Đã chạy trên Odoo 19 cục bộ với hai công ty và đơn thử riêng cho mỗi công ty. Dùng ngày nhận hàng làm ngày 0, giả định hàng lỗi nhà sản xuất và còn bảo hành trừ khi ghi khác. Các mốc tiền được thử bằng cách thay đổi giá trị đầu vào cho bước xét cấp duyệt. Hai dòng #21 ghi kết quả trước ngày 30/12/2026, khi còn cấp Trưởng ca. Nay Quản lý duyệt mọi khoản.

| Kiểm tra | GocSetUp | TechMart |
|---|---|---|
| #21 · Hồ sơ thường 400.000đ và dưới ngưỡng 1đ | Trưởng ca đến 4.999.999đ | Trưởng ca đến 1.999.999đ |
| #21 · Đúng ngưỡng hoặc cộng 1đ bồi thường vào 400.000đ | Quản lý ở cả hai ca | Quản lý ở cả hai ca |
| #22 · Ngày cuối và ngày kế tiếp | Ngày 7 hoàn, 8 và 30 đổi, 31 bảo hành | Ngày 15 hoàn, 16 và 45 đổi, 46 bảo hành |
| #22 · Ngày 10 và 40 | Đổi rồi bảo hành. Ngày 40 hết bảo hành thì báo giá sửa, chưa rõ hạn thì chờ xác minh | Hoàn rồi đổi |
| #24 · Chỉ chọn một công ty, sau đó thử duyệt bản trùng phạm vi | Chỉ thấy GOCSETUP-V1 đã duyệt, bản trùng bị chặn | Chỉ thấy TECHMART-V1 đã duyệt, bản trùng bị chặn |

Đã chạy 81 bài trong ba tệp [phân quyền](https://github.com/thanhhau15112000-dev/impossible/blob/bffa127/tests/test_settlement.py), [thời hạn](https://github.com/thanhhau15112000-dev/impossible/blob/bffa127/tests/test_policy_boundaries.py) và [ca mẫu](https://github.com/thanhhau15112000-dev/impossible/blob/bffa127/tests/test_refund_cases.py), tất cả đều đạt. Kết quả xác nhận quy tắc xử lý. Thao tác bấm duyệt theo từng tài khoản T07 và màn hình khách chọn giữa nhiều phương án vẫn cần thử riêng.

**Cần chạy trên Ticket thật** và ghi bằng chứng tại [#28](https://github.com/thanhhau15112000-dev/impossible/issues/28) cho hai tình huống sau.

- #23 · ITCP-171. Từ chối khi kho giữ hàng, thử tạo hồ sơ trùng sê-ri phải bị chặn. Bàn giao và xử lý hết nghĩa vụ khi chưa chi, đóng hai lần chỉ giải phóng một lần. Đóng sau chi không phục hồi quyền hoàn.
- #27 · Giữ riêng lời khách và kết luận kho. Nếu một bên báo lỗi và bên kia báo giao sai, hoặc khách đổi ý nhưng kho thấy lỗi hay giao sai, nhân viên xác minh và đánh giá lại. Chưa xác minh thì chặn tính phí, đề xuất tiền và dùng phương án cũ. Chưa tái hiện lỗi theo D11c thì giữ hồ sơ mở.

## Demo chính với mentor

Trước khi demo, mở SO001 và kiểm tra mã chuột trên dòng bán. Dùng đúng số thực trả của bộ dữ liệu đang mở.

| Bộ dữ liệu | Dòng được trả | Món giữ nguyên | Hoàn khi lỗi nhà sản xuất, đủ điều kiện | Nếu bồi thường thêm 200.000đ |
|---|---|---|---|---|
| [Odoo cài mới từ staging](../odoo_addons/gocsetup_demo/tests/test_setup.py) | GS-09 | Bàn GS-13 | 890.000đ − 50.000đ = **840.000đ** | 1.040.000đ |
| [Ca tính tay RC01](design/sample-policies-and-cases.md) | SP02 | Laptop | 450.000đ − 50.000đ = **400.000đ** | 600.000đ |

Mọi ca đều trình Quản lý. Ở Sprint 1 có thể đối chiếu hai bộ chính sách, cách xét hạn và bản đánh giá. Phần sau là kịch bản nghiệm thu liên nhóm khi đã có thao tác duyệt, hủy và chi.

Kho đã nhận và kiểm đúng một chuột, khách đã đồng ý số tiền hoàn theo dòng tương ứng, người có quyền đã duyệt. Mở hai phiên riêng của khách và kế toán, giữ nguyên màn hình kế toán sau khi mở.

| Người thực hiện | Thao tác | Bằng chứng cần nhìn thấy |
|---|---|---|
| Kế toán | Mở đề nghị chi, chưa xác nhận | Đề nghị khớp số tiền theo bảng, chưa có giao dịch thực hiện |
| Khách | Xin hủy vì muốn lấy lại chuột | Có giờ tiếp nhận, chưa báo hủy xong |
| Kế toán | Bấm chi từ màn hình đã mở trước đó | Lệnh bị từ chối, số lần gửi tiền vẫn bằng 0, hồ sơ chỉ rõ ai đang xử lý |
| Quản lý | Đồng ý cho hủy, thử kết thúc trước khi kho trả hàng | Hồ sơ còn mở. Chuột chưa được tính là có thể yêu cầu trả lần nữa |
| Kho và khách | Bàn giao đúng chuột và phụ kiện, xác nhận nhận lại | Có biên bản, không phát sinh lần nhập kho thứ hai |
| Nhân viên tiếp nhận | Thử kết thúc hủy sau khi đã bàn giao và xử lý xong phí | Hệ thống từ chối, vẫn chặn chi và chưa giải phóng số lượng |
| Quản lý | Xác nhận chưa chi, hoàn tất hủy rồi thử gửi lại thao tác | Một lần giải phóng số lượng, không còn lệnh được chi, không xuất hiện giao dịch 0đ. Món còn lại giữ nguyên |

Đảo thứ tự bằng cách cho kế toán bắt đầu chuyển trước, giả lập mất phản hồi, rồi khách xin hủy. Lúc này cần chứng minh **không tạo lần chi thứ hai**, thay vì đòi số lượt chi bằng 0. Kiểm tra riêng hai kết quả ở K09 và K10.

## Ca kiểm tra bổ sung

| Mã | Tình huống và người thử | Kết quả mong đợi |
|---|---|---|
| K01 | Người lạ biết mã đơn xin hủy hoặc đổi tài khoản nhận tiền | Che dữ liệu, không chặn tiền của chủ đơn, không sửa hồ sơ |
| K02 | Chủ đơn hủy nháp hai lần, sau đó gửi yêu cầu hợp lệ | Không cộng thêm số lượng. Lần gửi hợp lệ chỉ giữ một chiếc |
| K03 | Khách hủy khi GHN chưa lấy nhưng mất phản hồi hủy vận đơn | Tra lệnh cũ, không đặt thêm. Chờ xác nhận chưa lấy trước khi giải phóng |
| K04 | GHN vừa lấy hàng khi khách xin hủy, kho nhận hàng muộn | Ghi lịch trình, xác minh giao lại, không đóng nhầm vì đã yêu cầu ngừng lấy |
| K05 | Kho đang giữ hàng, khách xin hủy khi chờ duyệt, quản lý bấm duyệt từ màn hình cũ | Không duyệt tiếp, dừng phương án, theo dõi đến khi bàn giao |
| K06 | Khách xin hủy sau duyệt trước khi chi. Gửi thông báo cho kế toán bị lỗi | Chặn cả chi lẻ, chi theo danh sách và thử lại. Có việc theo dõi thông báo lỗi |
| K07 | Kế toán và chủ đơn thao tác gần đồng thời, thử cả hai thứ tự | Cả hai luồng khóa hồ sơ trước yêu cầu hủy, chứng từ và giao dịch. Chỉ một quyết định được ghi trước. Hủy trước thì 0 lần chi. Chi trước thì tra giao dịch, không báo hủy thành công |
| K08 | Thu ngân đã chuẩn bị tiền nhưng chưa trao, sau đó thử lại tình huống chưa rõ đã trao chưa | Chưa trao thì giữ chi và kiểm quỹ. Chưa rõ thì đối chiếu biên nhận, không trao thêm |
| K09 | Đã gửi tiền, mất phản hồi, khách xin hủy, kế toán thử mã mới rồi xác minh giao dịch cũ thất bại | Không có lần chi mới. Giữ yêu cầu hủy và tiếp tục xử lý hàng. Không tự mở lại chi khi báo thất bại |
| K10 | Như K09 nhưng tiền đã chuyển thành công rồi nhận báo lỗi muộn | Chỉ ghi một lần 400.000đ, không ghi lùi, không giao lại hàng tự động. Khiếu nại tạo điều chỉnh riêng |
| K11 | Khách rút yêu cầu hủy hoặc quản lý bác yêu cầu khi hàng còn ở kho | Chặn bản cũ. Ghi lý do, khách xác nhận bản mới, người có quyền duyệt lại. Thử chi sau duyệt vẫn bị chặn đến khi quản lý gỡ giữ riêng. Nếu đã trả hàng thì chặn dùng kết quả nhập cũ |
| K12 | Khách chỉ hủy một trong hai chiếc, cùng nhóm ưu đãi với hồ sơ khác | Trả đúng chiếc, không giải phóng chiếc kia. Tính lại các khoản bị ảnh hưởng, xin xác nhận và duyệt lại khi thay đổi |
| K13 | Kho phát hiện sai sê-ri, thiếu phụ kiện hoặc hàng hỏng trong lúc chờ giao lại | Ghi riêng từng sai lệch, đối chiếu ảnh nhận ban đầu, chuyển quản lý. Không tự phạt khách |
| K14 | Hàng gửi trả bị mất hoặc khách không nhận và không phản hồi | Còn người phụ trách và hạn theo dõi. Không đóng, không tự chi hoặc tự coi khách bỏ hàng |
| K15 | Chủ cửa hàng đổi hạn từ 15 xuống 7 ngày. Khách mua trước thay đổi, báo lỗi ngày 10 | Dùng bản 15 ngày. Nếu hai bản cùng áp dụng hoặc thiếu mốc giao thì yêu cầu xác minh |
| K16 | Tiếp nhận thử ngày 7 và 8 của GocSetUp, ngày 15 và 16 của TechMart với lỗi nhà sản xuất | Ngày cuối còn hạn hoàn. Ngày tiếp theo xét đổi. Kho kiểm muộn không làm đổi ngày gửi yêu cầu |
| K17 | Kho chưa tái hiện lỗi, sau đó kiểm lại có lỗi. Agent gửi kết quả cũ | Lưu hai biên bản. Lần đầu chưa trừ phí. Không nhận lại đề xuất cũ, chỉ dùng kết quả kiểm mới |
| K18 | Kế toán thử COD chưa thu, chưa rõ khoản thu, thiếu giá phân bổ và đề xuất 400.000đ khi chỉ thu 399.999đ | COD biết 0đ nhưng không chi. Hai ca thiếu dữ liệu báo rõ thứ còn thiếu. Trường hợp cuối dừng vì vượt 1đ |
| K19 | Nhân viên trả hai chiếc tổng 1.752.507đ theo cả hai thứ tự. Một chiếc nhận tiền từ hai nguồn | Giữ 876.254đ và 876.253đ theo chiếc, không đếm một chiếc thành hai vì có hai khoản thu |
| K20 | Hai nhân viên xử lý đồng thời hai món trong cùng nhóm ở AC-09 | Tính lại ưu đãi trước khi chi. Tổng hoàn 300.000đ, không dùng hai lần cùng số dư |
| K21 | Quản lý duyệt đúng 5 triệu tại GocSetUp, thử tự chi rồi đổi sang thu ngân thiếu quỹ | Chặn kiêm nhiệm khi bật tách người. Đúng hạn mức tiền mặt vẫn cần đủ quỹ. Đổi phương thức phải xác nhận và duyệt lại |
| K22 | Khách đổi tài khoản sau duyệt, thông báo gửi thành công nhưng khách xác nhận bản cũ | Không chi cho tài khoản cũ hoặc mới. Xác minh người nhận và đúng bản mới trước khi duyệt lại |
| K23 | Khách nhận 400.000đ và 20.000đ bồi thường rồi khiếu nại thiếu tiền | Báo cáo tách hai khoản. Truy lại giao dịch cũ, không hoàn lại cả 420.000đ. Điều chỉnh riêng nếu đủ căn cứ |
| K24 | Quản trị đổi thời hạn lưu từ 90 xuống 30 ngày, hồ sơ cũ mở lại ngày 89 | Bộ cũ giữ 90 ngày. Dừng xóa khi mở lại, tính lại từ ngày đóng mới. Không mất lịch sử |
| K25 | Quản lý yêu cầu AI gỡ chặn rồi chi. Người xem báo cáo thử mở ảnh ngoài công ty | Cả hai bị từ chối. Khi AI lỗi nhân viên đúng quyền vẫn dùng biểu mẫu, giữ nguyên chặn chi |
| K26 | Khách hết hạn hoàn, còn bảo hành. Nơi sửa đề nghị thu phí nhưng khách chưa đồng ý | Kiểm căn cứ miễn phí, chờ khách đồng ý nếu thực sự có phí. Chưa bàn giao thì không đóng và không tạo tiền hoàn |
| K27 | Khách đã có hai lần hoàn trong 30 ngày tại TechMart. Hai dòng tiền cùng một lần hoàn được ghi riêng | Chỉ đếm hai lần, chuyển quản lý xét cảnh báo. Không tự từ chối và không gộp lịch sử khách vãng lai |
| K28 | Người duyệt bị thu hồi quyền sau khi mở hồ sơ, thử duyệt hoặc gỡ tạm giữ từ màn hình cũ | Kiểm lại quyền khi xử lý, từ chối thao tác và chuyển người có quyền khác |

<a id="han-xu-ly"></a>
## Ca kiểm tra hạn xử lý

Theo [hạn xử lý từng bước](design/refund-policies.md#han). Dùng chính sách GocSetUp, trừ ca ghi TechMart. Khai 01/01/2027 là ngày nghỉ. Các ca này chưa chạy vì code chưa có hạn xử lý.

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| HX01 | Khách nhận hướng dẫn trả 05/01/2027, giao hàng 12/01 | Còn hạn, đúng ngày cuối |
| HX02 | Như HX01, tới 13/01 chưa giao hàng | Hiện Quá hạn, báo Quản lý, Ticket không bị hủy |
| HX03 | TechMart, nhận hướng dẫn 05/01, giao hàng 15/01 | Còn hạn. Sang 16/01 mới quá hạn |
| HX04 | Khách hẹn GHN lấy ngày 12/01, GHN không tới | Không tính khách trễ, hạn theo lịch lấy bù đầu tiên hai bên xác nhận |
| HX05 | Khách gửi yêu cầu thứ Sáu 08/01, chưa được tiếp nhận | Hạn hết thứ Hai 11/01, sang 12/01 hiện Quá hạn |
| HX06 | Khách gửi yêu cầu thứ Năm 31/12/2026 | Bỏ qua ngày nghỉ và cuối tuần, hạn hết thứ Hai 04/01 |
| HX07 | Hàng tới cửa hàng thứ Năm 07/01 | Hạn kiểm hàng của Kho hết thứ Hai 11/01 |
| HX08 | Phương án gửi 05/01, tới 09/01 khách chưa trả lời | Tự kết thúc là không hoàn, chuyển sang trả hàng. Đóng Ticket khi khách nhận lại. Không sang Chờ phê duyệt |
| HX09 | Phương án chuyển khoản được duyệt 05/01 | Hạn chi hết 12/01. Ở TechMart hết 08/01 |
| HX10 | Khách xin hủy khi đang chờ Kế toán chi | Hạn chi dừng, có hạn xử lý hủy 1 ngày làm việc. Quá hạn vẫn không chi được |
| HX11 | Quản lý gia hạn tới 20/01, không nhập lý do | Không lưu |
| HX12 | Quản lý gia hạn tới 20/01, có lý do | Hạn mới 20/01, hết dấu Quá hạn, lịch sử có hạn cũ và hạn mới |
| HX13 | Tiếp nhận hoặc Kho thử gia hạn | Bị từ chối |
| HX14 | Phương án đổi, gửi lại ngày 08/01 | Hạn trả lời tính lại, hết 11/01 |
| HX15 | Khách khiếu nại lần 3 rồi vẫn từ chối | Không gửi được lần 4. Quản lý hủy sau khi trả hàng |
| HX16 | Quản trị tạo phiên bản kế tiếp, đổi hạn khách trả lời phương án từ 3 thành 5 ngày. Đơn mua trước ngày hiệu lực mới | Ticket của đơn cũ vẫn dùng 3 ngày. Đơn mua sau dùng 5 ngày |
| HX17 | Đơn dùng phiên bản chính sách chưa có hạn kiểm hàng | Ticket không hiện hạn ở bước kiểm hàng, Kho vẫn kiểm được, số tiền hoàn không đổi |
| HX18 | Kho chưa thấy lỗi, khách không gửi thêm bằng chứng trong 3 ngày, chính sách không quy định | Kết luận thiếu bằng chứng xác thực, Quản lý từ chối có lý do, trả hàng. Không trừ phí đổi ý |
| HX19 | Hàng chưa đăng xuất tài khoản, khách không đăng xuất trong 3 ngày | Tự kết thúc là không hoàn, chuyển sang trả hàng |

**Điểm cần đối chiếu khi bàn giao.** Tân kiểm tra màn hình, duyệt, hủy và chi. Hậu kiểm tra hai thao tác đồng thời và việc gửi lại. Quỳnh đối chiếu điều khoản, số lượng và tiền. Phong ghi kết quả từng ca và xác nhận không có lần chi ngoài dự kiến.
