(function () {
    "use strict";

    const MIN_DAYS = 1;
    const MAX_DAYS = 365;
    const PREVIEW_MAX_COUNT = 8;

    const baseInput = document.getElementById("id_base");
    const prizeInput = document.getElementById("id_prize");
    const penaltyInput = document.getElementById("id_penalty");
    const maxReviewInput = document.getElementById("id_max_review");
    const resetBtn = document.getElementById("resetFormulaBtn");
    const tbody = document.getElementById("previewTableBody");
    const usernameInput = document.getElementById("id_username");
    const usernamePreview = document.getElementById("usernamePreview");

    function calcDays(base, exponent) {
        if (!Number.isFinite(base) || !Number.isFinite(exponent) || base <= 0) {
            return { days: MAX_DAYS, clamped: true };
        }
        const raw = Math.pow(base, exponent);
        if (!Number.isFinite(raw)) {
            return { days: MAX_DAYS, clamped: true };
        }
        if (raw >= MAX_DAYS) {
            return { days: MAX_DAYS, clamped: true };
        }
        if (raw <= MIN_DAYS) {
            return { days: MIN_DAYS, clamped: raw < MIN_DAYS };
        }
        return { days: Math.floor(raw + 0.5), clamped: false };
    }

    function renderPreview() {
        if (!tbody || !baseInput || !prizeInput || !penaltyInput) return;

        const base = parseFloat(baseInput.value);
        const prize = parseFloat(prizeInput.value);
        const penalty = parseFloat(penaltyInput.value);

        const frag = document.createDocumentFragment();
        for (let count = 0; count < PREVIEW_MAX_COUNT; count++) {
            const know = calcDays(base, count + prize);
            const dont = calcDays(base, Math.max(0, count - penalty));

            const tr = document.createElement("tr");

            const tdCount = document.createElement("td");
            tdCount.textContent = String(count);

            const tdKnow = document.createElement("td");
            const knowPill = document.createElement("span");
            knowPill.className = "set-day-pill is-know";
            knowPill.textContent = `${know.days}d${know.clamped ? "*" : ""}`;
            tdKnow.appendChild(knowPill);

            const tdDont = document.createElement("td");
            const dontPill = document.createElement("span");
            dontPill.className = "set-day-pill is-dont";
            dontPill.textContent = `${dont.days}d${dont.clamped ? "*" : ""}`;
            tdDont.appendChild(dontPill);

            tr.append(tdCount, tdKnow, tdDont);
            frag.appendChild(tr);
        }

        tbody.replaceChildren(frag);
    }

    [baseInput, prizeInput, penaltyInput].forEach((input) => {
        input?.addEventListener("input", renderPreview);
    });

    if (resetBtn) {
        resetBtn.addEventListener("click", () => {
            if (baseInput) baseInput.value = "2.0";
            if (prizeInput) prizeInput.value = "1.0";
            if (penaltyInput) penaltyInput.value = "1.0";
            if (maxReviewInput) maxReviewInput.value = "20";
            renderPreview();
        });
    }

    if (usernameInput) {
        const syncHandle = () => {
            const cleaned = usernameInput.value.toLowerCase().replace(/\s+/g, "");
            if (usernameInput.value !== cleaned) {
                const pos = usernameInput.selectionStart;
                usernameInput.value = cleaned;
                if (pos !== null) usernameInput.setSelectionRange(pos, pos);
            }
            if (usernamePreview) {
                usernamePreview.textContent = cleaned ? `@${cleaned}` : "";
            }
        };
        syncHandle();
        usernameInput.addEventListener("input", syncHandle);
    }

    renderPreview();
})();