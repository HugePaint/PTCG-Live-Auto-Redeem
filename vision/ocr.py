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


def find_text_center(
    region: tuple[int, int, int, int],
    needle: str,
    tesseract_cmd: str | None = None,
) -> tuple[int, int] | None:
    """Return absolute center of first OCR word/phrase box containing needle."""
    try:
        import pytesseract
        from pytesseract import Output
    except ImportError:
        return None

    if tesseract_cmd:
        pytesseract.pytesseract.tesseract_cmd = tesseract_cmd

    left, top, width, height = region
    shot = ImageGrab.grab(bbox=(left, top, left + width, top + height))
    try:
        data = pytesseract.image_to_data(shot, output_type=Output.DICT)
    except Exception:
        return None

    needle_l = needle.lower()
    n = len(data.get("text", []))
    for i in range(n):
        word = (data["text"][i] or "").strip()
        if not word:
            continue
        if needle_l in word.lower() or word.lower() in needle_l:
            w, h = int(data["width"][i]), int(data["height"][i])
            x, y = int(data["left"][i]), int(data["top"][i])
            return (left + x + w // 2, top + y + h // 2)

    tokens = needle_l.split()
    if len(tokens) >= 2:
        words = [((data["text"][i] or "").strip(), i) for i in range(n)]
        for i in range(len(words)):
            chunk = [w for w, _ in words[i : i + len(tokens)] if w]
            if len(chunk) < len(tokens):
                continue
            window = " ".join(w.lower() for w in chunk)
            if window.replace("  ", " ") == " ".join(tokens):
                idxs = [words[j][1] for j in range(i, i + len(tokens))]
                xs = [int(data["left"][j]) for j in idxs]
                ys = [int(data["top"][j]) for j in idxs]
                rights = [int(data["left"][j]) + int(data["width"][j]) for j in idxs]
                bottoms = [int(data["top"][j]) + int(data["height"][j]) for j in idxs]
                cx = (min(xs) + max(rights)) // 2
                cy = (min(ys) + max(bottoms)) // 2
                return (left + cx, top + cy)
    return None
