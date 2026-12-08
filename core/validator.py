"""
Validator module — validates extracted receipt data and flags discrepancies
with detailed mismatch analysis.
"""

from typing import List, Tuple
from .parser import Receipt, ReceiptItem


def _mismatch_detail(receipt: Receipt) -> str:
    """
    Build a detailed mismatch message explaining the gap.

    Examples:
        "Total mismatch: extracted total = 100.00, calculated total = 67.00.
         Gap = 33.00. Extracted total is higher by 33.00 — possible tax / service charge."

        "Total mismatch: extracted total = 50.00, calculated total = 0.00.
         Gap = 50.00. No items were parsed — total may be correct but items missing."
    """
    gap = round(abs(receipt.total - receipt.calculated_total), 2)
    lines = [
        f"Total mismatch: extracted total = {receipt.total}, "
        f"calculated total = {receipt.calculated_total}.",
        f"Gap = {gap}.",
    ]

    if receipt.calculated_total == 0 and receipt.total > 0:
        lines.append("No items were parsed — total may be correct but items are missing.")
    elif receipt.total > receipt.calculated_total:
        lines.append(
            f"Extracted total is higher by {gap} — "
            "possible tax, service charge, or rounding."
        )
    else:
        lines.append(
            f"Extracted total is lower by {gap} — "
            "possible discount, coupon, or missing item."
        )

    return " ".join(lines)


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
                warnings.append(
                    f"Item #{idx} ('{item.name}') has non-positive line total "
                    f"{item.line_total}."
                )

    if receipt.total <= 0:
        warnings.append(f"Total is non-positive ({receipt.total}).")

    if receipt.total_mismatch:
        warnings.append(_mismatch_detail(receipt))

    return warnings


def flag_mismatch(receipt: Receipt) -> Tuple[bool, float, float, float, str]:
    """
    Convenience wrapper to check if the extracted total differs from
    the sum of items.

    Returns:
        (mismatch_flag, extracted_total, calculated_total, gap, detail_text)
    """
    gap = round(abs(receipt.total - receipt.calculated_total), 2)
    detail = _mismatch_detail(receipt) if receipt.total_mismatch else ""
    return receipt.total_mismatch, receipt.total, receipt.calculated_total, gap, detail
