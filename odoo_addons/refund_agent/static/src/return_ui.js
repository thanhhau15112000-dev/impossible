import { Dialog } from "@web/core/dialog/dialog";
import { useService } from "@web/core/utils/hooks";
import { deserializeDateTime, formatDateTime } from "@web/core/l10n/dates";
import { Component, useState, onWillUpdateProps, xml } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { standardFieldProps } from "@web/views/fields/standard_field_props";
import { X2ManyField } from "@web/views/fields/x2many/x2many_field";
import { RefundAgent } from "./agent_panel";

const fields = registry.category("fields");
const LOG_STAGES = [
    { key: 0, label: "Tiếp nhận" },
    { key: 1, label: "Nhận hàng" },
    { key: 2, label: "Kiểm hàng" },
    { key: 3, label: "Xác nhận, duyệt" },
    { key: 4, label: "Hoàn tiền" },
];
const LOG_STAGE_LABELS = new Map(LOG_STAGES.map((s) => [s.key, s.label]));

function activityTone(event) {
    const kind = event.event_type || "";
    const detail = event.audit_detail || "";
    if (["cancel_request", "cancel_withdraw", "serial_report", "ghn_status"].includes(kind)) return "amber";
    if (kind === "state_changed" && (detail.includes("Đã hủy") || detail.includes("Từ chối"))) return "red";
    if (["created", "return_picking", "serial_decision"].includes(kind)) return "teal";
    if (kind === "state_changed" && (detail.includes("Chờ hoàn tiền") || detail.includes("Đã hoàn tiền") || detail.includes("Đã đóng"))) return "teal";
    return "violet";
}

function fileToBase64(file) {
    return new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => {
            const raw = String(reader.result || "");
            const idx = raw.indexOf(",");
            resolve(idx >= 0 ? raw.slice(idx + 1) : raw);
        };
        reader.onerror = () => reject(new Error("Không đọc được tệp ảnh."));
        reader.readAsDataURL(file);
    });
}

const GHN_STATUS_LABELS = {
    ready_to_pick: "Chờ lấy hàng",
    picking: "Đang đến lấy hàng",
    pick_fail: "Lấy hàng thất bại",
    picked: "Đã lấy hàng",
    storing: "Đang lưu kho trung chuyển",
    transporting: "Đang vận chuyển",
    sorting: "Đang phân loại",
    delivering: "Đang giao về kho",
    delivered: "Giao thành công",
    delivery_fail: "Giao về kho thất bại",
    waiting_to_return: "Chờ hoàn về người gửi",
    return: "Đang tạo yêu cầu hoàn",
    return_transporting: "Đang vận chuyển hoàn",
    return_sorting: "Đang phân loại hoàn",
    returning: "Đang hoàn về người gửi",
    return_fail: "Hoàn hàng thất bại",
    returned: "Đã hoàn về người gửi",
    exception: "Sự cố ngoại lệ",
    damage: "Hàng bị hư hỏng",
    lost: "Hàng bị thất lạc",
    scrap: "Hàng hủy / thanh lý",
    cancel: "Đã hủy vận đơn",
};
const ACTOR_ROLE_LABELS = {
    intake: "Tiếp nhận",
    inspection: "Kho",
    approval: "Người duyệt",
    manager: "Quản lý",
    payout: "Kế toán chi",
    admin: "Quản trị",
};

const REASON_EVENT_TYPES = new Set([
    "correction",
    "cancel_request",
    "cancel_withdraw",
    "serial_decision",
    "inspection_resolution",
    "note_updated",
]);

function formatAuditValue(value) {
    if (value === null || value === undefined || value === "") return "—";
    const text = String(value);
    if (/^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(\.\d+)?$/.test(text)) {
        try {
            return formatDateTime(deserializeDateTime(text.replace("T", " ").slice(0, 19)));
        } catch {
            return text;
        }
    }
    return text;
}

