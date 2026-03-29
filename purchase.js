// Phase 3 Purchase & GRN Management
// This file handles all JavaScript logic for purchase orders, GRN, and supplier rates

var BASE_URL = window.location.origin;
var suppliers = [];
var items = [];
var poItems = [];
var grnItems = [];

function notifyPurchase(message) {
    if (typeof window.showToast === 'function') {
        window.showToast(message);
        return;
    }
    alert(message);
}

function setTableState(tbodyId, colspan, message) {
    const tbody = document.getElementById(tbodyId);
    if (!tbody) return;
    tbody.innerHTML = `<tr><td colspan="${colspan}" style="text-align: center; color: #999;">${message}</td></tr>`;
}

function setButtonLoading(button, isLoading, loadingText, defaultText) {
    if (!button) return;
    button.disabled = isLoading;
    button.style.opacity = isLoading ? '0.7' : '1';
    button.style.cursor = isLoading ? 'not-allowed' : 'pointer';
    button.textContent = isLoading ? loadingText : defaultText;
}

// Initialize on page load
document.addEventListener('DOMContentLoaded', function() {
    const poDateInput = document.getElementById('poDate');
    const grnDateInput = document.getElementById('grnDate');
    const rateDateInput = document.getElementById('rateEffectiveFrom');
    if (poDateInput) poDateInput.valueAsDate = new Date();
    if (grnDateInput) grnDateInput.valueAsDate = new Date();
    if (rateDateInput) rateDateInput.valueAsDate = new Date();
    
    loadSuppliers();
    loadItems();
    loadPurchaseOrders();
    loadGRNs();
    loadSupplierRates();
});

// ==================== TAB MANAGEMENT ====================
function switchPurchaseStandaloneTab(event, tabName) {
    // Hide all tab contents
    const contents = document.querySelectorAll('.tab-content');
    contents.forEach(content => content.classList.remove('active'));
    
    // Remove active class from all buttons
    const buttons = document.querySelectorAll('.tab-button');
    buttons.forEach(button => button.classList.remove('active'));
    
    // Show active tab and button
    document.getElementById(tabName).classList.add('active');
    event.target.classList.add('active');
}

if (typeof window.switchTab !== 'function') {
    window.switchTab = switchPurchaseStandaloneTab;
}

// ==================== LOAD DATA ====================
async function loadSuppliers() {
    try {
        const response = await fetch(`${BASE_URL}/api/suppliers`, {
            credentials: 'include'
        });
        const data = await response.json();
        suppliers = data.suppliers || [];
        
        // Populate supplier dropdowns
        updateSupplierDropdowns();
    } catch (error) {
        console.error('Error loading suppliers:', error);
        notifyPurchase('Unable to load suppliers. Please refresh and try again.');
    }
}

async function loadItems() {
    try {
        const response = await fetch(`${BASE_URL}/api/inventory`, {
            credentials: 'include'
        });
        const data = await response.json();
        items = data.items || [];
        
        updateItemDropdowns();
    } catch (error) {
        console.error('Error loading items:', error);
        notifyPurchase('Unable to load items. Please refresh and try again.');
    }
}

async function loadPurchaseOrders() {
    setTableState('poListTable', 6, 'Loading purchase orders...');
    try {
        const response = await fetch(`${BASE_URL}/api/purchase/po-list`, {
            credentials: 'include'
        });
        const data = await response.json();
        
        const tbody = document.getElementById('poListTable');
        if (data.purchase_orders && data.purchase_orders.length > 0) {
            tbody.innerHTML = data.purchase_orders.map(po => `
                <tr>
                    <td>${po.po_number}</td>
                    <td>${po.supplier_name || 'N/A'}</td>
                    <td>${formatDate(po.po_date)}</td>
                    <td>₹${formatCurrency(po.total_amount)}</td>
                    <td><span class="status-badge status-${po.status}">${po.status.toUpperCase()}</span></td>
                    <td>
                        <button onclick="viewPO(${po.po_id})" class="btn-small" style="background-color: #007bff; color: white;">View</button>
                        ${po.status === 'draft' ? `<button onclick="approvePO(${po.po_id})" class="btn-small" style="background-color: #28a745; color: white;">Approve</button>` : ''}
                    </td>
                </tr>
            `).join('');
        } else {
            tbody.innerHTML = '<tr><td colspan="6" style="text-align: center; color: #999;">No purchase orders yet</td></tr>';
        }
    } catch (error) {
        console.error('Error loading POs:', error);
        setTableState('poListTable', 6, 'Error loading purchase orders');
    }
}

