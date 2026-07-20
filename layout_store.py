from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path

from config import CLICK_POINTS as DEFAULT_CLICK_POINTS
from config import OCR_ROIS as DEFAULT_OCR_ROIS

LAYOUT_OVERRIDE_FILE = Path("layout_override.json")

_click_points: dict[str, tuple[float, float]] = deepcopy(DEFAULT_CLICK_POINTS)
_ocr_rois: dict[str, tuple[float, float, float, float]] = deepcopy(DEFAULT_OCR_ROIS)


def get_click_points() -> dict[str, tuple[float, float]]:
    return _click_points


def get_ocr_rois() -> dict[str, tuple[float, float, float, float]]:
    return _ocr_rois


def set_click_point(name: str, rx: float, ry: float) -> None:
    _click_points[name] = (float(rx), float(ry))


def set_ocr_roi(name: str, box: tuple[float, float, float, float]) -> None:
    l, t, r, b = (float(v) for v in box)
    l, r = sorted((max(0.0, min(l, 1.0)), max(0.0, min(r, 1.0))))
    t, b = sorted((max(0.0, min(t, 1.0)), max(0.0, min(b, 1.0))))
    if r - l < 0.005:
        r = min(1.0, l + 0.005)
    if b - t < 0.005:
        b = min(1.0, t + 0.005)
    _ocr_rois[name] = (l, t, r, b)


def reset_to_defaults() -> None:
    global _click_points, _ocr_rois
    _click_points = deepcopy(DEFAULT_CLICK_POINTS)
    _ocr_rois = deepcopy(DEFAULT_OCR_ROIS)


def load_override(path: Path | None = None) -> bool:
    path = path or LAYOUT_OVERRIDE_FILE
    if not path.exists():
        return False
    data = json.loads(path.read_text(encoding="utf-8"))
    clicks = data.get("click_points") or {}
    rois = data.get("ocr_rois") or {}
    for name, pair in clicks.items():
        if name in _click_points and isinstance(pair, (list, tuple)) and len(pair) == 2:
            set_click_point(name, pair[0], pair[1])
    for name, box in rois.items():
        if name in _ocr_rois and isinstance(box, (list, tuple)) and len(box) == 4:
            set_ocr_roi(name, (box[0], box[1], box[2], box[3]))
    return True


def save_override(path: Path | None = None) -> Path:
    path = path or LAYOUT_OVERRIDE_FILE
    payload = {
        "click_points": {k: list(v) for k, v in _click_points.items()},
        "ocr_rois": {k: list(v) for k, v in _ocr_rois.items()},
    }
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path


# Load persisted calibration on import.
load_override()
