/** @odoo-module **/

const POLL_INTERVAL_MS = 5000;
const MAX_POLL_ATTEMPTS = 120;

function initSepayCard(card) {
    const statusUrl = card.dataset.statusUrl;
    if (!statusUrl) {
        return;
    }

    const qrWrap = card.querySelector(".gs-sepay-qr-wrap");
    const bodyEl = card.querySelector(".gs-sepay-body");
    const paidEl = card.querySelector("[data-sepay-paid]");
    const badgeEl = card.querySelector("[data-sepay-badge]");
    const statusEl = card.querySelector("[data-sepay-status]");
    const checkBtn = card.querySelector("[data-sepay-check]");

    let attempts = 0;
    let timerId = null;
    let stopped = false;

    function stopPolling() {
        stopped = true;
        if (timerId !== null) {
            window.clearInterval(timerId);
            timerId = null;
        }
    }

    function markPaid() {
        stopPolling();
        if (qrWrap) {
            qrWrap.classList.add("d-none");
        }
        if (bodyEl) {
            bodyEl.classList.add("d-none");
        }
        if (paidEl) {
            paidEl.classList.remove("d-none");
        }
        if (badgeEl) {
            badgeEl.textContent = "Đã thanh toán";
            badgeEl.classList.add("is-paid");
        }
    }

    async function checkStatus(manual = false) {
        if (stopped) {
            return;
        }
        attempts += 1;
        if (manual && statusEl) {
            statusEl.textContent = "Đang kiểm tra giao dịch...";
        }
        try {
            const resp = await fetch(statusUrl, {
                method: "GET",
                credentials: "same-origin",
                headers: { Accept: "application/json" },
                cache: "no-store",
            });
            if (!resp.ok) {
                if (manual && statusEl) {
                    statusEl.textContent = "Không kiểm tra được trạng thái lúc này.";
                }
                return;
            }
            const data = await resp.json();
            if (data && data.paid) {
                markPaid();
                return;
            }
            if (manual && statusEl) {
                statusEl.textContent = "Chưa ghi nhận chuyển khoản. Hệ thống vẫn đang tự kiểm tra.";
            }
        } catch (_err) {
            if (manual && statusEl) {
                statusEl.textContent = "Lỗi kết nối khi kiểm tra trạng thái.";
            }
        }

        if (attempts >= MAX_POLL_ATTEMPTS) {
            stopPolling();
            if (statusEl) {
                statusEl.textContent = "Đã tạm dừng tự kiểm tra. Bấm nút để kiểm tra lại.";
            }
        }
    }

    card.querySelectorAll(".gs-sepay-copy-btn").forEach((btn) => {
        btn.addEventListener("click", async () => {
            const value = btn.dataset.copy || "";
            if (!value) {
                return;
            }
            try {
                await navigator.clipboard.writeText(value);
                const prev = btn.textContent;
                btn.textContent = "Đã sao chép";
                window.setTimeout(() => {
                    btn.textContent = prev;
                }, 1500);
            } catch (_err) {
                btn.textContent = "Không chép được";
            }
        });
    });

    if (checkBtn) {
        checkBtn.addEventListener("click", () => {
            checkStatus(true);
        });
    }

    timerId = window.setInterval(() => {
        checkStatus(false);
    }, POLL_INTERVAL_MS);
}

function bootSepayPortal() {
    document.querySelectorAll(".gs-sepay-card").forEach(initSepayCard);
}

if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", bootSepayPortal);
} else {
    bootSepayPortal();
}
