class ResetPassword extends Form_utils.LoginFormBase {
    constructor() {
        super(
            {
                formId : "resetForm",
                hideOnSuccess : [".login-header ",".login-form"],
                cardSelector : ".login-card",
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
        Form_utils.setupPasswordStrength(
            document.getElementById('password'),
            document.getElementById('passwordStrength')
        );
        Form_utils.setupPasswordToggle(
            document.getElementById('confirmPassword'),
            document.getElementById('confirmPasswordToggle')
        );
    }
}

document.addEventListener('DOMContentLoaded', () => new ResetPassword());
