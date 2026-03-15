const API_BASE = `${window.location.origin}/api`;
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

function startIndiaClock(fullName) {
    const nameEl = document.getElementById('navUserName');
    if (nameEl) nameEl.textContent = `🛡️ ${fullName}`;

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

function stopIndiaClock() {
    if (_indiaClockInterval) {
        clearInterval(_indiaClockInterval);
        _indiaClockInterval = null;
    }
}

// ─── Toast ────────────────────────────────────────────────────────────────────
function showToast(message, type = 'info') {
    let container = document.getElementById('toastContainer');
    if (!container) {
        container = document.createElement('div');
        container.id = 'toastContainer';
        container.className = 'toast-container';
        document.body.appendChild(container);
    }
    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;
    toast.textContent = message;
    container.appendChild(toast);
    requestAnimationFrame(() => toast.classList.add('show'));
    setTimeout(() => {
        toast.classList.remove('show');
        setTimeout(() => toast.remove(), 250);
    }, 3500);
}

// ─── Auth Guard (admin only) ──────────────────────────────────────────────────
let _currentUser = null;

async function guardAdmin() {
    try {
        const res = await fetch(`${API_BASE}/auth/me`);
        if (!res.ok) { window.location.href = 'index.html'; return; }
        const data = await res.json();
        if (!data.success || !data.authenticated) {
            window.location.href = 'index.html';
            return;
        }
        if (data.user.role !== 'admin') {
            // Non-admin users go to the dashboard
            window.location.href = 'optimize.html';
            return;
        }
        _currentUser = data.user;

        startIndiaClock(data.user.full_name);
    } catch {
        window.location.href = 'index.html';
    }
}

// ─── Helpers ─────────────────────────────────────────────────────────────────
function formatDate(dateStr) {
    if (!dateStr) return '—';
    const d = new Date(dateStr);
    return isNaN(d) ? dateStr : d.toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' });
}

function roleBadge(role) {
    const map = { admin: 'role-admin', owner: 'role-owner', staff: 'role-staff' };
    const cls = map[role] || 'role-owner';
    return `<span class="role-badge ${cls}">${role}</span>`;
}

function statusBadge(isActive) {
    return isActive
        ? `<span class="status-badge status-active">Active</span>`
        : `<span class="status-badge status-inactive">Inactive</span>`;
}

function formatCurrency(amount) {
    const numeric = Number(amount || 0);
    return `₹${numeric.toLocaleString('en-IN', { maximumFractionDigits: 2 })}`;
}

function showPlansMessage(text, isError = false) {
    const el = document.getElementById('plansMessage');
    if (!el) return;
    el.textContent = text;
    el.style.color = isError ? '#dc2626' : '#059669';
}

function renderPlans(plans) {
    const tbody = document.getElementById('subscriptionPlansBody');
    if (!tbody) return;

    if (!plans || plans.length === 0) {
        tbody.innerHTML = '<tr><td colspan="8" class="table-loading">No plans configured.</td></tr>';
        return;
    }

    tbody.innerHTML = plans.map((plan) => `
        <tr>
            <td><input data-field="plan_code" value="${plan.plan_code || ''}" style="width:120px; padding:0.35rem; border:1px solid #cbd5e1; border-radius:6px;"></td>
            <td><input data-field="plan_name" value="${plan.plan_name || ''}" style="width:180px; padding:0.35rem; border:1px solid #cbd5e1; border-radius:6px;"></td>
            <td><input data-field="description" value="${plan.description || ''}" style="width:220px; padding:0.35rem; border:1px solid #cbd5e1; border-radius:6px;"></td>
            <td><input data-field="monthly_amount" type="number" min="0" step="0.01" value="${Number(plan.monthly_amount || 0)}" style="width:110px; padding:0.35rem; border:1px solid #cbd5e1; border-radius:6px;"></td>
            <td><input data-field="yearly_amount" type="number" min="0" step="0.01" value="${Number(plan.yearly_amount || 0)}" style="width:110px; padding:0.35rem; border:1px solid #cbd5e1; border-radius:6px;"></td>
            <td><input data-field="currency" value="${plan.currency || 'INR'}" style="width:80px; padding:0.35rem; border:1px solid #cbd5e1; border-radius:6px;"></td>
            <td><input data-field="sort_order" type="number" min="0" step="1" value="${Number(plan.sort_order || 0)}" style="width:70px; padding:0.35rem; border:1px solid #cbd5e1; border-radius:6px;"></td>
            <td style="text-align:center;"><input data-field="is_active" type="checkbox" ${Number(plan.is_active) === 1 ? 'checked' : ''}></td>
        </tr>
    `).join('');
}

async function loadSubscriptionPlans() {
    const tbody = document.getElementById('subscriptionPlansBody');
    if (!tbody) return;
    try {
        tbody.innerHTML = '<tr><td colspan="8" class="table-loading">Loading plans...</td></tr>';
        const res = await fetch(`${API_BASE}/admin/subscription-plans`);
        const data = await res.json();
        if (!data.success) {
            tbody.innerHTML = `<tr><td colspan="8" class="table-loading">Error: ${data.error || 'Failed to load plans'}</td></tr>`;
            return;
        }
        renderPlans(data.plans || []);
        showPlansMessage('');
    } catch (e) {
        tbody.innerHTML = `<tr><td colspan="8" class="table-loading">Failed to load plans: ${e.message}</td></tr>`;
    }
}

async function saveSubscriptionPlans() {
    const tbody = document.getElementById('subscriptionPlansBody');
    if (!tbody) return;
    const rows = Array.from(tbody.querySelectorAll('tr'));
    const plans = rows.map((row, idx) => {
        const get = (field) => row.querySelector(`[data-field="${field}"]`);
        return {
            plan_code: (get('plan_code')?.value || '').trim().toLowerCase(),
            plan_name: (get('plan_name')?.value || '').trim(),
            description: (get('description')?.value || '').trim(),
            monthly_amount: Number(get('monthly_amount')?.value || 0),
            yearly_amount: Number(get('yearly_amount')?.value || 0),
            currency: (get('currency')?.value || 'INR').trim().toUpperCase(),
            sort_order: Number(get('sort_order')?.value || idx + 1),
            is_active: Boolean(get('is_active')?.checked)
        };
    }).filter(p => p.plan_code && p.plan_name);

    if (!plans.length) {
        showPlansMessage('At least one plan with code and name is required.', true);
        return;
    }

    try {
        const res = await fetch(`${API_BASE}/admin/subscription-plans`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ plans })
        });
        const data = await res.json();
        if (!data.success) {
            throw new Error(data.error || 'Failed to save plans');
        }
        renderPlans(data.plans || plans);
        showPlansMessage('Subscription plans saved successfully.');
    } catch (e) {
        showPlansMessage(e.message || 'Failed to save plans', true);
    }
}