async function loadGRNs() {
    setTableState('grnListTable', 6, 'Loading GRNs...');
    try {
        const response = await fetch(`${BASE_URL}/api/purchase/grn-list`, {
            credentials: 'include'
        });
        const data = await response.json();
        
        const tbody = document.getElementById('grnListTable');
        if (data.grns && data.grns.length > 0) {
            tbody.innerHTML = data.grns.map(grn => `
                <tr>
                    <td>${grn.grn_number}</td>
                    <td>${grn.supplier_name || 'N/A'}</td>
                    <td>${formatDate(grn.grn_date)}</td>
                    <td>₹${formatCurrency(grn.total_amount)}</td>
                    <td><span class="status-badge status-${grn.status}">${grn.status.toUpperCase()}</span></td>
                    <td>
                        <button onclick="viewGRN(${grn.grn_id})" class="btn-small" style="background-color: #007bff; color: white;">View</button>
                        ${grn.status === 'draft' ? `<button onclick="finalizeGRN(${grn.grn_id})" class="btn-small" style="background-color: #28a745; color: white;">Finalize</button>` : ''}
                    </td>
                </tr>
            `).join('');
        } else {
            tbody.innerHTML = '<tr><td colspan="6" style="text-align: center; color: #999;">No GRNs yet</td></tr>';
        }
    } catch (error) {
        console.error('Error loading GRNs:', error);
        setTableState('grnListTable', 6, 'Error loading GRNs');
    }
}

async function loadSupplierRates() {
    try {
        if (suppliers.length === 0) return;
        
        const supplierId = suppliers[0]?.supplier_id;
        if (!supplierId) return;
        
        const response = await fetch(`${BASE_URL}/api/purchase/supplier-rates/${supplierId}`, {
            credentials: 'include'
        });
        const data = await response.json();
        
        const container = document.getElementById('ratesContainer');
        if (data.rates && data.rates.length > 0) {
            container.innerHTML = `
                <table class="table">
                    <thead>
                        <tr>
                            <th>Supplier</th>
                            <th>Item</th>
                            <th>Unit Cost</th>
                            <th>Min Qty</th>
                            <th>Discount %</th>
                            <th>Effective From</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${data.rates.map(rate => `
                            <tr>
                                <td>${suppliers.find(s => s.supplier_id === rate.supplier_id)?.name || 'N/A'}</td>
                                <td>${rate.item_name || 'N/A'}</td>
                                <td>₹${formatCurrency(rate.unit_cost)}</td>
                                <td>${rate.min_order_qty || 0}</td>
                                <td>${rate.discount_pct || 0}%</td>
                                <td>${formatDate(rate.effective_from)}</td>
                            </tr>
                        `).join('')}
                    </tbody>
                </table>
            `;
        } else {
            container.innerHTML = '<p style="color: #999; text-align: center; padding: 20px;">No supplier rates configured yet</p>';
        }
    } catch (error) {
        console.error('Error loading rates:', error);
        document.getElementById('ratesContainer').innerHTML = '<p style="color: #999;">Error loading rates</p>';
    }
}

async function loadPhase4BatchLedger() {
    const tbody = document.getElementById('phase4BatchLedgerTable');
    if (!tbody) return;

    setTableState('phase4BatchLedgerTable', 6, 'Loading batch ledger...');
    try {
        const response = await fetch(`${BASE_URL}/api/phase4/batch-ledger`, {
            credentials: 'include'
        });

        if (!response.ok) {
            throw new Error('Failed to load batch ledger');
        }

        const data = await response.json();
        const rows = data.data || [];

        if (rows.length === 0) {
            setTableState('phase4BatchLedgerTable', 6, 'No active batches found');
            return;
        }

        tbody.innerHTML = rows.map(row => `
            <tr>
                <td style="padding: 10px 12px; border-bottom: 1px solid #edf2f7;">${row.item_name || 'N/A'}</td>
                <td style="padding: 10px 12px; border-bottom: 1px solid #edf2f7;">${row.batch_number || 'N/A'}</td>
                <td style="padding: 10px 12px; text-align: center; border-bottom: 1px solid #edf2f7;">${formatDate(row.expiry_date)}</td>
                <td style="padding: 10px 12px; text-align: center; border-bottom: 1px solid #edf2f7;">${formatDaysToExpiry(row.days_to_expiry)}</td>
                <td style="padding: 10px 12px; text-align: center; border-bottom: 1px solid #edf2f7;">${Number(row.quantity_available || 0).toFixed(2)}</td>
                <td style="padding: 10px 12px; text-align: center; border-bottom: 1px solid #edf2f7;">${formatBatchStatusBadge(row)}</td>
            </tr>
        `).join('');
    } catch (error) {
        console.error('Error loading batch ledger:', error);
        setTableState('phase4BatchLedgerTable', 6, 'Error loading batch ledger');
    }
}

