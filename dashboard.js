/**
 * OptiSolve Daily Dashboard JavaScript
 * Handles real-time inventory tracking and daily operations
 */

const API_BASE = `${window.location.origin}/api`;
let inventoryData = [];
let refreshInterval = null;
let authRedirectInProgress = false;

function handleAuthExpired() {
    if (authRedirectInProgress) return;
    authRedirectInProgress = true;
    showToast('Session expired. Please login again.', 'warning');
    setTimeout(() => {
        window.location.href = 'index.html';
    }, 900);
}

async function apiFetch(url, options = {}) {
    const response = await fetch(url, {
        credentials: 'same-origin',
        ...options
    });

    if (response.status === 401) {
        handleAuthExpired();
        throw new Error('Authentication required');
    }

    return response;
}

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
    }, 3500);
}

function clearFormErrors(formId) {
    const form = document.getElementById(formId);
    if (!form) return;
    form.querySelectorAll('.field-error').forEach(node => node.remove());
    form.querySelectorAll('.input-error').forEach(node => node.classList.remove('input-error'));
}

function setFieldError(fieldId, message) {
    const field = document.getElementById(fieldId);
    if (!field) return;
    field.classList.add('input-error');
    const errorNode = document.createElement('div');
    errorNode.className = 'field-error';
    errorNode.textContent = message;
    field.insertAdjacentElement('afterend', errorNode);
}

function validateSaleForm() {
    clearFormErrors('saleForm');
    const itemName = document.getElementById('saleItemName')?.value;
    const quantity = parseFloat(document.getElementById('saleQuantity')?.value);
    const unitPrice = parseFloat(document.getElementById('saleUnitPrice')?.value);
    const saleDate = document.getElementById('saleDate')?.value;
    let isValid = true;

    if (!itemName) {
        setFieldError('saleItemName', 'Please select an item');
        isValid = false;
    }
    if (!Number.isFinite(quantity) || quantity <= 0) {
        setFieldError('saleQuantity', 'Quantity must be greater than 0');
        isValid = false;
    }
    if (!Number.isFinite(unitPrice) || unitPrice <= 0) {
        setFieldError('saleUnitPrice', 'Unit price must be greater than 0');
        isValid = false;
    }
    if (!saleDate) {
        setFieldError('saleDate', 'Sale date is required');
        isValid = false;
    }

    if (!isValid) return null;

    return {
        item_name: itemName,
        quantity,
        unit_price: unitPrice,
        sale_date: saleDate
    };
}

function validatePurchaseForm() {
    clearFormErrors('purchaseForm');
    const itemName = document.getElementById('purchaseItemName')?.value;
    const quantity = parseFloat(document.getElementById('purchaseQuantity')?.value);
    const unitCost = parseFloat(document.getElementById('purchaseUnitCost')?.value);
    const supplier = document.getElementById('purchaseSupplier')?.value;
    const purchaseDate = document.getElementById('purchaseDate')?.value;
    const expiryDate = document.getElementById('purchaseExpiry')?.value;
    let isValid = true;

    if (!itemName) {
        setFieldError('purchaseItemName', 'Please select an item');
        isValid = false;
    }
    if (!Number.isFinite(quantity) || quantity <= 0) {
        setFieldError('purchaseQuantity', 'Quantity must be greater than 0');
        isValid = false;
    }
    if (!Number.isFinite(unitCost) || unitCost <= 0) {
        setFieldError('purchaseUnitCost', 'Unit cost must be greater than 0');
        isValid = false;
    }
    if (!purchaseDate) {
        setFieldError('purchaseDate', 'Purchase date is required');
        isValid = false;
    }
    if (expiryDate && purchaseDate && expiryDate < purchaseDate) {
        setFieldError('purchaseExpiry', 'Expiry cannot be earlier than purchase date');
        isValid = false;
    }

    if (!isValid) return null;

    return {
        item_name: itemName,
        quantity,
        unit_cost: unitCost,
        supplier: supplier || null,
        purchase_date: purchaseDate,
        expiry_date: expiryDate || null
    };
}

