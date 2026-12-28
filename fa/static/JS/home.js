/**
 * LinguaNeon Home — light interactions
 */

document.addEventListener('DOMContentLoaded', () => {
    const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    // Reveal skill panels on scroll
    const panels = document.querySelectorAll('.skill-panel');
    if (panels.length) {
        if (reduceMotion || !('IntersectionObserver' in window)) {
            panels.forEach((panel) => panel.classList.add('is-in'));
        } else {
            const observer = new IntersectionObserver(
                (entries, obs) => {
                    entries.forEach((entry) => {
                        if (!entry.isIntersecting) return;
                        entry.target.classList.add('is-in');
                        obs.unobserve(entry.target);
                    });
                },
                { threshold: 0.18, rootMargin: '0px 0px -40px 0px' }
            );
            panels.forEach((panel) => observer.observe(panel));
        }
    }

    // Soft parallax for background orbs
    const orbs = document.querySelectorAll('.home-shell .glow-orb');
    if (orbs.length && !reduceMotion) {
        document.addEventListener(
            'mousemove',
            (event) => {
                const x = event.clientX / window.innerWidth;
                const y = event.clientY / window.innerHeight;
                orbs.forEach((orb, index) => {
                    const speed = (index + 1) * 0.45;
                    orb.style.transform = `translate(${(x - 0.5) * speed * 20}px, ${(y - 0.5) * speed * 20}px)`;
                });
            },
            { passive: true }
        );
    }

    // Hero orbit icons react gently to pointer
    const orbitIcons = document.querySelectorAll('.hero-orbit span');
    if (orbitIcons.length && !reduceMotion) {
        const visual = document.querySelector('.hero-visual');
        visual?.addEventListener('mousemove', (event) => {
            const rect = visual.getBoundingClientRect();
            const px = (event.clientX - rect.left) / rect.width - 0.5;
            const py = (event.clientY - rect.top) / rect.height - 0.5;
            orbitIcons.forEach((icon, index) => {
                const depth = (index % 2 === 0 ? 1 : -1) * 8;
                icon.style.transform = `translate(${px * depth}px, ${py * depth}px)`;
            });
        });
        visual?.addEventListener('mouseleave', () => {
            orbitIcons.forEach((icon) => {
                icon.style.transform = '';
            });
        });
    }
});
