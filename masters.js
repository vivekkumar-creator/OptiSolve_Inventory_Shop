// ═══════════════════════════════════════════════════════════════════════════
// OptiSolve Masters Management - JavaScript
// Handles CRUD operations for Units, Packing, Items, Customers, Suppliers
// ═══════════════════════════════════════════════════════════════════════════

document.addEventListener('DOMContentLoaded', async () => {
    console.log('Masters page loaded');
    
    // Check authentication
    const userInfo = await checkAuth();
    if (!userInfo) {
        window.location.href = 'index.html';
        return;
    }
    
    // Update navbar
    document.getElementById('navUserName').textContent = userInfo.email;
    document.getElementById('navLogoutBtn').addEventListener('click', logout);
    
    // Initialize tabs and forms
    initializeMasterTabs();
    initializeForms();
    
    // Load all masters
    await loadAllMasters();
});

// ═══════════════════════════════════════════════════════════════════
// Tab Navigation
// ═══════════════════════════════════════════════════════════════════

function initializeMasterTabs() {
    const tabButtons = document.querySelectorAll('.master-tab-btn');
    
    tabButtons.forEach(btn => {
        btn.addEventListener('click', (e) => {
            const masterType = btn.dataset.master;
            
            // Update active button
            tabButtons.forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            
            // Update active section
            document.querySelectorAll('.master-section').forEach(sec => {
                sec.style.display = 'none';
            });
            document.getElementById(`section-${masterType}`).style.display = 'block';
        });
    });
}

// ═══════════════════════════════════════════════════════════════════
// Form Initialization & Submission Handlers
// ═══════════════════════════════════════════════════════════════════

function initializeForms() {
    // Units
    document.getElementById('addUnitBtn').addEventListener('click', () => {
        clearForm('unitForm');
        document.getElementById('unitForm').style.display = 'block';
    });
    document.getElementById('unitForm').addEventListener('submit', handleSaveUnit);
    
    // Packing
    document.getElementById('addPackingBtn').addEventListener('click', () => {
        clearForm('packingForm');
        document.getElementById('packingForm').style.display = 'block';
    });
    document.getElementById('packingForm').addEventListener('submit', handleSavePackingType);
    
    // Items
    document.getElementById('addItemBtn').addEventListener('click', () => {
        clearForm('itemForm');
        document.getElementById('itemForm').style.display = 'block';
    });
    document.getElementById('itemForm').addEventListener('submit', handleSaveItem);
    
    // Customers
    document.getElementById('addCustomerBtn').addEventListener('click', () => {
        clearForm('customerForm');
        document.getElementById('customerForm').style.display = 'block';
    });
    document.getElementById('customerForm').addEventListener('submit', handleSaveCustomer);
    
    // Suppliers
    document.getElementById('addSupplierBtn').addEventListener('click', () => {
        clearForm('supplierForm');
        document.getElementById('supplierForm').style.display = 'block';
    });
    document.getElementById('supplierForm').addEventListener('submit', handleSaveSupplier);
}

function clearForm(formId) {
    document.getElementById(formId).reset();
    document.getElementById(formId.replace('Form', 'Message')).textContent = '';
}

// ═══════════════════════════════════════════════════════════════════
// Load All Masters on Page Init
// ═══════════════════════════════════════════════════════════════════

async function loadAllMasters() {
    try {
        // Seed defaults if not already done
        await seedDefaults();
        
        // Load all master data
        await Promise.all([
            loadUnits(),
            loadPackingTypes(),
            loadItems(),
            loadCustomers(),
            loadSuppliers()
        ]);
    } catch (error) {
        console.error('Error loading masters:', error);
        showNotification('Error loading master data', 'error');
    }
}

async function seedDefaults() {
    try {
        const response = await fetch('/api/masters/seed-defaults', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' }
        });
        const data = await response.json();
        if (!data.success && response.status !== 409) {
            console.warn('Seed defaults response:', data);
        }
    } catch (error) {
        console.warn('Could not seed defaults:', error);
    }
}

// ═══════════════════════════════════════════════════════════════════
// Loading Functions
// ═══════════════════════════════════════════════════════════════════

