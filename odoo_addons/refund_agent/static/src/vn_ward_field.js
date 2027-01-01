/** @odoo-module **/
import { Component, useState, useEffect, useRef, onWillStart, xml } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";
import { registry } from "@web/core/registry";
import { standardFieldProps } from "@web/views/fields/standard_field_props";

function extractProvinceId(record, fieldName) {
    const val = record?.data?.[fieldName];
    if (Array.isArray(val)) return val[0] || 0;
    if (val && typeof val === "object" && "id" in val) return val.id || 0;
    return Number(val) || 0;
}

class VnWardSelectField extends Component {
    static props = {
        ...standardFieldProps,
        provinceField: { type: String },
        placeholder: { type: String, optional: true },
    };

    setup() {
        this.orm = useService("orm");
        this.rootRef = useRef("root");
        this.searchRef = useRef("search");
        this.state = useState({ wards: [], loading: false, loadedFor: null, open: false, query: "" });
        this._requestSeq = 0;

        onWillStart(async () => {
            await this.loadWards(this.provinceId);
        });
        useEffect(
            (stateId) => {
                if (stateId !== this.state.loadedFor) {
                    this.state.open = false;
                    this.state.query = "";
                    this.loadWards(stateId);
                }
            },
            () => [this.provinceId]
        );
        useEffect(
            (isOpen) => {
                if (!isOpen) return;
                this.searchRef.el?.focus();
                const onDocClick = (ev) => {
                    if (this.rootRef.el && !this.rootRef.el.contains(ev.target)) {
                        this.state.open = false;
                    }
                };
                document.addEventListener("mousedown", onDocClick, true);
                return () => document.removeEventListener("mousedown", onDocClick, true);
            },
            () => [this.state.open]
        );
    }

    get provinceId() {
        return extractProvinceId(this.props.record, this.props.provinceField);
    }

    async loadWards(stateId) {
        const seq = ++this._requestSeq;
        this.state.loadedFor = stateId;
        if (!stateId) {
            this.state.wards = [];
            this.state.loading = false;
            return;
        }
        this.state.loading = true;
        try {
            const rows = await this.orm.call("refund.case", "get_vn_wards", [stateId]);
            if (seq === this._requestSeq) {
                this.state.wards = Array.isArray(rows) ? rows : [];
            }
        } catch {
            if (seq === this._requestSeq) {
                this.state.wards = [];
            }
        } finally {
            if (seq === this._requestSeq) {
                this.state.loading = false;
            }
        }
    }

    get currentValue() {
        return this.props.record.data[this.props.name] || "";
    }

    get filteredWards() {
        const q = this.state.query.trim().toLowerCase();
        if (!q) return this.state.wards;
        return this.state.wards.filter((w) => (w.name || "").toLowerCase().includes(q));
    }

    toggleOpen() {
        if (this.props.readonly || this.state.loading) return;
        this.state.open = !this.state.open;
        if (this.state.open) this.state.query = "";
    }

    selectWard(name) {
        this.props.record.update({ [this.props.name]: name || false });
        this.state.open = false;
        this.state.query = "";
    }

    onInputChange(ev) {
        this.props.record.update({ [this.props.name]: ev.target.value || false });
    }

    static template = xml`
        <div class="w-100" t-ref="root">
            <div t-if="state.wards.length" class="rf_ward_picker">
                <button type="button"
                        class="rf_ward_trigger"
                        t-att-disabled="props.readonly || state.loading"
                        t-on-click="toggleOpen">
                    <span t-att-class="currentValue ? '' : 'is_placeholder'"
                          t-esc="currentValue || props.placeholder || 'Chọn phường / xã / đặc khu...'"/>
                    <svg class="rf_ward_caret" viewBox="0 0 16 16" width="12" height="12" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true">
                        <path d="M4 6l4 4 4-4"/>
                    </svg>
                </button>
                <div t-if="state.open" class="rf_ward_menu">
                    <input type="search" class="rf_ward_search" t-ref="search"
                           placeholder="Tìm phường / xã / đặc khu..."
                           t-model="state.query"/>
                    <ul class="rf_ward_list">
                        <li t-foreach="filteredWards" t-as="ward" t-key="ward.code || ward.name">
                            <button type="button"
                                    t-att-class="ward.name === currentValue ? 'is_active' : ''"
                                    t-on-click="() => this.selectWard(ward.name)"
                                    t-esc="ward.name"/>
                        </li>
                        <li t-if="!filteredWards.length" class="rf_ward_empty">Không tìm thấy phường/xã phù hợp.</li>
                    </ul>
                </div>
            </div>
            <input t-else=""
                   type="text"
                   class="o_input w-100"
                   t-att-disabled="props.readonly"
                   t-att-placeholder="state.loading ? 'Đang tải phường/xã...' : (props.placeholder || 'Nhập phường / xã / đặc khu')"
                   t-att-value="currentValue"
                   t-on-change="onInputChange"/>
        </div>`;
}

registry.category("fields").add("refund_vn_ward", {
    component: VnWardSelectField,
    supportedTypes: ["char"],
    extractProps: ({ options }) => ({
        provinceField: options.province_field || "to_province_id",
        placeholder: options.placeholder || "Chọn phường / xã / đặc khu...",
    }),
});
