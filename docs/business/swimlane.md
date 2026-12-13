# Sơ đồ làn quy trình sau bán hàng

## Cách làm hiện tại

Khi chưa có hệ thống, khách gọi điện hoặc nhắn tin cho bộ phận chăm sóc khách hàng. Nhân viên phải tự tìm đơn hàng, hỏi kho xem hàng đã về chưa, hỏi quản lý xem có được trả không, rồi hỏi kế toán xem đã chi tiền chưa, sau đó mới trả lời khách. Chính sách đổi trả nằm trong trí nhớ của từng nhân viên, nên mỗi người có thể áp dụng một kiểu.

## Cách làm khi có hệ thống

Mỗi yêu cầu có một hồ sơ chung trên Odoo. Agent gom dữ liệu và đề xuất phương án, còn code áp dụng chính sách giống nhau cho mọi hồ sơ. Các bước chi tiết nằm trong [Quy trình xử lý](refund-workflow.md).

```mermaid
flowchart TB
  subgraph KH[Khách hàng]
    k1[Gửi yêu cầu qua website, chat hoặc tại quầy]
    k2[Bổ sung ảnh hoặc đăng xuất tài khoản]
    k3[Nhận kết quả]
  end
  subgraph NV[Nhân viên]
    n1[Xác nhận nhóm khi agent chưa chắc chắn]
    n2[Kiểm tra sản phẩm]
    n3[Xem, sửa đề xuất và gửi duyệt]
  end
  subgraph AG[Agent]
    a1[Tìm đơn và xác minh]
    a2[Phân loại yêu cầu]
    a3[Tính phương án và số tiền]
    a4[Trả lời hoặc gợi ý đổi, sửa]
  end
  subgraph DU[Người duyệt]
    d1{Đạt đủ 7 điều kiện tự duyệt?}
    d2{Trưởng ca hoặc quản lý quyết định}
  end
  subgraph KT[Kế toán và kho]
    t1[Tạo chứng từ chi tiền]
    t2[Nhập hàng trả về kho hoặc tạo phiếu sửa]
  end
  k1 --> a1 --> a2
  a2 -- Tư vấn --> a4 --> k3
  a2 -- Chưa chắc chắn --> n1 --> a2
  a2 -- Hoàn tiền hoặc đổi --> n2 --> a3
  a3 -- Còn thiếu --> k2 --> n2
  a3 --> n3 --> d1
  d1 -- Đạt --> t1
  d1 -- Chưa đạt --> d2
  d2 -- Đồng ý --> t1
  d2 -- Từ chối --> a4
  a2 -- Sửa chữa --> t2 --> k3
  t1 --> t2
  t1 --> k3
```

Sơ đồ đã thể hiện các trường hợp thiếu thông tin, agent chưa chắc chắn và hồ sơ bị từ chối. Các trường hợp khác như khách hủy yêu cầu, hai hồ sơ trùng nhau, serial không khớp hay nội dung bất thường được mô tả ở mục 5 của [Quy trình xử lý](refund-workflow.md).