async function loadUnits() {
    try {
        const response = await fetch('/api/masters/units');
        const data = await response.json();
        
        if (data.success) {
            const units = data.units || [];
            const tbody = document.getElementById('unitsTableBody');
            
            if (units.length === 0) {
                tbody.innerHTML = '<tr><td colspan="5" class="table-empty">No units found</td></tr>';
            } else {
                tbody.innerHTML = units.map(unit => `
                    <tr>
                        <td><strong>${unit.unit_code}</strong></td>
                        <td>${unit.unit_name}</td>
                        <td>${unit.short_name || '—'}</td>
                        <td>${unit.decimal_places || 2}</td>
                        <td><span class="status-active">✓ Active</span></td>
                    </tr>
                `).join('');
            }
            
            // Populate dropdowns
            const unitSelects = document.querySelectorAll('#itemUnit');
            unitSelects.forEach(select => {
                select.innerHTML = '<option value="">Select Unit</option>' +
                    units.map(u => `<option value="${u.unit_id}">${u.unit_code} - ${u.unit_name}</option>`).join('');
            });
        }
    } catch (error) {
        console.error('Error loading units:', error);
        document.getElementById('unitsTableBody').innerHTML = '<tr><td colspan="5" class="table-error">Error loading units</td></tr>';
    }
}

async function loadPackingTypes() {
    try {
        const response = await fetch('/api/masters/packing-types');
        const data = await response.json();
        
        if (data.success) {
            const packings = data.packing_types || [];
            const tbody = document.getElementById('packingTableBody');
            
            if (packings.length === 0) {
                tbody.innerHTML = '<tr><td colspan="3" class="table-empty">No packing types found</td></tr>';
            } else {
                tbody.innerHTML = packings.map(packing => `
                    <tr>
                        <td><strong>${packing.packing_name}</strong></td>
                        <td>${packing.packing_short_code || '—'}</td>
                        <td><span class="status-active">✓ Active</span></td>
                    </tr>
                `).join('');
            }
            
            // Populate dropdowns
            const packingSelects = document.querySelectorAll('#itemPacking');
            packingSelects.forEach(select => {
                select.innerHTML = '<option value="">Select Packing</option>' +
                    packings.map(p => `<option value="${p.packing_type_id}">${p.packing_name}</option>`).join('');
            });
        }
    } catch (error) {
        console.error('Error loading packing types:', error);
        document.getElementById('packingTableBody').innerHTML = '<tr><td colspan="3" class="table-error">Error loading packing types</td></tr>';
    }
}

async function loadItems() {
    try {
        const response = await fetch('/api/masters/items');
        const data = await response.json();
        
        if (data.success) {
            const items = data.items || [];
            const tbody = document.getElementById('itemsTableBody');
            
            if (items.length === 0) {
                tbody.innerHTML = '<tr><td colspan="8" class="table-empty">No items found</td></tr>';
            } else {
                tbody.innerHTML = items.map(item => `
                    <tr>
                        <td><strong>${item.item_code}</strong></td>
                        <td>${item.item_name}</td>
                        <td>${item.hsn_code || '—'}</td>
                        <td>${item.company || '—'}</td>
                        <td>₹${(item.mrp || 0).toFixed(2)}</td>
                        <td>₹${(item.purchase_rate || 0).toFixed(2)}</td>
                        <td>${item.gst_slab || 18}%</td>
                        <td><span class="status-active">✓ Active</span></td>
                    </tr>
                `).join('');
            }
        }
    } catch (error) {
        console.error('Error loading items:', error);
        document.getElementById('itemsTableBody').innerHTML = '<tr><td colspan="8" class="table-error">Error loading items</td></tr>';
    }
}

async function loadCustomers() {
    try {
        const response = await fetch('/api/masters/customers');
        const data = await response.json();
        
        if (data.success) {
            const customers = data.customers || [];
            const tbody = document.getElementById('customersTableBody');
            
            if (customers.length === 0) {
                tbody.innerHTML = '<tr><td colspan="8" class="table-empty">No customers found</td></tr>';
            } else {
                tbody.innerHTML = customers.map(cust => `
                    <tr>
                        <td><strong>${cust.customer_code}</strong></td>
                        <td>${cust.customer_name}</td>
                        <td>${cust.customer_type || '—'}</td>
                        <td>${cust.phone || '—'}</td>
                        <td>${cust.city || '—'}</td>
                        <td>₹${(cust.credit_limit || 0).toFixed(2)}</td>
                        <td>₹${(cust.outstanding || 0).toFixed(2)}</td>
                        <td><span class="status-active">✓ Active</span></td>
                    </tr>
                `).join('');
            }
        }
    } catch (error) {
        console.error('Error loading customers:', error);
        document.getElementById('customersTableBody').innerHTML = '<tr><td colspan="8" class="table-error">Error loading customers</td></tr>';
    }
}

