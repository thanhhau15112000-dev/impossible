import { Component, xml } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { standardFieldProps } from "@web/views/fields/standard_field_props";
import { runAction } from "./run_action";

/**
 * Hiện các lựa chọn thành hàng tab, bấm tab nào thì chạy ngay một hàm của màn hình.
 * Cách dùng: widget="refund_search_tabs" options="{'action': 'action_search', 'clear': 'query'}"
 */
export class RefundSearchTabsField extends Component {
    static template = xml`
        <ul class="nav nav-tabs mb-3" role="tablist">
            <li t-foreach="tabs" t-as="tab" t-key="tab[0]" class="nav-item" role="presentation">
                <button type="button" class="nav-link" role="tab"
                        t-att-class="{ active: tab[0] === value }"
                        t-att-aria-selected="tab[0] === value ? 'true' : 'false'"
                        t-on-click="() => this.onSelect(tab[0])"
                        t-esc="tab[1]"/>
            </li>
        </ul>`;
    static props = {
        ...standardFieldProps,
        action: { type: String },
        clear: { type: String, optional: true },
    };

    get tabs() {
        return this.props.record.fields[this.props.name].selection;
    }

    get value() {
        return this.props.record.data[this.props.name];
    }

    async onSelect(value) {
        const { action, clear, name, record } = this.props;
        const changes = { [name]: value };
        if (clear) {
            // Nội dung của mục cũ thường không hợp với mục mới.
            changes[clear] = false;
        }
        await record.update(changes);
        await runAction(this.env, record, action);
    }
}

registry.category("fields").add("refund_search_tabs", {
    component: RefundSearchTabsField,
    supportedTypes: ["selection"],
    extractProps: ({ options }) => ({ action: options.action, clear: options.clear }),
});
