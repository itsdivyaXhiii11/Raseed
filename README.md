# 🧾 Raseed — Bill & Receipt Analyzer

An intelligent agent that reads uploaded bill/receipt images, extracts shop name, date, items and total as structured JSON, validates the data, and appends it to a growing CSV expense log — with automatic flagging when the extracted total doesn't match the sum of items.

## Features

| Feature | Status |
|---|---|
| **Image input** — JPG, PNG, WebP via CLI or drag-and-drop | ✅ |
| **OCR extraction** — Tesseract reads receipt text | ✅ |
| **Vision LLM** — Optional AI-powered extraction (`--vision`) | ✅ |
| **Structured JSON** — Validated with Pydantic schema | ✅ |
| **CSV expense log** — One row per receipt, auto-growing | ✅ |
| **Duplicate detection** — SHA-256 fingerprint prevents re-upload duplicates | ✅ |
| **Total mismatch flag** — Flags when total ≠ sum(items) with gap analysis | ✅ |
| **Mismatch notes** — "gap equals 33.0, possible tax / service charge" | ✅ |
| **Web UI** — Beautiful browser interface (zero extra deps) | ✅ |
| **Test suite** — 12 receipts, 100% accuracy | ✅ |

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Install Tesseract OCR
# macOS:   brew install tesseract
# Ubuntu:  sudo apt install tesseract-ocr

# Run the CLI
python raseed.py sample_receipts/01_big_bazaar.png

# Run the Web UI (opens at http://localhost:8080)
python server.py
```

## Usage

### CLI

```bash
# Basic usage
python raseed.py receipt.jpg

# With verbose output
python raseed.py receipt.png --verbose

# JSON-only output
python raseed.py receipt.webp --json

# Use vision LLM instead of OCR (set RASEED_LLM_API_KEY first)
python raseed.py receipt.jpg --vision

# Bypass duplicate detection
python raseed.py receipt.jpg --force

# No argument = interactive file picker
python raseed.py
```

### Web UI

```bash
python server.py
```

Opens a browser at `http://localhost:8080` with:
- Drag-and-drop image upload
- Sample receipt quick-loader from sidebar
- Side-by-side image + extracted data view
- Four output tabs: JSON, CSV, Flagged Receipts, Analytics
- Interactive bar charts for totals vs calculated and mismatch gaps
- Session history with per-receipt tracking
- Dark glass-morphism design with animations

## Three Outputs

### 1. ✅ Validated JSON (per receipt)

Saved to `receipts_json/{shop}_{date}.json`:

```json
{
  "shop_name": "Big Bazaar",
  "date": "2024-12-01",
  "items": [
    {"name": "Milk", "quantity": 1, "line_total": 56.0, "unit_price": 56.0},
    {"name": "Bread", "quantity": 1, "line_total": 35.0, "unit_price": 35.0},
    {"name": "Eggs", "quantity": 2, "line_total": 12.0, "unit_price": 6.0}
  ],
  "total": 103.0,
  "calculated_total": 103.0,
  "mismatch_gap": 0.0,
  "total_mismatch": false,
  "mismatch_note": ""
}
```

### 2. 📈 CSV Expense Log (growing)

Appended to `expenses.csv` with one row per receipt:

| fingerprint | shop_name | date | item_count | receipt_total | calculated_total | mismatch_gap | mismatch | mismatch_note | source_file |
|---|---|---|---|---|---|---|---|---|---|
| `7dedb3...` | Big Bazaar | 2024-12-01 | 3 | 103.0 | 103.0 | 0.0 | False | | 01_big_bazaar.png |
| `a1b2c3...` | FreshMart | 2024-11-15 | 3 | 100.0 | 67.0 | 33.0 | True | gap equals 33.0, possible tax / service charge / rounding | 05_mismatch_freshmart.png |

### 3. 🚩 Flagged Receipts

Receipts where `total ≠ calculated_total` (tolerance: ±0.01) get flagged with:
- `total_mismatch: true` in JSON
- `mismatch=True` in CSV
- A human-readable `mismatch_note` explaining the gap

## Sample Receipts

| File | Format | Type | Total | Calc | Match? |
|---|---|---|---|---|---|
| `01_big_bazaar.png` | PNG | Normal | 103.00 | 103.00 | ✓ |
| `02_dmart.png` | PNG | Normal | 410.00 | 410.00 | ✓ |
| `03_amazon_fresh.png` | PNG | Normal | 380.00 | 380.00 | ✓ |
| `04_local_kirana.png` | PNG | Normal | 442.00 | 442.00 | ✓ |
| `05_mismatch_freshmart.png` | PNG | **Mismatch** | 100.00 | 67.00 | 🚩 |
| `06_mismatch_medplus.png` | PNG | **Mismatch** | 150.00 | 65.00 | 🚩 |
| `07_swiggy.jpg` | JPG | Normal | 285.00 | 285.00 | ✓ |
| `08_mismatch_zomato.jpg` | JPG | **Mismatch** | 620.00 | 500.00 | 🚩 |
| `09_reliance_smart.webp` | WebP | Normal | 413.00 | 413.00 | ✓ |
| `10_mismatch_electronics.webp` | WebP | **Mismatch** | 1300.00 | 1198.00 | 🚩 |
| `11_tea_stall.png` | PNG | Single item | 10.00 | 10.00 | ✓ |
| `12_no_items.jpg` | JPG | Edge case | 50.00 | 0.00 | 🚩 |

## Vision LLM (Optional)

```bash
export RASEED_LLM_API_KEY="your-api-key"
export RASEED_LLM_MODEL="gpt-4o"        # default
export RASEED_LLM_BASE_URL="https://api.openai.com/v1"  # default

python raseed.py receipt.jpg --vision
```

The vision prompt is designed to extract the same structured JSON format.
On schema validation failure, the request is automatically retried once.

## Test Suite

```bash
python tests/test_full_pipeline.py
```

Runs all 12 receipts through the full pipeline and reports field-level accuracy.

## Project Structure

```
Raseed/
├── server.py                  # Web UI server (Python built-in, no deps)
├── raseed.py                  # CLI entry point
├── requirements.txt
├── README.md
├── slides.md                  # Presentation slides
├── demo_script.md             # Demo video script
├── expenses.csv               # Growing CSV expense log
├── receipts_json/             # One JSON file per receipt
├── sample_receipts/           # 12 test receipt images
│   ├── generate_batch.py      # Script to regenerate samples
│   ├── 01_big_bazaar.png
│   ├── 05_mismatch_freshmart.png
│   └── ...
├── core/
│   ├── input_handler.py       # Image validation & loading
│   ├── ocr.py                 # Tesseract OCR
│   ├── parser.py              # Heuristic text parser
│   ├── vision_llm.py          # Vision LLM extraction
│   ├── schemas.py             # Pydantic validation schemas
│   ├── validator.py           # Validation & mismatch analysis
│   └── storage.py             # CSV + JSON output
└── tests/
    └── test_full_pipeline.py  # Comprehensive test suite
```

## Accuracy

**100%** across 12 test receipts (7 normal + 4 mismatch + 1 edge case).

| Field | Accuracy |
|---|---|
| Image loading | 12/12 (100%) |
| Schema validation | 12/12 (100%) |
| Shop name | 12/12 (100%) |
| Date | 12/12 (100%) |
| Item count | 12/12 (100%) |
| Total | 12/12 (100%) |
| Mismatch flag | 12/12 (100%) |
