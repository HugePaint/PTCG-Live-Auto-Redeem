from __future__ import annotations

import re

_PUNCT_RE = re.compile(r"[^\w\s]", re.UNICODE)


def normalize_ocr(text: str) -> str:
    return " ".join(text.lower().split())


def _alnum_key(text: str) -> str:
    return "".join(c for c in text.lower() if c.isalnum())


def is_scanned_only(text: str) -> bool:
    """True when status/error OCR is exactly SCANNED (ignoring case/punctuation)."""
    cleaned = _PUNCT_RE.sub("", normalize_ocr(text))
    cleaned = " ".join(cleaned.split())
    return cleaned == "scanned"


def is_input_cleared(
    text: str,
    code: str,
    hints: tuple[str, ...] = ("enter your code",),
) -> bool:
    """True when input shows placeholder or no longer contains the submitted code."""
    norm = normalize_ocr(text)
    for hint in hints:
        if hint.lower() in norm:
            return True
    code_key = _alnum_key(code)
    if not code_key:
        return False
    return code_key not in _alnum_key(norm)


def rewards_changed(before: str, after: str) -> bool:
    """True when rewards OCR text changed and the new text is non-empty."""
    after_n = normalize_ocr(after)
    if not after_n:
        return False
    return after_n != normalize_ocr(before)


def classify_status_text(
    text: str,
    failed_hints: tuple[str, ...],
    duplicate_hints: tuple[str, ...],
    wait_hints: tuple[str, ...] = (),
) -> str | None:
    """Return FAILED / DUPLICATE / WAIT or None if unrecognized/empty."""
    normalized = normalize_ocr(text)
    if not normalized:
        return None
    for hint in sorted(duplicate_hints, key=len, reverse=True):
        if hint.lower() in normalized:
            return "DUPLICATE"
    for hint in sorted(failed_hints, key=len, reverse=True):
        if hint.lower() in normalized:
            return "FAILED"
    for hint in sorted(wait_hints, key=len, reverse=True):
        if hint.lower() in normalized:
            return "WAIT"
    return None
