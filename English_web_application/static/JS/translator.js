(function () {
    "use strict";

    const form = document.getElementById("translatorForm");
    if (!form) return;

    const sourceLang = document.getElementById("sourceLang");
    const targetLang = document.getElementById("targetLang");
    const swapBtn = document.getElementById("swapLangBtn");
    const sourceText = document.getElementById("sourceText");
    const targetText = document.getElementById("targetText");
    const sourceCharCount = document.getElementById("sourceCharCount");
    const sourceLangBadge = document.getElementById("sourceLangBadge");
    const targetLangBadge = document.getElementById("targetLangBadge");
    const clearSourceBtn = document.getElementById("clearSourceBtn");
    const copyTargetBtn = document.getElementById("copyTargetBtn");
    const favoriteBtn = document.getElementById("favoriteBtn");
    const isFavoritedInput = document.getElementById("isFavorited");
    const syncStatusPill = document.getElementById("syncStatusPill");
    const syncStatusText = document.getElementById("syncStatusText");
    const pendingQueueText = document.getElementById("pendingQueueText");
    const translateStateText = document.getElementById("translateStateText");
    const toastEl = document.getElementById("trToast");

    const csrfInput = form.querySelector("input[name='csrfmiddlewaretoken']");
    const csrfToken = csrfInput ? csrfInput.value : "";

    // Optional JSON endpoints configured on <form>
    const syncUrl = (form.dataset.syncUrl || "").trim();
    const liveUrl = (form.dataset.liveUrl || "").trim();

    const SAVE_DEBOUNCE_MS = 650;
    const TRANSLATE_DEBOUNCE_MS = 450;

    let toastTimer = null;
    let saveTimer = null;
    let liveTimer = null;
    let activeTranslateController = null;
    let lastTranslatedKey = "";

    // Coalescing Map: wordKey -> { word, meaning, from, to, is_favorited }
    const pendingSaves = new Map();
    // Remember last known server state so Save -> Unsave sends 0 requests
    const serverFavoriteState = new Map();
    // Client-side translation cache: "from:to:text" -> translation
    const translationCache = new Map();

    const langNames = { en: "English", fa: "Persian" };

    function showToast(message) {
        if (!toastEl) return;
        toastEl.textContent = message;
        toastEl.classList.add("show");
        clearTimeout(toastTimer);
        toastTimer = setTimeout(() => toastEl.classList.remove("show"), 2200);
    }

    function setStatus(label, mode = "ready") {
        if (!syncStatusPill || !syncStatusText) return;
        syncStatusText.textContent = label;
        syncStatusPill.classList.remove("is-pending", "is-error");
        if (mode === "pending") syncStatusPill.classList.add("is-pending");
        if (mode === "error") syncStatusPill.classList.add("is-error");
    }

    function updateQueueLabel() {
        if (!pendingQueueText) return;
        const count = pendingSaves.size;
        pendingQueueText.textContent = count > 0 ? `${count} pending sync` : "";
    }

    function updateDirection(selectEl, textareaEl, badgeEl) {
        const lang = selectEl.value === "fa" ? "fa" : "en";
        textareaEl.setAttribute("lang", lang);
        textareaEl.setAttribute("dir", lang === "fa" ? "rtl" : "ltr");
        if (badgeEl) badgeEl.textContent = langNames[lang];
    }

    function updateCharCount() {
        if (!sourceCharCount) return;
        sourceCharCount.textContent = String(sourceText.value.length);
    }

    function getCurrentPair() {
        return {
            word: sourceText.value.trim(),
            meaning: targetText.value.trim(),
            from: sourceLang.value,
            to: targetLang.value,
        };
    }

    function makeWordKey(pair) {
        return `${pair.from}:${pair.to}:${pair.word.toLowerCase()}`;
    }

    function applyStarUI(saved) {
        if (!favoriteBtn || !isFavoritedInput) return;
        favoriteBtn.classList.toggle("favorited", saved);
        favoriteBtn.setAttribute("aria-pressed", saved ? "true" : "false");
        isFavoritedInput.value = saved ? "true" : "false";

        const icon = favoriteBtn.querySelector(".star-icon");
        const text = favoriteBtn.querySelector(".star-text");
        if (icon) icon.textContent = saved ? "★" : "☆";
        if (text) text.textContent = saved ? "Saved" : "Save";
    }

    // Record initial server state for the rendered translation (if any)
    const initialPair = getCurrentPair();
    if (initialPair.word && initialPair.meaning) {
        serverFavoriteState.set(
            makeWordKey(initialPair),
            form.dataset.initialFavorited === "true"
        );
    }

    // ------------------------------------------------------------------
    // 1. Debounced & Coalesced Save Queue (+ keepalive exit flush)
    // ------------------------------------------------------------------
    async function flushPendingSaves(useKeepalive = false) {
        clearTimeout(saveTimer);
        saveTimer = null;

        if (pendingSaves.size === 0 || !syncUrl) {
            updateQueueLabel();
            return;
        }

        const batchEntries = Array.from(pendingSaves.entries());
        const payload = {
            items: batchEntries.map(([, item]) => item),
        };

        // Clear optimistically before request; restore on failure
        pendingSaves.clear();
        updateQueueLabel();
        setStatus("Syncing...", "pending");

        try {
            const response = await fetch(syncUrl, {
                method: "POST",
                keepalive: useKeepalive,
                headers: {
                    "Content-Type": "application/json",
                    "X-CSRFToken": csrfToken,
                    "X-Requested-With": "XMLHttpRequest",
                },
                body: JSON.stringify(payload),
            });

            if (!response.ok) throw new Error(`HTTP ${response.status}`);

            batchEntries.forEach(([key, item]) => {
                serverFavoriteState.set(key, item.is_favorited);
            });
            setStatus("Synced");
        } catch (err) {
            console.error("Failed to sync saved words:", err);
            batchEntries.forEach(([key, item]) => {
                if (!pendingSaves.has(key)) pendingSaves.set(key, item);
            });
            updateQueueLabel();
            setStatus("Sync failed", "error");
        }
    }

    if (favoriteBtn && isFavoritedInput) {
        favoriteBtn.addEventListener("click", () => {
            const nextSaved = !favoriteBtn.classList.contains("favorited");
            applyStarUI(nextSaved);

            // Pop animation
            favoriteBtn.classList.remove("is-pop");
            void favoriteBtn.offsetWidth;
            favoriteBtn.classList.add("is-pop");

            const pair = getCurrentPair();
            if (!pair.word || !pair.meaning) {
                showToast(nextSaved ? "Marked to save after translating" : "Save removed");
                return;
            }

            if (!syncUrl) {
                // Standard Django POST mode: hidden input is already updated
                setStatus(nextSaved ? "Will save on submit" : "Ready", nextSaved ? "pending" : "ready");
                return;
            }

            const key = makeWordKey(pair);
            const knownServerState = serverFavoriteState.get(key);

            // Coalesce: if user toggled back to what server already has, cancel update
            if (knownServerState === nextSaved) {
                pendingSaves.delete(key);
            } else {
                pendingSaves.set(key, { ...pair, is_favorited: nextSaved });
            }

            updateQueueLabel();

            clearTimeout(saveTimer);
            if (pendingSaves.size > 0) {
                setStatus("Pending sync", "pending");
                saveTimer = setTimeout(() => flushPendingSaves(false), SAVE_DEBOUNCE_MS);
            } else {
                setStatus("Synced");
            }
        });
    }

    // Backup flush if user closes/switches tab during debounce window
    document.addEventListener("visibilitychange", () => {
        if (document.visibilityState === "hidden" && pendingSaves.size > 0) {
            flushPendingSaves(true);
        }
    });
    window.addEventListener("pagehide", () => {
        if (pendingSaves.size > 0) {
            flushPendingSaves(true);
        }
    });

    // ------------------------------------------------------------------
    // 2. Live Translation (Debounce + AbortController + Client Cache)
    //    Activates automatically once data-live-url is set on <form>
    // ------------------------------------------------------------------
    async function runLiveTranslate() {
        if (!liveUrl) return;

        const text = sourceText.value.trim();
        const from = sourceLang.value;
        const to = targetLang.value;
        const cacheKey = `${from}:${to}:${text.toLowerCase()}`;

        if (!text) {
            targetText.value = "";
            translateStateText.textContent = "";
            lastTranslatedKey = "";
            return;
        }

        if (cacheKey === lastTranslatedKey) return;

        // Serve from client cache instantly if available
        if (translationCache.has(cacheKey)) {
            targetText.value = translationCache.get(cacheKey);
            lastTranslatedKey = cacheKey;
            translateStateText.textContent = "Cached";
            return;
        }

        // Cancel any previous in-flight request to avoid race conditions
        if (activeTranslateController) {
            activeTranslateController.abort();
        }
        activeTranslateController = new AbortController();

        targetText.classList.add("is-loading");
        translateStateText.textContent = "Translating...";

        try {
            const response = await fetch(liveUrl, {
                method: "POST",
                signal: activeTranslateController.signal,
                headers: {
                    "Content-Type": "application/json",
                    "X-CSRFToken": csrfToken,
                    "X-Requested-With": "XMLHttpRequest",
                },
                body: JSON.stringify({ text, from, to }),
            });

            if (!response.ok) throw new Error(`HTTP ${response.status}`);
            const data = await response.json();
            const translated = data.translate || "";

            translationCache.set(cacheKey, translated);
            targetText.value = translated;
            lastTranslatedKey = cacheKey;
            translateStateText.textContent = "";
        } catch (err) {
            if (err.name === "AbortError") return; // Expected when user keeps typing
            console.error("Live translate error:", err);
            translateStateText.textContent = "Press Translate to retry";
        } finally {
            targetText.classList.remove("is-loading");
        }
    }

    function scheduleLiveTranslate() {
        if (!liveUrl) return;
        clearTimeout(liveTimer);
        liveTimer = setTimeout(runLiveTranslate, TRANSLATE_DEBOUNCE_MS);
    }

    // ------------------------------------------------------------------
    // 3. Language Controls, Swap, Clear, Copy, Keyboard Shortcut
    // ------------------------------------------------------------------
    sourceLang.addEventListener("change", () => {
        if (sourceLang.value === targetLang.value) {
            targetLang.value = sourceLang.value === "en" ? "fa" : "en";
            updateDirection(targetLang, targetText, targetLangBadge);
        }
        updateDirection(sourceLang, sourceText, sourceLangBadge);
        scheduleLiveTranslate();
    });

    targetLang.addEventListener("change", () => {
        if (targetLang.value === sourceLang.value) {
            sourceLang.value = targetLang.value === "en" ? "fa" : "en";
            updateDirection(sourceLang, sourceText, sourceLangBadge);
        }
        updateDirection(targetLang, targetText, targetLangBadge);
        scheduleLiveTranslate();
    });

    if (swapBtn) {
        swapBtn.addEventListener("click", () => {
            swapBtn.classList.toggle("is-rotated");

            const prevFrom = sourceLang.value;
            sourceLang.value = targetLang.value;
            targetLang.value = prevFrom;

            const prevSourceText = sourceText.value;
            sourceText.value = targetText.value;
            targetText.value = prevSourceText;

            updateDirection(sourceLang, sourceText, sourceLangBadge);
            updateDirection(targetLang, targetText, targetLangBadge);
            updateCharCount();
            scheduleLiveTranslate();
        });
    }

    sourceText.addEventListener("input", () => {
        updateCharCount();
        scheduleLiveTranslate();
    });

    // Ctrl + Enter (or Cmd + Enter) submits form
    sourceText.addEventListener("keydown", (e) => {
        if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
            e.preventDefault();
            form.submit();
        }
    });

    if (clearSourceBtn) {
        clearSourceBtn.addEventListener("click", () => {
            sourceText.value = "";
            targetText.value = "";
            translateStateText.textContent = "";
            lastTranslatedKey = "";
            applyStarUI(false);
            updateCharCount();
            sourceText.focus();
        });
    }

    if (copyTargetBtn) {
        copyTargetBtn.addEventListener("click", async () => {
            const text = targetText.value.trim();
            if (!text) {
                showToast("Nothing to copy yet");
                return;
            }
            try {
                await navigator.clipboard.writeText(text);
                showToast("Translation copied!");
            } catch {
                showToast("Could not copy text");
            }
        });
    }

    // Initialize UI
    updateDirection(sourceLang, sourceText, sourceLangBadge);
    updateDirection(targetLang, targetText, targetLangBadge);
    updateCharCount();
})();