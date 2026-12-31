import { Interaction } from "@web/public/interaction";
import { registry } from "@web/core/registry";
import { rpc } from "@web/core/network/rpc";

const PICK_KEY = "itc_return_demo.pick";

// Nút gợi ý chép câu trả lời máy chủ đã dựng sẵn. Câu gõ tay mới gọi /tro-ly/hoi.
export class ReturnAssistant extends Interaction {
    static selector = ".rf_bot";
    dynamicContent = {
        ".rf_close": { "t-on-click": this.close },
        ".rf_bot_panel": { "t-on-click": this.onClick },
        ".rf_ask": { "t-on-submit.prevent": this.ask },
        ".rf_ask textarea": { "t-on-keydown": this.onEnter },
        _document: { "t-on-keydown": this.onKey, "t-on-click": this.onOpen },
    };

    setup() {
        this.panel = this.el.querySelector(".rf_bot_panel");
        this.log = this.el.querySelector(".rf_bot_log");
        this.content = this.el.querySelector(".rf_content");
        this.input = this.el.querySelector(".rf_ask textarea");
        this.pick = {};
    }

    start() {
        // Trợ lý ở trang khác đã gom đủ thông tin thì điền nốt tại đây.
        const saved = document.querySelector(".rf_portal") && sessionStorage.getItem(PICK_KEY);
        if (saved) {
            sessionStorage.removeItem(PICK_KEY);
            this.applyPick(JSON.parse(saved));
        }
    }

    async onOpen(ev) {
        const opener = ev.target.closest(".rf_open");
        if (!opener) {
            return;
        }
        this.opener = opener;
        this.panel.hidden = false;
        this.el.classList.add("rf_is_open");
        this.input.focus();
        if (!this.content.childElementCount) {
            await this.load();
        }
    }

    async load() {
        try {
            const response = await this.waitFor(fetch("/tro-ly/khung", { credentials: "same-origin" }));
            if (!response.ok) {
                throw new Error(`HTTP ${response.status}`);
            }
            this.content.innerHTML = await this.waitFor(response.text());
            this.answer("hello");
        } catch (error) {
            console.error("[trợ lý] không tải được nội dung:", error);
            this.reply("Không tải được trợ lý. Đóng rồi mở lại để thử.");
        }
    }

    close() {
        this.panel.hidden = true;
        this.el.classList.remove("rf_is_open");
        this.opener?.focus();
    }

    onKey(ev) {
        if (ev.key === "Escape" && !this.panel.hidden) {
            this.close();
        }
    }

    onEnter(ev) {
        // isComposing: đang gõ dở bằng bộ gõ thì Enter chưa phải là gửi.
        if (ev.key === "Enter" && !ev.shiftKey && !ev.isComposing) {
            ev.preventDefault();
            this.ask();
        }
    }

    async ask() {
        const question = this.input.value.trim();
        if (!question || this.busy) {
            return;
        }
        this.busy = true;
        this.say(question);
        this.input.value = "";
        const pending = this.reply("Đang trả lời…");
        let result;
        try {
            result = await this.waitFor(rpc("/tro-ly/hoi", { question }));
        } catch (error) {
            console.error("[trợ lý] lỗi gọi máy chủ:", error.data?.message || error.message || error);
            result = { status: "error" };
        }
        this.busy = false;
        pending.replaceChildren();
        if (result.debug) {
            console.error("[trợ lý]", result.debug);
        }
        if (result.status === "login") {
            this.paragraph(pending, "Bạn đăng nhập tài khoản khách hàng để hỏi tự do. Các nút gợi ý vẫn dùng được.");
        } else if (result.status === "invalid" || result.status === "error") {
            this.paragraph(pending, "Chưa gửi được câu hỏi. Bạn thử lại sau.");
        } else {
            // textContent: chữ của mô hình không bao giờ được hiểu là HTML.
            this.paragraph(pending, result.answer);
            for (const snippet of result.snippets || []) {
                this.paragraph(pending, `${snippet.title}: ${snippet.text}`).className = "rf_snippet";
            }
        }
        if (result.status === "error" || result.status === "invalid") {
            this.input.value = question;
        }
        this.scrollToLast(pending);
    }

