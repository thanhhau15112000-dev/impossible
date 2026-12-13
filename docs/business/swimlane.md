# Sơ đồ làn quy trình sau bán hàng

## Cách làm hiện tại

Khách liên hệ cửa hàng để yêu cầu đổi trả. Nhân viên phải đối chiếu đơn hàng, kết quả kiểm tra sản phẩm và tình trạng chi tiền qua quầy, kho và kế toán.

## Cách làm khi có hệ thống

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

Với yêu cầu đổi hoặc sửa, agent gợi ý để nhân viên xác nhận phương án. Thiếu dữ liệu hoặc lỗi xác minh đi vào luồng hỗ trợ, không tiếp tục tự động.
