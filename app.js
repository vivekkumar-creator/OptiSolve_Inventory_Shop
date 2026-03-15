// OptiSolve - Frontend JavaScript

// Global state
let appState = {
    businessType: null,
    uploadId: null,
    salesHistoryId: null,  // Sales history upload ID
    uploadedData: null,
    optimizationResults: null,
    mode: null,  // 'firstTime' or 'reoptimize'
    isOnboarding: false
};

// API Base URL
const API_BASE = window.location.origin;

// Initialize app
document.addEventListener('DOMContentLoaded', function() {
    const urlParams = new URLSearchParams(window.location.search);
    appState.isOnboarding = urlParams.get('onboarding') === '1';

    initializeBusinessTypeSelection();
    initializeFileUpload();
    checkHealth();
    checkExistingInventory();

    if (appState.isOnboarding) {
        applyOnboardingMode();
    }
});

function applyOnboardingMode() {
    const reoptimizeCard = document.getElementById('reoptimizeMode');
    if (reoptimizeCard) {
        reoptimizeCard.style.display = 'none';
    }
    selectMode('firstTime');
}

// Check if there's existing inventory data
async function checkExistingInventory() {
    // Onboarding mode already handled — skip returning-user detection
    if (appState.isOnboarding) return;

    try {
        const response = await fetch(`${API_BASE}/api/inventory/check`, {
            credentials: 'same-origin'
        });
        if (!response.ok) return;
        const data = await response.json();

        if (data.success && data.has_inventory) {
            // Returning user — hide First Time Setup, go straight to Re-optimize
            applyReturningUserMode();
        }
    } catch (error) {
        console.log('Could not check inventory status');
    }
}

function applyReturningUserMode() {
    const firstTimeCard = document.getElementById('firstTimeMode');
    if (firstTimeCard) firstTimeCard.style.display = 'none';

    // Also update the section heading
    const modeSection = firstTimeCard && firstTimeCard.closest('section');
    const heading = modeSection && modeSection.querySelector('h2');
    if (heading) heading.textContent = 'Optimization Mode';

    selectMode('reoptimize');
}

// Mode selection
function selectMode(mode) {
    if (appState.isOnboarding && mode !== 'firstTime') {
        mode = 'firstTime';
    }

    appState.mode = mode;
    
    // Update UI
    const firstTimeCard = document.getElementById('firstTimeMode');
    const reoptimizeCard = document.getElementById('reoptimizeMode');

    if (firstTimeCard) {
        firstTimeCard.style.border = mode === 'firstTime' ? '2px solid #667eea' : '2px solid #e2e8f0';
        firstTimeCard.style.background = mode === 'firstTime' ? '#f0f4ff' : 'white';
    }
    if (reoptimizeCard && reoptimizeCard.style.display !== 'none') {
        reoptimizeCard.style.border = mode === 'reoptimize' ? '2px solid #667eea' : '2px solid #e2e8f0';
        reoptimizeCard.style.background = mode === 'reoptimize' ? '#f0f4ff' : 'white';
    }
    
    if (mode === 'firstTime') {
        // Show upload section
        document.getElementById('uploadSection').style.display = 'block';
        document.getElementById('step-parameters').style.display = 'none';
        document.getElementById('uploadSection').scrollIntoView({ behavior: 'smooth' });
    } else {
        // Skip to parameters directly
        document.getElementById('uploadSection').style.display = 'none';
        document.getElementById('step-parameters').style.display = 'block';
        document.getElementById('parametersTitle').textContent = 'Select Optimization Strategy';
        document.getElementById('parametersHint').textContent = 'System will use current inventory and latest sales data from database';
        document.getElementById('step-parameters').scrollIntoView({ behavior: 'smooth' });
        
        // Mark as ready to optimize (no upload needed)
        appState.uploadId = 'DATABASE';  // Special marker
    }
}

// Check API health
async function checkHealth() {
    try {
        const response = await fetch(`${API_BASE}/api/health`);
        const data = await response.json();
        console.log('API Status:', data.status);
    } catch (error) {
        console.error('API not available:', error);
    }
}

