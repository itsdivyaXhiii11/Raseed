#!/usr/bin/env python3
"""
Raseed — Streamlit UI (v2)

A beautiful, interactive web interface for the Bill & Receipt Analyzer.
Features custom CSS, animations, interactive charts, and an amazing UX.

Run with:
    streamlit run app.py
"""

import csv as csv_mod
import os
import sys
import tempfile
from datetime import datetime
from pathlib import Path

import streamlit as st

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from core.input_handler import load_image
from core.ocr import extract_text
from core.parser import parse_receipt
from core.validator import validate_receipt, flag_mismatch
from core.schemas import receipt_to_schema, save_receipt_json
from core.storage import append_to_csv


# ═══════════════════════════════════════════════════════════════════════════
#  CUSTOM CSS — Modern, glass-morphism design
# ═══════════════════════════════════════════════════════════════════════════

CUSTOM_CSS = """
<style>
    /* ── Global ─────────────────────────────────────────── */
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&display=swap');

    * { font-family: 'Inter', sans-serif; }

    .stApp {
        background: linear-gradient(135deg, #0f0c29 0%, #1a1a3e 50%, #24243e 100%);
    }

    /* ── Main container ─────────────────────────────────── */
    .main-header {
        text-align: center;
        padding: 2rem 0 1rem 0;
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        font-size: 3.2rem;
        font-weight: 800;
        letter-spacing: -1px;
        animation: fadeInDown 0.8s ease;
    }

    .main-subtitle {
        text-align: center;
        color: #a0a0c0;
        font-size: 1.05rem;
        margin-bottom: 2rem;
        animation: fadeInUp 0.8s ease 0.2s both;
    }

    /* ── Cards ──────────────────────────────────────────── */
    .glass-card {
        background: rgba(255, 255, 255, 0.06);
        backdrop-filter: blur(20px);
        -webkit-backdrop-filter: blur(20px);
        border: 1px solid rgba(255, 255, 255, 0.1);
        border-radius: 20px;
        padding: 1.8rem;
        margin-bottom: 1.5rem;
        transition: all 0.3s ease;
        animation: fadeInUp 0.6s ease both;
    }

    .glass-card:hover {
        transform: translateY(-2px);
        border-color: rgba(255, 255, 255, 0.2);
        box-shadow: 0 8px 32px rgba(0, 0, 0, 0.3);
    }

    .glass-card h3 {
        color: #e0e0ff;
        font-weight: 600;
        font-size: 1.1rem;
        margin-bottom: 1rem;
        display: flex;
        align-items: center;
        gap: 0.5rem;
    }

    /* ── Status badges ──────────────────────────────────── */
    .badge-success {
        display: inline-flex;
        align-items: center;
        gap: 0.5rem;
        background: linear-gradient(135deg, rgba(0, 200, 83, 0.15), rgba(0, 200, 83, 0.05));
        border: 1px solid rgba(0, 200, 83, 0.3);
        border-radius: 12px;
        padding: 0.6rem 1.2rem;
        color: #69f0ae;
        font-weight: 600;
        font-size: 0.95rem;
        animation: pulse 2s infinite;
    }

    .badge-danger {
        display: inline-flex;
        align-items: center;
        gap: 0.5rem;
        background: linear-gradient(135deg, rgba(255, 82, 82, 0.15), rgba(255, 82, 82, 0.05));
        border: 1px solid rgba(255, 82, 82, 0.3);
        border-radius: 12px;
        padding: 0.6rem 1.2rem;
        color: #ff5252;
        font-weight: 600;
        font-size: 0.95rem;
        animation: shake 0.5s ease;
    }

    /* ── Metric cards ───────────────────────────────────── */
    .metric-card {
        background: rgba(255, 255, 255, 0.04);
        border: 1px solid rgba(255, 255, 255, 0.08);
        border-radius: 14px;
        padding: 1rem;
        text-align: center;
        transition: all 0.3s ease;
    }

    .metric-card:hover {
        background: rgba(255, 255, 255, 0.08);
        transform: scale(1.03);
    }

    .metric-label {
        color: #8888aa;
        font-size: 0.75rem;
        font-weight: 500;
        text-transform: uppercase;
        letter-spacing: 0.5px;
    }

    .metric-value {
        color: #ffffff;
        font-size: 1.4rem;
        font-weight: 700;
        margin-top: 0.2rem;
    }

    .metric-value.mismatch {
        color: #ff5252;
    }

    .metric-value.match {
        color: #69f0ae;
    }

    /* ── Items table ────────────────────────────────────── */
    .item-row {
        display: flex;
        align-items: center;
        padding: 0.7rem 0;
        border-bottom: 1px solid rgba(255, 255, 255, 0.05);
        animation: fadeInRight 0.4s ease both;
    }

    .item-row:last-child { border-bottom: none; }

    .item-index {
        width: 2rem;
        color: #5555aa;
        font-weight: 600;
        font-size: 0.85rem;
    }

    .item-name { flex: 1; color: #d0d0f0; font-weight: 500; }
    .item-qty { width: 3rem; color: #8888bb; text-align: center; }
    .item-price { width: 6rem; color: #e0e0ff; text-align: right; font-weight: 600; }

    /* ── Upload area ────────────────────────────────────── */
    .upload-area {
        border: 2px dashed rgba(255, 255, 255, 0.15);
        border-radius: 20px;
        padding: 3rem 2rem;
        text-align: center;
        transition: all 0.3s ease;
        cursor: pointer;
    }

    .upload-area:hover {
        border-color: rgba(102, 126, 234, 0.5);
        background: rgba(102, 126, 234, 0.05);
    }

    .upload-icon {
        font-size: 3rem;
        margin-bottom: 1rem;
    }

    /* ── Tab styling ────────────────────────────────────── */
    .stTabs [data-baseweb="tab-list"] {
        gap: 0.5rem;
        background: rgba(255, 255, 255, 0.03);
        border-radius: 14px;
        padding: 0.3rem;
    }

    .stTabs [data-baseweb="tab"] {
        border-radius: 10px;
        padding: 0.5rem 1.2rem;
        color: #8888aa;
        font-weight: 500;
        transition: all 0.3s ease;
    }

    .stTabs [aria-selected="true"] {
        background: linear-gradient(135deg, #667eea, #764ba2) !important;
        color: white !important;
    }

    /* ── Animations ─────────────────────────────────────── */
    @keyframes fadeInUp {
        from { opacity: 0; transform: translateY(20px); }
        to { opacity: 1; transform: translateY(0); }
    }

    @keyframes fadeInDown {
        from { opacity: 0; transform: translateY(-20px); }
        to { opacity: 1; transform: translateY(0); }
    }

    @keyframes fadeInRight {
        from { opacity: 0; transform: translateX(-15px); }
        to { opacity: 1; transform: translateX(0); }
    }

    @keyframes pulse {
        0%, 100% { opacity: 1; }
        50% { opacity: 0.7; }
    }

    @keyframes shake {
        0%, 100% { transform: translateX(0); }
        25% { transform: translateX(-5px); }
        75% { transform: translateX(5px); }
    }

    @keyframes shimmer {
        0% { background-position: -200% 0; }
        100% { background-position: 200% 0; }
    }

    /* ── Progress bar ───────────────────────────────────── */
    .gap-bar-container {
        width: 100%;
        height: 8px;
        background: rgba(255, 255, 255, 0.08);
        border-radius: 4px;
        overflow: hidden;
        margin: 0.5rem 0;
    }

    .gap-bar-fill {
        height: 100%;
        border-radius: 4px;
        transition: width 0.8s ease;
    }

    .gap-bar-fill.match { background: linear-gradient(90deg, #00c853, #69f0ae); }
    .gap-bar-fill.mismatch { background: linear-gradient(90deg, #ff5252, #ff8a80); }

    /* ── Sidebar ────────────────────────────────────────── */
    .sidebar-glow {
        background: linear-gradient(135deg, rgba(102, 126, 234, 0.1), rgba(118, 75, 162, 0.1));
        border: 1px solid rgba(255, 255, 255, 0.06);
        border-radius: 16px;
        padding: 1.2rem;
        margin-bottom: 1rem;
    }

    /* ── Code block ─────────────────────────────────────── */
    .code-block {
        background: rgba(0, 0, 0, 0.3) !important;
        border: 1px solid rgba(255, 255, 255, 0.06);
        border-radius: 12px;
        padding: 1rem !important;
    }

    /* ── Footer ─────────────────────────────────────────── */
    .footer {
        text-align: center;
        color: #555577;
        font-size: 0.8rem;
        padding: 2rem 0 1rem 0;
        border-top: 1px solid rgba(255, 255, 255, 0.05);
        margin-top: 2rem;
    }

    /* ── Hide Streamlit branding ────────────────────────── */
    #MainMenu { visibility: hidden; }
    footer { visibility: hidden; }
    .stDeployButton { display: none; }
</style>
"""


