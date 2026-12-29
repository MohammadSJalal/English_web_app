/**
 * LinguaNeon Dashboard — scroll-safe interactions
 */

document.addEventListener('DOMContentLoaded', () => {
    const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    // ------------------------------------------
    // Toast helper
    // ------------------------------------------
    let toastEl = null;
    let toastTimer = null;

    function showToast(message) {
        if (!toastEl) {
            toastEl = document.createElement('div');
            toastEl.className = 'dash-toast';
            toastEl.setAttribute('role', 'status');
            document.body.appendChild(toastEl);
        }
        toastEl.textContent = message;
        toastEl.classList.add('show');
        clearTimeout(toastTimer);
        toastTimer = setTimeout(() => toastEl.classList.remove('show'), 2600);
    }

    // ------------------------------------------
    // Entrance animation (does not lock scroll)
    // ------------------------------------------
    const enterTargets = document.querySelectorAll(
        '.stat-card, .dash-card, .top-bar'
    );
    enterTargets.forEach((el, index) => {
        el.classList.add('dash-enter');
        if (reduceMotion) {
            el.classList.add('is-in');
            return;
        }
        requestAnimationFrame(() => {
            setTimeout(() => el.classList.add('is-in'), 60 + index * 50);
        });
    });

    // ------------------------------------------
    // Sidebar nav: set active without jumping to top
    // ------------------------------------------
    const navItems = document.querySelectorAll('.sidebar-nav .nav-item');
    navItems.forEach((item) => {
        item.addEventListener('click', (event) => {
            const href = item.getAttribute('href');
            if (!href || href === '#' || href.startsWith('#')) {
                event.preventDefault();
            }
            navItems.forEach((nav) => nav.classList.remove('active'));
            item.classList.add('active');
            const label = item.querySelector('span:last-child')?.textContent?.trim() || 'Section';
            showToast(`${label} selected`);
        });
    });

    // ------------------------------------------
    // Word of the Day pronunciation
    // ------------------------------------------
    const wordHeading = document.querySelector('.wotd-card .neon-text');
    if (wordHeading && 'speechSynthesis' in window) {
        wordHeading.setAttribute('role', 'button');
        wordHeading.setAttribute('tabindex', '0');
        wordHeading.title = 'Click to listen to pronunciation';

        const speakWord = () => {
            const wordToSpeak = wordHeading.textContent.trim();
            window.speechSynthesis.cancel();
            const utterance = new SpeechSynthesisUtterance(wordToSpeak);
            utterance.lang = 'en-US';
            utterance.rate = 0.85;
            window.speechSynthesis.speak(utterance);
            wordHeading.style.transform = 'scale(1.05)';
            setTimeout(() => {
                wordHeading.style.transform = '';
            }, 300);
        };

        wordHeading.addEventListener('click', speakWord);
        wordHeading.addEventListener('keydown', (event) => {
            if (event.key === 'Enter' || event.key === ' ') {
                event.preventDefault();
                speakWord();
            }
        });
    }

    // ------------------------------------------
    // Exercise Start buttons
    // ------------------------------------------
    const practiceButtons = document.querySelectorAll('.exercise-item .btn-sm');
    practiceButtons.forEach((button) => {
        if (!button.getAttribute('type')) {
            button.setAttribute('type', 'button');
        }

        button.addEventListener('click', () => {
            const exerciseItem = button.closest('.exercise-item');
            const exerciseTitle = exerciseItem?.querySelector('h5')?.textContent?.trim() || 'Exercise';

            button.textContent = 'Started ✓';
            button.style.background = '#a855f7';
            button.style.color = '#fff';
            button.disabled = true;

            window.addExperiencePoints?.(5);
            showToast(`Started: ${exerciseTitle}`);
        });
    });

    // ------------------------------------------
    // Resume Lesson button
    // ------------------------------------------
    const resumeBtn = document.querySelector('.continue-card .dash-btn');
    if (resumeBtn) {
        resumeBtn.addEventListener('click', () => {
            const original = resumeBtn.querySelector('.btn-text');
            if (!original || resumeBtn.disabled) return;

            resumeBtn.disabled = true;
            original.textContent = 'Loading…';
            showToast('Resuming: Business Idioms & Expressions');

            setTimeout(() => {
                original.textContent = 'In Progress';
                window.addExperiencePoints?.(10);
            }, 700);
        });
    }

    // ------------------------------------------
    // Weekly chart: animate bars + highlight on click
    // ------------------------------------------
    const chartBars = document.querySelectorAll('.chart-bar');
    chartBars.forEach((bar, index) => {
        const reveal = () => bar.classList.add('is-visible');
        if (reduceMotion) {
            reveal();
        } else {
            setTimeout(reveal, 200 + index * 80);
        }

        bar.addEventListener('click', () => {
            chartBars.forEach((b) => b.classList.remove('is-active'));
            bar.classList.add('is-active');
            const day = bar.getAttribute('data-day') || '';
            const height = bar.style.getPropertyValue('--height') || '';
            showToast(`Activity ${day}: ${height}`);
        });
    });

    // ------------------------------------------
    // Daily XP progress tracker (persistent in-session)
    // ------------------------------------------
    const progressBar = document.querySelector('.progress-bar');
    const goalCountText = document.querySelector('.goal-count');
    const TARGET_XP = 50;
    let currentXP = 30;

    if (progressBar) {
        // Honor inline width from HTML, then animate via class/transition
        const initialWidth = progressBar.style.width || '60%';
        progressBar.style.width = '0';
        requestAnimationFrame(() => {
            progressBar.style.width = initialWidth;
        });
    }

    window.addExperiencePoints = function addExperiencePoints(pointsEarned) {
        if (!progressBar || !goalCountText) return;

        currentXP = Math.min(currentXP + Number(pointsEarned || 0), TARGET_XP);
        const percentage = (currentXP / TARGET_XP) * 100;
        progressBar.style.width = `${percentage}%`;

        if (currentXP >= TARGET_XP) {
            goalCountText.textContent = '🎉 Daily Goal Complete!';
            goalCountText.style.color = '#fbbf24';
            showToast('Daily goal complete!');
        } else {
            goalCountText.textContent = `${currentXP} / ${TARGET_XP} XP Today`;
        }
    };

    // ------------------------------------------
    // Soft parallax for glow orbs (pointer-events stay none)
    // ------------------------------------------
    const orbs = document.querySelectorAll('.dashboard-layout .glow-orb');
    if (orbs.length && !reduceMotion) {
        document.addEventListener('mousemove', (event) => {
            const x = event.clientX / window.innerWidth;
            const y = event.clientY / window.innerHeight;
            orbs.forEach((orb, index) => {
                const speed = (index + 1) * 0.4;
                orb.style.transform = `translate(${(x - 0.5) * speed * 18}px, ${(y - 0.5) * speed * 18}px)`;
            });
        }, { passive: true });
    }
});

