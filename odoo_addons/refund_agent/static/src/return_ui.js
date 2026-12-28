import { Dialog } from "@web/core/dialog/dialog";
import { useService } from "@web/core/utils/hooks";
import { deserializeDateTime, formatDateTime } from "@web/core/l10n/dates";
import { Component, useState, onWillUpdateProps, xml } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { standardFieldProps } from "@web/views/fields/standard_field_props";
import { X2ManyField } from "@web/views/fields/x2many/x2many_field";

const fields = registry.category("fields");
class ReturnHistory extends Component {
    static components = { Dialog };
    static props = { close: Function, title: String, events: Array };
    static template = xml`
        <Dialog title="props.title" size="'lg'">
            <p t-if="!props.events.length">Chưa có thao tác.</p>
            <article class="border-top py-3" t-foreach="props.events" t-as="item" t-key="item.id">
                <div class="d-flex justify-content-between flex-wrap">
                    <strong t-esc="item.audit_title"/>
                    <small class="text-muted" t-esc="item.time"/>
                </div>
                <div class="text-muted mb-1" t-esc="item.actor_id[1]"/>
                <div style="white-space:pre-wrap" t-esc="item.audit_detail || ''"/>
                <div t-if="item.reason" t-esc="item.reason"/>
            </article>
            <t t-set-slot="footer">
                <button type="button" class="btn btn-primary" t-on-click="props.close">Đóng</button>
            </t>
        </Dialog>`;
}

class CorrectionDialog extends Component {
    static components = { Dialog };
    static props = { close: Function, record: Object };
    setup() {
        this.orm = useService("orm");
        const line = this.props.record;
        this.info = line.data.edit_info;
        this.original = Object.fromEntries(Object.entries(this.info).map(([k, v]) => [k, v.value]));
        this.form = useState({ values: { ...this.original }, reason: "", busy: false, error: "" });
        this.revision = line.model.root.data.version;
    }
    async save() {
        if (this.form.busy) return;
        const changes = {};
        for (const [key, value] of Object.entries(this.form.values)) {
            const next = ["requested_qty", "missing_accessory_count"].includes(key) ? Number(value) : value;
            if (this.original[key] !== next) changes[key] = next;
        }
        if (!Object.keys(changes).length || !this.form.reason.trim()) {
            this.form.error = "Cần thay đổi ít nhất một trường và ghi lý do chỉnh sửa.";
            return;
        }
        this.form.busy = true;
        const line = this.props.record;
        try {
            await this.orm.call("refund.case.line", "apply_correction",
                [[line.resId], this.revision, this.original, changes, this.form.reason]);
            await line.model.root.load();
            this.props.close();
        } catch (error) {
            this.form.error = error.data?.message || error.message;
            this.form.busy = false;
        }
    }
    static template = xml`
        <Dialog title="'Chỉnh sửa · ' + props.record.data.return_product" size="'md'">
            <label class="d-block mb-3" t-foreach="Object.keys(info)" t-as="key" t-key="key">
                <span class="fw-bold" t-esc="info[key].label"/>
                <select t-if="info[key].options.length" class="form-select mt-1" t-att-name="key" t-model="form.values[key]">
                    <option t-foreach="info[key].options" t-as="opt" t-key="opt[0]" t-att-value="opt[0]" t-esc="opt[1]"/>
                </select>
                <input t-else="" class="form-control mt-1" t-att-name="key" t-att-type="['requested_qty', 'missing_accessory_count'].includes(key) ? 'number' : 'text'" t-model="form.values[key]"/>
            </label>
            <p class="text-muted" t-if="!info.requested_qty">Đã nhận hàng, sửa số lượng qua chứng từ kho.</p>
            <label class="d-block fw-bold">Lý do chỉnh sửa
                <textarea class="form-control mt-1" name="correction_reason" t-model="form.reason"/>
            </label>
            <p class="mt-2 text-muted">Sửa số lượng, lý do hoặc kết quả kiểm sẽ tính lại và phải duyệt lại.</p>
            <div role="alert" class="text-danger" t-if="form.error" t-esc="form.error"/>
            <t t-set-slot="footer">
                <button class="btn btn-primary" t-att-disabled="form.busy" t-on-click="save">Cập nhật</button>
                <button class="btn btn-secondary" t-att-disabled="form.busy" t-on-click="props.close">Hủy</button>
            </t>
        </Dialog>`;
}
class CorrectionField extends Component {
    static props = standardFieldProps;
    setup() { this.dialog = useService("dialog"); }
    edit() { this.dialog.add(CorrectionDialog, { record: this.props.record }); }
    static template = xml`
        <button type="button" class="btn btn-link text-nowrap rf_edit" t-if="Object.keys(props.record.data.edit_info || {}).length"
                t-on-click.stop="edit">Chỉnh sửa</button>`;
}
fields.add("refund_edit", { component: CorrectionField, supportedTypes: ["json"] });