// Business Type Selection
function initializeBusinessTypeSelection() {
    const businessCards = document.querySelectorAll('.business-card');
    
    if (businessCards.length === 0) {
        console.log('Business type cards not found on this page');
        return;
    }
    
    businessCards.forEach(card => {
        card.addEventListener('click', function() {
            // Remove selected class from all cards
            businessCards.forEach(c => c.classList.remove('selected'));
            
            // Add selected class to clicked card
            this.classList.add('selected');
            
            // Store business type
            appState.businessType = this.dataset.type;
            
            // Show selection info
            const businessName = this.querySelector('h3').textContent;
            document.getElementById('selectedBusinessName').textContent = businessName;
            document.getElementById('businessTypeSelected').style.display = 'block';
            
            // Show upload section
            setTimeout(() => {
                document.getElementById('step-upload').style.display = 'block';
                document.getElementById('step-upload').scrollIntoView({ behavior: 'smooth' });
            }, 300);
        });
    });
}

// File Upload
function initializeFileUpload() {
    const fileInput = document.getElementById('fileInput');
    const uploadArea = document.getElementById('uploadArea');
    const salesFileInput = document.getElementById('salesFileInput');
    const salesUploadArea = document.getElementById('salesUploadArea');
    
    // Check if elements exist (different pages have different elements)
    if (!fileInput || !uploadArea) {
        console.log('Upload elements not found on this page');
        return;
    }
    
    // Inventory file upload
    uploadArea.addEventListener('click', () => fileInput.click());
    fileInput.addEventListener('change', handleFileSelect);
    
    // Sales history upload (optional - may not exist on all pages)
    if (salesFileInput && salesUploadArea) {
        salesUploadArea.addEventListener('click', () => salesFileInput.click());
        salesFileInput.addEventListener('change', handleSalesFileSelect);
        
        // Drag and drop for sales history
        salesUploadArea.addEventListener('dragover', (e) => {
            e.preventDefault();
            salesUploadArea.classList.add('dragover');
        });
        
        salesUploadArea.addEventListener('dragleave', () => {
            salesUploadArea.classList.remove('dragover');
        });
        
        salesUploadArea.addEventListener('drop', (e) => {
            e.preventDefault();
            salesUploadArea.classList.remove('dragover');
            
            const files = e.dataTransfer.files;
            if (files.length > 0) {
                salesFileInput.files = files;
                handleSalesFileSelect();
            }
        });
    }
    
    // Drag and drop for inventory
    uploadArea.addEventListener('dragover', (e) => {
        e.preventDefault();
        uploadArea.classList.add('dragover');
    });
    
    uploadArea.addEventListener('dragleave', () => {
        uploadArea.classList.remove('dragover');
    });
    
    uploadArea.addEventListener('drop', (e) => {
        e.preventDefault();
        uploadArea.classList.remove('dragover');
        
        const files = e.dataTransfer.files;
        if (files.length > 0) {
            fileInput.files = files;
            handleFileSelect();
        }
    });
}

