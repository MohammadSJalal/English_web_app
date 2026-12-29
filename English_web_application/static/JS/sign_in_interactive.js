// Neon Minimalist Login Form
class NeonLoginForm extends Form_utils.LoginFormBase {
    constructor() {
        super({
            hideOnSuccess: ['.divider', '.social-login', '.signup-link'],
            cardSelector: '.login-card',
            validators: {
                email: Form_utils.validateEmail,
                password: Form_utils.validateRequiredPassword,
            },
        });
    }
}

document.addEventListener('DOMContentLoaded', () => new NeonLoginForm());
