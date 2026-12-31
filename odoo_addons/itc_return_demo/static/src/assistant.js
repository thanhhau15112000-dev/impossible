import { Interaction } from "@web/public/interaction";
import { registry } from "@web/core/registry";
import { rpc } from "@web/core/network/rpc";

const PICK_KEY = "itc_return_demo.pick";
const POS_KEY = "itc_return_demo.bot_pos";
const SIZE_KEY = "itc_return_demo.bot_size";
const DRAG_THRESHOLD = 5;
const EDGE_GAP = 8;
const PANEL_MIN_W = 320;
const PANEL_MIN_H = 384;
const PANEL_MARGIN = 32;

// Nút gợi ý chép câu trả lời máy chủ đã dựng sẵn. Câu gõ tay mới gọi /tro-ly/hoi.
export class ReturnAssistant extends Interaction {
    static selector = ".rf_bot";
    dynamicContent = {
        ".rf_close": { "t-on-click": this.close },
        ".rf_expand": { "t-on-click": this.toggleExpand },
        ".rf_bot_panel": { "t-on-click": this.onClick },
        ".rf_ask": { "t-on-submit.prevent": this.ask },
        ".rf_ask textarea": { "t-on-keydown": this.onEnter },
        _document: { "t-on-keydown": this.onKey, "t-on-click": this.onOpen },
    };

    setup() {
        this.launch = this.el.querySelector(".rf_launch");
        this.panel = this.el.querySelector(".rf_bot_panel");
        this.resizer = this.el.querySelector(".rf_resize_handle");
        this.expandBtn = this.el.querySelector(".rf_expand");
        this.log = this.el.querySelector(".rf_bot_log");
        this.content = this.el.querySelector(".rf_content");
        this.input = this.el.querySelector(".rf_ask textarea");
        this.pick = {};
        this.drag = null;
        this.resizing = null;
        this.skipNextClick = false;
    }

    start() {
        this._onPointerMove = (ev) => {
            this.moveDrag(ev);
            this.moveResize(ev);
        };
        this._onPointerUp = () => {
            this.endDrag();
            this.endResize();
        };
        this._onResize = () => {
            this.clampCurrentPos();
            this.clampPanelSize();
        };
        if (this.launch) {
            this.restorePos();
            this._onPointerDown = (ev) => this.startDrag(ev);
            this.launch.addEventListener("pointerdown", this._onPointerDown);
        }
        if (this.resizer) {
            this.restorePanelSize();
            this._onResizeDown = (ev) => this.startResize(ev);
            this.resizer.addEventListener("pointerdown", this._onResizeDown);
        }
        window.addEventListener("pointermove", this._onPointerMove);
        window.addEventListener("pointerup", this._onPointerUp);
        window.addEventListener("pointercancel", this._onPointerUp);
        window.addEventListener("resize", this._onResize);
        // Trợ lý ở trang khác đã gom đủ thông tin thì điền nốt tại đây.
        const saved = document.querySelector(".rf_portal") && sessionStorage.getItem(PICK_KEY);
        if (saved) {
            sessionStorage.removeItem(PICK_KEY);
            this.applyPick(JSON.parse(saved));
        }
    }

    destroy() {
        if (this.launch && this._onPointerDown) {
            this.launch.removeEventListener("pointerdown", this._onPointerDown);
        }
        if (this.resizer && this._onResizeDown) {
            this.resizer.removeEventListener("pointerdown", this._onResizeDown);
        }
        window.removeEventListener("pointermove", this._onPointerMove);
        window.removeEventListener("pointerup", this._onPointerUp);
        window.removeEventListener("pointercancel", this._onPointerUp);
        window.removeEventListener("resize", this._onResize);
        super.destroy?.();
    }

    applyPanelSize(width, height) {
        if (window.innerWidth < 576) {
            this.panel.style.width = "";
            this.panel.style.height = "";
            return null;
        }
        const maxW = Math.max(PANEL_MIN_W, window.innerWidth - PANEL_MARGIN);
        const maxH = Math.max(PANEL_MIN_H, window.innerHeight - PANEL_MARGIN);
        const w = Math.round(Math.min(Math.max(PANEL_MIN_W, width), maxW));
        const h = Math.round(Math.min(Math.max(PANEL_MIN_H, height), maxH));
        this.panel.style.width = `${w}px`;
        this.panel.style.height = `${h}px`;
        return { width: w, height: h };
    }

    restorePanelSize() {
        try {
            const raw = localStorage.getItem(SIZE_KEY);
            if (!raw) return;
            const size = JSON.parse(raw);
            if (typeof size?.width === "number" && typeof size?.height === "number") {
                this.applyPanelSize(size.width, size.height);
            }
        } catch {
            localStorage.removeItem(SIZE_KEY);
        }
    }

    clampPanelSize() {
        if (window.innerWidth < 576) {
            this.panel.style.width = "";
            this.panel.style.height = "";
            return;
        }
        if (this.panel.style.width || this.panel.style.height) {
            const rect = this.panel.getBoundingClientRect();
            this.applyPanelSize(rect.width, rect.height);
        }
    }