async function loadErrorLogs() {
    const outputEl = document.getElementById('errorLogsOutput');
    const metaEl = document.getElementById('errorLogMeta');
    const typeEl = document.getElementById('errorLogType');
    const linesEl = document.getElementById('errorLogLines');

    if (!outputEl || !metaEl || !typeEl || !linesEl) return;

    const type = typeEl.value || 'stderr';
    const lines = linesEl.value || '200';

    outputEl.textContent = 'Loading logs...';
    metaEl.textContent = 'Fetching latest logs...';

    try {
        const res = await fetch(`${API_BASE}/admin/error-logs?type=${encodeURIComponent(type)}&lines=${encodeURIComponent(lines)}`);
        const data = await res.json();
        if (!data.success) {
            outputEl.textContent = data.error || 'Failed to load logs';
            metaEl.textContent = 'Unable to load logs';
            return;
        }

        metaEl.textContent = `File: ${data.file} • Lines: ${data.line_count} • Updated: ${formatDate(data.updated_at)}`;
        outputEl.textContent = (data.lines && data.lines.length)
            ? data.lines.join('\n')
            : 'No log lines available.';
    } catch (e) {
        outputEl.textContent = `Failed to load logs: ${e.message}`;
        metaEl.textContent = 'Error while fetching logs';
    }
}

