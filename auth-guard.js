const AUTH_API_BASE = `${window.location.origin}/api`;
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

function ensureIndiaClock() {
    let clockEl = document.getElementById('indiaClock');
    if (!clockEl) {
        clockEl = document.createElement('div');
        clockEl.id = 'indiaClock';
        clockEl.style.cssText = 'position:fixed;bottom:1.1rem;right:1.2rem;z-index:9999;background:rgba(30,30,60,0.82);color:#fff;font-size:0.82rem;font-weight:600;padding:0.45rem 0.85rem;border-radius:8px;backdrop-filter:blur(6px);-webkit-backdrop-filter:blur(6px);box-shadow:0 2px 10px rgba(0,0,0,0.25);white-space:nowrap;letter-spacing:0.01em;pointer-events:none;';
        document.body.appendChild(clockEl);
    }

    const render = () => {
        clockEl.textContent = `🇮🇳 ${formatIndiaTime()} IST`;
    };

    render();
    if (_indiaClockInterval) clearInterval(_indiaClockInterval);
    _indiaClockInterval = setInterval(render, 1000);
}

async function enforceAuth() {
    try {
        const response = await fetch(`${AUTH_API_BASE}/auth/me`, { credentials: 'same-origin' });

        // Only redirect to login on a definitive "not authenticated" — not on server errors
        if (response.status === 401 || response.status === 403) {
            window.location.href = 'index.html';
            return;
        }
        if (!response.ok) {
            // Server error or restart — don't log the user out
            return;
        }

        const data = await response.json();
        if (!data.success || !data.authenticated) {
            window.location.href = 'index.html';
            return;
        }

        const user = data.user;
        const path = window.location.pathname;

        // Admin should stay on admin panel, but allow profile and overview access
        if (!path.includes('admin.html') && !path.includes('profile.html') && !path.includes('overview.html') && user.role === 'admin') {
            window.location.href = 'admin.html';
            return;
        }

        // Staff cannot access the Optimize Inventory page
        if (path.includes('optimize.html') && user.role === 'staff') {
            window.location.href = 'dashboard.html';
            return;
        }

        window._currentUser = user;
        injectUserControls(user);
    } catch (error) {
        // Network error (server restarting, offline) — do NOT redirect, just skip
        console.warn('Auth guard: network error, keeping current page.');
    }
}

function injectUserControls(user) {
    const navLinks = document.querySelector('.nav-links');
    if (!navLinks) return;
    if (document.getElementById('navUserBadge')) {
        ensureIndiaClock();
        return;
    }

    const existingAdminLink = document.getElementById('navAdminLink');

    // Admin shortcut link (only for admins)
    if (user.role === 'admin' && !window.location.pathname.includes('admin.html')) {
        if (existingAdminLink) {
            existingAdminLink.style.display = '';
            existingAdminLink.style.fontWeight = '700';
        } else {
            const adminLink = document.createElement('a');
            adminLink.href = 'admin.html';
            adminLink.className = 'nav-link';
            adminLink.textContent = '🛡️ Admin';
            adminLink.style.fontWeight = '700';
            navLinks.appendChild(adminLink);
        }
    } else if (existingAdminLink) {
        existingAdminLink.style.display = 'none';
    }

    const roleIcons = { admin: '🛡️', owner: '🏪', staff: '👤' };
    const icon = roleIcons[user.role] || '👤';

    const userBadge = document.createElement('a');
    userBadge.id = 'navUserBadge';
    userBadge.textContent = `${icon} ${user.full_name}`;
    userBadge.href = 'profile.html';
    userBadge.style.cssText = 'color:rgba(255,255,255,0.9);padding:0.5rem 0.75rem;font-size:0.9rem;text-decoration:none;border-radius:6px;transition:all 0.2s;';
    userBadge.onmouseover = () => userBadge.style.background = 'rgba(255,255,255,0.1)';
    userBadge.onmouseout = () => userBadge.style.background = 'transparent';

    const logoutBtn = document.createElement('button');
    logoutBtn.type = 'button';
    logoutBtn.textContent = 'Logout';
    logoutBtn.style.cssText = 'border:1.5px solid rgba(255,255,255,0.5);background:rgba(255,255,255,0.15);color:white;padding:0.4rem 0.85rem;border-radius:6px;font-size:0.85rem;font-weight:600;cursor:pointer;';

    logoutBtn.addEventListener('click', async () => {
        await fetch(`${AUTH_API_BASE}/auth/logout`, { method: 'POST' });
        if (_indiaClockInterval) {
            clearInterval(_indiaClockInterval);
            _indiaClockInterval = null;
        }
        window.location.href = 'index.html';
    });

    navLinks.appendChild(userBadge);
    navLinks.appendChild(logoutBtn);
    ensureIndiaClock();
}

document.addEventListener('DOMContentLoaded', enforceAuth);