// Initialize dashboard
document.addEventListener('DOMContentLoaded', function() {
    loadDashboard();
    setTodayDate();
    
    // Auto-refresh every 30 seconds
    refreshInterval = setInterval(loadDashboard, 30000);
    
    // Event listeners
    document.getElementById('refreshBtn').addEventListener('click', loadDashboard);
    document.getElementById('inventorySearch').addEventListener('input', filterInventory);
    document.getElementById('smartOrderRunBtn').addEventListener('click', loadSmartOrderRecommendations);
});

function setTodayDate() {
    const today = new Date().toISOString().split('T')[0];
    const saleDate = document.getElementById('saleDate');
    const purchaseDate = document.getElementById('purchaseDate');

    if (saleDate) saleDate.value = today;
    if (purchaseDate) purchaseDate.value = today;
}

// Load all dashboard data
async function loadDashboard() {
    try {
        await Promise.all([
            loadSummary(),
            loadInventory(),
            loadReorderItems(),
            loadAlerts()
        ]);

        await loadSmartOrderRecommendations();
    } catch (error) {
        console.error('Error loading dashboard:', error);
    }
}

// Load summary cards
async function loadSummary() {
    try {
        const response = await apiFetch(`${API_BASE}/dashboard`);
        const data = await response.json();
        
        if (data.success) {
            const d = data.data;
            document.getElementById('totalItems').textContent = d.total_items;
            document.getElementById('needReorder').textContent = d.items_to_reorder;
            document.getElementById('outOfStock').textContent = d.out_of_stock;
            document.getElementById('inventoryValue').textContent = `₹${d.inventory_value.toLocaleString()}`;
            document.getElementById('todaySales').textContent = `${d.today_sales_count} (₹${d.today_sales_amount})`;
            document.getElementById('activeAlerts').textContent = d.active_alerts;
        }
    } catch (error) {
        console.error('Error loading summary:', error);
    }
}

// Load inventory table
async function loadInventory() {
    try {
        const response = await apiFetch(`${API_BASE}/inventory`);
        const data = await response.json();
        
        if (data.success && data.items.length > 0) {
            inventoryData = data.items;
            displayInventory(inventoryData);
            populateItemDropdowns(inventoryData);
            
            // Hide getting started guide
            const gettingStarted = document.getElementById('gettingStarted');
            if (gettingStarted) {
                gettingStarted.style.display = 'none';
            }
        } else {
            // Show getting started guide if no inventory
            const gettingStarted = document.getElementById('gettingStarted');
            if (gettingStarted) {
                gettingStarted.style.display = 'block';
            }
        }
    } catch (error) {
        console.error('Error loading inventory:', error);
        // Show getting started guide on error
        const gettingStarted = document.getElementById('gettingStarted');
        if (gettingStarted) {
            gettingStarted.style.display = 'block';
        }
    }
}

function displayInventory(items) {
    const tbody = document.getElementById('inventoryTableBody');
    
    if (items.length === 0) {
        tbody.innerHTML = '<tr><td colspan="7" class="no-data">No inventory data. Import and optimize first.</td></tr>';
        return;
    }
    
    tbody.innerHTML = items.map(item => {
        const status = getStockStatus(item);
        const statusClass = status.class;
        const statusText = status.text;
        const expiryDate = item.next_expiry_date ? formatDate(item.next_expiry_date) : 'N/A';
        const daysToExpiry = item.days_to_expiry;

        let expiryDisplay = 'N/A';
        let expiryClass = '';

        if (daysToExpiry !== null && daysToExpiry !== undefined) {
            const days = Number(daysToExpiry);
            if (days < 0) {
                expiryDisplay = `Expired (${Math.abs(days)}d ago)`;
                expiryClass = 'critical';
            } else if (days <= 30) {
                expiryDisplay = `${days} days`;
                expiryClass = 'critical';
            } else if (days <= 90) {
                expiryDisplay = `${days} days`;
                expiryClass = 'warning';
            } else {
                expiryDisplay = `${days} days`;
            }
        }
        
        return `
            <tr>
                <td><strong>${item.item_name}</strong></td>
                <td>${item.current_stock.toFixed(2)}</td>
                <td>${item.reorder_point.toFixed(2)}</td>
                <td>${expiryDate}</td>
                <td class="${expiryClass}">${expiryDisplay}</td>
                <td><span class="badge ${statusClass}">${statusText}</span></td>
                <td>
                    <button class="btn-small" onclick="viewItemDetails('${item.item_name}')">📊 Details</button>
                </td>
            </tr>
        `;
    }).join('');
}

