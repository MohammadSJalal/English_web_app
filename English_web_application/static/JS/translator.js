(function () {
    "use strict";

    const form = document.getElementById("translatorForm");
    if (!form) return;

    const $ = (id) => document.getElementById(id);
    const sourceLang = $("sourceLang"), targetLang = $("targetLang");
    const sourceText = $("sourceText"), targetText = $("targetText");
    const favoriteBtn = $("favoriteBtn"), stateText = $("translateStateText");
    const { liveUrl, saveUrl } = form.dataset;
    const csrfToken = form.querySelector("[name=csrfmiddlewaretoken]").value;

    const TRANSLATE_INTERVAL = 450;
    const SAVE_INTERVAL = 900;
    const RETRY_DELAY = 5000;
    const MAX_WORD = 50;

    const cache = new Map();    // request key -> server answer
    const known = new Map();    // word -> saved state the server has
    const pending = new Map();  // word -> saved state still to send
    let sending = new Map();    // batch currently in flight
    let shownKey = "";          // input that produced the visible output
    let translating = false;
    let toastTimer;

    // First call runs at once; later calls run at most once per interval.
    function throttle(task, interval) {
        let last = -Infinity, timer = null;
        return () => {
            if (timer !== null) return;
            timer = setTimeout(() => {
                timer = null;
                last = Date.now();
                task();
            }, Math.max(0, last + interval - Date.now()));
        };
    }

    const requestTranslation = throttle(translate, TRANSLATE_INTERVAL);
    const requestSave = throttle(() => flushSaves(), SAVE_INTERVAL);

    async function post(url, body, keepalive = false) {
        const response = await fetch(url, {
            method: "POST",
            keepalive,
            headers: { "Content-Type": "application/json", "X-CSRFToken": csrfToken },
            body: JSON.stringify(body),
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || "Request failed");
        return data;
    }

    const inputKey = () => JSON.stringify([sourceLang.value, targetLang.value, sourceText.value]);

    function showError(message) {
        $("trErrorText").textContent = message;
        $("trError").style.display = message ? "" : "none";
    }

    function showToast(message) {
        const toast = $("trToast");
        toast.textContent = message;
        toast.classList.add("show");
        clearTimeout(toastTimer);
        toastTimer = setTimeout(() => toast.classList.remove("show"), 2200);
    }

    // The English side of the visible pair, or "" if it is out of date.
    function currentWord() {
        if (shownKey !== inputKey()) return "";
        const english = sourceLang.value === "en" ? sourceText.value : targetText.value;
        return english.trim().toLowerCase();
    }

    function isSaved(word) {
        for (const map of [pending, sending, known]) {
            if (map.has(word)) return map.get(word);
        }
        return false;
    }

    function drawStar() {
        const saved = isSaved(currentWord());
        favoriteBtn.classList.toggle("favorited", saved);
        favoriteBtn.setAttribute("aria-pressed", String(saved));
        favoriteBtn.querySelector(".star-icon").textContent = saved ? "★" : "☆";
        favoriteBtn.querySelector(".star-text").textContent = saved ? "Saved" : "Save";
    }

    async function translate() {
        const key = inputKey();
        if (translating || key === shownKey || !sourceText.value.trim() || !liveUrl) return;

        translating = true;
        let failed = false;
        try {
            let data = cache.get(key);
            if (!data) {
                stateText.textContent = "Translating…";
                data = await post(liveUrl, {
                    text: sourceText.value, from: sourceLang.value, to: targetLang.value,
                });
                cache.set(key, data);
            }
            // Ignore the answer if the box was cleared or the languages changed.
            const [from, to] = JSON.parse(key);
            if (sourceText.value.trim() && from === sourceLang.value && to === targetLang.value) {
                targetText.value = data.translate;
                shownKey = key;
                const word = (from === "en" ? JSON.parse(key)[2] : data.translate).trim().toLowerCase();
                known.set(word, data.saved);
                showError("");
                drawStar();
            }
        } catch (error) {
            failed = true;
            showError("Translation is unavailable. Keep typing to try again.");
        } finally {
            translating = false;
            stateText.textContent = "";
            // Text typed while we were waiting still needs translating.
            if (!failed && inputKey() !== key) requestTranslation();
        }
    }

    async function flushSaves(leaving = false) {
        if (!pending.size || !saveUrl || (sending.size && !leaving)) return;

        const batch = new Map([...pending].slice(0, 20));
        batch.forEach((_, word) => pending.delete(word));
        sending = batch;
        let failed = false;
        try {
            const items = [...batch].map(([word, saved]) => ({ word, saved }));
            await post(saveUrl, { items }, leaving);
            batch.forEach((saved, word) => known.set(word, saved));
        } catch (error) {
            failed = true;
            batch.forEach((saved, word) => {
                if (!pending.has(word)) pending.set(word, saved);
            });
            showToast("Couldn't save. Retrying shortly.");
        } finally {
            sending = new Map();
            drawStar();
            if (failed) setTimeout(requestSave, RETRY_DELAY);
            else if (pending.size) requestSave();
        }
    }

    function refresh() {
        for (const [select, box, badge] of [
            [sourceLang, sourceText, $("sourceLangBadge")],
            [targetLang, targetText, $("targetLangBadge")],
        ]) {
            const fa = select.value === "fa";
            box.lang = select.value;
            box.dir = fa ? "rtl" : "ltr";
            badge.textContent = fa ? "Persian" : "English";
        }
        $("sourceCharCount").textContent = sourceText.value.length;
        if (!sourceText.value.trim()) {
            targetText.value = "";
            shownKey = "";
            showError("");
        }
        drawStar();
        requestTranslation();
    }

    sourceText.addEventListener("input", refresh);
    sourceLang.addEventListener("change", () => {
        targetLang.value = sourceLang.value === "en" ? "fa" : "en";
        refresh();
    });
    targetLang.addEventListener("change", () => {
        sourceLang.value = targetLang.value === "en" ? "fa" : "en";
        refresh();
    });
    $("swapLangBtn").addEventListener("click", (event) => {
        event.currentTarget.classList.toggle("is-rotated");
        [sourceLang.value, targetLang.value] = [targetLang.value, sourceLang.value];
        if (targetText.value) sourceText.value = targetText.value.slice(0, 1000);
        targetText.value = "";
        shownKey = "";
        refresh();
    });
    $("clearSourceBtn").addEventListener("click", () => {
        sourceText.value = "";
        refresh();
        sourceText.focus();
    });
    $("copyTargetBtn").addEventListener("click", async () => {
        if (!targetText.value.trim()) return showToast("Nothing to copy yet");
        try {
            await navigator.clipboard.writeText(targetText.value);
            showToast("Translation copied!");
        } catch {
            showToast("Could not copy text");
        }
    });
    favoriteBtn.addEventListener("click", () => {
        const word = currentWord();
        if (!word) return showToast("Wait for the translation first");
        if (word.length > MAX_WORD) return showToast("Only words and short phrases can be saved");

        const next = !isSaved(word);
        const settled = sending.has(word) ? sending.get(word) : known.get(word);
        if (next === settled) pending.delete(word);  // toggled back: nothing to send
        else pending.set(word, next);
        drawStar();
        requestSave();
    });

    // Stop a plain form submit; translation is automatic.
    form.addEventListener("submit", (event) => event.preventDefault());
    window.addEventListener("pagehide", () => flushSaves(true));

    refresh();
})();
