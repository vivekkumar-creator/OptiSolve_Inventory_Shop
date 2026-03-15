const API_BASE = `${window.location.origin}/api`;

// Stores the currently authenticated user (null = not logged in)
window._authUser = null;
let _indiaClockInterval = null;

function formatIndiaTime() {
    return new Intl.DateTimeFormat('en-IN', {
        timeZone: 'Asia/Kolkata',
        day: '2-digit',
        month: 'short',
        year: 'numeric',
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit',
        hour12: true
    }).format(new Date());
}

function renderIndiaClock() {
    const clockEl = document.getElementById('indiaClock');
    if (!clockEl) return;
    clockEl.textContent = `🇮🇳 ${formatIndiaTime()} IST`;
}

function ensureIndiaClockInPanel() {
    let clockEl = document.getElementById('indiaClock');
    if (!clockEl) {
        clockEl = document.createElement('div');
        clockEl.id = 'indiaClock';
        clockEl.style.cssText = 'position:fixed;bottom:1.1rem;right:1.2rem;z-index:9999;background:rgba(30,30,60,0.82);color:#fff;font-size:0.82rem;font-weight:600;padding:0.45rem 0.85rem;border-radius:8px;backdrop-filter:blur(6px);-webkit-backdrop-filter:blur(6px);box-shadow:0 2px 10px rgba(0,0,0,0.25);white-space:nowrap;letter-spacing:0.01em;pointer-events:none;';
        document.body.appendChild(clockEl);
    }

    renderIndiaClock();
    if (_indiaClockInterval) clearInterval(_indiaClockInterval);
    _indiaClockInterval = setInterval(renderIndiaClock, 1000);
}

function stopIndiaClock() {
    if (_indiaClockInterval) {
        clearInterval(_indiaClockInterval);
        _indiaClockInterval = null;
    }
}

// ─── Toast Helper ─────────────────────────────────────────────────────────────
function ensureToastContainer() {
    let container = document.getElementById('toastContainer');
    if (!container) {
        container = document.createElement('div');
        container.id = 'toastContainer';
        container.className = 'toast-container';
        document.body.appendChild(container);
    }
    return container;
}

function showToast(message, type = 'info') {
    const container = ensureToastContainer();
    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;
    toast.textContent = message;
    container.appendChild(toast);

    requestAnimationFrame(() => toast.classList.add('show'));

    setTimeout(() => {
        toast.classList.remove('show');
        setTimeout(() => toast.remove(), 250);
    }, 3200);
}

function clearErrors(formId) {
    const form = document.getElementById(formId);
    if (!form) return;
    form.querySelectorAll('.field-error').forEach(node => node.remove());
    form.querySelectorAll('.input-error').forEach(node => node.classList.remove('input-error'));
}

function setFieldError(inputId, message) {
    const input = document.getElementById(inputId);
    if (!input) return;
    input.classList.add('input-error');
    const err = document.createElement('div');
    err.className = 'field-error';
    err.textContent = message;
    input.insertAdjacentElement('afterend', err);
}

// ─── Auth Modal ────────────────────────────────────────────────
function openAuthModal(defaultTab) {
    const modal = document.getElementById('authModal');
    if (!modal) return;
    modal.style.display = 'flex';
    document.body.style.overflow = 'hidden';
    switchAuthTab(defaultTab || 'login');
}

function closeAuthModal() {
    const modal = document.getElementById('authModal');
    if (!modal) return;
    modal.style.display = 'none';
    document.body.style.overflow = '';
    clearErrors('loginForm');
    clearErrors('signupForm');
}

function switchAuthTab(tab) {
    const loginBtn = document.getElementById('loginTabBtn');
    const signupBtn = document.getElementById('signupTabBtn');
    const loginForm = document.getElementById('loginForm');
    const signupForm = document.getElementById('signupForm');

    loginBtn.classList.toggle('active', tab === 'login');
    signupBtn.classList.toggle('active', tab === 'signup');
    loginForm.style.display = tab === 'login' ? 'block' : 'none';
    signupForm.style.display = tab === 'signup' ? 'block' : 'none';
}

