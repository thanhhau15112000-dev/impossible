import { useEffect } from "@odoo/owl";
import { browser } from "@web/core/browser/browser";
import { registry } from "@web/core/registry";
import { CharField, charField } from "@web/views/fields/char/char_field";
import { runAction } from "./run_action";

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
        runAction(this.env, this.props.record, this.props.action);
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
