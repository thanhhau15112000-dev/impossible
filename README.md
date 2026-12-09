# impossible

**Retail Refund Agent:** Agent hỗ trợ xử lý hoàn tiền khi khách trả hàng trên website bán lẻ công nghệ.

![team: impossible](https://img.shields.io/badge/team-impossible-111827?style=flat-square)
![status: design & spec](https://img.shields.io/badge/status-design%20%26%20spec-2563eb?style=flat-square)
![stack: Python 3.12 · MCP](https://img.shields.io/badge/stack-Python%203.12%20%C2%B7%20MCP-0f766e?style=flat-square)
![target: Góc Setup · SePay](https://img.shields.io/badge/target-G%C3%B3c%20Setup%20%C2%B7%20SePay-4b5563?style=flat-square)

> [!NOTE]
> Repo hiện đang ở giai đoạn thiết kế và đặc tả nghiệp vụ: chưa có mã nguồn triển khai, toàn bộ kịch bản kiểm thử hiện dùng dữ liệu giả lập.

## Vấn đề và hướng giải quyết

Khi khách muốn trả một sản phẩm trong đơn hàng, cửa hàng cần đối chiếu đúng món cần trả, số lượng, lý do, giá thực trả sau giảm giá và kết quả kiểm hàng. Các thông tin này thường nằm tách biệt giữa đơn hàng, kho/cửa hàng và bộ phận kế toán, khiến nhân viên hỗ trợ phải hỏi chéo từng bên mỗi khi khách liên hệ.

Dự án gom toàn bộ thông tin trên vào một hồ sơ hoàn tiền gắn trực tiếp với từng dòng sản phẩm trong đơn gốc. Agent chịu trách nhiệm tra cứu đơn hàng, lịch sử thanh toán và chính sách đổi trả để đề xuất số tiền hoàn hoặc nêu phần dữ liệu còn thiếu. Việc phê duyệt thuộc về người có thẩm quyền (hoặc quy tắc duyệt tự động của doanh nghiệp), còn việc tính lại số tiền và gửi lệnh chi hoàn do backend của website thực hiện.

## Luồng xử lý chính

```mermaid
flowchart LR
    A["1. Tiếp nhận"] --> B["2. Đề xuất"]
    B --> C["3. Kiểm hàng"]
    C --> D["4. Duyệt"]
    D --> E["5. Chi tiền & xác nhận"]
```

1. **Tiếp nhận:** Khách mở đơn hàng, chọn sản phẩm, số lượng và lý do trả hàng để website tạo hồ sơ hoàn tiền.
2. **Đề xuất:** Agent tra cứu đơn hàng, giao dịch và chính sách đổi trả để tính mức hoàn dự kiến theo giá thực trả, hoặc báo rõ hồ sơ đang thiếu thông tin gì.
3. **Kiểm hàng:** Cửa hàng hoặc kho ghi nhận số lượng và tình trạng thực tế của sản phẩm nhận lại.
4. **Duyệt:** Người có quyền hoặc quy tắc duyệt tự động xác nhận số tiền hoàn, căn cứ tính và phương thức chi.
5. **Chi tiền và xác nhận:** Backend kiểm tra lại quyền, phần tiền còn được hoàn và các khoản đang xử lý trước khi gửi lệnh chi. Website chỉ chuyển sang trạng thái "Đã hoàn tiền" sau khi có xác nhận từ cổng thanh toán hoặc chứng từ chi của kế toán.

Kịch bản chạy thử và các ca nghiệm thu được mô tả trong [Nghiệm thu và demo](docs/acceptance-and-demo.md).

## Cấu trúc thư mục

```text
impossible/
├── docs/      # Tài liệu thiết kế, quy trình nghiệp vụ, tích hợp và nghiệm thu
├── report/    # Thư mục lưu báo cáo (hiện để trống)
└── README.md
```

## Tài liệu dự án

| Tài liệu | Nội dung |
| --- | --- |
| [Tóm tắt kỹ thuật](docs/technical-abstract.md) | Tổng quan kiến trúc xử lý từ lúc tạo hồ sơ đến khi xác nhận đã hoàn tiền. |
| [Định hướng sản phẩm](docs/product-direction.md) | Bài toán thực tế, quy trình tham chiếu tại Việt Nam, vai trò của agent và hướng mở rộng. |
| [Quy trình hoàn tiền](docs/refund-workflow.md) | Vai trò tham gia, các bước xử lý, quy tắc tính tiền, bảng trạng thái và các ca ngoại lệ. |
| [Tích hợp website và agent](docs/integration.md) | Phân chia trách nhiệm, hợp đồng dữ liệu, công cụ MCP và kiểm soát quyền truy cập. |
| [Công nghệ sử dụng](docs/tech-stack.md) | Hiện trạng website, stack đề xuất, tích hợp SePay và các hạng mục cần xác minh. |
| [Nghiệm thu và demo](docs/acceptance-and-demo.md) | Dữ liệu giả lập, kịch bản demo, ca nghiệm thu và cách đánh giá agent. |
