(function () {
    "use strict";

    const app = document.getElementById("fc-app");
    if (!app) return;

    const stage = document.getElementById("fc-stage");
    const controls = document.getElementById("fc-controls");
    const summary = document.getElementById("fc-summary");
    const slides = Array.from(app.querySelectorAll(".fc-slide"));
    const total = slides.length;
    const submitUrl = app.dataset.submitUrl || window.location.pathname;

    const btnKnow = document.getElementById("fc-btn-know");
    const btnDont = document.getElementById("fc-btn-dont");
    const btnUndo = document.getElementById("fc-btn-undo");
    const btnRetrySave = document.getElementById("fc-btn-retry-save");

    const knownCountEl = document.getElementById("fc-known-count");
    const unknownCountEl = document.getElementById("fc-unknown-count");
    const progressTextEl = document.getElementById("fc-progress-text");
    const progressBarEl = document.getElementById("fc-progress-bar");

    const sumKnownEl = document.getElementById("fc-sum-known");
    const sumUnknownEl = document.getElementById("fc-sum-unknown");
    const sumAccuracyEl = document.getElementById("fc-sum-accuracy");
    const saveStatusEl = document.getElementById("fc-save-status");
    const toastEl = document.getElementById("fc-toast");

    const csrfInput = document.querySelector("#fc-csrf-form input[name='csrfmiddlewaretoken']");
    const csrfToken = csrfInput ? csrfInput.value : "";

    // State
    let currentIndex = 0;
    let isTransitioning = false;
    let isFinished = false;
    let isSaving = false;
    let hasSaved = false;
    let toastTimer = null;

    // Map<cardId, { card_id: string, known: boolean, status: "known" | "unknown" }>
    const results = new Map();

    function showToast(message) {
        if (!toastEl) return;
        toastEl.textContent = message;
        toastEl.classList.add("show");
        clearTimeout(toastTimer);
        toastTimer = setTimeout(() => {
            toastEl.classList.remove("show");
        }, 2600);
    }

    function getCounts() {
        let known = 0;
        let unknown = 0;
        results.forEach((entry) => {
            if (entry.known) known += 1;
            else unknown += 1;
        });
        return { known, unknown, answered: known + unknown };
    }

    function updateUI() {
        const { known, unknown, answered } = getCounts();
        const pct = total > 0 ? Math.round((answered / total) * 100) : 0;

        if (knownCountEl) knownCountEl.textContent = String(known);
        if (unknownCountEl) unknownCountEl.textContent = String(unknown);
        if (progressTextEl) progressTextEl.textContent = `${answered} / ${total} Reviewed`;
        if (progressBarEl) progressBarEl.style.width = `${pct}%`;
        if (btnUndo) btnUndo.disabled = currentIndex === 0 || isFinished;
    }

    function getCurrentSlide() {
        return slides[currentIndex] || null;
    }

    function toggleFlip(slide) {
        if (!slide) return;
        const card = slide.querySelector(".flashcard");
        if (card) card.classList.toggle("is-flipped");
    }

    function resetFlip(slide) {
        if (!slide) return;
        const card = slide.querySelector(".flashcard");
        if (card) card.classList.remove("is-flipped");
    }

    // Bind click & keyboard flip for every card in the deck
    slides.forEach((slide) => {
        const card = slide.querySelector(".flashcard");
        if (!card) return;

        card.addEventListener("click", () => {
            if (isTransitioning || isFinished) return;
            toggleFlip(slide);
        });

        card.addEventListener("keydown", (e) => {
            if (e.key === "Enter") {
                e.preventDefault();
                if (!isTransitioning && !isFinished) toggleFlip(slide);
            }
        });
    });

    function answerCurrentCard(known) {
        if (isTransitioning || isFinished) return;
        const slide = getCurrentSlide();
        if (!slide) return;

        const cardId = slide.dataset.cardId;
        results.set(cardId, {
            card_id: cardId,
            known: Boolean(known),
            status: known ? "known" : "unknown",
        });

        isTransitioning = true;
        slide.classList.add(known ? "is-exit-know" : "is-exit-dont");
        updateUI();

        setTimeout(() => {
            slide.classList.remove("is-active", "is-exit-know", "is-exit-dont");
            resetFlip(slide);

            currentIndex += 1;

            if (currentIndex < total) {
                const nextSlide = slides[currentIndex];
                nextSlide.classList.add("is-active");
                updateUI();
            } else {
                finishSession();
            }

            isTransitioning = false;
        }, 260);
    }

    function undoLast() {
        if (isTransitioning || isFinished || currentIndex === 0) return;

        const currSlide = getCurrentSlide();
        if (currSlide) {
            currSlide.classList.remove("is-active");
            resetFlip(currSlide);
        }

        currentIndex -= 1;
        const prevSlide = slides[currentIndex];
        results.delete(prevSlide.dataset.cardId);
        prevSlide.classList.add("is-active");
        updateUI();
        showToast("Moved back one card.");
    }

    function buildPayload() {
        const { known, unknown } = getCounts();
        return {
            results: Array.from(results.values()),
            summary: {
                total,
                known_count: known,
                unknown_count: unknown,
            },
        };
    }

    async function sendResultsToDjango() {
        if (isSaving || hasSaved) return;
        isSaving = true;

        if (btnRetrySave) btnRetrySave.classList.add("fc-hidden");
        if (saveStatusEl) {
            saveStatusEl.textContent = "Saving your progress...";
            saveStatusEl.classList.remove("is-saved", "is-error");
        }

        try {
            const response = await fetch(submitUrl, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "X-CSRFToken": csrfToken,
                    "X-Requested-With": "XMLHttpRequest",
                },
                body: JSON.stringify(buildPayload()),
            });

            if (!response.ok) {
                throw new Error(`HTTP ${response.status}`);
            }

            hasSaved = true;
            if (saveStatusEl) {
                saveStatusEl.textContent = "All progress saved successfully!";
                saveStatusEl.classList.add("is-saved");
            }
            showToast("Flashcard results saved.");
        } catch (err) {
            console.error("Failed to save flashcard results:", err);
            if (saveStatusEl) {
                saveStatusEl.textContent = "Could not save progress. Please try again.";
                saveStatusEl.classList.add("is-error");
            }
            if (btnRetrySave) btnRetrySave.classList.remove("fc-hidden");
            showToast("Error saving results. Click Retry Save.");
        } finally {
            isSaving = false;
        }
    }

    function finishSession() {
        isFinished = true;
        const { known, unknown } = getCounts();
        const accuracy = total > 0 ? Math.round((known / total) * 100) : 0;

        if (stage) stage.classList.add("fc-hidden");
        if (controls) controls.classList.add("fc-hidden");
        if (summary) summary.classList.remove("fc-hidden");

        if (sumKnownEl) sumKnownEl.textContent = String(known);
        if (sumUnknownEl) sumUnknownEl.textContent = String(unknown);
        if (sumAccuracyEl) sumAccuracyEl.textContent = `${accuracy}%`;

        updateUI();
        sendResultsToDjango();
    }

    // Button listeners
    if (btnKnow) btnKnow.addEventListener("click", () => answerCurrentCard(true));
    if (btnDont) btnDont.addEventListener("click", () => answerCurrentCard(false));
    if (btnUndo) btnUndo.addEventListener("click", undoLast);
    if (btnRetrySave) btnRetrySave.addEventListener("click", sendResultsToDjango);

    // Keyboard shortcuts: Space = Flip, Left = Don't Know, Right = Know
    document.addEventListener("keydown", (e) => {
        if (isFinished || isTransitioning) return;

        const tag = e.target.tagName;
        if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;

        if (e.code === "Space") {
            e.preventDefault();
            toggleFlip(getCurrentSlide());
        } else if (e.key === "ArrowLeft") {
            e.preventDefault();
            answerCurrentCard(false);
        } else if (e.key === "ArrowRight") {
            e.preventDefault();
            answerCurrentCard(true);
        }
    });

    updateUI();
})();