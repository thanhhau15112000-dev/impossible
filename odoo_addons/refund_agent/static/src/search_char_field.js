import { useEffect } from "@odoo/owl";
import { browser } from "@web/core/browser/browser";
import { registry } from "@web/core/registry";
import { CharField, charField } from "@web/views/fields/char/char_field";

/**
 * Ô nhập chữ, nhấn Enter thì chạy một nút của màn hình.
 * Cách dùng: widget="refund_search_char" options="{'action': 'action_search'}"
 */
export class RefundSearchCharField extends CharField {
    static props = { ...CharField.props, action: { type: String } };

    setup() {
        super.setup();
        useEffect(
            (input) => {
                if (!input) {
                    return;
                }
                const onKeydown = (ev) => this.onKeydown(ev);
                input.addEventListener("keydown", onKeydown);
                // Đặt con trỏ sẵn để gõ được ngay. Phải chờ vì hộp thoại tự chọn nút đầu tiên khi mở.
                const timer = browser.setTimeout(() => input.focus());
                return () => {
                    browser.clearTimeout(timer);
                    input.removeEventListener("keydown", onKeydown);
                };
            },
            () => [this.input.el]
        );
    }

    onKeydown(ev) {
        // Đang gõ dấu tiếng Việt (isComposing) hoặc giữ phím thì bỏ qua.
        if (ev.key !== "Enter" || ev.isComposing || ev.repeat) {
            return;
        }
        ev.preventDefault();
        const { record } = this.props;
        // Đi cùng đường với việc bấm nút: Odoo lưu nội dung đang gõ rồi mới gọi.
        this.env.onClickViewButton({
            clickParams: { name: this.props.action, type: "object" },
            getResParams: () => ({
                context: record.context,
                evalContext: record.evalContext,
                resModel: record.resModel,
                resId: record.resId,
                resIds: record.resIds,
            }),
        });
    }
}

registry.category("fields").add("refund_search_char", {
    ...charField,
    component: RefundSearchCharField,
    extractProps: (fieldInfo) => ({
        ...charField.extractProps(fieldInfo),
        action: fieldInfo.options.action,
    }),
});