async function loadPhase4ExpiryAlerts() {
    const tbody = document.getElementById('phase4ExpiryAlertsTable');
    if (!tbody) return;

    setTableState('phase4ExpiryAlertsTable', 6, 'Loading expiry alerts...');
    try {
        const response = await fetch(`${BASE_URL}/api/phase4/expiry-alerts`, {
            credentials: 'include'
        });

        if (!response.ok) {
            throw new Error('Failed to load expiry alerts');
        }

        const data = await response.json();
        const rows = data.data || [];

        if (rows.length === 0) {
            setTableState('phase4ExpiryAlertsTable', 6, 'No active expiry alerts');
            return;
        }

        tbody.innerHTML = rows.map(row => `
            <tr>
                <td style="padding: 10px 12px; border-bottom: 1px solid #edf2f7;">${row.item_name || 'N/A'}</td>
                <td style="padding: 10px 12px; border-bottom: 1px solid #edf2f7;">${row.batch_number || 'N/A'}</td>
                <td style="padding: 10px 12px; text-align: center; border-bottom: 1px solid #edf2f7;">${formatDate(row.expiry_date)}</td>
                <td style="padding: 10px 12px; text-align: center; border-bottom: 1px solid #edf2f7;">${formatDaysToExpiry(row.days_to_expiry)}</td>
                <td style="padding: 10px 12px; text-align: center; border-bottom: 1px solid #edf2f7;">${formatAlertBadge(row.alert_status)}</td>
                <td style="padding: 10px 12px; text-align: center; border-bottom: 1px solid #edf2f7;">
                    <button onclick="acknowledgePhase4Alert(${row.alert_id})" class="btn-small" style="background-color: #2FAE60; color: white;">Acknowledge</button>
                </td>
            </tr>
        `).join('');
    } catch (error) {
        console.error('Error loading expiry alerts:', error);
        setTableState('phase4ExpiryAlertsTable', 6, 'Error loading expiry alerts');
    }
}

async function refreshPhase4ExpiryAlerts() {
    const yellowInput = document.getElementById('phase4YellowDays');
    const orangeInput = document.getElementById('phase4OrangeDays');
    const redInput = document.getElementById('phase4RedDays');

    const redDays = parseInt(redInput?.value || '30', 10);
    const orangeDays = parseInt(orangeInput?.value || '60', 10);
    const yellowDays = parseInt(yellowInput?.value || '90', 10);

    try {
        const response = await fetch(`${BASE_URL}/api/phase4/expiry-alerts/refresh`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            credentials: 'include',
            body: JSON.stringify({
                yellow_days: yellowDays,
                orange_days: orangeDays,
                red_days: redDays
            })
        });

        const data = await response.json();
        if (!response.ok || !data.success) {
            throw new Error(data.error || 'Could not refresh expiry alerts');
        }

        notifyPurchase(`Expiry alerts rebuilt: ${data.generated_alerts || 0}`);
        await Promise.all([loadPhase4BatchLedger(), loadPhase4ExpiryAlerts()]);
    } catch (error) {
        console.error('Error refreshing expiry alerts:', error);
        notifyPurchase('Error refreshing expiry alerts: ' + error.message);
    }
}

async function acknowledgePhase4Alert(alertId) {
    try {
        const response = await fetch(`${BASE_URL}/api/phase4/expiry-alerts/${alertId}/acknowledge`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            credentials: 'include'
        });

        const data = await response.json();
        if (!response.ok || !data.success) {
            throw new Error(data.error || 'Could not acknowledge alert');
        }

        await loadPhase4ExpiryAlerts();
    } catch (error) {
        console.error('Error acknowledging alert:', error);
        notifyPurchase('Error acknowledging alert: ' + error.message);
    }
}

function formatDaysToExpiry(daysToExpiry) {
    if (daysToExpiry === null || daysToExpiry === undefined || Number.isNaN(Number(daysToExpiry))) {
        return 'N/A';
    }

    const value = Number(daysToExpiry);
    if (value <= 0) return 'Expired';
    return `${value} days`;
}

function formatBatchStatusBadge(row) {
    const days = Number(row.days_to_expiry);
    const isExpired = !Number.isNaN(days) && days <= 0;

    if (isExpired || row.status === 'EXPIRED') {
        return '<span style="display: inline-block; padding: 3px 8px; border-radius: 999px; background: #fed7d7; color: #c53030; font-size: 11px; font-weight: 700;">EXPIRED</span>';
    }
    return '<span style="display: inline-block; padding: 3px 8px; border-radius: 999px; background: #c6f6d5; color: #2f855a; font-size: 11px; font-weight: 700;">ACTIVE</span>';
}

function formatAlertBadge(alertStatus) {
    const status = String(alertStatus || '').toUpperCase();

    if (status === 'YELLOW') {
        return '<span style="display: inline-block; padding: 3px 8px; border-radius: 999px; background: #fefcbf; color: #975a16; font-size: 11px; font-weight: 700;">YELLOW</span>';
    }
    if (status === 'ORANGE') {
        return '<span style="display: inline-block; padding: 3px 8px; border-radius: 999px; background: #fbd38d; color: #9c4221; font-size: 11px; font-weight: 700;">ORANGE</span>';
    }
    return '<span style="display: inline-block; padding: 3px 8px; border-radius: 999px; background: #fed7d7; color: #c53030; font-size: 11px; font-weight: 700;">RED</span>';
}