async function loadSuppliers() {
    try {
        const response = await fetch('/api/masters/suppliers');
        const data = await response.json();
        
        if (data.success) {
            const suppliers = data.suppliers || [];
            const tbody = document.getElementById('suppliersTableBody');
            
            if (suppliers.length === 0) {
                tbody.innerHTML = '<tr><td colspan="8" class="table-empty">No suppliers found</td></tr>';
            } else {
                tbody.innerHTML = suppliers.map(supp => `
                    <tr>
                        <td><strong>${supp.supplier_code}</strong></td>
                        <td>${supp.supplier_name}</td>
                        <td>${supp.phone || '—'}</td>
                        <td>${supp.city || '—'}</td>
                        <td>${supp.drug_license_no || '—'}</td>
                        <td>₹${(supp.credit_limit || 0).toFixed(2)}</td>
                        <td>₹${(supp.outstanding || 0).toFixed(2)}</td>
                        <td><span class="status-active">✓ Active</span></td>
                    </tr>
                `).join('');
            }
        }
    } catch (error) {
        console.error('Error loading suppliers:', error);
        document.getElementById('suppliersTableBody').innerHTML = '<tr><td colspan="8" class="table-error">Error loading suppliers</td></tr>';
    }
}

// ═══════════════════════════════════════════════════════════════════
// Save Handlers
// ═══════════════════════════════════════════════════════════════════

