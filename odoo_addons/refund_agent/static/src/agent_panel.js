import { Component, onWillStart, reactive, useEffect, useRef, useState, xml } from "@odoo/owl";
import { user } from "@web/core/user";

// Khớp ROLES trong models/agent_tools.py.
const ROLES = ["intake", "inspection", "manager", "payout", "admin", "report"];

const SUGGESTIONS = [
    "Ticket này còn thiếu gì?",
    "Vì sao số tiền hoàn là như vậy?",
    "Điều khoản nào đang áp dụng?",
];

const PROBLEMS = {
    not_configured: "Trợ lý chưa được bật cho công ty này. Người quản trị hoàn tiền cần cấu hình.",
    auth: "Nhà cung cấp AI từ chối API key. Người quản trị hoàn tiền cần kiểm tra lại cấu hình.",
    rate_limit: "Nhà cung cấp AI đang giới hạn lượt gọi. Đợi một lát rồi hỏi lại.",
    timeout: "Trợ lý không trả lời kịp trong 30 giây.",
    network: "Không kết nối được tới nhà cung cấp AI.",
    provider: "Nhà cung cấp AI báo lỗi.",
    refusal: "Mô hình từ chối trả lời câu hỏi này.",
    bad_response: "Trợ lý trả về nội dung không đọc được.",
    too_many_steps: "Trợ lý tra cứu quá nhiều bước mà chưa có câu trả lời.",
    unverified_amount: "Câu trả lời có số tiền không khớp dữ liệu Odoo nên đã bị bỏ. Đối chiếu số liệu bên dưới.",
    unverified_figure: "Câu trả lời có tỷ lệ hoặc số ngày không khớp dữ liệu Odoo nên đã bị bỏ. Đối chiếu dữ liệu bên dưới.",
    injection_blocked: "Câu hỏi có dấu hiệu vượt quyền hoặc chèn lệnh nên trợ lý không xử lý.",
    rpc: "Chưa gửi được câu hỏi.",
};

// Giữ trạng thái khung và các lượt hỏi theo Ticket cho tới khi tải lại trang.
const store = reactive({ open: false, turns: {} });

export class RefundAgent extends Component {
    static props = { record: Object };
    static template = xml`
        <button t-if="allowed" type="button" class="btn btn-sm btn-outline-secondary" t-ref="toggle"
                t-att-class="{ active: store.open }" t-att-aria-expanded="store.open ? 'true' : 'false'"
                t-on-click="toggle">Trợ lý</button>
        <t t-portal="'body'">
            <aside t-if="allowed and store.open" class="o_refund_agent" aria-label="Trợ lý hoàn tiền" t-on-keydown="onPanelKeydown">
                <header class="ra_head">
                    <div>
                        <strong>Trợ lý</strong>
                        <span class="text-muted ms-2" t-esc="props.record.data.name"/>
                    </div>
                    <button type="button" class="btn btn-link ra_close" aria-label="Đóng trợ lý" t-on-click="toggle">
                        <i class="fa fa-times" aria-hidden="true"/>
                    </button>
                </header>
                <div class="ra_thread" t-ref="thread" aria-live="polite">
                    <p t-if="!turns.length" class="text-muted">
                        Hỏi về hồ sơ đang mở. Trợ lý chỉ đọc dữ liệu, không sửa hay duyệt.
                    </p>
                    <div t-foreach="turns" t-as="turn" t-key="turn_index" class="ra_turn">
                        <div class="ra_question" t-esc="turn.question"/>
                        <div t-if="!turn.status" class="text-muted">Đang tra cứu dữ liệu…</div>
                        <t t-else="">
                            <div t-if="isStale(turn)" class="alert alert-warning" role="status">
                                Ticket đã thay đổi sau câu trả lời này. Hỏi lại để đọc dữ liệu mới.
                            </div>
                            <div t-if="turn.status === 'ok' and turn.injection_flags and turn.injection_flags.length"
                                 class="alert alert-warning" role="status">
                                Dữ liệu Ticket có mẫu lệnh đáng ngờ. Trợ lý chỉ xem đây là dữ liệu tham khảo.
                            </div>
                            <div t-if="turn.status === 'ok'" class="ra_answer" t-att-class="{ 'text-muted': isStale(turn) }" t-esc="turn.answer"/>
                            <div t-else="" class="alert alert-warning" role="alert">
                                <div t-esc="problem(turn)"/>
                                <button t-if="canConfigure and ['not_configured', 'auth'].includes(turn.status)"
                                        type="button" class="btn btn-link p-0 mt-2" t-on-click="openSettings">Mở cấu hình trợ lý</button>
                            </div>
                            <div t-if="turn.sources.length" class="ra_sources">
                                <div class="text-muted">Dữ liệu đã đọc từ Odoo</div>
                                <details t-foreach="turn.sources" t-as="source" t-key="source_index">
                                    <summary>
                                        <t t-esc="source.label"/>
                                        <span t-if="source.failed" class="text-danger"> (không đọc được)</span>
                                    </summary>
                                    <pre t-esc="source.text"/>
                                </details>
                            </div>
                        </t>
                    </div>
                </div>
                <footer class="ra_foot">
                    <div class="ra_suggestions">
                        <t t-foreach="suggestions" t-as="item" t-key="item">
                            <button type="button" class="btn btn-light btn-sm" t-att-disabled="busy"
                                    t-on-click="() => this.ask(item)" t-esc="item"/>
                        </t>
                    </div>
                    <div class="ra_composer">
                        <textarea class="form-control" rows="2" maxlength="1000" t-ref="input" aria-label="Câu hỏi về Ticket"
                                  t-model="local.question" t-on-keydown="onKeydown" placeholder="Nhập câu hỏi, Enter để gửi"/>
                        <button type="button" class="btn btn-primary" t-on-click="() => this.ask()"
                                t-att-disabled="busy or !local.question.trim()">Hỏi</button>
                    </div>
                    <small class="text-muted">Mỗi câu được trả lời riêng, chưa nhớ câu trước.</small>
                </footer>
            </aside>
        </t>`;