function getStockStatus(item) {
    if (item.current_stock === 0) {
        return { class: 'critical', text: 'OUT OF STOCK' };
    } else if (item.current_stock <= item.safety_stock) {
        return { class: 'critical', text: 'CRITICAL' };
    } else if (item.current_stock <= item.reorder_point) {
        return { class: 'warning', text: 'LOW' };
    } else {
        return { class: 'good', text: 'OK' };
    }
}

function filterInventory() {
    const searchTerm = document.getElementById('inventorySearch').value.toLowerCase();
    const filtered = inventoryData.filter(item => 
        item.item_name.toLowerCase().includes(searchTerm)
    );
    displayInventory(filtered);
}

// Load reorder items
async function loadReorderItems() {
    try {
        const response = await apiFetch(`${API_BASE}/reorder-items`);
        const data = await response.json();
        
        if (data.success) {
            displayReorderItems(data.items);
        }
    } catch (error) {
        console.error('Error loading reorder items:', error);
    }
}

function displayReorderItems(items) {
    const tbody = document.getElementById('reorderTableBody');
    
    if (items.length === 0) {
        tbody.innerHTML = '<tr><td colspan="5" class="no-data">✅ No items need reordering</td></tr>';
        return;
    }
    
    tbody.innerHTML = items.map(item => {
        const orderQty = item.suggested_order_qty;
        const totalCost = orderQty * item.unit_cost;
        
        return `
            <tr>
                <td><strong>${item.item_name}</strong></td>
                <td class="critical">${item.current_stock.toFixed(2)}</td>
                <td class="highlight">${orderQty.toFixed(2)}</td>
                <td>₹${item.unit_cost.toFixed(2)}</td>
                <td><strong>₹${totalCost.toFixed(2)}</strong></td>
            </tr>
        `;
    }).join('');
}

// Load smart order recommendations
async function loadSmartOrderRecommendations() {
    try {
        const budgetInput = document.getElementById('smartOrderBudget');
        const strategyInput = document.getElementById('smartOrderStrategy');

        const budgetValue = budgetInput && budgetInput.value ? parseFloat(budgetInput.value) : 0;
        const strategyValue = strategyInput ? strategyInput.value : 'eoq';

        const response = await apiFetch(`${API_BASE}/smart-order`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                budget: budgetValue,
                ordering_strategy: strategyValue,
                business_type: 'general'
            })
        });

        const data = await response.json();

        if (data.success) {
            displaySmartOrderRecommendations(data.recommendations || [], data.summary || null);
        } else {
            displaySmartOrderError(data.error || 'Failed to load recommendations');
        }
    } catch (error) {
        console.error('Error loading smart order recommendations:', error);
        displaySmartOrderError(error.message);
    }
}

