# Quy trình trả hàng và bàn giao theo công việc

[20 nhóm chính sách](refund-policies.md#ds) · [Quyết định C1–C8](refund-policies.md#chot) · [Ca K01–K28](../policy-scenarios.md) · [Đáp án Q04](sample-policies-and-cases.md)

## Trước và sau khi cài Impossible

Phần này đáp ứng nội dung phân tích của [ITCP-9](https://thanhtanto1208.atlassian.net/browse/ITCP-9) và [ITCP-46](https://thanhtanto1208.atlassian.net/browse/ITCP-46). Quy trình trước cài là giả định so sánh cho cửa hàng mẫu, chưa phải kết quả khảo sát cửa hàng thật.

| Bước | Trước cài | Sau cài theo thiết kế |
|---|---|---|
| Bán hàng | Cửa hàng đã có đơn, hóa đơn, giao nhận và thu tiền trên Odoo | Giữ nguyên chứng từ và lịch sử. Module hoàn tiền dùng được cả khi không có cửa hàng demo |
| Tiếp nhận | Khách liên hệ cửa hàng, nhân viên tìm đơn và hỏi món cần trả | Khách chọn dòng hàng trên trang đơn hoặc nhờ nhân viên tại quầy. Xác minh quyền trước khi giữ số lượng |
| Đánh giá | Nhân viên tra điều khoản, hỏi kho và tính từng khoản | Tập hợp kết quả kho, chính sách lúc mua, thực thu và lịch sử trên cùng hồ sơ. Người xử lý xem được căn cứ |
| Chi và theo dõi | Người duyệt và kế toán trao đổi tình trạng chi | Tách xác nhận, duyệt và chi mô phỏng. Nhìn thấy yêu cầu hủy đang chặn chi và truy lại từng người xử lý |

Trong phạm vi đồ án có đơn trực tuyến và tại quầy, VND, hàng theo chiếc, trả tại quầy hoặc GHN, chứng từ chi mô phỏng và bàn giao hướng khác. Chuyển tiền thật, quản lý xưởng sửa chữa, nhiều hãng vận chuyển và ứng dụng độc lập nằm ngoài phạm vi. Xem [phạm vi đã khóa](design-direction.md).

## Sơ đồ ba làn trách nhiệm

Đọc từ trái sang phải theo số bước. Làn nội bộ gộp nhân viên để dễ theo dõi, từng bước vẫn kiểm quyền độc lập.

```mermaid
flowchart LR
    subgraph A["Khách hàng"]
        a["1. Chọn món và gửi yêu cầu"]
        b["3. Giao tại quầy hoặc GHN"]
        c["6. Xác nhận phương án"]
        d["9. Nhận kết quả"]
    end
    subgraph B["Tiếp nhận và kho"]
        e["2. Xác minh, giữ đúng món"]
        f["4a. Nhận hàng trả"]
        kiem["4b. Kiểm từng dòng hàng"]
        g["5. Đối chiếu chính sách và đề xuất"]
        h["10. Kiểm tra bàn giao và đóng"]
    end
    subgraph C["Người duyệt và kế toán"]
        i["7. Người có quyền duyệt"]
        j["8. Kế toán kiểm tra và chi mô phỏng"]
    end
    a --> e --> b --> f --> kiem --> g --> c --> i -->|Bản mới sau rút hủy cần quản lý gỡ giữ trước| j --> d --> h
    kiem -->|Chưa thấy lỗi| x["Kho kiểm lại"] --> kiem
    i -->|Khách xin hủy trước khi chi| y["Chặn duyệt và chi, quản lý xét hủy"]
    y -->|Đồng ý hủy| r["Kho bàn giao, xử lý phí, quản lý kết thúc hủy"] --> h
    y -->|Rút hoặc bác khi kho còn giữ hàng| s["Lập bản mới, vẫn chặn chi"] --> c
    j -->|Mất phản hồi| z["Đối soát lần cũ"]
    z -->|Thành công| d
    z -->|Thất bại và có yêu cầu hủy| y
```

**Ba ngoại lệ cần trình bày.** K17 giữ hồ sơ mở khi chưa thấy lỗi. K06 dừng xuất tiền ngay khi nhận yêu cầu hủy hợp lệ trước chi, chỉ kết thúc hủy sau bàn giao. K09–K10 kiểm tra kết quả cũ khi đã bắt đầu chi, không tự gửi lần mới. Nếu giao dịch thất bại và không có yêu cầu hủy thì kiểm lại quyền, số dư, phiên bản và các điều kiện chi trước khi kế toán thử lại trên cùng chứng từ.

## Bảng bàn giao 8 việc chính

Mỗi dòng quy định kết quả cần quan sát khi triển khai. Các mã K, RC, TM và AC là tình huống cần thử, chưa phải xác nhận đã chạy. Nhóm Q05 gồm ba việc con nên không cộng thêm ba việc vào tổng chính.

| Công việc | Kết quả nghiệp vụ phải có | Người dùng kết quả và ca kiểm |
|---|---|---|
| [Q02 · ITCP-92](https://thanhtanto1208.atlassian.net/browse/ITCP-92) | Quản lý nhập điều khoản và duyệt bản mới. Khóa bản đã duyệt. Ngừng áp dụng chỉ tác động đơn mới. Hai bản trùng phạm vi và ngày thì dừng chọn, chuyển quản lý. | H03, Q03, Q10 dùng đúng bản. Thử sửa bản đã duyệt, đơn trước và sau ngày đổi, K15 và TM-10 |
| [Q03 · ITCP-155](https://thanhtanto1208.atlassian.net/browse/ITCP-155) | Xét sơ bộ theo lời khai rồi đánh giá lại theo kiểm hàng. Từng tiêu chí có điều khoản và kết luận đạt, không đạt hoặc thiếu dữ liệu. | T06 cung cấp biên bản. Q05, Q07, Q08 nhận kết quả. Thử RC02, TM-01, K15–K17 |
| [Q05 · ITCP-159](https://thanhtanto1208.atlassian.net/browse/ITCP-159) | Dùng thực thu H05 và kết quả Q03. Không chi trước kiểm hàng. Đề xuất tách tiền hoàn, từng khoản trừ, trần còn lại và bồi thường. | T07 trình duyệt, Phong kiểm P06. Xem ba việc con bên dưới |
| [Q06 · ITCP-97](https://thanhtanto1208.atlassian.net/browse/ITCP-97) | Kiểm lại nhóm ưu đãi khi tính, duyệt và chi. B trả trước được 300.000đ, A trả sau 600.000đ theo AC-05. AC-07 thiếu A thì chặn, giữ nguyên C ngoài nhóm. | P07 kiểm AC-05–AC-09, TM-08, K12 và K20 |
| [Q07 · ITCP-161](https://thanhtanto1208.atlassian.net/browse/ITCP-161) | Hai lần đánh giá có hai bản, chỉ rõ bản đang dùng và bản đã duyệt. Cảnh báo kèm nhãn, lý do và nguồn. AI không sửa tiền. | T07 và H06 cùng đọc một kết quả. Kiểm K17, K22 và K25 |
| [Q08 · ITCP-163](https://thanhtanto1208.atlassian.net/browse/ITCP-163) | Phân biệt hoàn, đổi, bảo hành, sửa, tư vấn và chuyển nhân viên. Quá hạn hoàn nhưng còn bảo hành thì không tính tiền hoàn. Giữ lịch sử khi đổi hướng. | T13 nhận bàn giao. Thử RC06, RC22 và K26 |
| [Q09 · ITCP-172](https://thanhtanto1208.atlassian.net/browse/ITCP-172) | Chọn tiền mặt hoặc chuyển khoản theo hạn mức, giữ chi khi xin hủy, đối soát trước khi chi lại. Tách bồi thường và điều chỉnh sau chi. | T04, T09, T10, T12 và H10 kiểm K01–K14, K18, K21–K23. Đối chiếu các quyết định C3, C4, C6–C8 |
| [Q10 · ITCP-171](https://thanhtanto1208.atlassian.net/browse/ITCP-171) | Loại sản phẩm ngoài phạm vi. Nếu bật tách người thì chặn kiêm nhiệm dù đủ quyền riêng. Nếu tắt vẫn cần quyền từng bước. Thời hạn bằng chứng giữ theo bộ gốc. | H02 và T08 kiểm K21, K24, K27, K28. Thử thêm sản phẩm ngoài danh mục và người duyệt và người chi khác nhau |

### Ba việc con của Q05

- [Q05.1 · ITCP-186](https://thanhtanto1208.atlassian.net/browse/ITCP-186) — Ca tính tay RC01 hoàn 400.000đ cho SP02. [SO001 trên Odoo cài mới](../policy-scenarios.md) hoàn 840.000đ cho GS-09. Phân bổ 1.752.507đ thành 876.254đ và 876.253đ, thử trả ngược thứ tự theo K19.
- [Q05.2 · ITCP-187](https://thanhtanto1208.atlassian.net/browse/ITCP-187) — Kiểm đủ bốn trường hợp K18. Mỗi khoản trừ có điều khoản. Cùng món đã mở thiếu hộp ra 2.279.200đ và 2.072.000đ theo RC28 và TM-05.
- [Q05.3 · ITCP-188](https://thanhtanto1208.atlassian.net/browse/ITCP-188) — Đối chiếu riêng RC01–RC40 với Q04. Lưu mã ca, số mong đợi, kết quả thực tế, điều khoản, chênh lệch, nguyên nhân và người xử lý. Phân biệt sai do ứng dụng với dữ liệu cũ làm tròn nghìn hoặc tự duyệt. Chỉ ghi đạt sau khi chạy và bàn giao kết quả cho Phong.

**Điều kiện báo cáo.** Q11 và Q12 dùng bảng này để mô tả nghiệp vụ. Chỉ dùng kết quả chạy thực tế cho phần nghiệm thu. Ghi riêng ca chưa chạy và nêu rõ chi tiền là mô phỏng.