    onClick(ev) {
        const button = ev.target.closest("button[data-show]");
        if (button) {
            const { show, line, order, max, reason } = button.dataset;
            if (line) {
                this.pick = { line, order, max, product: button.textContent.trim() };
            }
            if (reason) {
                this.pick.reason = reason;
            }
            this.say(button.textContent.trim());
            this.answer(show);
            return;
        }
        const submit = ev.target.closest(".rf_fill button[type=submit]");
        if (submit) {
            ev.preventDefault();
            const data = new FormData(submit.form);
            if (submit.form.reportValidity()) {
                submit.disabled = true;
                this.fill({ ...this.pick, qty: data.get("qty"), note: data.get("note") });
            }
        }
    }

    say(text) {
        const bubble = document.createElement("p");
        bubble.className = "rf_me";
        bubble.textContent = text;
        this.insert(bubble, this.log);
        this.scrollToLast(bubble);
    }

    paragraph(parent, text) {
        const node = document.createElement("p");
        node.textContent = text;
        parent.append(node);
        return node;
    }

    reply(text) {
        const node = document.createElement("div");
        node.className = "rf_reply";
        if (text) {
            this.paragraph(node, text);
        }
        this.insert(node, this.log);
        return node;
    }

    // Cuộn tới đầu câu vừa hỏi để câu trả lời dài được đọc từ trên xuống.
    scrollToLast(node) {
        const asked = node.previousElementSibling || node;
        this.log.scrollTop = asked.offsetTop - this.log.offsetTop;
    }

    answer(name) {
        const source = this.content.querySelector(`template[data-answer="${name}"]`);
        if (!source) {
            return;
        }
        const reply = this.reply();
        reply.append(source.content.cloneNode(true));
        const qty = reply.querySelector("input[name=qty]");
        if (qty) {
            qty.max = this.pick.max;
            reply.querySelector(".rf_fill_qty").hidden = Number(this.pick.max) === 1;
        }
        this.scrollToLast(reply);
    }

    fill(pick) {
        if (!document.querySelector(`details.rf_order[data-order="${pick.order}"]`)) {
            sessionStorage.setItem(PICK_KEY, JSON.stringify(pick));
            window.location.assign(`/my/returns?order=${encodeURIComponent(pick.order)}`);
            return;
        }
        this.say(`Điền đơn cho ${pick.product}`);
        this.applyPick(pick);
    }

    applyPick({ order, line, reason, qty, note }) {
        const card = document.querySelector(`details.rf_order[data-order="${order}"]`);
        const select = card?.querySelector(`[name="reason_${line}"]`);
        if (!select) {
            return;
        }
        select.value = reason;
        card.querySelector(`[name="qty_${line}"]`).value = qty;
        card.querySelector(`[name="note_${line}"]`).value = note;
        card.open = true;
        // Khung che mất đơn, nên đóng lại và nhắc ngay cạnh nút gửi.
        const after = card.querySelector(".rf_after");
        after.querySelector(".rf_filled")?.remove();
        const hint = document.createElement("p");
        hint.className = "rf_filled";
        hint.setAttribute("role", "status");
        hint.textContent = "Trợ lý đã điền đơn. Kiểm tra lại, thêm ảnh nếu có rồi bấm Gửi yêu cầu.";
        after.prepend(hint);
        this.panel.hidden = true;
        this.el.classList.remove("rf_is_open");
        card.scrollIntoView({ block: "start" });
        card.querySelector("form button").focus({ preventScroll: true });
    }
}

registry.category("public.interactions").add("itc_return_demo.assistant", ReturnAssistant);
