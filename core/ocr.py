"""
OCR module — extracts raw text from a bill/receipt image using Tesseract.
"""

import pytesseract
from PIL import Image


def extract_text(image_path: str) -> str:
    """
    Load an image and run Tesseract OCR to extract text.

    Args:
        image_path: Path to the bill/receipt image file.

    Returns:
        Raw OCR text output.
    """
    try:
        img = Image.open(image_path)
    except Exception as e:
        raise ValueError(f"Could not open image '{image_path}': {e}")

    # Convert to grayscale for better OCR accuracy
    img = img.convert("L")

    custom_config = (
        "--oem 3 "  # LSTM neural net only
        "--psm 4 "  # Assume a single column of text of variable sizes
        "-c tessedit_char_whitelist='ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789.,:/ -'"
    )

    text = pytesseract.image_to_string(img, config=custom_config)
    return text.strip()