async function invBootstrapBatches(buttonEl) {
    const button = buttonEl || document.querySelector("button[onclick*='invBootstrapBatches']");
    if (button) {
        button.disabled = true;
        button.textContent = '⏳ Bootstrapping...';
    }

    try {
        const redDays = parseInt(document.getElementById('invRedDays')?.value || '30', 10);
        const orangeDays = parseInt(document.getElementById('invOrangeDays')?.value || '60', 10);
        const yellowDays = parseInt(document.getElementById('invYellowDays')?.value || '90', 10);

        const response = await fetch(`${BASE_URL}/api/phase4/bootstrap-inventory`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            credentials: 'include',
            body: JSON.stringify({ red_days: redDays, orange_days: orangeDays, yellow_days: yellowDays })
        });

        const data = await response.json();
        const resultDiv = document.getElementById('invBootstrapResult');
        if (resultDiv) {
            resultDiv.style.display = 'block';
            if (response.ok && data.success) {
                resultDiv.innerHTML = `<div style="background:#c6f6d5;color:#2f855a;padding:12px 16px;border-radius:6px;font-weight:600;">✅ ${data.message || 'Bootstrap completed.'}</div>`;
            } else {
                resultDiv.innerHTML = `<div style="background:#fed7d7;color:#c53030;padding:12px 16px;border-radius:6px;">${data.error || 'Bootstrap failed'}</div>`;
            }
        }

        if (response.ok && data.success) {
            await Promise.all([loadInvBatchLedger(), loadInvExpiryAlerts()]);
        }
    } catch (error) {
        console.error('Bootstrap error:', error);
    } finally {
        if (button) {
            button.disabled = false;
            button.textContent = '⚡ Bootstrap Now';
        }
    }
}

async function loadInvBatchLedger() {
    const tbody = document.getElementById('invBatchLedgerTable');
    if (!tbody) return;

    setTableState('invBatchLedgerTable', 6, 'Loading batch ledger...');
    try {
        const response = await fetch(`${BASE_URL}/api/phase4/batch-ledger`, {
            credentials: 'include'
        });

        if (!response.ok) {
            throw new Error('Failed to load batch ledger');
        }

        const data = await response.json();
        const rows = data.data || [];

        if (rows.length === 0) {
            setTableState('invBatchLedgerTable', 6, 'No batch records yet. Click "Bootstrap Now" to generate.');
            return;
        }

        tbody.innerHTML = rows.map(row => `
            <tr>
                <td style="padding: 10px 12px; border-bottom: 1px solid #edf2f7;">${row.item_name || 'N/A'}</td>
                <td style="padding: 10px 12px; border-bottom: 1px solid #edf2f7; text-align:center;">${row.batch_number || 'N/A'}</td>
                <td style="padding: 10px 12px; text-align: center; border-bottom: 1px solid #edf2f7;">${formatDate(row.expiry_date)}</td>
                <td style="padding: 10px 12px; text-align: center; border-bottom: 1px solid #edf2f7;">${formatDaysToExpiry(row.days_to_expiry)}</td>
                <td style="padding: 10px 12px; text-align: center; border-bottom: 1px solid #edf2f7;">${Number(row.quantity_available || 0).toFixed(2)}</td>
                <td style="padding: 10px 12px; text-align: center; border-bottom: 1px solid #edf2f7;">${formatBatchStatusBadge(row)}</td>
            </tr>
        `).join('');
    } catch (error) {
        console.error('Error loading inv batch ledger:', error);
        setTableState('invBatchLedgerTable', 6, 'Error loading batch ledger');
    }
}

async function loadInvExpiryAlerts() {
    const tbody = document.getElementById('invExpiryAlertsTable');
    if (!tbody) return;

    setTableState('invExpiryAlertsTable', 6, 'Loading expiry alerts...');
    try {
        const response = await fetch(`${BASE_URL}/api/phase4/expiry-alerts`, {
            credentials: 'include'
        });

        if (!response.ok) {
            throw new Error('Failed to load expiry alerts');
        }

        const data = await response.json();
        const rows = data.data || [];

        if (rows.length === 0) {
            setTableState('invExpiryAlertsTable', 6, 'No active expiry alerts');
            return;
        }

        tbody.innerHTML = rows.map(row => `
            <tr>
                <td style="padding: 10px 12px; border-bottom: 1px solid #edf2f7;">${row.item_name || 'N/A'}</td>
                <td style="padding: 10px 12px; border-bottom: 1px solid #edf2f7; text-align:center;">${row.batch_number || 'N/A'}</td>
                <td style="padding: 10px 12px; text-align: center; border-bottom: 1px solid #edf2f7;">${formatDate(row.expiry_date)}</td>
                <td style="padding: 10px 12px; text-align: center; border-bottom: 1px solid #edf2f7;">${formatDaysToExpiry(row.days_to_expiry)}</td>
                <td style="padding: 10px 12px; text-align: center; border-bottom: 1px solid #edf2f7;">${formatAlertBadge(row.alert_status)}</td>
                <td style="padding: 10px 12px; text-align: center; border-bottom: 1px solid #edf2f7;">
                    ${row.acknowledged ? '<span style="color:#718096;font-size:12px;">Acknowledged</span>' : `<button onclick="invAckAlert(${row.alert_id})" class="btn-small" style="background-color: #2FAE60; color: white;">Acknowledge</button>`}
                </td>
            </tr>
        `).join('');
    } catch (error) {
        console.error('Error loading inv expiry alerts:', error);
        setTableState('invExpiryAlertsTable', 6, 'Error loading expiry alerts');
    }
}

