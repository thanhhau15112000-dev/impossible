# Định hướng sản phẩm

## Bài toán

Với yêu cầu trả một con chuột mua chung đơn với laptop, số tiền cần hoàn phụ thuộc vào giá khách thực trả cho con chuột. Trong khi đó, tình trạng hàng do cửa hàng xác nhận, còn kết quả chi tiền nằm ở cổng thanh toán hoặc bộ phận kế toán. Khi thông tin nằm rải rác như vậy, nhân viên hỗ trợ phải hỏi lại từng bên mỗi lần khách liên hệ.

## Đối tượng và phạm vi

Sản phẩm hướng tới nhà bán lẻ công nghệ có website và đội hỗ trợ sau bán hàng. Phạm vi hiện tại là trả hàng sau khi khách đã nhận, với website Góc Setup làm môi trường thử nghiệm.

Mỗi yêu cầu có một hồ sơ dùng chung cho các bộ phận. Theo đó, cửa hàng ghi kết quả kiểm hàng để người duyệt biết chính xác món nào đủ điều kiện trả. Kế toán xem khoản nào đã được duyệt và cập nhật kết quả chi để bộ phận hỗ trợ trả lời khách.

## Quy trình tham chiếu tại Việt Nam

| Nguồn | Quy trình công bố | Yêu cầu rút ra cho hồ sơ |
| --- | --- | --- |
| FPT Shop | Khách mang sản phẩm và thông tin mua hàng đến cửa hàng để kiểm tra. Cửa hàng hoàn tất đổi trả sau khi khách đồng ý phương án; khách nhận tiền tại quầy, qua chuyển khoản hoặc về nguồn thanh toán ban đầu. | Hồ sơ lưu cả kết quả kiểm hàng lẫn cách khách nhận tiền. |
| Haravan | Thao tác hoàn trả ghi nhận số lượng, giá trị và cập nhật tồn kho. | Kết quả nhận hàng và kết quả chi tiền được theo dõi tách biệt. |
| Shopee | Sàn có thể yêu cầu bằng chứng, xem xét yêu cầu và nhận phản hồi từ người bán. | Đơn từ sàn cần thêm bước xử lý theo quyền của nền tảng nếu mở rộng sau này. |

Các nguồn trên chỉ mô tả quy trình công khai. Cách phân quyền nội bộ, công cụ đang dùng và cách đối soát của từng doanh nghiệp cần xác minh với đội vận hành.

[Chính sách đổi trả FPT Shop](https://fptshop.com.vn/ho-tro/chinh-sach-doi-san-pham) · [Chính sách thanh toán FPT Shop](https://fptshop.com.vn/ho-tro/chinh-sach-thanh-toan) · [Hướng dẫn xử lý đơn Haravan](https://help.haravan.com/docs/orders/order-flow/quy-trinh-xu-ly-don-hang/) · [Chính sách trả hàng và hoàn tiền Shopee](https://help.shopee.vn/portal/4/article/77251)

## Vai trò của agent

Khi khách nhắn “chuột bị lỗi, tôi gửi lại rồi mà chưa thấy tiền”, agent tra xem đơn đã có hồ sơ hoàn tiền hay chưa và hồ sơ đang ở bước nào. Nếu cửa hàng đã nhận chuột nhưng kế toán chưa chi, agent soạn câu trả lời theo đúng trạng thái đó. Nếu chưa có xác nhận nhận hàng, hồ sơ ghi rõ đang chờ cửa hàng kiểm tra.

Agent chỉ tra cứu, đề xuất và soạn phản hồi. Việc kiểm tra quyền, tính tiền và gửi yêu cầu chi do backend thực hiện. Với ca đủ dữ liệu và có quy tắc rõ ràng, doanh nghiệp có thể thiết lập quy tắc duyệt tự động thay cho bước duyệt thủ công.

Giá trị của agent được đo bằng thời gian nhân viên tiết kiệm và số đề xuất phải sửa, đồng thời đối chiếu số tiền đã chi và trạng thái cuối của hồ sơ. Lý do là một câu trả lời đúng về câu chữ vẫn có thể đi kèm giao dịch sai. Phương pháp đo chi tiết nằm ở [Nghiệm thu và demo](acceptance-and-demo.md#đánh-giá-đóng-góp-của-agent). [Anthropic — Đánh giá agent](https://www.anthropic.com/research/demystifying-evals-for-ai-agents)

## Hướng mở rộng

Từ ca trả một món, sản phẩm có thể mở rộng sang trả nhiều món trong cùng đơn, trả tại chi nhánh khác và cho khách chọn cách nhận tiền. Khi dữ liệu đơn hàng và lịch sử hồ sơ đã dùng chung được, các nghiệp vụ sau bán hàng khác có thể kế thừa phần này.

| Nghiệp vụ | Dữ liệu cần bổ sung |
| --- | --- |
| Hủy đơn | Trạng thái bàn giao cho đơn vị vận chuyển. |
| Đổi hàng | Tồn kho và phần chênh lệch giá. |
| Bảo hành | Số sê-ri và kết quả kiểm tra kỹ thuật. |

Mỗi nghiệp vụ chỉ chuyển sang bước thực thi khi doanh nghiệp có đủ dữ liệu và cấp được quyền tương ứng.
