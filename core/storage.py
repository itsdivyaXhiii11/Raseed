"""
Storage module — appends receipt data to a CSV expense log with
duplicate detection.

CSV format: one row per receipt (not per item).  A content-based
fingerprint prevents the same receipt from being appended twice.
"""

import csv
import hashlib
import json
import os
from typing import List, Optional, Set

from .parser import Receipt, ReceiptItem
from .schemas import ReceiptSchema


# ── CSV schema ───────────────────────────────────────────────────────────

CSV_HEADERS = [
    "fingerprint",          # SHA-256 of receipt content (dedup key)
    "shop_name",
    "date",
    "item_count",
    "items_json",           # compact JSON of all items for audit
    "receipt_total",
    "calculated_total",
    "mismatch_gap",
    "mismatch",
    "mismatch_note",
    "source_file",          # original image filename
]


# ── Fingerprint ──────────────────────────────────────────────────────────


def _receipt_fingerprint(
    receipt: Receipt,
    schema: ReceiptSchema,
    source_file: str = "",
) -> str:
    """
    Deterministic SHA-256 fingerprint of a receipt's content.

    Includes: shop_name, date, every item's (name, qty, line_total),
    total, and source file name.  Two identical receipts produce the
    same fingerprint regardless of run time.
    """
    parts = [
        receipt.shop_name.strip().lower(),
        receipt.date.strip(),
    ]
    for item in receipt.items:
        parts.append(f"{item.name.strip().lower()}|{item.quantity}|{item.line_total}")
    parts.append(f"{receipt.total}")
    parts.append(source_file)

    raw = "||".join(parts).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


# ── Existing fingerprint lookup ──────────────────────────────────────────


def _existing_fingerprints(csv_path: str) -> Set[str]:
    """Return the set of all fingerprints already in the CSV."""
    if not os.path.isfile(csv_path):
        return set()

    fps: Set[str] = set()
    try:
        with open(csv_path, "r", newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            if "fingerprint" in (reader.fieldnames or []):
                for row in reader:
                    fp = row.get("fingerprint", "").strip()
                    if fp:
                        fps.add(fp)
    except Exception:
        pass  # corrupted file — treat as empty
    return fps


# ── CSV append (with dedup) ──────────────────────────────────────────────


def append_to_csv(
    receipt: Receipt,
    schema: ReceiptSchema,
    csv_path: str = "expenses.csv",
    source_file: str = "",
    force: bool = False,
) -> bool:
    """
    Append a receipt to the CSV expense log.

    Duplicate detection: a SHA-256 fingerprint is computed from the
    receipt content.  If the fingerprint already exists in the CSV,
    the row is **skipped** unless *force* is True.

    Args:
        receipt: Parsed Receipt object (used for fingerprint).
        schema: Validated ReceiptSchema (used for all CSV fields).
        csv_path: Path to the CSV file.
        source_file: Original image filename (for audit trail).
        force: If True, skip duplicate check and always append.

    Returns:
        True if a new row was written, False if skipped (duplicate).
    """
    fp = _receipt_fingerprint(receipt, schema, source_file)

    # ── Duplicate check ──────────────────────────────────────────────
    if not force:
        existing = _existing_fingerprints(csv_path)
        if fp in existing:
            return False  # duplicate — skip silently

    # ── Append ───────────────────────────────────────────────────────
    file_exists = os.path.isfile(csv_path)

    with open(csv_path, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if not file_exists:
            writer.writerow(CSV_HEADERS)

        writer.writerow([
            fp,
            schema.shop_name,
            schema.date,
            len(schema.items),
            json.dumps(
                [{"name": i.name, "qty": i.quantity, "line_total": i.line_total}
                 for i in schema.items],
                ensure_ascii=False,
            ),
            schema.total,
            schema.calculated_total,
            schema.mismatch_gap,
            schema.total_mismatch,
            schema.mismatch_note,
            source_file,
        ])

    return True


# ── JSON output (kept for backward compat) ───────────────────────────────


def receipt_to_json(receipt: Receipt, indent: int = 2) -> str:
    """Serialise a Receipt to a pretty-printed JSON string."""
    return json.dumps(receipt.to_dict(), indent=indent, ensure_ascii=False)