async function invRebuildAlerts() {
    const yellowInput = document.getElementById('invYellowDays');
    const orangeInput = document.getElementById('invOrangeDays');
    const redInput = document.getElementById('invRedDays');

    const redDays = parseInt(redInput?.value || '30', 10);
    const orangeDays = parseInt(orangeInput?.value || '60', 10);
    const yellowDays = parseInt(yellowInput?.value || '90', 10);

    try {
        const response = await fetch(`${BASE_URL}/api/phase4/expiry-alerts/refresh`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            credentials: 'include',
            body: JSON.stringify({
                yellow_days: yellowDays,
                orange_days: orangeDays,
                red_days: redDays
            })
        });

        const data = await response.json();
        if (!response.ok || !data.success) {
            throw new Error(data.error || 'Could not refresh expiry alerts');
        }

        await Promise.all([loadInvBatchLedger(), loadInvExpiryAlerts()]);
    } catch (error) {
        console.error('Error rebuilding inv expiry alerts:', error);
    }
}

async function invAckAlert(alertId) {
    try {
        const response = await fetch(`${BASE_URL}/api/phase4/expiry-alerts/${alertId}/acknowledge`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            credentials: 'include'
        });

        const data = await response.json();
        if (!response.ok || !data.success) {
            throw new Error(data.error || 'Could not acknowledge alert');
        }

        await loadInvExpiryAlerts();
    } catch (error) {
        console.error('Error acknowledging inv alert:', error);
    }
}

function updateSupplierDropdowns() {
    const dropdowns = [
        document.getElementById('poSupplier'),
        document.getElementById('grnSupplier'),
        document.getElementById('rateSupplier')
    ];
    
    dropdowns.forEach(dropdown => {
        if (dropdown) {
            const currentValue = dropdown.value;
            dropdown.innerHTML = '<option value="">Select Supplier</option>' +
                suppliers.map(s => `<option value="${s.supplier_id}">${s.name}</option>`).join('');
            dropdown.value = currentValue;
        }
    });
}

function updateItemDropdowns() {
    const dropdown = document.getElementById('rateItem');
    if (dropdown) {
        dropdown.innerHTML = '<option value="">Select Item</option>' +
            items.map(i => `<option value="${i.item_id}">${i.item_name}</option>`).join('');
    }
}

// ==================== MODAL FUNCTIONS ====================
function showNewPOModal() {
    poItems = [];
    document.getElementById('poModal').style.display = 'flex';
    document.getElementById('poSupplier').value = '';
    document.getElementById('poNotes').value = '';
    updatePOSummary();
}

function closePOModal() {
    document.getElementById('poModal').style.display = 'none';
}

function showNewGRNModal() {
    grnItems = [];
    document.getElementById('grnModal').style.display = 'flex';
    document.getElementById('grnSupplier').value = '';
    document.getElementById('grnNotes').value = '';
    loadPOsForGRN();
}

function closeGRNModal() {
    document.getElementById('grnModal').style.display = 'none';
}

function showRateModal() {
    document.getElementById('rateModal').style.display = 'flex';
}

function closeRateModal() {
    document.getElementById('rateModal').style.display = 'none';
}

// ==================== PO FUNCTIONS ====================
function loadSupplierItems() {
    const supplierId = document.getElementById('poSupplier').value;
    if (!supplierId) {
        document.getElementById('poItems').innerHTML = '<div style="color: #999; text-align: center; padding: 20px;">Select supplier first</div>';
        return;
    }
    
    poItems = [];
    addPOItem();
}

function addPOItem() {
    const rowId = `poItem_${Date.now()}`;
    poItems.push({ id: rowId, itemId: '', quantity: 0, unitCost: 0, gstSlab: 18 });
    renderPOItems();
}

function removePOItem(rowId) {
    poItems = poItems.filter(item => item.id !== rowId);
    renderPOItems();
}

function renderPOItems() {
    const container = document.getElementById('poItems');
    if (poItems.length === 0) {
        container.innerHTML = '<div style="color: #999; text-align: center; padding: 20px;">No items added</div>';
        return;
    }
    
    container.innerHTML = poItems.map(item => `
        <div class="item-row">
            <select onchange="updatePOItem('${item.id}', 'itemId', this.value)">
                <option value="">Select Item</option>
                ${items.map(i => `<option value="${i.item_id}" ${item.itemId == i.item_id ? 'selected' : ''}>${i.item_name}</option>`).join('')}
            </select>
            <input type="number" min="0" step="0.01" placeholder="Qty" onchange="updatePOItem('${item.id}', 'quantity', this.value)" value="${item.quantity}">
            <input type="number" min="0" step="0.01" placeholder="Cost" onchange="updatePOItem('${item.id}', 'unitCost', this.value)" value="${item.unitCost}">
            <input type="number" min="0" max="100" step="0.01" placeholder="GST %" onchange="updatePOItem('${item.id}', 'gstSlab', this.value)" value="${item.gstSlab}">
            <span>₹${formatCurrency((item.quantity * item.unitCost * (1 + item.gstSlab / 100)))}</span>
            <button class="btn-small btn-remove" onclick="removePOItem('${item.id}')">Remove</button>
        </div>
    `).join('');
    
    updatePOSummary();
}