// ─── Load Stats ───────────────────────────────────────────────────────────────
async function loadStats() {
    try {
        const res = await fetch(`${API_BASE}/admin/stats`);
        const data = await res.json();
        if (!data.success) return;
        const s = data.stats;
        document.getElementById('statTotal').textContent    = s.total_users;
        document.getElementById('statActive').textContent   = s.active_users;
        document.getElementById('statInactive').textContent = s.inactive_users;
        document.getElementById('statOwners').textContent   = s.by_role.owner;
        document.getElementById('statStaff').textContent    = s.by_role.staff;
    } catch (e) {
        console.error('Stats load failed:', e);
    }
}

// ─── Load Users Table ─────────────────────────────────────────────────────────
async function loadUsers() {
    const tbody = document.getElementById('usersTableBody');
    tbody.innerHTML = '<tr><td colspan="9" class="table-loading">Loading…</td></tr>';

    try {
        const res = await fetch(`${API_BASE}/admin/users`);
        const data = await res.json();
        if (!data.success) {
            tbody.innerHTML = `<tr><td colspan="9" class="table-loading">Error: ${data.error}</td></tr>`;
            return;
        }

        if (!data.users.length) {
            tbody.innerHTML = '<tr><td colspan="9" class="table-loading">No users found.</td></tr>';
            return;
        }

        tbody.innerHTML = data.users.map((u, idx) => {
            const isSelf = _currentUser && _currentUser.user_id === u.user_id;
            const isActive = parseInt(u.is_active) === 1;

            const toggleBtn = isSelf ? '' : isActive
                ? `<button class="btn-action btn-disable" onclick="toggleStatus(${u.user_id}, false)">Disable</button>`
                : `<button class="btn-action btn-enable"  onclick="toggleStatus(${u.user_id}, true)">Enable</button>`;

            const roleSelect = isSelf
                ? roleBadge(u.role)
                : `<select class="role-select" onchange="changeRole(${u.user_id}, this.value)">
                    <option value="owner" ${u.role === 'owner' ? 'selected' : ''}>Owner</option>
                    <option value="staff" ${u.role === 'staff' ? 'selected' : ''}>Staff</option>
                    <option value="admin" ${u.role === 'admin' ? 'selected' : ''}>Admin</option>
                </select>`;

            return `<tr>
                <td>${idx + 1}</td>
                <td><strong>${u.full_name}</strong>${isSelf ? ' <em style="color:#667eea;font-size:0.78rem">(you)</em>' : ''}</td>
                <td>${u.email}</td>
                <td>${u.business_name || '—'}</td>
                <td>${roleSelect}</td>
                <td>${statusBadge(isActive)}</td>
                <td>${formatDate(u.last_login)}</td>
                <td>${formatDate(u.created_at)}</td>
                <td><div class="action-group">${toggleBtn}</div></td>
            </tr>`;
        }).join('');

    } catch (e) {
        tbody.innerHTML = `<tr><td colspan="9" class="table-loading">Failed to load users: ${e.message}</td></tr>`;
    }
}

