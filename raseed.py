#!/usr/bin/env python3
"""
Raseed — Bill & Receipt Analyzer

Usage:
    python raseed.py <image_path> [--json] [--verbose]
"""

import argparse
import sys

from core.ocr import extract_text
from core.parser import parse_receipt
from core.validator import validate_receipt, flag_mismatch
from core.storage import append_to_csv, receipt_to_json


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Raseed — analyse a bill/receipt image and log expenses."
    )
    parser.add_argument("image", help="Path to the receipt image file")
    parser.add_argument("--json", action="store_true", help="Output JSON to stdout")
    parser.add_argument(
        "--csv", default="expenses.csv", help="Path to CSV expense log (default: expenses.csv)"
    )
    parser.add_argument("--verbose", "-v", action="store_true", help="Print debug information")
    args = parser.parse_args()

    # ── Step 1: OCR ──────────────────────────────────────────────────────
    if args.verbose:
        print(f"[*] Reading image: {args.image}", file=sys.stderr)

    raw_text = extract_text(args.image)

    if args.verbose:
        print(f"[*] Raw OCR text:\n{raw_text}\n", file=sys.stderr)

    # ── Step 2: Parse ────────────────────────────────────────────────────
    receipt = parse_receipt(raw_text)

    # ── Step 3: Validate ─────────────────────────────────────────────────
    warnings = validate_receipt(receipt)
    mismatch_flag, extracted_total, calc_total = flag_mismatch(receipt)

    # ── Step 4: Output ───────────────────────────────────────────────────
    if args.json:
        print(receipt_to_json(receipt))
    else:
        print(receipt_to_json(receipt))
        print(file=sys.stderr)

        print("── Validation ──────────────────────────────", file=sys.stderr)
        if warnings:
            for w in warnings:
                print(f"  ⚠  {w}", file=sys.stderr)
        else:
            print("  ✓  All checks passed.", file=sys.stderr)

        if mismatch_flag:
            print(
                f"  🚩 TOTAL MISMATCH: extracted={extracted_total} ≠ calculated={calc_total}",
                file=sys.stderr,
            )
        else:
            print(f"  ✓  Total matches ({extracted_total} == {calc_total})", file=sys.stderr)

    # ── Step 5: Append to CSV ────────────────────────────────────────────
    append_to_csv(receipt, csv_path=args.csv)
    if args.verbose:
        print(f"[*] Appended to {args.csv}", file=sys.stderr)


if __name__ == "__main__":
    main()
