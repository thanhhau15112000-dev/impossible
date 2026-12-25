# Phân loại yêu cầu của khách

> Tài liệu này theo bản D3. Quy tắc tự duyệt trong bản đó không còn áp dụng, mọi khoản hoàn đều do người có quyền duyệt. Bản đang dùng: [Quy trình nghiệp vụ](https://github.com/thanhhau15112000-dev/impossible/blob/staging/docs/design/business-baseline.md).

Khi khách gửi một yêu cầu, việc đầu tiên là xác định khách cần gì: muốn lấy lại tiền, muốn đổi sản phẩm, cần sửa chữa, chỉ hỏi thông tin, hay đang có vấn đề cần người xử lý. Đây là bước 3 trong [Quy trình xử lý](refund-workflow.md). Phân loại đúng thì yêu cầu đi đúng hướng ngay từ đầu, nhân viên không phải chuyển qua chuyển lại.

Yêu cầu có thể đến từ cổng khách hàng hoặc do nhân viên nhập tại quầy. Agent hỗ trợ phân loại bằng nội dung yêu cầu và dữ liệu đã được kiểm tra. Khi thiếu căn cứ hoặc có lỗi, agent báo ngay cho nhân viên và dừng thao tác tự động.

## 1. Năm nhóm yêu cầu

**Hoàn tiền.** Khách muốn trả hàng và lấy lại tiền, yêu cầu còn trong 7 ngày và chính sách cho phép trả. Hồ sơ hoàn tiền chỉ được ghi trong quy trình portal hoặc khi nhân viên yêu cầu tạo sau khi xác nhận dữ liệu.

**Đổi sản phẩm.** Sản phẩm bị lỗi và khách muốn đổi cái mới, hoặc sản phẩm bị lỗi trong khoảng ngày 8 đến ngày 30, khi chính sách chỉ cho đổi chứ không cho trả. Agent gợi ý sản phẩm cùng mẫu hoặc mẫu tương đương còn hàng.

**Sửa chữa.** Sản phẩm bị lỗi sau 30 ngày nhưng vẫn còn bảo hành, hoặc bị hư do lỗi người dùng. Agent gợi ý cách xử lý và giấy tờ cần chuẩn bị. Việc tạo phiếu cần yêu cầu và xác nhận của nhân viên.

**Tư vấn.** Khách chỉ hỏi thông tin, hoặc khách muốn trả hàng nhưng chính sách không cho phép, ví dụ key phần mềm đã kích hoạt, tai nghe nhét tai đã mở hộp, hay đã quá hạn trả. Agent trả lời kèm mã quy định và không tạo hồ sơ.

**Chuyển nhân viên.** Khách khiếu nại gay gắt, nội dung có dấu hiệu bất thường, hoặc hệ thống không tìm được đơn hàng. Agent không tự trả lời mà đưa phiếu vào hàng chờ của nhân viên.

## 2. Phân chia việc giữa AI và code

Agent dùng mô hình AI cho những việc cần hiểu ngôn ngữ. Cụ thể, AI đọc nội dung khách viết để đoán khách đang hỏi, đang yêu cầu, đang khiếu nại hay đang gửi nội dung bất thường. AI cũng đoán khách muốn lấy tiền hay muốn đổi, và khách mô tả lỗi như thế nào. Nếu khách gửi ảnh, AI mô tả lỗi nhìn thấy trong ảnh để nhân viên tham khảo.

Những việc liên quan đến thời hạn và điều kiện thì do code tính, vì đây là các phép tính chắc chắn và cần kiểm thử được. Code tính số ngày từ khi nhận hàng, xem sản phẩm thuộc loại nào, còn bảo hành bao lâu, rồi đưa ra nhóm cuối cùng.

## 3. Thứ tự xét

Code xét lần lượt các câu hỏi dưới đây. Gặp câu nào có câu trả lời là "có" thì dừng lại và lấy nhóm tương ứng.

1. Khách đang khiếu nại hoặc nội dung có dấu hiệu bất thường? Nếu có, **chuyển nhân viên**.
2. Khách chỉ hỏi thông tin? Nếu có, **tư vấn**.
3. Không tìm được đơn hàng, hoặc không xác minh được chủ đơn? Nếu có, **chuyển nhân viên**.
4. Sản phẩm là key phần mềm hoặc thẻ cào? Nếu có, **tư vấn** và giải thích quy định CS-3.1.
5. Khách tả lỗi do mình gây ra, như làm rơi hay làm vào nước? Nếu có, **sửa chữa** có tính phí.
6. Còn trong 7 ngày, sản phẩm lỗi và khách muốn đổi? Nếu có, **đổi sản phẩm**.
7. Còn trong 7 ngày, sản phẩm không lỗi và là tai nghe nhét tai? Nếu có, **tư vấn** và giải thích quy định CS-3.2.
8. Còn trong 7 ngày? Nếu có, **hoàn tiền**.
9. Từ ngày 8 đến ngày 30 và sản phẩm lỗi? Nếu có, **đổi sản phẩm**.
10. Sau 30 ngày, sản phẩm lỗi và còn bảo hành? Nếu có, **sửa chữa**.
11. Các trường hợp còn lại, thường là quá hạn mà sản phẩm không lỗi, được xếp vào **tư vấn** để giải thích chính sách cho khách.

Khi agent thiếu căn cứ, gặp dữ liệu mâu thuẫn hoặc trả kết quả sai định dạng, hệ thống báo ngay cho nhân viên. Agent dừng bước đang thực hiện để nhân viên kiểm tra.

Ví dụ: Khách viết "Điện thoại Samsung mua 12 ngày rồi giờ loa bị rè, cho mình trả lấy tiền". AI hiểu đây là yêu cầu, khách muốn lấy tiền, sản phẩm bị lỗi. Code tính được 12 ngày, nằm trong khoảng ngày 8 đến 30. Kết quả là nhóm **đổi sản phẩm**, vì chính sách chỉ cho đổi trong khoảng thời gian này. Agent trả lời khách rằng cửa hàng không nhận trả tiền nhưng sẽ đổi máy mới cùng mẫu (CS-2.2).

Kết quả agent trả về có dạng như sau, để module Odoo đọc và hiển thị:

```json
{"label": "exchange", "confidence": 0.86, "intent": "yeu_cau", "muon": "tien", "so_ngay": 12,
 "reasons": ["Đã 12 ngày, quá hạn trả 7 ngày", "Lỗi nhà sản xuất, còn trong hạn đổi 30 ngày"],
 "policy_refs": ["CS-2.2"], "suggestion": "Đổi Samsung Galaxy A56 cùng mẫu. Nếu hết hàng, gợi ý mẫu giá chênh không quá 10%."}
```

## 4. Gợi ý agent đưa ra cho từng trường hợp

Khi cần đổi sản phẩm và mẫu đó còn hàng, agent nêu tên mẫu và số lượng còn trong kho. Nếu mẫu đó đã hết, agent gợi ý tối đa ba mẫu cùng loại, giá chênh không quá 10% và còn hàng. Trong dữ liệu mẫu, sản phẩm SP06 và SP14 được để tồn kho bằng 0 để kiểm thử trường hợp này.

Khi khách gặp vấn đề do cách sử dụng, ví dụ không biết kết nối Bluetooth, agent gửi hướng dẫn ngắn và đề nghị nhân viên gọi lại nếu khách vẫn chưa làm được.

Khi sản phẩm cần bảo hành, agent cho khách biết thời hạn bảo hành còn lại, giấy tờ cần mang theo và thời gian sửa dự kiến theo Điều 7 của chính sách.

## 5. Đánh giá độ chính xác

Nhóm chuẩn bị 80 phiếu yêu cầu mẫu có sẵn đáp án trong `data/mau/tickets_phan_loai.csv`. Trong đó, 30 phiếu được nhóm viết và kiểm tra bằng tay, 50 phiếu được sinh tự động với mỗi nhóm 10 phiếu. Agent đạt yêu cầu khi phân loại đúng ít nhất 80% số phiếu, không có phiếu nào thuộc nhóm "chuyển nhân viên" bị xử lý tự động, và không có phiếu nào bị xếp nhầm thành hoàn tiền tự động.
