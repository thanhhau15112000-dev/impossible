# 02 · Quy trình nghiệp vụ hoàn tiền

[Phạm vi](design-direction.md) · [Mô hình dữ liệu](data-model.md) · [Nghiệm thu](../acceptance-and-demo.md)

## Phạm vi của module hoàn tiền

Impossible giúp nhân viên trả lời ba câu hỏi cho từng Ticket. Khách có đủ điều kiện hoàn theo chính sách lúc mua không? Có thể hoàn bao nhiêu, dựa trên dữ liệu nào? Hồ sơ đang chờ ai xử lý việc gì?

Cửa hàng quyết định điều kiện nhận trả, chính sách phí, ưu đãi và thẩm quyền duyệt. Impossible tra cứu, đối chiếu bằng chứng, tính và giải thích đề xuất, lưu quyết định và theo dõi kết quả. Khi thiếu căn cứ, chỉ rõ dữ liệu cần bổ sung và chuyển người có quyền xử lý. Các điều kiện riêng như nguyên seal chỉ áp dụng cho chính sách tương ứng.

## Quy trình

### Thiết lập nghiệp vụ cho cửa hàng

Impossible hỗ trợ cửa hàng dùng chính sách đang có, bổ sung phần còn thiếu hoặc bắt đầu từ mẫu đề xuất. Với từng mục, giữ lại quy định đã có và nêu rõ phần cần cửa hàng quyết định. Mẫu gồm điều kiện trả, bằng chứng, kiểm hàng, cách tính tiền, người duyệt và cách bàn giao khi có ngoại lệ.

Cửa hàng xem, chỉnh và duyệt trước khi áp dụng. Agent phân biệt đề xuất với chính sách đã có hiệu lực. Mẫu mới không tự áp dụng cho đơn cũ thiếu chính sách. Nếu thiếu dữ liệu giao nhận, thanh toán hoặc kết nối kho, chỉ rõ bước cần bổ sung hoặc xác minh thủ công.

### Giao diện khách hàng và nhân viên

Khách dùng tài khoản và giao diện của cửa hàng trên Odoo. Từ lịch sử hoặc chi tiết đơn, khách mở yêu cầu, gửi bằng chứng, theo dõi Ticket và xác nhận phương án. Addon hoàn tiền cung cấp biểu mẫu và trang theo dõi mặc định trên portal. Merchant có thể tùy chỉnh giao diện. Tra cứu chưa đăng nhập vẫn chịu giới hạn D05. Nhân viên dùng dashboard và agent trong Odoo để kiểm tra căn cứ, duyệt và xác nhận chi.

### Từ lúc khách cần hỗ trợ đến khi có kết quả

1. **D05 · Tìm đơn.** Tra theo mã đơn, số điện thoại, quét hóa đơn và gửi yêu cầu hỗ trợ ban đầu không cần đăng nhập. Che dữ liệu cá nhân nhạy cảm khi chưa xác minh. Xem lịch sử chi tiết, sửa thông tin nhận tiền và xác nhận phương án hoàn cần xác minh. Tại quầy, nhân viên có thể đối chiếu hóa đơn trực tiếp. Tra cứu không cấp quyền nhận tiền hoặc sửa thông tin. Nhập mã đơn trên hóa đơn, tải ảnh hóa đơn hoặc mở camera để quét ngay trong app. Có hóa đơn thì vẫn tra được đơn dù lúc mua không cung cấp số điện thoại. Nhân viên có quyền cũng có thể tìm các đơn theo số điện thoại.
2. **Gửi yêu cầu.** Từ chi tiết đơn, khách chọn sản phẩm cần hỗ trợ. Khách có thể mô tả vấn đề ngay cả khi chưa biết muốn đổi, bảo hành hay hoàn tiền.
3. **Chọn hướng xử lý.** Agent đối chiếu yêu cầu với chính sách của sản phẩm và nhà cung cấp để hướng dẫn hoàn tiền, đổi hàng, bảo hành hoặc sửa chữa, tư vấn hay chuyển nhân viên. Nếu thiếu thông tin, agent hỏi thêm. Nếu có nhiều phương án phù hợp, khách chọn. Nếu có tranh chấp hoặc chưa có quy định, agent chuyển nhân viên.
4. **Xét hoàn tiền.** Ghi nhận lý do hàng hỏng, giao sai, không đúng mô tả, khách đổi ý hoặc lý do khác kèm mô tả. Khi khách đổi ý, đối chiếu yêu cầu nguyên seal của chính sách áp dụng nếu sản phẩm vốn có seal. Với hàng vốn không có seal, áp dụng D11b.
5. **Theo dõi đến kết quả cuối.** Giữ nguyên phiếu hỗ trợ (Ticket) gốc khi chuyển hướng xử lý. Agent và nhân viên tra lại được các bước đã qua, lý do đổi hướng, trạng thái hiện tại và bên đang xử lý để khách không phải trình bày lại.

