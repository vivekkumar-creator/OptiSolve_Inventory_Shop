const API_BASE = `${window.location.origin}/api`;

function setPanelState(toggle, panelBody, shouldExpand) {
    if (shouldExpand) {
        panelBody.classList.add('expanded');
        panelBody.style.maxHeight = `${panelBody.scrollHeight}px`;
        toggle.classList.add('expanded');
        toggle.setAttribute('aria-expanded', 'true');
    } else {
        panelBody.style.maxHeight = `${panelBody.scrollHeight}px`;
        requestAnimationFrame(() => {
            panelBody.style.maxHeight = '0px';
            panelBody.classList.remove('expanded');
        });
        toggle.classList.remove('expanded');
        toggle.setAttribute('aria-expanded', 'false');
    }
}

function initializeProfilePanels() {
    const toggles = document.querySelectorAll('.profile-panel-toggle');

    toggles.forEach((toggle) => {
        const targetId = toggle.getAttribute('data-target');
        const panelBody = targetId ? document.getElementById(targetId) : null;
        if (!panelBody) return;

        const isExpanded = toggle.classList.contains('expanded');
        setPanelState(toggle, panelBody, isExpanded);

        toggle.addEventListener('click', () => {
            const expanded = toggle.classList.contains('expanded');
            setPanelState(toggle, panelBody, !expanded);
        });
    });

    window.addEventListener('resize', () => {
        toggles.forEach((toggle) => {
            const targetId = toggle.getAttribute('data-target');
            const panelBody = targetId ? document.getElementById(targetId) : null;
            if (!panelBody) return;
            if (toggle.classList.contains('expanded')) {
                panelBody.style.maxHeight = `${panelBody.scrollHeight}px`;
            }
        });
    });
}

function formatDate(value) {
    if (!value) return '-';
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return String(value);
    return date.toLocaleString();
}

function showMessage(text, isError = false) {
    const messageEl = document.getElementById('profileMessage');
    if (!messageEl) return;
    messageEl.textContent = text;
    messageEl.style.color = isError ? '#dc2626' : '#059669';
}

function showTxnMessage(text, isError = false) {
    const messageEl = document.getElementById('profileTxnMessage');
    if (!messageEl) return;
    messageEl.textContent = text;
    messageEl.style.color = isError ? '#dc2626' : '#059669';
}

function showPanelMessage(elementId, text, isError = false) {
    const messageEl = document.getElementById(elementId);
    if (!messageEl) return;
    messageEl.textContent = text;
    messageEl.style.color = isError ? '#dc2626' : '#059669';
}

function formatCurrency(value) {
    const number = Number(value || 0);
    return `₹${number.toLocaleString('en-IN', { maximumFractionDigits: 2 })}`;
}

function fillProfile(profile) {
    document.getElementById('fullName').value = profile.full_name || '';
    document.getElementById('email').value = profile.email || '';
    document.getElementById('businessName').value = profile.business_name || '';
    document.getElementById('role').value = profile.role || '-';
    document.getElementById('status').value = Number(profile.is_active) === 1 ? 'Active' : 'Inactive';
    document.getElementById('createdAt').value = formatDate(profile.created_at);
    document.getElementById('lastLogin').value = formatDate(profile.last_login);
    const passwordChangedAt = document.getElementById('passwordChangedAt');
    if (passwordChangedAt) {
        passwordChangedAt.textContent = formatDate(profile.password_changed_at);
    }

    const notifyEmail = document.getElementById('notifyEmail');
    const notifyWhatsapp = document.getElementById('notifyWhatsapp');
    const whatsappNumber = document.getElementById('whatsappNumber');
    if (notifyEmail) notifyEmail.checked = Boolean(profile.notify_email);
    if (notifyWhatsapp) notifyWhatsapp.checked = Boolean(profile.notify_whatsapp);
    if (whatsappNumber) whatsappNumber.value = profile.whatsapp_number || '';
}

async function loadProfile() {
    try {
        const response = await fetch(`${API_BASE}/auth/profile`, { credentials: 'same-origin' });
        const data = await response.json();

        if (!response.ok || !data.success) {
            throw new Error(data.error || 'Failed to load profile');
        }

        fillProfile(data.profile);
        showMessage('');
    } catch (error) {
        showMessage(error.message || 'Failed to load profile', true);
    }
}

function renderTransactions(transactions) {
    const tbody = document.getElementById('profileTransactionsBody');
    if (!tbody) return;

    if (!transactions || transactions.length === 0) {
        tbody.innerHTML = '<tr><td colspan="7" style="padding:0.8rem; text-align:center; color:#64748b;">No recent transactions found</td></tr>';
        return;
    }

    tbody.innerHTML = transactions.map(tx => `
        <tr style="border-bottom:1px solid #e2e8f0;">
            <td style="padding:0.6rem;">${tx.transaction_type === 'sale' ? 'Sale' : 'Purchase'}</td>
            <td style="padding:0.6rem;">${tx.txn_date || '-'}</td>
            <td style="padding:0.6rem;">${tx.item_name || '-'}</td>
            <td style="padding:0.6rem; text-align:right;">${Number(tx.quantity || 0).toFixed(2)}</td>
            <td style="padding:0.6rem; text-align:right;">${formatCurrency(tx.unit_amount || 0)}</td>
            <td style="padding:0.6rem; text-align:right; font-weight:600;">${formatCurrency(tx.total_amount || 0)}</td>
            <td style="padding:0.6rem;">${tx.supplier || '-'}</td>
        </tr>
    `).join('');
}

