/**
 * LinguaNeon Lessons page — book-card hover interaction
 * (entrance animation for .book-card lives in dashboard.js, reused here)
 */

document.addEventListener('DOMContentLoaded', () => {
    const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    // ------------------------------------------
    // Book card hover: lift + neon glow
    // (base border-color hover already comes free from .dash-card:hover
    //  in dashboard.css — this layers a matching lift + glow on top)
    // ------------------------------------------
    const bookCards = document.querySelectorAll('.book-card');
    if (!reduceMotion) {
        bookCards.forEach((card) => {
            card.style.transition = 'transform 0.2s ease, box-shadow 0.2s ease';

            card.addEventListener('mouseenter', () => {
                card.style.transform = 'translateY(-4px)';
                card.style.boxShadow = '0 12px 32px rgba(99, 102, 241, 0.25)';
            });

            card.addEventListener('mouseleave', () => {
                card.style.transform = '';
                card.style.boxShadow = '';
            });
        });
    }
});