"""
Generate OptiSolve Calculation Methodology PDF
"""
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    HRFlowable, KeepTogether
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY
from reportlab.platypus import PageBreak
import datetime

OUTPUT = "OptiSolve_Calculation_Methodology.pdf"

# ── Colour palette ──────────────────────────────────────────────────────────
GREEN      = colors.HexColor("#1a7a4a")
LIGHT_GREEN= colors.HexColor("#e8f5ee")
DARK_GREY  = colors.HexColor("#1e293b")
MID_GREY   = colors.HexColor("#475569")
LIGHT_GREY = colors.HexColor("#f1f5f9")
ORANGE     = colors.HexColor("#d97706")
BLUE       = colors.HexColor("#1d4ed8")
RED        = colors.HexColor("#dc2626")
WHITE      = colors.white

def build_styles():
    styles = getSampleStyleSheet()
    base = styles["Normal"]
    return {
        "title":   ParagraphStyle("title",   parent=base, fontSize=22, textColor=WHITE,   alignment=TA_CENTER, spaceAfter=4, fontName="Helvetica-Bold"),
        "subtitle":ParagraphStyle("subtitle",parent=base, fontSize=12, textColor=LIGHT_GREEN, alignment=TA_CENTER, spaceAfter=2),
        "h1":      ParagraphStyle("h1",      parent=base, fontSize=14, textColor=GREEN,    spaceBefore=14, spaceAfter=6, fontName="Helvetica-Bold"),
        "h2":      ParagraphStyle("h2",      parent=base, fontSize=11, textColor=DARK_GREY, spaceBefore=10, spaceAfter=4, fontName="Helvetica-Bold"),
        "body":    ParagraphStyle("body",    parent=base, fontSize=9.5, textColor=DARK_GREY, spaceAfter=4, leading=14, alignment=TA_JUSTIFY),
        "formula": ParagraphStyle("formula", parent=base, fontSize=10, textColor=BLUE,    spaceAfter=3, fontName="Courier-Bold", leftIndent=18),
        "note":    ParagraphStyle("note",    parent=base, fontSize=8.5, textColor=MID_GREY, spaceAfter=3, leftIndent=18, leading=13),
        "bullet":  ParagraphStyle("bullet",  parent=base, fontSize=9.5, textColor=DARK_GREY, leftIndent=18, spaceAfter=3, leading=14),
        "footer":  ParagraphStyle("footer",  parent=base, fontSize=8,   textColor=MID_GREY, alignment=TA_CENTER),
    }

def section_header(text, styles):
    data = [[Paragraph(text, styles["h1"])]]
    t = Table(data, colWidths=[17*cm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,-1), LIGHT_GREEN),
        ("LINEBELOW",  (0,0), (-1,-1), 1.5, GREEN),
        ("TOPPADDING", (0,0), (-1,-1), 6),
        ("BOTTOMPADDING",(0,0),(-1,-1),6),
        ("LEFTPADDING",(0,0),(-1,-1),10),
    ]))
    return t

def formula_box(label, formula, variables, styles):
    """Renders a coloured box with formula + variable definitions."""
    rows = []
    rows.append([Paragraph(f"<b>{label}</b>", styles["h2"]), ""])
    rows.append([Paragraph(formula, styles["formula"]), ""])
    for sym, desc in variables:
        rows.append([
            Paragraph(f"<font color='#1d4ed8'><b>{sym}</b></font>", styles["body"]),
            Paragraph(desc, styles["body"])
        ])
    t = Table(rows, colWidths=[4*cm, 12.5*cm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), LIGHT_GREY),
        ("BACKGROUND", (0,1), (-1,1), colors.HexColor("#eff6ff")),
        ("SPAN",       (0,0), (1,0)),
        ("SPAN",       (0,1), (1,1)),
        ("LINEBELOW",  (0,0), (-1,-1), 0.3, colors.HexColor("#cbd5e1")),
        ("TOPPADDING", (0,0), (-1,-1), 4),
        ("BOTTOMPADDING",(0,0),(-1,-1),4),
        ("LEFTPADDING",(0,0),(-1,-1),8),
        ("VALIGN",     (0,0), (-1,-1), "TOP"),
        ("BOX",        (0,0), (-1,-1), 1, colors.HexColor("#bfdbfe")),
    ]))
    return t