    startResize(ev) {
        if (window.innerWidth < 576 || (ev.button !== 0 && ev.pointerType === "mouse")) return;
        ev.preventDefault();
        const rect = this.panel.getBoundingClientRect();
        this.panel.classList.remove("rf_expanded");
        this.updateExpandIcon(false);
        this.panel.classList.add("rf_resizing");
        this.resizing = {
            id: ev.pointerId,
            startX: ev.clientX,
            startY: ev.clientY,
            origW: rect.width,
            origH: rect.height,
        };
    }

    moveResize(ev) {
        if (!this.resizing || ev.pointerId !== this.resizing.id) return;
        const dx = this.resizing.startX - ev.clientX;
        const dy = this.resizing.startY - ev.clientY;
        const size = this.applyPanelSize(this.resizing.origW + dx, this.resizing.origH + dy);
        this.resizing.lastSize = size;
    }

    endResize() {
        if (!this.resizing) return;
        const lastSize = this.resizing.lastSize;
        this.resizing = null;
        this.panel.classList.remove("rf_resizing");
        if (lastSize) {
            try {
                localStorage.setItem(SIZE_KEY, JSON.stringify(lastSize));
            } catch {
                // ignore storage quota errors
            }
        }
    }

    updateExpandIcon(expanded) {
        if (!this.expandBtn) return;
        const icon = this.expandBtn.querySelector("i");
        if (icon) {
            icon.className = expanded ? "fa fa-compress" : "fa fa-expand";
        }
        this.expandBtn.setAttribute("aria-label", expanded ? "Thu gọn khung chat" : "Mở rộng khung chat");
        this.expandBtn.setAttribute("title", expanded ? "Thu gọn" : "Mở rộng");
    }

    toggleExpand() {
        if (window.innerWidth < 576) return;
        const next = !this.panel.classList.contains("rf_expanded");
        this.panel.style.width = "";
        this.panel.style.height = "";
        this.panel.classList.toggle("rf_expanded", next);
        this.updateExpandIcon(next);
        try {
            localStorage.removeItem(SIZE_KEY);
        } catch {
            // ignore
        }
    }

    applyPos(left, top) {
        const w = this.launch.offsetWidth || 52;
        const h = this.launch.offsetHeight || 52;
        const maxLeft = Math.max(EDGE_GAP, window.innerWidth - w - EDGE_GAP);
        const maxTop = Math.max(EDGE_GAP, window.innerHeight - h - EDGE_GAP);
        const x = Math.min(Math.max(EDGE_GAP, left), maxLeft);
        const y = Math.min(Math.max(EDGE_GAP, top), maxTop);
        this.launch.style.left = `${x}px`;
        this.launch.style.top = `${y}px`;
        this.launch.style.right = "auto";
        this.launch.style.bottom = "auto";
        return { left: x, top: y };
    }

    restorePos() {
        try {
            const raw = localStorage.getItem(POS_KEY);
            if (!raw) return;
            const pos = JSON.parse(raw);
            if (typeof pos?.left === "number" && typeof pos?.top === "number") {
                this.applyPos(pos.left, pos.top);
            }
        } catch {
            localStorage.removeItem(POS_KEY);
        }
    }

    clampCurrentPos() {
        if (!this.launch?.style.left) return;
        const rect = this.launch.getBoundingClientRect();
        this.applyPos(rect.left, rect.top);
    }

    startDrag(ev) {
        if (ev.button !== 0 && ev.pointerType === "mouse") return;
        const rect = this.launch.getBoundingClientRect();
        this.drag = {
            id: ev.pointerId,
            startX: ev.clientX,
            startY: ev.clientY,
            origLeft: rect.left,
            origTop: rect.top,
            moved: false,
        };
    }

    moveDrag(ev) {
        if (!this.drag || ev.pointerId !== this.drag.id) return;
        const dx = ev.clientX - this.drag.startX;
        const dy = ev.clientY - this.drag.startY;
        if (!this.drag.moved && Math.hypot(dx, dy) < DRAG_THRESHOLD) return;
        if (!this.drag.moved) {
            this.drag.moved = true;
            this.launch.classList.add("rf_dragging");
        }
        const pos = this.applyPos(this.drag.origLeft + dx, this.drag.origTop + dy);
        this.drag.lastPos = pos;
    }

    endDrag() {
        if (!this.drag) return;
        const wasMoved = this.drag.moved;
        const lastPos = this.drag.lastPos;
        this.drag = null;
        this.launch.classList.remove("rf_dragging");
        if (wasMoved) {
            this.skipNextClick = true;
            if (lastPos) {
                try {
                    localStorage.setItem(POS_KEY, JSON.stringify(lastPos));
                } catch {
                    // ignore storage quota errors
                }
            }
        }
    }

    async onOpen(ev) {
        const opener = ev.target.closest(".rf_open");
        if (!opener) {
            return;
        }
        if (opener === this.launch && this.skipNextClick) {
            this.skipNextClick = false;
            ev.preventDefault();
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
