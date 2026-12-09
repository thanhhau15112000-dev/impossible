# Định hướng sản phẩm

## Bài toán

Với một yêu cầu trả chuột mua chung đơn laptop, số tiền cần hoàn phụ thuộc vào giá khách thực trả cho con chuột. Tình trạng hàng do cửa hàng xác nhận, còn kết quả chi tiền nằm ở hệ thống thanh toán hoặc bộ phận tài chính. Nếu thông tin nằm rải rác, nhân viên hỗ trợ phải hỏi từng bên mỗi khi khách gọi lại.

Sản phẩm dành cho nhà bán lẻ công nghệ có website và đội hỗ trợ sau mua. Mỗi yêu cầu có một hồ sơ dùng chung. Khi cửa hàng nhận chuột, kết quả kiểm hàng được ghi lại để người duyệt biết chính xác món nào đủ điều kiện trả. Đến lượt mình, tài chính có thể xem khoản nào đã được duyệt rồi cập nhật kết quả chi cho bộ phận hỗ trợ. Website bán đồ công nghệ hiện có là nơi thử luồng này.

## Quy trình tham chiếu tại Việt Nam

Tại FPT Shop, khách mang sản phẩm và thông tin mua hàng đến cửa hàng để được kiểm tra. Sau khi khách đồng ý với phương án, cửa hàng mới hoàn tất việc đổi trả. Khách có thể nhận tiền tại quầy, qua chuyển khoản hoặc về nguồn thanh toán ban đầu theo chính sách công bố. Quy trình này cho thấy vì sao hồ sơ cần lưu cả kết quả kiểm hàng lẫn cách khách sẽ nhận tiền. [Chính sách đổi trả FPT Shop](https://fptshop.com.vn/ho-tro/chinh-sach-doi-san-pham) · [Chính sách thanh toán FPT Shop](https://fptshop.com.vn/ho-tro/chinh-sach-thanh-toan)

Với nhà bán hàng dùng Haravan, thao tác hoàn trả ghi nhận số lượng, giá trị và cập nhật tồn kho. Trong hồ sơ của dự án, kết quả nhận hàng và kết quả chi tiền vì thế được theo dõi riêng. Nếu sau này tiếp nhận đơn từ sàn, cần thêm bước xử lý theo quyền của nền tảng. Chẳng hạn, Shopee có thể yêu cầu bằng chứng, xem xét yêu cầu rồi nhận phản hồi từ người bán. [Hướng dẫn xử lý đơn Haravan](https://help.haravan.com/docs/orders/order-flow/quy-trinh-xu-ly-don-hang/) · [Chính sách trả hàng và hoàn tiền Shopee](https://help.shopee.vn/portal/4/article/77251)

Các nguồn trên mô tả quy trình công khai. Cách phân quyền nội bộ, công cụ đang dùng và cách đối soát của từng doanh nghiệp cần xác minh với đội vận hành.

## Vai trò của agent

Khi khách nói “chuột bị lỗi, tôi gửi lại rồi mà chưa thấy tiền”, agent tra xem đơn đã có hồ sơ hoàn tiền hay chưa. Nếu cửa hàng đã nhận chuột nhưng kế toán chưa chi, agent soạn câu trả lời theo trạng thái đó. Nếu chưa thấy xác nhận nhận hàng, hồ sơ ghi rõ đang chờ cửa hàng kiểm tra. Với ca đã đủ dữ liệu và có quy tắc rõ, backend có thể xử lý trực tiếp. Việc kiểm tra quyền, tính tiền và gửi yêu cầu hoàn đều do backend thực hiện.

Để biết agent có giúp được việc hay không, cho nhân viên xử lý cùng một tập hồ sơ bằng biểu mẫu thông thường và bằng đề xuất từ agent. Đo thời gian nhân viên bỏ ra và số đề xuất họ phải sửa. Đối chiếu cả số tiền đã chi và trạng thái cuối của hồ sơ, vì một bản trả lời đúng câu chữ vẫn có thể đi kèm giao dịch sai. [Anthropic — Đánh giá agent](https://www.anthropic.com/research/demystifying-evals-for-ai-agents)

## Mở rộng trong ngành bán lẻ công nghệ

Từ một ca trả chuột, có thể mở rộng sang trả nhiều món trong cùng đơn, trả ở chi nhánh khác và chọn cách nhận tiền. Khi đã dùng chung được dữ liệu đơn hàng và lịch sử hồ sơ, các nghiệp vụ sau mua khác có thể dùng lại phần đó. Hủy đơn cần biết hàng đã giao cho bên vận chuyển chưa. Đổi hàng cần kiểm tồn và tính chênh lệch. Bảo hành cần số sê-ri và kết quả kiểm tra kỹ thuật. Mỗi nghiệp vụ chỉ tiến tới bước thực thi khi doanh nghiệp có dữ liệu và cấp được quyền tương ứng.
