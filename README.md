# impossible

**Retail Refund Agent** là đề tài xây dựng module Odoo 19 Community có chatbot AI hỗ trợ nhân viên xử lý đổi trả và hoàn tiền cho đơn online và đơn tại quầy.

Sprint 1 đã kết thúc ngày 27/12/2026, dự án đang ở Sprint 2 (đến 10/01/2027). Nhánh `staging` là nơi gộp code, nhánh `main` giữ bản phát hành cùng tài liệu yêu cầu, kế hoạch và báo cáo tiến độ.

![status: in development](https://img.shields.io/badge/status-in%20development-2f81f7?style=flat&labelColor=21262d)
![Python 3.12](https://img.shields.io/badge/Python-3.12-30363d?style=flat&logo=python&logoColor=white&labelColor=21262d)
![AI: OpenAI / Claude](https://img.shields.io/badge/AI-OpenAI%20%2F%20Claude-30363d?style=flat&labelColor=21262d)
![ERP: Odoo 19 CE](https://img.shields.io/badge/ERP-Odoo%2019%20CE-30363d?style=flat&labelColor=21262d)

| Phần (tính đến 28/12/2026) | Tình trạng |
|---|---|
| Khung addon `refund_agent`, các nhóm quyền, cửa hàng mẫu `gocsetup_demo` với 300 đơn, model Ticket và lịch sử | Đã có ([#13](https://github.com/thanhhau15112000-dev/impossible/pull/13), [#14](https://github.com/thanhhau15112000-dev/impossible/pull/14), [#17](https://github.com/thanhhau15112000-dev/impossible/pull/17), [#18](https://github.com/thanhhau15112000-dev/impossible/pull/18)) |
| Tra cứu và lập Ticket ([#19](https://github.com/thanhhau15112000-dev/impossible/pull/19)), chuyển trạng thái ([#30](https://github.com/thanhhau15112000-dev/impossible/pull/30)), danh sách Ticket ([#31](https://github.com/thanhhau15112000-dev/impossible/pull/31)), đọc giao nhận và thực thu ([#32](https://github.com/thanhhau15112000-dev/impossible/pull/32)) | Đã có |
| Luồng trả hàng chạy thử từ portal đến đóng Ticket, addon `itc_return_demo` | Đã có ([#35](https://github.com/thanhhau15112000-dev/impossible/pull/35), [#37](https://github.com/thanhhau15112000-dev/impossible/pull/37), [#38](https://github.com/thanhhau15112000-dev/impossible/pull/38)) |
| Chính sách, điều kiện và tiền hoàn | Đã có ([#35](https://github.com/thanhhau15112000-dev/impossible/pull/35), [#16](https://github.com/thanhhau15112000-dev/impossible/pull/16)) |
| Voucher, trả hàng theo nhóm, điều kiện theo nhóm hàng và tình trạng sản phẩm | Đã có ([#44](https://github.com/thanhhau15112000-dev/impossible/pull/44), [#39](https://github.com/thanhhau15112000-dev/impossible/pull/39)) |
| Agent, hoàn thiện portal gửi yêu cầu và phê duyệt | Agent đã có phần nền: khung Trợ lý trên Ticket, màn hình cấu hình và endpoint MCP, [công cụ chỉ đọc](docs/integration.md#phần-đã-triển-khai), chưa thử với mô hình thật. Portal gửi yêu cầu và phê duyệt đã có bản chạy thử trong `itc_return_demo`, hoàn thiện ở Sprint 2 |
| Chi mô phỏng, đối soát, GHN | Đã có bản chạy thử, vận đơn GHN chạy mô phỏng hoặc Sandbox, hoàn thiện ở Sprint 3 |

**Đọc trước · [Impossible vận hành như thế nào?](docs/overview.md)** Theo dõi một yêu cầu trả chuột từ website GocSetUp đến khi kế toán xác nhận chi 400.000đ.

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

Chi tiết: [Quy trình nghiệp vụ](docs/design/business-baseline.md).

Kịch bản chạy thử và các ca nghiệm thu được mô tả trong [Nghiệm thu và demo](docs/acceptance-and-demo.md). Cách nhóm kiểm thử xem ở [Test strategy](docs/testing/test-strategy.md).

## Chạy Odoo 19 cục bộ

[Hướng dẫn Q02–Q10](docs/refund-implementation.md) mô tả cách thử chính sách và phép tính hoàn tiền, kèm [đối chiếu 40 tình huống](docs/q05-comparison.md).

Cài Docker Desktop hoặc Docker Engine có Compose v2. Mở PowerShell tại thư mục gốc của repo. Nếu đã có `.env`, giữ nguyên tệp và thêm các biến còn thiếu từ [.env.example](.env.example). Mật khẩu mẫu chỉ dùng cho máy cá nhân. Chọn mật khẩu trước khi khởi tạo PostgreSQL vì sửa `.env` sau đó không đổi mật khẩu trong database đã tạo.

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
docker compose up -d
docker compose ps
docker compose logs --tail 50 odoo
```

Mở [Odoo](http://localhost:8069), tạo database `impossible`, lưu mật khẩu quản lý database và thông tin đăng nhập quản trị viên. Nếu cổng 8069 đã được dùng, đổi `ODOO_PORT` trong `.env`, chạy lại `docker compose up -d` và mở cổng mới.

Vào **Apps**, tìm **Refund Agent** và chọn **Activate**. Nếu chưa thấy addon, bật chế độ nhà phát triển và chọn **Apps → Update Apps List**. Trong **Settings → Users & Companies → Groups**, tìm “Hoàn tiền” để kiểm tra các nhóm theo [D28](docs/design/business-baseline.md#L107). Có thể thêm cùng một nhân viên vào nhiều nhóm. Việc kiểm tra quyền khi thao tác sẽ được triển khai cùng từng chức năng.

### Cập nhật và kiểm thử addon

Odoo đọc trực tiếp mã trong `odoo_addons`. Khi sửa Python, chạy `docker compose restart odoo`. Khi đổi XML hoặc manifest, dừng tiến trình web trước khi nâng cấp. Thay `impossible` nếu đã chọn tên database khác. Chỉ chạy kiểm thử trên database thử nghiệm.

```powershell
docker compose stop odoo
docker compose run --rm odoo odoo -d impossible -u refund_agent --stop-after-init
docker compose run --rm odoo odoo -d impossible_test -i refund_agent --test-tags /refund_agent --stop-after-init
docker compose up -d
```

Lần kiểm thử tiếp theo trên `impossible_test`, đổi `-i` thành `-u`. Xem dòng tổng kết test trong log để kiểm tra số ca đã chạy và số lỗi.

Chạy `docker compose down` để dừng và giữ dữ liệu. Chạy lại bằng `docker compose up -d`. **Chỉ dùng `docker compose down -v` khi muốn xóa toàn bộ database và tệp Odoo trong các volume của môi trường này.**

**Tra cứu theo vai trò.** Xem [20 nhóm chính sách, xử lý yêu cầu hủy và 8 quyết định dùng cho demo](docs/design/refund-policies.md) cùng [demo khách xin hủy khi kế toán chuẩn bị chi và 28 ca kiểm tra](docs/policy-scenarios.md). Xem [quy trình ba vai trò và bảng bàn giao Jira](docs/design/business-handoff.md). Đây là đặc tả, chưa xác minh trên Odoo.

## Demo tích hợp

Dự kiến cài `gocsetup_demo` để dựng cửa hàng mẫu trên Odoo, sau đó cài `refund_agent` để thêm chức năng trả hàng. Module hoàn tiền phải chạy được cả trên Odoo chưa cài cửa hàng mẫu. Xem [ranh giới hai addon](docs/design/architecture.md#hai-addon) và [ca kiểm tra tích hợp](docs/acceptance-and-demo.md#kiểm-tra-hai-addon).

## Đặc tả đang áp dụng

| Phần | Đọc khi cần |
| --- | --- |
| [01 · Định hướng và phạm vi](docs/design/design-direction.md) | Chọn việc bắt buộc, giới hạn công sức và phần để sau |
| [02 · Quy trình nghiệp vụ](docs/design/business-baseline.md) | Theo một Ticket từ lúc khách hỏi đến khi đóng |
| [03 · Kiến trúc](docs/design/architecture.md) | Hiểu luồng dữ liệu, quyền và tích hợp |
| [04 · Mô hình dữ liệu](docs/design/data-model.md) | Xác định nguồn dữ liệu, quan hệ và ràng buộc |
| [05 · Agent và công cụ](docs/integration.md) | Biết agent được đọc, tính và ghi gì |
| [06 · Nghiệm thu và demo](docs/acceptance-and-demo.md) | Chọn kịch bản, kết quả mong đợi và bằng chứng |

## Chạy khung ứng dụng

Cài `uv` và Python 3.12, sau đó chạy từ thư mục gốc của repo.

```sh
uv sync --locked
uv run --locked python -m impossible --help
uv run --locked python -m pytest
```

Lệnh `--help` hiển thị trợ giúp. Xem [các ca nghiệm thu](docs/acceptance-and-demo.md) để phân biệt kiểm tra tự động và demo nghiệp vụ.

## CI kiểm tra gì?

GitHub Actions chạy trên PR và push vào `staging` hoặc `main`. Thay đổi chỉ liên quan tài liệu, báo cáo hoặc skill được bỏ qua. Có thể chạy thủ công. Lượt mới thay thế lượt đang chạy trên cùng PR.

- **Python 3.12** dùng cache theo `uv.lock`, kiểm tra biên dịch, kiểu, pytest và chạy wheel trong môi trường sạch.
- **Odoo 19** kiểm tra cài đặt, kiểm thử và nâng cấp từng addon độc lập. Khi đủ hai addon, CI kiểm tra thêm cài ghép và nâng cấp cùng nhau.
- **Nghiệp vụ** xem [cách chạy bộ ca hoàn tiền](docs/acceptance-and-demo.md#kiểm-thử-tự-động). Khi chưa có phần xử lý để gọi, pytest báo bỏ qua bộ này. Trạng thái CI thành công lúc đó chỉ xác nhận phần đã chạy.

## Cấu trúc thư mục

```text
impossible/
├── AGENTS.md            # Hướng dẫn cho AI coding agent
├── .env.example         # Biến môi trường mẫu (không chứa giá trị thật)
├── docs/
│   ├── *.md             # Đặc tả và hướng dẫn đang áp dụng
│   ├── requirements/    # product-brief, srs
│   ├── business/        # chinh-sach-doi-tra, refund-workflow, phan-loai-yeu-cau, refund-tai-quay, swimlane, product-direction
│   ├── research/        # odoo, odoo-modules, ai-chatbot, feasibility-poc, tech-stack
│   ├── design/          # architecture, integration, technical-abstract, mvp-scope, ocr-hoa-don
│   ├── planning/        # project-plan, timeline
│   └── testing/         # test-strategy, data-mau
├── data/mau/            # CSV dữ liệu mô phỏng (sinh bằng tools/gen_data.py)
├── tools/               # gen_data.py, refund_rules.py, import_odoo.py/.bat
├── src/impossible/      # Package Python
├── tests/               # Test pytest
├── odoo_addons/         # refund_agent, gocsetup_demo, itc_return_demo
├── assets/              # Logo nhóm
├── report/              # Slide ý tưởng và báo cáo tiến độ từng buổi
└── README.md
```

## Tài liệu theo nhóm

Bảng dưới gồm tài liệu yêu cầu, nghiên cứu và kế hoạch. File nào còn theo bản D3 có ghi chú ở đầu file.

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
| PostgreSQL | 16 (theo `compose.yaml`) |
| uv | bản mới nhất |
| AI API key | OpenAI hoặc Anthropic (mỗi nhóm tự lo) |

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
