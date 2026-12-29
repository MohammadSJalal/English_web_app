// Neon Minimalist Forgot Password Form
class NeonForgotPasswordForm extends Form_utils.LoginFormBase {
    constructor() {
        super({
            formId: 'forgotPasswordForm',
            hideOnSuccess: ['.signup-link'],
            cardSelector: '.login-card',
            validators: {
                email: Form_utils.validateEmail,
            },
        });
    }

}

document.addEventListener('DOMContentLoaded', () => new NeonForgotPasswordForm());
