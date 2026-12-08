#!/usr/bin/env python3
"""
Phase 6 — Full pipeline test suite.

Runs all 12 sample receipts through the complete pipeline and reports
accuracy for every field: shop_name, date, items, total, mismatch flag.

Usage:
    python tests/test_full_pipeline.py
"""

import csv
import json
import os
import sys
import tempfile
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.input_handler import load_image
from core.ocr import extract_text
from core.parser import parse_receipt
from core.validator import validate_receipt, flag_mismatch
from core.schemas import receipt_to_schema, save_receipt_json
from core.storage import append_to_csv


# ── Ground truth ─────────────────────────────────────────────────────────
# (filename, expected_shop, expected_date, expected_item_count, expected_total, expects_mismatch)

GROUND_TRUTH = [
    # Normal receipts (should pass)
    ("01_big_bazaar.png",       "Big Bazaar",           "2024-12-01", 3, 103.0, False),
    ("02_dmart.png",            "DMart",                "2024-12-05", 3, 410.0, False),
    ("03_amazon_fresh.png",     "Amazon Fresh",         "2024-12-10", 2, 380.0, False),
    ("04_local_kirana.png",     "Sharma Kirana Store",  "2024-12-12", 4, 442.0, False),
    ("07_swiggy.jpg",           "Swiggy Instamart",     "2024-12-20", 3, 285.0, False),
    ("09_reliance_smart.webp",  "Reliance Smart",       "2024-12-24", 3, 413.0, False),
    ("11_tea_stall.png",        "Corner Tea Stall",     "2024-10-20", 1,  10.0, False),
    # Mismatch receipts (should flag)
    ("05_mismatch_freshmart.png",      "FreshMart",          "2024-11-15", 3, 100.0, True),
    ("06_mismatch_medplus.png",        "MedPlus Pharmacy",   "2024-11-18", 2, 150.0, True),
    ("08_mismatch_zomato.jpg",         "Zomato",             "2024-12-22", 3, 620.0, True),
    ("10_mismatch_electronics.webp",   "Croma Electronics",  "2024-12-26", 2, 1300.0, True),
    ("12_no_items.jpg",                "Parking Receipt",    "2024-12-28", 0,  50.0, True),
]


def run_tests(sample_dir: str) -> dict:
    """Run all tests and return a results dict."""
    results = {
        "total": len(GROUND_TRUTH),
        "passed": 0,
        "failed": 0,
        "field_results": [],
        "csv_rows": 0,
        "json_files": 0,
    }

    tmpdir = tempfile.mkdtemp(prefix="raseed_test_")
    csv_path = os.path.join(tmpdir, "expenses.csv")
    json_dir = os.path.join(tmpdir, "receipts_json")

    for filename, exp_shop, exp_date, exp_items, exp_total, exp_mismatch in GROUND_TRUTH:
        img_path = os.path.join(sample_dir, filename)
        field_ok = True
        field_log = {"file": filename, "checks": []}

        # ── Phase 1: Load ──────────────────────────────────────────────
        try:
            image_input = load_image(img_path)
            field_log["checks"].append(("load", True, ""))
        except Exception as e:
            field_log["checks"].append(("load", False, str(e)))
            field_ok = False
            results["field_results"].append(field_log)
            results["failed"] += 1
            continue

        # ── Phase 2: OCR + Parse ───────────────────────────────────────
        raw_text = extract_text(image_input.path)
        receipt = parse_receipt(raw_text)

        # ── Phase 3: Schema validation ─────────────────────────────────
        try:
            schema = receipt_to_schema(receipt)
            field_log["checks"].append(("schema", True, ""))
        except Exception as e:
            field_log["checks"].append(("schema", False, str(e)))
            field_ok = False
            results["field_results"].append(field_log)
            results["failed"] += 1
            continue

        # ── Check each field ───────────────────────────────────────────
        # Shop name
        shop_ok = schema.shop_name.lower() == exp_shop.lower()
        if not shop_ok:
            field_log["checks"].append(("shop_name", False,
                f"got '{schema.shop_name}', expected '{exp_shop}'"))
            field_ok = False
        else:
            field_log["checks"].append(("shop_name", True, ""))

        # Date
        date_ok = schema.date == exp_date
        if not date_ok:
            field_log["checks"].append(("date", False,
                f"got '{schema.date}', expected '{exp_date}'"))
            field_ok = False
        else:
            field_log["checks"].append(("date", True, ""))

        # Item count
        count_ok = len(schema.items) == exp_items
        if not count_ok:
            field_log["checks"].append(("item_count", False,
                f"got {len(schema.items)}, expected {exp_items}"))
            field_ok = False
        else:
            field_log["checks"].append(("item_count", True, ""))

        # Total
        total_ok = abs(schema.total - exp_total) < 0.01
        if not total_ok:
            field_log["checks"].append(("total", False,
                f"got {schema.total}, expected {exp_total}"))
            field_ok = False
        else:
            field_log["checks"].append(("total", True, ""))

        # Mismatch flag
        mm_ok = schema.total_mismatch == exp_mismatch
        if not mm_ok:
            field_log["checks"].append(("mismatch_flag", False,
                f"got {schema.total_mismatch}, expected {exp_mismatch}"))
            field_ok = False
        else:
            field_log["checks"].append(("mismatch_flag", True, ""))

        # ── Save outputs ───────────────────────────────────────────────
        save_receipt_json(schema, output_dir=json_dir)
        append_to_csv(receipt, schema, csv_path=csv_path, source_file=filename)

        if field_ok:
            results["passed"] += 1
        else:
            results["failed"] += 1

        results["field_results"].append(field_log)

    # ── Count outputs ─────────────────────────────────────────────────
    results["csv_rows"] = len(list(csv.DictReader(open(csv_path))))
    results["json_files"] = len(os.listdir(json_dir))

    return results


