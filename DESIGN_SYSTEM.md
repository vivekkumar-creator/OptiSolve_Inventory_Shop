# OptiSolve Zoho-Style Design System
## Medical Inventory Shop - Complete UI/UX Framework

---

## 🎨 COLOR PALETTE

### Primary Colors (Medical + Health Theme)
```
Primary Green:    #2FAE60  (Health, Growth, Action)
Accent Blue:      #0D8DBC  (Trust, Professional, Analytics)
Success Green:    #25C26B  (Positive, Confirmed, Approved)
Warning Orange:   #FF9800  (Alert, Caution, Review)
Danger Red:       #E74C3C  (Error, Critical, Stop)
Info Blue:        #3498DB  (Information, Help)
```

### Neutral Colors
```
White:            #FFFFFF  (Main background)
Light Gray:       #F5F7FA  (Cards, sections)
Medium Gray:      #E8EEF5  (Borders, dividers)
Dark Gray:        #4A5568  (Text, labels)
Text Dark:        #2D3748  (Headings, body)
```

### Brand Colors
```
Medical Blue:     #1E5BA8  (Secondary CTAs, highlights)
Hospital Teal:    #16A085  (Tertiary actions)
```

---

## 📐 LAYOUT STRUCTURE

### Sidebar Navigation Design
```
┌─────────────────────────────────────────────────────────┐
│                    TOP HEADER BAR (60px)                 │
│ Logo | Shop Name |                    User Menu          │
├────────────────┬────────────────────────────────────────┤
│                │                                         │
│   SIDEBAR      │         MAIN CONTENT AREA               │
│  (250px, Collapse)                                       │
│                │                                         │
│ Home           │     Dashboard / Page Content            │
│ ├─ Dashboard   │                                         │
│ ├─ Billing     │     With cards, forms, tables           │
│ ├─ Inventory   │                                         │
│ ├─ Purchase    │                                         │
│ ├─ Reports     │                                         │
│ ├─ Accounts    │                                         │
│ ├─ Settings    │                                         │
│ └─ Help        │                                         │
│                │                                         │
└────────────────┴────────────────────────────────────────┘
```

### Responsive Behavior
- **Desktop (1024px+):** Full sidebar visible, content wide
- **Tablet (768px-1024px):** Collapsed sidebar (icons), content adjusts
- **Mobile (<768px):** Hidden sidebar (hamburger), full-width content

---

## 🎯 COMPONENT LIBRARY

### 1. BUTTONS

#### Primary Button (Green - Main Actions)
```html
<button class="btn btn-primary">
  <span class="icon">+</span> Add Item
</button>
```
- Background: #2FAE60
- Text: White, 14px, 600 weight
- Padding: 10px 20px
- Hover: #25A858 (darker green)
- Disabled: #BDC3C7 (gray)

#### Secondary Button (Blue - Alternative Actions)
```html
<button class="btn btn-secondary">Save Draft</button>
```
- Background: #0D8DBC
- Text: White, 14px, 600 weight
- Hover: #0A76A0 (darker blue)

#### Outline Button (Bordered - Neutral Actions)
```html
<button class="btn btn-outline">Cancel</button>
```
- Background: Transparent
- Border: 1px #E8EEF5
- Text: #2D3748
- Hover: Background: #F5F7FA

#### Danger Button (Red - Destructive Actions)
```html
<button class="btn btn-danger">Delete Item</button>
```
- Background: #E74C3C
- Text: White
- Hover: #C0392B

#### Icon Button (Floating Action)
```html
<button class="btn btn-icon" title="Edit">✎</button>
```
- Size: 40px x 40px
- Background: #F5F7FA
- Hover: #E8EEF5

---

### 2. CARDS & SECTIONS

#### Stat Card (Dashboard metrics)
```html
<div class="card card-stat">
  <div class="stat-icon">📊</div>
  <h3 class="stat-label">Total Sales</h3>
  <p class="stat-value">₹2,45,890</p>
  <p class="stat-change" style="color: #25C26B;">↑ 12% vs last month</p>
</div>
```
- Background: #F5F7FA (light)
- Border: None
- Shadow: 0 1px 3px rgba(0,0,0,0.08)
- Padding: 20px
- Rounded: 6px

