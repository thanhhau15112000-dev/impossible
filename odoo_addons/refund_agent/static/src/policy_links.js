import { Component, useState, xml } from "@odoo/owl";
import { Dialog } from "@web/core/dialog/dialog";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";

class ClausePicker extends Component {
    static components = { Dialog };
    static props = { close: Function, data: Object };
    static template = xml`
        <Dialog title="props.data.title" size="'lg'">
            <div class="d-flex align-items-center gap-3 mb-3">
                <input class="form-control" type="search" placeholder="Tìm theo mã hoặc nội dung"
                       aria-label="Tìm văn bản" t-model="state.query"/>
                <strong class="text-nowrap">Đã chọn <t t-esc="count"/> / <t t-esc="state.rows.length"/></strong>
            </div>
            <p t-if="!props.data.editable" class="text-muted">Phiên bản đã khóa. Bạn chỉ có thể xem các liên kết.</p>
            <p t-if="!state.rows.length">Chưa có văn bản. Hãy thêm dòng ở tab Văn bản chính sách.</p>
            <p t-elif="!visibleRows.length">Không tìm thấy văn bản phù hợp.</p>
            <div class="list-group">
                <label t-foreach="visibleRows" t-as="row" t-key="row.id"
                       class="list-group-item list-group-item-action d-flex align-items-start gap-3 py-2"
                       t-att-class="{'bg-primary-subtle': row.checked}">
                    <input type="checkbox" class="form-check-input flex-shrink-0" t-model="row.checked"
                           t-att-aria-label="row.code" t-att-disabled="!props.data.editable || state.saving"/>
                    <strong style="min-width: 75px" t-esc="row.code"/>
                    <span style="white-space: pre-wrap" t-esc="row.text"/>
                </label>
            </div>
            <t t-set-slot="footer">
                <button t-if="props.data.editable" type="button" class="btn btn-primary"
                        t-att-disabled="state.saving" t-on-click="save">Lưu liên kết</button>
                <button type="button" class="btn btn-secondary" t-on-click="props.close">Đóng</button>
            </t>
        </Dialog>`;

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = useState({ query: "", saving: false, rows: this.props.data.rows.map(r => ({...r})) });
    }

    get count() {
        return this.state.rows.filter(row => row.checked).length;
    }

    get visibleRows() {
        const query = this.state.query.trim().toLowerCase();
        return this.state.rows.filter(r => (r.code + " " + r.text).toLowerCase().includes(query));
    }

    async save() {
        if (this.state.saving) return;
        this.state.saving = true;
        const { policyId, topic, ruleId } = this.props.data;
        const ids = this.state.rows.filter(r => r.checked).map(r => r.id);
        try {
            await this.orm.call("refund.policy", "action_save_clause_links", [[policyId], topic, ruleId, ids]);
            this.props.close();
            await this.action.doAction("soft_reload");
        } finally {
            this.state.saving = false;
        }
    }
}

registry.category("actions").add("refund_agent.choose_clauses", (env, action) => {
    env.services.dialog.add(ClausePicker, { data: action.params });
});
