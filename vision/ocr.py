from __future__ import annotations

from PIL import ImageGrab


def ocr_region_text(region: tuple[int, int, int, int], tesseract_cmd: str | None = None) -> str:
    try:
        import pytesseract
    except ImportError:
        return ""

    if tesseract_cmd:
        pytesseract.pytesseract.tesseract_cmd = tesseract_cmd

    left, top, width, height = region
    shot = ImageGrab.grab(bbox=(left, top, left + width, top + height))
    try:
        return pytesseract.image_to_string(shot) or ""
    except Exception:
        return ""