function formatAuditNote(raw) {
    if (!raw) return "";
    let text = String(raw);
    for (const [code, label] of Object.entries(GHN_STATUS_LABELS)) {
        text = text.replace(new RegExp(`\\b${code}\\b`, "g"), label);
    }
    return text;
}

class ReturnHistory extends Component {
    static components = { Dialog };
    static props = { close: Function, title: String, ticketName: { type: String, optional: true }, events: Array };
    setup() {
        const hasChanges = this.props.events.some((e) => e.log_category === "change");
        this.ui = useState({
            tab: hasChanges ? "change" : "activity",
            stage: "all",
            stageOpen: false,
            query: "",
            order: "desc",
        });
    }
    get dialogTitle() {
        return this.props.ticketName ? `${this.props.title} · ${this.props.ticketName}` : this.props.title;
    }
    get changeCount() {
        return this.props.events.filter((e) => e.log_category === "change").length;
    }
    get activityCount() {
        return this.props.events.filter((e) => e.log_category !== "change").length;
    }
    get tabEvents() {
        return this.props.events.filter((e) =>
            this.ui.tab === "change" ? e.log_category === "change" : e.log_category !== "change"
        );
    }
    stageCount(stageKey) {
        if (stageKey === "all") return this.tabEvents.length;
        return this.tabEvents.filter((e) => e.audit_stage === stageKey).length;
    }
    stageLabel(stageKey) {
        return LOG_STAGE_LABELS.get(stageKey) || "Tiếp nhận";
    }
    eventTone(event) {
        return activityTone(event);
    }
    eventChanges(event) {
        return Array.isArray(event.audit_changes)
            ? event.audit_changes.map((ch) => ({
                  ...ch,
                  oldText: formatAuditValue(ch.old),
                  newText: formatAuditValue(ch.new),
                  hasOld: ch.old !== null && ch.old !== undefined && ch.old !== "" && ch.old !== "—",
              }))
            : [];
    }
    eventNote(event) {
        return formatAuditNote(event.reason);
    }
    formatDetail(text) {
        return formatAuditNote(text);
    }
    isReasonEvent(event) {
        return REASON_EVENT_TYPES.has(event.event_type);
    }
    actorLabel(event) {
        const name = event.actor_id ? event.actor_id[1] : "—";
        const role = ACTOR_ROLE_LABELS[event.actor_role];
        return role ? `${name} · ${role}` : name;
    }
    get filteredEvents() {
        const q = this.ui.query.trim().toLowerCase();
        const rows = this.tabEvents.filter((e) => {
            if (this.ui.stage !== "all" && String(e.audit_stage) !== String(this.ui.stage)) return false;
            if (!q) return true;
            const hay = [
                e.audit_title,
                e.audit_detail,
                e.reason,
                formatAuditNote(e.reason),
                e.actor_id?.[1],
                e.rule_code,
                `v${e.version}`,
            ]
                .filter(Boolean)
                .join(" ")
                .toLowerCase();
            return hay.includes(q);
        });
        return this.ui.order === "desc" ? [...rows].reverse() : rows;
    }
    get groupedSections() {
        const items = this.filteredEvents;
        if (this.ui.stage !== "all") {
            const stageNum = Number(this.ui.stage);
            return items.length
                ? [{ key: stageNum, label: this.stageLabel(stageNum), items }]
                : [];
        }
        const stageOrder = this.ui.order === "desc" ? [...LOG_STAGES].reverse() : LOG_STAGES;
        return stageOrder
            .map((s) => ({
                key: s.key,
                label: s.label,
                items: items.filter((e) => (e.audit_stage ?? 0) === s.key),
            }))
            .filter((g) => g.items.length);
    }
    setTab(tab) {
        this.ui.tab = tab;
        this.ui.stage = "all";
        this.ui.stageOpen = false;
    }
    toggleStageMenu() {
        this.ui.stageOpen = !this.ui.stageOpen;
    }
    pickStage(value) {
        this.ui.stage = value;
        this.ui.stageOpen = false;
    }
    get stageButtonLabel() {
        if (this.ui.stage === "all") return `Tất cả giai đoạn (${this.stageCount("all")})`;
        const num = Number(this.ui.stage);
        return `${this.stageLabel(num)} (${this.stageCount(num)})`;
    }
    toggleOrder() {
        this.ui.order = this.ui.order === "desc" ? "asc" : "desc";
    }
    get stages() {
        return LOG_STAGES;
    }
    static template = xml`
        <Dialog title="dialogTitle" size="'lg'" contentClass="'rf_log_modal'" bodyClass="'p-0'">
            <div class="rf_log_shell">
                <div class="rf_log_toolbar">
                    <div class="rf_log_tabs" role="tablist" aria-label="Phân loại nhật ký">
                        <button type="button" role="tab"
                                t-att-aria-selected="ui.tab === 'change' ? 'true' : 'false'"
                                t-att-class="'rf_log_tab' + (ui.tab === 'change' ? ' is_active is_change' : '')"
                                t-on-click="() => this.setTab('change')">
                            <span>Thay đổi dữ liệu</span>
                            <span class="rf_log_count" t-esc="changeCount"/>
                        </button>
                        <button type="button" role="tab"
                                t-att-aria-selected="ui.tab === 'activity' ? 'true' : 'false'"
                                t-att-class="'rf_log_tab' + (ui.tab === 'activity' ? ' is_active is_activity' : '')"
                                t-on-click="() => this.setTab('activity')">
                            <span>Hoạt động</span>
                            <span class="rf_log_count" t-esc="activityCount"/>
                        </button>
                    </div>
                    <div class="rf_log_controls">
                        <input type="search" class="form-control form-control-sm rf_log_search"
                               placeholder="Tìm trong nhật ký..."
                               t-model="ui.query"/>
                        <div class="rf_stage_dropdown">
                            <button type="button" class="btn btn-sm btn-outline-secondary rf_stage_btn"
                                    t-att-aria-expanded="ui.stageOpen ? 'true' : 'false'"
                                    t-on-click="toggleStageMenu">
                                <span t-esc="stageButtonLabel"/>
                                <i class="fa fa-angle-down ms-1" aria-hidden="true"/>
                            </button>
                            <div class="rf_stage_menu" t-if="ui.stageOpen" role="menu">
                                <button type="button" role="menuitem"
                                        t-att-class="'rf_stage_option' + (ui.stage === 'all' ? ' is_selected' : '')"
                                        t-on-click="() => this.pickStage('all')">
                                    <span>Tất cả giai đoạn</span>
                                    <span class="rf_opt_count" t-esc="stageCount('all')"/>
                                </button>
                                <button type="button" role="menuitem"
                                        t-foreach="stages" t-as="st" t-key="st.key"
                                        t-att-class="'rf_stage_option' + (ui.stage === (st.key + '') ? ' is_selected' : '')"
                                        t-on-click="() => this.pickStage(st.key + '')">
                                    <span t-esc="st.label"/>
                                    <span class="rf_opt_count" t-esc="stageCount(st.key)"/>
                                </button>
                            </div>
                        </div>
                        <button type="button" class="btn btn-sm btn-outline-secondary text-nowrap"
                                t-on-click="toggleOrder">
                            <t t-esc="ui.order === 'desc' ? 'Mới nhất' : 'Cũ nhất'"/>
                        </button>
                    </div>
                </div>

                <div class="rf_log_body">
                    <div class="rf_log_empty" t-if="!groupedSections.length">
                        <strong>Không có mục phù hợp</strong>
                        <p class="mb-0 text-muted">
                            <t t-if="ui.query">Thử xóa từ khóa hoặc đổi giai đoạn.</t>
                            <t t-elif="ui.tab === 'change'">Chưa có thay đổi dữ liệu nào trong giai đoạn này.</t>
                            <t t-else="">Chưa có hoạt động nào trong giai đoạn này.</t>
                        </p>
                    </div>

                    <section class="rf_log_section" t-foreach="groupedSections" t-as="section" t-key="section.key">
                        <header class="rf_log_section_head">
                            <h5 class="mb-0" t-esc="section.label"/>
                            <span class="rf_section_meta" t-esc="section.items.length + ' mục'"/>
                        </header>

                        <div class="rf_log_list" t-if="ui.tab === 'change'">
                            <article t-foreach="section.items" t-as="item" t-key="item.id" class="rf_log_group">
                                <div class="rf_log_group_head">
                                    <div class="rf_log_title_wrap">
                                        <strong t-esc="item.audit_title"/>
                                        <span class="rf_log_meta_inline"
                                              t-att-title="item.rule_code ? 'Quy tắc ' + item.rule_code : ''"
                                              t-esc="'v' + item.version"/>
                                    </div>
                                    <div class="rf_log_meta">
                                        <span class="rf_log_actor" t-esc="actorLabel(item)"/>
                                        <span t-esc="item.time"/>
                                    </div>
                                </div>
                                <t t-set="rows" t-value="eventChanges(item)"/>
                                <div class="rf_diff_table" t-if="rows.length">
                                    <div class="rf_diff_head">
                                        <span>Trường</span>
                                        <span>Trước</span>
                                        <span/>
                                        <span>Sau</span>
                                    </div>
                                    <div class="rf_diff_row" t-foreach="rows" t-as="ch" t-key="ch.key">
                                        <span class="rf_diff_field" t-esc="ch.label"/>
                                        <span t-att-class="ch.hasOld ? 'rf_diff_old' : 'rf_diff_empty'" t-esc="ch.oldText"/>
                                        <span class="rf_diff_arrow" aria-hidden="true">→</span>
                                        <span class="rf_diff_new" t-esc="ch.newText"/>
                                    </div>
                                </div>
                                <div class="rf_log_reason" t-if="item.reason">
                                    <span t-esc="isReasonEvent(item) ? 'Lý do' : 'Chi tiết'"/>
                                    <div t-esc="eventNote(item)"/>
                                </div>
                            </article>
                        </div>

                        <div class="rf_timeline" t-else="">
                            <div t-foreach="section.items" t-as="item" t-key="item.id" class="rf_timeline_row">
                                <span t-att-class="'rf_timeline_dot dot_' + eventTone(item)" aria-hidden="true"/>
                                <div class="rf_timeline_main">
                                    <div class="rf_timeline_line">
                                        <strong t-esc="item.audit_title"/>
                                        <t t-set="rows" t-value="eventChanges(item)"/>
                                        <span class="rf_timeline_inline" t-if="rows.length">
                                            <t t-foreach="rows" t-as="ch" t-key="ch.key">
                                                <t t-esc="(ch_index ? ' · ' : '') + (ch.hasOld ? (ch.oldText + ' → ' + ch.newText) : (ch.label + ': ' + ch.newText))"/>
                                            </t>
                                        </span>
                                        <span class="rf_timeline_inline" t-elif="item.reason">
                                            <t t-if="isReasonEvent(item)">Lý do: </t>
                                            <t t-esc="eventNote(item)"/>
                                        </span>
                                        <span class="rf_timeline_inline" t-elif="item.audit_detail" t-esc="formatDetail(item.audit_detail)"/>
                                    </div>
                                    <div class="rf_timeline_sub" t-if="rows.length &amp;&amp; item.reason">
                                        <t t-if="isReasonEvent(item)">Lý do: </t>
                                        <t t-esc="eventNote(item)"/>
                                    </div>
                                </div>
                                <div class="rf_timeline_meta">
                                    <span class="rf_log_actor" t-esc="actorLabel(item)"/>
                                    <span t-esc="item.time"/>
                                    <span class="rf_log_meta_inline"
                                          t-att-title="item.rule_code ? 'Quy tắc ' + item.rule_code : ''"
                                          t-esc="'v' + item.version"/>
                                </div>
                            </div>
                        </div>
                    </section>
                </div>
            </div>
            <t t-set-slot="footer">
                <button type="button" class="btn btn-secondary" t-on-click="props.close">Đóng</button>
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
        this.form = useState({
            values: { ...this.original },
            photoName: "",
            reason: "",
            busy: false,
            error: "",
        });
        this.revision = line.model.root.data.version;
    }
    fieldType(key) {
        const meta = this.info[key];
        if (meta.options && meta.options.length) return "selection";
        if (meta.type) return meta.type;
        return ["requested_qty", "missing_accessory_count"].includes(key) ? "integer" : "char";
    }
    async onFileChange(key, ev) {
        const file = ev.target.files?.[0];
        if (!file) {
            this.form.values[key] = "";
            this.form.photoName = "";
            return;
        }
        if (file.size > 5 * 1024 * 1024) {
            this.form.error = "Ảnh kiểm hàng tối đa 5 MB.";
            ev.target.value = "";
            return;
        }
        try {
            this.form.values[key] = await fileToBase64(file);
            this.form.photoName = file.name;
            this.form.error = "";
        } catch (err) {
            this.form.error = err.message;
        }
    }
    async save() {
        if (this.form.busy) return;
        const changes = {};
        for (const [key, value] of Object.entries(this.form.values)) {
            const type = this.fieldType(key);
            if (type === "image") {
                if (value) changes[key] = value;
                continue;
            }
            const next = type === "integer" ? Number(value) : type === "boolean" ? Boolean(value) : value;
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
            <div class="mb-3" t-foreach="Object.keys(info)" t-as="key" t-key="key">
                <t t-set="ftype" t-value="fieldType(key)"/>
                <label t-if="ftype === 'boolean'" class="form-check d-flex align-items-center gap-2">
                    <input type="checkbox" class="form-check-input mt-0" t-att-name="key" t-model="form.values[key]"/>
                    <span class="fw-bold" t-esc="info[key].label"/>
                </label>
                <label t-elif="ftype === 'selection'" class="d-block">
                    <span class="fw-bold" t-esc="info[key].label"/>
                    <select class="form-select mt-1" t-att-name="key" t-model="form.values[key]">
                        <option t-foreach="info[key].options" t-as="opt" t-key="opt[0]" t-att-value="opt[0]" t-esc="opt[1]"/>
                    </select>
                </label>
                <label t-elif="ftype === 'text'" class="d-block">
                    <span class="fw-bold" t-esc="info[key].label"/>
                    <textarea class="form-control mt-1" rows="3" t-att-name="key" t-model="form.values[key]"/>
                </label>
                <label t-elif="ftype === 'image'" class="d-block">
                    <span class="fw-bold" t-esc="info[key].label"/>
                    <small class="text-muted ms-2" t-if="info[key].has_photo">(đang có ảnh — chọn tệp mới để thay thế)</small>
                    <input type="file" accept="image/jpeg,image/png,image/webp" class="form-control mt-1"
                           t-att-name="key" t-on-change="(ev) => this.onFileChange(key, ev)"/>
                    <small class="text-success d-block mt-1" t-if="form.photoName" t-esc="'Đã chọn: ' + form.photoName"/>
                </label>
                <label t-else="" class="d-block">
                    <span class="fw-bold" t-esc="info[key].label"/>
                    <input class="form-control mt-1" t-att-name="key" t-att-type="ftype === 'integer' ? 'number' : 'text'" t-model="form.values[key]"/>
                </label>
            </div>
            <p class="text-muted small" t-if="!info.requested_qty">Đã nhận hàng, sửa số lượng qua chứng từ kho.</p>
            <label class="d-block fw-bold">Lý do chỉnh sửa
                <textarea class="form-control mt-1" name="correction_reason" t-model="form.reason" placeholder="Ghi rõ vì sao cần điều chỉnh..."/>
            </label>
            <p class="mt-2 text-muted small">Mọi thay đổi đều lưu vào tab Log thay đổi dữ liệu. Sửa số lượng, lý do hoặc kết quả kiểm sẽ tính lại và phải duyệt lại.</p>
            <div role="alert" class="text-danger mt-2" t-if="form.error" t-esc="form.error"/>
            <t t-set-slot="footer">
                <button class="btn btn-primary" t-att-disabled="form.busy" t-on-click="save">Cập nhật</button>
                <button class="btn btn-secondary" t-att-disabled="form.busy" t-on-click="props.close">Hủy</button>
            </t>
        </Dialog>`;
}

