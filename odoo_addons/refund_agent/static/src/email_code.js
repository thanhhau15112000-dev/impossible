import { Component, onWillUnmount, useState, xml } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardFieldProps } from "@web/views/fields/standard_field_props";

class RefundEmailCode extends Component {
    static props = standardFieldProps;
    static template = xml`
        <div class="bg-light border rounded p-3 mb-3">
            <h5>Xác minh qua email</h5>
            <t t-if="props.record.data[props.name]">
                <div class="mb-3">Gửi mã đến <strong t-esc="props.record.data[props.name]"/> của khách trên đơn gốc.</div>
                <div class="d-flex flex-wrap align-items-center gap-2">
                    <button type="button" class="btn btn-outline-primary" t-on-click="send"
                            t-att-disabled="state.busy || state.wait">
                        <t t-if="state.wait">Gửi lại sau <t t-esc="state.wait"/> giây</t>
                        <t t-elif="state.sent">Gửi lại mã</t>
                        <t t-else="">Gửi mã OTP</t>
                    </button>
                    <input type="text" inputmode="numeric" autocomplete="one-time-code"
                           placeholder="Nhập 6 chữ số" aria-label="Mã OTP" maxlength="6"
                           class="form-control bg-white border rounded px-3 py-2" style="max-width: 11rem"
                           t-model="state.code" t-on-keydown="onKeydown"/>
                    <button type="button" class="btn btn-primary" t-on-click="verify"
                            t-att-disabled="state.busy || !valid">Xác minh</button>
                </div>
                <div class="mt-2" aria-live="polite" t-att-class="state.error ? 'text-danger' : 'text-muted'">
                    <t t-esc="state.message"/>
                </div>
            </t>
            <div t-else="">Đơn chưa có email hợp lệ. Cần đối chiếu thông tin khách trước khi tiếp tục.</div>
        </div>`;

    setup() {
        this.orm = useService("orm");
        this.state = useState({ code: "", message: "", busy: false, wait: 0, sent: false, error: false });
        onWillUnmount(() => clearInterval(this.timer));
    }
    onKeydown(event) {
        if (event.key === "Enter") {
            event.preventDefault();
            this.verify();
        }
    }
    get valid() {
        return /^[0-9]{6}$/.test(this.state.code);
    }
    async send() {
        if (this.state.busy || this.state.wait) return;
        const record = this.props.record;
        this.state.busy = true;
        try {
            const reply = await this.orm.call("refund.case", "action_send_otp", [[record.resId], record.data.version]);
            Object.assign(this.state, { code: "", sent: true, error: false, message: reply.message, wait: reply.wait });
            clearInterval(this.timer);
            this.timer = setInterval(() => {
                if (--this.state.wait <= 0) clearInterval(this.timer);
            }, 1000);
        } finally {
            this.state.busy = false;
        }
    }
    async verify() {
        if (!this.valid || this.state.busy) return;
        this.state.busy = true;
        const record = this.props.record;
        try {
            const result = await this.orm.call("refund.case", "action_verify_otp",
                [[record.resId], record.data.version, this.state.code]);
            this.state.code = "";
            if (result.verified) {
                await record.load();
            } else {
                this.state.error = true;
                this.state.message = result.error;
            }
        } finally {
            this.state.busy = false;
        }
    }
}
registry.category("fields").add("refund_email_code", { component: RefundEmailCode, supportedTypes: ["char"] });