function displaySmartOrderRecommendations(recommendations, summary) {
    const tbody = document.getElementById('smartOrderTableBody');
    const summaryBox = document.getElementById('smartOrderSummary');

    if (summary && summaryBox) {
        summaryBox.style.display = 'block';
        summaryBox.innerHTML = `
            <strong>Items to Order:</strong> ${summary.items_to_order || 0}
            &nbsp;|&nbsp;
            <strong>Total Estimated Cost:</strong> ₹${(summary.total_estimated_cost || 0).toFixed(2)}
            &nbsp;|&nbsp;
            <strong>Budget Utilized:</strong> ${(summary.budget_utilized_percent || 0).toFixed(2)}%
        `;
    }

    if (!recommendations || recommendations.length === 0) {
        tbody.innerHTML = '<tr><td colspan="6" class="no-data">✅ No smart order recommendations right now.</td></tr>';
        return;
    }

    tbody.innerHTML = recommendations.map(rec => `
        <tr>
            <td><strong>${rec.item_name}</strong></td>
            <td><span class="badge ${rec.urgency === 'CRITICAL' ? 'critical' : rec.urgency === 'HIGH' ? 'warning' : 'good'}">${rec.urgency}</span></td>
            <td class="highlight">${Number(rec.recommended_order_quantity || 0).toFixed(2)}</td>
            <td>₹${Number(rec.unit_cost || 0).toFixed(2)}</td>
            <td><strong>₹${Number(rec.estimated_cost || 0).toFixed(2)}</strong></td>
            <td>${rec.reason || '-'}</td>
        </tr>
    `).join('');
}

function displaySmartOrderError(message) {
    const tbody = document.getElementById('smartOrderTableBody');
    const summaryBox = document.getElementById('smartOrderSummary');

    if (summaryBox) {
        summaryBox.style.display = 'none';
    }

    tbody.innerHTML = `<tr><td colspan="6" class="no-data">❌ Smart order unavailable: ${message}</td></tr>`;
}

// Load alerts
async function loadAlerts() {
    try {
        const response = await apiFetch(`${API_BASE}/alerts`);
        const data = await response.json();
        
        if (data.success && data.alerts.length > 0) {
            displayAlerts(data.alerts);
        } else {
            document.getElementById('alertsSection').style.display = 'none';
        }
    } catch (error) {
        console.error('Error loading alerts:', error);
    }
}

function displayAlerts(alerts) {
    const section = document.getElementById('alertsSection');
    const list = document.getElementById('alertsList');
    
    section.style.display = 'block';
    
    list.innerHTML = alerts.map(alert => {
        const severityClass = alert.severity.toLowerCase();
        return `
            <div class="alert alert-${severityClass}">
                <div class="alert-header">
                    <strong>${alert.message}</strong>
                    <button class="btn-small" onclick="markAlertRead(${alert.alert_id})">Dismiss</button>
                </div>
                <p>${alert.recommended_action}</p>
            </div>
        `;
    }).join('');
}

async function markAlertRead(alertId) {
    try {
        await apiFetch(`${API_BASE}/alerts/${alertId}/read`, { method: 'POST' });
        loadAlerts();
        loadSummary();
    } catch (error) {
        console.error('Error marking alert as read:', error);
    }
}

// Load recent sales
async function loadRecentSales() {
    try {
        const response = await apiFetch(`${API_BASE}/sales/recent?days=7`);
        const data = await response.json();
        
        if (data.success) {
            displayRecentSales(data.sales);
        }
    } catch (error) {
        console.error('Error loading recent sales:', error);
    }
}

function displayRecentSales(sales) {
    const list = document.getElementById('salesList');
    
    if (sales.length === 0) {
        list.innerHTML = '<p class="no-data">No recent sales</p>';
        return;
    }
    
    list.innerHTML = sales.map(sale => `
        <div class="activity-item">
            <strong>${sale.item_name}</strong>
            <span>${sale.quantity} units × ₹${sale.unit_price} = ₹${sale.total_amount}</span>
            <small>${formatDate(sale.sale_date)}</small>
        </div>
    `).join('');
}

// Load recent purchases
async function loadRecentPurchases() {
    try {
        const response = await apiFetch(`${API_BASE}/purchases/recent?days=7`);
        const data = await response.json();
        
        if (data.success) {
            displayRecentPurchases(data.purchases);
        }
    } catch (error) {
        console.error('Error loading recent purchases:', error);
    }
}

function displayRecentPurchases(purchases) {
    const list = document.getElementById('purchasesList');
    
    if (purchases.length === 0) {
        list.innerHTML = '<p class="no-data">No recent purchases</p>';
        return;
    }
    
    list.innerHTML = purchases.map(purchase => `
        <div class="activity-item">
            <strong>${purchase.item_name}</strong>
            <span>${purchase.quantity} units × ₹${purchase.unit_cost} = ₹${purchase.total_amount}</span>
            <small>${formatDate(purchase.purchase_date)} ${purchase.supplier ? `- ${purchase.supplier}` : ''}</small>
        </div>
    `).join('');
}

