/**
 * OptiSolve System API Helper
 * Centralized API communication for Phase 0 (System Administration)
 * Handles all CRUD operations for companies, shops, users, roles, and configuration
 */

// ============================================================================
// API Configuration
// ============================================================================

const API_BASE_URL = 'http://localhost:5000/api';
const API_VERSION = 'v1';
const API_TIMEOUT = 30000; // 30 seconds

// Store auth token in sessionStorage/localStorage
const getAuthToken = () => {
    return sessionStorage.getItem('auth_token') || localStorage.getItem('auth_token');
};

const setAuthToken = (token) => {
    localStorage.setItem('auth_token', token);
};

const clearAuthToken = () => {
    sessionStorage.removeItem('auth_token');
    localStorage.removeItem('auth_token');
};

// ============================================================================
// HTTP Request Wrapper
// ============================================================================

/**
 * Generic HTTP request handler
 * @param {string} method - HTTP method (GET, POST, PUT, DELETE)
 * @param {string} endpoint - API endpoint path
 * @param {object} data - Request payload (for POST/PUT)
 * @returns {Promise} Response data
 */
async function apiRequest(method, endpoint, data = null) {
    const url = `${API_BASE_URL}/${API_VERSION}${endpoint}`;
    
    const headers = {
        'Content-Type': 'application/json',
        'Accept': 'application/json'
    };

    const token = getAuthToken();
    if (token) {
        headers['Authorization'] = `Bearer ${token}`;
    }

    const options = {
        method,
        headers,
        timeout: API_TIMEOUT
    };

    if (data && (method === 'POST' || method === 'PUT')) {
        options.body = JSON.stringify(data);
    }

    try {
        const response = await fetch(url, options);
        
        if (response.status === 401) {
            // Unauthorized - clear token and redirect to login
            clearAuthToken();
            window.location.href = '/login.html';
            return;
        }

        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.message || `HTTP ${response.status}: ${response.statusText}`);
        }

        // Handle empty responses
        if (response.status === 204) {
            return null;
        }

        return await response.json();
    } catch (error) {
        console.error(`[API Error] ${method} ${endpoint}:`, error);
        throw error;
    }
}

// ============================================================================
// Company API
// ============================================================================

const Company = {
    /**
     * Get company information
     */
    getInfo: async () => {
        return apiRequest('GET', '/company');
    },

    /**
     * Update company information
     */
    update: async (data) => {
        return apiRequest('PUT', '/company', data);
    },

    /**
     * Get company license details
     */
    getLicense: async () => {
        return apiRequest('GET', '/company/license');
    },

    /**
     * Update company license
     */
    updateLicense: async (licenseNumber, validityDate) => {
        return apiRequest('PUT', '/company/license', {
            license_number: licenseNumber,
            validity_date: validityDate
        });
    },

    /**
     * Get company settings
     */
    getSettings: async () => {
        return apiRequest('GET', '/company/settings');
    },

    /**
     * Update company settings
     */
    updateSettings: async (settings) => {
        return apiRequest('PUT', '/company/settings', settings);
    }
};

// ============================================================================
// Shops API
// ============================================================================

const Shops = {
    /**
     * Get all shops
     */
    getAll: async (includeInactive = false) => {
        const params = includeInactive ? '?include_inactive=true' : '';
        return apiRequest('GET', `/shops${params}`);
    },

    /**
     * Get shop by ID
     */
    getById: async (shopId) => {
        return apiRequest('GET', `/shops/${shopId}`);
    },

    /**
     * Create new shop
     */
    create: async (shopData) => {
        return apiRequest('POST', '/shops', shopData);
    },

    /**
     * Update shop
     */
    update: async (shopId, shopData) => {
        return apiRequest('PUT', `/shops/${shopId}`, shopData);
    },

    /**
     * Delete shop (soft delete)
     */
    delete: async (shopId) => {
        return apiRequest('DELETE', `/shops/${shopId}`);
    },

    /**
     * Toggle shop status (active/inactive)
     */
    toggleStatus: async (shopId) => {
        return apiRequest('PUT', `/shops/${shopId}/toggle-status`);
    },

    /**
     * Get shop by manager ID
     */
    getByManager: async (managerId) => {
        return apiRequest('GET', `/shops/manager/${managerId}`);
    }
};

// ============================================================================
// Users API
// ============================================================================

