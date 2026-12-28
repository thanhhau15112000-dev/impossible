# impossible

**Retail Refund Agent** là đề tài xây dựng module Odoo 19 Community có chatbot AI hỗ trợ nhân viên xử lý đổi trả và hoàn tiền cho đơn online và đơn tại quầy.

Sprint 1 đã kết thúc ngày 27/12/2026, dự án đang ở Sprint 2 (đến 10/01/2027). Code được gộp vào nhánh `staging`, nhánh `main` giữ tài liệu yêu cầu, kế hoạch và báo cáo tiến độ.

![status: in development](https://img.shields.io/badge/status-in%20development-2f81f7?style=flat&labelColor=21262d)
![Python 3.12](https://img.shields.io/badge/Python-3.12-30363d?style=flat&logo=python&logoColor=white&labelColor=21262d)
![AI: OpenAI / Claude](https://img.shields.io/badge/AI-OpenAI%20%2F%20Claude-30363d?style=flat&labelColor=21262d)
![ERP: Odoo 19 CE](https://img.shields.io/badge/ERP-Odoo%2019%20CE-30363d?style=flat&labelColor=21262d)

| Phần (tính đến 28/12/2026) | Tình trạng |
|---|---|
| Khung addon `refund_agent`, các nhóm quyền, cửa hàng mẫu `gocsetup_demo` với 300 đơn, model Ticket và lịch sử | Đã gộp vào `staging` ([#13](https://github.com/thanhhau15112000-dev/impossible/pull/13), [#14](https://github.com/thanhhau15112000-dev/impossible/pull/14), [#17](https://github.com/thanhhau15112000-dev/impossible/pull/17), [#18](https://github.com/thanhhau15112000-dev/impossible/pull/18)) |
| Tra cứu và lập Ticket ([#19](https://github.com/thanhhau15112000-dev/impossible/pull/19)), chuyển trạng thái ([#30](https://github.com/thanhhau15112000-dev/impossible/pull/30)), danh sách Ticket ([#31](https://github.com/thanhhau15112000-dev/impossible/pull/31)), đọc giao nhận và thực thu ([#32](https://github.com/thanhhau15112000-dev/impossible/pull/32)) | Đã gộp vào `staging` |
| Luồng trả hàng chạy thử từ portal đến đóng Ticket, addon `itc_return_demo` | Đã gộp vào `staging` ([#35](https://github.com/thanhhau15112000-dev/impossible/pull/35), [#37](https://github.com/thanhhau15112000-dev/impossible/pull/37), [#38](https://github.com/thanhhau15112000-dev/impossible/pull/38)) |
| Chính sách, điều kiện, tiền hoàn và bồi thường | Đã gộp vào `staging` ([#15](https://github.com/thanhhau15112000-dev/impossible/pull/15), [#16](https://github.com/thanhhau15112000-dev/impossible/pull/16), [#35](https://github.com/thanhhau15112000-dev/impossible/pull/35)) |
| Agent, hoàn thiện portal gửi yêu cầu và phê duyệt | Sprint 2 |
| Chi mô phỏng, đối soát, GHN | Sprint 3 |

Cách chạy Odoo và cài addon xem ở [README nhánh staging](https://github.com/thanhhau15112000-dev/impossible/blob/staging/README.md).

## Vấn đề và hướng giải quyết

Khi khách muốn trả một sản phẩm trong đơn hàng, cửa hàng cần đối chiếu đúng món cần trả, số lượng, lý do, giá thực trả sau giảm giá và kết quả kiểm hàng. Các thông tin này thường nằm tách biệt giữa đơn hàng, kho/cửa hàng và bộ phận kế toán, khiến nhân viên hỗ trợ phải hỏi chéo từng bên mỗi khi khách liên hệ.

Dự án gom toàn bộ thông tin trên vào một hồ sơ hoàn tiền gắn với đúng các dòng sản phẩm khách muốn trả trong đơn gốc. Agent chịu trách nhiệm tra cứu đơn hàng, lịch sử thanh toán và chính sách đổi trả để đề xuất số tiền hoàn hoặc nêu phần dữ liệu còn thiếu. Việc phê duyệt thuộc về người có thẩm quyền, còn việc tính lại số tiền và tạo chứng từ chi do module Odoo thực hiện.

## Luồng xử lý dự kiến

```mermaid
flowchart LR
    A["1. Tiếp nhận"] --> B["2. Xác minh"] --> C["3. Phân loại"] --> D["4. Kiểm hàng"] --> E["5. Đề xuất"] --> F["6. Duyệt"] --> G["7. Thực hiện & đóng"]
```

1. **Tiếp nhận.** Khách gửi yêu cầu trên cổng khách hàng hoặc mang hàng đến quầy, kể cả đơn đã mua online.
2. **Xác minh.** Nhân viên tìm đơn gốc theo mã đơn, hóa đơn hoặc số điện thoại và kiểm tra quyền của khách với đơn.
3. **Phân loại.** Chọn một trong năm hướng: hoàn tiền, đổi hàng, bảo hành hoặc sửa chữa, tư vấn, chuyển nhân viên.
4. **Kiểm hàng.** Kho ghi số thực nhận, serial, phụ kiện và tình trạng.
5. **Đề xuất.** Python tính số tiền theo chính sách có hiệu lực lúc mua, agent giải thích kèm nguồn.
6. **Duyệt.** Khách xác nhận phương án, sau đó trưởng ca hoặc quản lý duyệt theo ngưỡng của cửa hàng. Mọi khoản hoàn đều do con người duyệt.
7. **Thực hiện.** Người có quyền xác nhận một chứng từ chi mô phỏng. Ticket đóng khi hết nghĩa vụ về hàng và tiền.

Chi tiết: [Quy trình nghiệp vụ](https://github.com/thanhhau15112000-dev/impossible/blob/staging/docs/design/business-baseline.md).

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
├── odoo_addons/         # Chỗ dành cho module Odoo, code hiện ở nhánh staging
├── assets/              # Logo nhóm
├── report/              # Slide ý tưởng và báo cáo tiến độ từng buổi
└── README.md
```

## Tài liệu dự án

Đặc tả đang dùng để phát triển nằm trên nhánh `staging`: [Tổng quan](https://github.com/thanhhau15112000-dev/impossible/blob/staging/docs/overview.md) · [Định hướng và phạm vi](https://github.com/thanhhau15112000-dev/impossible/blob/staging/docs/design/design-direction.md) · [Nghiệp vụ](https://github.com/thanhhau15112000-dev/impossible/blob/staging/docs/design/business-baseline.md) · [Kiến trúc](https://github.com/thanhhau15112000-dev/impossible/blob/staging/docs/design/architecture.md) · [Dữ liệu](https://github.com/thanhhau15112000-dev/impossible/blob/staging/docs/design/data-model.md) · [Agent](https://github.com/thanhhau15112000-dev/impossible/blob/staging/docs/integration.md) · [Nghiệm thu](https://github.com/thanhhau15112000-dev/impossible/blob/staging/docs/acceptance-and-demo.md)

Bảng dưới là tài liệu trên nhánh `main`. File nào còn theo bản D3 có ghi chú ở đầu file.

| Nhóm | Tài liệu |
| --- | --- |
| Yêu cầu | [Project brief](docs/requirements/product-brief.md) · [SRS](docs/requirements/srs.md) |
| Nghiệp vụ | [Chính sách đổi trả](docs/business/chinh-sach-doi-tra.md) · [Luồng xử lý](docs/business/refund-workflow.md) · [Phân loại](docs/business/phan-loai-yeu-cau.md) · [Tại quầy](docs/business/refund-tai-quay.md) · [Định hướng sản phẩm](docs/business/product-direction.md) · [Swimlane](docs/business/swimlane.md) |
| Nghiên cứu | [Odoo](docs/research/odoo.md) · [Module Odoo CE/EE](docs/research/odoo-modules.md) · [AI & chatbot](docs/research/ai-chatbot.md) · [POC](docs/research/feasibility-poc.md) · [Công nghệ](docs/research/tech-stack.md) |
| Thiết kế | [Kiến trúc](docs/design/architecture.md) · [Tích hợp](docs/design/integration.md) · [Tóm tắt kỹ thuật](docs/design/technical-abstract.md) · [MVP & scope](docs/design/mvp-scope.md) · [OCR](docs/design/ocr-hoa-don.md) |
| Kế hoạch | [Kế hoạch theo sprint](docs/planning/project-plan.md) · [Timeline](docs/planning/timeline.md) · [Backlog Jira ITCP](https://thanhtanto1208.atlassian.net/jira/software/c/projects/ITCP/boards/34/backlog) |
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

Để chạy sản phẩm, chuyển sang nhánh `staging` và làm theo [hướng dẫn chạy Odoo bằng Docker](https://github.com/thanhhau15112000-dev/impossible/blob/staging/README.md#chạy-odoo-19-cục-bộ). Các bước dưới đây chỉ dùng cho bộ quy tắc và dữ liệu mẫu theo bản D3 trên nhánh `main`.

1. Clone repo rồi mở thư mục `impossible`.
2. Tạo môi trường Python bằng `uv venv --python 3.12`. Kích hoạt `.venv`, chạy `uv pip install pytest` rồi dùng `python -m pytest tests -q` để kiểm tra bộ quy tắc tham chiếu.
3. Chuẩn bị Odoo 19 Community và PostgreSQL. Cách tạo database thử, cài các app Odoo cần thiết và nạp dữ liệu nằm trong [Dữ liệu mô phỏng](docs/testing/data-mau.md).
4. Khi tích hợp AI, dùng [`.env.example`](.env.example) làm mẫu cấu hình cục bộ và giữ API key ngoài Git.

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
