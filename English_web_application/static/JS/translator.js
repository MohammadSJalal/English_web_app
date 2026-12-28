/**
 * LinguaNeon Translator — scroll-safe interactions (mirrors dashboard.js / lesson.js)
 */

document.addEventListener('DOMContentLoaded', () => {
    const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    // ------------------------------------------
    // Entrance animation
    // ------------------------------------------
    const enterTargets = document.querySelectorAll('.top-bar, .translator-card');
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
    // Sidebar nav: don't jump to top on placeholder (#) links
    // ------------------------------------------
    document.querySelectorAll('.sidebar-nav .nav-item').forEach((item) => {
        item.addEventListener('click', (event) => {
            const href = item.getAttribute('href');
            if (!href || href === '#' || href.startsWith('#')) {
                event.preventDefault();
            }
        });
    });

    // ------------------------------------------
    // Live character count for the source textarea
    // ------------------------------------------
    const sourceText = document.getElementById('sourceText');
    const sourceCharCount = document.getElementById('sourceCharCount');
    if (sourceText && sourceCharCount) {
        const updateCount = () => { sourceCharCount.textContent = sourceText.value.length; };
        updateCount();
        sourceText.addEventListener('input', updateCount);
    }

    // ------------------------------------------
    // Swap languages: swaps the selected language in both
    // dropdowns AND swaps the two textareas' text — purely
    // client-side, doesn't submit or call the translator itself
    // ------------------------------------------
    const swapBtn = document.getElementById('swapLangBtn');
    const sourceLang = document.getElementById('sourceLang');
    const targetLang = document.getElementById('targetLang');
    const targetText = document.getElementById('targetText');
    const updateTextDirection = () => {
        if (sourceText && sourceLang) {
            sourceText.lang = sourceLang.value;
            sourceText.dir = sourceLang.value === 'fa' ? 'rtl' : 'ltr';
        }
        if (targetText && targetLang) {
            targetText.lang = targetLang.value;
            targetText.dir = targetLang.value === 'fa' ? 'rtl' : 'ltr';
        }
    };

    updateTextDirection();
    sourceLang?.addEventListener('change', updateTextDirection);
    targetLang?.addEventListener('change', updateTextDirection);

    swapBtn?.addEventListener('click', () => {
        if (sourceLang && targetLang) {
            const temp = sourceLang.value;
            sourceLang.value = targetLang.value;
            targetLang.value = temp;
        }
        if (sourceText && targetText) {
            const temp = sourceText.value;
            sourceText.value = targetText.value;
            targetText.value = temp;
            sourceText.dispatchEvent(new Event('input'));   // keep char count in sync
        }
        updateTextDirection();
    });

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
