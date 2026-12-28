// Neon Minimalist Sign Up Form
class NeonSignupForm extends Form_utils.LoginFormBase {
    constructor() {
        super({
            formId: 'signupForm',   // <-- matches sign_up.html's <form id="signupForm">
            hideOnSuccess: ['.divider', '.social-login', '.signup-link'],
            cardSelector: '.login-card',
            validators: {
                fullname: (value) => value.trim().length >= 2
                    ? { isValid: true }
                    : { isValid: false, message: 'لطفا نام کامل خود را وارد کنید' },
                email: Form_utils.validateEmail,
                // Signup is exactly where password-strength rules belong.
                password: Form_utils.validatePassword,
                confirmPassword: (value) => {
                    const password = document.getElementById('password')?.value || '';
                    if (!value) {
                        return { isValid: false, message: 'لطفا رمز عبور خود را تایید کنید' };
                    }
                    if (value !== password) {
                        return { isValid: false, message: 'پسوردها مطابقت ندارند' };
                    }
                    return { isValid: true };
                },
            },
        });
    }

    decorate() {
        const card = document.querySelector('.login-card');
        if (card) {
            card.style.opacity = '0';
            card.style.transform = 'translateY(30px) scale(0.9)';
            setTimeout(() => {
                card.style.transition = 'all 0.8s cubic-bezier(0.4, 0, 0.2, 1)';
                card.style.opacity = '1';
                card.style.transform = 'translateY(0) scale(1)';
            }, 200);
        }

        // Mouse-tracking parallax for glow orbs
        document.addEventListener('mousemove', (e) => {
            const orbs = document.querySelectorAll('.glow-orb');
            const x = e.clientX / window.innerWidth;
            const y = e.clientY / window.innerHeight;
            orbs.forEach((orb, index) => {
                const speed = (index + 1) * 0.5;
                orb.style.transform = `translate(${(x - 0.5) * speed * 20}px, ${(y - 0.5) * speed * 20}px)`;
            });
        });

        // Neon glow on social button hover
        document.querySelectorAll('.social-btn').forEach(btn => {
            btn.addEventListener('mouseenter', () => {
                btn.style.boxShadow = '0 4px 20px rgba(0, 255, 136, 0.2)';
            });
            btn.addEventListener('mouseleave', () => {
                btn.style.boxShadow = '';
            });
        });

        // LoginFormBase only auto-wires ONE password field's eye-toggle
        // (this.passwordInput / this.passwordToggle, found by querySelector's
        // first match). This form has a second password field —
        // confirmPassword — with its own toggle button, so it needs wiring
        // by hand or it'd just sit there doing nothing on click.
        Form_utils.setupPasswordToggle(
            document.getElementById('confirmPassword'),
            document.getElementById('confirmPasswordToggle')
        );
    }

    onInputFocus(e) {
        super.onInputFocus(e);
        e.target.style.boxShadow = '0 0 20px rgba(0, 255, 136, 0.1)';
    }

    onInputBlur(e) {
        super.onInputBlur(e);
        e.target.style.boxShadow = '';
    }

    // The "terms" checkbox isn't a text field, so it's not part of
    // `this.validators` (that loop is built for blur/input events on
    // inputs). Without this override, someone could submit the form
    // without ever agreeing to the terms.
    validateForm() {
        const fieldsValid = super.validateForm();
        const terms = document.getElementById('terms');
        if (terms && !terms.checked) {
            Form_utils.showNotification('لطفا با شرایط و ضوابط موافقت کنید', 'error', this.form);
            return false;
        }
        return fieldsValid;
    }
}

document.addEventListener('DOMContentLoaded', () => new NeonSignupForm());