const Users = {
    /**
     * Get all users
     */
    getAll: async (includeInactive = false) => {
        const params = includeInactive ? '?include_inactive=true' : '';
        return apiRequest('GET', `/users${params}`);
    },

    /**
     * Get user by ID
     */
    getById: async (userId) => {
        return apiRequest('GET', `/users/${userId}`);
    },

    /**
     * Create new user
     */
    create: async (userData) => {
        return apiRequest('POST', '/users', userData);
    },

    /**
     * Update user
     */
    update: async (userId, userData) => {
        return apiRequest('PUT', `/users/${userId}`, userData);
    },

    /**
     * Delete user (soft delete)
     */
    delete: async (userId) => {
        return apiRequest('DELETE', `/users/${userId}`);
    },

    /**
     * Reset user password
     */
    resetPassword: async (userId) => {
        return apiRequest('POST', `/users/${userId}/reset-password`);
    },

    /**
     * Activate/deactivate user
     */
    toggleStatus: async (userId) => {
        return apiRequest('PUT', `/users/${userId}/toggle-status`);
    },

    /**
     * Assign role to user
     */
    assignRole: async (userId, roleId) => {
        return apiRequest('PUT', `/users/${userId}/role`, {
            role_id: roleId
        });
    },

    /**
     * Assign shop to user
     */
    assignShop: async (userId, shopId) => {
        return apiRequest('PUT', `/users/${userId}/shop`, {
            shop_id: shopId
        });
    },

    /**
     * Get users by role
     */
    getByRole: async (roleId) => {
        return apiRequest('GET', `/users/role/${roleId}`);
    },

    /**
     * Get users by shop
     */
    getByShop: async (shopId) => {
        return apiRequest('GET', `/users/shop/${shopId}`);
    }
};

// ============================================================================
// Roles & Permissions API
// ============================================================================

const Roles = {
    /**
     * Get all roles
     */
    getAll: async () => {
        return apiRequest('GET', '/roles');
    },

    /**
     * Get role by ID
     */
    getById: async (roleId) => {
        return apiRequest('GET', `/roles/${roleId}`);
    },

    /**
     * Create new role
     */
    create: async (roleData) => {
        return apiRequest('POST', '/roles', roleData);
    },

    /**
     * Update role
     */
    update: async (roleId, roleData) => {
        return apiRequest('PUT', `/roles/${roleId}`, roleData);
    },

    /**
     * Delete role (if no users assigned)
     */
    delete: async (roleId) => {
        return apiRequest('DELETE', `/roles/${roleId}`);
    },

    /**
     * Get all permissions
     */
    getAllPermissions: async () => {
        return apiRequest('GET', '/permissions');
    },

    /**
     * Get permissions for a role
     */
    getPermissions: async (roleId) => {
        return apiRequest('GET', `/roles/${roleId}/permissions`);
    },

    /**
     * Update role permissions
     */
    updatePermissions: async (roleId, permissionIds) => {
        return apiRequest('PUT', `/roles/${roleId}/permissions`, {
            permission_ids: permissionIds
        });
    },

    /**
     * Check if user has permission
     */
    hasPermission: async (userId, permissionKey) => {
        return apiRequest('POST', `/roles/check-permission`, {
            user_id: userId,
            permission_key: permissionKey
        });
    },

    /**
     * Get role matrix (all roles with permissions)
     */
    getMatrix: async () => {
        return apiRequest('GET', '/roles/matrix');
    }
};

// ============================================================================
// Configuration API
// ============================================================================