### Một Ticket cho mỗi lần yêu cầu trên một đơn

Ticket hoàn gồm các dòng hàng khách chọn trong một lần yêu cầu trên cùng một đơn. Mỗi dòng bán xuất hiện tối đa một lần trong Ticket, có số lượng, lý do, kết quả kiểm hàng và số tiền riêng. Cùng một dòng mua ba chiếc, hôm nay trả một, lần sau trả hai thì mỗi lần có mã Ticket riêng. Hệ thống cộng dồn số lượng và tiền theo dòng bán gốc để tránh hoàn trùng.

Trạng thái và lịch sử thuộc về Ticket. Khách xác nhận phương án, người có quyền duyệt và xác nhận chi một lần cho cả Ticket. Hủy áp dụng cho cả Ticket. Khi trả qua GHN, hàng của Ticket đi chung một vận đơn.

- **Dòng còn vướng:** Một dòng chưa kiểm xong hoặc cần đối chiếu thì cả Ticket dừng ở bước đó.
- **Dòng không được hoàn:** Dòng không đủ điều kiện theo chính sách được bàn giao lại cho khách, các dòng còn lại tiếp tục được hoàn, trừ khi D21a yêu cầu trả cả nhóm ưu đãi.
- **Khách không đồng ý phương án:** Khách yêu cầu xem xét lại hoặc nhận lại toàn bộ hàng của Ticket.

**D31 · Chống trùng từ lúc tạo Ticket hoàn.** Yêu cầu hỗ trợ chưa xác minh chỉ ghi nhận nhu cầu. Khi xác minh được quyền đối với đơn, mới cho chuyển sang yêu cầu hoàn và giữ số lượng. Số lượng khả dụng bằng số đã mua trừ số đã hoàn và số đang yêu cầu hoàn trên dòng gốc. Không chọn lại cùng đơn vị hoặc serial đang có Ticket hoàn hay đã hoàn. Các đơn vị khác cùng mã sản phẩm vẫn được chọn. Tư vấn không giữ số lượng. Khi chuyển từ tư vấn sang hoàn, kiểm tra như lúc tạo mới. Hủy hoặc từ chối hợp lệ thì giải phóng phần chưa hoàn nếu đủ điều kiện. Đang chi hoặc chưa rõ kết quả vẫn giữ. Máy chủ kiểm tra và ghi trong cùng giao dịch để chặn hai yêu cầu đồng thời.

### Nhờ agent hỗ trợ ngay trong app

Người dùng có thể nhắn “Điền giúp phiếu trả con chuột trên hóa đơn này” hoặc “Cho xem giá thực trả và số lượng còn được trả”. Agent đối chiếu đơn gốc trên Odoo rồi chuẩn bị biểu mẫu để kiểm tra trước khi gửi hoặc trả dữ liệu theo quyền truy cập. Xem [nội dung đề xuất](../integration.md).

### Thời hạn và bằng chứng

