from __future__ import annotations

import logging
from typing import Any

from PIL import Image, ImageGrab

from config import (
    OCR_DET_MODEL,
    OCR_DEVICE,
    OCR_ENGINE,
    OCR_REC_MODEL,
)

logger = logging.getLogger(__name__)

_ocr: Any | None = None
_ocr_failed = False
_warned = False


def _warn_once(message: str) -> None:
    global _warned
    if not _warned:
        logger.warning(message)
        _warned = True


def _get_ocr() -> Any | None:
    global _ocr, _ocr_failed
    if _ocr is not None:
        return _ocr
    if _ocr_failed:
        return None
    try:
        from paddleocr import PaddleOCR
    except ImportError:
        _ocr_failed = True
        _warn_once(
            "PaddleOCR unavailable; install with: pip install paddleocr onnxruntime"
        )
        return None
    try:
        _ocr = PaddleOCR(
            text_detection_model_name=OCR_DET_MODEL,
            text_recognition_model_name=OCR_REC_MODEL,
            engine=OCR_ENGINE,
            device=OCR_DEVICE,
            use_doc_orientation_classify=False,
            use_doc_unwarping=False,
            use_textline_orientation=False,
        )
    except Exception as e:
        _ocr_failed = True
        _warn_once(f"PaddleOCR init failed ({type(e).__name__}: {e})")
        return None
    return _ocr


def _extract_rec_texts(result: Any) -> list[str]:
    texts: list[str] = []
    if result is None:
        return texts
    items = result if isinstance(result, list) else [result]
    for item in items:
        if item is None:
            continue
        if isinstance(item, dict):
            rec = item.get("rec_texts") or []
        else:
            rec = getattr(item, "rec_texts", None) or []
            if not rec and hasattr(item, "get"):
                rec = item.get("rec_texts") or []
        for t in rec:
            s = str(t).strip()
            if s:
                texts.append(s)
    return texts


def ocr_image_text(image: Image.Image) -> str:
    """Run OCR on a PIL image; return joined recognition text."""
    engine = _get_ocr()
    if engine is None:
        return ""
    try:
        import numpy as np

        arr = np.array(image.convert("RGB"))
        result = engine.predict(arr)
        return " ".join(_extract_rec_texts(result))
    except Exception as e:
        _warn_once(f"PaddleOCR predict failed ({type(e).__name__}: {e})")
        return ""


def ocr_region_text(region: tuple[int, int, int, int]) -> str:
    """Screenshot an absolute (x, y, w, h) screen region and OCR it."""
    left, top, width, height = region
    shot = ImageGrab.grab(bbox=(left, top, left + width, top + height))
    return ocr_image_text(shot)