function updatePOItem(rowId, field, value) {
    const item = poItems.find(i => i.id === rowId);
    if (item) {
        item[field] = field === 'itemId' ? value : parseFloat(value) || 0;
        renderPOItems();
    }
}

function updatePOSummary() {
    let subtotal = 0, totalGst = 0;
    
    poItems.forEach(item => {
        const itemSubtotal = item.quantity * item.unitCost;
        const gst = (itemSubtotal * item.gstSlab) / 100;
        subtotal += itemSubtotal;
        totalGst += gst;
    });
    
    document.getElementById('poSubtotal').textContent = `₹${formatCurrency(subtotal)}`;
    document.getElementById('poGST').textContent = `₹${formatCurrency(totalGst)}`;
    document.getElementById('poTotal').textContent = `₹${formatCurrency(subtotal + totalGst)}`;
}

async function createPO() {
    const createPOButton = document.querySelector('#poModal button[onclick="createPO()"]');
    const supplierId = document.getElementById('poSupplier').value;
    const poDate = document.getElementById('poDate').value;
    const deliveryDate = document.getElementById('poDeliveryDate').value;
    const notes = document.getElementById('poNotes').value;
    
    if (!supplierId || poItems.length === 0) {
        notifyPurchase('Please select supplier and add items');
        return;
    }

    const validItems = poItems.filter(item => item.itemId && Number(item.quantity) > 0 && Number(item.unitCost) > 0);
    if (validItems.length === 0) {
        notifyPurchase('Add at least one valid item with quantity and unit cost');
        return;
    }
    
    const payload = {
        supplier_id: supplierId,
        po_date: poDate,
        expected_delivery_date: deliveryDate,
        notes: notes,
        items: validItems.map(item => ({
            item_id: item.itemId,
            quantity_ordered: item.quantity,
            unit_cost: item.unitCost,
            gst_slab: item.gstSlab
        }))
    };
    
    try {
        setButtonLoading(createPOButton, true, 'Creating...', 'Create PO');
        const response = await fetch(`${BASE_URL}/api/purchase/po`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            credentials: 'include',
            body: JSON.stringify(payload)
        });
        
        const data = await response.json();
        if (data.success) {
            notifyPurchase(`PO Created: ${data.po_number}`);
            closePOModal();
            loadPurchaseOrders();
        } else {
            notifyPurchase('Error: ' + (data.error || 'Could not create PO'));
        }
    } catch (error) {
        notifyPurchase('Error creating PO: ' + error.message);
    } finally {
        setButtonLoading(createPOButton, false, 'Creating...', 'Create PO');
    }
}

async function approvePO(poId) {
    if (!confirm('Approve this PO?')) return;
    
    try {
        const response = await fetch(`${BASE_URL}/api/purchase/po/${poId}/approve`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            credentials: 'include'
        });
        
        const data = await response.json();
        if (data.success) {
            alert('PO Approved');
            loadPurchaseOrders();
        } else {
            alert('Error: ' + (data.error || 'Could not approve PO'));
        }
    } catch (error) {
        alert('Error: ' + error.message);
    }
}

async function viewPO(poId) {
    try {
        const response = await fetch(`${BASE_URL}/api/purchase/po/${poId}`, {
            credentials: 'include'
        });
        const data = await response.json();
        
        if (data.success) {
            const po = data.purchase_order;
            const itemsHtml = po.items.map(item => `
                <tr>
                    <td>${item.item_name}</td>
                    <td>${item.quantity_ordered}</td>
                    <td>₹${formatCurrency(item.unit_cost)}</td>
                    <td>${item.gst_slab}%</td>
                    <td>₹${formatCurrency(item.item_total)}</td>
                </tr>
            `).join('');
            
            alert(`PO Details:\n\nNumber: ${po.po_number}\nSupplier: ${suppliers.find(s => s.supplier_id == po.supplier_id)?.name}\nDate: ${formatDate(po.po_date)}\nTotal: ₹${formatCurrency(po.total_amount)}\nStatus: ${po.status.toUpperCase()}\n\nItems:\n${po.items.map(i => `${i.item_name} x${i.quantity_ordered} @ ₹${formatCurrency(i.unit_cost)}`).join('\n')}`);
        } else {
            alert('Error: ' + (data.error || 'Could not load PO'));
        }
    } catch (error) {
        alert('Error: ' + error.message);
    }
}

