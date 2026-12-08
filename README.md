# Raseed

A bill and receipt analyzer that extracts structured data from receipt images and maintains an expense log with automatic mismatch detection.

## Overview

Raseed processes receipt images through a five-stage pipeline: image loading, text extraction (OCR or vision LLM), structured parsing, schema validation, and output generation. It produces validated JSON per receipt, a growing CSV expense log, and automatic flagging when the printed total does not match the sum of line items.

## Features

- **Image input** — JPG, PNG, WebP via CLI, file picker, or drag-and-drop
- **Text extraction** — Tesseract OCR (offline) or optional vision LLM (API-based)
- **Structured output** — Pydantic-validated JSON with type constraints and YYYY-MM-DD dates
- **Expense log** — CSV with one row per receipt, SHA-256 fingerprint deduplication
- **Mismatch detection** — Compares printed total against calculated sum; flags discrepancies with a human-readable gap analysis note
- **Web interface** — Browser-based UI served by Python's built-in HTTP server (no external dependencies)

## Requirements

- Python 3.10+
- Tesseract OCR ([installation guide](https://github.com/tesseract-ocr/tesseract))
- Pillow, pytesseract, pydantic

## Installation

```bash
git clone https://github.com/itsdivyaXhiii11/Raseed.git
cd Raseed
pip install -r requirements.txt
```

Install Tesseract OCR:

```
# macOS
brew install tesseract

# Ubuntu
sudo apt install tesseract-ocr

# Windows
# Download from https://github.com/UB-Mannheim/tesseract/wiki
```

## Usage

### Command line

```bash
# Process a receipt image
python raseed.py sample_receipts/01_big_bazaar.png

# Verbose output
python raseed.py sample_receipts/01_big_bazaar.png --verbose

# JSON-only output
python raseed.py sample_receipts/01_big_bazaar.png --json

# Use vision LLM instead of OCR
export RASEED_LLM_API_KEY="your-api-key"
python raseed.py sample_receipts/01_big_bazaar.png --vision

# Open interactive file picker
python raseed.py
```

### Web interface

```bash
python server.py
```

Opens a browser at `http://localhost:8080`. The interface supports:

- Drag-and-drop or file picker image upload
- Sample receipt quick-loader from sidebar
- Side-by-side image and extracted data view
- Four output panels: JSON, CSV, flagged receipts, analytics
- Session history with bar charts

## Outputs

### 1. Validated JSON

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

### 2. CSV expense log

Appended to `expenses.csv` with one row per receipt:

```
fingerprint,shop_name,date,item_count,items_json,receipt_total,calculated_total,mismatch_gap,mismatch,mismatch_note,source_file
```

### 3. Flagged receipts

Receipts where the printed total differs from the calculated sum (tolerance: 0.01) are flagged with:

- `total_mismatch: true` in JSON
- `mismatch=True` in CSV
- A human-readable note explaining the gap (e.g., "gap equals 33.0, possible tax / service charge / rounding")

## Sample receipts

| File | Format | Type | Items | Total | Match |
|---|---|---|---|---|---|
| `01_big_bazaar.png` | PNG | Normal | 3 | 103.00 | Yes |
| `02_dmart.png` | PNG | Normal | 3 | 410.00 | Yes |
| `03_amazon_fresh.png` | PNG | Normal | 2 | 380.00 | Yes |
| `04_local_kirana.png` | PNG | Normal | 4 | 442.00 | Yes |
| `05_mismatch_freshmart.png` | PNG | Mismatch | 3 | 100.00 | No |
| `06_mismatch_medplus.png` | PNG | Mismatch | 2 | 150.00 | No |
| `07_swiggy.jpg` | JPG | Normal | 3 | 285.00 | Yes |
| `08_mismatch_zomato.jpg` | JPG | Mismatch | 3 | 620.00 | No |
| `09_reliance_smart.webp` | WebP | Normal | 3 | 413.00 | Yes |
| `10_mismatch_electronics.webp` | WebP | Mismatch | 2 | 1300.00 | No |
| `11_tea_stall.png` | PNG | Single item | 1 | 10.00 | Yes |
| `12_no_items.jpg` | JPG | Edge case | 0 | 50.00 | No |

## Project structure

```
Raseed/
├── server.py                  Web interface server
├── raseed.py                  Command-line entry point
├── requirements.txt           Python dependencies
├── README.md                  This file
├── expenses.csv               Growing CSV expense log
├── receipts_json/             Per-receipt JSON output
├── sample_receipts/           Test receipt images
│   └── generate_batch.py      Script to regenerate sample images
├── core/
│   ├── input_handler.py       Image validation and loading
│   ├── ocr.py                 Tesseract OCR extraction
│   ├── parser.py              Receipt text parsing
│   ├── vision_llm.py          Vision LLM extraction (optional)
│   ├── schemas.py             Pydantic validation schemas
│   ├── validator.py           Validation and mismatch analysis
│   └── storage.py             CSV and JSON output
└── tests/
    └── test_full_pipeline.py  Pipeline test suite
```

## Testing

```bash
python tests/test_full_pipeline.py
```

Runs all 12 sample receipts through the full pipeline and reports field-level accuracy.

## Vision LLM (optional)

Raseed supports extracting receipt data using a vision-capable LLM via any OpenAI-compatible API:

```bash
export RASEED_LLM_API_KEY="your-api-key"
export RASEED_LLM_MODEL="gpt-4o"
export RASEED_LLM_BASE_URL="https://api.openai.com/v1"

python raseed.py receipt.jpg --vision
```

The vision prompt extracts the same structured JSON format. On schema validation failure, the request is automatically retried once.

## License

MIT