class CaseCorrectionDialog extends Component {
    static components = { Dialog };
    static props = { close: Function, record: Object };
    setup() {
        this.orm = useService("orm");
        const rec = this.props.record;
        this.info = rec.data.case_edit_info || {};
        this.original = Object.fromEntries(Object.entries(this.info).map(([k, v]) => [k, v.value]));
        this.form = useState({ values: { ...this.original }, reason: "", busy: false, error: "" });
        this.revision = rec.data.version;
    }
    async save() {
        if (this.form.busy) return;
        const changes = {};
        for (const [key, value] of Object.entries(this.form.values)) {
            const type = this.info[key].type;
            const next = type === "integer" ? Number(value) : value;
            if (this.original[key] !== next) changes[key] = next;
        }
        if (!Object.keys(changes).length || !this.form.reason.trim()) {
            this.form.error = "Cần thay đổi ít nhất một trường và ghi lý do chỉnh sửa.";
            return;
        }
        this.form.busy = true;
        try {
            await this.orm.call("refund.case", "apply_case_correction",
                [[this.props.record.resId], this.revision, this.original, changes, this.form.reason]);
            await this.props.record.load();
            this.props.close();
        } catch (error) {
            this.form.error = error.data?.message || error.message;
            this.form.busy = false;
        }
    }
    static template = xml`
        <Dialog title="'Chỉnh sửa thông tin Ticket · ' + (props.record.data.name || '')" size="'md'">
            <div class="mb-3" t-foreach="Object.keys(info)" t-as="key" t-key="key">
                <label class="d-block">
                    <span class="fw-bold" t-esc="info[key].label"/>
                    <select t-if="info[key].type === 'selection'" class="form-select mt-1" t-att-name="key" t-model="form.values[key]">
                        <option value="">— Chưa chọn —</option>
                        <option t-foreach="info[key].options" t-as="opt" t-key="opt[0]" t-att-value="opt[0]" t-esc="opt[1]"/>
                    </select>
                    <textarea t-elif="info[key].type === 'text'" class="form-control mt-1" rows="2" t-att-name="key" t-model="form.values[key]"/>
                    <input t-else="" class="form-control mt-1" t-att-name="key" t-att-type="info[key].type === 'integer' ? 'number' : 'text'" t-model="form.values[key]"/>
                </label>
            </div>
            <label class="d-block fw-bold">Lý do chỉnh sửa
                <textarea class="form-control mt-1" name="case_correction_reason" t-model="form.reason" placeholder="Ghi rõ vì sao cần sửa thông tin Ticket..."/>
            </label>
            <p class="mt-2 text-muted small">Thay đổi phương thức hoàn hoặc bồi thường khi đang chờ xác nhận/duyệt sẽ đưa Ticket về bước tính lại để khách xác nhận lại. Kênh tiếp nhận chỉ ghi log, không tăng phiên bản.</p>
            <div role="alert" class="text-danger mt-2" t-if="form.error" t-esc="form.error"/>
            <t t-set-slot="footer">
                <button class="btn btn-primary" t-att-disabled="form.busy" t-on-click="save">Cập nhật</button>
                <button class="btn btn-secondary" t-att-disabled="form.busy" t-on-click="props.close">Hủy</button>
            </t>
        </Dialog>`;
}

