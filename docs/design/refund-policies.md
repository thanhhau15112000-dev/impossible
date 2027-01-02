# Chính sách trả hàng và hoàn tiền theo vai trò

**Khi khách yêu cầu hủy sau duyệt, hãy xác định kế toán đã bắt đầu chi chưa.** Nếu yêu cầu hủy hợp lệ được ghi nhận trước, dừng cả chi tiền mặt lẫn chuyển khoản ngay. Nếu giao dịch đã bắt đầu, chỉ tiếp nhận yêu cầu và theo dõi kết quả. Chưa được hứa với khách rằng tiền đã dừng.

[Bảng xử lý hủy](#huy) · [Quyền của từng người](#vai) · [Danh sách chính sách](#ds) · [8 quyết định cho bản demo](#chot) · [Hạn xử lý từng bước](#han) · [Kịch bản kiểm tra](../policy-scenarios.md)

Đây là bản tổng hợp phục vụ thiết kế và nghiệm thu cho Odoo 19, chi tiền mô phỏng. Q01 và Q04 đã có tài liệu. Tám việc chính còn lại là Q02, Q03, Q05 (gồm Q05.1–Q05.3), Q06, Q07, Q08, Q09 và Q10. Q11 và Q12 dùng kết quả để báo cáo, bảo vệ. Số nhóm dưới đây là cách sắp xếp để dễ tra cứu, không thay đổi 42 quy tắc hay 61 ca mẫu.

**Cách đọc.** Quy tắc đã có theo [quy trình chung](business-baseline.md), [Q01](business-rules-and-states.md) và [Q04](sample-policies-and-cases.md). Các bước giữ chi khi xin hủy, giao lại hàng, rút yêu cầu hủy và cách xử lý đồng thời dưới đây là quy ước của bản demo trong tài liệu này. Chỉ dùng những con số mẫu khi cửa hàng đã chọn đúng bộ chính sách.

[Xem quy trình ba vai trò, tiêu chí từng việc và cách bàn giao](business-handoff.md).

<a id="huy"></a>
## 1. Khách đổi ý khi hồ sơ đã chuyển kế toán

**Ví dụ** — Kho đã nhận chuột. Khách đồng ý nhận 400.000đ, quản lý đã duyệt. Kế toán đang mở màn hình chi. Khách bấm “Yêu cầu hủy hoàn tiền” vì muốn lấy lại chuột.

1. **Tiếp nhận.** Xác minh chủ đơn, đúng hồ sơ và lý do. Cho khách xem sản phẩm, số tiền, cách nhận lại hàng và phí đã biết. Nếu tác động đến món khác, báo rõ. Người chưa xác minh chỉ được gửi lời nhắn hỗ trợ.
2. **Dừng chi trước khi chờ quản lý.** Nếu chưa bắt đầu chi, ghi nhận yêu cầu và chặn chi cùng lúc. Đưa khoản này ra khỏi danh sách được chi, vẫn hiển thị trong mục cần xử lý. Chặn cả lệnh từ màn hình cũ, danh sách chi nhiều khoản và lần thử lại. Thông báo cho kế toán, kho và người duyệt. Thông báo lỗi vẫn giữ chặn.
3. **Kiểm tra hàng.** Nhân viên kho tách riêng chuột, kiểm tra đúng số sê-ri và phụ kiện. Không đưa hàng trở lại kệ bán. Quản lý xác nhận cho hủy sau duyệt. Nếu không thể trả nguyên trạng, chuyển giải quyết tranh chấp và giữ chặn chi.
4. **Bàn giao.** Khách chọn nhận tại quầy hoặc giao lại theo phương án đã thống nhất. Ghi người nhận, thời điểm, bằng chứng và phí. Chưa giao được thì hồ sơ còn mở, vẫn giữ số lượng và tiền dành cho hồ sơ.
5. **Kết thúc.** Khi chắc chắn chưa chi, hết nghĩa vụ hàng và phí, chỉ Quản lý được hủy hiệu lực phương án, thu hồi yêu cầu gửi kế toán, giải phóng phần chưa hoàn đúng một lần và lưu lịch sử. Khách nhận xác nhận “Đã hủy hoàn tiền”. Không tạo chứng từ chi 0đ.

Trong lúc chờ, khách thấy **“Đã nhận yêu cầu hủy, đang chờ trả hàng”** và kế toán thấy **“Tạm dừng chi do khách yêu cầu hủy”**. Nếu giao dịch đã bắt đầu, cả hai thấy **“Đang kiểm tra kết quả chi, chưa xác nhận hủy”**. Đây là thông tin bổ sung trên hồ sơ, giữ nguyên 12 trạng thái Q01.

### Xử lý theo thời điểm khách yêu cầu

| Thời điểm | Ai xử lý tiếp và làm gì | Điều kiện kết thúc |
|---|---|---|
| Nháp hoặc đã xác minh, chưa chọn hoàn | Chủ đơn hoặc tiếp nhận ghi lý do hủy | Không có số lượng để trả lại hạn mức |
| Đã giữ sản phẩm, chưa gửi hàng | Khách xác nhận hủy. Tiếp nhận kiểm tra chưa có vận đơn đang hoạt động | Giải phóng đúng số lượng và sê-ri đã giữ |
| Đã đặt GHN, chưa lấy | Tiếp nhận đề nghị ngừng lấy, kiểm tra kết quả với GHN. Nếu mất phản hồi, tra vận đơn cũ | Chỉ kết thúc khi biết chưa lấy và không còn lệnh lấy, phí đã xử lý |
| GHN đã lấy hoặc hàng đang về kho | Tiếp nhận hỏi khả năng giao lại. Nếu không thể đổi hướng, kho nhận và lập biên bản trước khi gửi trả | Theo dõi đến khi nhận lại. Thất lạc, hư hỏng hoặc khách từ chối nhận thì chuyển quản lý |
| Đã kiểm hàng, đang chờ khách hoặc chờ duyệt | Ngừng xin xác nhận, chặn duyệt, thu hồi liên kết xác nhận cũ. Kho kiểm tra hàng cần trả | Khách có thể hủy trước duyệt sau khi xong nghĩa vụ hàng |
| Đã duyệt, đã gửi kế toán, chưa thực hiện | Giữ chi ngay. Chỉ Quản lý được xác nhận và kết thúc hủy sau duyệt theo C6. Nếu chưa rõ kế toán có giao tiền mặt hay chưa, kiểm quỹ và biên nhận | Ngừng chỉ thị chi, đối chiếu hàng, ghi lý do. Không xóa lần duyệt ban đầu |
| Đang thực hiện hoặc mất phản hồi | Kế toán tra lần giao dịch cũ. Không lập lần khác, không giao trả sản phẩm lần nữa | Chờ kết luận có bằng chứng. Chưa rõ thì chuyển người phụ trách đối soát |
| Xác minh giao dịch thất bại | Kế toán ghi thất bại. Nếu có yêu cầu hủy thì tiếp tục giữ chi, xử lý như chưa chi | Không tự chi lại. Chỉ thử lại nếu hết chặn và phương án còn hợp lệ |
| Tiền đã trao hoặc chuyển thành công, kể cả phản hồi đến muộn | Báo khách đã chi, giữ nguyên giao dịch. Nếu khách vẫn yêu cầu nhận lại hàng, quản lý mở hồ sơ điều chỉnh liên kết | Không hủy hồi tố, không tự thu tiền khách, không trả thêm hàng khi chưa thống nhất điều chỉnh |
| Đã hủy hoặc bấm hủy nhiều lần | Tiếp nhận trả lại kết quả đã ghi, không tạo vụ việc thứ hai | Không hoàn lại hạn mức hoặc đặt vận chuyển hai lần |

### Nếu có hai thao tác cùng lúc

- **Ai được ghi nhận trước?** Dùng cùng một bước kiểm tra và ghi quyết định trên hồ sơ trước khi xuất tiền. Nếu đã giữ chi thì từ chối lệnh chi. Nếu kế toán đã ghi bắt đầu giao tiền hoặc gửi lệnh thì tiếp nhận yêu cầu hủy để đối soát. Không dựa vào lúc mở màn hình, thời gian gửi email hay lời báo miệng.
- **Không chắc đã gửi lệnh chưa?** Giữ cả tiền và số lượng. Tra mã yêu cầu cũ, kiểm biên nhận và người giao tiền. Không đánh dấu thất bại vì hết thời gian chờ. Kết quả đến muộn trái với bằng chứng đã xác nhận phải được quản lý kiểm tra, không ghi lùi lần thành công.
- **Khách rút yêu cầu hủy hoặc quản lý từ chối hủy?** Ghi lý do và báo khách. Không tự chi tiếp. Nếu đã giao lại hàng, không dùng kết quả nhập kho cũ để hoàn. Nếu hàng còn tại kho, xác minh lại mong muốn của khách, người nhận, quỹ và giá trị còn được hoàn. Yêu cầu khách xác nhận và duyệt lại trước khi cho phép chi. Chỉ Quản lý được gỡ chặn khi đủ điều kiện theo C6.
- **Hủy một phần?** Mỗi dòng có hồ sơ riêng. Nếu giảm từ hai chiếc xuống một, ghi rõ chiếc trả lại cho khách, kiểm tra giao nhận từng chiếc, tính lại ưu đãi của các hồ sơ bị ảnh hưởng và xin xác nhận lại. Không hủy cả đơn hoặc giải phóng chiếc đang tranh chấp.
- **Khách im lặng?** Giữ chặn, ghi người chịu trách nhiệm và ngày liên hệ tiếp. Quá hạn chuyển quản lý. Không tự coi im lặng là đồng ý trả phí, đồng ý nhận tiền hoặc bỏ hàng.

<a id="vai"></a>
## 2. Quyền và trách nhiệm

Một người có thể kiêm nhiệm khi cửa hàng cho phép. Mọi thao tác phải đúng công ty, đúng hồ sơ và đúng quyền tại thời điểm thực hiện. Quyền quản lý cấu hình không tự cấp quyền chi.

| Vai trò | Quyết định và bằng chứng cần có | Khi nào phải dừng hoặc bàn giao |
|---|---|---|
| Khách chưa xác minh | Tra cứu có che thông tin, gửi yêu cầu hỗ trợ | Không xem chi tiết, giữ hàng, đổi người nhận, dừng chi hay hủy thay chủ đơn |
| Chủ đơn đã xác minh | Chọn món, gửi bằng chứng, chọn phương án, xác nhận đúng bản, xin hủy hoặc khiếu nại | Sau duyệt chỉ yêu cầu hủy. Người nhận thay cần căn cứ ủy quyền được cửa hàng chấp nhận |
| Nhân viên tiếp nhận | Kiểm tra chủ đơn, dòng hàng, lịch sử, ghi lý do, liên hệ GHN và theo dõi việc trả hàng | Không xác nhận thay khách chỉ vì đã gọi hoặc gửi thư. Tranh chấp danh tính chuyển quản lý |
| Đơn vị vận chuyển | Cung cấp mã vận đơn, quá trình lấy, giao và bằng chứng bàn giao | Báo giao thành công chưa thay xác nhận kho đã nhận đúng sản phẩm |
| Kho và kiểm định | Đếm thực nhận, đối chiếu sê-ri, phụ kiện, ghi tình trạng, ảnh và từng lần kiểm. Cách ly hàng chờ trả | Sai hàng, thiếu hàng hoặc chưa tái hiện lỗi thì giữ riêng, báo tiếp nhận và quản lý. Không tự áp phí |
| Quản lý nghiệp vụ | Duyệt đúng bản khách đồng ý cho mọi khoản, gồm ngoại lệ và bồi thường. Từ chối phải có lý do. Quyết định hủy sau duyệt, giải quyết tranh chấp và phân công người thay | Không bỏ qua đối soát, trần tiền hàng hoặc yêu cầu tách người. Thiếu nhân sự thì chờ người có quyền |
| Kế toán hoặc thu ngân | Xác minh người nhận, quỹ, số dư, khoản đang bị giữ. Lưu kết quả chi và biên nhận | Không sửa phương án đã duyệt. Đang chờ hủy, đổi tài khoản hoặc chưa rõ kết quả thì ngừng chi mới |
| Người đối soát có quyền | Tra đúng lần chi, so khớp tiền, người nhận và chứng từ rồi kết luận thành công hay thất bại | Mâu thuẫn thì giữ chờ và báo quản lý. Không dùng một giao dịch mới để kiểm tra giao dịch cũ |
| Bộ phận đổi hàng, bảo hành, sửa chữa | Xác nhận nhận bàn giao, báo thời gian, báo phí và ghi khách đồng ý trước khi sửa có phí | Chưa có bên nhận thì giữ hồ sơ mở. Không vừa đổi vừa hoàn cho cùng chiếc |
| Quản trị cửa hàng | Thiết lập phạm vi, thời hạn, quyền và phiên bản chính sách | Không sửa bản đã duyệt hoặc đọc toàn bộ thông tin nhận tiền chỉ vì có quyền cấu hình |
| Người xem báo cáo | Xem đúng phạm vi, tách đã chi, chờ chi, giữ chi, đối soát và bồi thường | Không cộng khoản tạm giữ vào tiền đã chi. Không xem ảnh hoặc số tài khoản ngoài quyền |
| Trợ lý AI | Tra cứu, giải thích và chuẩn bị nháp theo quyền. Lập phiếu nhận trả khi được xác nhận riêng | Không tự hủy, gỡ chặn, nhập kho, duyệt, chi hoặc kết luận đối soát. AI lỗi thì nhân viên tiếp tục trên biểu mẫu |

<a id="ds"></a>
## 3. Danh sách 20 nhóm chính sách cần có

Mỗi dòng dưới đây là một mục cần đối chiếu khi cấu hình hoặc nghiệm thu. Các điều kiện an toàn như xác minh quyền, kiểm hàng, người thật duyệt, không chi trùng và bảo toàn lịch sử luôn áp dụng. Cửa hàng chọn điều khoản thương mại trong phạm vi đó.

| Mục | Chính sách và cách xử lý khi có ngoại lệ | Việc liên quan |
|---|---|---|
| 01 | **Phiên bản.** Lưu công ty, kênh bán, sản phẩm, danh mục, thời gian hiệu lực, nội dung, người duyệt. Tạo nháp, duyệt rồi ngừng nhận đơn mới khi hết hiệu lực. Đơn cũ tra bản lúc mua. Thiếu hoặc trùng bản thì trình quản lý, không đoán bản mới nhất. | Q02, Q10 |
| 02 | **Danh tính.** Tra hóa đơn, số điện thoại hoặc mã đơn chỉ để tìm. Mất hóa đơn thì xác minh qua thông tin trên đơn. Trùng số điện thoại, đổi người nhận hoặc nhờ người khác nhận phải xác minh lại. | Q03, Q10 |
| 03 | **Số lượng.** Phân biệt đơn tại quầy với đơn trực tuyến và đúng dòng dù trùng mã hàng. Số còn được trả bằng số mua trừ số đã hoàn và số đang giữ. Chỉ giữ khi gửi yêu cầu hoàn đã xác minh. Không cho chọn lại sê-ri. Đơn vừa đổi hướng từ tư vấn cũng phải kiểm tra. | Q03, Q05, Q08 |
| 04 | **Thời hạn.** Tách ngày chọn chính sách với ngày bắt đầu tính hạn. Đơn giao hàng tính từ nhận thành công, tại quầy từ ngày mua theo mẫu. Ngày gốc là ngày 0, nhận yêu cầu đúng ngày cuối vẫn trong hạn. Xét ngày khách gửi, không tính thêm ngày chờ kho. Thiếu mốc hoặc giao nhiều đợt chưa rõ chiếc nào thì chờ xác minh. | Q02, Q03 |
| 05 | **Lý do và hàng đặc thù.** Phân biệt giao sai, lỗi nhà sản xuất, không đúng mô tả, đổi ý, lỗi sử dụng. Không ép hàng vốn không có niêm phong phải còn seal. Đối chiếu riêng mã đã kích hoạt, tai nghe đã mở, thiết bị chưa đăng xuất và tình trạng tem. Sai sê-ri phải xác minh trước khi tính. | Q03, Q08 |
| 06 | **Bằng chứng.** Mẫu nhận 1–6 ảnh và tối đa một video, 5 MiB/ảnh, 50 MiB/video, tổng 80 MiB. Ghi thời hạn lưu lúc tạo bộ, tính từ ngày đóng. Mở lại, đối soát hoặc tranh chấp thì dừng xóa. Khi đóng lại tính từ lần đóng mới nhất. Giữ chứng từ và lịch sử. | Q07, Q10 |
| 07 | **Vận chuyển.** Tại quầy hoặc GHN. Lưu người giao, mã vận đơn, phí từng chiều, người chịu phí và hạn bàn giao. Mất phản hồi thì tra lệnh cũ. Lấy hụt, giao trễ, hư hỏng, mất hàng hay hoàn về thì mở việc xác minh với vận chuyển. Không tự quy lỗi khách. | Q02, Q03, Q09 |
| 08 | **Kiểm hàng.** Giữ riêng mô tả khách và biên bản kho. Nhận thiếu chỉ xét phần thực nhận đủ căn cứ, phần còn lại tiếp tục theo dõi. Chưa thấy lỗi thì kiểm tra lại, không đổi sang lý do đổi ý. Lập phiếu kho chưa chứng minh đã nhận. Tránh nhập kho hai lần với hàng quầy. | Q03, Q07 |
| 09 | **Đổi, bảo hành, sửa chữa.** Nếu nhiều hướng phù hợp, khách chọn. Với lỗi nhà sản xuất, hết hạn hoàn thì xét đổi trước, hết hạn đổi mới xét bảo hành. Ngày 10 ở GocSetUp còn hạn đổi. Ngày 40 xét bảo hành ở GocSetUp nhưng vẫn xét đổi ở TechMart. Thiếu căn cứ thì chờ xác minh. Hết mẫu, quá hạn sửa hoặc chưa rõ phí thì trình người phụ trách. Chỉ tư vấn tiếp tục dùng khi nhân viên xác nhận an toàn. Hướng khác hoàn tiền phải có xác nhận bàn giao. | Q03, Q08 |
| 10 | **Thực trả, thực thu.** Tính từ giá sau giảm, chia đồng lẻ một lần theo chiếc. Xét cả tiền đã hoàn và đang xử lý trên các nguồn thu. Thiếu chứng cứ thì chưa biết, đổi hàng thì không áp dụng, COD xác minh chưa thu thì 0đ và không chi. Vượt trần dù 1đ cũng dừng, nêu phần vượt. | Q05.1, Q05.2 |
| 11 | **Phí và khấu hao.** Ghi căn cứ cho từng khoản, đối chiếu trường hợp miễn phí, tránh trừ cùng một tổn thất hai lần. Với mẫu GocSetUp, mở hộp đổi ý và thiếu hộp tính riêng trên cùng giá thực trả. Thiếu dữ liệu, tranh chấp phí hay tổng trừ vượt giá trị thì dừng và giải trình. | Q02, Q03, Q05.2 |
| 12 | **Voucher, combo và quà.** Chỉ xét nhóm cùng lần hưởng ưu đãi. Còn đạt ngưỡng thì giữ ưu đãi. Mất ngưỡng thì theo điều khoản lúc mua, trừ phần chưa thu hồi hoặc yêu cầu trả cả nhóm. Không đủ bù thì liệt kê món còn thiếu, không truy thu. Quà giữ lại xét giá lịch sử có căn cứ. Không coi mọi dòng 0đ là quà. | Q05, Q06 |
| 13 | **Đánh giá và xác nhận.** Mỗi lần có bản riêng gồm lý do, bằng chứng, điều khoản, khoản trừ, cảnh báo, thông tin thiếu, người xử lý. Đổi số lượng, kết quả kiểm, tài khoản, tiền, phương thức hoặc ưu đãi liên quan thì chặn bản cũ, tính lại, thông báo thay đổi, xin đồng ý và duyệt lại. Gửi thông báo không thay cho đồng ý. | Q03, Q07, Q09 |
| 14 | **Phân quyền và cảnh báo.** Kiểm tra đúng người, đúng hạn mức và quy định tách người lập, duyệt, chi. Đếm lần hoàn của khách đã xác minh, không đếm dòng nhật ký hay gộp khách vãng lai. Đạt ngưỡng thì cảnh báo cho quản lý, không tự kết luận gian lận. Mọi khoản hoàn đều do quản lý duyệt. | Q07, Q10 |
| 15 | **Phương thức chi.** Kiểm tra người nhận, phương thức được phép, hạn mức, quỹ và thời hạn xử lý. Thiếu quỹ, tài khoản sai hoặc vượt hạn mức thì giữ lại. Đổi sang chuyển khoản cần khách đồng ý và duyệt lại. Không chia nhỏ khoản chi để né hạn mức. | Q09, Q10 |
| 16 | **Xin hủy và giữ chi.** Áp dụng bảng mục 1 cho từng thời điểm. Ghi người yêu cầu, lý do, lúc chặn, người phụ trách và kết quả bàn giao. K05 · Chờ xét hủy (`requested`) chặn cả duyệt lẫn chi. K11 · Đã rút hoặc bị bác, chờ gỡ giữ (`withdrawn_hold`) chỉ cho duyệt bản mới đã được khách xác nhận. Chặn chi đến khi quản lý gỡ giữ riêng theo C6. | Q09, Q10, T04, T09 |
| 17 | **Chi và đối soát.** Một đề xuất đã duyệt có tối đa một chứng từ, mỗi lần thực hiện có mã giao dịch riêng, tối đa một lần thành công. Gửi lại cùng mã và nội dung để tra kết quả. Cùng mã khác tiền phải từ chối. Chỉ thử lại sau thất bại chắc chắn, không còn chặn và đã kiểm lại số dư, quyền, phiên bản. | Q05, Q09, T09, T10, H10 |
| 18 | **Bồi thường.** Ghi riêng người duyệt, lý do và nguồn tiền. Hoàn hàng 400.000đ cộng bồi thường 20.000đ thì khách nhận 420.000đ. Chỉ 400.000đ trừ vào nguồn thu đơn gốc. Nếu một khoản chưa rõ thì không tự chi lại cả hai. | Q05, Q09 |
| 19 | **Từ chối, khiếu nại, đóng và mở lại.** Từ chối có lý do và hướng tiếp theo. Trước chi thì xem lại hồ sơ, sau chi không nhận khiếu nại về kết quả. Không xóa giao dịch gốc. Chỉ kết thúc khi xong nghĩa vụ hàng, tiền hoặc bàn giao có xác nhận và không còn đối soát. | Q08, Q09 |
| 20 | **AI, thông báo và báo cáo.** AI dùng cùng số liệu và quyền với biểu mẫu. Phản hồi sai, cũ hoặc mất kết nối thì dừng lượt AI. Lưu kết quả gửi thông báo, giao người theo dõi khi lỗi. Báo cáo theo quyền, đối chiếu được người duyệt, người chi, khoản giữ và khoản bồi thường. | Q07, Q10, H06, T12 |

### Các giá trị có thể dùng ngay khi trình diễn

| Điều khoản mẫu | GocSetUp | TechMart |
|---|---|---|
| Hoàn / đổi hàng lỗi / bàn giao hàng | 7 / 30 / 7 ngày | 15 / 45 / 10 ngày |
| Đổi ý đã mở / thiếu hộp khi không lỗi / mỗi loại phụ kiện thiếu | 10% / 2% / 5% | 15% / 5% / 8% |
| Đổi ý làm mất điều kiện voucher | Trừ chênh lệch nếu đủ bù | Trả cả nhóm |
| Quản lý duyệt từ / tiền mặt tối đa | 5 triệu / 5 triệu đồng | 2 triệu / 2 triệu đồng |
| Cảnh báo trong 30 ngày / lưu bằng chứng | Từ 3 lần / 90 ngày | Từ 2 lần / 30 ngày |
| Chuyển khoản / hạn sửa bảo hành | 3–5 / 15 ngày làm việc | 2–3 / 10 ngày làm việc |

Cả hai mẫu đều tách người duyệt và người chi, không cho tách combo, phí vận chuyển do cửa hàng chịu khi lỗi sản phẩm và do khách chịu khi đổi ý. **Đúng 5 triệu** tại GocSetUp cần quản lý duyệt nhưng vẫn có thể nhận tiền mặt nếu đủ quỹ. TechMart chỉ ghi riêng 10 điều khoản. Không tự lấy điều khoản GocSetUp để lấp chỗ thiếu. Tra [dữ liệu mẫu](sample-policies.json) và [61 ca tính tay](sample-policies-and-cases.md).

<a id="chot"></a>
## 4. Tám quyết định áp dụng cho bản demo

Đây là mặc định nghiệp vụ của đồ án khi bộ mẫu không nêu chi tiết. Các mốc phản hồi là mục tiêu phục vụ, không làm mất quyền khiếu nại. Không coi các mặc định này là cam kết của GHN hay chính sách đã ban hành của một cửa hàng thật. Khi triển khai ở cửa hàng khác, quản lý duyệt bản riêng trước khi áp dụng. Không thay đổi hồi tố đơn cũ.

| Mục và người phụ trách | Quyết định dùng khi demo | Ngoại lệ và việc tiếp theo |
|---|---|---|
| C1 · Tiếp nhận | Chủ đơn xác nhận qua tài khoản đã xác minh hoặc mã gửi tới kênh gốc. Nhận hàng thay cần ủy quyền ghi trên hồ sơ và đối chiếu người nhận tại quầy. Người nhận hàng thay không mặc nhiên được nhận tiền. | Mất kênh gốc thì quản lý đối chiếu trực tiếp chứng từ mua và thanh toán. Chưa đủ căn cứ thì giữ kín dữ liệu. Đổi tài khoản nhận tiền phải xác minh chủ tài khoản, dừng bản cũ, xác nhận và duyệt lại. |
| C2 · Vận hành | Tính riêng ngày nhận từng chiếc, theo giờ Việt Nam. Ngày khách nhận hướng dẫn trả là ngày 0 của hạn bàn giao. GocSetUp cho 7 ngày, TechMart 10 ngày theo lịch, hết ngày cuối vẫn hợp lệ. Bàn giao thành công tại quầy hoặc lần GHN nhận đầu tiên là mốc hoàn thành. | Khách đặt lấy đúng hạn nhưng GHN hoặc cửa hàng trễ thì giữ quyền đến lịch lấy bù đầu tiên được hai bên xác nhận. Nếu lỗi khách, quá hạn chuyển quản lý xét gia hạn có lý do, không tự hủy khi hàng đang đi. Ngày làm việc tính thứ Hai đến thứ Sáu, trừ ngày nghỉ cửa hàng, bắt đầu từ ngày làm việc kế tiếp. |
| C3 · Vận chuyển | Lỗi cửa hàng, giao sai hoặc lỗi sản phẩm đã xác nhận thì shop chịu phí trả và giao lại cần thiết. Đổi ý hoặc hủy theo nhu cầu cá nhân thì khách chịu chi phí thực phát sinh đã đồng ý trước, gồm lấy hụt, đổi hướng và giao lại. Chưa phát sinh thì không thu. | Phí giao ban đầu chỉ hoàn một lần khi trả toàn đơn do lỗi shop hoặc sản phẩm. Phí theo dõi riêng. Không tự trừ vào tiền hàng. Thất lạc hoặc lỗi vận chuyển thì cửa hàng làm việc với GHN, không buộc khách ứng phí và không mặc định được bảo hiểm bồi thường. |
| C4 · Kho | Giữ riêng hàng trong lúc chờ chi hoặc hủy. Không sửa, bán lại hay giao cho bên khác khi chưa có căn cứ bàn giao. Hủy xong thì ẩn bằng chứng và bắt đầu thời hạn lưu như khi đóng, theo bộ gốc 90 hoặc 30 ngày. | Nếu hàng đã sửa, bán lại, hỏng tại kho hay không giao được thì lập biên bản, giữ chứng cứ và chuyển quản lý đề nghị hàng tương đương hoặc bồi thường riêng. Chờ khách chấp nhận. Không tự thay hàng, kết thúc hủy hoặc cho xóa bằng chứng đang tranh chấp. |
| C5 · Sản phẩm | Cộng tỷ lệ phí hợp lệ trên cùng giá thực trả, tính một lần cho mỗi loại thiếu. Cộng khoản cố định sau đó. Làm tròn tổng phí một lần đến đồng gần nhất, đúng nửa đồng làm tròn xuống có lợi cho khách. Chia phần dư tiền hàng theo thứ tự chiếc trên đơn gốc. | Combo không tách trong hai mẫu. Nếu lỗi shop, ưu tiên đổi riêng món lỗi khi khách đồng ý, nếu muốn hoàn thì quản lý xét ngoại lệ có căn cứ, không tự phạt khách. Thiếu giá quà hoặc thiếu điều khoản TechMart thì chặn khoản đang xét, quản lý đối chiếu chứng từ gốc, không mượn điều khoản shop khác. |
| C6 · Quản lý và kế toán | Sau duyệt, khách chỉ được xin hủy. Chỉ quản lý được kết thúc hủy khi đã xong hàng, vận chuyển, phí và đối soát. Xử lý trong một ngày làm việc, quá hạn thì báo Quản lý và vẫn chặn chi. Chỉ quản lý được gỡ giữ sau khi khách xác nhận lại, kho còn giữ đúng hàng, đối soát xong và có phê duyệt mới. Người chi không tự gỡ. | Loại riêng khoản bị giữ khỏi danh sách chi. Nếu danh sách đã gửi đi hoặc nghi đã trao tiền bên ngoài, kế toán kiểm tra biên nhận và kết quả trước khi hủy. Hết hạn xử lý vẫn chặn. Trường hợp rút hủy chuyển sang xét lại, cho phép duyệt bản mới nhưng vẫn chặn xuất tiền đến khi quản lý gỡ giữ. |
| C7 · Kế toán | Chỉ cộng bồi thường khi tính tổng khách nhận để xét hạn mức tiền mặt. D24 giữ trần hoàn hàng theo thực trả và thực thu còn lại. Mọi khoản bồi thường dương cần quỹ riêng và quản lý duyệt như mọi khoản khác, kể cả tổng dưới 5 triệu tại GocSetUp hoặc 2 triệu tại TechMart. Ví dụ hoàn đủ 4.990.000đ cộng 20.000đ thì tổng 5.010.000đ vượt hạn mức tiền mặt GocSetUp. Trần hàng vẫn là 4.990.000đ. Phân bổ tiền hàng vào nguồn thu đã xác minh của dòng, theo thứ tự thu sớm trước, cùng giờ theo mã nguồn, không vượt số dư từng nguồn. | Không rõ liên kết nguồn thì dừng. Chuyển sai người hoặc nhiều nguồn báo kết quả khác nhau thì giữ từng kết quả, quản lý mở vụ việc truy soát và yêu cầu thu hồi nếu cần. Không chi bù hoặc đảo khoản đã thành công khi chưa có quyết định điều chỉnh. |
| C8 · Dịch vụ khách hàng | Nhận khiếu nại trước khi chi, kể cả Ticket đã đóng mà chưa chi. Xác nhận tiếp nhận trong một ngày làm việc, cập nhật ít nhất mỗi hai ngày làm việc đến khi có kết luận. Sau hai lần liên hệ không thành công, chuyển quản lý ngay. | Khách phản đối phí thì dừng thu phí, cung cấp căn cứ và xin xác nhận lại. Khách báo chưa nhận dù đã có kết quả thành công thì kiểm tra người nhận và chứng từ, giữ nguyên khoản gốc. Không đóng do im lặng, trừ H6 và phần thiếu món, chưa đăng xuất của H7 ở mục 5. |

**Ghi nhận mỗi lần bàn giao** — Mã hồ sơ và phiên bản, người thực hiện, thời điểm, yêu cầu của khách, hàng ở đâu, tiền đang ở bước nào, bằng chứng, lý do chặn, người nhận xử lý tiếp và hạn phản hồi. Chỉ hiển thị thông tin cần thiết cho từng vai trò.

<a id="han"></a>
## 5. Hạn xử lý từng bước

Mỗi việc của từng vai có một hạn. Trễ hạn thì Ticket hiện Quá hạn và báo Quản lý. Riêng H6 và phần thiếu món, chưa đăng xuất của H7 thì hết hạn là kết thúc không hoàn. Số ngày thuộc về phiên bản chính sách, nhập và duyệt theo [hướng dẫn nhập điều khoản](../policy-clause-inputs.md). Ticket dùng phiên bản tại thời điểm mua, giống hạn hoàn và khoản trừ. Dòng ghi "Đề xuất" là số chưa có trong chính sách, đã chốt dùng ngày 30/12/2026.

| Mã | Vai | Việc phải làm | Bắt đầu tính từ | GocSetUp | TechMart | Số lấy từ đâu | Quá hạn thì |
|---|---|---|---|---|---|---|---|
| H1 | Khách | Gửi yêu cầu hoàn tiền | Ngày nhận hàng, mua tại quầy thì ngày mua | 7 ngày | 15 ngày | Ô **Hạn hoàn tiền** trên form chính sách | Không hoàn tiền, xét đổi hoặc hướng khác theo chính sách |
| H2 | Tiếp nhận | Xác minh đơn, gửi hướng dẫn trả hàng | Lúc nhận yêu cầu | 1 ngày làm việc | 1 ngày làm việc | Đề xuất | Báo Quản lý |
| H3 | Khách | Mang hàng tới hoặc giao cho GHN | Ngày nhận hướng dẫn trả | 7 ngày | 10 ngày | `return_handover_days`, chính sách đã lưu nhưng form chưa có ô nhập | Quản lý gia hạn hoặc hủy, phải ghi lý do |
| H4 | Kho | Nhận và kiểm hàng | Lúc hàng tới cửa hàng | 2 ngày làm việc | 2 ngày làm việc | Đề xuất | Báo Quản lý |
| H5 | Tiếp nhận | Lập và gửi phương án cho khách | Lúc Kho kiểm xong | 1 ngày làm việc | 1 ngày làm việc | Đề xuất | Báo Quản lý |
| H6 | Khách | Đồng ý hoặc từ chối phương án | Lúc phương án được gửi | 3 ngày | 3 ngày | Đề xuất | Tự kết thúc là không hoàn. Còn giữ hàng thì trả hàng, đóng Ticket khi khách nhận lại. Im lặng không phải là đồng ý |
| H7 | Khách | Bổ sung ảnh, chứng từ, món còn thiếu hoặc đăng xuất tài khoản | Lúc được yêu cầu bổ sung | 3 ngày | 3 ngày | Đề xuất | Thiếu món hoặc chưa đăng xuất: như H6. Thiếu bằng chứng lỗi: xét theo chính sách, không có thì kết luận thiếu bằng chứng xác thực. Thiếu chứng từ: Quản lý xử lý |
| H8 | Quản lý | Duyệt, từ chối hoặc xử lý sai lệch | Lúc Ticket tới Quản lý | 1 ngày làm việc | 1 ngày làm việc | Đề xuất | Báo Quản lý |
| H9 | Kế toán | Chi chuyển khoản | Lúc được duyệt | 5 ngày làm việc | 3 ngày làm việc | Mốc cuối của `bank_transfer_sla_business_days`, chỉ có khi nhập từ mẫu, form chưa có ô nhập | Báo Quản lý |
| H10 | Kế toán | Chi tiền mặt, khi chính sách cho chi tiền mặt và số tiền trong hạn mức | Lúc được duyệt | 1 ngày làm việc | 1 ngày làm việc | Đề xuất | Báo Quản lý |
| H11 | Tiếp nhận, Quản lý | Xử lý yêu cầu hủy | Lúc khách xin hủy | 1 ngày làm việc | 1 ngày làm việc | Quy định C6 | Báo Quản lý, vẫn chặn chi |
| H12 | Tiếp nhận | Xác nhận đã nhận khiếu nại, sau đó báo tiến độ ít nhất mỗi 2 ngày làm việc | Lúc khách khiếu nại | 1 ngày làm việc | 1 ngày làm việc | Quy định C8 | Báo Quản lý |
| H13 | Tiếp nhận | Hẹn khách nhận lại hàng | Lúc có kết luận trả hàng | 1 ngày làm việc | 1 ngày làm việc | Đề xuất | Báo Quản lý |
| H14 | Khách | Nhận lại hàng | Ngày được hẹn nhận lại | 7 ngày | 7 ngày | Đề xuất | Quản lý xử lý. Chưa đóng Ticket khi cửa hàng còn giữ hàng |
| H15 | Tiếp nhận | Đóng Ticket | Lúc chi xong hoặc khách đã nhận lại hàng | 1 ngày làm việc | 1 ngày làm việc | Đề xuất | Báo Quản lý |

### Cách tính

- Hạn của khách tính theo ngày lịch. Ngày bắt đầu là ngày 0, hết ngày cuối vẫn còn hạn.
- Hạn của nhân viên tính theo ngày làm việc ở C2, bắt đầu từ ngày làm việc kế tiếp.
- Mỗi lúc Ticket chỉ có một hạn đang chạy, thuộc về vai đang phải làm. Sang bước mới thì tính hạn mới.
- GHN hoặc cửa hàng làm trễ thì không tính là khách trễ (C2).
- Phiên bản đã duyệt không sửa được. Muốn đổi hạn thì bấm **Tạo phiên bản kế tiếp**, bản mới chỉ áp dụng cho đơn mua từ ngày hiệu lực.
- Phiên bản không có số của bước nào thì Ticket không hiện hạn ở bước đó và vẫn xử lý bình thường. Không lấy số của phiên bản hay cửa hàng khác.
- Hạn xử lý không làm thay đổi điều kiện hoàn, khoản trừ hay số tiền.

### Phần cần thêm vào form chính sách

Khung đỏ là các ô đang có trên form mà hạn xử lý dùng tới.

![Form chính sách, đánh dấu các ô liên quan tới hạn xử lý](../images/han-xu-ly/form-chinh-sach.png)

Thêm hạn vào chính sách đã duyệt thì bấm **Tạo phiên bản kế tiếp**.

![Chính sách đã duyệt, nút Tạo phiên bản kế tiếp](../images/han-xu-ly/tao-phien-ban-ke-tiep.png)

| Việc | Hiện có trên form | Cần thêm |
|---|---|---|
| Hạn gửi yêu cầu | Ô Hạn hoàn tiền, Hạn đổi hàng lỗi ở nhóm 01 | Không |
| Hạn gửi hàng (H3) và chi chuyển khoản (H9) | Chưa có ô, số nằm trong dữ liệu chính sách | Ô nhập, giữ tên tham số cũ |
| Các hạn đề xuất | Chưa có | Tham số và ô nhập trong một nhóm Hạn xử lý |
| Văn bản đi kèm | Nút Liên kết văn bản cho từng mục | Dùng lại nút này cho các ô hạn mới |

### Hạn của từng vai trong các luồng hoàn tiền

Số ngày lấy theo GocSetUp, "nlv" là ngày làm việc. Ô "–" là vai đó không có việc cần tính hạn. Hai luồng voucher chọn theo ô **Trả một phần đơn có ưu đãi** trong chính sách.

| Luồng | Khách | Tiếp nhận | Kho | Quản lý | Kế toán |
|---|---|---|---|---|---|
| Hoàn tiền cơ bản | Gửi yêu cầu: 7 ngày. Gửi hàng: 7 ngày. Trả lời phương án: 3 ngày | Tiếp nhận: 1 nlv. Gửi phương án: 1 nlv. Đóng: 1 nlv | Nhận và kiểm: 2 nlv | Duyệt: 1 nlv | Chuyển khoản: 5 nlv. Tiền mặt: 1 nlv |
| Voucher, trả lẻ có khấu trừ | Như hoàn tiền cơ bản | Như hoàn tiền cơ bản. Số dư ưu đãi đổi thì tính và gửi lại: 1 nlv | Nhận và kiểm: 2 nlv | Duyệt: 1 nlv | Như hoàn tiền cơ bản, phải tính lại thì tính từ lần duyệt mới |
| Voucher, phải trả cả nhóm | Đồng ý trả thêm món thiếu: 3 ngày. Gửi các món đó: 7 ngày | Báo món còn thiếu: 1 nlv | Kiểm món gửi thêm: 2 nlv | Duyệt khi đủ nhóm: 1 nlv | Chỉ tính sau khi đủ nhóm và đã duyệt |
| Từ chối | Nhận lại hàng: 7 ngày | Hẹn trả hàng: 1 nlv. Đóng: 1 nlv | Nhận và kiểm: 2 nlv | Từ chối kèm lý do: 1 nlv | – |
| Kho chưa thấy lỗi | Gửi thêm ảnh, video: 3 ngày | Yêu cầu bổ sung: 1 nlv | Kiểm lại: 2 nlv từ lúc có bằng chứng mới | Khách không bổ sung thì xét theo chính sách, không có thì từ chối vì thiếu bằng chứng xác thực: 1 nlv | – |
| Sai sê-ri, chưa đăng xuất tài khoản, hoặc có điều kiện chờ xác minh của chính sách | Đăng xuất hoặc phản hồi: 3 ngày | Báo khách: 1 nlv | Nhận và kiểm: 2 nlv. Phải kiểm lại: 2 nlv | Quản lý xác minh sê-ri: 1 nlv | – |
| Thiếu dữ liệu tiền hoặc chính sách | Bổ sung chứng từ: 3 ngày | Báo phần còn thiếu: 1 nlv | Nhận và kiểm: 2 nlv nếu có hàng | Quản lý xử lý phần khách không bổ sung được: 1 nlv | – |
| COD chưa thu tiền | Gửi hàng: 7 ngày nếu đã nhận | Tiếp nhận: 1 nlv. Đóng: 1 nlv | Nhận và kiểm: 2 nlv nếu đã giao | – | – |
| Đổi thông tin sau khi đồng ý hoặc duyệt | Trả lời phương án mới: 3 ngày | Gửi phương án mới: 1 nlv | Kiểm lại nếu cần: 2 nlv | Duyệt lại: 1 nlv | Tính lại từ lần duyệt mới |
| Hủy yêu cầu | Nhận lại hàng: 7 ngày | Trước duyệt, xử lý hủy: 1 nlv. Hẹn trả hàng: 1 nlv | – | Đã duyệt, Quản lý quyết định hủy: 1 nlv | Bị chặn chi, dừng tính hạn |
| Khiếu nại trước khi chi | Trả lời mỗi phương án mới: 3 ngày, tối đa 3 lần khiếu nại | Xác nhận đã nhận: 1 nlv. Báo tiến độ: mỗi 2 nlv | Kiểm lại nếu cần: 2 nlv | Duyệt lại: 1 nlv. Hết 3 lần thì Quản lý hủy và trả hàng | Chỉ tính sau lần duyệt mới |

Ca kiểm tra đúng hạn và quá hạn ở [HX01–HX19](../policy-scenarios.md#han-xu-ly).