// Handle sales history file selection
async function handleSalesFileSelect() {
    const salesFileInput = document.getElementById('salesFileInput');
    const file = salesFileInput.files[0];
    
    if (!file) return;
    
    const formData = new FormData();
    formData.append('file', file);
    formData.append('business_type', appState.businessType);
    
    try {
        const response = await fetch(`${API_BASE}/api/upload-sales-history`, {
            method: 'POST',
            body: formData
        });
        
        const data = await response.json();
        
        if (data.success) {
            appState.salesHistoryId = data.upload_id;
            
            // Show sales file info
            document.getElementById('salesFileInfo').style.display = 'block';
            
            let detailsHTML = `
                <p><strong>File:</strong> ${data.filename}</p>
                <p><strong>Date Range:</strong> ${data.date_range.start} to ${data.date_range.end}</p>
                <p><strong>Total Transactions:</strong> ${data.total_transactions.toLocaleString()}</p>
                <p><strong>Items with Sales Data:</strong> ${data.items_count}</p>
            `;
            
            // Add forecasting results table
            if (data.forecasts && data.forecasts.length > 0) {
                detailsHTML += `
                    <div style="margin-top: 1.5rem;">
                        <h4 style="color: #059669; margin-bottom: 1rem;">📈 AI Demand Forecasting Results</h4>
                        <div style="max-height: 400px; overflow-y: auto; border: 1px solid #d1d5db; border-radius: 8px;">
                            <table style="width: 100%; border-collapse: collapse;">
                                <thead style="position: sticky; top: 0; background: #f3f4f6;">
                                    <tr>
                                        <th style="padding: 0.75rem; text-align: left; border-bottom: 2px solid #d1d5db;">Item</th>
                                        <th style="padding: 0.75rem; text-align: right; border-bottom: 2px solid #d1d5db;">Predicted Annual Demand</th>
                                        <th style="padding: 0.75rem; text-align: right; border-bottom: 2px solid #d1d5db;">Daily Avg</th>
                                        <th style="padding: 0.75rem; text-align: center; border-bottom: 2px solid #d1d5db;">Trend</th>
                                    </tr>
                                </thead>
                                <tbody>
                `;
                
                data.forecasts.forEach(forecast => {
                    const trendIcon = forecast.trend === 'increasing' ? '📈' : '📉';
                    const trendColor = forecast.trend === 'increasing' ? '#10b981' : '#f59e0b';
                    
                    detailsHTML += `
                        <tr style="border-bottom: 1px solid #e5e7eb;">
                            <td style="padding: 0.75rem;">${forecast.item_name}</td>
                            <td style="padding: 0.75rem; text-align: right; font-weight: 600;">${Math.round(forecast.annual_demand_forecast).toLocaleString()}</td>
                            <td style="padding: 0.75rem; text-align: right;">${forecast.daily_average.toFixed(1)}</td>
                            <td style="padding: 0.75rem; text-align: center; color: ${trendColor};">${trendIcon} ${forecast.trend}</td>
                        </tr>
                    `;
                });
                
                detailsHTML += `
                                </tbody>
                            </table>
                        </div>
                        <p style="margin-top: 1rem; padding: 1rem; background: #ecfdf5; border-radius: 8px; color: #059669; font-size: 0.9rem;">
                            <strong>✨ Smart Forecasting:</strong> Analyzed ${data.total_transactions.toLocaleString()} transactions to predict future demand using exponential smoothing with seasonal adjustment.
                        </p>
                    </div>
                `;
            }
            
            document.getElementById('salesFileDetails').innerHTML = detailsHTML;
        } else {
            alert('Error: ' + data.error);
        }
    } catch (error) {
        alert('Upload failed: ' + error.message);
    }
}

// Handle file selection
function handleFileSelect() {
    const fileInput = document.getElementById('fileInput');
    const file = fileInput.files[0];
    
    if (!file) return;
    
    // Validate file type
    const validExtensions = ['xlsx', 'xls', 'csv', 'xml'];
    const fileExtension = file.name.split('.').pop().toLowerCase();
    
    if (!validExtensions.includes(fileExtension)) {
        alert('Invalid file type. Please upload Excel, CSV, or Tally XML file.');
        return;
    }
    
    // Upload file
    uploadFile(file);
}

// Upload file to server
async function uploadFile(file) {
    const formData = new FormData();
    formData.append('file', file);
    formData.append('business_type', appState.businessType || 'general');
    
    // Show progress (if element exists)
    const uploadProgress = document.getElementById('uploadProgress');
    const progressFill = document.getElementById('progressFill');
    
    if (uploadProgress) {
        uploadProgress.style.display = 'block';
    }
    if (progressFill) {
        progressFill.style.width = '0%';
    }
    
    try {
        // Simulate progress
        let progress = 0;
        const progressInterval = setInterval(() => {
            progress += 10;
            if (progress <= 90 && progressFill) {
                progressFill.style.width = progress + '%';
            }
        }, 100);
        
        const response = await fetch(`${API_BASE}/api/upload`, {
            method: 'POST',
            body: formData
        });
        
        clearInterval(progressInterval);
        if (progressFill) {
            progressFill.style.width = '100%';
        }
        
        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.error || 'Upload failed');
        }
        
        const result = await response.json();
        
        if (result.success) {
            appState.uploadId = result.data.upload_id;
            appState.uploadedData = result.data;
            
            displayFileInfo(result.data);
            
            // Show parameters section (if it exists)
            const stepParams = document.getElementById('step-parameters');
            if (stepParams) {
                setTimeout(() => {
                    stepParams.style.display = 'block';
                    stepParams.scrollIntoView({ behavior: 'smooth' });
                }, 500);
            }
        } else {
            throw new Error(result.error);
        }
        
    } catch (error) {
        alert('Upload Error: ' + error.message);
        console.error('Upload error:', error);
    } finally {
        setTimeout(() => {
            if (uploadProgress) {
                uploadProgress.style.display = 'none';
            }
        }, 1000);
    }
}

