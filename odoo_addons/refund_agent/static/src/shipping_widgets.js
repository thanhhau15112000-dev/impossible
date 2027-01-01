/** @odoo-module **/
import { Component, useState, onWillUnmount, xml } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { standardFieldProps } from "@web/views/fields/standard_field_props";

const SHIP_STEPS = [
    { key: "ready", label: "Chờ lấy hàng" },
    { key: "picked", label: "Đã lấy hàng" },
    { key: "transit", label: "Đang vận chuyển" },
    { key: "delivered", label: "Giao thành công" },
];

const ISSUE_STAGE_BY_GHN = {
    pick_fail: 0,
    ready_to_pick: 0,
    picking: 0,
    money_collect_picking: 0,
    picked: 1,
    storing: 2,
    transporting: 2,
    sorting: 2,
    delivering: 2,
    money_collect_delivering: 2,
    delivery_fail: 2,
    waiting_to_return: 2,
    return: 2,
    return_transporting: 2,
    return_sorting: 2,
    returning: 2,
    return_fail: 2,
    returned: 2,
    damage: 2,
    lost: 2,
    exception: 2,
    scrap: 2,
};

async function copyText(text) {
    if (navigator.clipboard && window.isSecureContext) {
        try {
            await navigator.clipboard.writeText(text);
            return true;
        } catch {
            // Fall through to execCommand fallback
        }
    }
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.setAttribute("readonly", "");
    ta.style.position = "fixed";
    ta.style.left = "-9999px";
    document.body.appendChild(ta);
    ta.select();
    let ok = false;
    try {
        ok = document.execCommand("copy");
    } catch {
        ok = false;
    } finally {
        document.body.removeChild(ta);
    }
    return ok;
}

class CopyCodeField extends Component {
    static props = standardFieldProps;

    setup() {
        this.state = useState({ copied: false });
        this._timer = null;
        onWillUnmount(() => {
            if (this._timer) clearTimeout(this._timer);
        });
    }

    get value() {
        return this.props.record.data[this.props.name] || "";
    }

    async onCopy(ev) {
        ev.preventDefault();
        ev.stopPropagation();
        if (!this.value) return;
        const ok = await copyText(this.value);
        if (!ok) return;
        this.state.copied = true;
        if (this._timer) clearTimeout(this._timer);
        this._timer = setTimeout(() => {
            this.state.copied = false;
        }, 1800);
    }

    static template = xml`
        <button t-if="value"
                type="button"
                t-att-class="'rf_copy_code' + (state.copied ? ' is_copied' : '')"
                t-att-title="state.copied ? 'Copied' : 'Bấm để sao chép mã vận đơn'"
                t-on-click="onCopy">
            <span class="rf_copy_text" t-esc="value"/>
            <span class="rf_copy_hint" aria-live="polite">
                <t t-if="state.copied">✓ Copied</t>
                <t t-else="">
                    <svg viewBox="0 0 16 16" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true">
                        <rect x="5" y="5" width="8" height="9" rx="1.5"/>
                        <path d="M3 10.5V3.5A1.5 1.5 0 0 1 4.5 2H10"/>
                    </svg>
                </t>
            </span>
        </button>`;
}

registry.category("fields").add("refund_copy_code", {
    component: CopyCodeField,
    supportedTypes: ["char"],
});

class ShippingProgressField extends Component {
    static props = standardFieldProps;

    get status() {
        return this.props.record.data[this.props.name] || "";
    }

    get ghnStatus() {
        return this.props.record.data.shipping_ghn_status || "";
    }

    get statusLabel() {
        const map = new Map(this.props.record.fields[this.props.name].selection);
        return map.get(this.status) || this.status;
    }

    get steps() {
        const value = this.status;
        const normalIndex = SHIP_STEPS.findIndex((s) => s.key === value);
        if (normalIndex >= 0) {
            return SHIP_STEPS.map((step, i) => ({
                ...step,
                tone: value === "delivered" || i < normalIndex ? "done" : i === normalIndex ? "current" : "",
                note: "",
            }));
        }
        // Ngoại lệ (failed / issue / unknown / cancelled): gắn đúng chặng xảy ra thay vì đẩy lên trước Chờ lấy hàng.
        const at =
            value === "failed"
                ? 0
                : value === "cancelled"
                    ? 0
                    : this.ghnStatus in ISSUE_STAGE_BY_GHN
                        ? ISSUE_STAGE_BY_GHN[this.ghnStatus]
                        : 0;
        const tone = value === "failed" || value === "cancelled" ? "bad" : "warn";
        return SHIP_STEPS.map((step, i) => ({
            ...step,
            tone: i < at ? "done" : i === at ? tone : "",
            note: i === at ? this.statusLabel : "",
        }));
    }

    static template = xml`
        <ol class="rf_ship_progress" aria-label="Tiến độ vận chuyển">
            <li t-foreach="steps" t-as="step" t-key="step.key"
                t-att-class="step.tone"
                t-att-aria-current="step.tone &amp;&amp; step.tone !== 'done' ? 'step' : false">
                <span class="rf_ship_step_title" t-esc="step.note || step.label"/>
                <small t-if="step.note" class="rf_ship_step_sub" t-esc="step.label"/>
            </li>
        </ol>`;
}

registry.category("fields").add("refund_shipping_progress", {
    component: ShippingProgressField,
    supportedTypes: ["selection"],
});
