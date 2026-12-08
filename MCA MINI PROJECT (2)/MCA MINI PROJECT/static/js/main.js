/**
 * FridgeSmart - Master Client-Side JavaScript
 * Handles sticky nav, mobile menu, Smart Finder multi-step wizard,
 * and subtle micro-interactions.
 */

document.addEventListener('DOMContentLoaded', () => {
    // 1. Sticky Navbar elevation on scroll
    const navbar = document.querySelector('.navbar-wrapper');
    if (navbar) {
        window.addEventListener('scroll', () => {
            if (window.scrollY > 20) {
                navbar.classList.add('scrolled');
            } else {
                navbar.classList.remove('scrolled');
            }
        }, { passive: true });
    }

    // 2. Mobile navigation drawer toggle
    const mobileBtn = document.getElementById('mobileMenuBtn');
    const navMenu = document.getElementById('navMenu');

    if (mobileBtn && navMenu) {
        mobileBtn.addEventListener('click', () => {
            navMenu.classList.toggle('open');
            const spans = mobileBtn.querySelectorAll('span');
            if (navMenu.classList.contains('open')) {
                spans[0].style.transform = 'rotate(45deg) translate(5px, 5px)';
                spans[1].style.opacity = '0';
                spans[2].style.transform = 'rotate(-45deg) translate(5px, -5px)';
                document.body.style.overflow = 'hidden';
            } else {
                spans[0].style.transform = 'none';
                spans[1].style.opacity = '1';
                spans[2].style.transform = 'none';
                document.body.style.overflow = '';
            }
        });
    }

    // 3. Smart Finder Multi-Step Wizard
    const wizardForm = document.getElementById('smartFinderWizardForm');
    if (wizardForm) {
        const stepPanels = wizardForm.querySelectorAll('.finder-step-panel');
        const progressFill = document.getElementById('wizardProgressFill');
        const stepBadge = document.getElementById('wizardStepBadge');
        const stepNameLabel = document.getElementById('wizardStepLabel');
        const prevBtn = document.getElementById('wizardPrevBtn');
        const nextBtn = document.getElementById('wizardNextBtn');
        const submitBtn = document.getElementById('wizardSubmitBtn');

        let currentStep = 1;
        const totalSteps = stepPanels.length;

        const stepTitles = [
            "Family Size & Household",
            "Budget Preference",
            "Refrigerator Type",
            "Capacity Range",
            "Energy & Technology"
        ];

        function showStep(stepIndex) {
            stepPanels.forEach((panel, idx) => {
                if (idx + 1 === stepIndex) {
                    panel.classList.add('active');
                } else {
                    panel.classList.remove('active');
                }
            });

            // Update Progress
            const progressPercent = (stepIndex / totalSteps) * 100;
            if (progressFill) progressFill.style.width = `${progressPercent}%`;
            if (stepBadge) stepBadge.textContent = `STEP ${stepIndex} OF ${totalSteps}`;
            if (stepNameLabel) stepNameLabel.textContent = stepTitles[stepIndex - 1] || '';

            // Buttons
            if (prevBtn) {
                prevBtn.style.visibility = (stepIndex === 1) ? 'hidden' : 'visible';
            }
            if (nextBtn && submitBtn) {
                if (stepIndex === totalSteps) {
                    nextBtn.style.display = 'none';
                    submitBtn.style.display = 'inline-flex';
                } else {
                    nextBtn.style.display = 'inline-flex';
                    submitBtn.style.display = 'none';
                }
            }
        }

        if (prevBtn) {
            prevBtn.addEventListener('click', () => {
                if (currentStep > 1) {
                    currentStep--;
                    showStep(currentStep);
                }
            });
        }

        if (nextBtn) {
            nextBtn.addEventListener('click', () => {
                if (currentStep < totalSteps) {
                    currentStep++;
                    showStep(currentStep);
                }
            });
        }

        // Initialize wizard
        showStep(currentStep);
    }

    // 4. Dismissible Alerts
    const closeButtons = document.querySelectorAll('.alert-close-btn');
    closeButtons.forEach(btn => {
        btn.addEventListener('click', () => {
            const alertBox = btn.closest('.alert');
            if (alertBox) {
                alertBox.style.opacity = '0';
                alertBox.style.transform = 'translateY(-10px)';
                alertBox.style.transition = 'all 0.25s ease';
                setTimeout(() => alertBox.remove(), 250);
            }
        });
    });

    // 5. Accessible password visibility toggles
    document.querySelectorAll('[data-password-toggle]').forEach(button => {
        const input = document.getElementById(button.dataset.passwordToggle);
        const openEye = button.querySelectorAll('[data-eye-open]');
        const closedEye = button.querySelector('[data-eye-closed]');
        if (!input || !closedEye) return;

        closedEye.hidden = true;
        button.addEventListener('click', () => {
            input.type = input.type === 'password' ? 'text' : 'password';
            const isVisible = input.type === 'text';
            button.setAttribute('aria-pressed', String(isVisible));
            button.setAttribute('aria-label', `${isVisible ? 'Hide' : 'Show'} ${input.id === 'id_confirm_password' ? 'confirm password' : 'password'}`);
            openEye.forEach(icon => { icon.hidden = isVisible; });
            closedEye.hidden = !isVisible;
        });
    });

    console.log("FridgeSmart initialized: Smart Cooling. Smarter Choice.");
});