def worked_example(title, rows, styles):
    header = [Paragraph("<b>Variable</b>", styles["body"]),
              Paragraph("<b>Value</b>",    styles["body"]),
              Paragraph("<b>Note</b>",     styles["body"])]
    table_rows = [header]
    for r in rows:
        table_rows.append([Paragraph(str(c), styles["body"]) for c in r])
    t = Table(table_rows, colWidths=[5*cm, 4*cm, 7.5*cm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), GREEN),
        ("TEXTCOLOR",  (0,0), (-1,0), WHITE),
        ("FONTNAME",   (0,0), (-1,0), "Helvetica-Bold"),
        ("ROWBACKGROUNDS", (0,1), (-1,-1), [WHITE, LIGHT_GREY]),
        ("GRID",       (0,0), (-1,-1), 0.4, colors.HexColor("#cbd5e1")),
        ("TOPPADDING", (0,0), (-1,-1), 4),
        ("BOTTOMPADDING",(0,0),(-1,-1),4),
        ("LEFTPADDING",(0,0),(-1,-1),6),
    ]))
    return t

def build_pdf():
    doc = SimpleDocTemplate(
        OUTPUT,
        pagesize=A4,
        leftMargin=2*cm, rightMargin=2*cm,
        topMargin=1.5*cm, bottomMargin=2*cm
    )
    S = build_styles()
    story = []

    # ── Cover Banner ──────────────────────────────────────────────────────
    cover_data = [[
        Paragraph("OptiSolve", S["title"]),
        ""
    ],[
        Paragraph("Inventory Optimisation — Calculation Methodology", S["subtitle"]),
        ""
    ],[
        Paragraph(f"Generated: {datetime.date.today().strftime('%d %B %Y')}", S["subtitle"]),
        ""
    ]]
    cover = Table(cover_data, colWidths=[13*cm, 3.5*cm])
    cover.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,-1), GREEN),
        ("SPAN",       (0,0), (1,0)),
        ("SPAN",       (0,1), (1,1)),
        ("SPAN",       (0,2), (1,2)),
        ("TOPPADDING", (0,0), (-1,-1), 8),
        ("BOTTOMPADDING",(0,0),(-1,-1),8),
        ("LEFTPADDING",(0,0),(-1,-1),14),
    ]))
    story.append(cover)
    story.append(Spacer(1, 0.5*cm))

    # ── Intro ─────────────────────────────────────────────────────────────
    story.append(Paragraph(
        "This document explains every formula OptiSolve uses to compute EOQ, Safety Stock, "
        "Reorder Point, and Total Cost. A worked example with real numbers is provided for each "
        "formula so results can be independently verified.",
        S["body"]))
    story.append(Spacer(1, 0.3*cm))

    # ═══════════════════════════════════════════════════════════════════════
    # SECTION 1 — DEMAND
    # ═══════════════════════════════════════════════════════════════════════
    story.append(section_header("1.  Demand Estimation", S))
    story.append(Spacer(1, 0.2*cm))

    story.append(Paragraph(
        "Demand (D) is the most critical input. OptiSolve uses a three-tier priority: "
        "<b>(1) Sales forecast</b> when historical sales data is uploaded; "
        "<b>(2) Intelligent estimate</b> based on current stock × business-type turnover rate; "
        "<b>(3) Business default</b> when no stock data is available.", S["body"]))
    story.append(Spacer(1, 0.2*cm))

    story.append(formula_box(
        "Demand from sales (ML Ensemble Forecast)",
        "D = SMA(30d)·(1/3) + WMA(30d)·(1/3) + EMA(30d)·(1/3)  ×  Seasonality Factor  ×  365",
        [
            ("SMA(30d)", "Simple Moving Average of daily sales over last 30 days"),
            ("WMA(30d)", "Weighted Moving Average — more recent days get higher weight"),
            ("EMA(30d)", "Exponential Moving Average (span = 30)"),
            ("Seasonal Factor", "1.0 (no seasonality) to ~1.25 (strong seasonal pattern)"),
            ("D", "Annual demand forecast (units/year)"),
        ], S))
    story.append(Spacer(1, 0.25*cm))

    story.append(formula_box(
        "Demand estimate (no sales history)",
        "D = Current Stock × Turnover Rate",
        [
            ("Current Stock", "Units currently held in inventory"),
            ("Turnover Rate", "Medical: 8×/yr  |  Retail: 12×/yr  |  Restaurant: 24×/yr  |  General: 6×/yr"),
            ("D", "Annual demand estimate (units/year), minimum 10"),
        ], S))
    story.append(Spacer(1, 0.3*cm))

    story.append(Paragraph("<b>Demand Standard Deviation (σ_annual)</b>", S["h2"]))
    story.append(Paragraph(
        "The forecaster computes a per-day standard deviation from historical daily sales, "
        "then converts it to an annual-equivalent figure that the safety-stock formula expects:", S["body"]))
    story.append(Paragraph("σ_annual = σ_daily × √365", S["formula"]))
    story.append(Paragraph(
        "When no sales history exists, σ_annual defaults to 20 % of the annual demand: "
        "σ_annual = D × 0.20", S["note"]))

    # ═══════════════════════════════════════════════════════════════════════
    # SECTION 2 — EOQ
    # ═══════════════════════════════════════════════════════════════════════
    story.append(PageBreak())
    story.append(section_header("2.  Economic Order Quantity (EOQ)", S))
    story.append(Spacer(1, 0.2*cm))

    story.append(Paragraph(
        "EOQ is the order quantity that minimises the sum of annual ordering cost and annual "
        "holding cost.  The formula assumes constant demand and instantaneous replenishment.", S["body"]))
    story.append(Spacer(1, 0.2*cm))

    story.append(formula_box(
        "EOQ Formula (Harris–Wilson)",
        "EOQ = √( 2 · D · K / h )",
        [
            ("D",   "Annual demand (units/year)"),
            ("K",   "Fixed cost per order (₹) — from uploaded CSV column ordering_cost"),
            ("h",   "Annual holding cost per unit (₹/unit/year) = unit_cost × holding_cost_rate"),
            ("holding_cost_rate", "Fraction from CSV (e.g., 0.20 = 20 % of unit cost per year)"),
            ("EOQ", "Optimal order quantity (units per order)"),
        ], S))
    story.append(Spacer(1, 0.3*cm))

    # Worked example
    story.append(Paragraph("Worked Example — Paracetamol 500 mg Tablets", S["h2"]))
    story.append(worked_example("", [
        ("Annual Demand (D)",       "1,033 units",  "ML Ensemble forecast using sales history"),
        ("Ordering Cost (K)",       "₹ 50",         "From uploaded CSV"),
        ("Unit Cost (C)",           "₹ 15.50",      "From uploaded CSV"),
        ("Holding Cost Rate",       "0.20 (20 %)",  "From uploaded CSV"),
        ("Holding Cost / unit (h)", "₹ 3.10 / yr",  "= 15.50 × 0.20"),
        ("EOQ",                     "182.5 ≈ 183 units", "= √(2 × 1033 × 50 / 3.10)"),
    ], S))
    story.append(Spacer(1, 0.25*cm))

    story.append(Paragraph(
        "Alternative strategies are available and selected by the user:", S["body"]))
    strategies = [
        ["Strategy", "Order Quantity Formula", "When to Use"],
        ["EOQ (default)",   "√(2·D·K / h)",              "Stable demand, continuous review"],
        ["Fixed Period",    "D / 12  (monthly)",          "Review every 30 days"],
        ["Min-Max",         "(Lead time + 30d) × daily D","Periodic review systems"],
        ["VEN Critical",    "D / 6  (bi-monthly)",        "Vital/Essential medicines"],
    ]
    st = Table(strategies, colWidths=[3.5*cm, 6.5*cm, 6.5*cm])
    st.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), GREEN),
        ("TEXTCOLOR",  (0,0), (-1,0), WHITE),
        ("FONTNAME",   (0,0), (-1,0), "Helvetica-Bold"),
        ("ROWBACKGROUNDS", (0,1), (-1,-1), [WHITE, LIGHT_GREY]),
        ("GRID",       (0,0), (-1,-1), 0.4, colors.HexColor("#cbd5e1")),
        ("TOPPADDING", (0,0), (-1,-1), 4),
        ("BOTTOMPADDING",(0,0),(-1,-1),4),
        ("LEFTPADDING",(0,0),(-1,-1),6),
        ("FONTSIZE",   (0,0), (-1,-1), 9),
    ]))
    story.append(st)

    # ═══════════════════════════════════════════════════════════════════════
    # SECTION 3 — SAFETY STOCK
    # ═══════════════════════════════════════════════════════════════════════
    story.append(PageBreak())
    story.append(section_header("3.  Safety Stock (SS)", S))
    story.append(Spacer(1, 0.2*cm))

    story.append(Paragraph(
        "Safety Stock protects against demand variability during the supplier lead time. "
        "OptiSolve uses the classic Z-score method.  The result is always rounded <b>up</b> "
        "to the nearest whole unit (minimum 1), because you cannot hold fractional inventory.", S["body"]))
    story.append(Spacer(1, 0.2*cm))

    story.append(formula_box(
        "Safety Stock Formula",
        "SS = ceil( Z · (σ_annual / √365) · √L )    [minimum: 1 unit]",
        [
            ("Z",         "Service-level factor (see table below)"),
            ("σ_annual",  "Annual-equivalent demand std dev (from forecaster or D × 0.20)"),
            ("σ_annual / √365", "Converts annual std dev → daily std dev for the formula"),
            ("L",         "Supplier lead time in days (default: 5 days)"),
            ("ceil(·)",   "Round UP to nearest integer — cannot hold 0.76 tablets"),
        ], S))
    story.append(Spacer(1, 0.25*cm))

    z_data = [
        [Paragraph("<b>Service Level</b>", S["body"]),
         Paragraph("<b>Z-Score</b>",       S["body"]),
         Paragraph("<b>Applied to</b>",    S["body"])],
        ["90 %",  "1.28", "Non-essential (N class) items"],
        ["95 %",  "1.645","Essential (E class) items  [default]"],
        ["99 %",  "2.33", "Vital (V class) / critical medicines"],
    ]
    zt = Table(z_data, colWidths=[4*cm, 3.5*cm, 9*cm])
    zt.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#1d4ed8")),
        ("TEXTCOLOR",  (0,0), (-1,0), WHITE),
        ("ROWBACKGROUNDS", (0,1), (-1,-1), [WHITE, LIGHT_GREY]),
        ("GRID",       (0,0), (-1,-1), 0.4, colors.HexColor("#cbd5e1")),
        ("TOPPADDING", (0,0), (-1,-1), 4),
        ("BOTTOMPADDING",(0,0),(-1,-1),4),
        ("LEFTPADDING",(0,0),(-1,-1),6),
        ("FONTSIZE",   (0,0), (-1,-1), 9),
    ]))
    story.append(zt)
    story.append(Spacer(1, 0.25*cm))

    story.append(Paragraph("Worked Example — Paracetamol 500 mg Tablets", S["h2"]))
    story.append(worked_example("", [
        ("σ_daily (from history)",    "≈ 2.83 units/day", "std dev of daily sales records"),
        ("σ_annual",                  "≈ 54.1 units/year","= 2.83 × √365"),
        ("σ_annual / √365",           "= 2.83 units/day", "back to daily — used in formula"),
        ("Lead Time (L)",             "5 days",           "Supplier lead time"),
        ("Service Level",             "95 %  →  Z = 1.645","Essential medicine (E class)"),
        ("SS (raw)",                  "= 1.645 × 2.83 × √5 = 10.41", "Before rounding"),
        ("SS (final)",                "11 units",         "ceil(10.41) — rounded up to whole unit"),
    ], S))

    # ═══════════════════════════════════════════════════════════════════════
    # SECTION 4 — REORDER POINT
    # ═══════════════════════════════════════════════════════════════════════
    story.append(PageBreak())
    story.append(section_header("4.  Reorder Point (ROP)", S))
    story.append(Spacer(1, 0.2*cm))

    story.append(Paragraph(
        "The Reorder Point is the stock level at which a new order must be placed, "
        "so that stock arrives before it runs out (accounting for lead time demand + safety stock).",
        S["body"]))
    story.append(Spacer(1, 0.2*cm))

    story.append(formula_box(
        "Reorder Point Formula",
        "ROP = ( D / 365 ) · L + SS",
        [
            ("D / 365", "Average daily demand (units/day)"),
            ("L",       "Lead time in days (default: 5 days)"),
            ("SS",      "Safety Stock (whole units, from Section 3)"),
            ("ROP",     "Stock level that triggers a new order"),
        ], S))
    story.append(Spacer(1, 0.25*cm))

    story.append(Paragraph("Worked Example — Paracetamol 500 mg Tablets", S["h2"]))
    story.append(worked_example("", [
        ("Average Daily Demand",  "1033 / 365 = 2.83 units/day", "Annual demand ÷ 365"),
        ("Lead Time (L)",         "5 days",                       ""),
        ("Safety Stock (SS)",     "11 units",                     "From Section 3"),
        ("ROP",                   "= 2.83 × 5 + 11 = 25.1 ≈ 25 units", "Place order when stock hits 25"),
    ], S))

    # ═══════════════════════════════════════════════════════════════════════
    # SECTION 5 — TOTAL COST
    # ═══════════════════════════════════════════════════════════════════════
    story.append(PageBreak())
    story.append(section_header("5.  Annual Cost Breakdown", S))
    story.append(Spacer(1, 0.2*cm))

    story.append(Paragraph(
        "OptiSolve reports two cost figures: <b>Optimisation Cost</b> (ordering + holding only — "
        "the costs that EOQ minimises) and <b>Total Annual Cost</b> (includes purchase cost).",
        S["body"]))
    story.append(Spacer(1, 0.2*cm))

    story.append(formula_box(
        "Annual Ordering Cost",
        "Ordering Cost = (D / EOQ) × K",
        [
            ("D / EOQ", "Number of orders per year"),
            ("K",       "Fixed cost per order (₹)"),
        ], S))
    story.append(Spacer(1, 0.15*cm))

    story.append(formula_box(
        "Annual Holding Cost",
        "Holding Cost = (EOQ / 2) × (C × r)",
        [
            ("EOQ / 2",    "Average inventory level (units)"),
            ("C",          "Unit cost (₹)"),
            ("r",          "Holding cost rate (e.g., 0.20)"),
            ("C × r",      "Annual holding cost per unit (₹/unit/year)"),
        ], S))
    story.append(Spacer(1, 0.15*cm))

    story.append(formula_box(
        "Annual Purchase Cost  &  Totals",
        "Purchase Cost = D × C\n"
        "Optimisation Cost = Ordering Cost + Holding Cost\n"
        "Total Annual Cost  = Optimisation Cost + Purchase Cost",
        [
            ("Optimisation Cost", "What EOQ minimises — appears in the 'Opt Cost/Yr' dashboard card"),
            ("Total Annual Cost", "Full cost including what you pay suppliers — shown per item in table"),
        ], S))
    story.append(Spacer(1, 0.25*cm))

    story.append(Paragraph("Worked Example — Paracetamol 500 mg Tablets", S["h2"]))
    story.append(worked_example("", [
        ("Annual Demand (D)",       "1,033 units",   ""),
        ("EOQ",                     "183 units",     "From Section 2"),
        ("Ordering Cost K",         "₹ 50",          ""),
        ("Unit Cost C",             "₹ 15.50",       ""),
        ("Holding Rate r",          "0.20",          ""),
        ("Orders / Year",           "1033/183 = 5.65","= D / EOQ"),
        ("Annual Ordering Cost",    "₹ 282.50",      "= 5.65 × 50"),
        ("Holding Cost / unit / yr","₹ 3.10",        "= 15.50 × 0.20"),
        ("Annual Holding Cost",     "₹ 283.65",      "= (183/2) × 3.10"),
        ("Optimisation Cost",       "₹ 566.15",      "= 282.50 + 283.65  ← dashboard card"),
        ("Annual Purchase Cost",    "₹ 16,011.50",   "= 1033 × 15.50"),
        ("Total Annual Cost",       "₹ 16,577.65",   "= 566.15 + 16,011.50"),
    ], S))
    story.append(Spacer(1, 0.2*cm))
    story.append(Paragraph(
        "⚡  The 'Optimisation Cost/Year' card on the dashboard sums Ordering + Holding costs "
        "across ALL items — purchase cost is intentionally excluded so users can see the "
        "logistics efficiency gain independently.", S["note"]))

    # ═══════════════════════════════════════════════════════════════════════
    # SECTION 6 — VEN CLASSIFICATION
    # ═══════════════════════════════════════════════════════════════════════
    story.append(PageBreak())
    story.append(section_header("6.  VEN Classification & Service Levels", S))
    story.append(Spacer(1, 0.2*cm))

    story.append(Paragraph(
        "VEN (Vital / Essential / Non-Essential) classification determines the service level "
        "applied in the safety-stock calculation. OptiSolve auto-classifies based on item name "
        "keywords.", S["body"]))
    story.append(Spacer(1, 0.2*cm))

    ven_data = [
        [Paragraph("<b>Class</b>", S["body"]),
         Paragraph("<b>Service Level</b>", S["body"]),
         Paragraph("<b>Z-Score</b>", S["body"]),
         Paragraph("<b>Example Keywords</b>", S["body"])],
        ["V — Vital",        "99 %",  "2.33",  "insulin, epinephrine, morphine, adrenaline, life-saving"],
        ["E — Essential",    "95 %",  "1.645", "paracetamol, amoxicillin, metformin, antibiotic, analgesic"],
        ["N — Non-Essential","90 %",  "1.28",  "vitamin, supplement, cosmetic, tonic (default if unmatched)"],
    ]
    vt = Table(ven_data, colWidths=[3.5*cm, 3.5*cm, 2.5*cm, 7*cm])
    vt.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), GREEN),
        ("TEXTCOLOR",  (0,0), (-1,0), WHITE),
        ("FONTNAME",   (0,0), (-1,0), "Helvetica-Bold"),
        ("BACKGROUND", (0,1), (-1,1), colors.HexColor("#fee2e2")),  # red tint
        ("BACKGROUND", (0,2), (-1,2), colors.HexColor("#fef9c3")),  # yellow tint
        ("BACKGROUND", (0,3), (-1,3), colors.HexColor("#f0fdf4")),  # green tint
        ("GRID",       (0,0), (-1,-1), 0.4, colors.HexColor("#cbd5e1")),
        ("TOPPADDING", (0,0), (-1,-1), 5),
        ("BOTTOMPADDING",(0,0),(-1,-1),5),
        ("LEFTPADDING",(0,0),(-1,-1),6),
        ("FONTSIZE",   (0,0), (-1,-1), 9),
    ]))
    story.append(vt)

    # ═══════════════════════════════════════════════════════════════════════
    # SECTION 7 — WHY RESULTS MAY DIFFER
    # ═══════════════════════════════════════════════════════════════════════
    story.append(Spacer(1, 0.4*cm))
    story.append(section_header("7.  Why Results May Differ Between Runs", S))
    story.append(Spacer(1, 0.2*cm))

    reasons = [
        ("<b>Demand source changes</b>",
         "First run uses estimated demand (stock × turnover). After uploading sales history, "
         "demand switches to ML forecast — a different, more accurate number."),
        ("<b>Sales history window</b>",
         "Re-Optimise mode anchors the forecast window to the latest sale date in the database, "
         "not today's date. Adding more sales records shifts the window and changes forecasts."),
        ("<b>Seasonality detection</b>",
         "With ≥ 28 days of data the ensemble detects weekly patterns; with ≥ 90 days it detects "
         "monthly patterns. Each pattern adjusts the annual demand figure."),
        ("<b>VEN auto-classification</b>",
         "Items are classified by keyword matching in the item name. A name change "
         "(e.g., adding 'antibiotic') will shift a product from N to E class, changing Z from 1.28 to 1.645."),
        ("<b>Rounding</b>",
         "Safety Stock is ceil() — always rounded up. EOQ and ROP are rounded to 2 decimal places. "
         "Small inputs can cause visible differences after rounding."),
    ]
    for title, desc in reasons:
        story.append(Paragraph(f"• {title}: {desc}", S["bullet"]))
        story.append(Spacer(1, 0.1*cm))

    # ═══════════════════════════════════════════════════════════════════════
    # SECTION 8 — COMPLETE FORMULA SUMMARY
    # ═══════════════════════════════════════════════════════════════════════
    story.append(PageBreak())
    story.append(section_header("8.  Complete Formula Quick-Reference", S))
    story.append(Spacer(1, 0.2*cm))

    summary_data = [
        [Paragraph("<b>Metric</b>",   S["body"]),
         Paragraph("<b>Formula</b>",  S["body"]),
         Paragraph("<b>Unit</b>",     S["body"])],
        ["Annual Demand (estimated)",   "D = Current Stock × Turnover Rate",                  "units/yr"],
        ["Demand Std Dev",              "σ = σ_daily × √365   (or D × 0.20)",                 "units/yr"],
        ["EOQ",                         "√( 2 · D · K / (C · r) )",                          "units/order"],
        ["Orders per Year",             "D / EOQ",                                             "orders/yr"],
        ["Safety Stock",                "ceil( Z · (σ/√365) · √L ),  min 1",                 "units"],
        ["Reorder Point",               "(D/365) · L + SS",                                   "units"],
        ["Ordering Cost / yr",          "(D / EOQ) · K",                                      "₹/yr"],
        ["Holding Cost / yr",           "(EOQ / 2) · C · r",                                  "₹/yr"],
        ["Optimisation Cost / yr",      "Ordering Cost + Holding Cost",                        "₹/yr"],
        ["Purchase Cost / yr",          "D · C",                                               "₹/yr"],
        ["Total Annual Cost",           "Optimisation Cost + Purchase Cost",                   "₹/yr"],
    ]
    sm = Table(summary_data, colWidths=[5*cm, 8.5*cm, 3*cm])
    sm.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), GREEN),
        ("TEXTCOLOR",  (0,0), (-1,0), WHITE),
        ("FONTNAME",   (0,0), (-1,0), "Helvetica-Bold"),
        ("ROWBACKGROUNDS", (0,1), (-1,-1), [WHITE, LIGHT_GREY]),
        ("GRID",       (0,0), (-1,-1), 0.4, colors.HexColor("#cbd5e1")),
        ("TOPPADDING", (0,0), (-1,-1), 5),
        ("BOTTOMPADDING",(0,0),(-1,-1),5),
        ("LEFTPADDING",(0,0),(-1,-1),6),
        ("FONTSIZE",   (0,0), (-1,-1), 9),
    ]))
    story.append(sm)
    story.append(Spacer(1, 0.3*cm))

    story.append(Paragraph(
        "Variable legend:  D = Annual demand  |  K = Ordering cost per order  |  "
        "C = Unit cost  |  r = Holding cost rate  |  L = Lead time (days)  |  "
        "Z = Service level Z-score  |  σ = Annual std dev of demand",
        S["note"]))

    # ── Footer on last page ──────────────────────────────────────────────
    story.append(Spacer(1, 0.5*cm))
    story.append(HRFlowable(width="100%", thickness=0.5, color=GREEN))
    story.append(Spacer(1, 0.15*cm))
    story.append(Paragraph(
        f"OptiSolve Pharmacy Inventory Management  ·  Calculation Methodology v1.0  ·  {datetime.date.today().strftime('%d %B %Y')}",
        S["footer"]))

    doc.build(story)
    print(f"PDF saved → {OUTPUT}")

if __name__ == "__main__":
    build_pdf()
