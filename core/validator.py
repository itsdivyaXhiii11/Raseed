"""
Validator module — validates extracted receipt data and flags discrepancies.
"""

from typing import List, Tuple
from .parser import Receipt, ReceiptItem


def validate_receipt(receipt: Receipt) -> List[str]:
    """
    Validate a parsed Receipt and return a list of warning/error messages.

    Checks performed:
        - Shop name is present.
        - Date is present.
        - At least one item exists.
        - Every item has a non-empty name and positive line total.
        - Total matches the sum of line totals within a tolerance.
        - Total is positive.

    Returns:
        A list of human-readable validation messages. Empty list = valid.
    """
    warnings: List[str] = []

    if not receipt.shop_name:
        warnings.append("Missing shop name.")

    if not receipt.date:
        warnings.append("Missing or unrecognised date.")

    if not receipt.items:
        warnings.append("No line items found.")
    else:
        for idx, item in enumerate(receipt.items, start=1):
            if not item.name:
                warnings.append(f"Item #{idx} has an empty name.")
            if item.line_total <= 0:
                warnings.append(f"Item #{idx} ('{item.name}') has non-positive line total {item.line_total}.")

    if receipt.total <= 0:
        warnings.append(f"Total is non-positive ({receipt.total}).")

    if receipt.total_mismatch:
        warnings.append(
            f"Total mismatch: extracted total = {receipt.total}, "
            f"calculated total = {receipt.calculated_total}."
        )

    return warnings


def flag_mismatch(receipt: Receipt) -> Tuple[bool, float, float]:
    """
    Convenience wrapper to check if the extracted total differs from
    the sum of items.

    Returns:
        (mismatch_flag, extracted_total, calculated_total)
    """
    return receipt.total_mismatch, receipt.total, receipt.calculated_total