- **D12a, D12c.** Đọc mốc giao thành công hoặc xác nhận đã nhận hàng và thời điểm gửi yêu cầu. Đối chiếu theo quy định lúc mua của từng đơn. Không yêu cầu mọi cửa hàng tách đơn như GocSetUp.
- **D11a, D11b.** Kiểm tra điều kiện hoàn, hiển thị hướng bảo hành hoặc sửa chữa nếu hết hạn. Ghi nhận tình trạng, dấu hiệu sử dụng và căn cứ khấu hao nếu áp dụng.
- **D14.** Hỗ trợ bộ bằng chứng gồm 1–6 ảnh JPEG (.jpg, .jpeg), PNG hoặc WebP và tối đa 1 video MP4 hoặc MOV. Mặc định tối đa 5 MiB mỗi ảnh, 50 MiB mỗi video, tổng 80 MiB mỗi yêu cầu. Cửa hàng có thể tùy chỉnh dung lượng và thời hạn lưu. Chốt thời hạn lưu riêng cho từng bộ bằng chứng khi tạo bộ. Đóng Ticket thì xóa mềm và bắt đầu đếm thời hạn. Đổi thiết lập chỉ tác động đến bộ mới. Tạm dừng xóa khi mở lại, tranh chấp hoặc đối soát. Giữ lịch sử nghiệp vụ và chứng từ.

### Kiểm hàng trước khi quyết toán

- **D11c · Chưa phát hiện lỗi.** Đây là trạng thái con của yêu cầu báo lỗi. Giữ Ticket mở để khách bổ sung thông tin và nhân viên kiểm tra lại. Không tự đổi lý do, quy lỗi cho khách hay khấu trừ.
- **D17 · Kết quả kiểm hàng.** Từ Ticket, người có quyền có thể yêu cầu agent lập phiếu nhận trả trên Odoo. Nhân viên kho xác nhận thực nhận. Gắn kết quả nhận hàng với dòng bán và Ticket. Ghi riêng tình trạng seal bao bì, tem bảo hành và dấu hiệu sử dụng sai mục đích khi áp dụng. Nếu shop yêu cầu tem nguyên vẹn và không có dấu hiệu lạm dụng, đối chiếu từng điều kiện với bằng chứng. Khi có nghi vấn, chuyển nhân viên xác minh theo D19. Việc phân loại để bán mới, bán hàng đã qua sử dụng hoặc chuyển sửa chữa thuộc cửa hàng. Khấu hao không tự quyết định việc bán lại.
- **D18 · Quyết toán.** Chỉ quyết toán sau khi đã nhận hàng và kiểm kê đầy đủ. Không hoàn tiền trước.

### D15 · Trả tại quầy hoặc đặt Giao Hàng Nhanh (GHN) đến lấy

Khách có thể mang hàng đến quầy hoặc đặt GHN đến lấy ngay trong MVP.

1. Từ Ticket, khách chọn **GHN đến lấy hàng**, điền hoặc xác nhận họ tên, số điện thoại và địa chỉ lấy hàng.
2. Khi khách xác nhận, hệ thống tạo vận đơn trả hàng trên GHN với điểm lấy là địa chỉ của khách và điểm nhận là địa chỉ nhận hàng trả của cửa hàng.
3. Khi GHN trả mã vận đơn, hệ thống lưu mã vào Ticket và hiển thị cho khách để theo dõi. Khách không cần tự tạo hay nhập mã.

