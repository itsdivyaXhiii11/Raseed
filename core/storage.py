"""
Storage module — appends receipt data to a CSV expense log and outputs JSON.
"""

import csv
import json
import os
from typing import List
from .parser import Receipt


CSV_HEADERS = [
    "shop_name",
    "date",
    "item_name",
    "quantity",
    "line_total",
    "unit_price",
    "receipt_total",
    "calculated_total",
    "mismatch",
]


def append_to_csv(receipt: Receipt, csv_path: str = "expenses.csv") -> None:
    """
    Append each line item from a receipt to the CSV expense log.
    Creates the file with headers if it doesn't exist.

    Args:
        receipt: Parsed Receipt object.
        csv_path: Path to the CSV file.
    """
    file_exists = os.path.isfile(csv_path)

    with open(csv_path, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if not file_exists:
            writer.writerow(CSV_HEADERS)

        for item in receipt.items:
            writer.writerow(
                [
                    receipt.shop_name,
                    receipt.date,
                    item.name,
                    item.quantity,
                    item.line_total,
                    item.unit_price,
                    receipt.total,
                    receipt.calculated_total,
                    receipt.total_mismatch,
                ]
            )


def receipt_to_json(receipt: Receipt, indent: int = 2) -> str:
    """
    Serialise a Receipt to a pretty-printed JSON string.

    Args:
        receipt: Parsed Receipt object.
        indent: JSON indentation level.

    Returns:
        JSON string.
    """
    return json.dumps(receipt.to_dict(), indent=indent, ensure_ascii=False)
