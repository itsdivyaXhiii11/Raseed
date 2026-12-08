# Raseed — Bill & Receipt Analyzer

An intelligent agent that reads uploaded bill/receipt images, extracts key information using OCR, and maintains a structured expense log.

## Features

- **OCR Extraction** — Reads shop name, date, line items, and total from receipt images
- **Structured JSON Output** — Validated JSON per receipt
- **CSV Expense Log** — Automatically appends each receipt to a growing CSV file
- **Total Validation** — Flags receipts where the extracted total doesn't match the sum of individual items

## Project Structure

```
Raseed/
├── README.md
├── requirements.txt
├── raseed.py              # Main CLI entry point
├── core/
│   ├── __init__.py
│   ├── ocr.py             # OCR extraction logic
│   ├── parser.py          # Parse raw OCR text into structured data
│   ├── validator.py       # Validate and flag mismatches
│   └── storage.py         # CSV append & JSON output
├── expenses.csv           # Growing expense log
└── sample_receipts/       # Sample bill images for testing
```

## Installation

```bash
pip install -r requirements.txt
```

You also need **Tesseract OCR** installed on your system:

- **macOS**: `brew install tesseract`
- **Ubuntu/Debian**: `sudo apt install tesseract-ocr`
- **Windows**: Download from [GitHub UB-Mannheim/tesseract](https://github.com/UB-Mannheim/tesseract/wiki)

## Usage

```bash
# Analyze a single receipt image
python raseed.py path/to/receipt.jpg

# Analyze and output JSON
python raseed.py path/to/receipt.jpg --json

# Analyze with verbose debug output
python raseed.py path/to/receipt.jpg --verbose
```

## Output

### JSON (per receipt)
```json
{
  "shop_name": "Big Bazaar",
  "date": "2024-12-01",
  "items": [
    {"name": "Milk", "quantity": 1, "price": 56.0},
    {"name": "Bread", "quantity": 1, "price": 35.0}
  ],
  "total": 91.0,
  "calculated_total": 91.0,
  "total_mismatch": false
}
```

### CSV (growing log)
```
shop_name,date,item_name,quantity,price,total,calculated_total,mismatch
Big Bazaar,2024-12-01,Milk,1,56.0,91.0,91.0,False
Big Bazaar,2024-12-01,Bread,1,35.0,91.0,91.0,False
```
