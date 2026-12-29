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
                    : { isValid: false, message: 'Please enter your full name' },
                username: Form_utils.validateUsername,
                email: Form_utils.validateEmail,
                // Signup is exactly where password-strength rules belong.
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
                terms: (_value, field) => field.checked
                    ? { isValid: true }
                    : { isValid: false, message: 'Please agree to the Terms & Conditions' },
            },
        });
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

        const username = document.getElementById('username');
        const preview = document.getElementById('usernamePreview');
        if (username && preview) {
            const updateUsername = () => {
                username.value = username.value.toLowerCase().replace(/\s/g, '');
                preview.textContent = username.value ? `@${username.value}` : '@username';
            };
            username.addEventListener('input', updateUsername);
            updateUsername();
        }
    }
}

document.addEventListener('DOMContentLoaded', () => new NeonSignupForm());
