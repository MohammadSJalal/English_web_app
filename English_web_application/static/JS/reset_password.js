class ResetPassword extends Form_utils.LoginFormBase {
    constructor() {
        super(
            {
                formId : "resetForm",
                hideOnSuccess : [".login-header ",".login-form"],
                cardSelector : "login-card",
                validators : {
                    password: Form_utils.validatePassword,
                    confirmPassword: (value) => {
                        const password = document.getElementById('password')?.value || '';
                        if (!value) {
                            return { isValid: false, message: 'Please confirm your password' };
                        }
                        if (value !== password) {
                            return { isValid: false, message: 'Passwords do not match' };
                        }
                        return { isValid: true };
                    },
                },
            }
        );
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

    validateForm() {
        const fieldsValid = super.validateForm();
        const terms = document.getElementById('terms');
        if (terms && !terms.checked) {
            Form_utils.showNotification('Please agree to the Terms & Conditions', 'error', this.form);
            return false;
        }
        return fieldsValid;
    }
}

document.addEventListener('DOMContentLoaded', () => new ResetPassword());
