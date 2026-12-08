---
marp: true
theme: default
class:
  - lead
  - invert
---

# 🧾 Raseed — Bill & Receipt Analyzer

**An intelligent agent that reads, extracts, validates, and logs receipt data**

---

## Slide 1: The Problem & Solution

### The Problem
Manual entry of receipts is **slow**, **error-prone**, and **doesn't scale**.

Every expense report requires:
1. Finding the paper/digital receipt
2. Reading the shop name, date, items, and total
3. Typing them into a spreadsheet
4. Double-checking the math

### The Solution — Raseed
| Step | What Raseed does |
|---|---|
| **Input** | Accepts JPG, PNG, WebP via CLI or drag-and-drop |
| **Extract** | OCR reads the text; optional Vision LLM for AI extraction |
| **Validate** | Pydantic schema enforces types, dates, and non-negative values |
| **Log** | Appends to a growing CSV with duplicate detection |
| **Flag** | Compares total vs sum(items); flags mismatches with gap analysis |

---

## Slide 2: Architecture & Outputs

### Pipeline
```
Image 📷 → Input Handler → OCR / Vision LLM → Parser → Schema Validation → Output
```

### Three Outputs

| # | Output | Format | Location |
|---|---|---|---|
| 1 | **Validated JSON** | `{shop, date, items[], total, mismatch}` | `receipts_json/{shop}_{date}.json` |
| 2 | **CSV Expense Log** | One row per receipt, auto-growing | `expenses.csv` |
| 3 | **Flagged Receipts** | `total_mismatch: true` + mismatch_note | In both JSON & CSV |

### Mismatch Detection
```
total = 100.00  (extracted from receipt)
sum(items) = 67.00  (30 + 12 + 25)
gap = 33.00
→ 🚩 FLAGGED: "possible tax / service charge / rounding"
```

### Accuracy: **100%** (12/12 receipts)

---

## Slide 3: Demo & How to Run

### Quick Start
```bash
# Install
pip install -r requirements.txt
brew install tesseract          # macOS

# CLI
python raseed.py sample_receipts/01_big_bazaar.png --verbose

# Web UI
streamlit run app.py

# Test Suite
python tests/test_full_pipeline.py
```

### Demo Flow
```
1. Upload receipt image (or pick a sample)
2. See extracted data: shop, date, items, total
3. View validated JSON output
4. Check the growing CSV expense log
5. See mismatch flag on deliberately wrong receipts
```

### What's Next
- **Vision LLM** — AI-powered extraction with `--vision` flag
- **Batch mode** — Process multiple receipts at once
- **Cloud deployment** — Deploy Streamlit on Streamlit Cloud / Hugging Face

---

*Built with Python, Tesseract OCR, Pydantic, and Streamlit*