async function handleSaveUnit(e) {
    e.preventDefault();
    
    const payload = {
        unit_code: document.getElementById('unitCode').value,
        unit_name: document.getElementById('unitName').value,
        short_name: document.getElementById('unitShortName').value,
        decimal_places: parseInt(document.getElementById('unitDecimalPlaces').value) || 2
    };
    
    try {
        const response = await fetch('/api/masters/units', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        
        const data = await response.json();
        const msgEl = document.getElementById('unitMessage');
        
        if (data.success) {
            msgEl.textContent = '✓ Unit saved successfully';
            msgEl.className = 'form-message success';
            setTimeout(() => {
                document.getElementById('unitForm').style.display = 'none';
                loadUnits();
            }, 1000);
        } else {
            msgEl.textContent = '✗ ' + (data.message || 'Error saving unit');
            msgEl.className = 'form-message error';
        }
    } catch (error) {
        const msgEl = document.getElementById('unitMessage');
        msgEl.textContent = '✗ Error: ' + error.message;
        msgEl.className = 'form-message error';
    }
}

async function handleSavePackingType(e) {
    e.preventDefault();
    
    const payload = {
        packing_name: document.getElementById('packingName').value,
        short_code: document.getElementById('packingShortCode').value
    };
    
    try {
        const response = await fetch('/api/masters/packing-types', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        
        const data = await response.json();
        const msgEl = document.getElementById('packingMessage');
        
        if (data.success) {
            msgEl.textContent = '✓ Packing type saved successfully';
            msgEl.className = 'form-message success';
            setTimeout(() => {
                document.getElementById('packingForm').style.display = 'none';
                loadPackingTypes();
            }, 1000);
        } else {
            msgEl.textContent = '✗ ' + (data.message || 'Error saving packing type');
            msgEl.className = 'form-message error';
        }
    } catch (error) {
        const msgEl = document.getElementById('packingMessage');
        msgEl.textContent = '✗ Error: ' + error.message;
        msgEl.className = 'form-message error';
    }
}

async function handleSaveItem(e) {
    e.preventDefault();
    
    const payload = {
        item_code: document.getElementById('itemCode').value,
        item_name: document.getElementById('itemName').value,
        hsn_code: document.getElementById('itemHsnCode').value,
        sac_code: document.getElementById('itemSacCode').value,
        gst_slab: parseFloat(document.getElementById('itemGstSlab').value),
        company: document.getElementById('itemCompany').value,
        manufacturer: document.getElementById('itemManufacturer').value,
        unit_id: parseInt(document.getElementById('itemUnit').value) || null,
        packing_type_id: parseInt(document.getElementById('itemPacking').value) || null,
        qty_per_pack: parseFloat(document.getElementById('itemPackingQty').value) || 1,
        mrp: parseFloat(document.getElementById('itemMrp').value) || 0,
        purchase_rate: parseFloat(document.getElementById('itemPurchaseRate').value) || 0,
        selling_rate: parseFloat(document.getElementById('itemSellingRate').value) || 0,
        shelf_life_days: parseInt(document.getElementById('itemShelfLife').value) || null,
        rack_location: document.getElementById('itemRackLocation').value,
        min_stock: parseFloat(document.getElementById('itemMinStock').value) || 0,
        max_stock: parseFloat(document.getElementById('itemMaxStock').value) || 0,
        reorder_qty: parseFloat(document.getElementById('itemReorderQty').value) || 0,
        schedule_h: document.getElementById('itemScheduleH').checked,
        schedule_h1: document.getElementById('itemScheduleH1').checked,
        schedule_x: document.getElementById('itemScheduleX').checked,
        is_narcotic: document.getElementById('itemNarcotic').checked,
        requires_prescription: document.getElementById('itemRequiresPrescription').checked
    };
    
    try {
        const response = await fetch('/api/masters/items', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        
        const data = await response.json();
        const msgEl = document.getElementById('itemMessage');
        
        if (data.success) {
            msgEl.textContent = '✓ Item saved successfully';
            msgEl.className = 'form-message success';
            setTimeout(() => {
                document.getElementById('itemForm').style.display = 'none';
                loadItems();
            }, 1000);
        } else {
            msgEl.textContent = '✗ ' + (data.message || 'Error saving item');
            msgEl.className = 'form-message error';
        }
    } catch (error) {
        const msgEl = document.getElementById('itemMessage');
        msgEl.textContent = '✗ Error: ' + error.message;
        msgEl.className = 'form-message error';
    }
}

async function handleSaveCustomer(e) {
    e.preventDefault();
    
    const payload = {
        customer_code: document.getElementById('customerCode').value,
        customer_name: document.getElementById('customerName').value,
        customer_type: document.getElementById('customerType').value,
        phone: document.getElementById('customerPhone').value,
        email: document.getElementById('customerEmail').value,
        gstin: document.getElementById('customerGstin').value,
        address: document.getElementById('customerAddress').value,
        city: document.getElementById('customerCity').value,
        state: document.getElementById('customerState').value,
        postal_code: document.getElementById('customerPostalCode').value,
        credit_limit: parseFloat(document.getElementById('customerCreditLimit').value) || 0,
        credit_days: parseInt(document.getElementById('customerCreditDays').value) || 0
    };
    
    try {
        const response = await fetch('/api/masters/customers', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        
        const data = await response.json();
        const msgEl = document.getElementById('customerMessage');
        
        if (data.success) {
            msgEl.textContent = '✓ Customer saved successfully';
            msgEl.className = 'form-message success';
            setTimeout(() => {
                document.getElementById('customerForm').style.display = 'none';
                loadCustomers();
            }, 1000);
        } else {
            msgEl.textContent = '✗ ' + (data.message || 'Error saving customer');
            msgEl.className = 'form-message error';
        }
    } catch (error) {
        const msgEl = document.getElementById('customerMessage');
        msgEl.textContent = '✗ Error: ' + error.message;
        msgEl.className = 'form-message error';
    }
}

async function handleSaveSupplier(e) {
    e.preventDefault();
    
    const payload = {
        supplier_code: document.getElementById('supplierCode').value,
        supplier_name: document.getElementById('supplierName').value,
        phone: document.getElementById('supplierPhone').value,
        email: document.getElementById('supplierEmail').value,
        gstin: document.getElementById('supplierGstin').value,
        drug_license_no: document.getElementById('supplierDrugLicense').value,
        address: document.getElementById('supplierAddress').value,
        city: document.getElementById('supplierCity').value,
        state: document.getElementById('supplierState').value,
        postal_code: document.getElementById('supplierPostalCode').value,
        credit_limit: parseFloat(document.getElementById('supplierCreditLimit').value) || 0,
        credit_days: parseInt(document.getElementById('supplierCreditDays').value) || 0
    };
    
    try {
        const response = await fetch('/api/masters/suppliers', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        
        const data = await response.json();
        const msgEl = document.getElementById('supplierMessage');
        
        if (data.success) {
            msgEl.textContent = '✓ Supplier saved successfully';
            msgEl.className = 'form-message success';
            setTimeout(() => {
                document.getElementById('supplierForm').style.display = 'none';
                loadSuppliers();
            }, 1000);
        } else {
            msgEl.textContent = '✗ ' + (data.message || 'Error saving supplier');
            msgEl.className = 'form-message error';
        }
    } catch (error) {
        const msgEl = document.getElementById('supplierMessage');
        msgEl.textContent = '✗ Error: ' + error.message;
        msgEl.className = 'form-message error';
    }
}

// ═══════════════════════════════════════════════════════════════════
// Shared Utilities
// ═══════════════════════════════════════════════════════════════════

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

function logout() {
    fetch('/api/logout', { method: 'POST' }).then(() => {
        window.location.href = 'index.html';
    });
}

function showNotification(message, type = 'info') {
    const notification = document.createElement('div');
    notification.className = `notification notification-${type}`;
    notification.textContent = message;
    document.body.appendChild(notification);
    
    setTimeout(() => {
        notification.remove();
    }, 3000);
}
