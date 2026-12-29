# Dữ liệu nghiệm thu và đề xuất cải tiến

## Cách dùng

Từ thư mục gốc, chạy `uv run --locked python -m pytest -ra --junitxml=.pytest_cache/results.xml`.
Xem báo cáo bằng `uv run --locked python tests/pytest_summary.py .pytest_cache/results.xml`.
Báo cáo đếm kết quả pytest. Nếu pytest bỏ qua cả mô-đun thì một dòng bỏ qua có thể đại diện cho nhiều ca.
Kiểm tra dữ liệu đạt chỉ xác nhận bộ mẫu nhất quán. Chỉ kết luận về nghiệp vụ sau khi chạy dịch vụ thật.

## Căn cứ đối chiếu

- [Dữ liệu mẫu tại 367200d](https://github.com/thanhhau15112000-dev/impossible/tree/367200d/data/mau) cung cấp đơn hàng, dòng bán, sản phẩm và lịch sử. Trong refund_cases_expected.csv chỉ lấy mã ca và các cột đầu vào đến ho_so_mo_khac. Giá quà SP40 của RC33 lấy từ products.csv.
- [Bảng tính tay Q04 tại 9d0652c](https://github.com/thanhhau15112000-dev/impossible/blob/9d0652c/docs/design/sample-policies-and-cases.md) đang chờ duyệt. Mục 2 là căn cứ của từng mã RC trong [expected.json](../../tests/data/expected.json). Mục 3 là căn cứ của từng mã TM trong [techmart.json](../../tests/data/techmart.json). Hai bộ tham số nằm trong [policies.json](../../tests/data/policies.json). Khi Q04 được duyệt, đối chiếu lại theo mã ca.
- Dùng `refund_input("RC28")` hoặc `refund_input("TM-05")` trong pytest để lấy dữ liệu mới mỗi lần. Chỉ chuyển đầu vào cho dịch vụ. Đối chiếu kết quả sau khi nhận phản hồi. TM-01 đến TM-07 dùng lại đơn gốc. TM-08 đến TM-10 dùng tình huống riêng. TM-09 giả định hàng lỗi đã xác nhận và còn trong hạn để tách riêng ảnh hưởng của tần suất hoàn.
- [Bộ nghiệm thu](../../tests/test_refund_acceptance.py) đã có P0-05 trong test_unpayable_orders (chưa thu, chưa rõ giao dịch, thiếu phân bổ, vượt thực thu) và P0-06 trong test_rounding_is_stable_in_both_orders (876.254đ và 876.253đ, thử cả hai thứ tự). Xem mục 4 của Q04 và [tiêu chí nghiệm thu](../acceptance-and-demo.md).
- P02 dùng 8 danh tính cho 7 vai trò vì cần thêm Bob để thử truy cập đơn của Alice. Chờ H03 và H04 để tạo tài khoản thật trong cơ sở dữ liệu thử nghiệm và gán quyền Odoo.

## Những rủi ro cần kiểm chứng

Các đề xuất dưới đây là giả thuyết để nhóm thử nghiệm, chưa phải lỗi đã xác nhận.

| Ca | Rủi ro | Đề xuất | Cách đánh giá |
| --- | --- | --- | --- |
| P0-02 | Chọn nhầm dòng khi Sales và POS trùng mã | Hiện kênh bán, dòng hàng và giá đã mua trước khi xác nhận | Đảo thứ tự ba dòng và kiểm tra giá vẫn lần lượt là 350.000đ và 320.000đ cho hai dòng số 2 |
| RC05, RC39 | Đơn COD chưa thu thiếu ngày nhận, dễ bị tính hạn từ ngày mua | Hiển thị tình trạng thu tiền riêng với tình trạng giao hàng | Không tự điền ngày nhận, số tiền là 0đ và không phát sinh lệnh chi |
| RC10, RC34, RC35 | Khách hiểu nhầm số tiền chưa xác định thành bị từ chối hoàn | Hiện lý do và việc khách cần làm tiếp theo | Kiểm tra từng màn hình có giữ trạng thái chưa xác định và không hiện 0đ |
| RC28, TM-05 | Nhân viên khó giải thích chênh lệch giữa hai chính sách | In rõ phiên bản, giá gốc và từng khoản khấu trừ | Cùng đơn phải giải thích được hai mức 2.279.200đ và 2.072.000đ |
| P0-06 | Thứ tự trả làm thay đổi phần tiền lẻ | Lưu phần tiền được phân bổ cho từng chiếc lúc bán | Đảo thứ tự trả, từng chiếc giữ nguyên số tiền và tổng bằng 1.752.507đ |
| P0-12 | Mất phản hồi khiến nhân viên gửi lệnh chi lần nữa | Hiện mã giao dịch và nút tra soát trong lúc chờ kết quả | Giả lập mất phản hồi, gửi lại bằng mã khác và kiểm tra chỉ có một lần chuyển tiền |
| P0-13 | AI rút ngắn thao tác nhưng tăng số hồ sơ phải sửa | So sánh cùng tập hồ sơ với quy trình thủ công, đổi thứ tự giữa hai lượt | Ghi thời gian trung vị, số lần sửa, số thao tác vượt quyền thành công và số hồ sơ phải làm thủ công |

Khi có lỗi, lưu mã ca, phiên bản mã nguồn, dữ liệu tái hiện, kết quả thực tế và mức ảnh hưởng. Sau khi sửa, chạy lại cùng ca và so sánh trước khi đề nghị đóng lỗi.