    setup() {
        // Gọi thẳng dịch vụ để câu trả lời vẫn về đúng Ticket khi người dùng đã chuyển màn hình.
        this.orm = this.env.services.orm;
        this.suggestions = SUGGESTIONS;
        this.store = useState(store);
        this.local = useState({ question: "" });
        this.toggleRef = useRef("toggle");
        this.inputRef = useRef("input");
        this.threadRef = useRef("thread");
        this.wantFocus = false;
        this.canConfigure = false;
        this.allowed = false;
        onWillStart(async () => {
            const roles = await Promise.all(ROLES.map((role) => user.hasGroup(`refund_agent.group_refund_${role}`)));
            this.allowed = roles.some(Boolean);
            this.canConfigure = await user.hasGroup("refund_agent.group_refund_admin");
        });
        // Trên màn hình rộng, biểu mẫu thu lại để khung không che hồ sơ.
        useEffect(
            (open) => {
                document.body.classList.toggle("o_refund_agent_open", open && this.allowed);
                return () => document.body.classList.remove("o_refund_agent_open");
            },
            () => [this.store.open]
        );
        useEffect(
            (input) => {
                if (input && this.wantFocus) {
                    this.wantFocus = false;
                    input.focus();
                }
            },
            () => [this.inputRef.el]
        );
        // Đưa câu hỏi mới nhất lên đầu để đọc câu trả lời từ dòng đầu tiên.
        useEffect(
            () => {
                const last = this.threadRef.el?.querySelector(".ra_turn:last-child");
                if (last) {
                    this.threadRef.el.scrollTop = last.offsetTop - this.threadRef.el.offsetTop - 12;
                }
            },
            () => [this.props.record.resId, this.turns.length, this.turns.at(-1)?.status, this.threadRef.el]
        );
    }

    get turns() {
        return this.store.turns[this.props.record.resId] || [];
    }

    get busy() {
        return this.turns.some((turn) => !turn.status);
    }

    problem(turn) {
        return PROBLEMS[turn.status] || "Trợ lý gặp lỗi.";
    }

    isStale(turn) {
        const current = this.props.record.data.version;
        return turn.stale || (turn.version !== undefined && current !== undefined && turn.version < current);
    }

    toggle() {
        this.store.open = !this.store.open;
        this.wantFocus = this.store.open;
        if (!this.store.open) {
            this.toggleRef.el?.focus();
        }
    }

    openSettings() {
        this.env.services.action.doAction("refund_agent.action_ai_settings");
    }

    onPanelKeydown(event) {
        if (event.key === "Escape") {
            event.stopPropagation();
            this.toggle();
        }
    }

    onKeydown(event) {
        if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
            event.preventDefault();
            this.ask();
        }
    }

    async ask(suggestion) {
        const question = (suggestion || this.local.question).trim();
        const record = this.props.record;
        const id = record.resId;
        if (!question || !id || this.busy) {
            return;
        }
        if ((await record.isDirty()) && !(await record.save())) {
            return;
        }
        this.store.turns[id] ||= [];
        this.store.turns[id].push({ question, status: "", sources: [] });
        const turn = this.store.turns[id].at(-1);
        // Bấm câu gợi ý thì giữ nguyên câu người dùng đang gõ dở.
        if (!suggestion) {
            this.local.question = "";
            if (this.inputRef.el) {
                this.inputRef.el.value = "";
            }
        }
        try {
            const reply = await this.orm.call("refund.case", "ask_agent", [[id], question]);
            const [current] = await this.orm.read("refund.case", [id], ["version"]);
            Object.assign(turn, reply, { stale: current.version !== reply.version });
        } catch (error) {
            turn.status = "rpc";
            this.local.question ||= question;
            throw error;
        }
    }
}
