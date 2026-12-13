# impossible

**Retail Refund Agent** là đề tài xây dựng module Odoo 19 Community có chatbot AI hỗ trợ nhân viên xử lý đổi trả và hoàn tiền cho đơn online và đơn tại quầy.

Dự án đang ở giai đoạn chuẩn bị phát triển (D3). Repo lưu tài liệu yêu cầu, thiết kế, kế hoạch và bộ dữ liệu kiểm thử mô phỏng.

![status: design & spec](https://img.shields.io/badge/status-design%20%26%20spec-2f81f7?style=flat&labelColor=21262d)
![Python 3.12](https://img.shields.io/badge/Python-3.12-30363d?style=flat&logo=python&logoColor=white&labelColor=21262d)
![AI: OpenAI / Claude](https://img.shields.io/badge/AI-OpenAI%20%2F%20Claude-30363d?style=flat&labelColor=21262d)
![ERP: Odoo 19 CE](https://img.shields.io/badge/ERP-Odoo%2019%20CE-30363d?style=flat&labelColor=21262d)

## Vấn đề và hướng giải quyết

Khi khách muốn trả một sản phẩm trong đơn hàng, cửa hàng cần đối chiếu đúng món cần trả, số lượng, lý do, giá thực trả sau giảm giá và kết quả kiểm hàng. Các thông tin này thường nằm tách biệt giữa đơn hàng, kho/cửa hàng và bộ phận kế toán, khiến nhân viên hỗ trợ phải hỏi chéo từng bên mỗi khi khách liên hệ.

Dự án gom toàn bộ thông tin trên vào một hồ sơ hoàn tiền gắn trực tiếp với từng dòng sản phẩm trong đơn gốc. Agent chịu trách nhiệm tra cứu đơn hàng, lịch sử thanh toán và chính sách đổi trả để đề xuất số tiền hoàn hoặc nêu phần dữ liệu còn thiếu. Việc phê duyệt thuộc về người có thẩm quyền (hoặc quy tắc duyệt tự động của doanh nghiệp), còn việc tính lại số tiền và tạo chứng từ chi do module Odoo thực hiện.

## Luồng xử lý dự kiến

```mermaid
flowchart LR
    A["1. Tiếp nhận"] --> B["2. Xác minh"] --> C["3. Phân loại"] --> D["4. Kiểm hàng"] --> E["5. Đề xuất"] --> F["6. Duyệt"] --> G["7. Thực hiện & đóng"]
```

1. **Tiếp nhận.** Khách gửi yêu cầu qua cổng khách hàng hoặc mang hàng đến quầy, kể cả đơn đã mua online. Nhân viên có thể nhờ agent tạo hồ sơ sau khi xác nhận dữ liệu.
2. **Xác minh.** Hệ thống tìm đơn gốc theo mã đơn, hóa đơn hoặc thông tin liên hệ. Nếu mất hóa đơn, nhân viên đối chiếu email hoặc số điện thoại đã lưu và dùng OTP khi cần xác minh.
3. **Phân loại.** Agent xếp yêu cầu vào một trong năm nhóm: hoàn tiền, đổi sản phẩm, sửa chữa, tư vấn, hoặc chuyển nhân viên.
4. **Kiểm tra sản phẩm.** Nhân viên ghi tình trạng thực tế và kiểm tra còn đủ hộp, phụ kiện, quà tặng không.
5. **Đề xuất.** Code tính số tiền theo [chính sách đổi trả](docs/business/chinh-sach-doi-tra.md), agent viết tóm tắt kèm mã quy định.
6. **Duyệt.** Hồ sơ dưới 500.000đ và đạt đủ bảy điều kiện được tự duyệt. Các hồ sơ còn lại do trưởng ca hoặc quản lý duyệt.
7. **Thực hiện.** Khách có thể chọn chuyển khoản hoặc nhận tiền mặt tại quầy trong hạn mức. Hệ thống ghi chứng từ mô phỏng, và kế toán xác nhận trước khi hồ sơ chuyển sang "Đã hoàn tiền".

Chi tiết: [Luồng xử lý](docs/business/refund-workflow.md).

Kịch bản chạy thử và các ca nghiệm thu được mô tả trong [Nghiệm thu và demo](docs/testing/test-strategy.md).

## Cấu trúc thư mục

```text
impossible/
├── AGENTS.md            # Hướng dẫn cho AI coding agent
├── .env.example         # Biến môi trường mẫu (không chứa giá trị thật)
├── docs/
│   ├── requirements/    # product-brief, srs
│   ├── business/        # chinh-sach-doi-tra, refund-workflow, phan-loai-yeu-cau, refund-tai-quay, swimlane, product-direction
│   ├── research/        # odoo, odoo-modules, ai-chatbot, feasibility-poc, tech-stack
│   ├── design/          # architecture, integration, technical-abstract, mvp-scope, ocr-hoa-don
│   ├── planning/        # project-plan, timeline
│   └── testing/         # test-strategy, data-mau
├── data/mau/            # CSV dữ liệu mô phỏng (sinh bằng tools/gen_data.py)
├── tools/               # gen_data.py, refund_rules.py, import_odoo.py/.bat
├── tests/               # Test pytest cho bộ quy tắc tham chiếu
├── odoo_addons/         # Thư mục dành cho module Odoo
├── assets/              # Logo nhóm
├── report/              # Slide trình bày ý tưởng ban đầu
└── README.md
```

## Tài liệu dự án

| Nhóm | Tài liệu |
| --- | --- |
| Yêu cầu | [Project brief](docs/requirements/product-brief.md) · [SRS](docs/requirements/srs.md) |
| Nghiệp vụ | [Chính sách đổi trả](docs/business/chinh-sach-doi-tra.md) · [Luồng xử lý](docs/business/refund-workflow.md) · [Phân loại](docs/business/phan-loai-yeu-cau.md) · [Tại quầy](docs/business/refund-tai-quay.md) · [Định hướng sản phẩm](docs/business/product-direction.md) · [Swimlane](docs/business/swimlane.md) |
| Nghiên cứu | [Odoo](docs/research/odoo.md) · [Module Odoo CE/EE](docs/research/odoo-modules.md) · [AI & chatbot](docs/research/ai-chatbot.md) · [POC](docs/research/feasibility-poc.md) · [Công nghệ](docs/research/tech-stack.md) |
| Thiết kế | [Kiến trúc](docs/design/architecture.md) · [Tích hợp](docs/design/integration.md) · [Tóm tắt kỹ thuật](docs/design/technical-abstract.md) · [MVP & scope](docs/design/mvp-scope.md) · [OCR](docs/design/ocr-hoa-don.md) |
| Kế hoạch | [Kế hoạch buổi 5–19](docs/planning/project-plan.md) · [Timeline](docs/planning/timeline.md) · [Backlog Jira ITCP](https://thanhtanto1208.atlassian.net/jira/software/c/projects/ITCP/boards/34/backlog) |
| Kiểm thử | [Test strategy & nghiệm thu](docs/testing/test-strategy.md) · [Dữ liệu mẫu](docs/testing/data-mau.md) |


## Yêu cầu môi trường
| Thành phần | Phiên bản |
|---|---|
| Python | 3.12 |
| Odoo Community | 19 |
| PostgreSQL | 17 |
| uv | bản mới nhất |
| AI API key | OpenAI hoặc Anthropic (mỗi nhóm tự lo) |

## Chuẩn bị môi trường phát triển

1. Clone repo rồi mở thư mục `impossible`.
2. Tạo môi trường Python bằng `uv venv --python 3.12`. Kích hoạt `.venv`, chạy `uv pip install pytest` rồi dùng `python -m pytest tests -q` để kiểm tra bộ quy tắc tham chiếu.
3. Chuẩn bị Odoo 19 Community và PostgreSQL. Cách tạo database thử, cài các app Odoo cần thiết và nạp dữ liệu nằm trong [Dữ liệu mô phỏng](docs/testing/data-mau.md).
4. Khi tích hợp AI, dùng [`.env.example`](.env.example) làm mẫu cấu hình cục bộ và giữ API key ngoài Git.

Sprint 1 sẽ bổ sung hướng dẫn cấu hình `addons_path`, chạy Odoo, cài `refund_agent` và kiểm tra menu Hoàn tiền trên database mới.

## Người phụ trách tài liệu

| Tài liệu | Người phụ trách |
|---|---|
| Project brief, phân tích nghiệp vụ, sơ đồ làn | Quỳnh |
| SRS | Quỳnh |
| Chính sách đổi trả, dữ liệu mô phỏng | Tân |
| Nghiên cứu Odoo, POC1 | Quỳnh, Tân |
| Nghiên cứu AI, POC2, POC3 | Hậu |
| Kiến trúc, tích hợp AI, MVP | Hậu |
| Kế hoạch, backlog Jira | Tân |
| AGENTS.md, README, môi trường | Hậu |
| Chiến lược kiểm thử | Phong, Tân |