// ==================== GRN FUNCTIONS ====================
async function loadPOsForGRN() {
    try {
        const response = await fetch(`${BASE_URL}/api/purchase/po-list?status=approved`, {
            credentials: 'include'
        });
        const data = await response.json();
        
        const dropdown = document.getElementById('grnPO');
        dropdown.innerHTML = '<option value="">Select PO (Optional)</option>' +
            (data.purchase_orders ? data.purchase_orders.map(po => `<option value="${po.po_id}">${po.po_number}</option>`).join('') : '');
    } catch (error) {
        console.error('Error loading POs:', error);
    }
}

function addGRNItem() {
    const rowId = `grnItem_${Date.now()}`;
    grnItems.push({ 
        id: rowId, 
        itemId: '', 
        qtyReceived: 0, 
        batchNumber: '', 
        mfdDate: '', 
        expiryDate: '',
        unitCost: 0,
        gstSlab: 18,
        sellingPricePerUnit: 0,
        packSize: 1
    });
    renderGRNItems();
}

function removeGRNItem(rowId) {
    grnItems = grnItems.filter(item => item.id !== rowId);
    renderGRNItems();
}

function renderGRNItems() {
    const container = document.getElementById('grnItems');
    if (grnItems.length === 0) {
        container.innerHTML = '<div style="color: #999; text-align: center; padding: 20px;">No items added</div>';
        return;
    }
    
    container.innerHTML = grnItems.map(item => `
        <div class="item-row" style="grid-template-columns: 1fr;">
            <div style="display: grid; grid-template-columns: 2fr 1fr 1fr; gap: 10px; align-items: center;">
                <select onchange="updateGRNItem('${item.id}', 'itemId', this.value)">
                    <option value="">Select Item</option>
                    ${items.map(i => `<option value="${i.item_id}" ${item.itemId == i.item_id ? 'selected' : ''}>${i.item_name}</option>`).join('')}
                </select>
                <input type="number" min="0" step="0.01" placeholder="Qty Received (strips/btl)" onchange="updateGRNItem('${item.id}', 'qtyReceived', this.value)" value="${item.qtyReceived}">
                <input type="text" placeholder="Batch #" onchange="updateGRNItem('${item.id}', 'batchNumber', this.value)" value="${item.batchNumber}">
            </div>
            <div style="display: grid; grid-template-columns: 1fr 1fr 1fr 1fr auto; gap: 10px; align-items: center; margin-top: 10px;">
                <input type="date" title="Mfg Date" onchange="updateGRNItem('${item.id}', 'mfdDate', this.value)" value="${item.mfdDate}">
                <input type="date" title="Expiry Date" onchange="updateGRNItem('${item.id}', 'expiryDate', this.value)" value="${item.expiryDate}">
                <input type="number" min="0" step="0.01" placeholder="Purchase cost/strip" title="Purchase cost per strip/bottle" onchange="updateGRNItem('${item.id}', 'unitCost', this.value)" value="${item.unitCost}">
                <input type="number" min="0" step="0.01" placeholder="Sell price/tab (₹)" title="Selling price per tablet/unit" onchange="updateGRNItem('${item.id}', 'sellingPricePerUnit', this.value)" value="${item.sellingPricePerUnit}">
                <button class="btn-small btn-remove" onclick="removeGRNItem('${item.id}')">Remove</button>
            </div>
            <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 10px; align-items: center; margin-top: 8px;">
                <label style="font-size:12px;color:#4a5568;display:flex;align-items:center;gap:6px;">
                    Tabs/strip (pack size):
                    <input type="number" min="1" step="1" placeholder="e.g. 10" title="Tablets per strip (1 for bottles/units)" 
                           onchange="updateGRNItem('${item.id}', 'packSize', this.value)" value="${item.packSize}"
                           style="width:70px;padding:4px 6px;border:1px solid #ddd;border-radius:4px;">
                </label>
                <span style="font-size:11px;color:#718096;">
                    Total tablets = ${item.qtyReceived > 0 ? (parseFloat(item.qtyReceived) * parseInt(item.packSize || 1)).toFixed(0) : '—'} tabs
                </span>
            </div>
        </div>
    `).join('');
}

function updateGRNItem(rowId, field, value) {
    const item = grnItems.find(i => i.id === rowId);
    if (item) {
        item[field] = value;
    }
}