// Populate item dropdowns
function populateItemDropdowns(items) {
    const saleSelect = document.getElementById('saleItemName');
    const purchaseSelect = document.getElementById('purchaseItemName');

    if (!saleSelect || !purchaseSelect) {
        return;
    }
    
    const options = items.map(item => 
        `<option value="${item.item_name}">${item.item_name} (Stock: ${item.current_stock})</option>`
    ).join('');
    
    saleSelect.innerHTML = '<option value="">Select Item...</option>' + options;
    purchaseSelect.innerHTML = '<option value="">Select Item...</option>' + options;
}

// Modal functions
function showSaleModal() {
    if (inventoryData.length === 0) {
        showToast('No inventory loaded yet. Go to Import & Optimize and load data first.', 'warning');
        return;
    }
    document.getElementById('saleModal').style.display = 'block';
}

function closeSaleModal() {
    document.getElementById('saleModal').style.display = 'none';
    document.getElementById('saleForm').reset();
    setTodayDate();
}

function showPurchaseModal() {
    if (inventoryData.length === 0) {
        showToast('No inventory loaded yet. Go to Import & Optimize and load data first.', 'warning');
        return;
    }
    document.getElementById('purchaseModal').style.display = 'block';
}

function closePurchaseModal() {
    document.getElementById('purchaseModal').style.display = 'none';
    document.getElementById('purchaseForm').reset();
    setTodayDate();
}