// ─── Navbar Auth State ────────────────────────────────────────────
function updateNavAuth(user) {
    window._authUser = user;
    const authButtons = document.getElementById('navAuthButtons');
    const userPanel = document.getElementById('navUserPanel');
    const userNameEl = document.getElementById('navUserName');
    const navLinks = document.getElementById('navLinks');
    const navAdminLink = document.getElementById('navAdminLink');

    if (user) {
        const displayName = user.business_name
            ? `${user.full_name} (${user.business_name})`
            : user.full_name;
        if (userNameEl) userNameEl.textContent = `👤 ${displayName}`;
        if (authButtons) authButtons.style.display = 'none';
        if (userPanel) userPanel.style.display = 'flex';
        if (navLinks) navLinks.style.display = 'flex';
        if (navAdminLink) navAdminLink.style.display = user.role === 'admin' ? 'inline-flex' : 'none';
        ensureIndiaClockInPanel();
    } else {
        window._authUser = null;
        if (authButtons) authButtons.style.display = 'flex';
        if (userPanel) userPanel.style.display = 'none';
        if (navLinks) navLinks.style.display = 'none';
        if (navAdminLink) navAdminLink.style.display = 'none';
        stopIndiaClock();
    }
}

// ─── CTA Button Handler ───────────────────────────────────────────
// ─── Role-based Redirect ──────────────────────────────────────────
function _redirectForRole(role) {
    if (role === 'admin') return 'admin.html';
    if (role === 'staff') return 'dashboard.html';
    return 'optimize.html';
}

async function _resolvePostLoginRedirect(user) {
    const defaultTarget = _redirectForRole(user?.role);

    // One-time setup flow for owners: if inventory already exists, skip optimize page
    if (!user || user.role !== 'owner') {
        return defaultTarget;
    }

    try {
        const response = await fetch(`${API_BASE}/inventory/check`, {
            credentials: 'same-origin'
        });

        if (!response.ok) {
            return defaultTarget;
        }

        const data = await response.json();
        if (data && data.success && data.has_inventory) {
            return 'dashboard.html';
        }
    } catch (_) {
        return defaultTarget;
    }

    return defaultTarget;
}

function handleCTA(destination) {
    if (window._authUser) {
        // Staff cannot access optimize — send them to dashboard instead
        const target = (destination === 'optimize.html' && window._authUser.role === 'staff')
            ? 'dashboard.html'
            : destination;
        window.location.href = target;
    } else {
        openAuthModal('login');
    }
}

function validateSignupForm() {
    clearErrors('signupForm');

    const fullName = document.getElementById('signupName').value.trim();
    const businessName = document.getElementById('signupBusiness').value.trim();
    const email = document.getElementById('signupEmail').value.trim().toLowerCase();
    const password = document.getElementById('signupPassword').value;
    const confirmPassword = document.getElementById('signupPasswordConfirm').value;

    let valid = true;

    if (fullName.length < 2) {
        setFieldError('signupName', 'Full name must be at least 2 characters');
        valid = false;
    }
    if (!email || !email.includes('@')) {
        setFieldError('signupEmail', 'Enter a valid email address');
        valid = false;
    }
    if (password.length < 8) {
        setFieldError('signupPassword', 'Password must be at least 8 characters');
        valid = false;
    }
    if (!/[0-9]/.test(password) || !/[A-Za-z]/.test(password)) {
        setFieldError('signupPassword', 'Use letters and numbers for stronger password');
        valid = false;
    }
    if (confirmPassword !== password) {
        setFieldError('signupPasswordConfirm', 'Passwords do not match');
        valid = false;
    }

    if (!valid) return null;

    return {
        full_name: fullName,
        business_name: businessName || null,
        email,
        password
    };
}

function validateLoginForm() {
    clearErrors('loginForm');

    const email = document.getElementById('loginEmail').value.trim().toLowerCase();
    const password = document.getElementById('loginPassword').value;

    let valid = true;
    if (!email || !email.includes('@')) {
        setFieldError('loginEmail', 'Enter a valid email address');
        valid = false;
    }
    if (!password) {
        setFieldError('loginPassword', 'Password is required');
        valid = false;
    }

    if (!valid) return null;
    return { email, password };
}