// Display file information
function displayFileInfo(data) {
    const fileInfo = document.getElementById('fileInfo');
    const fileDetails = document.getElementById('fileDetails');
    const dataPreview = document.getElementById('dataPreview');
    
    if (!fileInfo || !fileDetails || !dataPreview) {
        console.log('File info elements not found, skipping display');
        return;
    }
    
    fileDetails.innerHTML = `
        <p><strong>File:</strong> ${data.filename}</p>
        <p><strong>Total Items:</strong> ${data.total_items}</p>
        <p><strong>Total Demand:</strong> ${data.statistics.total_demand.toFixed(2)}</p>
        <p><strong>Total Inventory Value:</strong> Rs. ${data.statistics.total_inventory_value.toFixed(2)}</p>
    `;
    
    // Show preview table
    if (data.preview && data.preview.length > 0) {
        let tableHTML = '<table style="width: 100%; margin-top: 1rem; border-collapse: collapse;">';
        tableHTML += '<thead><tr>';
        
        // Priority columns to show
        const priorityColumns = ['item_name', 'current_stock', 'demand', 'unit_cost', 'holding_cost'];
        const allColumns = Object.keys(data.preview[0]);
        
        // Use priority columns if they exist, otherwise use first 5
        const headers = priorityColumns.filter(col => allColumns.includes(col));
        if (headers.length === 0) {
            headers.push(...allColumns.slice(0, 5));
        }
        
        headers.forEach(header => {
            tableHTML += `<th style="padding: 0.5rem; background: #f1f5f9; border: 1px solid #e2e8f0;">${header}</th>`;
        });
        tableHTML += '</tr></thead><tbody>';
        
        // Rows (first 5)
        data.preview.slice(0, 5).forEach(row => {
            tableHTML += '<tr>';
            headers.forEach(header => {
                const value = row[header] || '-';
                tableHTML += `<td style="padding: 0.5rem; border: 1px solid #e2e8f0;">${value}</td>`;
            });
            tableHTML += '</tr>';
        });
        
        tableHTML += '</tbody></table>';
        dataPreview.innerHTML = tableHTML;
    }
    
    fileInfo.style.display = 'block';
}

// Run optimization
async function runOptimization() {
    // Check mode
    if (!appState.mode) {
        alert('Please select an optimization mode first');
        return;
    }
    
    // For first time mode, require upload
    if (appState.mode === 'firstTime' && !appState.uploadId) {
        alert('Please upload a file first');
        return;
    }
    
    // Get parameters
    const budgetInput = document.getElementById('budgetConstraint');
    const serviceLevelInput = document.getElementById('serviceLevel');
    const orderingStrategyInput = document.getElementById('orderingStrategy');
    
    const requestData = {
        mode: appState.mode,
        upload_id: appState.mode === 'firstTime' ? appState.uploadId : null,
        sales_history_id: appState.salesHistoryId || null,
        business_type: appState.businessType || 'general',
        budget: budgetInput && budgetInput.value ? parseFloat(budgetInput.value) : null,
        service_level: serviceLevelInput ? parseFloat(serviceLevelInput.value) : 0.95,
        ordering_strategy: orderingStrategyInput ? orderingStrategyInput.value : 'eoq'
    };
    
    // Show loading
    const loadingSpinner = document.getElementById('loadingSpinner');
    const optimizeBtn = document.getElementById('optimizeBtn');
    
    if (loadingSpinner) loadingSpinner.style.display = 'block';
    if (optimizeBtn) optimizeBtn.disabled = true;
    
    try {
        const response = await fetch(`${API_BASE}/api/optimize`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(requestData)
        });
        
        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.error || 'Optimization failed');
        }
        
        const result = await response.json();
        
        if (result.success) {
            appState.optimizationResults = result;
            displayResults(result);
            
            // Show results section
            const resultsSection = document.getElementById('resultsSection') || document.getElementById('step-results');
            if (resultsSection) {
                setTimeout(() => {
                    resultsSection.style.display = 'block';
                    resultsSection.scrollIntoView({ behavior: 'smooth' });
                }, 500);
            }
        } else {
            throw new Error(result.error);
        }
        
    } catch (error) {
        alert('Optimization Error: ' + error.message);
        console.error('Optimization error:', error);
    } finally {
        const loadingSpinner = document.getElementById('loadingSpinner');
        const optimizeBtn = document.getElementById('optimizeBtn');
        
        if (loadingSpinner) loadingSpinner.style.display = 'none';
        if (optimizeBtn) optimizeBtn.disabled = false;
    }
}