// Handle sale submission
async function handleSaleSubmit(e) {
    e.preventDefault();

    const payload = validateSaleForm();
    if (!payload) {
        showToast('Please fix highlighted fields before submitting sale.', 'warning');
        return;
    }
    
    try {
        const response = await apiFetch(`${API_BASE}/sales/record`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        
        const data = await response.json();
        
        if (data.success) {
            showToast(data.message, 'success');
            closeSaleModal();
            loadDashboard();
        } else {
            showToast(data.error || 'Unable to record sale.', 'error');
        }
    } catch (error) {
        showToast(`Error recording sale: ${error.message}`, 'error');
    }
}

// Handle purchase submission
async function handlePurchaseSubmit(e) {
    e.preventDefault();

    const payload = validatePurchaseForm();
    if (!payload) {
        showToast('Please fix highlighted fields before submitting purchase.', 'warning');
        return;
    }
    
    try {
        const response = await apiFetch(`${API_BASE}/purchases/record`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        
        const data = await response.json();
        
        if (data.success) {
            showToast(data.message, 'success');
            closePurchaseModal();
            loadDashboard();
        } else {
            showToast(data.error || 'Unable to record purchase.', 'error');
        }
    } catch (error) {
        showToast(`Error recording purchase: ${error.message}`, 'error');
    }
}

// Tab switching
function showTab(tabName) {
    // Hide all tabs
    document.querySelectorAll('.tab-pane').forEach(pane => {
        pane.classList.remove('active');
    });
    document.querySelectorAll('.tab-btn').forEach(btn => {
        btn.classList.remove('active');
    });
    
    // Show selected tab
    document.getElementById(`${tabName}Tab`).classList.add('active');
    event.target.classList.add('active');
}

// --- Item Details Modal ---
let salesChartInstance = null;

async function viewItemDetails(itemName) {
    const modal = document.getElementById('itemDetailsModal');
    document.getElementById('detailsItemName').textContent = itemName;
    document.getElementById('detailsItemStatus').textContent = '';
    document.getElementById('detailsLoadingMsg').style.display = 'block';
    document.getElementById('overviewTab').style.display = 'none';
    document.getElementById('salesTab').style.display = 'none';
    document.getElementById('purchasesTab').style.display = 'none';
    document.getElementById('detailsMetricsGrid').innerHTML = '';
    document.getElementById('recentSalesBody').innerHTML = '';
    document.getElementById('recentPurchasesBody').innerHTML = '';
    // Always open on Overview tab
    document.querySelectorAll('.details-tab').forEach(b => b.classList.remove('active'));
    document.querySelectorAll('.details-tab')[0].classList.add('active');
    modal.style.display = 'block';

    try {
        const resp = await apiFetch(`${API_BASE}/inventory/${encodeURIComponent(itemName)}/details`);
        const data = await resp.json();
        if (!data.success) throw new Error(data.error);

        document.getElementById('detailsLoadingMsg').style.display = 'none';
        document.getElementById('overviewTab').style.display = 'block';

        const item = data.item;
        const stats = data.stats;

        // Status line
        const stockStatus = item.current_stock <= 0 ? '🔴 Out of Stock'
            : item.current_stock <= (item.safety_stock || 0) ? '🟠 Critical — Below Safety Stock'
            : item.current_stock <= (item.reorder_point || 0) ? '🟡 Low — Reorder Needed'
            : '🟢 In Stock';
        document.getElementById('detailsItemStatus').textContent = stockStatus;

        // Expiry styling
        const daysExp = item.days_to_expiry;
        const expClass = daysExp == null ? '' : daysExp < 0 ? 'metric-expired' : daysExp <= 30 ? 'metric-critical' : daysExp <= 90 ? 'metric-warning' : '';

        document.getElementById('detailsMetricsGrid').innerHTML = `
            <div class="metric-card"><div class="metric-label">Current Stock</div><div class="metric-value">${item.current_stock ?? '—'}</div></div>
            <div class="metric-card"><div class="metric-label">Reorder Point</div><div class="metric-value">${item.reorder_point?.toFixed(2) ?? '—'}</div></div>
            <div class="metric-card"><div class="metric-label">Safety Stock</div><div class="metric-value">${item.safety_stock?.toFixed(2) ?? '—'}</div></div>
            <div class="metric-card"><div class="metric-label">Economic Order Qty</div><div class="metric-value">${item.eoq?.toFixed(1) ?? '—'}</div></div>
            <div class="metric-card"><div class="metric-label">Unit Cost</div><div class="metric-value">₹${item.unit_cost?.toFixed(2) ?? '—'}</div></div>
            <div class="metric-card"><div class="metric-label">Inventory Value</div><div class="metric-value">₹${stats.inventory_value.toLocaleString('en-IN')}</div></div>
            <div class="metric-card"><div class="metric-label">Avg Daily Sales</div><div class="metric-value">${stats.avg_daily_sales} units</div></div>
            <div class="metric-card"><div class="metric-label">Days of Stock Left</div><div class="metric-value">${stats.days_of_stock != null ? stats.days_of_stock + 'd' : '—'}</div></div>
            <div class="metric-card"><div class="metric-label">Total Sales (90d)</div><div class="metric-value">${stats.total_sales_90d} units</div></div>
            <div class="metric-card ${expClass}"><div class="metric-label">Next Expiry Date</div><div class="metric-value">${item.next_expiry_date ?? 'N/A'}</div></div>
            <div class="metric-card ${expClass}"><div class="metric-label">Days to Expiry</div><div class="metric-value">${daysExp != null ? daysExp + 'd' : 'N/A'}</div></div>
            <div class="metric-card"><div class="metric-label">Min / Max Stock</div><div class="metric-value">${item.min_stock ?? '—'} / ${item.max_stock ?? '—'}</div></div>
        `;

        // Reorder recommendation
        const noteEl = document.getElementById('detailsReorderNote');
        if (item.current_stock <= (item.reorder_point || 0) && item.eoq) {
            const cost = (item.eoq * (item.unit_cost || 0)).toFixed(2);
            noteEl.innerHTML = `💡 <strong>Recommendation:</strong> Reorder <strong>${item.eoq.toFixed(0)}</strong> units (EOQ) — estimated cost ₹${cost}`;
            noteEl.style.display = 'block';
        } else {
            noteEl.style.display = 'none';
        }

        // Sales chart — uses 90d data from API
        renderSalesTrendChart(data.sales_trend);

        // Recent sales table
        const salesBody = document.getElementById('recentSalesBody');
        salesBody.innerHTML = data.recent_sales.length === 0
            ? '<tr><td colspan="4" class="no-data">No sales recorded yet</td></tr>'
            : data.recent_sales.map(s => `
                <tr>
                    <td>${s.sale_date}</td>
                    <td>${s.quantity}</td>
                    <td>${s.unit_price ? '₹' + s.unit_price.toFixed(2) : '—'}</td>
                    <td>₹${(s.total_amount || 0).toFixed(2)}</td>
                </tr>`).join('');

        // Recent purchases table
        const purchasesBody = document.getElementById('recentPurchasesBody');
        purchasesBody.innerHTML = data.recent_purchases.length === 0
            ? '<tr><td colspan="5" class="no-data">No purchases recorded yet</td></tr>'
            : data.recent_purchases.map(p => `
                <tr>
                    <td>${p.purchase_date}</td>
                    <td>${p.quantity}</td>
                    <td>₹${(p.unit_cost || 0).toFixed(2)}</td>
                    <td>₹${(p.total_amount || 0).toFixed(2)}</td>
                    <td>${p.supplier || '—'}</td>
                </tr>`).join('');

    } catch (err) {
        document.getElementById('detailsLoadingMsg').style.display = 'block';
        document.getElementById('detailsLoadingMsg').textContent = '❌ Error loading details: ' + err.message;
    }
}

function renderSalesTrendChart(salesTrend) {
    if (salesChartInstance) { salesChartInstance.destroy(); salesChartInstance = null; }
    const ctx = document.getElementById('salesTrendChart').getContext('2d');
    salesChartInstance = new Chart(ctx, {
        type: 'bar',
        data: {
            labels: salesTrend.map(s => s.date),
            datasets: [{
                label: 'Units Sold',
                data: salesTrend.map(s => s.total_quantity),
                backgroundColor: 'rgba(102, 126, 234, 0.7)',
                borderColor: '#667eea',
                borderWidth: 1
            }]
        },
        options: {
            responsive: true,
            plugins: {
                legend: { display: false },
                title: { display: true, text: 'Daily Sales — Last 90 Days', font: { size: 13 } }
            },
            scales: { y: { beginAtZero: true, ticks: { precision: 0 } } }
        }
    });
}

function closeItemDetails() {
    document.getElementById('itemDetailsModal').style.display = 'none';
    if (salesChartInstance) { salesChartInstance.destroy(); salesChartInstance = null; }
}

function switchDetailsTab(tab, btn) {
    ['overview', 'sales', 'purchases'].forEach(t => {
        document.getElementById(t + 'Tab').style.display = t === tab ? 'block' : 'none';
    });
    document.querySelectorAll('.details-tab').forEach(b => b.classList.remove('active'));
    if (btn) btn.classList.add('active');
}

// Show transactions (placeholder)
function showTransactions() {
    showToast('Open Transactions tab from top navigation.', 'info');
}

// Utility function
function formatDate(dateString) {
    const date = new Date(dateString);
    const today = new Date();
    const yesterday = new Date(today);
    yesterday.setDate(yesterday.getDate() - 1);
    
    if (date.toDateString() === today.toDateString()) {
        return 'Today';
    } else if (date.toDateString() === yesterday.toDateString()) {
        return 'Yesterday';
    } else {
        return date.toLocaleDateString('en-IN');
    }
}

// Close modals when clicking outside
window.onclick = function(event) {
    const saleModal = document.getElementById('saleModal');
    const purchaseModal = document.getElementById('purchaseModal');
    const detailsModal = document.getElementById('itemDetailsModal');
    
    if (saleModal && event.target === saleModal) {
        closeSaleModal();
    }
    if (purchaseModal && event.target === purchaseModal) {
        closePurchaseModal();
    }
    if (detailsModal && event.target === detailsModal) {
        closeItemDetails();
    }
}