async function checkAuthSession() {
    try {
        const response = await fetch(`${API_BASE}/auth/me`);
        if (!response.ok) return;
        const data = await response.json();
        if (data.success && data.authenticated) {
            updateNavAuth(data.user);

            const path = window.location.pathname.toLowerCase();
            const isLandingPage = path === '/' || path.endsWith('/index.html');
            if (isLandingPage) {
                const target = data.user.role === 'admin' ? 'admin.html' : 'overview.html';
                window.location.replace(target);
            }
        }
    } catch (error) {
        // No active session — normal on first visit
    }
}

document.addEventListener('DOMContentLoaded', function () {
    // Navbar buttons
    const navLoginBtn = document.getElementById('navLoginBtn');
    const navSignupBtn = document.getElementById('navSignupBtn');
    const navLogoutBtn = document.getElementById('navLogoutBtn');

    if (navLoginBtn) navLoginBtn.addEventListener('click', () => openAuthModal('login'));
    if (navSignupBtn) navSignupBtn.addEventListener('click', () => openAuthModal('signup'));

    if (navLogoutBtn) {
        navLogoutBtn.addEventListener('click', async function () {
            await fetch(`${API_BASE}/auth/logout`, { method: 'POST' });
            updateNavAuth(null);
            showToast('Logged out successfully.', 'info');
        });
    }

    // Modal close controls
    const closeBtn = document.getElementById('authModalClose');
    if (closeBtn) closeBtn.addEventListener('click', closeAuthModal);

    const modal = document.getElementById('authModal');
    if (modal) {
        modal.addEventListener('click', function (e) {
            if (e.target === modal) closeAuthModal();
        });
    }

    document.addEventListener('keydown', function (e) {
        if (e.key === 'Escape') closeAuthModal();
    });

    // Tab switching inside modal
    const loginTabBtn = document.getElementById('loginTabBtn');
    const signupTabBtn = document.getElementById('signupTabBtn');
    if (loginTabBtn) loginTabBtn.addEventListener('click', () => switchAuthTab('login'));
    if (signupTabBtn) signupTabBtn.addEventListener('click', () => switchAuthTab('signup'));

    const loginForm = document.getElementById('loginForm');
    if (loginForm) {
    loginForm.addEventListener('submit', async function (event) {
        event.preventDefault();
        const payload = validateLoginForm();
        if (!payload) {
            showToast('Please fix highlighted login fields.', 'warning');
            return;
        }

        try {
            const response = await fetch(`${API_BASE}/auth/login`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload)
            });
            const data = await response.json();
            if (!data.success) {
                showToast(data.error || 'Login failed', 'error');
                return;
            }

            updateNavAuth(data.user);
            closeAuthModal();
            showToast(`Welcome back, ${data.user.full_name}! Redirecting...`, 'success');
            const target = await _resolvePostLoginRedirect(data.user);
            setTimeout(() => { window.location.href = target; }, 850);
        } catch (error) {
            showToast(`Login failed: ${error.message}`, 'error');
        }
    });
    }

    const signupForm = document.getElementById('signupForm');
    if (signupForm) {
    signupForm.addEventListener('submit', async function (event) {
        event.preventDefault();
        const payload = validateSignupForm();
        if (!payload) {
            showToast('Please fix highlighted signup fields.', 'warning');
            return;
        }

        try {
            const response = await fetch(`${API_BASE}/auth/register`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload)
            });
            const data = await response.json();
            if (!data.success) {
                showToast(data.error || 'Signup failed', 'error');
                return;
            }

            updateNavAuth(data.user);
            closeAuthModal();
            showToast('Account created! Redirecting...', 'success');
            let target = _redirectForRole(data.user.role);
            if (data.user.role === 'owner') {
                target = 'optimize.html?onboarding=1';
            }
            setTimeout(() => { window.location.href = target; }, 850);
        } catch (error) {
            showToast(`Signup failed: ${error.message}`, 'error');
        }
    });
    }

    checkAuthSession();
});