async function loadProfileTransactions() {
    try {
        const response = await fetch(`${API_BASE}/profile/transactions/latest?limit=15`, { credentials: 'same-origin' });
        const data = await response.json();

        if (!response.ok || !data.success) {
            throw new Error(data.error || 'Failed to load transactions');
        }

        renderTransactions(data.transactions || []);

        const summary = data.summary || {};
        document.getElementById('salesMonthTotal').textContent = formatCurrency(summary.sales_total || 0);
        document.getElementById('purchasesMonthTotal').textContent = formatCurrency(summary.purchases_total || 0);
        document.getElementById('salesMonthCount').textContent = Number(summary.sales_count || 0).toString();
        document.getElementById('purchasesMonthCount').textContent = Number(summary.purchases_count || 0).toString();
        showTxnMessage('');
    } catch (error) {
        showTxnMessage(error.message || 'Failed to load profile transactions', true);
    }
}

function downloadMonthlyTransactions() {
    const monthInput = document.getElementById('downloadMonth');
    const selectedMonth = monthInput ? monthInput.value : '';
    const month = selectedMonth || new Date().toISOString().slice(0, 7);

    window.location.href = `${API_BASE}/profile/transactions/download?month=${encodeURIComponent(month)}`;
}

function renderInvoices(invoices) {
    const tbody = document.getElementById('invoiceTableBody');
    if (!tbody) return;

    if (!invoices || invoices.length === 0) {
        tbody.innerHTML = '<tr><td colspan="5" style="padding:0.75rem; text-align:center; color:#64748b;">No invoices available</td></tr>';
        return;
    }

    tbody.innerHTML = invoices.map(inv => `
        <tr style="border-bottom:1px solid #e2e8f0;">
            <td style="padding:0.6rem;">${inv.purchase_date || '-'}</td>
            <td style="padding:0.6rem;">${inv.plan_name || '-'}</td>
            <td style="padding:0.6rem;">${inv.billing_cycle || '-'}</td>
            <td style="padding:0.6rem; text-align:right;">${formatCurrency(inv.amount || 0)}</td>
            <td style="padding:0.6rem;">${inv.status || '-'}</td>
        </tr>
    `).join('');
}

function renderAvailablePlans(plans) {
    const tbody = document.getElementById('availablePlansBody');
    if (!tbody) return;

    if (!plans || plans.length === 0) {
        tbody.innerHTML = '<tr><td colspan="4" style="padding:0.75rem; text-align:center; color:#64748b;">No plans available right now</td></tr>';
        return;
    }

    tbody.innerHTML = plans.map(plan => `
        <tr style="border-bottom:1px solid #e2e8f0;">
            <td style="padding:0.6rem; font-weight:600;">${plan.plan_name || '-'}</td>
            <td style="padding:0.6rem; color:#475569;">${plan.description || '-'}</td>
            <td style="padding:0.6rem; text-align:right;">${formatCurrency(plan.monthly_amount || 0)}</td>
            <td style="padding:0.6rem; text-align:right;">${formatCurrency(plan.yearly_amount || 0)}</td>
        </tr>
    `).join('');
}

async function loadBillingInfo() {
    try {
        const response = await fetch(`${API_BASE}/profile/billing`, { credentials: 'same-origin' });
        const data = await response.json();
        if (!response.ok || !data.success) {
            throw new Error(data.error || 'Failed to load billing info');
        }

        const subscription = data.subscription || {};
        const trial = data.trial || {};
        document.getElementById('billingPlan').textContent = subscription.current_plan || 'Free Trial';
        document.getElementById('billingCycle').textContent = subscription.billing_cycle || '-';
        document.getElementById('billingAmount').textContent = formatCurrency(subscription.amount || 0);
        document.getElementById('billingNextDate').textContent = subscription.next_billing_date || '-';
        const trialStatusEl = document.getElementById('billingTrialStatus');
        if (trialStatusEl) {
            if (subscription.has_subscription) {
                trialStatusEl.textContent = 'Subscription active';
            } else if (trial.is_expired) {
                trialStatusEl.textContent = `Trial expired on ${trial.expires_at || '-'}`;
            } else {
                trialStatusEl.textContent = `${trial.days_left ?? 0} day(s) left${trial.expires_at ? ` (expires ${trial.expires_at})` : ''}`;
            }
        }
        renderAvailablePlans(data.available_plans || []);
        renderInvoices(data.invoices || []);
        showPanelMessage('billingMessage', '');
    } catch (error) {
        showPanelMessage('billingMessage', error.message || 'Failed to load billing details', true);
    }
}