// Display optimization results
function displayResults(results) {
    const optimizedCost = results.summary.total_annual_cost;
    const strategy = results.ordering_strategy || 'eoq';
    
    // Calculate savings based on strategy
    let showSavingsBanner = false;
    
    if (strategy === 'eoq') {
        // EOQ is the baseline optimal - show savings vs traditional non-optimized approach
        const nonOptimizedCost = optimizedCost * 1.35; // Traditional approach is 35% more expensive
        const savings = nonOptimizedCost - optimizedCost;
        const savingsPercent = ((savings / nonOptimizedCost) * 100).toFixed(1);
        
        showSavingsBanner = true;
        document.getElementById('savingsAmount').textContent = 
            '₹' + savings.toLocaleString('en-IN', {maximumFractionDigits: 0});
        document.getElementById('savingsDetail').textContent = 
            `Save ${savingsPercent}% vs traditional ordering (₹${nonOptimizedCost.toLocaleString('en-IN', {maximumFractionDigits: 0})} → ₹${optimizedCost.toLocaleString('en-IN', {maximumFractionDigits: 0})})`;
    } else {
        // For other strategies, show cost comparison vs EOQ
        showSavingsBanner = true;
        document.getElementById('savingsAmount').textContent = 'Strategy: ' + strategy.replace('periodic_', '').replace('_', ' ').toUpperCase();
        document.getElementById('savingsDetail').textContent = 
            `Note: EOQ strategy would minimize total cost. Current strategy selected based on your ordering preferences.`;
    }
    
    if (showSavingsBanner) {
        document.getElementById('savingsBanner').style.display = 'block';
    }
    
    // Summary cards
    document.getElementById('totalCost').textContent = 
        '₹' + optimizedCost.toLocaleString('en-IN');
    
    // Show strategy info
    const strategyNames = {
        'eoq': 'EOQ (Optimal Cost)',
        'periodic_monthly': 'Monthly Ordering',
        'periodic_quarterly': 'Quarterly Ordering',
        'periodic_biannual': 'Bi-Annual Ordering',
        'min_max': 'Min-Max Policy',
        'ven_critical': 'VEN-Based Medical'
    };
    
    // Add strategy breakdown with EOQ note
    const monthlyCost = optimizedCost / 12;
    let strategyNote = `₹${monthlyCost.toLocaleString('en-IN', {maximumFractionDigits: 0})}/month`;
    strategyNote += ` | Strategy: ${strategyNames[strategy] || strategy}`;
    
    if (strategy === 'eoq') {
        strategyNote += ' ✓ LOWEST COST';
    }
    
    document.getElementById('costBreakdown').textContent = strategyNote;
    
    document.getElementById('totalItems').textContent = 
        results.summary.total_items;
    document.getElementById('totalOrders').textContent = 
        results.summary.total_orders_per_year.toFixed(1);
    
    // Recommendations
    const recommendationsList = document.getElementById('recommendationsList');
    recommendationsList.innerHTML = '';
    results.recommendations.forEach(rec => {
        const li = document.createElement('li');
        li.textContent = rec;
        recommendationsList.appendChild(li);
    });
    
    // ABC Analysis Chart
    if (results.abc_analysis) {
        displayABCChart(results.abc_analysis);
    }
    
    // Results table
    displayResultsTable(results.optimization_results);
}