// ─── Load Admin Insights (Trends + Purchases + Finance) ─────────────────────
async function loadInsights() {
    try {
        const res = await fetch(`${API_BASE}/admin/insights?days=30`);
        const data = await res.json();
        if (!data.success) {
            showToast(data.error || 'Could not load admin insights', 'error');
            return;
        }

        const insights = data.insights;
        document.getElementById('finSales').textContent = formatCurrency(insights.total_sales);
        document.getElementById('finPurchases').textContent = formatCurrency(insights.total_purchases);
        document.getElementById('finNet').textContent = formatCurrency(insights.gross_margin);

        const appFinance = insights.app_purchase_finance || {
            total_revenue: 0,
            purchase_count: 0,
            recent_purchases: []
        };
        document.getElementById('appRevenue').textContent = formatCurrency(appFinance.total_revenue || 0);
        document.getElementById('appPurchasesCount').textContent = appFinance.purchase_count || 0;

        const topSellingBody = document.getElementById('topSellingBody');
        if (!insights.top_selling.length) {
            topSellingBody.innerHTML = '<tr><td colspan="3" class="table-loading">No sales trend data found.</td></tr>';
        } else {
            topSellingBody.innerHTML = insights.top_selling.map(row => `
                <tr>
                    <td>${row.item_name}</td>
                    <td>${row.quantity_sold}</td>
                    <td>${formatCurrency(row.sales_amount)}</td>
                </tr>
            `).join('');
        }

        const topPurchasedBody = document.getElementById('topPurchasedBody');
        if (!insights.top_purchased.length) {
            topPurchasedBody.innerHTML = '<tr><td colspan="3" class="table-loading">No purchase data found.</td></tr>';
        } else {
            topPurchasedBody.innerHTML = insights.top_purchased.map(row => `
                <tr>
                    <td>${row.item_name}</td>
                    <td>${row.quantity_purchased}</td>
                    <td>${formatCurrency(row.purchase_amount)}</td>
                </tr>
            `).join('');
        }

        const dailyFinanceBody = document.getElementById('dailyFinanceBody');
        if (!insights.daily_finance.length) {
            dailyFinanceBody.innerHTML = '<tr><td colspan="4" class="table-loading">No finance trend data available.</td></tr>';
        } else {
            dailyFinanceBody.innerHTML = insights.daily_finance.map(row => {
                const netClass = row.net >= 0 ? 'style="color:#15803d;font-weight:700;"' : 'style="color:#b91c1c;font-weight:700;"';
                return `
                    <tr>
                        <td>${formatDate(row.day)}</td>
                        <td>${formatCurrency(row.sales_total)}</td>
                        <td>${formatCurrency(row.purchase_total)}</td>
                        <td ${netClass}>${formatCurrency(row.net)}</td>
                    </tr>
                `;
            }).join('');
        }

        const appPurchasesBody = document.getElementById('appPurchasesBody');
        if (!appFinance.recent_purchases || !appFinance.recent_purchases.length) {
            appPurchasesBody.innerHTML = '<tr><td colspan="6" class="table-loading">No app purchases recorded yet.</td></tr>';
        } else {
            appPurchasesBody.innerHTML = appFinance.recent_purchases.map(row => `
                <tr>
                    <td>${formatDate(row.purchase_date)}</td>
                    <td>${row.user_email || '—'}</td>
                    <td>${row.plan_name}</td>
                    <td style="text-transform:capitalize;">${row.billing_cycle}</td>
                    <td>${formatCurrency(row.amount)}</td>
                    <td>${row.status}</td>
                </tr>
            `).join('');
        }
    } catch (e) {
        showToast(`Failed to load insights: ${e.message}`, 'error');
    }
}

// ─── Toggle Active Status ─────────────────────────────────────────────────────
async function toggleStatus(userId, isActive) {
    try {
        const res = await fetch(`${API_BASE}/admin/users/${userId}/status`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ is_active: isActive })
        });
        const data = await res.json();
        if (!data.success) {
            showToast(data.error || 'Failed to update status', 'error');
            return;
        }
        showToast(`User ${isActive ? 'enabled' : 'disabled'} successfully.`, 'success');
        loadUsers();
        loadStats();
    } catch (e) {
        showToast(`Error: ${e.message}`, 'error');
    }
}

// ─── Change Role ──────────────────────────────────────────────────────────────
async function changeRole(userId, role) {
    try {
        const res = await fetch(`${API_BASE}/admin/users/${userId}/role`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ role })
        });
        const data = await res.json();
        if (!data.success) {
            showToast(data.error || 'Failed to change role', 'error');
            loadUsers(); // revert select
            return;
        }
        showToast(`Role changed to "${role}".`, 'success');
        loadStats();
    } catch (e) {
        showToast(`Error: ${e.message}`, 'error');
    }
}

// ─── Phase 0 Blueprint (System Settings) ──────────────────────────────────────
let _currentBlueprint = null;