async function changePassword(event) {
    event.preventDefault();
    const btn = document.getElementById('changePasswordBtn');
    btn.disabled = true;

    try {
        const payload = {
            current_password: document.getElementById('currentPassword').value,
            new_password: document.getElementById('newPassword').value,
            confirm_password: document.getElementById('confirmPassword').value
        };

        const response = await fetch(`${API_BASE}/auth/change-password`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            credentials: 'same-origin',
            body: JSON.stringify(payload)
        });
        const data = await response.json();
        if (!response.ok || !data.success) {
            throw new Error(data.error || 'Failed to change password');
        }

        showPanelMessage('passwordMessage', 'Password changed successfully');
        document.getElementById('passwordForm').reset();
        if (data.password_changed_at) {
            const passwordChangedAt = document.getElementById('passwordChangedAt');
            if (passwordChangedAt) passwordChangedAt.textContent = formatDate(data.password_changed_at);
        }
    } catch (error) {
        showPanelMessage('passwordMessage', error.message || 'Failed to change password', true);
    } finally {
        btn.disabled = false;
    }
}

async function saveNotifications(event) {
    event.preventDefault();
    const btn = document.getElementById('saveNotificationBtn');
    btn.disabled = true;

    try {
        const payload = {
            notify_email: document.getElementById('notifyEmail').checked,
            notify_whatsapp: document.getElementById('notifyWhatsapp').checked,
            whatsapp_number: document.getElementById('whatsappNumber').value.trim()
        };

        const response = await fetch(`${API_BASE}/profile/notifications`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            credentials: 'same-origin',
            body: JSON.stringify(payload)
        });
        const data = await response.json();
        if (!response.ok || !data.success) {
            throw new Error(data.error || 'Failed to update notification preferences');
        }

        if (data.profile) fillProfile(data.profile);
        showPanelMessage('notificationMessage', 'Notification preferences updated');
    } catch (error) {
        showPanelMessage('notificationMessage', error.message || 'Failed to update notifications', true);
    } finally {
        btn.disabled = false;
    }
}

function exportUserData() {
    window.location.href = `${API_BASE}/profile/data-export`;
    showPanelMessage('privacyMessage', 'Export started. Your download will begin shortly.');
}

async function deleteAccount(event) {
    event.preventDefault();

    if (!confirm('This will permanently delete your account and all data. Continue?')) {
        return;
    }

    const btn = document.getElementById('deleteAccountBtn');
    btn.disabled = true;

    try {
        const payload = {
            password: document.getElementById('deletePassword').value,
            confirm_text: document.getElementById('deleteConfirmText').value.trim()
        };

        const response = await fetch(`${API_BASE}/profile/delete-account`, {
            method: 'DELETE',
            headers: { 'Content-Type': 'application/json' },
            credentials: 'same-origin',
            body: JSON.stringify(payload)
        });
        const data = await response.json();
        if (!response.ok || !data.success) {
            throw new Error(data.error || 'Failed to delete account');
        }

        showPanelMessage('privacyMessage', 'Account deleted. Redirecting...');
        setTimeout(() => {
            window.location.href = 'index.html';
        }, 1000);
    } catch (error) {
        showPanelMessage('privacyMessage', error.message || 'Failed to delete account', true);
    } finally {
        btn.disabled = false;
    }
}

async function saveProfile(event) {
    event.preventDefault();

    const saveBtn = document.getElementById('saveBtn');
    saveBtn.disabled = true;

    const payload = {
        full_name: document.getElementById('fullName').value.trim(),
        email: document.getElementById('email').value.trim(),
        business_name: document.getElementById('businessName').value.trim()
    };

    try {
        const response = await fetch(`${API_BASE}/auth/profile`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            credentials: 'same-origin',
            body: JSON.stringify(payload)
        });

        const data = await response.json();
        if (!response.ok || !data.success) {
            throw new Error(data.error || 'Failed to update profile');
        }

        fillProfile(data.profile);
        showMessage('Profile updated successfully');
    } catch (error) {
        showMessage(error.message || 'Failed to update profile', true);
    } finally {
        saveBtn.disabled = false;
    }
}

document.addEventListener('DOMContentLoaded', () => {
    initializeProfilePanels();

    const defaultMonth = new Date().toISOString().slice(0, 7);
    const monthInput = document.getElementById('downloadMonth');
    if (monthInput) monthInput.value = defaultMonth;

    document.getElementById('profileForm').addEventListener('submit', saveProfile);
    document.getElementById('reloadBtn').addEventListener('click', loadProfile);
    document.getElementById('downloadMonthlyBtn').addEventListener('click', downloadMonthlyTransactions);
    document.getElementById('passwordForm').addEventListener('submit', changePassword);
    document.getElementById('notificationForm').addEventListener('submit', saveNotifications);
    document.getElementById('exportDataBtn').addEventListener('click', exportUserData);
    document.getElementById('deleteAccountForm').addEventListener('submit', deleteAccount);

    loadProfile();
    loadProfileTransactions();
    loadBillingInfo();
});
