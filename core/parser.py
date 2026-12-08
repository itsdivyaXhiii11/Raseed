"""
Parser module — converts raw OCR text into structured receipt data.
"""

import re
from typing import List, Optional, Tuple


class ReceiptItem:
    """A single line item on a receipt.

    On a standard receipt the *line_total* (quantity × unit price) is what
    appears on the bill.  The *unit_price* is derived for reference.
    """

    def __init__(self, name: str, quantity: int, line_total: float):
        self.name = name.strip()
        self.quantity = quantity
        self.line_total = line_total

    @property
    def unit_price(self) -> float:
        """Derived unit price (line_total / quantity)."""
        if self.quantity == 0:
            return 0.0
        return round(self.line_total / self.quantity, 2)

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "quantity": self.quantity,
            "line_total": self.line_total,
            "unit_price": self.unit_price,
        }


class Receipt:
    """Structured receipt data."""

    def __init__(
        self,
        shop_name: str = "",
        date: str = "",
        items: Optional[List[ReceiptItem]] = None,
        total: float = 0.0,
    ):
        self.shop_name = shop_name
        self.date = date
        self.items = items or []
        self.total = total

    @property
    def calculated_total(self) -> float:
        return round(sum(item.line_total for item in self.items), 2)

    @property
    def total_mismatch(self) -> bool:
        return abs(self.total - self.calculated_total) > 0.01

    def to_dict(self) -> dict:
        return {
            "shop_name": self.shop_name,
            "date": self.date,
            "items": [item.to_dict() for item in self.items],
            "total": self.total,
            "calculated_total": self.calculated_total,
            "total_mismatch": self.total_mismatch,
        }


# ————————————————————————————————————————————————————————————————————————————
# Heuristic patterns for Indian / common receipt formats
# ————————————————————————————————————————————————————————————————————————————

_SHOP_PATTERNS = [
    re.compile(r"^\s*(.+?)(?:store|mart|shop|bazaar|supermarket|general|retail)", re.IGNORECASE),
    re.compile(r"^\s*(.+)", re.IGNORECASE),  # fallback: first line
]

_DATE_PATTERNS = [
    re.compile(r"(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})"),
    re.compile(r"(\d{4}[/-]\d{1,2}[/-]\d{1,2})"),
]

_ITEM_LINE = re.compile(
    r"^\s*(?:(\d+)\s*(?:x\s*)?)?([A-Za-z0-9\s./-]+?)\s+(?:Rs\.?|INR|₹)?\s*(\d+\.?\d*)\s*$"
)

_TOTAL_PATTERNS = [
    re.compile(r"(?:total|amount|grand\s*total|net|payable)\s*:?\s*(?:Rs\.?|INR|₹)?\s*(\d+\.?\d*)", re.IGNORECASE),
    re.compile(r"(?:Rs\.?|INR|₹)\s*(\d+\.?\d*)\s*$", re.IGNORECASE),
]


def _extract_shop_name(text: str) -> str:
    """Try to extract the shop name from the first few lines."""
    lines = [l.strip() for l in text.split("\n") if l.strip()]
    if not lines:
        return ""
    # Usually the shop name is the first non-empty line
    return lines[0]


def _extract_date(text: str) -> str:
    """Extract a date string from the OCR text."""
    for pattern in _DATE_PATTERNS:
        match = pattern.search(text)
        if match:
            raw = match.group(1)
            parts = raw.replace("-", "/").replace(".", "/").split("/")
            if len(parts) == 3:
                a, b, c = parts
                if len(a) == 4:  # YYYY-MM-DD
                    return f"{a}-{b.zfill(2)}-{c.zfill(2)}"
                elif len(c) == 4:  # DD-MM-YYYY or MM-DD-YYYY
                    # Heuristic: if first part > 12, it's DD
                    if int(a) > 12:
                        return f"{c}-{b.zfill(2)}-{a.zfill(2)}"
                    # Otherwise assume DD/MM/YYYY (common in India)
                    return f"{c}-{b.zfill(2)}-{a.zfill(2)}"
                else:  # 2-digit year
                    y = "20" + c
                    if int(a) > 12:
                        return f"{y}-{b.zfill(2)}-{a.zfill(2)}"
                    return f"{y}-{b.zfill(2)}-{a.zfill(2)}"
    return ""


def _extract_items(text: str) -> List[ReceiptItem]:
    """Parse line-item rows from OCR text.

    The price on a receipt line is the *line total* (what you pay for that
    row), not the unit price.  If a quantity is given (e.g. "2 x Soap 135.00")
    the line total is 135.00; the unit price is derived later.
    """
    items: List[ReceiptItem] = []
    for line in text.split("\n"):
        line = line.strip()
        match = _ITEM_LINE.match(line)
        if match:
            qty_str = match.group(1)
            qty = int(qty_str) if qty_str else 1
            name = match.group(2).strip()
            line_total = float(match.group(3))
            items.append(ReceiptItem(name, qty, line_total))
    return items


def _extract_total(text: str) -> float:
    """Extract the total amount from the OCR text."""
    for pattern in _TOTAL_PATTERNS:
        match = pattern.search(text)
        if match:
            return float(match.group(1))
    return 0.0


def parse_receipt(raw_text: str) -> Receipt:
    """
    Parse raw OCR text into a structured Receipt object.

    Args:
        raw_text: The text output from OCR.

    Returns:
        A Receipt instance with extracted fields.
    """
    shop = _extract_shop_name(raw_text)
    date = _extract_date(raw_text)
    items = _extract_items(raw_text)
    total = _extract_total(raw_text)

    return Receipt(shop_name=shop, date=date, items=items, total=total)
