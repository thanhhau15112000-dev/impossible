# H03 · Bàn giao môi trường merchant mẫu `gocsetup_demo`

[ITCP-90](https://thanhtanto1208.atlassian.net/browse/ITCP-90) · `feat/h03-gocsetup-demo` → `staging` · Phục vụ T03 (`ITCP-91`), P02 (`ITCP-153`), P11 (`ITCP-105`)

Tài liệu này bàn giao trọn bộ **H03.1 → H03.6** của addon `odoo_addons/gocsetup_demo` (gồm cả mặt tiền Website/eCommerce dùng catalog thật từ `GocSetUp` và font `Mona Sans`). Các bước chờ tích hợp T03/Q02/P11 được tách rõ ở mục 5.

## 1. Cách cài đặt và chạy độc lập

`gocsetup_demo` chỉ phụ thuộc module chuẩn Odoo 19 Community (`base`, `l10n_vn`, `sale_management`, `sale_stock`, `point_of_sale`, `account`, `stock`, `portal`, `website`, `website_sale`) và **không** phụ thuộc `refund_agent`.

```powershell
# Cài mới trên DB sạch và chạy toàn bộ test của gocsetup_demo
odoo --stop-after-init --without-demo=True -d gocsetup_demo -i gocsetup_demo --test-tags /gocsetup_demo

# Nâng cấp để xác minh không tạo trùng dữ liệu
odoo --stop-after-init --without-demo=True -d gocsetup_demo -u gocsetup_demo --test-tags /gocsetup_demo
```

Trên DB sạch có `account`, [hooks.py](../odoo_addons/gocsetup_demo/hooks.py) thay `_auto_install_template` của Odoo 19 bằng `setup_store(env)` để nạp thẳng hệ thống tài khoản `vn` (VND), bảng giá VND, journal `cash`/`bank`, `pos.config` `Quầy GocSetUp` và dữ liệu mẫu ngay sau khi registry tải xong.

`Bảng giá GocSetUp (VND)` có `sequence` 1 để đơn mới mặc định tính bằng VND, đứng trước bảng giá `Mặc định` do Odoo tự sinh. Database cài từ phiên bản `gocsetup_demo` 19.0.1.0.0 nhận thay đổi này khi chạy `-u gocsetup_demo`. Đơn đã tạo giữ nguyên bảng giá cũ.

Biến môi trường tùy chọn khi nạp dữ liệu:
- `REFUND_SHIFT=auto` (mặc định): dời ngày sao cho mốc `2026-12-15` thành ngày hiện tại để giữ đúng số ngày xét hạn.
- `REFUND_SHIFT=0` (hoặc số nguyên): giữ ngày gốc hoặc dời đúng số ngày chỉ định.

## 2. Cấu hình, vai trò và tài khoản mẫu

Tất cả bản ghi mẫu gắn `ir.model.data` `noupdate=True` trong module `gocsetup_demo`. **Không** gán mật khẩu mặc định trong dữ liệu addon.

| Loại | `xml_id` | Định danh | Ghi chú |
| --- | --- | --- | --- |
| Nhân viên Sales + Kho | `gocsetup_demo.user_gocsetup_sales` | `gocsetup_sales` | `base.group_user`, `sales_team.group_sale_salesman`, `stock.group_stock_user` |
| Thu ngân POS | `gocsetup_demo.user_gocsetup_cashier` | `gocsetup_cashier` | `base.group_user`, `point_of_sale.group_pos_user` |
| Khách Portal (có `RC01`) | `gocsetup_demo.portal_user_kh01` | `kh01@example.com` | `KH01`, 5 đơn Sales (gồm `SO001`) + 1 đơn POS (`POS027`) |
| Khách Portal (đối chứng) | `gocsetup_demo.portal_user_kh02` | `kh02@example.com` | `KH02`, 7 đơn Sales (`SO002`, ...) + 1 đơn POS (`POS078`) |
| Khách Portal (chỉ POS) | `gocsetup_demo.portal_user_kh03` | `kh03@example.com` | `KH03`, 0 đơn Sales + 5 đơn POS (`POS001`, ...) |

**Lưu ý đơn POS:** Odoo portal mặc định (`/my/orders`) chỉ hiển thị đơn Sales; đơn POS (`POS027`, `POS001`, ...) không xuất hiện trên `/my/orders` và được tra cứu tại quầy.

## 3. Bộ dữ liệu 300 đơn mẫu, đơn demo `RC01` và catalog storefront

Nguồn CSV đặt tại `odoo_addons/gocsetup_demo/data/mau/` (sao chép nguyên bản từ commit `41ec0d0:data/mau`), nạp qua [seed_data.py](../odoo_addons/gocsetup_demo/seed_data.py).

| Nhóm dữ liệu | Số lượng | Mẫu `xml_id` | Ghi chú |
| --- | --- | --- | --- |
| Khách hàng | `80` | `customer_kh01`..`customer_kh80` | Thêm 2 khách cấu hình H03.1 (`partner_demo_online`, `partner_demo_pos`) |
| Sản phẩm backend (CSV) | `40` | `product_sp01`..`product_sp40` | `website_published=False`, đã gỡ khỏi `public_categ_ids`, tag nội bộ `visible_to_customers=False`; chỉ phục vụ 300 đơn backend & `/my/orders` |
| Sản phẩm storefront (GocSetUp) | `20` | `gs_prod_*` (`GS-01`..`GS-20`) | Lấy từ `data/gocsetup_catalog.json` kèm ảnh riêng; `website_published=True` |
| Danh mục storefront có SP | `20` | `gs_cat_*` | Hiển thị trên `/` (cột phải Hero) và sidebar trái `/shop` |
| Đơn Sales | `189` | `order_so001`..`order_so189` | Gồm 6 đơn chưa có `ngay_nhan` (`SO003`, `SO011`, `SO015`, `SO082`, `SO094`, `SO188`) giữ ở trạng thái xác nhận, chưa giao/xuất hóa đơn |
| Đơn POS gốc | `111` | `order_pos001`..`order_pos111` | Đã thu và xuất kho trong `Quầy GocSetUp` |
| Lịch sử hoàn | `21` | `refund_*` | `15` credit note (`out_refund`) + `6` đơn hoàn POS (nên tổng `pos.order` = `117`) |

### Đơn demo chính `RC01` = `SO001`

`SO001` nằm sẵn trong bộ 300 đơn (`order_so001`), không tạo thêm đơn lẻ thứ 301:
- **Khách:** `KH01` (`Nguyễn Văn An`, `kh01@example.com`, `0901000001`).
- **Dòng 1:** `SP01` Laptop ASUS TUF Gaming F15, SL `1`, `15.000.000đ`, serial `ASU0124181213` (ghi trong mô tả dòng).
- **Dòng 2:** `SP02` Chuột không dây Logitech M331, SL `1`, niêm yết `450.000đ`, giảm riêng `50.000đ`, giá thực trả **`400.000đ`**.
- **Chứng từ:** Tổng `15.400.000đ`, đã giao đủ, hóa đơn đã ghi sổ và đã thu.
- **Chính sách mẫu:** [policy_gocsetup_v1.json](../odoo_addons/gocsetup_demo/data/policy_gocsetup_v1.json) (trích `GOCSETUP-V1` từ PR #9 / Q04 `ITCP-152`). Không ghi vào `refund.policy` vì model này thuộc `refund_agent`.

## 4. Giao diện Website/eCommerce (`H03.2`) và điểm bàn giao `T03`

- **Chủ đề:** Nền tối mờ cố định `bg-f1w16.jpg` (`body::before`, `blur(3px) brightness(0.32)`), font self-hosted `Mona Sans`, form/input/search/login/autofill khóa nền tối `#161920`, footer tối tương phản cao.
- **Trang chủ (`/`):** Hero 2 cột (trái giới thiệu + nút `/shop`, `/my/orders`; phải danh mục 20 nhóm không đánh số, hover trong suốt không tô nền hộp), lưới 20 card `GS-01`..`GS-20` phẳng 1 tầng (ảnh nền `#ffffff`, bỏ mã SKU, bỏ tag mô tả, không gạch chân khi hover, giá `1.15rem` bold), đã bỏ carousel và section 3 cột hỗ trợ cuối trang.
- **Cửa hàng (`/shop`):** Ẩn thanh filmstrip ngang, đẩy `Search` + `Sort By` lên cùng hàng tiêu đề `All products`, danh mục dọc cuộn độc lập (`overscroll-behavior: contain`) ở sidebar trái dưới `Price Range` (đã bỏ mũi tên toggle), ẩn wishlist và nút giỏ hàng `data-publish="off"`, icon giỏ hàng đen lớn (`1.75rem`, `bottom: 6px; left: 14px`) trượt in/out từ ngoài mép trái khi hover.
- **Trang portal (`/my/orders`):** Giữ nguyên template chuẩn Odoo 19 (`id` và cấu trúc gốc không bị thay đổi), sẵn sàng cho **T03** (`ITCP-91`). Trên DB mới cài nên lấy động qua `env.ref("gocsetup_demo.order_so001").id`.

## 5. Kết quả kiểm tra và phần chưa xác minh

**Đã xác minh cục bộ:**
- Python gates: `compileall -q src tests odoo_addons/gocsetup_demo` (`PASS`), `mypy src tests odoo_addons/refund_agent/services` (`PASS`, 8 files), `pytest -q -ra --strict-markers` (`23 passed, 1 skipped`), `uv build` (`PASS`).
- Upgrade & sync trên preview `odoo:19.0` + `postgres:16-alpine` (bundle cuối `/web/assets/1/e5af260/web.assets_frontend.min.css`): `pub_total=20`, `pub_gs=20`, `pub_sp=0`, `sp_with_pub_cat=0`, `VISIBLE_TAGS=[]`, `so=189`, `po_total=117`.
- Live HTTP checks: `/` (`200`, `0` middots trong `<main>`, `20` danh mục, `20` card SP, không còn `#support`/`gsHeroCarousel`), `/shop` (`200`, `21` link sidebar gồm `Tất cả sản phẩm` + `20` danh mục), `/shop/category/3` (`200`, `1` SP ẩn danh), `/shop/cart` (`200`), `/web/login` (`200`), `/contactus` (`200`).
- **H03 clean-DB (lần chạy trước khi chỉnh UI cuối & bỏ publish `SP01..SP40`):** cài sạch + nâng cấp + cài ghép `refund_agent` đạt `0 failed, 0 error(s) of 12 tests`.

**Chưa xác minh lại / chờ CI & P11:**
- Chạy lại clean-DB `-i`/`-u gocsetup_demo --test-tags /gocsetup_demo` trên bản commit cuối (bị gián đoạn do server khởi động lại và Docker Desktop dừng) — cần xác minh qua job CI `Odoo 19` sau khi push hoặc chạy lại cục bộ khi bật Docker.
- Kiểm thử e2e checkout tự động (thêm giỏ → đổi SL → đặt đơn → `/my/orders`) và kiểm tra chuyển động hover in/out trên trình duyệt thật.
- Nạp `GOCSETUP-V1` qua form **Q02** khi `refund.policy` sẵn sàng; kiểm **P0-17** khi **T03** hoàn thành.
- Lưu ý dung lượng addon `~18.17 MB` (chủ yếu ảnh PNG lớn trong `static/src/img/products/`). Ảnh nền `bg-f1w16.jpg` là ảnh thương hiệu bên thứ ba dùng cho demo theo yêu cầu.