class ConclusionField extends Component {
    static props = standardFieldProps;
    static template = xml`
        <div t-att-class="props.record.data.review_error ? 'rf_conflict' : ''">
            <span t-esc="props.record.data.conclusion"/>
            <small t-if="props.record.data.review_error" class="d-block" t-esc="props.record.data.review_error"/>
        </div>`;
}
fields.add("refund_conclusion", { component: ConclusionField, supportedTypes: ["char"] });

class ReturnProgress extends Component {
    get confirmAgain() { return this.props.record.data.review_summary?.confirm; }
    get errors() { return this.props.record.data.review_summary?.errors || 0; }
    async locate() {
        this.select(2);
        requestAnimationFrame(() => {
            const el = Array.from(document.querySelectorAll(".rf_conflict")).find(node => node.getClientRects().length);
            el?.scrollIntoView({ block: "center" });
        });
    }
    setup() {
        this.tab = useState({ index: null });
        let key = this.props.record.resId + ":" + this.state;
        onWillUpdateProps(({record, name}) => {
            const next = record.resId + ":" + record.data[name];
            if (key !== next) this.tab.index = null;
            key = next;
        });
        this.dialog = useService("dialog");
        this.orm = useService("orm");
    }
    get selected() {
        return this.tab.index ?? this.phase;
    }
    select(index) {
        this.tab.index = index < this.phase ? index : null;
    }
    async history() {
        const id = this.props.record.resId;
        const events = await this.orm.searchRead("refund.event", [["case_id", "=", id]],
            ["occurred_at", "actor_id", "audit_title", "audit_detail", "reason"],
            { order: "occurred_at, id" });
        if (id !== this.props.record.resId) return;
        this.dialog.add(ReturnHistory, {
            title: "Nhật ký thao tác",
            events: events
                .map(e => ({ ...e, time: formatDateTime(deserializeDateTime(e.occurred_at)) })),
        });
    }
    static props = standardFieldProps;
    phases = ["Tiếp nhận", "Nhận hàng", "Kiểm hàng", "Xác nhận, duyệt", "Hoàn tiền"];
    get position() {
        const name = this.props.record.data.name;
        return this.phase === undefined ? name : `${name} · Bước ${this.phase + 1}/${this.phases.length}`;
    }
    get finished() { return ["paid", "closed"].includes(this.state); }
    // Ticket đóng mà không chi tiền thì không được ghi là đã duyệt hoàn hay đã chi.
    get noPayout() {
        const data = this.props.record.data;
        return this.state === "closed" && !data.payment_id && !data.pos_refund_id;
    }
    stepTitle(index) {
        return index === 4 && this.noPayout ? "Hoàn tất" : this.phases[index];
    }
    tone(index) {
        if (index === 2 && this.errors) return "rf_invalid";
        if (index === 3 && this.confirmAgain) return "rf_reconfirm";
        if (index === 3 && this.noPayout) return "";
        if (index === 4 && this.finished) return "complete";
        return index === this.selected ? "current" : index < this.phase ? "complete" : "";
    }
    get phase() {
        return { draft: 0, verified: 0, waiting_return: 1, received: 2, inspected: 2,
            waiting_confirm: 3, waiting_approval: 3, approved: 4, paid: 4, closed: 4 }[this.state];
    }
    get state() { return this.props.record.data[this.props.name]; }
    get label() {
        return new Map(this.props.record.fields[this.props.name].selection).get(this.state);
    }
    static template = xml`
        <div class="rf_progress" t-att-data-review="selected !== phase ? selected.toString() : false">
            <strong t-esc="label"/>
            <span class="text-muted ms-2" t-if="props.record.resId" t-esc="position"/>
            <button t-if="props.record.resId" type="button" class="btn btn-link float-end py-0"
                    t-on-click="() => this.history()">Nhật ký thao tác</button>
            <ol t-if="phase !== undefined">
                <li t-foreach="phases" t-as="title" t-key="title"
                    t-att-class="tone(title_index)"
                    t-att-aria-current="title_index === phase ? 'step' : false">
                    <button type="button" t-att-disabled="title_index > phase || !props.record.resId"
                            t-on-click="() => this.select(title_index)" t-att-aria-pressed="title_index === selected ? 'true' : 'false'">
                        <t t-esc="this.stepTitle(title_index)"/>
                        <span t-if="title_index === 2 &amp;&amp; errors"> · <t t-esc="errors"/> cần đối chiếu</span>
                    </button>
                </li>
            </ol>
            <div t-if="confirmAgain" class="alert alert-warning mt-3">
                Phương án đã cập nhật. Khách cần xác nhận lại trước khi duyệt.
            </div>
            <div t-if="errors > 1" class="alert alert-danger mt-3 d-flex align-items-center justify-content-between">
                <span>Cần đối chiếu kết luận kiểm hàng của <t t-esc="errors"/> sản phẩm trước khi duyệt.</span>
                <button class="btn btn-outline-danger" type="button" t-on-click="locate">Đi đến chỗ chênh lệch đầu tiên</button>
            </div>
            <div t-if="selected !== phase" class="mt-3 d-flex align-items-center justify-content-between bg-light rounded p-3">
                <strong>Đang xem lại · <t t-esc="this.stepTitle(selected)"/></strong>
                <button type="button" class="btn btn-primary" t-on-click="() => this.select(this.phase)">
                    Về bước hiện tại · <t t-esc="this.stepTitle(phase)"/>
                </button>
            </div>
        </div>`;
}
fields.add("refund_progress", { component: ReturnProgress, supportedTypes: ["selection"] });

