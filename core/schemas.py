"""
Pydantic schemas for receipt data — provides validated JSON output
with type constraints, non-negative prices, and YYYY-MM-DD dates.

Every receipt saved to disk passes this schema.
"""

import json
import os
import re
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field, field_validator, model_validator


# ── Date validation ──────────────────────────────────────────────────────

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _validate_date(v: str) -> str:
    if not v:
        return v
    if not _DATE_RE.match(v):
        raise ValueError(f"Date must be YYYY-MM-DD, got '{v}'")
    try:
        datetime.strptime(v, "%Y-%m-%d")
    except ValueError:
        raise ValueError(f"Invalid date: '{v}'")
    return v


# ── Schema ───────────────────────────────────────────────────────────────


class ReceiptItemSchema(BaseModel):
    """A single line item from a receipt."""

    name: str = Field(..., min_length=1, description="Product or service name")
    quantity: int = Field(..., ge=1, description="Number of units purchased")
    line_total: float = Field(..., ge=0.0, description="Total price for this line")
    unit_price: float = Field(0.0, ge=0.0, description="Derived unit price (line_total / quantity)")

    @field_validator("name")
    @classmethod
    def name_not_blank(cls, v: str) -> str:
        stripped = v.strip()
        if not stripped:
            raise ValueError("Item name cannot be blank")
        return stripped

    @model_validator(mode="after")
    def _derive_unit_price(self) -> "ReceiptItemSchema":
        if self.quantity > 0 and self.line_total >= 0 and self.unit_price == 0.0:
            object.__setattr__(self, "unit_price", round(self.line_total / self.quantity, 2))
        return self


class ReceiptSchema(BaseModel):
    """Validated receipt data — the single source of truth for output."""

    shop_name: str = Field(..., description="Store or business name")
    date: str = Field(..., description="Transaction date in YYYY-MM-DD")
    items: List[ReceiptItemSchema] = Field(
        default_factory=list, description="Line items on the receipt"
    )
    total: float = Field(..., ge=0.0, description="Grand total printed on the receipt")
    calculated_total: float = Field(
        0.0, ge=0.0, description="Sum of all line_total values"
    )
    mismatch_gap: float = Field(
        0.0, description="Absolute difference between total and calculated_total"
    )
    total_mismatch: bool = Field(
        False, description="True if total differs from calculated_total by > 0.01"
    )
    mismatch_note: str = Field(
        "", description="Human-readable analysis of the mismatch, e.g. 'gap equals 5.00, possible tax'"
    )

    @field_validator("date")
    @classmethod
    def valid_date(cls, v: str) -> str:
        return _validate_date(v)

    @field_validator("shop_name")
    @classmethod
    def shop_not_blank(cls, v: str) -> str:
        stripped = v.strip()
        if not stripped:
            raise ValueError("Shop name cannot be blank")
        return stripped

    @model_validator(mode="after")
    def _compute_derived(self) -> "ReceiptSchema":
        calc = round(sum(item.line_total for item in self.items), 2)
        gap = round(abs(self.total - calc), 2)
        mismatch = gap > 0.01

        object.__setattr__(self, "calculated_total", calc)
        object.__setattr__(self, "mismatch_gap", gap)
        object.__setattr__(self, "total_mismatch", mismatch)

        # Build a human-readable note about the gap
        if mismatch:
            if calc == 0 and self.total > 0:
                note = f"no items parsed but total is {self.total}"
            elif self.total > calc:
                note = (
                    f"gap equals {gap}, possible tax / service charge / rounding"
                )
            else:
                note = (
                    f"gap equals {gap}, possible discount / missing item"
                )
            object.__setattr__(self, "mismatch_note", note)
        else:
            object.__setattr__(self, "mismatch_note", "")

        return self

    def to_json(self, indent: int = 2) -> str:
        return self.model_dump_json(indent=indent)


# ── Builder: from parser Receipt → ReceiptSchema ─────────────────────────

def receipt_to_schema(receipt: "Receipt") -> ReceiptSchema:
    """
    Convert a parser.Receipt (or vision_llm output) into a validated
    ReceiptSchema.

    Raises pydantic.ValidationError if the data is invalid.
    """
    items = [
        ReceiptItemSchema(
            name=item.name,
            quantity=item.quantity,
            line_total=item.line_total,
        )
        for item in receipt.items
    ]
    return ReceiptSchema(
        shop_name=receipt.shop_name,
        date=receipt.date,
        items=items,
        total=receipt.total,
    )


# ── JSON file output — one file per receipt ──────────────────────────────

def save_receipt_json(
    schema: ReceiptSchema,
    output_dir: str = "receipts_json",
    filename: Optional[str] = None,
) -> str:
    """
    Save a validated ReceiptSchema as a JSON file.

    Args:
        schema: The validated receipt data.
        output_dir: Directory to save into (created if missing).
        filename: Override filename (default: {shop_name}_{date}.json).

    Returns:
        The path to the saved file.
    """
    os.makedirs(output_dir, exist_ok=True)

    if filename is None:
        safe_shop = re.sub(r"[^a-zA-Z0-9_-]", "_", schema.shop_name.lower()).strip("_")
        filename = f"{safe_shop}_{schema.date}.json"

    path = os.path.join(output_dir, filename)
    with open(path, "w", encoding="utf-8") as f:
        f.write(schema.to_json())
    return path