async function loadPhase0Blueprint() {
    try {
        const res = await fetch(`${API_BASE}/admin/phase0-blueprint`);
        const data = await res.json();
        if (!data.success) {
            showToast('Failed to load system settings', 'error');
            return;
        }
        _currentBlueprint = data.blueprint;
        
        // Populate settings form
        const { settings } = data.blueprint;
        if (settings['business']) {
            for (const [key, val] of Object.entries(settings['business'])) {
                const input = document.getElementById(`business_${key}`);
                if (input) input.value = (val || '').toString();
            }
        }
        if (settings['billing']) {
            for (const [key, val] of Object.entries(settings['billing'])) {
                const input = document.getElementById(`billing_${key}`);
                if (input) {
                    if (input.type === 'checkbox') {
                        input.checked = Boolean(val);
                    } else {
                        input.value = (val || '').toString();
                    }
                }
            }
        }
        if (settings['gst']) {
            for (const [key, val] of Object.entries(settings['gst'])) {
                const input = document.getElementById(`gst_${key}`);
                if (input) {
                    if (input.type === 'checkbox') {
                        input.checked = Boolean(val);
                    } else if (key === 'tax_slabs' && Array.isArray(val)) {
                        input.value = val.join(',');
                    } else {
                        input.value = (val || '').toString();
                    }
                }
            }
        }
        if (settings['compliance']) {
            for (const [key, val] of Object.entries(settings['compliance'])) {
                const input = document.getElementById(`compliance_${key}`);
                if (input) input.checked = Boolean(val);
            }
        }
        
        // Render permissions grid
        renderPermissionsMatrix(data.blueprint.permissions, data.blueprint.roles);
    } catch (err) {
        console.error('Error loading blueprint:', err);
        showToast('Error loading system settings', 'error');
    }
}

function renderPermissionsMatrix(permissions, roles) {
    const grid = document.getElementById('permissionsGrid');
    if (!grid) return;
    
    grid.innerHTML = '';
    const allPermissions = [
        'masters.manage', 'billing.create', 'billing.edit', 'returns.process',
        'reports.view', 'settings.manage', 'users.manage'
    ];
    
    for (const role of (roles || ['admin', 'owner', 'staff'])) {
        const rolePerms = permissions[role] || {};
        const card = document.createElement('div');
        card.style.cssText = 'border:1px solid #e2e8f0; border-radius:6px; padding:0.9rem;';
        
        let html = `<h4 style=\"margin:0 0 0.6rem 0;\">${role.toUpperCase()}</h4>`;
        for (const perm of allPermissions) {
            const checkId = `perm_${role}_${perm}`;
            const isAllowed = Boolean(rolePerms[perm]);
            html += `
                <div style=\"display:flex; align-items:center; gap:0.5rem; margin-bottom:0.4rem;\">
                    <input type=\"checkbox\" id=\"${checkId}\" ${isAllowed ? 'checked' : ''} class=\"form-checkbox\" data-role=\"${role}\" data-permission=\"${perm}\">
                    <label style=\"margin:0; cursor:pointer;\" for=\"${checkId}\">${perm}</label>
                </div>
            `;
        }
        card.innerHTML = html;
        grid.appendChild(card);
    }
}

async function savePhase0Blueprint() {
    const settings = {
        business: {},
        billing: {},
        gst: {},
        compliance: {}
    };
    
    // Collect business settings
    const businessFields = ['legal_name', 'display_name', 'gstin', 'drug_license_no', 'fssai_no', 'state_code', 'phone', 'email', 'address'];
    for (const field of businessFields) {
        const input = document.getElementById(`business_${field}`);
        if (input) settings.business[field] = input.value.trim();
    }
    
    // Collect billing settings
    const billingFields = ['invoice_prefix', 'invoice_start_number', 'invoice_number_padding', 'invoice_reset', 'default_payment_mode'];
    for (const field of billingFields) {
        const input = document.getElementById(`billing_${field}`);
        if (input) {
            if (input.type === 'number') {
                settings.billing[field] = parseInt(input.value) || 0;
            } else {
                settings.billing[field] = input.value.trim();
            }
        }
    }
    settings.billing['allow_credit_sales'] = document.getElementById('billing_allow_credit_sales')?.checked || false;
    
    // Collect GST settings
    const gstTaxSlabs = document.getElementById('gst_tax_slabs')?.value.trim() || '0,5,12,18';
    settings.gst['default_mode'] = document.getElementById('gst_default_mode')?.value || 'intra_state';
    settings.gst['prices_include_tax'] = document.getElementById('gst_prices_include_tax')?.checked || false;
    settings.gst['rounding_mode'] = document.getElementById('gst_rounding_mode')?.value || 'nearest_rupee';
    settings.gst['tax_slabs'] = gstTaxSlabs.split(',').map(x => parseInt(x.trim())).filter(x => !isNaN(x));
    
    // Collect compliance settings
    const complianceFields = ['track_schedule_h', 'track_schedule_h1', 'track_schedule_x', 'enable_narcotics_register', 'allow_expired_sale'];
    for (const field of complianceFields) {
        const input = document.getElementById(`compliance_${field}`);
        if (input) settings.compliance[field] = input.checked;
    }
    
    // Collect permissions
    const permissions = {};
    const permCheckboxes = document.querySelectorAll('[data-role][data-permission]');
    for (const checkbox of permCheckboxes) {
        const role = checkbox.dataset.role;
        const perm = checkbox.dataset.permission;
        if (!permissions[role]) permissions[role] = {};
        permissions[role][perm] = checkbox.checked;
    }
    
    try {
        const messageEl = document.getElementById('phase0Message');
        messageEl.textContent = 'Saving...';
        messageEl.style.color = '#3b82f6';
        
        const res = await fetch(`${API_BASE}/admin/phase0-blueprint`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ settings, permissions })
        });
        
        const result = await res.json();
        if (result.success) {
            messageEl.textContent = '✅ System settings saved successfully';
            messageEl.style.color = '#10b981';
            _currentBlueprint = result.blueprint;
            showToast('System settings saved', 'success');
            setTimeout(() => { messageEl.textContent = ''; }, 3000);
        } else {
            messageEl.textContent = '❌ ' + (result.error || 'Failed to save');
            messageEl.style.color = '#ef4444';
        }
    } catch (err) {
        console.error('Error saving blueprint:', err);
        const messageEl = document.getElementById('phase0Message');
        messageEl.textContent = '❌ Error saving settings';
        messageEl.style.color = '#ef4444';
        showToast('Error saving system settings', 'error');
    }
}