class ShippingSteps extends Component {
    static props = standardFieldProps;
    static template = xml`
        <ol class="rf_ship" aria-label="Trạng thái vận chuyển">
            <li t-foreach="steps" t-as="step" t-key="step.key" t-att-class="step.tone"
                t-att-aria-current="step.tone and step.tone !== 'done' ? 'step' : false" t-esc="step.label"/>
        </ol>`;
    get steps() {
        const value = this.props.record.data[this.props.name];
        const labels = new Map(this.props.record.fields[this.props.name].selection);
        const path = ["ready", "picked", "transit", "delivered"];
        const at = path.indexOf(value);
        const steps = path.map((key, i) => ({ key, label: labels.get(key),
            tone: value === "delivered" || i < at ? "done" : i === at ? "current" : "" }));
        // Trạng thái ngoài đường đi bình thường đứng riêng ở đầu dải.
        if (at < 0 && value) {
            const tone = ["failed", "cancelled"].includes(value) ? "bad" : "warn";
            steps.unshift({ key: value, label: labels.get(value), tone });
        }
        return steps;
    }
}
fields.add("refund_shipping", { component: ShippingSteps, supportedTypes: ["selection"] });

class TicketProducts extends X2ManyField {
    static props = { ...X2ManyField.props, stage: String };
    static components = { ...X2ManyField.components, CorrectionField, ConclusionField };
    label(row, key) {
        return new Map(row.fields[key].selection).get(row.data[key]);
    }
    static template = xml`
        <div class="rf_products">
            <article t-foreach="list.records" t-as="row" t-key="row.id">
                <t t-set="d" t-value="row.data"/>
                <header class="d-flex align-items-center justify-content-between gap-2 mb-2">
                    <strong t-esc="d.return_product"/>
                    <CorrectionField t-if="['intake','inspect','live'].includes(props.stage)" record="row" name="'edit_info'" readonly="true"/>
                </header>
                <dl>
                    <t t-if="['intake','live','receipt'].includes(props.stage)">
                        <div><dt>Khách muốn trả</dt><dd t-esc="d.requested_qty"/></div>
                    </t>
                    <div t-if="['intake','live'].includes(props.stage)">
                        <dt>Lý do trả hàng</dt><dd t-esc="label(row, 'reason_code')"/>
                    </div>
                    <div t-if="['receipt','inspect','approval'].includes(props.stage) || (props.stage === 'live' &amp;&amp; d.received_qty)">
                        <dt>Kho đã nhận</dt><dd t-esc="d.received_qty"/>
                    </div>
                    <t t-if="['inspect','approval'].includes(props.stage) || (props.stage === 'live' &amp;&amp; (d.inspection_state !== 'not_inspected' || d.review_error))">
                        <div><dt>Kết quả kiểm hàng</dt><dd>
                            <ConclusionField record="row" name="'conclusion'" readonly="true"/>
                        </dd></div>
                        <div t-if="d.disposition"><dt>Nếu chấp nhận, chuyển đến<sup class="text-info px-1" data-tooltip="Kho sẽ nhận món này nếu yêu cầu được chấp nhận" data-tooltip-touch-tap-to-show="true">?</sup></dt><dd t-esc="label(row, 'disposition')"/></div>
                    </t>
                </dl>
                <p t-if="['receipt','inspect','live'].includes(props.stage) &amp;&amp; d.reserved_serials"><span>Số sê-ri khách đăng ký trả<sup class="text-info px-1" data-tooltip="Kho đối chiếu số này với số in trên hàng nhận lại" data-tooltip-touch-tap-to-show="true">?</sup></span><t t-esc="d.reserved_serials"/></p>
                <p t-if="['intake','live'].includes(props.stage) &amp;&amp; d.customer_note"><span>Khách mô tả</span><t t-esc="d.customer_note"/></p>
                <p t-if="['inspect','live'].includes(props.stage) &amp;&amp; d.inspection_note"><span>Ghi chú của kho</span><t t-esc="d.inspection_note"/></p>
                <a t-if="props.stage === 'live' &amp;&amp; d.inspection_photo" target="_blank" rel="noopener"
                   t-att-href="'/web/image/refund.case.line/' + row.resId + '/inspection_photo'">Xem ảnh kiểm hàng</a>
            </article>
            <Pager t-if="list.count > list.limit" t-props="pagerProps"/>
        </div>`;
}
const relation = fields.get("one2many");
fields.add("ticket_products", {
    ...relation, component: TicketProducts,
    extractProps: (info, dynamic) => ({ ...relation.extractProps(info, dynamic), stage: info.options.stage }),
});

