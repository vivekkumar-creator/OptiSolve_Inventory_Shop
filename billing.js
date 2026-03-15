// ═══════════════════════════════════════════════════════════════════════════
// OptiSolve Billing System - JavaScript
// Handles bill creation, item management, GST calculation, credit checks
// ═══════════════════════════════════════════════════════════════════════════

let currentBillId = null;
let billItems = [];
let selectedItem = null;

document.addEventListener('DOMContentLoaded', async () => {
    console.log('Billing page loaded');
    
    // Check authentication
    const userInfo = await checkAuth();
    if (!userInfo) {
        window.location.href = 'index.html';
        return;
    }
    
    // Initialize billing system
    await initializeBilling();
});

async function initializeBilling() {
    try {
        // Load customers and payment modes in parallel
        await Promise.all([
            loadCustomers(),
            loadPaymentModes(),
            createNewBill()
        ]);
        
        // Set up event listeners
        setupEventListeners();
    } catch (error) {
        console.error('Error initializing billing:', error);
        showStatus('Error initializing billing system', 'error');
    }
}

// ═══════════════════════════════════════════════════════════════════════════
// Event Listeners
// ═══════════════════════════════════════════════════════════════════════════

function setupEventListeners() {
    // Customer selection
    document.getElementById('customerSelect').addEventListener('change', handleCustomerSelect);
    
    // Item search
    document.getElementById('itemSearch').addEventListener('input', debounce(handleItemSearch, 300));
    
    // Add to cart
    document.getElementById('addToCartBtn').addEventListener('click', handleAddToCart);
    
    // Finalize bill
    document.getElementById('finalizeBillBtn').addEventListener('click', handleFinalizeBill);
    
    // Reset bill
    document.getElementById('resetBillBtn').addEventListener('click', resetBill);
    
    // Update totals on discount change
    document.getElementById('discountAmount').addEventListener('change', updateTotal);
}

// ═══════════════════════════════════════════════════════════════════════════
// Customer Management
// ═══════════════════════════════════════════════════════════════════════════

async function loadCustomers() {
    try {
        const response = await fetch('/api/masters/customers');
        const data = await response.json();
        
        if (data.success) {
            const customers = data.customers || [];
            const select = document.getElementById('customerSelect');
            
            select.innerHTML = '<option value="">-- Select or Create Customer --</option>' +
                customers.map(c => `<option value="${c.customer_id}" data-credit-limit="${c.credit_limit || 0}" data-outstanding="${c.outstanding || 0}">${c.customer_code} - ${c.customer_name}</option>`).join('');
        }
    } catch (error) {
        console.error('Error loading customers:', error);
    }
}

async function handleCustomerSelect(e) {
    const customerId = e.target.value;
    if (!customerId) {
        document.getElementById('customerDetails').style.display = 'none';
        return;
    }
    
    const option = e.target.selectedOptions[0];
    const creditLimit = parseFloat(option.dataset.creditLimit) || 0;
    const outstanding = parseFloat(option.dataset.outstanding) || 0;
    const available = creditLimit - outstanding;
    
    document.getElementById('customerCreditLimit').textContent = `₹${creditLimit.toFixed(2)}`;
    document.getElementById('customerOutstanding').textContent = `₹${outstanding.toFixed(2)}`;
    document.getElementById('customerAvailableCredit').textContent = `₹${Math.max(0, available).toFixed(2)}`;
    document.getElementById('customerDetails').style.display = 'block';
}

// ═══════════════════════════════════════════════════════════════════════════
// Item Search & Selection
// ═══════════════════════════════════════════════════════════════════════════

async function handleItemSearch(e) {
    const searchText = (e.target.value || '').trim().toLowerCase();
    if (!searchText) {
        document.getElementById('searchResults').style.display = 'none';
        return;
    }
    
    try {
        const response = await fetch('/api/masters/items');
        const data = await response.json();
        
        if (data.success) {
            const items = data.items || [];
            const filtered = items.filter(item => 
                item.item_name.toLowerCase().includes(searchText) ||
                item.item_code.toLowerCase().includes(searchText)
            ).slice(0, 10);
            
            const resultsList = document.getElementById('itemsList');
            resultsList.innerHTML = filtered.map(item => `
                <div class="search-result-item" onclick="selectItem(${item.item_id}, '${item.item_name}', ${item.gst_slab || 18}, ${item.selling_rate || 0})">
                    <div class="item-info">
                        <strong>${item.item_name}</strong>
                        <small>${item.item_code}</small>
                    </div>
                    <div class="item-price">
                        ₹${(item.selling_rate || 0).toFixed(2)}
                    </div>
                </div>
            `).join('');
            
            document.getElementById('searchResults').style.display = 'block';
        }
    } catch (error) {
        console.error('Error searching items:', error);
    }
}