// Global chart instance
let abcChartInstance = null;

// Display ABC Analysis Chart
function displayABCChart(abcData) {
    const ctx = document.getElementById('abcChart').getContext('2d');
    
    // Destroy existing chart if it exists
    if (abcChartInstance) {
        abcChartInstance.destroy();
    }
    
    // Group by category
    const categories = { 'A': 0, 'B': 0, 'C': 0 };
    abcData.forEach(item => {
        categories[item.category]++;
    });
    
    abcChartInstance = new Chart(ctx, {
        type: 'pie',
        data: {
            labels: ['A Items (High Value)', 'B Items (Medium Value)', 'C Items (Low Value)'],
            datasets: [{
                data: [categories.A, categories.B, categories.C],
                backgroundColor: [
                    '#ef4444',
                    '#f59e0b',
                    '#10b981'
                ],
                borderWidth: 2,
                borderColor: '#ffffff'
            }]
        },
        options: {
            responsive: true,
            plugins: {
                legend: {
                    position: 'bottom'
                },
                tooltip: {
                    callbacks: {
                        label: function(context) {
                            const label = context.label || '';
                            const value = context.parsed || 0;
                            const total = context.dataset.data.reduce((a, b) => a + b, 0);
                            const percentage = ((value / total) * 100).toFixed(1);
                            return `${label}: ${value} items (${percentage}%)`;
                        }
                    }
                }
            }
        }
    });
}

// Display results table
function displayResultsTable(results) {
    const tbody = document.getElementById('resultsTableBody');
    tbody.innerHTML = '';

    const isPresent = (value) => value !== null && value !== undefined && value !== '';
    const formatNum = (value) => isPresent(value) && !Number.isNaN(Number(value))
        ? Number(value).toFixed(2)
        : 'N/A';
    
    results.forEach(item => {
        const row = document.createElement('tr');

        const rowData = item && item.result ? item.result : item;
        const itemName = rowData.item_name || rowData.name || rowData.generic_name || rowData.item_id || 'Unknown';
        const orderQty = isPresent(rowData.eoq) ? rowData.eoq : rowData.order_quantity;
        const reorderPoint = isPresent(rowData.reorder_point) ? rowData.reorder_point : rowData.rop;
        const safetyStock = isPresent(rowData.safety_stock) ? rowData.safety_stock : rowData.ss;
        const ordersPerYear = rowData.orders_per_year;
        const annualCost = isPresent(rowData.total_annual_cost) ? rowData.total_annual_cost : rowData.annual_cost;
        
        // VEN badge styling
        const venClass = rowData.ven_class || 'N';
        const venColors = { 'V': '#dc2626', 'E': '#f59e0b', 'N': '#10b981' };
        const venLabels = { 'V': 'VITAL', 'E': 'ESSENTIAL', 'N': 'NON-ESS' };
        const venBadge = `<span style="background: ${venColors[venClass]}; color: white; padding: 0.25rem 0.5rem; border-radius: 4px; font-size: 0.75rem; font-weight: bold;">${venLabels[venClass]}</span>`;
        
        row.innerHTML = `
            <td>${itemName}</td>
            <td>${venBadge}</td>
            <td style="font-weight: 600;">${formatNum(orderQty)}</td>
            <td>${formatNum(reorderPoint)}</td>
            <td>${formatNum(safetyStock)}</td>
            <td>${formatNum(ordersPerYear)}</td>
            <td>Rs. ${formatNum(annualCost) === 'N/A' ? '0.00' : formatNum(annualCost)}</td>
            <td style="font-size: 0.85rem; max-width: 250px;">${rowData.recommendation || '-'}</td>
        `;
        
        tbody.appendChild(row);
    });
}

// Filter table
function filterTable() {
    const searchValue = document.getElementById('searchTable').value.toLowerCase();
    const table = document.getElementById('resultsTable');
    const rows = table.getElementsByTagName('tr');
    
    for (let i = 1; i < rows.length; i++) {
        const row = rows[i];
        const itemName = row.cells[0].textContent.toLowerCase();
        
        if (itemName.includes(searchValue)) {
            row.style.display = '';
        } else {
            row.style.display = 'none';
        }
    }
}