async function createGRN() {
    const createGRNButton = document.querySelector('#grnModal button[onclick="createGRN()"]');
    const supplierId = document.getElementById('grnSupplier').value;
    const poId = document.getElementById('grnPO').value;
    const grnDate = document.getElementById('grnDate').value;
    const notes = document.getElementById('grnNotes').value;
    
    if (!supplierId || grnItems.length === 0) {
        notifyPurchase('Please select supplier and add items');
        return;
    }

    const validItems = grnItems.filter(item => item.itemId && Number(item.qtyReceived) > 0 && item.batchNumber);
    if (validItems.length === 0) {
        notifyPurchase('Add at least one valid GRN item with quantity and batch number');
        return;
    }
    
    const payload = {
        supplier_id: supplierId,
        po_id: poId || null,
        grn_date: grnDate,
        notes: notes,
        items: validItems.map(item => ({
            item_id: item.itemId,
            quantity_received: item.qtyReceived,
            batch_number: item.batchNumber,
            mfd_date: item.mfdDate,
            expiry_date: item.expiryDate,
            unit_cost: item.unitCost,
            gst_slab: item.gstSlab,
            selling_price_per_unit: parseFloat(item.sellingPricePerUnit) || null,
            pack_size: parseInt(item.packSize) || 1
        }))
    };
    
    try {
        setButtonLoading(createGRNButton, true, 'Creating...', 'Create GRN');
        const response = await fetch(`${BASE_URL}/api/purchase/grn`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            credentials: 'include',
            body: JSON.stringify(payload)
        });
        
        const data = await response.json();
        if (data.success) {
            notifyPurchase(`GRN Created: ${data.grn_number}`);
            closeGRNModal();
            loadGRNs();
        } else {
            notifyPurchase('Error: ' + (data.error || 'Could not create GRN'));
        }
    } catch (error) {
        notifyPurchase('Error creating GRN: ' + error.message);
    } finally {
        setButtonLoading(createGRNButton, false, 'Creating...', 'Create GRN');
    }
}

async function finalizeGRN(grnId) {
    if (!confirm('Finalize this GRN? This will update inventory.')) return;
    
    try {
        const response = await fetch(`${BASE_URL}/api/purchase/grn/${grnId}/finalize`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            credentials: 'include',
            body: JSON.stringify({ force_finalize: false })
        });
        
        const data = await response.json();
        if (data.success) {
            alert(`GRN Finalized!\n${data.message}`);
            loadGRNs();
        } else {
            alert('Error: ' + (data.error || 'Could not finalize GRN'));
        }
    } catch (error) {
        alert('Error: ' + error.message);
    }
}

async function viewGRN(grnId) {
    try {
        const response = await fetch(`${BASE_URL}/api/purchase/grn/${grnId}`, {
            credentials: 'include'
        });
        const data = await response.json();
        
        if (data.success) {
            const grn = data.grn;
            alert(`GRN Details:\n\nNumber: ${grn.grn_number}\nDate: ${formatDate(grn.grn_date)}\nTotal: ₹${formatCurrency(grn.total_amount)}\nStatus: ${grn.status.toUpperCase()}\n\nItems:\n${grn.items.map(i => `${i.item_name} x${i.quantity_received} Batch: ${i.batch_number} Exp: ${i.expiry_date}`).join('\n')}`);
        } else {
            alert('Error: ' + (data.error || 'Could not load GRN'));
        }
    } catch (error) {
        alert('Error: ' + error.message);
    }
}

// ==================== SUPPLIER RATES ====================
async function saveRate() {
    const saveRateButton = document.querySelector('#rateModal button[onclick="saveRate()"]');
    const supplierId = document.getElementById('rateSupplier').value;
    const itemId = document.getElementById('rateItem').value;
    const unitCost = document.getElementById('rateUnitCost').value;
    const minQty = document.getElementById('rateMinQty').value;
    const discount = document.getElementById('rateDiscount').value;
    const effectiveFrom = document.getElementById('rateEffectiveFrom').value;
    
    if (!supplierId || !itemId || !unitCost) {
        notifyPurchase('Please fill all required fields');
        return;
    }
    
    const payload = {
        supplier_id: supplierId,
        item_id: itemId,
        unit_cost: parseFloat(unitCost),
        min_order_qty: parseFloat(minQty) || 0,
        discount_pct: parseFloat(discount) || 0,
        effective_from: effectiveFrom
    };
    
    try {
        setButtonLoading(saveRateButton, true, 'Saving...', 'Save Rate');
        const response = await fetch(`${BASE_URL}/api/purchase/supplier-rates`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            credentials: 'include',
            body: JSON.stringify(payload)
        });
        
        const data = await response.json();
        if (data.success) {
            notifyPurchase('Supplier rate saved!');
            closeRateModal();
            loadSupplierRates();
        } else {
            notifyPurchase('Error: ' + (data.error || 'Could not save rate'));
        }
    } catch (error) {
        notifyPurchase('Error: ' + error.message);
    } finally {
        setButtonLoading(saveRateButton, false, 'Saving...', 'Save Rate');
    }
}

// ==================== UTILITY FUNCTIONS ====================
function formatCurrency(value) {
    return parseFloat(value || 0).toFixed(2);
}

function formatDate(dateString) {
    if (!dateString) return 'N/A';
    return new Date(dateString).toLocaleDateString('en-IN');
}

// Close modals on background click
document.addEventListener('click', function(event) {
    if (event.target.id === 'poModal') closePOModal();
    if (event.target.id === 'grnModal') closeGRNModal();
    if (event.target.id === 'rateModal') closeRateModal();
});