def print_report(results: dict):
    """Pretty-print the test report."""
    total = results["total"]
    passed = results["passed"]
    failed = results["failed"]
    accuracy = (passed / total) * 100 if total > 0 else 0

    print("=" * 70)
    print("  RASEED — Full Pipeline Test Report")
    print("=" * 70)
    print()
    print(f"  Total receipts tested:  {total}")
    print(f"  Passed:                 {passed}")
    print(f"  Failed:                 {failed}")
    print(f"  Accuracy:               {accuracy:.1f}%")
    print()
    print(f"  CSV rows written:       {results['csv_rows']}")
    print(f"  JSON files saved:       {results['json_files']}")
    print()

    # Per-receipt breakdown
    print("  ── Per-receipt breakdown ──────────────────────────────")
    print(f"  {'File':35s} {'Result':8s} {'Failures'}")
    print(f"  {'-'*35} {'-'*8} {'-'*30}")
    for fr in results["field_results"]:
        failed_checks = [c for c in fr["checks"] if not c[1]]
        status = "✓ PASS" if not failed_checks else "✗ FAIL"
        failures = "; ".join(f"{c[0]}: {c[2]}" for c in failed_checks) if failed_checks else ""
        print(f"  {fr['file']:35s} {status:8s} {failures}")

    print()
    print("  ── Field-level accuracy ───────────────────────────────")
    # Aggregate per field
    field_counts = {}
    for fr in results["field_results"]:
        for check in fr["checks"]:
            name = check[0]
            ok = check[1]
            field_counts.setdefault(name, {"ok": 0, "total": 0})
            field_counts[name]["total"] += 1
            if ok:
                field_counts[name]["ok"] += 1

    for name, counts in sorted(field_counts.items()):
        pct = (counts["ok"] / counts["total"]) * 100
        bar = "█" * int(pct / 5) + "░" * (20 - int(pct / 5))
        print(f"  {name:20s} {bar} {counts['ok']}/{counts['total']} ({pct:.0f}%)")

    print()
    print("=" * 70)


def main():
    sample_dir = os.path.join(os.path.dirname(__file__), "..", "sample_receipts")
    if not os.path.isdir(sample_dir):
        print(f"✗ Sample directory not found: {sample_dir}")
        sys.exit(1)

    results = run_tests(sample_dir)
    print_report(results)

    # Exit code
    sys.exit(0 if results["failed"] == 0 else 1)


if __name__ == "__main__":
    main()