function initSettingTabs() {
    const buttons = document.querySelectorAll('.btn-setting-tab');
    buttons.forEach(btn => {
        btn.addEventListener('click', () => {
            const category = btn.dataset.category;
            buttons.forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            document.querySelectorAll('.setting-category').forEach(cat => {
                cat.style.display = cat.id === `category-${category}` ? 'block' : 'none';
            });
        });
    });
}

// ─── Tab Switching ────────────────────────────────────────────────────────────
function initTabs() {
    const navLinks = document.querySelectorAll('.nav-links .nav-link[data-tab]');
    navLinks.forEach(link => {
        link.addEventListener('click', e => {
            e.preventDefault();
            const targetId = link.dataset.tab;
            // Update active nav link
            navLinks.forEach(l => l.classList.remove('active'));
            link.classList.add('active');
            // Show target section, hide others
            document.querySelectorAll('.admin-section').forEach(sec => {
                sec.classList.toggle('active', sec.id === targetId);
            });
        });
    });
}

// ─── Init ─────────────────────────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', async function () {
    await guardAdmin();

    initTabs();
    initSettingTabs();
    
    const logoutBtn = document.getElementById('navLogoutBtn');
    if (logoutBtn) {
        logoutBtn.addEventListener('click', async () => {
            await fetch(`${API_BASE}/auth/logout`, { method: 'POST' });
            stopIndiaClock();
            window.location.href = 'index.html';
        });
    }

    // Refresh button
    document.getElementById('refreshBtn').addEventListener('click', () => {
        loadStats();
        loadUsers();
        loadInsights();
    });

    const refreshErrorLogsBtn = document.getElementById('refreshErrorLogsBtn');
    const errorLogType = document.getElementById('errorLogType');
    const errorLogLines = document.getElementById('errorLogLines');
    if (refreshErrorLogsBtn) refreshErrorLogsBtn.addEventListener('click', loadErrorLogs);
    if (errorLogType) errorLogType.addEventListener('change', loadErrorLogs);
    if (errorLogLines) errorLogLines.addEventListener('change', loadErrorLogs);

    const savePlansBtn = document.getElementById('savePlansBtn');
    if (savePlansBtn) savePlansBtn.addEventListener('click', saveSubscriptionPlans);

    const savePhase0Btn = document.getElementById('savePhase0Btn');
    const resetPhase0Btn = document.getElementById('resetPhase0Btn');
    if (savePhase0Btn) savePhase0Btn.addEventListener('click', savePhase0Blueprint);
    if (resetPhase0Btn) resetPhase0Btn.addEventListener('click', loadPhase0Blueprint);

    loadStats();
    loadUsers();
    loadInsights();
    loadSubscriptionPlans();
    loadPhase0Blueprint();
    loadErrorLogs();
});
