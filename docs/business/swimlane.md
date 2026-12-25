# Sơ đồ làn quy trình sau bán hàng

> Tài liệu này theo bản D3. Quy tắc tự duyệt trong bản đó không còn áp dụng, mọi khoản hoàn đều do người có quyền duyệt. Bản đang dùng: [Quy trình nghiệp vụ](https://github.com/thanhhau15112000-dev/impossible/blob/staging/docs/design/business-baseline.md).

## Cách làm hiện tại (As-Is)

Khi khách liên hệ cửa hàng để yêu cầu đổi trả, thông tin bị tách rời ở ba nơi: đơn hàng và giá sau giảm giá nằm ở bộ phận bán hàng, kết quả kiểm tra sản phẩm nằm ở quầy/kho, còn trạng thái chi tiền nằm ở kế toán. Nhân viên hỗ trợ phải tra cứu thủ công nhiều nơi, tự áp dụng chính sách đổi trả và hỏi chéo từng bộ phận mỗi khi khách hỏi tiến độ.

## So sánh As-Is và To-Be

| Khâu xử lý | Hiện tại (As-Is) | Khi có hệ thống (To-Be) |
|---|---|---|
| Tiếp nhận và xác minh | Ghi nhận rời rạc qua chat, điện thoại hoặc giấy tờ tại quầy; tự đối chiếu hóa đơn và giá sau giảm. | Gom vào một hồ sơ `refund.case` gắn đúng dòng hàng gốc (`sale.order` / `pos.order`); lưu riêng kênh mua, kênh tiếp nhận và xác minh email/OTP trong Odoo. |
| Phân loại và tra chính sách | Nhân viên tự đọc chính sách nhiều điều khoản nên dễ áp dụng không nhất quán. | Agent phân loại 5 nhóm (LLM hiểu ý định, code kiểm hạn) và tra `refund.policy` kèm mã điều khoản `CS-x.y`. |
| Kiểm hàng và tính tiền | Ghi chú kết quả kiểm hàng tách biệt; nhân viên tự tính khấu trừ dễ sai sót. | Nhân viên/kho cập nhật tình trạng thực tế ngay trên hồ sơ (tăng số phiên bản); code Python tính số tiền hoàn theo giá thực trả và kiểm trần đã hoàn. |
| Duyệt hồ sơ | Mọi hồ sơ lớn nhỏ đều phải chờ trưởng ca/quản lý duyệt tay. | Hồ sơ `< 500.000đ` đạt đủ A1–A7 được hệ thống tự duyệt; các ca còn lại chuyển đúng cấp (trưởng ca hoặc quản lý) kèm danh sách điều kiện trượt. |
| Chi tiền và theo dõi | Khó kiểm soát hoàn trùng; khách hỏi tiến độ phải hỏi lại kế toán. | Theo dõi 9 trạng thái chuẩn trên một hồ sơ; chống chi trùng; chỉ chuyển "Đã hoàn tiền" sau khi kế toán xác nhận chứng từ chi mô phỏng. |

## Sơ đồ làn khi có hệ thống (To-Be)

Kênh tiếp nhận và phương thức hoàn được ghi riêng trên cùng một hồ sơ. Các bước chi tiết nằm trong [Quy trình xử lý](refund-workflow.md).

```mermaid
flowchart TB
  subgraph KH[Khách hàng]
    k1[Gửi qua portal hoặc tới quầy]
    k2[Bổ sung thông tin xác minh]
    k3[Nhận kết quả]
  end
  subgraph NV[Nhân viên]
    n1[Đối chiếu đơn và xác minh]
    n2[Xác nhận dữ liệu và yêu cầu tạo hồ sơ]
    n3[Kiểm hàng và xác nhận phương thức hoàn]
    n4[Nhận cảnh báo và xử lý tay]
  end
  subgraph AG[Agent]
    a1[Gợi ý phương án]
    a2[Gọi công cụ tạo hồ sơ sau xác nhận]
  end
  subgraph DU[Odoo và người duyệt]
    d1[Tính tiền và kiểm A1–A7]
    d2{Đủ điều kiện tự duyệt?}
    d3{Trưởng ca hoặc quản lý duyệt}
    d4[Ghi chứng từ theo phương thức hoàn]
  end
  subgraph KT[Kế toán]
    t1[Xác nhận chứng từ chi]
  end
  k1 --> n1
  n1 -- Thiếu thông tin --> k2 --> n1
  n1 -- Đã xác minh --> a1 --> n2 --> a2 --> n3
  a1 -- Gặp lỗi --> n4
  a2 -- Gặp lỗi --> n4
  n3 --> d1 --> d2
  d2 -- Có --> d4
  d2 -- Không --> d3
  d3 -- Đồng ý --> d4
  d3 -- Từ chối --> k3
  d4 --> t1 --> k3
```

## Các nhánh ngoại lệ chính trên sơ đồ

1. **Thiếu thông tin hoặc không xác minh được chủ đơn (`n1 → k2 → n1`):** Nhân viên yêu cầu khách bổ sung bằng chứng/thông tin xác minh (hoặc chuyển xử lý tay nếu thất bại), không tạo hồ sơ tự động.
2. **Agent gặp lỗi hoặc thiếu căn cứ (`a1 → n4`, `a2 → n4`):** Khi API AI timeout, trả sai định dạng, thiếu quyền hoặc thiếu căn cứ tính giảm giá, agent dừng ngay thao tác và chuyển nhân viên xử lý tay trên Odoo.
3. **Người duyệt từ chối hoặc yêu cầu không phải hoàn tiền (`d3 → k3`):** Hồ sơ bị từ chối ghi rõ lý do kèm mã quy định để thông báo khách; với yêu cầu đổi hoặc sửa, agent gợi ý để nhân viên xác nhận phương án thay vì tự tạo lệnh chi.
