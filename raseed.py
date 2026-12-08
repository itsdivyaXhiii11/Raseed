#!/usr/bin/env python3
"""
Raseed — Bill & Receipt Analyzer

Usage:
    python raseed.py [image_path] [--json] [--verbose]

If no image path is given, an interactive file-picker dialog opens.
"""

import argparse
import sys

from core.input_handler import resolve_input
from core.ocr import extract_text
from core.parser import parse_receipt
from core.validator import validate_receipt, flag_mismatch
from core.storage import append_to_csv, receipt_to_json


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Raseed — analyse a bill/receipt image and log expenses."
    )
    parser.add_argument(
        "image", nargs="?", default=None,
        help="Path to the receipt image file (JPG, PNG, WebP). Omit for interactive file picker.",
    )
    parser.add_argument("--json", action="store_true", help="Output JSON to stdout")
    parser.add_argument(
        "--csv", default="expenses.csv",
        help="Path to CSV expense log (default: expenses.csv)",
    )
    parser.add_argument("--verbose", "-v", action="store_true", help="Print debug information")
    args = parser.parse_args()

    # ── Phase 1: Input handling ─────────────────────────────────────────
    image_input = resolve_input(args.image)

    if args.verbose:
        print(f"[*] Loaded image: {image_input}", file=sys.stderr)
        print(f"[*] Base64 length: {len(image_input.encode_base64())} chars", file=sys.stderr)

    # ── Phase 2: OCR ────────────────────────────────────────────────────
    raw_text = extract_text(image_input.path)

    if args.verbose:
        print(f"[*] Raw OCR text:\n{raw_text}\n", file=sys.stderr)

    # ── Phase 3: Parse ──────────────────────────────────────────────────
    receipt = parse_receipt(raw_text)

    # ── Phase 4: Validate ───────────────────────────────────────────────
    warnings = validate_receipt(receipt)
    mismatch_flag, extracted_total, calc_total = flag_mismatch(receipt)

    # ── Phase 5: Output ─────────────────────────────────────────────────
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

    # ── Phase 6: Append to CSV ──────────────────────────────────────────
    append_to_csv(receipt, csv_path=args.csv)
    if args.verbose:
        print(f"[*] Appended to {args.csv}", file=sys.stderr)


if __name__ == "__main__":
    main()