#### Section Card (Forms, lists)
```html
<div class="card card-section">
  <h3 class="card-title">Billing Information</h3>
  <div class="card-body">
    <!-- Content -->
  </div>
</div>
```
- Background: #FFFFFF
- Border: 1px #E8EEF5
- Shadow: 0 2px 6px rgba(0,0,0,0.06)
- Padding: 24px
- Rounded: 6px

#### Highlighted Card (Important info)
```html
<div class="card card-highlight">
  <p>⚠️ 5 items expiring this week</p>
</div>
```
- Background: #FFFBEA (light warning)
- Border-left: 4px #FF9800
- Padding: 16px

---

### 3. FORMS & INPUTS

#### Text Input
```html
<div class="form-group">
  <label class="form-label">Item Name</label>
  <input type="text" class="form-input" placeholder="Enter item name">
</div>
```
- Background: #FFFFFF
- Border: 1px #E8EEF5
- Focus Border: 2px #2FAE60
- Focus Shadow: 0 0 0 3px rgba(47, 174, 96, 0.1)
- Padding: 10px 12px
- Rounded: 4px
- Font: 14px, #2D3748

#### Select Dropdown
```html
<div class="form-group">
  <label class="form-label">Supplier</label>
  <select class="form-select">
    <option>Select supplier...</option>
  </select>
</div>
```
- Same styling as text input
- Arrow: Custom green (#2FAE60) on hover

#### Checkbox & Radio
```html
<div class="form-check">
  <input type="checkbox" id="isActive" class="form-check-input">
  <label for="isActive" class="form-check-label">Active Item</label>
</div>
```
- Checkbox: 16x16px, border #E8EEF5
- Checked: Green background (#2FAE60), white checkmark
- Radio: Circular version

#### Required Field Indicator
```html
<label class="form-label">
  Item Name
  <span class="required" aria-label="required">*</span>
</label>
```
- Color: #E74C3C (red)

---

### 4. TABLES

#### Data Table
```html
<table class="data-table">
  <thead>
    <tr class="table-header">
      <th>Item Name</th>
      <th>Qty</th>
      <th>Rate</th>
      <th>Health</th>
      <th>Actions</th>
    </tr>
  </thead>
  <tbody>
    <tr class="table-row">
      <td>Paracetamol 500mg</td>
      <td>120</td>
      <td>₹8.50</td>
      <td><span class="badge badge-success">In Stock</span></td>
      <td>
        <button class="action-btn">Edit</button>
        <button class="action-btn">Delete</button>
      </td>
    </tr>
  </tbody>
</table>
```
- Header Background: #2FAE60 (green)
- Header Text: White, bold
- Row Alt Background: #F5F7FA (alternating)
- Border: 1px #E8EEF5
- Padding: 12px
- Hover Row: Light green tint (#F0F8F5)

#### Inline Table Actions
- Edit (pencil icon): Blue (#0D8DBC)
- Delete (trash icon): Red (#E74C3C)
- View (eye icon): Gray (#4A5568)

---

### 5. BADGES & STATUS INDICATORS

#### Badge Types
```html
<span class="badge badge-success">In Stock</span>
<span class="badge badge-warning">Low Stock</span>
<span class="badge badge-danger">Out of Stock</span>
<span class="badge badge-info">New Batch</span>
<span class="badge badge-pending">Pending Approval</span>
```

- **Success (Green):** #25C26B background, #FFFFFF text
- **Warning (Orange):** #FF9800 background, #FFFFFF text
- **Danger (Red):** #E74C3C background, #FFFFFF text
- **Info (Blue):** #3498DB background, #FFFFFF text
- **Pending (Gray):** #4A5568 background, #FFFFFF text

Styling:
- Padding: 4px 12px
- Border-radius: 12px (pill shape)
- Font: 12px, 600 weight

---

### 6. ALERTS & NOTIFICATIONS

#### Alert Box
```html
<div class="alert alert-success">
  <span class="alert-icon">✓</span>
  <p class="alert-message">Bill saved successfully!</p>
</div>
```

Types:
- **Success:** Background #E8F5E9, Border #25C26B, Text #1B5E20
- **Warning:** Background #FFFBEA, Border #FF9800, Text #E65100
- **Error:** Background #FCE4E4, Border #E74C3C, Text #B71C1C
- **Info:** Background #E3F2FD, Border #3498DB, Text #0D47A1

Positioning:
- Fixed top: `position: fixed; top: 80px; right: 20px; width: 380px; z-index: 1000;`
- Auto-dismiss after 5 seconds

---

### 7. MODALS & DIALOGS

#### Modal Overlay & Dialog
```html
<div class="modal-overlay" id="modal">
  <div class="modal card">
    <div class="modal-header">
      <h2 class="modal-title">Add New Item</h2>
      <button class="modal-close">×</button>
    </div>
    <div class="modal-body">
      <!-- Form content -->
    </div>
    <div class="modal-footer">
      <button class="btn btn-outline">Cancel</button>
      <button class="btn btn-primary">Save Item</button>
    </div>
  </div>
</div>
```

Styling:
- Overlay: Background rgba(0,0,0,0.4), fullscreen
- Modal: White card, 500px-600px width, centered
- Max-height: 90vh, scrollable if needed
- Header: Padding 20px, border-bottom #E8EEF5
- Footer: Padding 20px, border-top #E8EEF5, buttons right-aligned

---

### 8. PAGINATION

```html
<div class="pagination">
  <button class="pagin-item disabled">« Previous</button>
  <button class="pagin-item active">1</button>
  <button class="pagin-item">2</button>
  <button class="pagin-item">3</button>
  <button class="pagin-item">Next »</button>
</div>
```

Styling:
- Item width: 36px, height: 36px
- Border: 1px #E8EEF5
- Active: Background #2FAE60, text white
- Hover: Background #F5F7FA
- Disabled: Color #BDC3C7, no hover

---

### 9. NAVIGATION & SIDEBAR

#### Sidebar Menu Item
```html
<nav class="sidebar">
  <div class="sidebar-brand">
    <h2>OptiSolve</h2>
    <p class="brand-tagline">Medical Inventory</p>
  </div>
  
  <ul class="sidebar-menu">
    <li class="menu-item active">
      <a href="#" class="menu-link">
        <span class="menu-icon">📊</span>
        <span class="menu-label">Dashboard</span>
      </a>
    </li>
    <li class="menu-item">
      <a href="#" class="menu-link">
        <span class="menu-icon">💰</span>
        <span class="menu-label">Billing</span>
      </a>
    </li>
  </ul>
</nav>
```

Styling:
- Background: #FFFFFF
- Border-right: 1px #E8EEF5
- Width: 250px (expanded), 80px (collapsed)
- Active item: Left border 3px #2FAE60, background #F5F7FA
- Hover: Background #F5F7FA
- Icon size: 24px
- Label: 14px, font-weight 500

---

### 10. DASHBOARD WIDGETS

#### Metric Card
```html
<div class="widget widget-metric">
  <h3 class="widget-title">Total Sales (This Month)</h3>
  <p class="widget-value">₹5,42,340</p>
  <p class="widget-footer">↑ 18% vs last month</p>
</div>
```

#### Chart Widget
```html
<div class="widget widget-chart">
  <h3 class="widget-title">Sales Trend</h3>
  <canvas id="salesChart"></canvas>
  <p class="widget-footer">Last 30 days</p>
</div>
```

Widget Styling:
- Background: #FFFFFF card
- Padding: 20px
- Border: 1px #E8EEF5
- Shadow: 0 2px 6px rgba(0,0,0,0.06)
- Rounded: 6px
- Grid: 3-4 columns on desktop, 1-2 on tablet, 1 on mobile

---

### 11. FORMS - LAYOUT PATTERNS

#### Single Column Form
```html
<form class="form form-layout-single">
  <div class="form-row">
    <div class="form-col">
      <label>Item Name</label>
      <input type="text">
    </div>
  </div>
  <div class="form-row">
    <div class="form-col">
      <label>Item Code</label>
      <input type="text">
    </div>
  </div>
</form>
```

#### Two Column Form
```html
<form class="form form-layout-two">
  <div class="form-row">
    <div class="form-col">
      <label>Item Name</label>
      <input type="text">
    </div>
    <div class="form-col">
      <label>Item Code</label>
      <input type="text">
    </div>
  </div>
  <div class="form-row">
    <div class="form-col">
      <label>HSN Code</label>
      <input type="text">
    </div>
    <div class="form-col">
      <label>Unit</label>
      <select></select>
    </div>
  </div>
</form>
```

#### Three Column Form
```html
<form class="form form-layout-three">
  <!-- Same pattern, 3 columns per row -->
</form>
```

Form Layout Options:
- Single: Full width inputs
- Two: 50% width columns, gap 16px
- Three: 33% width columns, gap 16px
- Responsive: Two → One on tablet, One on mobile

---

## 🎨 TYPOGRAPHY

### Font Stack
```css
Body Font: 'Segoe UI', Tahoma, sans-serif
Code Font: 'Courier New', monospace
Font Weight: 400 (regular), 500 (medium), 600 (semi-bold), 700 (bold)
```

### Size Scale
```
H1 (Page Title):       28px, 700 weight, #2D3748
H2 (Section Header):   24px, 700 weight, #2D3748
H3 (Card Title):       18px, 600 weight, #2D3748
H4 (Subsection):       16px, 600 weight, #2D3748
Body Text:             14px, 400 weight, #4A5568
Label:                 12px, 600 weight, #4A5568 (UPPERCASE, letter-spacing 0.5px)
Small Text:            12px, 400 weight, #718096
Tiny Text:             11px, 400 weight, #A0AEC0
```

---

## 📏 SPACING SYSTEM

Consistent 8px-based grid:
```
4px   - Micro spacing (rarely used)
8px   - Tight spacing (small gaps)
12px  - Small spacing (form labels)
16px  - Standard spacing (between elements)
20px  - Medium spacing (card padding)
24px  - Large spacing (section padding)
32px  - Extra large spacing (between sections)
```

### Examples:
- Button padding: 10px 20px (vertical 10, horizontal 20)
- Card padding: 20px (all sides)
- Form gap: 16px (between rows)
- Section margin: 24px (between cards)

---

## 🎯 RESPONSIVE BREAKPOINTS

```css
/* Mobile First Approach */
Mobile:     0px - 480px      (1 column, full width)
Tablet:     481px - 768px    (2 columns, adjusted spacing)
Laptop:     769px - 1024px   (3-4 columns, sidebar collapsed)
Desktop:    1025px+          (4+ columns, full sidebar)
```

### Sidebar Behavior
- **Mobile/Tablet:** Hamburger menu (hidden by default)
- **Laptop:** Collapsed sidebar (icons only)
- **Desktop:** Full sidebar (visible)

### Card Grid
- **Mobile:** `grid-template-columns: 1fr;`
- **Tablet:** `grid-template-columns: repeat(2, 1fr);`
- **Laptop/Desktop:** `grid-template-columns: repeat(3, 1fr);` or `repeat(4, 1fr);`

---

## 🌟 SPECIAL COMPONENTS FOR MEDICAL

### Batch Status Indicator
```html
<div class="batch-status">
  <span class="status-badge status-good">Good Stock (120 units)</span>
  <span class="expiry-info">Expires: 15-Jun-2026</span>
</div>
```
- Good: Green (#25C26B)
- Expiring Soon (30 days): Orange (#FF9800)
- Expired: Red (#E74C3C)

### Credit Limit Indicator
```html
<div class="credit-info">
  <p>Available Credit: <span class="credit-amount">₹50,000</span></p>
  <div class="credit-bar">
    <div class="credit-used" style="width: 60%;"></div>
  </div>
  <p class="credit-status">Used: ₹30,000 of ₹50,000 (60%)</p>
</div>
```
- Bar Color: #2FAE60 if low usage, #FF9800 if 70-90%, #E74C3C if >90%

### Stock Health Indicator
```html
<div class="stock-health">
  <span class="health-icon">📈</span>
  <p>Healthy</p>
</div>
```
- Healthy (>50% of max): Green, ✓ emoji
- Low (<25% of max): Orange, ⚠️ emoji
- Critical (<10% of max): Red, ✗ emoji

### Expiry Timeline (for Phase 4)
```html
<div class="expiry-timeline">
  <div class="timeline-item status-good">
    <span class="timeline-marker"></span>
    <p>30 items - Good till 31-Dec-2026</p>
  </div>
  <div class="timeline-item status-warning">
    <span class="timeline-marker"></span>
    <p>15 items - Expiring in 30 days (31-May-2026)</p>
  </div>
  <div class="timeline-item status-danger">
    <span class="timeline-marker"></span>
    <p>5 items - EXPIRED (use in returns only)</p>
  </div>
</div>
```

---

## 🚀 IMPLEMENTATION PHASES

### Phase-by-Phase Design Rollout

#### Phase 0: System Settings
- Modern dashboard with Zoho cards
- Sidebar navigation (left)
- Company, Shop, User, Role management pages
- Settings forms with 2-column layout

#### Phase 1: Masters (Redesign)
- Items master with batch table
- Customer master (credit info display)
- Supplier master with rate card
- Modern forms, responsive tables

#### Phase 2: Billing (Redesign)
- Modern billing form (grid-based)
- Cart table with inline actions
- Summary card with clean layout
- Status messages with alerts

#### Phase 3: Purchase
- Purchase order form
- GRN receipt form with batch validation
- Supplier rates table
- Modern modals for item selection

#### Phase 4: Batch & Expiry
- Batch dashboard with status cards
- Expiry alerts with timeline
- Batch ledger with movement history

#### Phases 5-12
- Returns, Accounts, Reports, Tax, Mobile, etc.
- Same design system applied consistently

---

## 📚 DESIGN TOKENS

### Color Variable Names (CSS)
```css
:root {
  --color-primary: #2FAE60;        /* Primary green */
  --color-primary-dark: #25A858;   /* Hover/active */
  --color-primary-light: #E8F5E9;  /* Backgrounds */
  
  --color-accent: #0D8DBC;         /* Secondary blue */
  --color-accent-dark: #0A76A0;
  --color-accent-light: #E3F2FD;
  
  --color-success: #25C26B;
  --color-warning: #FF9800;
  --color-danger: #E74C3C;
  --color-info: #3498DB;
  
  --color-text-dark: #2D3748;      /* Headings */
  --color-text-body: #4A5568;      /* Body text */
  --color-text-light: #718096;     /* Secondary */
  
  --color-bg-white: #FFFFFF;       /* Main background */
  --color-bg-light: #F5F7FA;       /* Card background */
  --color-border: #E8EEF5;         /* Borders */
  
  /* Spacing */
  --spacing-xs: 4px;
  --spacing-sm: 8px;
  --spacing-md: 12px;
  --spacing-lg: 16px;
  --spacing-xl: 20px;
  --spacing-2xl: 24px;
  --spacing-3xl: 32px;
  
  /* Border radius */
  --radius-sm: 4px;
  --radius-md: 6px;
  --radius-lg: 8px;
  --radius-full: 9999px;
  
  /* Shadows */
  --shadow-sm: 0 1px 3px rgba(0, 0, 0, 0.08);
  --shadow-md: 0 2px 6px rgba(0, 0, 0, 0.06);
  --shadow-lg: 0 4px 12px rgba(0, 0, 0, 0.1);
}
```

---

## ✅ CHECKLIST FOR IMPLEMENTATION

- [ ] Create `system-base.css` with all design tokens
- [ ] Create `system-components.css` with all component styles
- [ ] Create `system-layout.css` with grid, sidebar, responsive
- [ ] Create `system-responsive.css` with media queries
- [ ] Create `system-medical.css` with medical-specific components
- [ ] Build Phase 0 HTML pages using design system
- [ ] Test responsive on mobile/tablet/desktop
- [ ] Create component demo page (`components.html`)
- [ ] Document color swatches, icon library
- [ ] Redesign Phase 1 (Masters) using same system
- [ ] Redesign Phase 2 (Billing) using same system
- [ ] Continue for Phases 3-12

---

**This design system ensures:**
✅ Consistent look across all 12 phases
✅ Professional Zoho-like appearance
✅ Responsive on all devices
✅ Accessibility (WCAG AA)
✅ Fast user onboarding
✅ Medical shop context (batch/expiry colors, credit indicators)
✅ Scalable component library

**Ready to build Phase 0 with this design system?**

