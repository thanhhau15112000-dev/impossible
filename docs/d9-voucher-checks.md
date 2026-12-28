# ITCP-97 và ITCP-171 • Bàn giao kiểm thử D9

Áp dụng [D21a](design/business-baseline.md) và [quy tắc duyệt](design/refund-policies.md). Khi cập nhật môi trường thử, nâng cấp refund_agent và itc_return_demo trước khi mở Sales hoặc POS vì có thêm trường trên đơn.

## Dữ liệu cần từ phần bán hàng

Trường refund_vouchers trên sale.order và pos.order lưu từng lần hưởng ưu đãi. Dữ liệu do phần bán hàng tin cậy cung cấp tại thời điểm chốt đơn. Không nhận mức giảm từ người yêu cầu trả hoặc AI. Chỉ chọn đúng nhóm của dòng đang trả. Chưa có bộ nhập tự động từ hệ thống bán hàng bên ngoài.

Ví dụ định dạng cho nhóm có hai dòng. Thay 101 và 102 bằng ID dòng bán trong đúng đơn. Hai giá là tổng trước voucher và tổng thực trả của cả dòng, tính bằng đồng. Không dùng mã sản phẩm thay cho ID dòng.

~~~json
{"D9-A":{"threshold":1000000,"combo":false,"lines":{"101":[784000,749500],"102":[890000,850500]}}}
~~~

Đơn không khai báo nhóm đi theo cách tính thông thường. Mã giảm giá đơn lẻ không chứng minh điều kiện trả theo nhóm. Đối chiếu nguồn bán trước khi triển khai. Không ghi đè đơn nghiệp vụ bằng điều kiện ví dụ. Dữ liệu thiếu ngưỡng trong nhóm, chênh giá hoặc chưa đối soát sẽ chặn phép tính. Thay đổi số dư làm mất hiệu lực phương án cũ khi xác nhận, duyệt hoặc chi. Nếu hai Ticket cùng giữ hàng của nhóm, xử lý Ticket có mã nội bộ nhỏ hơn trước, rồi tính lại phiếu sau.

## Các ca lặp lại được

Xem [kiểm thử Odoo](../odoo_addons/itc_return_demo/tests/test_compensation.py) và [ca tính tay](../tests/test_refund_money.py). Các bài thử tự tạo dữ liệu trong giao dịch riêng, không thay đổi quy định trên đơn thật.

| Tình huống | Kết quả mong đợi |
|---|---|
| SO091, ngưỡng 1 triệu, trả chuột trước | 850.500đ trừ 34.500đ còn 816.000đ. Trả tiếp dòng GS-01 nhận 784.000đ. |
| SO091, ngưỡng 784.000đ, giữ lại đúng ngưỡng | Hoàn 850.500đ, không thu hồi ưu đãi. |
| POS028, ngưỡng 800.000đ, được tách | 383.500đ rồi 499.000đ. Đọc lại tổng đã hoàn đúng 882.500đ. |
| Combo bắt buộc trả đủ hoặc ưu đãi lớn hơn tiền có thể hoàn | Liệt kê hàng còn thiếu, không đề xuất chi lẻ. Trả đủ SO091 trên cùng một Ticket nhận 1.600.000đ. |
| Số dư thay đổi, điều khoản bị rút hoặc sai giá | Chặn dùng lại kết quả cũ. Cần đối chiếu và đánh giá lại. |
| Người vừa duyệt cũng có quyền chi | Không tạo phiếu tự chi. Kế toán độc lập chi mô phỏng được. |

Hai Ticket đang mở được thử theo thứ tự trong cùng bài kiểm thử. Cần kiểm chứng thêm bằng hai phiên làm việc đồng thời trên máy tích hợp. Chưa xác nhận bằng tài khoản thật của nhóm.
