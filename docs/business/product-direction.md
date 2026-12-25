# Định hướng sản phẩm

> Tài liệu này theo bản D3. Quy tắc tự duyệt trong bản đó không còn áp dụng, mọi khoản hoàn đều do người có quyền duyệt. Bản đang dùng: [Định hướng và phạm vi](https://github.com/thanhhau15112000-dev/impossible/blob/staging/docs/design/design-direction.md).

## Bài toán

Khi khách yêu cầu trả một con chuột mua chung đơn với laptop, số tiền hoàn phụ thuộc vào giá thực trả của riêng con chuột đó sau khuyến mãi. Phần xác nhận tình trạng hàng lại nằm ở cửa hàng, còn kết quả chi tiền nằm ở bộ phận kế toán. Do dữ liệu phân tán như vậy, nhân viên hỗ trợ phải hỏi chéo từng bộ phận mỗi lần khách theo dõi tiến độ.

## Đối tượng và phạm vi

Sản phẩm hướng tới các nhà bán lẻ công nghệ bán hàng qua website và tại cửa hàng, quản lý đơn hàng, kho và hóa đơn trên Odoo, có đội hỗ trợ sau bán hàng. Phạm vi hiện tại tập trung vào nghiệp vụ sau bán hàng (trả, đổi, sửa, tư vấn) cho khách mua online và tại quầy, chạy trên Odoo 19 CE với dữ liệu mô phỏng.

Mỗi yêu cầu trả hàng có một hồ sơ dùng chung giữa các bộ phận: cửa hàng cập nhật kết quả kiểm hàng để người duyệt biết món nào đủ điều kiện hoàn, còn kế toán theo dõi các khoản đã duyệt và cập nhật kết quả chi để bộ phận hỗ trợ trả lời khách.

## Quy trình tham chiếu tại Việt Nam

| Nguồn | Quy trình công bố | Yêu cầu rút ra cho hồ sơ |
| --- | --- | --- |
| FPT Shop | Khách mang sản phẩm và thông tin mua hàng đến cửa hàng kiểm tra. Sau khi hai bên thống nhất phương án, cửa hàng hoàn tất đổi trả; khách nhận tiền tại quầy, chuyển khoản hoặc về nguồn thanh toán ban đầu. | Hồ sơ cần lưu cả kết quả kiểm hàng lẫn phương thức nhận tiền của khách. |
| Haravan | Thao tác hoàn trả ghi nhận riêng số lượng, giá trị hoàn và cập nhật tồn kho. | Kết quả nhận lại hàng và kết quả chi tiền phải được theo dõi tách biệt. |
| Shopee | Sàn có thể yêu cầu bằng chứng, trực tiếp xem xét yêu cầu và nhận phản hồi từ người bán. | Đơn từ sàn cần đi theo luồng tranh chấp và phân quyền của nền tảng thay vì shop tự quyết một chiều nếu mở rộng sau này. |

Các nguồn trên chỉ phản ánh quy trình công bố công khai; cách phân quyền nội bộ, công cụ vận hành và quy trình đối soát thực tế của từng doanh nghiệp vẫn cần xác minh trực tiếp với đội vận hành.

Tham khảo: [Chính sách đổi trả FPT Shop](https://fptshop.com.vn/ho-tro/chinh-sach-doi-san-pham) · [Chính sách thanh toán FPT Shop](https://fptshop.com.vn/ho-tro/chinh-sach-thanh-toan) · [Hướng dẫn xử lý đơn Haravan](https://help.haravan.com/docs/orders/order-flow/quy-trinh-xu-ly-don-hang/) · [Chính sách trả hàng và hoàn tiền Shopee](https://help.shopee.vn/portal/4/article/77251)

## Vai trò của agent

Khi khách hỏi "chuột bị lỗi, tôi gửi lại rồi mà chưa thấy tiền", agent kiểm tra xem đơn hàng đã có hồ sơ hoàn tiền hay chưa và đang dừng ở bước nào. Nếu cửa hàng đã nhận chuột nhưng kế toán chưa chi, agent soạn câu trả lời đúng theo trạng thái đó; nếu chưa có xác nhận từ cửa hàng, hồ sơ hiển thị rõ đang chờ kiểm hàng.

Agent chỉ làm nhiệm vụ tra cứu, lập đề xuất và soạn phản hồi. Module Odoo vẫn nắm phần kiểm tra quyền, tính lại số tiền và tạo chứng từ chi. Với các ca đủ dữ liệu và có quy tắc rõ ràng, doanh nghiệp có thể cấu hình quy tắc duyệt tự động thay cho bước duyệt thủ công.

Hiệu quả của agent được đo bằng thời gian nhân viên tiết kiệm được và số đề xuất phải chỉnh sửa, đồng thời đối chiếu chéo với số tiền đã chi và trạng thái cuối của hồ sơ vì một câu trả lời trôi chảy vẫn có thể đi kèm giao dịch sai. Chi tiết cách đo nằm ở [Nghiệm thu và demo](../testing/test-strategy.md#đánh-giá-đóng-góp-của-agent), tham khảo thêm từ [Anthropic: Đánh giá agent](https://www.anthropic.com/research/demystifying-evals-for-ai-agents).

## Hướng mở rộng

Bản hiện tại đã xử lý trả hàng, gợi ý đổi hàng và chuyển bảo hành cho đơn online lẫn đơn tại quầy. Hệ thống có thể mở rộng tiếp sang trả hàng tại chi nhánh khác hoặc cho khách tự chọn phương thức nhận tiền. Khi cấu trúc đơn hàng và lịch sử hồ sơ đã dùng chung được, các nghiệp vụ sau bán hàng khác cũng có thể kế thừa mô hình này nếu doanh nghiệp cung cấp đủ dữ liệu và cấp quyền tương ứng cho từng nghiệp vụ:

| Nghiệp vụ | Dữ liệu cần bổ sung |
| --- | --- |
| Hủy đơn | Trạng thái bàn giao cho đơn vị vận chuyển. |
| Đổi hàng | Tồn kho và phần chênh lệch giá. |
| Bảo hành | Số sê-ri và kết quả kiểm tra kỹ thuật. |