/* Account panel (opens from the avatar; safe on pages without it) */
(function () {
    "use strict";

    const panel = document.getElementById("accountPanel");
    const openBtn = document.getElementById("accountBtn");
    if (!panel || !openBtn) return;

    const sheet = panel.querySelector(".account-sheet");
    let lastFocus = null;

    function focusables() {
        return [...sheet.querySelectorAll("a[href], button:not([disabled])")];
    }

    function setOpen(open) {
        if (open) {
            lastFocus = document.activeElement;
            panel.hidden = false;
            requestAnimationFrame(() => panel.classList.add("is-open"));
            document.body.classList.add("account-open");
            openBtn.setAttribute("aria-expanded", "true");
            focusables()[0]?.focus();
        } else {
            panel.classList.remove("is-open");
            document.body.classList.remove("account-open");
            openBtn.setAttribute("aria-expanded", "false");
            const finish = () => { panel.hidden = true; };
            // Wait for the slide-out, or hide at once if motion is off.
            sheet.addEventListener("transitionend", finish, { once: true });
            setTimeout(finish, 350);
            (lastFocus || openBtn).focus();
        }
    }

    openBtn.addEventListener("click", () => setOpen(panel.hidden));

    panel.addEventListener("click", (event) => {
        if (event.target.closest("[data-close]")) setOpen(false);
    });

    document.addEventListener("keydown", (event) => {
        if (panel.hidden) return;
        if (event.key === "Escape") {
            setOpen(false);
        } else if (event.key === "Tab") {
            // Keep keyboard focus inside the panel while it is open.
            const items = focusables();
            const first = items[0], last = items[items.length - 1];
            if (event.shiftKey && document.activeElement === first) {
                event.preventDefault();
                last.focus();
            } else if (!event.shiftKey && document.activeElement === last) {
                event.preventDefault();
                first.focus();
            }
        }
    });
})();