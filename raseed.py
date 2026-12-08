#!/usr/bin/env python3
"""
Raseed — Bill & Receipt Analyzer

Usage:
    python raseed.py [image_path] [--vision] [--json] [--verbose]

Extraction modes:
    (default)  Tesseract OCR + heuristic parser (offline)
    --vision   Vision LLM (requires RASEED_LLM_API_KEY and a vision model)

If no image path is given, an interactive file-picker dialog opens.
"""

import argparse
import sys
from pathlib import Path

from core.input_handler import resolve_input
from core.ocr import extract_text
from core.parser import parse_receipt
from core.validator import validate_receipt, flag_mismatch
from core.storage import append_to_csv, receipt_to_json
from core.schemas import receipt_to_schema, save_receipt_json


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Raseed — analyse a bill/receipt image and log expenses."
    )
    parser.add_argument(
        "image", nargs="?", default=None,
        help="Path to the receipt image file (JPG, PNG, WebP). Omit for interactive file picker.",
    )
    parser.add_argument(
        "--vision", action="store_true",
        help="Use vision LLM instead of OCR (requires RASEED_LLM_API_KEY)",
    )
    parser.add_argument("--json", action="store_true", help="Output JSON to stdout")
    parser.add_argument(
        "--csv", default="expenses.csv",
        help="Path to CSV expense log (default: expenses.csv)",
    )
    parser.add_argument("--force", action="store_true", help="Bypass duplicate detection and append anyway")
    parser.add_argument("--verbose", "-v", action="store_true", help="Print debug information")
    args = parser.parse_args()

    # ── Phase 1: Input handling ─────────────────────────────────────────
    image_input = resolve_input(args.image)

    if args.verbose:
        print(f"[*] Loaded image: {image_input}", file=sys.stderr)
        print(f"[*] Base64 length: {len(image_input.encode_base64())} chars", file=sys.stderr)

    # ── Phase 2: Extraction (OCR or Vision LLM) ─────────────────────────
    if args.vision:
        from core.vision_llm import extract_with_vision_llm
        if args.verbose:
            print("[*] Using vision LLM for extraction", file=sys.stderr)
        receipt = extract_with_vision_llm(image_input)
    else:
        raw_text = extract_text(image_input.path)
        if args.verbose:
            print(f"[*] Raw OCR text:\n{raw_text}\n", file=sys.stderr)
        receipt = parse_receipt(raw_text)

    # ── Phase 3: Validate & convert to Pydantic schema ──────────────────
    try:
        schema = receipt_to_schema(receipt)
    except Exception as e:
        print(f"✗ Schema validation failed: {e}", file=sys.stderr)
        sys.exit(1)

    # Save validated JSON to disk (one file per receipt)
    json_path = save_receipt_json(schema)
    if args.verbose:
        print(f"[*] Saved validated JSON: {json_path}", file=sys.stderr)

    # ── Phase 4: Validation warnings ────────────────────────────────────
    warnings = validate_receipt(receipt)
    mismatch_flag, extracted_total, calc_total, gap, detail = flag_mismatch(receipt)

    # ── Phase 5: Output ─────────────────────────────────────────────────
    output_json = schema.to_json()
    if args.json:
        print(output_json)
    else:
        print(output_json)
        print(file=sys.stderr)

        print("── Validation ──────────────────────────────", file=sys.stderr)
        if warnings:
            for w in warnings:
                print(f"  ⚠  {w}", file=sys.stderr)
        else:
            print("  ✓  All checks passed.", file=sys.stderr)

        if mismatch_flag:
            print(
                f"  🚩 TOTAL MISMATCH: extracted={extracted_total} ≠ "
                f"calculated={calc_total}  (gap={gap})",
                file=sys.stderr,
            )
            if schema.mismatch_note:
                print(f"  📝 Note: {schema.mismatch_note}", file=sys.stderr)
        else:
            print(f"  ✓  Total matches ({extracted_total} == {calc_total})", file=sys.stderr)

    # ── Phase 6: Append to CSV ──────────────────────────────────────────
    appended = append_to_csv(
        receipt,
        schema,
        csv_path=args.csv,
        source_file=image_input.filename,
        force=args.force,
    )
    if args.verbose:
        if appended:
            print(f"[*] Appended to {args.csv}", file=sys.stderr)
        else:
            print(f"[*] Skipped (duplicate): {args.csv}", file=sys.stderr)


if __name__ == "__main__":
    main()
