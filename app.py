#!/usr/bin/env python3
"""
Raseed — Streamlit UI

A web interface for the Bill & Receipt Analyzer.

Run with:
    streamlit run app.py
"""

import os
import sys
import tempfile
from pathlib import Path

import streamlit as st

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from core.input_handler import load_image, ImageInput
from core.ocr import extract_text
from core.parser import parse_receipt
from core.validator import validate_receipt, flag_mismatch
from core.schemas import receipt_to_schema, save_receipt_json
from core.storage import append_to_csv


# ── Page config ──────────────────────────────────────────────────────────

st.set_page_config(
    page_title="Raseed — Bill & Receipt Analyzer",
    page_icon="🧾",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.title("🧾 Raseed — Bill & Receipt Analyzer")
st.markdown(
    "Upload a receipt image to extract shop name, date, items, and total. "
    "Results are validated, saved as JSON, and appended to a CSV expense log."
)


# ── Sidebar ──────────────────────────────────────────────────────────────

st.sidebar.header("About")
st.sidebar.markdown(
    """
**Raseed** reads bill/receipt images using OCR, extracts structured data,
validates it, and maintains a growing CSV expense log.

- **Input:** JPG, PNG, WebP
- **Output:** Validated JSON + CSV
- **Flagged:** Mismatches between total and sum of items
"""
)

st.sidebar.header("Sample Receipts")
sample_dir = Path(__file__).resolve().parent / "sample_receipts"
sample_files = sorted(sample_dir.glob("*.*"))
sample_options = {f.name: str(f) for f in sample_files}
selected_sample = st.sidebar.selectbox(
    "Quick-load a sample:",
    [""] + list(sample_options.keys()),
)

# ── File upload ──────────────────────────────────────────────────────────

uploaded_file = st.file_uploader(
    "Choose a receipt image",
    type=["jpg", "jpeg", "png", "webp"],
    help="Supported: JPG, PNG, WebP",
)

# Determine image source
image_path = None
if uploaded_file is not None:
    # Save uploaded file to temp
    suffix = Path(uploaded_file.name).suffix or ".png"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(uploaded_file.getvalue())
        image_path = tmp.name
        source_name = uploaded_file.name
elif selected_sample:
    image_path = sample_options[selected_sample]
    source_name = selected_sample

if not image_path:
    st.info("👆 Upload a receipt image or select a sample from the sidebar.")
    st.stop()

# ── Process ──────────────────────────────────────────────────────────────

with st.spinner("Processing receipt…"):
    try:
        # Phase 1: Load
        image_input = load_image(image_path)

        # Phase 2: OCR + Parse
        raw_text = extract_text(image_input.path)
        receipt = parse_receipt(raw_text)

        # Phase 3: Schema validation
        schema = receipt_to_schema(receipt)

        # Phase 4: Validation
        warnings = validate_receipt(receipt)
        mm_flag, ext_total, calc_total, gap, detail = flag_mismatch(receipt)

        # Phase 5: Save
        json_path = save_receipt_json(schema)
        csv_path = "expenses.csv"
        append_to_csv(receipt, schema, csv_path=csv_path, source_file=source_name)

    except Exception as e:
        st.error(f"Processing failed: {e}")
        st.stop()

# ── Display results ──────────────────────────────────────────────────────

col1, col2 = st.columns([1, 1])

with col1:
    st.subheader("📷 Uploaded Receipt")
    st.image(image_path, use_container_width=True)

with col2:
    st.subheader("📊 Extracted Data")

    # Status badge
    if mm_flag:
        st.error(f"🚩 **Total Mismatch Detected** — gap = ₹{gap}")
    else:
        st.success("✅ **Totals Match**")

    # Key metrics
    meta_col1, meta_col2, meta_col3 = st.columns(3)
    meta_col1.metric("Shop", schema.shop_name)
    meta_col2.metric("Date", schema.date)
    meta_col3.metric("Items", len(schema.items))

    total_col1, total_col2, total_col3 = st.columns(3)
    total_col1.metric("Receipt Total", f"₹{schema.total:.2f}")
    total_col2.metric("Calculated", f"₹{schema.calculated_total:.2f}")
    total_col3.metric("Gap", f"₹{schema.mismatch_gap:.2f}")

    if schema.mismatch_note:
        st.info(f"📝 {schema.mismatch_note}")

# ── Items table ──────────────────────────────────────────────────────────

st.subheader("📋 Line Items")
if schema.items:
    items_data = [
        {
            "#": i + 1,
            "Name": item.name,
            "Qty": item.quantity,
            "Line Total": f"₹{item.line_total:.2f}",
            "Unit Price": f"₹{item.unit_price:.2f}",
        }
        for i, item in enumerate(schema.items)
    ]
    st.dataframe(items_data, use_container_width=True, hide_index=True)
else:
    st.warning("No line items were parsed from this receipt.")

# ── Three outputs side by side ───────────────────────────────────────────

st.subheader("📦 Three Outputs")

tab1, tab2, tab3 = st.tabs(["✅ Validated JSON", "📈 CSV Expense Log", "🚩 Flagged Receipts"])

with tab1:
    st.code(schema.to_json(), language="json")

with tab2:
    if os.path.exists(csv_path):
        with open(csv_path, "r") as f:
            st.code(f.read(), language="csv")
    else:
        st.info("CSV not yet created.")

with tab3:
    if os.path.exists(csv_path):
        import csv as csv_mod
        with open(csv_path, "r") as f:
            reader = csv_mod.DictReader(f)
            flagged = [r for r in reader if r.get("mismatch") == "True"]
        if flagged:
            st.write(f"**{len(flagged)} flagged receipt(s):**")
            for r in flagged:
                st.warning(
                    f"**{r['shop_name']}** — "
                    f"total=₹{r['receipt_total']}, "
                    f"calc=₹{r['calculated_total']}, "
                    f"gap=₹{r['mismatch_gap']}"
                )
                if r.get("mismatch_note"):
                    st.caption(f"📝 {r['mismatch_note']}")
        else:
            st.success("No flagged receipts yet.")
    else:
        st.info("CSV not yet created.")

# ── Validation warnings ──────────────────────────────────────────────────

if warnings:
    with st.expander("⚠️ Validation Warnings"):
        for w in warnings:
            st.warning(w)

# ── Footer ───────────────────────────────────────────────────────────────

st.divider()
st.caption(
    "Raseed — Built with OCR (Tesseract) + Pydantic validation. "
    "Data is appended to `expenses.csv` in the project root."
)
