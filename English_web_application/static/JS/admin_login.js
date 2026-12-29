(function () {
    "use strict";

    const form = document.getElementById("adminLoginForm");
    const emailInput = document.getElementById("adminEmail");
    const passwordInput = document.getElementById("adminPassword");
    const toggleBtn = document.getElementById("togglePasswordBtn");
    const errorBox = document.getElementById("adminErrorBox");
    const errorText = document.getElementById("adminErrorText");
    const submitBtn = document.getElementById("adminSubmitBtn");
    const submitText = document.getElementById("adminSubmitText");

    if (!form || !emailInput || !passwordInput) return;

    function showError(message) {
        if (!errorBox || !errorText) return;
        errorText.textContent = message;
        errorBox.hidden = false;
    }

    function clearError() {
        if (!errorBox || !errorText) return;
        errorText.textContent = "";
        errorBox.hidden = true;
    }

    function setLoading(loading) {
        if (!submitBtn || !submitText) return;
        submitBtn.disabled = loading;
        submitText.textContent = loading ? "Verifying..." : "Verify & Continue";
    }

    // Show / Hide password toggle
    if (toggleBtn) {
        toggleBtn.addEventListener("click", () => {
            const isHidden = passwordInput.type === "password";
            passwordInput.type = isHidden ? "text" : "password";
            toggleBtn.textContent = isHidden ? "Hide" : "Show";
            toggleBtn.setAttribute("aria-label", isHidden ? "Hide password" : "Show password");
            toggleBtn.setAttribute("aria-pressed", isHidden ? "true" : "false");
            passwordInput.focus();
        });
    }

    // Clear error banner as user edits
    emailInput.addEventListener("input", clearError);
    passwordInput.addEventListener("input", clearError);

    // Light client-side validation + double-submit protection
    form.addEventListener("submit", (e) => {
        const email = emailInput.value.trim();
        const password = passwordInput.value;

        if (!email || !password) {
            e.preventDefault();
            showError("Email and password are required.");
            (!email ? emailInput : passwordInput).focus();
            return;
        }

        if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
            e.preventDefault();
            showError("Please enter a valid email address.");
            emailInput.focus();
            return;
        }

        clearError();
        setLoading(true);
    });

    // Restore button state if user navigates back (bfcache)
    window.addEventListener("pageshow", () => setLoading(false));
})();