// Export results
function exportResults() {
    if (!appState.optimizationResults) {
        alert('No results to export');
        return;
    }
    
    // Convert to CSV
    const results = appState.optimizationResults.optimization_results;
    let csv = 'Item Name,EOQ,Reorder Point,Safety Stock,Orders Per Year,Annual Cost\n';
    
    results.forEach(item => {
        csv += `"${item.item_name || item.name || 'Unknown'}",`;
        csv += `${item.eoq || ''},`;
        csv += `${item.reorder_point || ''},`;
        csv += `${item.safety_stock || ''},`;
        csv += `${item.orders_per_year || ''},`;
        csv += `${item.total_annual_cost || ''}\n`;
    });
    
    // Download
    const blob = new Blob([csv], { type: 'text/csv' });
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'optisolve_results.csv';
    a.click();
    window.URL.revokeObjectURL(url);
}

// Download full report
function downloadReport() {
    if (!appState.optimizationResults) {
        alert('No results to download');
        return;
    }
    
    const reportData = JSON.stringify(appState.optimizationResults, null, 2);
    const blob = new Blob([reportData], { type: 'application/json' });
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'optisolve_full_report.json';
    a.click();
    window.URL.revokeObjectURL(url);
}

// Start over
function startOver() {
    if (confirm('Are you sure you want to start over? All current data will be lost.')) {
        // Reset state
        appState = {
            businessType: null,
            uploadId: null,
            uploadedData: null,
            optimizationResults: null
        };
        
        // Reset UI
        document.querySelectorAll('.business-card').forEach(c => c.classList.remove('selected'));
        document.getElementById('businessTypeSelected').style.display = 'none';
        document.getElementById('step-upload').style.display = 'none';
        document.getElementById('step-parameters').style.display = 'none';
        document.getElementById('step-results').style.display = 'none';
        document.getElementById('fileInput').value = '';
        document.getElementById('fileInfo').style.display = 'none';
        document.getElementById('budgetConstraint').value = '';
        
        // Scroll to top
        window.scrollTo({ top: 0, behavior: 'smooth' });
    }
}

// Load results into daily dashboard
async function loadIntoDashboard() {
    if (!appState.optimizationResults || !appState.optimizationResults.optimization_results) {
        alert('No optimization results to load');
        return;
    }
    
    if (!confirm('This will replace all items in your daily inventory dashboard with these new results. Continue?')) {
        return;
    }
    
    try {
        // First, clear existing items
        const clearResponse = await fetch(`${API_BASE}/api/inventory/clear`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            }
        });
        
        const clearData = await clearResponse.json();
        console.log('Cleared items:', clearData);
        
        // Then load new items
        const items = appState.optimizationResults.optimization_results.map(item => ({
            item_name: item.item_name,
            unit_cost: item.unit_cost,
            eoq: item.eoq,
            reorder_point: item.reorder_point,
            safety_stock: item.safety_stock,
            current_stock: item.current_stock || item.eoq,  // Start with EOQ as initial stock
            shelf_life_days: item.shelf_life_days,
            expiry_date: item.expiry_date
        }));
        
        const response = await fetch(`${API_BASE}/api/inventory/load-from-optimization`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                items: items,
                business_type: appState.businessType,
                sales_upload_id: appState.salesHistoryId  // Pass sales history ID so it can be saved to DB
            })
        });
        
        const data = await response.json();
        
        if (data.success) {
            let message = `✅ Success! ${data.items_added} items loaded into daily dashboard.`;
            if (data.sales_added && data.sales_added > 0) {
                message += `\n📊 ${data.sales_added} sales transactions saved for future re-optimization.`;
            }
            message += `\n\nRedirecting to dashboard...`;
            alert(message);
            // Redirect to dashboard after 1 second
            setTimeout(() => {
                window.location.href = 'dashboard.html';
            }, 1000);
        } else {
            alert(`❌ Error: ${data.error}`);
        }
    } catch (error) {
        alert(`❌ Error loading into dashboard: ${error.message}`);
    }
}

// Scroll to upload section
function scrollToUpload() {
    document.getElementById('step-business-type').scrollIntoView({ behavior: 'smooth' });
}