function selectItem(itemId, itemName, gstSlab, sellingRate) {
    selectedItem = { itemId, itemName, gstSlab };
    
    document.getElementById('selectedItemName').value = itemName;
    document.getElementById('itemUnitPrice').value = sellingRate.toFixed(2);
    document.getElementById('itemQuantity').value = 1;
    document.getElementById('itemBatchNumber').value = '';
    document.getElementById('itemExpiryDate').value = '';
    
    document.getElementById('itemDetailsForm').style.display = 'block';
    document.getElementById('searchResults').style.display = 'none';
    document.getElementById('itemSearch').value = '';
}

// ═══════════════════════════════════════════════════════════════════════════
// Shopping Cart Management
// ═══════════════════════════════════════════════════════════════════════════

async function handleAddToCart() {
    if (!selectedItem) {
        showStatus('Please select an item', 'error');
        return;
    }
    
    const quantity = parseFloat(document.getElementById('itemQuantity').value);
    const unitPrice = parseFloat(document.getElementById('itemUnitPrice').value);
    const batchNumber = document.getElementById('itemBatchNumber').value;
    const expiryDate = document.getElementById('itemExpiryDate').value;
    
    if (quantity <= 0 || unitPrice < 0) {
        showStatus('Invalid quantity or price', 'error');
        return;
    }
    
    try {
        const response = await fetch('/api/billing/add-item', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                bill_id: currentBillId,
                item_id: selectedItem.itemId,
                quantity,
                unit_price: unitPrice,
                gst_slab: selectedItem.gstSlab,
                batch_number: batchNumber,
                expiry_date: expiryDate
            })
        });
        
        const data = await response.json();
        if (data.success) {
            billItems.push({
                bill_item_id: data.bill_item_id,
                item_name: selectedItem.itemName,
                quantity,
                unit_price: unitPrice,
                gst_slab: selectedItem.gstSlab,
                gst_amount: (unitPrice * quantity * selectedItem.gstSlab) / 100,
                item_total: (unitPrice * quantity) + ((unitPrice * quantity * selectedItem.gstSlab) / 100)
            });
            
            renderCart();
            updateTotal();
            document.getElementById('itemDetailsForm').style.display = 'none';
            selectedItem = null;
            showStatus('Item added to bill ✓', 'success');
        } else {
            showStatus('Error adding item: ' + data.error, 'error');
        }
    } catch (error) {
        console.error('Error adding to cart:', error);
        showStatus('Error adding item', 'error');
    }
}

function renderCart() {
    const tbody = document.getElementById('cartTableBody');
    
    if (billItems.length === 0) {
        tbody.innerHTML = '<tr id="emptyCart"><td colspan="6" style="text-align:center; color:#999;">No items added yet</td></tr>';
        return;
    }
    
    // Remove empty cart message if it exists
    const emptyMsg = document.getElementById('emptyCart');
    if (emptyMsg) emptyMsg.remove();
    
    tbody.innerHTML = billItems.map((item, idx) => `
        <tr>
            <td>${item.item_name}</td>
            <td>${item.quantity.toFixed(2)}</td>
            <td>₹${item.unit_price.toFixed(2)}</td>
            <td>${item.gst_slab}%</td>
            <td>₹${item.item_total.toFixed(2)}</td>
            <td>
                <button onclick="removeFromCart(${idx})" class="btn-remove">✕ Remove</button>
            </td>
        </tr>
    `).join('');
}

function removeFromCart(index) {
    const item = billItems[index];
    
    fetch('/api/billing/remove-item', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ bill_item_id: item.bill_item_id })
    }).then(() => {
        billItems.splice(index, 1);
        renderCart();
        updateTotal();
        showStatus('Item removed from bill', 'info');
    });
}