class ChangeMethodDialog extends Component {
    static components = { Dialog };
    static props = { close: Function, record: Object };
    setup() {
        this.orm = useService("orm");
        this.form = useState({ reason: "", busy: false, error: "" });
        this.revision = this.props.record.data.version;
    }
    async confirm() {
        if (this.form.busy) return;
        if (!this.form.reason.trim()) {
            this.form.error = "Cần ghi lý do đổi cách trả hàng.";
            return;
        }
        this.form.busy = true;
        try {
            await this.orm.call("refund.case", "action_reset_return_method",
                [[this.props.record.resId], this.revision, this.form.reason]);
            await this.props.record.load();
            this.props.close();
        } catch (error) {
            this.form.error = error.data?.message || error.message;
            this.form.busy = false;
        }
    }
    static template = xml`
        <Dialog title="'Đổi cách trả hàng'" size="'sm'">
            <p class="mb-2">Ticket sẽ hủy phiếu nhập trả nháp (chưa nhận hàng), nhả sê-ri đã giữ và quay về bước <strong>Đã xác minh</strong> để chọn lại phương thức trả hàng.</p>
            <label class="d-block fw-bold">Lý do đổi cách trả hàng
                <textarea class="form-control mt-1" rows="3" t-model="form.reason" placeholder="Ví dụ: khách muốn chuyển sang GHN đến lấy..."/>
            </label>
            <div role="alert" class="text-danger mt-2" t-if="form.error" t-esc="form.error"/>
            <t t-set-slot="footer">
                <button class="btn btn-primary" t-att-disabled="form.busy" t-on-click="confirm">Quay về chọn lại</button>
                <button class="btn btn-secondary" t-att-disabled="form.busy" t-on-click="props.close">Hủy</button>
            </t>
        </Dialog>`;
}

