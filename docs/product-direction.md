# Định hướng sản phẩm

## Bài toán

Khi khách yêu cầu hoàn tiền, nhân viên bán lẻ thường phải tìm đơn, xác định món khách muốn trả, kiểm tra chính sách, chờ kết quả kiểm hàng và theo dõi khoản hoàn. Nếu khách liên hệ lại, nhân viên cần biết hồ sơ đang chờ khách bổ sung thông tin, chờ cửa hàng xác nhận hay chờ kết quả thanh toán.

Sản phẩm phục vụ nhà bán lẻ công nghệ có website bán hàng và đội hỗ trợ sau mua. Nhân viên hỗ trợ cần một hồ sơ đủ thông tin để tiếp tục xử lý. Cửa hàng hoặc kho cần biết phải kiểm món nào và ghi nhận kết quả ở đâu. Người duyệt và bộ phận tài chính cần truy được số tiền, căn cứ phê duyệt và kết quả thực hiện. Website bán đồ công nghệ hiện có là môi trường tích hợp đầu tiên của dự án.

## Quy trình tham chiếu tại Việt Nam

FPT Shop công bố quy trình tiếp nhận sản phẩm và thông tin mua hàng, kiểm tra tình trạng, trao đổi phương án rồi hoàn tất khi khách đồng ý. Các phương thức được công bố gồm tiền mặt tại cửa hàng, chuyển khoản và hoàn về nguồn thanh toán ban đầu. Đây là cơ sở để mô hình hóa việc bàn giao giữa hỗ trợ, nơi nhận hàng và bên thực hiện hoàn tiền. [Chính sách đổi trả FPT Shop](https://fptshop.com.vn/ho-tro/chinh-sach-doi-san-pham) · [Chính sách thanh toán FPT Shop](https://fptshop.com.vn/ho-tro/chinh-sach-thanh-toan)

Hướng dẫn Haravan mô tả việc ghi nhận hoàn trả theo số lượng và giá trị, cập nhật tồn kho và báo cáo. Vì vậy, thiết kế cần có chỗ ghi nhận hàng đã trả và chỗ ghi nhận tiền đã hoàn. Khi đơn đến từ sàn, quyền quyết định còn phụ thuộc quy trình của nền tảng. Ví dụ, Shopee có thể yêu cầu bằng chứng, xem xét yêu cầu và nhận phản hồi từ người bán. [Hướng dẫn xử lý đơn Haravan](https://help.haravan.com/docs/orders/order-flow/quy-trinh-xu-ly-don-hang/) · [Chính sách trả hàng và hoàn tiền Shopee](https://help.shopee.vn/portal/4/article/77251)

Các nguồn trên mô tả quy trình công khai. Cách phân quyền nội bộ, công cụ đang dùng và cách đối soát của từng doanh nghiệp cần xác minh với đội vận hành.

## Vai trò của agent

Agent phù hợp với các yêu cầu diễn đạt tự do, chẳng hạn “chuột bị lỗi, tôi gửi lại rồi mà chưa thấy tiền”. Nó có thể xác định khách đang mở yêu cầu mới hay hỏi tiến độ, chọn công cụ tra cứu phù hợp, chỉ ra bằng chứng còn thiếu và soạn phản hồi dựa trên trạng thái thực tế. Với trường hợp đã đủ dữ liệu và có quy tắc rõ, backend có thể xử lý trực tiếp. Backend chịu trách nhiệm kiểm tra quyền, tính số tiền và thực thi giao dịch.

Giá trị cần đo là thời gian nhân viên trực tiếp xử lý, tỷ lệ đề xuất phải sửa và khả năng theo dõi hồ sơ đến kết quả. So sánh luồng có agent với luồng dùng biểu mẫu và quy tắc trên cùng tập hồ sơ. Kết quả giao dịch và trạng thái hồ sơ là một phần của phép đo. [Anthropic — Đánh giá agent](https://www.anthropic.com/research/demystifying-evals-for-ai-agents)

## Mở rộng trong ngành bán lẻ công nghệ

Có thể mở rộng từ hoàn tiền đơn giản sang hoàn một phần, trả tại chi nhánh khác và theo dõi nhiều phương thức chi. Sau đó, cùng dữ liệu đơn hàng, thanh toán và lịch sử hồ sơ có thể phục vụ hủy đơn, đổi hàng và bảo hành. Hủy đơn cần thêm trạng thái vận chuyển. Đổi hàng cần kiểm tồn và tính chênh lệch. Bảo hành cần số sê-ri và kết quả kiểm tra kỹ thuật. Mỗi bước mở rộng phụ thuộc khả năng lấy dữ liệu và quyền thao tác của doanh nghiệp.
