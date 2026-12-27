# Q05.3 · Đối chiếu 40 tình huống GocSetUp

Đầu vào lấy từ dữ liệu mẫu đơn hàng, dòng hàng, sản phẩm, lịch sử và yêu cầu tại `41ec0d0`. [Bảng thử](../tests/fixtures/returns.csv) chỉ lưu đầu vào. RC37 dùng biến thể hai chiếc đã thống nhất. Mỗi ca chạy độc lập. Nguồn tiền thử được giới hạn trong dòng đang xét. [Đáp án hiện hành](design/sample-policies-and-cases.md) được đọc riêng sau khi tính.

**40/40 khớp số tiền và tình trạng tiền của Q04.** So với bảng cũ có 18 thay đổi, gồm 14 ca chuyển 0 sang không áp dụng, RC34 và RC35 chuyển 0 sang chưa biết, RC10 chờ kiểm lại và RC28 giữ 200đ lẻ. Đây là kết quả của hàm Python, chưa nghiệm thu toàn luồng Odoo. Các mã ở cột cuối là căn cứ chung được đối chiếu, chưa xác minh mọi điều khoản phụ.

Chạy lại bằng `python -m pytest -v tests/test_refund_cases.py -k test_q04` trong môi trường đã cài theo dự án. Nếu sai, ghi mã ca, số thực tế, số kỳ vọng và kiểm tra điều khoản với Phong trước khi sửa đáp án.

| Ca | CSV cũ (đ) | Q04 | Tính lại | Căn cứ trùng | Ghi chú |
|---|---:|---:|---:|---|---|
| RC01 | 400000 | 400000 | 400000 | CS-2.1 | Khớp số tiền cũ |
| RC02 | 0 | Không áp dụng | Không áp dụng | CS-2.2, D11a | Không phát sinh đề xuất tiền |
| RC03 | 350000 | 350000 | 350000 | CS-2.1 | Khớp số tiền cũ |
| RC04 | 1200000 | 1200000 | 1200000 | CS-2.1 | Khớp số tiền cũ |
| RC05 | 0 | 0 | 0 | CS-6.1 | COD chưa thu |
| RC06 | 0 | Không áp dụng | Không áp dụng | CS-2.4, D11a | Không phát sinh đề xuất tiền |
| RC07 | 0 | Không áp dụng | Không áp dụng | D31 | Không phát sinh đề xuất tiền |
| RC08 | 0 | Không áp dụng | Không áp dụng | CS-3.1 | Không phát sinh đề xuất tiền |
| RC09 | 300000 | 300000 | 300000 | CS-2.3 | Khớp số tiền cũ |
| RC10 | 360000 | Chưa biết | Chưa biết | CS-2.6 | Chưa thấy lỗi, giữ mở |
| RC11 | 480000 | 480000 | 480000 | CS-2.1 | Khớp số tiền cũ |
| RC12 | 590000 | 590000 | 590000 | CS-2.1 | Khớp số tiền cũ |
| RC13 | 690000 | 690000 | 690000 | CS-2.1 | Khớp số tiền cũ |
| RC14 | 120000 | 120000 | 120000 | CS-2.1 | Khớp số tiền cũ |
| RC15 | 690000 | 690000 | 690000 | CS-2.1 | Khớp số tiền cũ |
| RC16 | 2790000 | 2790000 | 2790000 | CS-2.1 | Khớp số tiền cũ |
| RC17 | 22990000 | 22990000 | 22990000 | CS-2.1 | Khớp số tiền cũ |
| RC18 | 0 | Không áp dụng | Không áp dụng | CS-2.1 | Không phát sinh đề xuất tiền |
| RC19 | 0 | Không áp dụng | Không áp dụng | CS-2.1 | Không phát sinh đề xuất tiền |
| RC20 | 0 | Không áp dụng | Không áp dụng | CS-2.2, D11a | Không phát sinh đề xuất tiền |
| RC21 | 0 | Không áp dụng | Không áp dụng | CS-2.2, D11a | Không phát sinh đề xuất tiền |
| RC22 | 0 | Không áp dụng | Không áp dụng | CS-2.4 | Không phát sinh đề xuất tiền |
| RC23 | 0 | Không áp dụng | Không áp dụng | CS-2.5 | Không phát sinh đề xuất tiền |
| RC24 | 0 | Không áp dụng | Không áp dụng | CS-2.5 | Không phát sinh đề xuất tiền |
| RC25 | 0 | Không áp dụng | Không áp dụng | CS-2.5 | Không phát sinh đề xuất tiền |
| RC26 | 480000 | 480000 | 480000 | CS-2.3 | Khớp số tiền cũ |
| RC27 | 12591000 | 12591000 | 12591000 | CS-2.3 | Khớp số tiền cũ |
| RC28 | 2279000 | 2279200 | 2279200 | CS-2.3, CS-4.1 | Giữ đồng lẻ |
| RC29 | 0 | Không áp dụng | Không áp dụng | CS-2.3 | Không phát sinh đề xuất tiền |
| RC30 | 0 | Không áp dụng | Không áp dụng | CS-3.2 | Không phát sinh đề xuất tiền |
| RC31 | 2990000 | 2990000 | 2990000 | CS-2.3 | Khớp số tiền cũ |
| RC32 | 14250000 | 14250000 | 14250000 | CS-2.1, CS-4.2 | Khớp số tiền cũ |
| RC33 | 17100000 | 17100000 | 17100000 | CS-2.1, CS-4.3 | Khớp số tiền cũ |
| RC34 | 0 | Chưa biết | Chưa biết | CS-3.3 | Chưa đăng xuất |
| RC35 | 0 | Chưa biết | Chưa biết | CS-3.4 | Sai sê-ri |
| RC36 | 120000 | 120000 | 120000 | CS-2.1 | Khớp số tiền cũ |
| RC37 | 480000 | 480000 | 480000 | CS-2.1, D31 | Biến thể hai chiếc |
| RC38 | 6290000 | 6290000 | 6290000 | CS-2.1 | Khớp số tiền cũ |
| RC39 | 0 | 0 | 0 | CS-6.1 | COD chưa thu |
| RC40 | 990000 | 990000 | 990000 | CS-2.1 | Khớp số tiền cũ |
