const API_BASE = `${window.location.origin}/api`;
let inventoryData = [];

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

document.addEventListener('DOMContentLoaded', function () {
    setTodayDate();
    loadPageData();

    document.getElementById('refreshBtn').addEventListener('click', loadPageData);
    document.getElementById('saleForm').addEventListener('submit', handleSaleSubmit);
    document.getElementById('purchaseForm').addEventListener('submit', handlePurchaseSubmit);
});

function setTodayDate() {
    const today = new Date().toISOString().split('T')[0];
    document.getElementById('saleDate').value = today;
    document.getElementById('purchaseDate').value = today;
}

async function loadPageData() {
    await Promise.all([
        loadInventoryForDropdowns(),
        loadRecentSales(),
        loadRecentPurchases()
    ]);
}

async function loadInventoryForDropdowns() {
    try {
        const response = await fetch(`${API_BASE}/inventory`);
        const data = await response.json();

        if (data.success && data.items.length > 0) {
            inventoryData = data.items;
            populateItemDropdowns(data.items);
        } else {
            inventoryData = [];
            populateItemDropdowns([]);
        }
    } catch (error) {
        console.error('Error loading inventory:', error);
        inventoryData = [];
        populateItemDropdowns([]);
    }
}

function populateItemDropdowns(items) {
    const saleSelect = document.getElementById('saleItemName');
    const purchaseSelect = document.getElementById('purchaseItemName');

    const options = items.map(item =>
        `<option value="${item.item_name}">${item.item_name} (Stock: ${item.current_stock})</option>`
    ).join('');

    saleSelect.innerHTML = '<option value="">Select Item...</option>' + options;
    purchaseSelect.innerHTML = '<option value="">Select Item...</option>' + options;
}

function showTab(tabName, tabButton) {
    document.querySelectorAll('.tab-pane').forEach(pane => pane.classList.remove('active'));
    document.querySelectorAll('.tab-btn').forEach(btn => btn.classList.remove('active'));

    document.getElementById(`${tabName}Tab`).classList.add('active');
    tabButton.classList.add('active');
}

async function loadRecentSales() {
    try {
        const response = await fetch(`${API_BASE}/sales/recent?days=7`);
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

    if (!sales || sales.length === 0) {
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

async function loadRecentPurchases() {
    try {
        const response = await fetch(`${API_BASE}/purchases/recent?days=7`);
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

    if (!purchases || purchases.length === 0) {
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

function showSaleModal() {
    if (inventoryData.length === 0) {
        showToast('No inventory loaded. Please optimize and load inventory first.', 'warning');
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
        showToast('No inventory loaded. Please optimize and load inventory first.', 'warning');
        return;
    }

    document.getElementById('purchaseModal').style.display = 'block';
}

function closePurchaseModal() {
    document.getElementById('purchaseModal').style.display = 'none';
    document.getElementById('purchaseForm').reset();
    setTodayDate();
}

async function handleSaleSubmit(e) {
    e.preventDefault();

    const payload = validateSaleForm();
    if (!payload) {
        showToast('Please fix highlighted fields before submitting sale.', 'warning');
        return;
    }

    try {
        const response = await fetch(`${API_BASE}/sales/record`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });

        const data = await response.json();

        if (data.success) {
            showToast(data.message, 'success');
            closeSaleModal();
            loadPageData();
        } else {
            showToast(data.error || 'Unable to record sale.', 'error');
        }
    } catch (error) {
        showToast(`Error recording sale: ${error.message}`, 'error');
    }
}

async function handlePurchaseSubmit(e) {
    e.preventDefault();

    const payload = validatePurchaseForm();
    if (!payload) {
        showToast('Please fix highlighted fields before submitting purchase.', 'warning');
        return;
    }

    try {
        const response = await fetch(`${API_BASE}/purchases/record`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });

        const data = await response.json();

        if (data.success) {
            showToast(data.message, 'success');
            closePurchaseModal();
            loadPageData();
        } else {
            showToast(data.error || 'Unable to record purchase.', 'error');
        }
    } catch (error) {
        showToast(`Error recording purchase: ${error.message}`, 'error');
    }
}

function formatDate(dateString) {
    const date = new Date(dateString);
    const today = new Date();
    const yesterday = new Date(today);
    yesterday.setDate(yesterday.getDate() - 1);

    if (date.toDateString() === today.toDateString()) {
        return 'Today';
    }

    if (date.toDateString() === yesterday.toDateString()) {
        return 'Yesterday';
    }

    return date.toLocaleDateString('en-IN');
}

window.onclick = function (event) {
    const saleModal = document.getElementById('saleModal');
    const purchaseModal = document.getElementById('purchaseModal');

    if (event.target === saleModal) {
        closeSaleModal();
    }

    if (event.target === purchaseModal) {
        closePurchaseModal();
    }
};