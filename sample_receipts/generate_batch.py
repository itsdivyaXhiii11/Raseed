"""
Generate 12 sample receipt images for Phase 1 testing.

Covers:
  - Formats: JPG, PNG, WebP
  - Normal receipts (total matches)
  - Mismatch receipts (total ≠ sum of items)
  - Various layouts: single item, multi-item, no items (edge case)
"""

import os
from PIL import Image, ImageDraw, ImageFont

OUTPUT_DIR = os.path.dirname(os.path.abspath(__file__))

# ── Font setup ───────────────────────────────────────────────────────────
FONT_PATHS = [
    "/System/Library/Fonts/Menlo.ttc",
    "/System/Library/Fonts/Courier.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    "C:\\Windows\\Fonts\\consola.ttf",
]
FONT = None
for fp in FONT_PATHS:
    if os.path.exists(fp):
        try:
            FONT = ImageFont.truetype(fp, 20)
            break
        except Exception:
            continue
if FONT is None:
    FONT = ImageFont.load_default()


def make_receipt(filename: str, lines: list, fmt: str = "PNG"):
    """Render lines of text as a receipt image and save it."""
    line_h = 30
    pad = 20
    w = 520
    h = len(lines) * line_h + 3 * pad

    img = Image.new("RGB", (w, h), "white")
    draw = ImageDraw.Draw(img)

    y = pad
    for line in lines:
        draw.text((pad, y), line, fill="black", font=FONT)
        y += line_h

    path = os.path.join(OUTPUT_DIR, filename)
    img.save(path, format=fmt)
    print(f"  ✓ {filename}  ({w}x{h}, {fmt})")
    return path


# ── Receipt definitions ──────────────────────────────────────────────────
# Each entry: (filename, format, lines)
# Normal receipts have total == sum(items); mismatch ones don't.

receipts = [
    # ── 1-4: PNG normal ─────────────────────────────────────────────────
    (
        "01_big_bazaar.png", "PNG",
        [
            "Big Bazaar",
            "Date: 01/12/2024",
            "1 x Milk Rs.56.00",
            "1 x Bread Rs.35.00",
            "2 x Eggs Rs.12.00",
            "Total: Rs.103.00",
        ],
    ),
    (
        "02_dmart.png", "PNG",
        [
            "DMart",
            "Date: 05/12/2024",
            "1 x Rice 5kg Rs.225.00",
            "2 x Toothpaste Rs.140.00",
            "1 x Soap Rs.45.00",
            "Total: Rs.410.00",
        ],
    ),
    (
        "03_amazon_fresh.png", "PNG",
        [
            "Amazon Fresh",
            "Date: 10/12/2024",
            "1 x Banana (dozen) Rs.60.00",
            "1 x Almonds 250g Rs.320.00",
            "Total: Rs.380.00",
        ],
    ),
    (
        "04_local_kirana.png", "PNG",
        [
            "Sharma Kirana Store",
            "Date: 12/12/2024",
            "1 x Sugar Rs.42.00",
            "1 x Tea Rs.195.00",
            "1 x Biscuits Rs.30.00",
            "1 x Cooking Oil Rs.175.00",
            "Total: Rs.442.00",
        ],
    ),
    # ── 5-6: PNG mismatch ────────────────────────────────────────────────
    (
        "05_mismatch_freshmart.png", "PNG",
        [
            "FreshMart",
            "Date: 15/11/2024",
            "1 x Apple Rs.30.00",
            "1 x Banana Rs.12.00",
            "1 x Orange Rs.25.00",
            "Total: Rs.100.00",  # should be 67
        ],
    ),
    (
        "06_mismatch_medplus.png", "PNG",
        [
            "MedPlus Pharmacy",
            "Date: 18/11/2024",
            "2 x Dolo 650 Rs.45.00",
            "1 x Band-aid Rs.20.00",
            "Total: Rs.150.00",  # should be 110
        ],
    ),
    # ── 7-8: JPG normal & mismatch ──────────────────────────────────────
    (
        "07_swiggy.jpg", "JPEG",
        [
            "Swiggy Instamart",
            "Date: 20/12/2024",
            "1 x Pasta Rs.85.00",
            "1 x Sauce Rs.120.00",
            "2 x Coke Rs.80.00",
            "Total: Rs.285.00",
        ],
    ),
    (
        "08_mismatch_zomato.jpg", "JPEG",
        [
            "Zomato",
            "Date: 22/12/2024",
            "1 x Butter Chicken Rs.320.00",
            "2 x Naan Rs.60.00",
            "1 x Salad Rs.120.00",
            "Total: Rs.620.00",  # should be 560
        ],
    ),
    # ── 9-10: WebP normal & mismatch ────────────────────────────────────
    (
        "09_reliance_smart.webp", "WEBP",
        [
            "Reliance Smart",
            "Date: 24/12/2024",
            "1 x Detergent Rs.98.00",
            "1 x Shampoo Rs.180.00",
            "3 x Soap Rs.135.00",
            "Total: Rs.413.00",
        ],
    ),
    (
        "10_mismatch_electronics.webp", "WEBP",
        [
            "Croma Electronics",
            "Date: 26/12/2024",
            "1 x HDMI Cable Rs.499.00",
            "1 x Mouse Rs.699.00",
            "Total: Rs.1300.00",  # should be 1198
        ],
    ),
    # ── 11: Single item (PNG) ───────────────────────────────────────────
    (
        "11_tea_stall.png", "PNG",
        [
            "Corner Tea Stall",
            "Date: 20/10/2024",
            "1 x Tea Rs.10.00",
            "Total: Rs.10.00",
        ],
    ),
    # ── 12: Edge case — no items parsed, just total (JPG) ───────────────
    (
        "12_no_items.jpg", "JPEG",
        [
            "Parking Receipt",
            "Date: 28/12/2024",
            "Total: Rs.50.00",
        ],
    ),
]


def main():
    print("Generating 12 sample receipt images…\n")
    for filename, fmt, lines in receipts:
        make_receipt(filename, lines, fmt=fmt)

    print("\n── Summary ──────────────────────────────────")
    print(f"  Total: {len(receipts)} receipts")
    print(f"  Normal: {sum(1 for f,_,_ in receipts if 'mismatch' not in f and 'no_items' not in f)}")
    print(f"  Mismatch: {sum(1 for f,_,_ in receipts if 'mismatch' in f)}")
    print(f"  Edge cases: {sum(1 for f,_,_ in receipts if 'no_items' in f)}")
    print(f"\n  Formats: PNG ({sum(1 for f,_,_ in receipts if f.endswith('.png'))}), "
          f"JPG ({sum(1 for f,_,_ in receipts if f.endswith('.jpg'))}), "
          f"WebP ({sum(1 for f,_,_ in receipts if f.endswith('.webp'))})")
    print("\nDone. Run tests with:\n")
    print("  python raseed.py sample_receipts/01_big_bazaar.png --verbose")
    print("  python raseed.py sample_receipts/05_mismatch_freshmart.png --verbose")
    print("  python raseed.py sample_receipts/07_swiggy.jpg --verbose")
    print("  python raseed.py sample_receipts/09_reliance_smart.webp --verbose")


if __name__ == "__main__":
    main()
