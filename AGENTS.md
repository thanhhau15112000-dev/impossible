# Quy ước làm việc trong dự án Impossible

Impossible là đồ án môn Chuyên đề Python về xử lý yêu cầu trả hàng và hoàn tiền. Khi thay đổi nghiệp vụ, đối chiếu yêu cầu trong `docs/refund-workflow.md` và các tình huống nghiệm thu trong `docs/acceptance-and-demo.md`.

## Mã nguồn Python

- Dùng Python 3.12. Đặt package ứng dụng trong `src/` và bài kiểm thử trong `tests/`, đặt tên file kiểm thử theo mẫu `test_*.py`. Trên Windows, tạo môi trường riêng bằng `py -3.12 -m venv .venv`.
- Theo PEP 8, thụt lề bằng 4 dấu cách. Dùng `snake_case` cho hàm, biến và module, `PascalCase` cho lớp, `UPPER_CASE` cho hằng số. Khai báo kiểu tham số và giá trị trả về cho các hàm công khai.
- Khi thêm hoặc gỡ thư viện, kiểm tra lại tệp khai báo phụ thuộc. Tách công cụ kiểm thử và kiểm tra kiểu khỏi thư viện cần khi chạy ứng dụng.
- Dùng `pytest` với dữ liệu giả lập. Với thay đổi liên quan đến tiền hoàn, kiểm tra cả đơn chưa thu tiền và trường hợp số tiền đề xuất vượt số tiền đã thu. Với thao tác chi hoàn, kiểm tra tình huống gửi lại yêu cầu khi giao dịch trước chưa rõ kết quả.

## Git và kiểm tra thay đổi

- Khi được yêu cầu tạo nhánh, mặc định dùng `feat/<mo-ta-ngan>`. Không dùng tên nhánh bắt đầu bằng `codex`.
- Trước khi commit, chạy `git status`, chỉ định từng đường dẫn khi dùng `git add`, rồi đọc `git diff --cached` để kiểm tra đúng nội dung sẽ commit. Giữ thông tin xác thực, tệp `.env` và môi trường ảo ngoài Git.
- Trước khi push thay đổi Python, chạy `python -m compileall -q src`, toàn bộ bộ kiểm thử bằng `python -m pytest` và lệnh kiểm tra kiểu theo cấu hình dự án. Nếu dự án có bước đóng gói, chạy cả bước đó. Khi một bước bắt buộc chưa chạy được hoặc còn quyết định về nội dung hay nhánh đích, báo rõ và chờ thống nhất trước khi push.
- Với yêu cầu phân tích hoặc review, chỉ đọc và báo cáo. Chỉ sửa mã khi có yêu cầu triển khai rõ ràng. Khi bàn giao, nêu hành vi đã kiểm tra, trường hợp lỗi đã xét và phần chưa xác minh.
