"""
Input handler — validates, loads, and encodes bill/receipt images.

Supports:
  - JPG / JPEG, PNG, WebP
  - CLI file path
  - Interactive drag-and-drop / file-picker (fallback)
"""

import base64
import io
import os
import sys
from pathlib import Path
from typing import Optional, Tuple

from PIL import Image

# ── Allowed extensions ───────────────────────────────────────────────────
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_EXTENSIONS_DISPLAY = ", ".join(sorted(ALLOWED_EXTENSIONS))


# ── Public API ───────────────────────────────────────────────────────────


class ImageInput:
    """Wraps a loaded image and its metadata."""

    def __init__(self, path: Path, pil_image: Image.Image):
        self.path = path
        self.pil_image = pil_image
        self._b64: Optional[str] = None

    @property
    def filename(self) -> str:
        return self.path.name

    @property
    def extension(self) -> str:
        return self.path.suffix.lower()

    @property
    def size_bytes(self) -> int:
        return self.path.stat().st_size

    @property
    def dimensions(self) -> Tuple[int, int]:
        return self.pil_image.size

    def encode_base64(self) -> str:
        """Return a base64-encoded PNG of the image."""
        if self._b64 is None:
            buf = io.BytesIO()
            self.pil_image.save(buf, format="PNG")
            self._b64 = base64.b64encode(buf.getvalue()).decode("utf-8")
        return self._b64

    def __repr__(self) -> str:
        return (
            f"ImageInput({self.filename}, {self.dimensions[0]}x{self.dimensions[1]}, "
            f"{self.size_bytes} bytes)"
        )


def validate_path(path: str) -> Path:
    """
    Check that *path* exists, is a file, and has an allowed extension.

    Returns a resolved Path on success, raises ValueError on failure.
    """
    p = Path(path).expanduser().resolve()

    if not p.exists():
        raise ValueError(f"File not found: {path}")

    if not p.is_file():
        raise ValueError(f"Not a file: {path}")

    if p.suffix.lower() not in ALLOWED_EXTENSIONS:
        raise ValueError(
            f"Unsupported file type '{p.suffix}'. "
            f"Allowed: {ALLOWED_EXTENSIONS_DISPLAY}"
        )

    return p


def load_image(path: str) -> ImageInput:
    """
    Validate the path, open the image with Pillow, and return an ImageInput.

    Raises ValueError if the file is missing, has a bad extension, or cannot
    be decoded as an image.
    """
    p = validate_path(path)

    try:
        img = Image.open(p)
        img.load()  # fully decode
    except Exception as exc:
        raise ValueError(f"Could not decode image '{path}': {exc}")

    # Convert to RGB so downstream code never deals with RGBA / palette
    if img.mode not in ("RGB", "L"):
        img = img.convert("RGB")

    return ImageInput(p, img)


# ── Interactive file picker (fallback when no CLI arg given) ─────────────


def _pick_file_interactive() -> Optional[str]:
    """
    If the 'tkinter' module is available, open a native file-chooser dialog
    filtered to image files.  Returns the chosen path or None on cancel.
    """
    try:
        import tkinter as tk
        from tkinter import filedialog
    except ImportError:
        return None

    root = tk.Tk()
    root.withdraw()  # hide the main window
    root.lift()      # bring dialog to front

    filetypes = [
        ("Receipt images", "*.jpg *.jpeg *.png *.webp"),
        ("All files", "*.*"),
    ]

    path = filedialog.askopenfilename(
        title="Select a receipt image",
        filetypes=filetypes,
    )
    root.destroy()
    return path if path else None


def resolve_input(cli_path: Optional[str] = None) -> ImageInput:
    """
    Entry point for Phase 1 input resolution.

    1. If *cli_path* is given, validate and load it.
    2. Otherwise, try the interactive file picker.
    3. If the picker is unavailable or cancelled, print usage and exit.

    Returns an ImageInput on success.
    """
    if cli_path:
        return load_image(cli_path)

    # No CLI arg → try interactive
    picked = _pick_file_interactive()
    if picked:
        return load_image(picked)

    print("No image provided.", file=sys.stderr)
    print(f"Usage: python raseed.py <image>   (supported: {ALLOWED_EXTENSIONS_DISPLAY})", file=sys.stderr)
    sys.exit(1)