class ReturnRows extends X2ManyField {
    setQty(row, input) {
        // Giữ đúng số đã gõ để ô báo lỗi. Ô trống, số lẻ hoặc số quá cột integer lưu 0.
        const value = Number(input.value);
        return row.update({ return_qty: Number.isInteger(value) && Math.abs(value) < 1e9 ? value : 0 });
    }
    qtyError(d) {
        if (d.return_qty >= 1 && d.return_qty <= d.available_qty) return "";
        return d.available_qty === 1 ? "Chỉ trả được 1." : `Nhập từ 1 đến ${d.available_qty}.`;
    }
    static template = xml`
        <div class="rf_rows">
            <div class="d-flex justify-content-between mb-2">
                <strong>Sản phẩm trong đơn</strong>
                <span aria-live="polite" t-if="list.records.some(r => r.data.chosen)">Đã chọn <t t-esc="list.records.filter(r => r.data.chosen).length"/> / <t t-esc="list.records.length"/></span>
            </div>
            <section t-foreach="list.records" t-as="row" t-key="row.id" t-att-class="row.data.chosen ? 'selected' : ''">
                <t t-set="d" t-value="row.data"/>
                <button type="button" class="rf_row" t-att-disabled="!d.available_qty"
                        t-att-aria-expanded="d.chosen ? 'true' : 'false'"
                        t-on-click="() => row.update({chosen: !d.chosen})">
                    <span><strong t-esc="d.product_name"/><small t-esc="d.product_code"/></span>
                    <span class="text-end"><strong t-esc="d.paid_amount"/></span>
                    <span class="rf_counts">Đã mua <b t-esc="d.ordered_qty"/><t t-if="d.delivered_qty != d.ordered_qty"> · Đã giao <b t-esc="d.delivered_qty"/></t><t t-if="d.returned_qty"> · Đã trả <b t-esc="d.returned_qty"/></t><t t-if="d.held_qty"> · Đang xử lý <b t-esc="d.held_qty"/><sup class="text-info px-1" data-tooltip="Số món đang nằm trong Ticket khác chưa xong, không tạo thêm được" data-tooltip-touch-tap-to-show="true">?</sup></t></span>
                    <span class="text-end rf_action">
                        <t t-if="!d.available_qty">Không còn số lượng để trả</t>
                        <t t-else="">Có thể trả <b t-esc="d.available_qty"/><sup class="text-info px-1" data-tooltip="Số đã giao trừ số đã trả và số đang xử lý" data-tooltip-touch-tap-to-show="true">?</sup> · <t t-esc="d.chosen ? 'Bỏ chọn' : 'Chọn trả'"/></t>
                    </span>
                </button>
                <div t-if="d.chosen" class="rf_inputs">
                    <label>Số lượng trả
                        <t t-set="error" t-value="this.qtyError(d)"/>
                        <input class="form-control" type="number" min="1" t-att-max="d.available_qty"
                               t-att-class="{'is-invalid': error}" t-att-aria-invalid="error ? 'true' : 'false'"
                               t-att-value="d.return_qty"
                               t-on-input="ev => ev.target.value and this.setQty(row, ev.target)"
                               t-on-change="ev => this.setQty(row, ev.target)"/>
                        <small class="rf_error text-danger" role="alert" t-esc="error"/>
                    </label>
                    <label>Lý do trả hàng
                        <select class="form-select" required="required" t-on-change="ev => row.update({reason_code: ev.target.value})">
                            <option value="" disabled="disabled" t-att-selected="!d.reason_code">Chọn lý do trả hàng</option>
                            <option t-foreach="row.fields.reason_code.selection" t-as="reason" t-key="reason[0]"
                                    t-att-selected="reason[0] === d.reason_code" t-att-value="reason[0]" t-esc="reason[1]"/>
                        </select>
                    </label>
                    <label>Ghi chú <span class="text-muted fw-normal">(tuỳ chọn)</span>
                        <input class="form-control" placeholder="Mô tả tình trạng sản phẩm" t-att-value="d.customer_note || ''"
                               t-on-change="ev => row.update({customer_note: ev.target.value})"/>
                    </label>
                </div>
            </section>
            <Pager t-if="list.count > list.limit" t-props="pagerProps"/>
        </div>`;
}
fields.add("refund_rows", { ...fields.get("one2many"), component: ReturnRows });