const Config = {
    /**
     * Get all system settings
     */
    getAll: async () => {
        return apiRequest('GET', '/config');
    },

    /**
     * Get specific setting
     */
    get: async (key) => {
        return apiRequest('GET', `/config/${key}`);
    },

    /**
     * Update setting
     */
    update: async (key, value) => {
        return apiRequest('PUT', `/config/${key}`, { value });
    },

    /**
     * Get GST slabs
     */
    getGSTSlabs: async () => {
        return apiRequest('GET', '/config/gst-slabs');
    },

    /**
     * Update GST slabs
     */
    updateGSTSlabs: async (slabs) => {
        return apiRequest('PUT', '/config/gst-slabs', { slabs });
    },

    /**
     * Get units
     */
    getUnits: async () => {
        return apiRequest('GET', '/config/units');
    },

    /**
     * Add unit
     */
    addUnit: async (unitName, unitCode) => {
        return apiRequest('POST', '/config/units', {
            name: unitName,
            code: unitCode
        });
    },

    /**
     * Delete unit
     */
    deleteUnit: async (unitId) => {
        return apiRequest('DELETE', `/config/units/${unitId}`);
    },

    /**
     * Get packing types
     */
    getPackingTypes: async () => {
        return apiRequest('GET', '/config/packing-types');
    },

    /**
     * Add packing type
     */
    addPackingType: async (typeName) => {
        return apiRequest('POST', '/config/packing-types', {
            name: typeName
        });
    },

    /**
     * Delete packing type
     */
    deletePackingType: async (typeId) => {
        return apiRequest('DELETE', `/config/packing-types/${typeId}`);
    },

    /**
     * Get batch settings
     */
    getBatchSettings: async () => {
        return apiRequest('GET', '/config/batch-settings');
    },

    /**
     * Update batch settings
     */
    updateBatchSettings: async (settings) => {
        return apiRequest('PUT', '/config/batch-settings', settings);
    },

    /**
     * Get expiry alert configuration
     */
    getExpiryAlerts: async () => {
        return apiRequest('GET', '/config/expiry-alerts');
    },

    /**
     * Update expiry alert configuration
     */
    updateExpiryAlerts: async (settings) => {
        return apiRequest('PUT', '/config/expiry-alerts', settings);
    },

    /**
     * Get business rules
     */
    getBusinessRules: async () => {
        return apiRequest('GET', '/config/business-rules');
    },

    /**
     * Update business rules
     */
    updateBusinessRules: async (rules) => {
        return apiRequest('PUT', '/config/business-rules', rules);
    },

    /**
     * Reset to defaults
     */
    resetToDefaults: async () => {
        return apiRequest('POST', '/config/reset-defaults');
    }
};

// ============================================================================
// Backup & Data API
// ============================================================================

const Backup = {
    /**
     * Get backup status
     */
    getStatus: async () => {
        return apiRequest('GET', '/backup/status');
    },

    /**
     * Start manual backup
     */
    startBackup: async () => {
        return apiRequest('POST', '/backup/start');
    },

    /**
     * Get backup list
     */
    getList: async () => {
        return apiRequest('GET', '/backup/list');
    },

    /**
     * Restore from backup
     */
    restore: async (backupId) => {
        return apiRequest('POST', `/backup/${backupId}/restore`);
    },

    /**
     * Delete backup
     */
    delete: async (backupId) => {
        return apiRequest('DELETE', `/backup/${backupId}`);
    },

    /**
     * Export data
     */
    exportData: async (format = 'csv') => {
        return apiRequest('GET', `/backup/export?format=${format}`);
    }
};

// ============================================================================
// Dashboard API
// ============================================================================

const Dashboard = {
    /**
     * Get system metrics
     */
    getMetrics: async () => {
        return apiRequest('GET', '/dashboard/metrics');
    },

    /**
     * Get system alerts
     */
    getAlerts: async () => {
        return apiRequest('GET', '/dashboard/alerts');
    },

    /**
     * Get recent activity
     */
    getActivity: async (limit = 10) => {
        return apiRequest('GET', `/dashboard/activity?limit=${limit}`);
    },

    /**
     * Get configuration status
     */
    getConfigStatus: async () => {
        return apiRequest('GET', '/dashboard/config-status');
    },

    /**
     * Get system health
     */
    getHealth: async () => {
        return apiRequest('GET', '/dashboard/health');
    }
};

// ============================================================================
// Utility Functions
// ============================================================================

/**
 * Format API error for display
 */
function formatAPIError(error) {
    if (error.message) {
        return error.message;
    }
    return 'An unexpected error occurred. Please try again.';
}

/**
 * Show API error toast
 */
function showAPIError(error) {
    const message = formatAPIError(error);
    const alert = document.createElement('div');
    alert.className = 'alert alert-danger alert-toast';
    alert.innerHTML = `<span class="alert-icon">✕</span><p class="alert-message">${message}</p>`;
    document.body.appendChild(alert);
    setTimeout(() => alert.remove(), 5000);
}

/**
 * Show success toast
 */
function showSuccess(message) {
    const alert = document.createElement('div');
    alert.className = 'alert alert-success alert-toast';
    alert.innerHTML = `<span class="alert-icon">✓</span><p class="alert-message">${message}</p>`;
    document.body.appendChild(alert);
    setTimeout(() => alert.remove(), 3000);
}

/**
 * Show loading toast
 */
