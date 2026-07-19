from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
from PIL import Image


def _pil_to_bgr(img: Image.Image) -> np.ndarray:
    rgb = np.array(img.convert("RGB"))
    return cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)


def locate_template_in_image(
    haystack: Image.Image,
    template_path: Path,
    *,
    min_scale: float,
    max_scale: float,
    step: float,
    confidence: float,
) -> tuple[int, int] | None:
    if not template_path.exists():
        return None
    screen = _pil_to_bgr(haystack)
    template = cv2.imread(str(template_path), cv2.IMREAD_COLOR)
    if template is None or screen.size == 0:
        return None

    best_val = -1.0
    best_center: tuple[int, int] | None = None
    scale = min_scale
    while scale <= max_scale + 1e-9:
        tw = max(1, int(template.shape[1] * scale))
        th = max(1, int(template.shape[0] * scale))
        if tw >= screen.shape[1] or th >= screen.shape[0]:
            scale += step
            continue
        resized = cv2.resize(template, (tw, th), interpolation=cv2.INTER_AREA)
        result = cv2.matchTemplate(screen, resized, cv2.TM_CCOEFF_NORMED)
        _, max_val, _, max_loc = cv2.minMaxLoc(result)
        if max_val > best_val:
            best_val = float(max_val)
            best_center = (max_loc[0] + tw // 2, max_loc[1] + th // 2)
        scale += step

    if best_center is None or best_val < confidence:
        return None
    return best_center


def locate_template_multiscale(
    template_path: Path,
    region: tuple[int, int, int, int],
    *,
    min_scale: float,
    max_scale: float,
    step: float,
    confidence: float,
) -> tuple[int, int] | None:
    """Grab screen region and return absolute screen coordinates of template center."""
    left, top, width, height = region
    from PIL import ImageGrab

    shot = ImageGrab.grab(bbox=(left, top, left + width, top + height))
    local = locate_template_in_image(
        shot,
        template_path,
        min_scale=min_scale,
        max_scale=max_scale,
        step=step,
        confidence=confidence,
    )
    if local is None:
        return None
    return (left + local[0], top + local[1])