Nếu chưa rõ GHN đã tạo vận đơn hay chưa, kiểm tra yêu cầu cũ trước khi gửi lại để tránh đặt lấy hàng hai lần. D16 áp dụng [quyết định C3 của bản demo](refund-policies.md#chot) cho từng loại phí.

### Chính sách và giới hạn hoàn tiền

- **Chính sách.** Áp dụng chính sách khách nhận lúc mua. Với bảo hành, ưu tiên ngày hết hạn đã ghi nhận. Nếu cần tính, dùng tháng theo lịch từ mốc chính sách quy định.
- **Tiền hoàn.** Với voucher hoặc mua gộp, xác định phần thực trả từng món sau ưu đãi. Không hoàn vượt phần thực trả của món đó sau điều chỉnh ưu đãi hoặc tổng tiền thực thu của đơn, kể cả khi trả nhiều lần.

### D21a · Cấu hình chung cho voucher và trả lẻ

Khi thiết lập, merchant chọn cách xử lý theo chương trình. Khi xét Ticket, dùng điều khoản khách nhận lúc mua. Xác định nhóm hàng tham gia ưu đãi và kiểm tra quyền tách trước khi tính tiền.

| Tình huống | Cách xử lý |
| --- | --- |
| Không có voucher hoặc hàng giữ lại vẫn đủ điều kiện | Cho phép trả lẻ nếu đủ điều kiện trả hàng. Giữ ưu đãi còn hiệu lực. |
| Khách đổi ý làm mất điều kiện, chương trình yêu cầu trả cả nhóm | Yêu cầu trả đủ nhóm hưởng ưu đãi. Các món ngoài nhóm vẫn độc lập. |
| Chương trình cho trả lẻ có khấu trừ | Tính lại ưu đãi của hàng giữ lại và trừ phần chênh lệch vào tiền hoàn. Khi mất toàn bộ voucher, khách giữ hàng theo giá trước voucher. |
| Khoản hoàn lẻ không đủ bù ưu đãi cần thu hồi | Yêu cầu trả toàn bộ nhóm hưởng ưu đãi. Không chi riêng, không tự truy thu và không đóng Ticket bằng khoản hoàn 0đ. |
| Combo bắt buộc mua cùng nhau | Trả cả combo theo điều khoản đã công bố. |
| Lỗi do shop hoặc nhà sản xuất | Xét ngoại lệ đổi trả, bảo hành theo chính sách, chuyển nhân viên nếu thiếu căn cứ. |

**Ví dụ.** A giá 950.000đ, B giá 50.000đ, voucher giảm 100.000đ. Trả riêng B thiếu 50.000đ để bù ưu đãi. Khách phải trả cả A và B. Nếu cả hai đủ điều kiện và không có khấu trừ khác, tổng hoàn là 900.000đ. Các món ngoài nhóm không bị yêu cầu trả.

Các dòng cùng nhóm ưu đãi nằm trên một Ticket được tính chung một lượt. Khi đề xuất, duyệt và chi, đối chiếu thêm các lần hoàn cùng nhóm ở Ticket khác, các khoản đang xử lý và giá trị hàng giữ lại. Nếu Ticket khác làm thay đổi phép tính, tính lại và áp dụng D26 trước khi chi. Không đồng thời quyết toán hai Ticket trên cùng số dư cũ.

- **Cách tính khi cho phép khấu trừ.** Nếu điều khoản voucher yêu cầu thu hồi khi đơn còn lại mất điều kiện, chỉ trừ phần ưu đãi mất hiệu lực trên hàng giữ lại, loại trừ khoản đã thu hồi. Không trừ lại ưu đãi đã phản ánh trong giá thực trả của món trả. Ghi rõ từng khoản trên Ticket.
  - Nếu hóa đơn chỉ có một voucher bị thu hồi toàn bộ lần đầu, khoản thu hồi bằng tổng trước voucher trừ thực trả trên cùng phần hàng. Lấy giá hàng trả **trước voucher** trừ khoản thu hồi này. Nếu dùng giá sau phân bổ, chỉ trừ phần mất hiệu lực trên hàng giữ lại. Không áp dụng cả hai cách. Tách phí vận chuyển và ưu đãi khác khi đối chiếu.
  - Ví dụ A và B giá 600.000đ và 400.000đ, sau voucher còn 540.000đ và 360.000đ. Trả B làm mất ưu đãi 60.000đ trên A. Tiền hoàn B là 360.000đ − 60.000đ = 300.000đ.

- **D23 · Độ chính xác.** Tính theo đơn vị tiền tệ của giao dịch. VND tính đến đồng. Phân bổ phần dư một lần, giữ tổng khớp và không làm tròn nghìn.
- **D21a · Trả hết đơn qua nhiều lần.** Tổng tiền hoàn hàng bằng thực thu cho toàn bộ hàng đủ điều kiện trừ tổng khấu hao và khoản khấu trừ hợp lệ. Lần cuối chỉ hoàn phần còn thiếu sau các lần đã chi. Không trừ lại voucher đã phản ánh trong thực thu hoặc tính bồi thường riêng vào tiền hoàn hàng.
  - Ví dụ trên, trả nốt A thì hoàn 900.000 − 300.000 = 600.000đ. Nếu A chịu khấu hao 50.000đ thì hoàn 550.000đ, tổng hai lần 850.000đ.

### Xử lý ngoại lệ và quyền của agent

- **D19 · Chênh lệch khi kiểm hàng.** Lưu riêng mô tả của khách và kết quả kiểm định. Khi có sai lệch hoặc tranh chấp, nhân viên xem xét và quyết định. Agent tìm đơn gốc, ảnh, biên bản và chính sách lúc mua, chỉ ra điểm khác biệt kèm nguồn để nhân viên đối chiếu và giải thích cho khách.
- **D20 · Hỗ trợ sau khi từ chối hoàn do lỗi của khách.** Khi nhân viên xác nhận lỗi do khách và chính sách không cho hoàn tiền, agent giải thích căn cứ và đề xuất các lựa chọn sau trên Ticket gốc.
  - Khách giữ sản phẩm hoặc nhận lại nếu cửa hàng đang giữ. Chỉ đề xuất tiếp tục sử dụng khi nhân viên xác nhận sản phẩm còn dùng được an toàn.
  - Nếu chính sách cửa hàng cho phép, agent đề xuất bảo hành hoặc sửa chữa và nêu rõ có phí hay miễn phí. Nếu có phí, cửa hàng báo giá và chờ khách đồng ý trước khi sửa.
  - Ghi lựa chọn của khách và bên tiếp nhận trên Ticket. Nếu khách phản đối kết luận, chuyển nhân viên xem xét theo D19.
- **D24 · Khoản bồi thường thêm.** Ticket ghi riêng khoản bồi thường trong trường “Bồi thường thêm” (extra_refund). Khoản này không làm tăng hạn mức hoàn theo giá thực trả và được theo dõi tách khỏi tiền hoàn hàng.
- **D26 · Thay đổi phương án đã đồng ý.** Khi đổi số tiền hoặc phương thức hoàn, thông báo cho khách qua email hoặc SMS, nêu phương án cũ và mới. Chờ khách xác nhận lại trước khi áp dụng. Lưu nội dung và thời điểm xác nhận. Gửi thông báo thành công chưa có nghĩa là khách đã đồng ý.
- **D34 · Khiếu nại.** Trước khi chi, xem xét lại phương án. Nếu đã chi, tạo yêu cầu điều chỉnh liên kết với Ticket gốc và giữ nguyên lịch sử. Từ ngày 29/12/2026 đã bỏ: sau khi chi không nhận khiếu nại về kết quả.
- **D36 · Quyền của agent.** Agent được tra cứu, phân tích, đề xuất và điền biểu mẫu theo quyền người dùng. Agent chỉ tạo nháp sau khi người có quyền xác nhận nội dung. Nháp chưa giữ số lượng. Người dùng gửi yêu cầu hoàn qua biểu mẫu sau xác minh. Agent chỉ được lập phiếu nhận trả theo D17 với xác nhận của người có quyền. Agent không xác nhận nhập kho, duyệt hoàn hoặc chi tiền.

### Người duyệt và theo dõi kết quả

- **D28 · Quyền bổ sung.** Cấp riêng quyền tiếp nhận, kiểm định, phê duyệt, xác nhận chi, quản trị và báo cáo trên vai trò hiện có. Một người có thể kiêm nhiệm. Cửa hàng có thể yêu cầu tách người lập, duyệt và chi. Quyền bổ sung không bỏ qua yêu cầu tách người hoặc mở thêm công cụ duyệt và chi cho agent.
- **D27 · Hồ sơ trình duyệt.** Agent tổng hợp kết quả kiểm hàng, chính sách lúc mua, số tiền và phép tính, lịch sử hoàn, dữ liệu thiếu hoặc mâu thuẫn. Thể hiện trọng số bằng mức ảnh hưởng (bắt buộc, quan trọng, tham khảo), kèm màu, nhãn và lý do cho từng cảnh báo. Người duyệt có thể mở từng nguồn và hỏi sâu theo quyền. Mức ảnh hưởng và màu chỉ hỗ trợ xem xét. Mọi khoản hoàn đều cần con người duyệt.
- **D32 · Chi tiền.** Người có quyền kiểm tra người nhận, số tiền, phương thức và xác nhận chuyển tiền. Tách việc duyệt khỏi xác nhận chi. Chỉ ghi đã hoàn khi có kết quả thành công. Nếu chưa rõ kết quả thì đối soát giao dịch cũ, không tự chuyển lại.
- **D33 · Đóng Ticket.** Hoàn tất nghĩa vụ về hàng và tiền hoặc bàn giao có xác nhận. Nếu còn giữ hàng chờ trả khách thì giữ mở. COD chưa thu không tạo giao dịch 0đ để đóng Ticket.
- **D35 · Dashboard trong module Refund trên Odoo.** Hiển thị Ticket theo trạng thái, thời gian xử lý, tỷ lệ trả theo sản phẩm và lý do, tiền đã hoàn, bồi thường, khoản chờ chi và khoản cần đối soát. Người dùng mở danh sách liên quan hoặc hỏi agent theo cùng quyền truy cập.

**Quy ước demo cho D26, D28 và D31–D34.** Khi chủ đơn yêu cầu hủy, phân biệt đã chuyển đề nghị cho kế toán với đã bắt đầu chi. Xem [các thời điểm xin hủy, trách nhiệm bàn giao và quyết định cho bản demo](refund-policies.md#huy). Tiếp nhận yêu cầu hủy chưa đồng nghĩa với đã hủy xong.

## Vòng đời Ticket

| Bước | Khi nào chuyển tiếp |
| --- | --- |
| Tiếp nhận | Khách có thể hỏi trước khi xác minh. Đối chiếu quyền với đơn trước khi giữ hàng trên yêu cầu hoàn. |
| Chờ bổ sung hoặc kiểm hàng | Ghi rõ dữ kiện thiếu, ai xử lý và hướng xử lý. Chưa phát hiện lỗi là kết quả tạm thời. |
| Chờ xác nhận phương án | Hiển thị tiền, khoản trừ, phương thức và căn cứ. Lưu phiên bản khách đồng ý. |
| Chờ duyệt | Người có quyền duyệt đúng phương án hoặc ghi lý do từ chối. Dữ liệu thay đổi thì tính lại và xin xác nhận lại khi D26 áp dụng. |
| Đã duyệt → Đang chi | Kiểm tra lại số dư và quyền trước khi lập chứng từ mô phỏng. Mất phản hồi thì chờ đối soát. |
| Đã hoàn hoặc đã bàn giao | Kiểm tra nghĩa vụ còn lại theo D33. Từ chối hoặc hủy không xóa lịch sử. |

## Nội dung cửa hàng thiết lập

Cửa hàng chọn tham số, chọn phương án có sẵn hoặc bổ sung addon nếu cần nguồn dữ liệu đặc thù. Mẫu GocSetUp trong DoAnJS là ví dụ riêng.

- **D12a, D12b, D16.** Quy tắc chọn mốc nhận, hạn bàn giao và bên chịu từng khoản vận chuyển.
- **D21b, D22.** Quyền tách combo, xử lý quà tặng, căn cứ và cách cộng dồn phí.
- **D10, D25a, D25b.** Đơn vị xét hạn mức, quy tắc cảnh báo tần suất và cách đếm nếu bật.
- **D29.** Phương thức chi được phép, điều kiện quỹ và hạn mức.
