"""
Generate a sample receipt image for testing Raseed.
"""

from PIL import Image, ImageDraw, ImageFont
import os

OUTPUT_DIR = os.path.dirname(os.path.abspath(__file__))


def create_sample_receipt(filename: str, lines: list, mismatch: bool = False):
    """Create a simple receipt-style image with text."""

    # Try to find a monospace font
    font_paths = [
        "/System/Library/Fonts/Menlo.ttc",
        "/System/Library/Fonts/Courier.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        "C:\\Windows\\Fonts\\consola.ttf",
    ]
    font = None
    for fp in font_paths:
        if os.path.exists(fp):
            try:
                font = ImageFont.truetype(fp, 20)
                break
            except Exception:
                continue
    if font is None:
        font = ImageFont.load_default()

    # Calculate image size
    line_height = 30
    padding = 20
    width = 500
    height = len(lines) * line_height + 3 * padding

    img = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(img)

    y = padding
    for line in lines:
        draw.text((padding, y), line, fill="black", font=font)
        y += line_height

    path = os.path.join(OUTPUT_DIR, filename)
    img.save(path)
    print(f"Created {path}")
    return path


# — Sample 1: Normal receipt ——————————————————————————————
lines_normal = [
    "Big Bazaar",
    "Date: 01/12/2024",
    "1 x Milk Rs.56.00",
    "1 x Bread Rs.35.00",
    "2 x Eggs Rs.12.00",
    "Total: Rs.115.00",
]
create_sample_receipt("receipt_normal.png", lines_normal)

# — Sample 2: Mismatched total ———————————————————————————
lines_mismatch = [
    "FreshMart",
    "Date: 15/11/2024",
    "1 x Apple Rs.30.00",
    "1 x Banana Rs.12.00",
    "1 x Orange Rs.25.00",
    "Total: Rs.100.00",  # should be 67.00
]
create_sample_receipt("receipt_mismatch.png", lines_mismatch)

# — Sample 3: Single item ————————————————————————————————
lines_single = [
    "Corner Tea Stall",
    "Date: 20/10/2024",
    "1 x Tea Rs.10.00",
    "Total: Rs.10.00",
]
create_sample_receipt("receipt_single.png", lines_single)

print("\nDone. Run tests with: python raseed.py sample_receipts/receipt_normal.png --verbose")