class ChangeMethodField extends Component {
    static props = standardFieldProps;
    setup() { this.dialog = useService("dialog"); }
    open() { this.dialog.add(ChangeMethodDialog, { record: this.props.record }); }
    static template = xml`
        <button type="button" class="btn btn-outline-secondary" t-if="props.record.data.can_change_return_method"
                t-on-click.stop="open">Đổi cách trả hàng</button>`;
}
fields.add("refund_change_method", { component: ChangeMethodField, supportedTypes: ["boolean"] });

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
    static components = { RefundAgent };
    get confirmAgain() { return this.props.record.data.review_summary?.confirm; }
    get errors() { return this.props.record.data.review_summary?.errors || 0; }
    get canEditCase() {
        const info = this.props.record.data.case_edit_info;
        return Boolean(info && Object.keys(info).length);
    }
    editCase() {
        this.dialog.add(CaseCorrectionDialog, { record: this.props.record });
    }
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
            ["occurred_at", "actor_id", "actor_role", "event_type", "version", "rule_code",
             "audit_title", "audit_detail", "audit_changes", "audit_stage", "log_category", "reason"],
            { order: "occurred_at, id" });
        if (id !== this.props.record.resId) return;
        this.dialog.add(ReturnHistory, {
            title: "Nhật ký thao tác",
            ticketName: this.props.record.data.name || "",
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
            <div class="d-flex flex-wrap align-items-center gap-2">
                <strong t-esc="label"/>
                <span class="text-muted" t-if="props.record.resId" t-esc="position"/>
                <div class="ms-auto d-flex align-items-center gap-2" t-if="props.record.resId">
                    <button t-if="canEditCase &amp;&amp; selected === phase" type="button" class="btn btn-sm btn-outline-secondary"
                            t-on-click="editCase">Chỉnh sửa thông tin</button>
                    <button type="button" class="btn btn-sm btn-link px-1"
                            t-on-click="() => this.history()">Nhật ký thao tác</button>
                    <RefundAgent record="props.record"/>
                </div>
            </div>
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
                <p t-if="props.stage === 'live' &amp;&amp; d.assessed_policy">
                    <span>Chính sách đã áp dụng</span>
                    <a t-att-href="d.assessed_policy.url" target="_blank" rel="noopener" class="text-decoration-underline">
                        <t t-esc="d.assessed_policy.label"/> <i class="fa fa-external-link" title="Mở chính sách trong tab mới"/>
                    </a>
                </p>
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