# ═══════════════════════════════════════════════════════════════════════════
#  PAGE CONFIG
# ═══════════════════════════════════════════════════════════════════════════

st.set_page_config(
    page_title="Raseed — Bill & Receipt Analyzer",
    page_icon="🧾",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(CUSTOM_CSS, unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════════════
#  SESSION STATE
# ═══════════════════════════════════════════════════════════════════════════

if "history" not in st.session_state:
    st.session_state.history = []
if "receipt_count" not in st.session_state:
    st.session_state.receipt_count = 0


# ═══════════════════════════════════════════════════════════════════════════
#  HEADER
# ═══════════════════════════════════════════════════════════════════════════

st.markdown('<div class="main-header">🧾 Raseed</div>', unsafe_allow_html=True)
st.markdown(
    '<div class="main-subtitle">'
    "Intelligent Bill & Receipt Analyzer — Upload, Extract, Validate, Log"
    '</div>',
    unsafe_allow_html=True,
)


# ═══════════════════════════════════════════════════════════════════════════
#  SIDEBAR
# ═══════════════════════════════════════════════════════════════════════════

with st.sidebar:
    st.markdown(
        """
        <div style="text-align:center; padding:0.5rem 0 1rem 0;">
            <span style="font-size:2.5rem;">🧾</span>
            <h3 style="color:#e0e0ff; margin:0.3rem 0 0 0;">Raseed</h3>
            <p style="color:#6666aa; font-size:0.8rem;">v2.0 — Interactive</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown('<div class="sidebar-glow">', unsafe_allow_html=True)
    st.markdown("**✨ How it works**")
    st.markdown(
        """
        1. **Upload** a receipt image 📷
        2. **Extract** shop, date, items, total 🔍
        3. **Validate** with Pydantic schema ✅
        4. **Log** to growing CSV 📈
        5. **Flag** mismatches automatically 🚩
        """,
    )
    st.markdown("</div>", unsafe_allow_html=True)

    st.markdown('<div class="sidebar-glow">', unsafe_allow_html=True)
    st.markdown("**📁 Sample Receipts**")
    sample_dir = Path(__file__).resolve().parent / "sample_receipts"
    sample_files = sorted(sample_dir.glob("*.*"))
    sample_options = {f.name: str(f) for f in sample_files}

    selected_sample = st.selectbox(
        "Quick-load a sample:",
        [""] + list(sample_options.keys()),
        label_visibility="collapsed",
    )

    if selected_sample:
        st.caption(f"Selected: **{selected_sample}**")
    st.markdown("</div>", unsafe_allow_html=True)

    # Stats in sidebar
    st.markdown('<div class="sidebar-glow">', unsafe_allow_html=True)
    st.markdown("**📊 Session Stats**")
    if st.session_state.history:
        total = len(st.session_state.history)
        mismatches = sum(1 for h in st.session_state.history if h["mismatch"])
        st.metric("Receipts Processed", total)
        st.metric("Mismatches Found", mismatches, delta=f"{(mismatches/total)*100:.0f}%" if total else "0%")
    else:
        st.caption("No receipts processed yet this session.")
    st.markdown("</div>", unsafe_allow_html=True)

    # Clear button
    if st.button("🗑️ Clear Session", use_container_width=True, type="secondary"):
        st.session_state.history = []
        st.session_state.receipt_count = 0
        st.rerun()


# ═══════════════════════════════════════════════════════════════════════════
#  MAIN CONTENT — Upload Area
# ═══════════════════════════════════════════════════════════════════════════

col_upload, col_preview = st.columns([1, 1])

with col_upload:
    st.markdown(
        '<div class="glass-card" style="animation-delay:0.1s;">',
        unsafe_allow_html=True,
    )
    st.markdown("**📤 Upload Receipt**")

    uploaded_file = st.file_uploader(
        "Choose a receipt image",
        type=["jpg", "jpeg", "png", "webp"],
        help="Supported formats: JPG, PNG, WebP",
        label_visibility="collapsed",
    )

    # Drag-and-drop hint
    st.markdown(
        """
        <div class="upload-area">
            <div class="upload-icon">📄</div>
            <p style="color:#8888aa; font-weight:500;">
                Drag & drop your receipt here<br>
                <span style="font-size:0.8rem; color:#5555aa;">
                    JPG, PNG, WebP supported
                </span>
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.markdown("</div>", unsafe_allow_html=True)

with col_preview:
    st.markdown(
        '<div class="glass-card" style="animation-delay:0.2s;">',
        unsafe_allow_html=True,
    )
    st.markdown("**📷 Receipt Preview**")

    # Determine image source
    image_path = None
    source_name = ""

    if uploaded_file is not None:
        suffix = Path(uploaded_file.name).suffix or ".png"
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(uploaded_file.getvalue())
            image_path = tmp.name
            source_name = uploaded_file.name
    elif selected_sample:
        image_path = sample_options[selected_sample]
        source_name = selected_sample

    if image_path:
        st.image(image_path, use_container_width=True)
        st.caption(f"📎 {source_name}")
    else:
        st.markdown(
            """
            <div style="text-align:center; padding:2rem; color:#5555aa;">
                <span style="font-size:3rem;">🖼️</span>
                <p style="margin-top:0.5rem;">Waiting for an image...</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    st.markdown("</div>", unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════════════
#  PROCESSING
# ═══════════════════════════════════════════════════════════════════════════

if not image_path:
    st.stop()

with st.spinner("🔍 Analyzing receipt..."):
    try:
        image_input = load_image(image_path)
        raw_text = extract_text(image_input.path)
        receipt = parse_receipt(raw_text)
        schema = receipt_to_schema(receipt)
        warnings = validate_receipt(receipt)
        mm_flag, ext_total, calc_total, gap, detail = flag_mismatch(receipt)

        json_path = save_receipt_json(schema)
        csv_path = "expenses.csv"
        append_to_csv(receipt, schema, csv_path=csv_path, source_file=source_name)

        # Add to session history
        st.session_state.history.append({
            "shop": schema.shop_name,
            "date": schema.date,
            "items": len(schema.items),
            "total": schema.total,
            "calculated": schema.calculated_total,
            "gap": schema.mismatch_gap,
            "mismatch": schema.total_mismatch,
            "note": schema.mismatch_note,
            "file": source_name,
        })
        st.session_state.receipt_count += 1

    except Exception as e:
        st.error(f"❌ Processing failed: {e}")
        st.stop()


# ═══════════════════════════════════════════════════════════════════════════
#  RESULTS — Status & Metrics
# ═══════════════════════════════════════════════════════════════════════════

st.markdown("---")

# Status banner
if mm_flag:
    st.markdown(
        f"""
        <div class="badge-danger" style="margin-bottom:1.5rem;">
            🚩  TOTAL MISMATCH DETECTED
            &nbsp;&nbsp;|&nbsp;&nbsp;
            Total: ₹{schema.total:.2f}
            &nbsp;≠&nbsp;
            Sum: ₹{schema.calculated_total:.2f}
            &nbsp;|&nbsp;
            Gap: ₹{schema.mismatch_gap:.2f}
        </div>
        """,
        unsafe_allow_html=True,
    )
else:
    st.markdown(
        f"""
        <div class="badge-success" style="margin-bottom:1.5rem;">
            ✅  TOTALS MATCH
            &nbsp;&nbsp;|&nbsp;&nbsp;
            Total: ₹{schema.total:.2f}
            &nbsp;=&nbsp;
            Sum: ₹{schema.calculated_total:.2f}
        </div>
        """,
        unsafe_allow_html=True,
    )

# Metrics row
st.markdown(
    '<div class="glass-card" style="animation-delay:0.3s;">',
    unsafe_allow_html=True,
)
st.markdown("**📊 Receipt Summary**")

metrics_cols = st.columns(6)

metrics_data = [
    ("🏪 Shop", schema.shop_name, ""),
    ("📅 Date", schema.date, ""),
    ("📦 Items", str(len(schema.items)), ""),
    ("💰 Total", f"₹{schema.total:.2f}", ""),
    ("🧮 Calculated", f"₹{schema.calculated_total:.2f}", ""),
    ("📏 Gap", f"₹{schema.mismatch_gap:.2f}", "mismatch" if mm_flag else "match"),
]

for i, (label, value, css_class) in enumerate(metrics_data):
    with metrics_cols[i]:
        st.markdown(
            f"""
            <div class="metric-card">
                <div class="metric-label">{label}</div>
                <div class="metric-value {css_class}">{value}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

# Gap visualization bar
gap_pct = min(schema.mismatch_gap / max(schema.total, 1) * 100, 100)
bar_class = "mismatch" if mm_flag else "match"
st.markdown(
    f"""
    <div style="margin-top:0.8rem;">
        <div style="display:flex; justify-content:space-between; font-size:0.8rem; color:#8888aa; margin-bottom:0.3rem;">
            <span>Accuracy</span>
            <span>{100 - gap_pct:.1f}%</span>
        </div>
        <div class="gap-bar-container">
            <div class="gap-bar-fill {bar_class}" style="width:{100 - gap_pct:.1f}%;"></div>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

if schema.mismatch_note:
    st.markdown(
        f"""
        <div style="
            margin-top:1rem;
            padding:0.8rem 1rem;
            background: rgba(255, 152, 0, 0.08);
            border: 1px solid rgba(255, 152, 0, 0.2);
            border-radius: 10px;
            color: #ffb74d;
            font-size: 0.9rem;
        ">
            📝 <strong>Mismatch Note:</strong> {schema.mismatch_note}
        </div>
        """,
        unsafe_allow_html=True,
    )

st.markdown("</div>", unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════════════
#  RESULTS — Line Items
# ═══════════════════════════════════════════════════════════════════════════

st.markdown(
    '<div class="glass-card" style="animation-delay:0.4s;">',
    unsafe_allow_html=True,
)
st.markdown("**📋 Line Items**")

if schema.items:
    # Table header
    st.markdown(
        """
        <div class="item-row" style="
            background: rgba(255,255,255,0.03);
            border-radius: 8px;
            padding: 0.5rem 0.7rem;
            font-size: 0.75rem;
            color: #6666aa;
            text-transform: uppercase;
            letter-spacing: 0.5px;
            font-weight: 600;
        ">
            <span class="item-index">#</span>
            <span class="item-name">Item Name</span>
            <span class="item-qty">Qty</span>
            <span class="item-price">Line Total</span>
            <span class="item-price">Unit Price</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Table rows with staggered animation
    for i, item in enumerate(schema.items):
        delay = 0.1 + i * 0.05
        st.markdown(
            f"""
            <div class="item-row" style="animation-delay:{delay}s;">
                <span class="item-index">{i + 1}</span>
                <span class="item-name">{item.name}</span>
                <span class="item-qty">{item.quantity}</span>
                <span class="item-price">₹{item.line_total:.2f}</span>
                <span class="item-price" style="color:#8888bb;">₹{item.unit_price:.2f}</span>
            </div>
            """,
            unsafe_allow_html=True,
        )
else:
    st.markdown(
        """
        <div style="text-align:center; padding:1.5rem; color:#5555aa;">
            <span style="font-size:2rem;">📭</span>
            <p>No line items were parsed from this receipt.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

st.markdown("</div>", unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════════════
#  THREE OUTPUTS — Tabs
# ═══════════════════════════════════════════════════════════════════════════

st.markdown(
    '<div class="glass-card" style="animation-delay:0.5s;">',
    unsafe_allow_html=True,
)
st.markdown("**📦 Three Outputs**")

tab1, tab2, tab3, tab4 = st.tabs([
    "✅ Validated JSON",
    "📈 CSV Expense Log",
    "🚩 Flagged Receipts",
    "📊 Analytics",
])

with tab1:
    st.markdown(
        f"""
        <div style="margin-bottom:0.5rem; color:#8888aa; font-size:0.8rem;">
            Saved to: <code>receipts_json/{source_name.replace('.','_')}.json</code>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.code(schema.to_json(), language="json")

with tab2:
    if os.path.exists(csv_path):
        with open(csv_path, "r") as f:
            csv_content = f.read()
        row_count = len(csv_content.strip().split("\n")) - 1  # minus header
        st.markdown(
            f"""
            <div style="margin-bottom:0.5rem; color:#8888aa; font-size:0.8rem;">
                📁 <code>expenses.csv</code> — {row_count} receipt(s) logged
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.code(csv_content, language="csv")
    else:
        st.info("CSV not yet created. Process a receipt first.")

with tab3:
    if os.path.exists(csv_path):
        with open(csv_path, "r") as f:
            reader = csv_mod.DictReader(f)
            flagged = [r for r in reader if r.get("mismatch") == "True"]

        if flagged:
            st.markdown(
                f"**🚩 {len(flagged)} flagged receipt(s)** — "
                "where extracted total ≠ calculated total",
            )
            for r in flagged:
                st.markdown(
                    f"""
                    <div style="
                        background: rgba(255, 82, 82, 0.06);
                        border: 1px solid rgba(255, 82, 82, 0.15);
                        border-radius: 12px;
                        padding: 1rem;
                        margin-bottom: 0.8rem;
                    ">
                        <div style="display:flex; justify-content:space-between; align-items:center;">
                            <div>
                                <strong style="color:#ff8a80; font-size:1.05rem;">
                                    🚩 {r['shop_name']}
                                </strong>
                                <span style="color:#6666aa; font-size:0.85rem; margin-left:0.8rem;">
                                    {r['date']}
                                </span>
                            </div>
                            <span style="color:#8888aa; font-size:0.8rem;">
                                {r['source_file']}
                            </span>
                        </div>
                        <div style="display:flex; gap:2rem; margin-top:0.5rem;">
                            <span>Total: <strong style="color:#ff5252;">₹{r['receipt_total']}</strong></span>
                            <span>Calculated: <strong style="color:#69f0ae;">₹{r['calculated_total']}</strong></span>
                            <span>Gap: <strong style="color:#ffb74d;">₹{r['mismatch_gap']}</strong></span>
                        </div>
                        <div style="margin-top:0.3rem; color:#ffb74d; font-size:0.85rem;">
                            📝 {r.get('mismatch_note', '')}
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
        else:
            st.markdown(
                """
                <div style="text-align:center; padding:1.5rem;">
                    <span style="font-size:2rem;">✅</span>
                    <p style="color:#69f0ae; font-weight:500;">No flagged receipts yet — all totals match!</p>
                </div>
                """,
                unsafe_allow_html=True,
            )
    else:
        st.info("CSV not yet created.")

with tab4:
    # Analytics tab
    if st.session_state.history:
        st.markdown("**📊 Session Analytics**")

        chart_cols = st.columns(2)

        with chart_cols[0]:
            st.markdown("**Receipt Totals vs Calculated**")
            chart_data = {
                "shop": [h["shop"][:12] + "..." if len(h["shop"]) > 12 else h["shop"]
                         for h in st.session_state.history],
                "total": [h["total"] for h in st.session_state.history],
                "calculated": [h["calculated"] for h in st.session_state.history],
            }
            st.bar_chart(chart_data, x="shop", y=["total", "calculated"], color=["#667eea", "#69f0ae"])

        with chart_cols[1]:
            st.markdown("**Mismatch Gaps**")
            gap_data = {
                "shop": [h["shop"][:12] + "..." if len(h["shop"]) > 12 else h["shop"]
                         for h in st.session_state.history],
                "gap": [h["gap"] for h in st.session_state.history],
            }
            st.bar_chart(gap_data, x="shop", y="gap", color="#ff5252")

        # Summary table
        st.markdown("**Session History**")
        history_rows = [
            {
                "#": i + 1,
                "Shop": h["shop"],
                "Date": h["date"],
                "Items": h["items"],
                "Total": f"₹{h['total']:.2f}",
                "Calc": f"₹{h['calculated']:.2f}",
                "Gap": f"₹{h['gap']:.2f}",
                "Status": "🚩" if h["mismatch"] else "✅",
            }
            for i, h in enumerate(st.session_state.history)
        ]
        st.dataframe(history_rows, use_container_width=True, hide_index=True)
    else:
        st.info("No session data yet.")

st.markdown("</div>", unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════════════
#  VALIDATION WARNINGS
# ═══════════════════════════════════════════════════════════════════════════

if warnings:
    with st.expander("⚠️ Validation Warnings", expanded=True):
        for w in warnings:
            st.markdown(
                f"""
                <div style="
                    background: rgba(255, 152, 0, 0.06);
                    border: 1px solid rgba(255, 152, 0, 0.15);
                    border-radius: 10px;
                    padding: 0.7rem 1rem;
                    margin-bottom: 0.5rem;
                    color: #ffb74d;
                ">
                    ⚠️ {w}
                </div>
                """,
                unsafe_allow_html=True,
            )


# ═══════════════════════════════════════════════════════════════════════════
#  FOOTER
# ═══════════════════════════════════════════════════════════════════════════

st.markdown(
    """
    <div class="footer">
        <p>
            🧾 <strong>Raseed</strong> — Bill & Receipt Analyzer
            &nbsp;·&nbsp; Built with Streamlit + Tesseract OCR + Pydantic
            &nbsp;·&nbsp;
            <a href="https://github.com/itsdivyaXhiii11/Raseed" style="color:#667eea;">
                GitHub
            </a>
        </p>
        <p style="margin-top:0.3rem;">
            Data is appended to <code>expenses.csv</code> &nbsp;·&nbsp;
            JSON saved to <code>receipts_json/</code>
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)