function showLoading(message) {
    const alert = document.createElement('div');
    alert.className = 'alert alert-info alert-toast';
    alert.innerHTML = `<span class="alert-icon">⏳</span><p class="alert-message">${message}</p>`;
    document.body.appendChild(alert);
    return alert;
}

/**
 * Validate email format
 */
function validateEmail(email) {
    const regex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    return regex.test(email);
}

/**
 * Validate phone format (Indian phone numbers)
 */
function validatePhone(phone) {
    const regex = /^(\+91|0)?[6-9]\d{9}$/;
    return regex.test(phone.replace(/\s|-/g, ''));
}

/**
 * Format currency (Indian Rupees)
 */
function formatCurrency(amount) {
    return new Intl.NumberFormat('en-IN', {
        style: 'currency',
        currency: 'INR',
        minimumFractionDigits: 2,
        maximumFractionDigits: 2
    }).format(amount);
}

/**
 * Format date
 */
function formatDate(dateString) {
    const date = new Date(dateString);
    return date.toLocaleDateString('en-IN', {
        year: 'numeric',
        month: 'short',
        day: 'numeric'
    });
}

/**
 * Format datetime
 */
function formatDateTime(dateString) {
    const date = new Date(dateString);
    return date.toLocaleDateString('en-IN', {
        year: 'numeric',
        month: 'short',
        day: 'numeric',
        hour: '2-digit',
        minute: '2-digit'
    });
}

/**
 * Generate random password
 */
function generatePassword(length = 12) {
    const chars = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789!@#$%';
    let password = '';
    for (let i = 0; i < length; i++) {
        password += chars.charAt(Math.floor(Math.random() * chars.length));
    }
    return password;
}

/**
 * Export object to CSV
 */
function exportToCSV(data, filename) {
    if (!Array.isArray(data) || data.length === 0) {
        console.error('Invalid data for CSV export');
        return;
    }

    const headers = Object.keys(data[0]);
    let csv = headers.join(',') + '\n';

    data.forEach(row => {
        const values = headers.map(header => {
            const value = row[header];
            if (typeof value === 'string' && value.includes(',')) {
                return `"${value}"`;
            }
            return value;
        });
        csv += values.join(',') + '\n';
    });

    const blob = new Blob([csv], { type: 'text/csv' });
    const url = window.URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = filename;
    link.click();
}

/**
 * Check if user has permission
 */
async function hasPermission(permissionKey) {
    try {
        const result = await Roles.hasPermission(getCurrentUserId(), permissionKey);
        return result.has_permission;
    } catch (error) {
        console.error('Permission check failed:', error);
        return false;
    }
}

/**
 * Get current logged-in user ID from token or session
 */
function getCurrentUserId() {
    const token = getAuthToken();
    if (!token) return null;
    
    try {
        const payload = JSON.parse(atob(token.split('.')[1]));
        return payload.user_id;
    } catch (error) {
        console.error('Failed to extract user ID from token');
        return null;
    }
}

/**
 * Get current user info
 */
function getCurrentUser() {
    const user = sessionStorage.getItem('current_user');
    return user ? JSON.parse(user) : null;
}

/**
 * Set current user info
 */
function setCurrentUser(user) {
    sessionStorage.setItem('current_user', JSON.stringify(user));
}

// ============================================================================
// Export for Use in Other Files
// ============================================================================

// For browser environments
if (typeof window !== 'undefined') {
    window.System = {
        Company,
        Shops,
        Users,
        Roles,
        Config,
        Backup,
        Dashboard,
        formatAPIError,
        showAPIError,
        showSuccess,
        showLoading,
        validateEmail,
        validatePhone,
        formatCurrency,
        formatDate,
        formatDateTime,
        generatePassword,
        exportToCSV,
        hasPermission,
        getCurrentUserId,
        getCurrentUser,
        setCurrentUser,
        getAuthToken,
        setAuthToken,
        clearAuthToken
    };
}

// For Node.js/CommonJS environments
if (typeof module !== 'undefined' && module.exports) {
    module.exports = {
        Company,
        Shops,
        Users,
        Roles,
        Config,
        Backup,
        Dashboard,
        formatAPIError,
        showAPIError,
        showSuccess,
        showLoading,
        validateEmail,
        validatePhone,
        formatCurrency,
        formatDate,
        formatDateTime,
        generatePassword,
        exportToCSV,
        hasPermission,
        getCurrentUserId,
        getCurrentUser,
        setCurrentUser,
        getAuthToken,
        setAuthToken,
        clearAuthToken
    };
}