// ═══════════════════════════════════════════════════════════════════════════
// Totals & Summary
// ═══════════════════════════════════════════════════════════════════════════

function updateTotal() {
    const subtotal = billItems.reduce((sum, item) => sum + (item.unit_price * item.quantity), 0);
    const totalGST = billItems.reduce((sum, item) => sum + item.gst_amount, 0);
    const discount = parseFloat(document.getElementById('discountAmount').value) || 0;
    const total = subtotal + totalGST - discount;
    
    document.getElementById('summarySubtotal').textContent = `₹${subtotal.toFixed(2)}`;
    document.getElementById('summaryGST').textContent = `₹${totalGST.toFixed(2)}`;
    document.getElementById('summaryTotal').textContent = `₹${Math.max(0, total).toFixed(2)}`;
}

// ═══════════════════════════════════════════════════════════════════════════
// Bill Operations
// ═══════════════════════════════════════════════════════════════════════════

async function createNewBill() {
    try {
        const today = new Date().toISOString().split('T')[0];
        const response = await fetch('/api/billing/create-bill', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                bill_date: today
            })
        });
        
        const data = await response.json();
        if (data.success) {
            currentBillId = data.bill_id;
            billItems = [];
            renderCart();
            updateTotal();
        }
    } catch (error) {
        console.error('Error creating bill:', error);
    }
}

async function handleFinalizeBill() {
    if (billItems.length === 0) {
        showStatus('Add items before finalizing bill', 'error');
        return;
    }
    
    const customerId = document.getElementById('customerSelect').value;
    const paymentMode = document.getElementById('paymentMode').value;
    const discount = parseFloat(document.getElementById('discountAmount').value) || 0;
    
    if (!paymentMode) {
        showStatus('Select payment mode', 'error');
        return;
    }
    
    try {
        const response = await fetch('/api/billing/finalize-bill', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                bill_id: currentBillId,
                discount_amount: discount
            })
        });
        
        const data = await response.json();
        if (data.success) {
            showStatus('Bill finalized successfully! ✓', 'success');
            setTimeout(() => {
                resetBill();
            }, 1500);
        } else {
            showStatus('Error finalizing bill: ' + data.error, 'error');
        }
    } catch (error) {
        console.error('Error finalizing bill:', error);
        showStatus('Error finalizing bill', 'error');
    }
}

function resetBill() {
    createNewBill();
    document.getElementById('customerSelect').value = '';
    document.getElementById('paymentMode').value = '';
    document.getElementById('discountAmount').value = 0;
    document.getElementById('customerDetails').style.display = 'none';
    document.getElementById('itemDetailsForm').style.display = 'none';
    document.getElementById('itemSearch').value = '';
    selectedItem = null;
    showStatus('Bill reset', 'info');
}

// ═══════════════════════════════════════════════════════════════════════════
// Utilities
// ═══════════════════════════════════════════════════════════════════════════

async function loadPaymentModes() {
    try {
        const response = await fetch('/api/masters/payment-modes');
        const data = await response.json();
        
        if (data.success) {
            const modes = data.payment_modes || [];
            const select = document.getElementById('paymentMode');
            
            select.innerHTML = '<option value="">Select payment mode</option>' +
                modes.map(m => `<option value="${m.payment_mode_id}">${m.mode_name}</option>`).join('');
        }
    } catch (error) {
        console.error('Error loading payment modes:', error);
    }
}

async function checkAuth() {
    try {
        const response = await fetch('/api/auth/me');
        if (!response.ok) return null;
        const data = await response.json();
        return data.success ? data.user : null;
    } catch (error) {
        console.error('Auth check failed:', error);
        return null;
    }
}

function showStatus(message, type = 'info') {
    const msgEl = document.getElementById('statusMessage');
    msgEl.textContent = message;
    msgEl.className = `status-message ${type}`;
    
    if (type === 'success') {
        setTimeout(() => msgEl.textContent = '', 3000);
    }
}

function debounce(func, delay) {
    let timeout;
    return function (...args) {
        clearTimeout(timeout);
        timeout = setTimeout(() => func(...args), delay);
    };
}
