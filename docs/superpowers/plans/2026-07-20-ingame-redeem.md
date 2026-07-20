# In-Game Redeem Mode Implementation Plan

> **已废弃：** 双模式后端计划已由端内定点点击取代。现行说明见 `docs/superpowers/specs/2026-07-21-ingame-click-redeem-design.md`、`docs/superpowers/specs/2026-07-21-collect-confirm-uncollected-design.md`，实现计划见 `docs/superpowers/plans/2026-07-21-collect-confirm-uncollected.md`。

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a switchable in-game (PTCG Live Unity) redeem backend alongside the existing web redeem flow, defaulting to in-game mode, with OCR + relative layout + multi-scale templates to reduce re-capture when resolution/DPI changes.

**Architecture:** Extract a `RedeemBackend` protocol; move current web automation into `WebRedeemBackend`; add `GameRedeemBackend`; share the Tkinter run loop in `main_window.py`. Game mode assumes the user is already on `SHOP → REDEEM`.

**Tech Stack:** Python 3, Tkinter, pyautogui, pygetwindow, pyperclip, Pillow, opencv-python, pytesseract (optional runtime; template fallback if missing).

**Spec:** `docs/superpowers/specs/2026-07-20-ingame-redeem-design.md`

## Global Constraints

- Default redeem mode is **game** (in-game), not web.
- Do **not** auto-navigate to `SHOP → REDEEM`.
- Scale/OCR adaptations apply to **game mode only**; web keeps current template + F5 behavior.
- No memory injection / protocol hacking / WinUI Automation as primary approach.
- Status strings must stay compatible with existing UI counters: `SUCCESS`, `FAILED`, `DUPLICATE`, `TIMEOUT`, `ERROR`, `STOPPED`, `RECAPTCHA`.
- Do not commit secrets; do not force-push; only commit when the task step says so and the user/session allows commits.
- Keep changes focused: no drive-by refactors unrelated to this feature.
- User-facing log/UI text may remain Chinese to match the existing app.

---

## File Structure

| Path | Responsibility |
|------|----------------|
| `backends/__init__.py` | Export backend registry / factory |
| `backends/base.py` | `RedeemBackend` protocol |
| `backends/web.py` | Web redeem implementation (migrated from `automation.process_code`) |
| `backends/game.py` | In-game redeem implementation |
| `vision/__init__.py` | Package marker |
| `vision/ocr.py` | Screenshot region OCR helper |
| `vision/multiscale.py` | OpenCV multi-scale template locate |
| `vision/layout.py` | Relative coordinate helpers |
| `vision/status_text.py` | Classify OCR/status strings → FAILED/DUPLICATE/unknown |
| `automation.py` | Shared window/region/click/paste utilities (keep; strip mode-specific process_code ownership) |
| `config.py` | Mode defaults, template dirs, game OCR/layout/status config |
| `main_window.py` | Mode selector + shared loop calling backend |
| `template_manager.py` | Resolve templates for active mode |
| `requirements.txt` | Add opencv-python, pytesseract; dedupe pyperclip |
| `templates/web/*` | Moved existing web PNGs |
| `templates/game/*` | New game template placeholders (may be empty until user captures) |
| `tests/test_status_text.py` | Status classification unit tests |
| `tests/test_layout.py` | Relative coordinate unit tests |
| `tests/test_backend_factory.py` | Default mode + keyword wiring |

---

### Task 1: Dependencies, template dirs, and config foundations

**Files:**
- Modify: `requirements.txt`
- Modify: `config.py`
- Create: `templates/web/` (move existing PNGs from `templates/`)
- Create: `templates/game/` (directory; optional README placeholder only if needed for git — prefer `.gitkeep`)
- Test: manual path checks after move

**Interfaces:**
- Produces: `RedeemMode = Literal["web", "game"]`, `DEFAULT_REDEEM_MODE = "game"`, `MODE_WINDOW_KEYWORDS`, `TEMPLATE_DIR_WEB`, `TEMPLATE_DIR_GAME`, `get_template_paths(mode: str) -> dict[str, Path]`, game timing/OCR/layout/status config constants

- [ ] **Step 1: Update requirements**

Replace `requirements.txt` content with:

```text
Pillow==12.1.1
pyautogui==0.9.54
pygetwindow==0.0.9
pyperclip==1.11.0
opencv-python>=4.8.0
pytesseract>=0.3.10
pytest>=8.0.0
```

(Remove the duplicate `pyperclip==1.9.0` line.)

- [ ] **Step 2: Create template directories and move web assets**

From repo root (PowerShell):

```powershell
New-Item -ItemType Directory -Force -Path templates\web, templates\game | Out-Null
if (Test-Path templates\input_box.png) { Move-Item templates\*.png templates\web\ -Force }
New-Item -ItemType File -Force -Path templates\game\.gitkeep | Out-Null
```

If PNGs already live only under `templates/` with names from current `TEMPLATE_PATHS`, all of them must end up under `templates/web/`.

- [ ] **Step 3: Extend `config.py`**

Keep existing helpers (`get_base_dir`, version, results paths, pyautogui FAILSAFE/PAUSE, web timing constants). Change template wiring to mode-aware. Add (adapt imports/names to match file style):

```python
from typing import Literal

RedeemMode = Literal["web", "game"]
DEFAULT_REDEEM_MODE: RedeemMode = "game"

MODE_WINDOW_KEYWORDS: dict[str, str] = {
    "web": "Redeem Pokémon TCG Live Codes",
    "game": "Pokémon TCG Live",
}

# Backward-compatible default used by UI before mode wiring lands fully:
WINDOW_TITLE_KEYWORD = MODE_WINDOW_KEYWORDS[DEFAULT_REDEEM_MODE]

TEMPLATE_DIR = BASE_DIR / "templates"
TEMPLATE_DIR_WEB = TEMPLATE_DIR / "web"
TEMPLATE_DIR_GAME = TEMPLATE_DIR / "game"

WEB_TEMPLATE_NAMES = {
    "input_box": "input_box.png",
    "submit_button": "submit_button.png",
    "redeem_button": "redeem_button.png",
    "success": "success.png",
    "recaptcha": "recaptcha.png",
    "code_success": "code_success.png",
    "code_fail": "code_fail.png",
    "duplicate": "duplicate.png",
}

GAME_TEMPLATE_NAMES = {
    "input_box": "input_box.png",
    "submit_button": "submit_button.png",
    "collect_all": "collect_all.png",
    "collect_all_disabled": "collect_all_disabled.png",
}

def get_template_paths(mode: RedeemMode) -> dict[str, Path]:
    if mode == "web":
        return {k: TEMPLATE_DIR_WEB / v for k, v in WEB_TEMPLATE_NAMES.items()}
    return {k: TEMPLATE_DIR_GAME / v for k, v in GAME_TEMPLATE_NAMES.items()}

# Keep MODULE-LEVEL aliases for web so existing imports do not break during migration:
TEMPLATE_PATHS = get_template_paths("web")
INPUT_BOX_IMG = TEMPLATE_PATHS["input_box"]
SUBMIT_BUTTON_IMG = TEMPLATE_PATHS["submit_button"]
REDEEM_BUTTON_IMG = TEMPLATE_PATHS["redeem_button"]
SUCCESS_IMG = TEMPLATE_PATHS["success"]
RECAPTCHA_IMG = TEMPLATE_PATHS["recaptcha"]
CODE_SUCCESS_IMG = TEMPLATE_PATHS["code_success"]
CODE_FAIL_IMG = TEMPLATE_PATHS["code_fail"]
DUPLICATE_IMG = TEMPLATE_PATHS["duplicate"]

# Game-mode vision / timing
GAME_OCR_ENABLED = True
GAME_TESSERACT_CMD: str | None = None  # e.g. r"C:\Program Files\Tesseract-OCR\tesseract.exe"
GAME_MULTISCALE_MIN = 0.75
GAME_MULTISCALE_MAX = 1.25
GAME_MULTISCALE_STEP = 0.05
GAME_AFTER_SUBMIT_WAIT = 2.0
GAME_AFTER_COLLECT_WAIT = 2.0
GAME_NON_SUCCESS_WAIT = 1.5
GAME_STATUS_TIMEOUT = 8.0
GAME_STATUS_POLL_INTERVAL = 0.5

# Relative positions as fractions of search-region width/height (x, y).
# Tuned later against real screenshots; these are safe starting guesses for REDEEM layout.
GAME_RELATIVE_POINTS = {
    "input_center": (0.28, 0.62),
    "submit_center": (0.28, 0.78),
    "collect_all_center": (0.82, 0.90),
}

GAME_FAILED_TEXT_HINTS = (
    "invalid",
    "not valid",
    "unable to redeem",
    "cannot redeem",
)
GAME_DUPLICATE_TEXT_HINTS = (
    "already redeemed",
    "previously redeemed",
    "already been redeemed",
    "already",
)
```

Ensure `WINDOW_TITLE_KEYWORD` used elsewhere still resolves (web migration tasks will switch callers to mode keywords).

- [ ] **Step 4: Sanity-check paths**

```powershell
python -c "from config import DEFAULT_REDEEM_MODE, get_template_paths, TEMPLATE_DIR_WEB; print(DEFAULT_REDEEM_MODE); print(list(get_template_paths('web').values())[0]); print(TEMPLATE_DIR_WEB.exists())"
```

Expected: `game`, a path under `templates\web\...`, and `True` (if web PNGs were moved).

- [ ] **Step 5: Commit**

```bash
git add requirements.txt config.py templates
git commit -m "chore: add mode-aware template paths and game config defaults"
```

---

### Task 2: Status text classifier and relative layout helpers

**Files:**
- Create: `vision/__init__.py`
- Create: `vision/status_text.py`
- Create: `vision/layout.py`
- Create: `tests/test_status_text.py`
- Create: `tests/test_layout.py`

**Interfaces:**
- Consumes: `GAME_FAILED_TEXT_HINTS`, `GAME_DUPLICATE_TEXT_HINTS` from config (or pass hints as args for testability)
- Produces:
  - `classify_status_text(text: str, failed_hints: tuple[str, ...], duplicate_hints: tuple[str, ...]) -> str | None` returning `"FAILED"`, `"DUPLICATE"`, or `None`
  - `point_from_relative(region: tuple[int,int,int,int], rel_x: float, rel_y: float) -> tuple[int, int]`

- [ ] **Step 1: Write failing tests**

`tests/test_status_text.py`:

```python
from vision.status_text import classify_status_text

FAILED = ("invalid", "not valid", "unable to redeem")
DUP = ("already redeemed", "previously redeemed", "already")


def test_classify_invalid():
    assert classify_status_text("Code is invalid", FAILED, DUP) == "FAILED"


def test_classify_duplicate():
    assert classify_status_text("This code was already redeemed", FAILED, DUP) == "DUPLICATE"


def test_classify_unknown():
    assert classify_status_text("Scan 2D Codes or enter codes", FAILED, DUP) is None


def test_classify_empty():
    assert classify_status_text("", FAILED, DUP) is None
```

`tests/test_layout.py`:

```python
from vision.layout import point_from_relative


def test_point_from_relative_center():
    region = (100, 200, 400, 300)  # left, top, width, height
    x, y = point_from_relative(region, 0.5, 0.5)
    assert (x, y) == (300, 350)


def test_point_from_relative_origin():
    region = (10, 20, 100, 80)
    assert point_from_relative(region, 0.0, 0.0) == (10, 20)
```

- [ ] **Step 2: Run tests — expect fail**

```bash
python -m pytest tests/test_status_text.py tests/test_layout.py -v
```

Expected: import / collection errors or FAIL (modules missing).

- [ ] **Step 3: Implement helpers**

`vision/__init__.py` can be empty.

`vision/status_text.py`:

```python
def classify_status_text(
    text: str,
    failed_hints: tuple[str, ...],
    duplicate_hints: tuple[str, ...],
) -> str | None:
    normalized = " ".join(text.lower().split())
    if not normalized:
        return None
    # Prefer more specific duplicate phrases before broad tokens like "already"
    for hint in sorted(duplicate_hints, key=len, reverse=True):
        if hint.lower() in normalized:
            return "DUPLICATE"
    for hint in sorted(failed_hints, key=len, reverse=True):
        if hint.lower() in normalized:
            return "FAILED"
    return None
```

`vision/layout.py`:

```python
def point_from_relative(region: tuple[int, int, int, int], rel_x: float, rel_y: float) -> tuple[int, int]:
    left, top, width, height = region
    return (int(left + width * rel_x), int(top + height * rel_y))
```

- [ ] **Step 4: Run tests — expect pass**

```bash
python -m pytest tests/test_status_text.py tests/test_layout.py -v
```

Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add vision tests
git commit -m "feat: add status text classifier and relative layout helpers"
```

---

### Task 3: OCR and multi-scale template vision

**Files:**
- Create: `vision/ocr.py`
- Create: `vision/multiscale.py`
- Create: `tests/test_multiscale.py` (synthetic image test)

**Interfaces:**
- Consumes: OpenCV, Pillow, optional pytesseract; config scale range
- Produces:
  - `ocr_region_text(region: tuple[int,int,int,int], tesseract_cmd: str | None = None) -> str`
  - `locate_template_multiscale(image_path: Path, region: tuple[int,int,int,int], *, min_scale: float, max_scale: float, step: float, confidence: float) -> tuple[int,int] | None` — screen absolute center `(x, y)` or `None`

- [ ] **Step 1: Write a synthetic multiscale test**

`tests/test_multiscale.py`:

```python
from pathlib import Path

import numpy as np
from PIL import Image

from vision.multiscale import locate_template_in_image


def test_locate_template_in_image_scaled(tmp_path: Path):
    # 100x100 white canvas with a 20x10 black rectangle at (30, 40)
    screen = Image.new("RGB", (100, 100), (255, 255, 255))
    for x in range(30, 50):
        for y in range(40, 50):
            screen.putpixel((x, y), (0, 0, 0))
    template = Image.new("RGB", (20, 10), (0, 0, 0))
    t_path = tmp_path / "t.png"
    template.save(t_path)

    # Function under test works on PIL/numpy crops (no real screen grab)
    center = locate_template_in_image(
        screen,
        t_path,
        min_scale=0.9,
        max_scale=1.1,
        step=0.05,
        confidence=0.8,
    )
    assert center is not None
    cx, cy = center
    assert 35 <= cx <= 45
    assert 40 <= cy <= 50
```

- [ ] **Step 2: Run test — expect fail**

```bash
python -m pytest tests/test_multiscale.py -v
```

- [ ] **Step 3: Implement `vision/multiscale.py`**

```python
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
```

- [ ] **Step 4: Implement `vision/ocr.py`**

```python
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
        # Tesseract not installed or failed — caller falls back to templates
        return ""


def find_text_center(
    region: tuple[int, int, int, int],
    needle: str,
    tesseract_cmd: str | None = None,
) -> tuple[int, int] | None:
    """Return absolute center of first OCR word box containing needle (case-insensitive)."""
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
    # Multi-word: join nearby? For v1 also try full-string search via image_to_string only for classify;
    # button labels are short — optional improvement: search contiguous tokens.
    return None
```

Improve `find_text_center` for multi-word labels like `SUBMIT CODE` by scanning concatenated lines: if full `image_to_string` contains the phrase, fall back to template/relative rather than inventing a fake click. For buttons, prefer matching consecutive tokens:

```python
# Inside find_text_center, after the single-word loop:
tokens = needle_l.split()
if len(tokens) >= 2:
    words = [( (data["text"][i] or "").strip(), i) for i in range(n)]
    for i in range(len(words)):
        window = " ".join(w.lower() for w, _ in words[i : i + len(tokens)] if w)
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
```

- [ ] **Step 5: Run multiscale test**

```bash
python -m pytest tests/test_multiscale.py -v
```

Expected: PASS (requires `opencv-python` installed: `pip install opencv-python pytest`)

- [ ] **Step 6: Commit**

```bash
git add vision tests/test_multiscale.py
git commit -m "feat: add OCR helpers and OpenCV multi-scale template matching"
```

---

### Task 4: RedeemBackend protocol + WebRedeemBackend migration

**Files:**
- Create: `backends/__init__.py`
- Create: `backends/base.py`
- Create: `backends/web.py`
- Modify: `automation.py` (keep shared helpers; remove or deprecate top-level `process_code` as the sole entry — re-export from web for compatibility if needed)
- Create: `tests/test_backend_factory.py` (partial — factory may land in Task 5; here test web backend import + protocol attrs)

**Interfaces:**
- Produces:
  - `class RedeemBackend(Protocol)` with `name`, `default_window_keyword`, `find_window`, `get_search_region`, `process_code`, `on_non_success`
  - `class WebRedeemBackend` implementing the protocol using existing logic

- [ ] **Step 1: Define protocol**

`backends/base.py`:

```python
from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class RedeemBackend(Protocol):
    name: str
    default_window_keyword: str

    def find_window(self, keyword: str) -> Any: ...

    def get_search_region(self, window: Any) -> tuple[int, int, int, int]: ...

    def process_code(self, code: str, region: tuple[int, int, int, int]) -> tuple[str, str]: ...

    def on_non_success(self, code: str, status: str, region: tuple[int, int, int, int]) -> None: ...
```

- [ ] **Step 2: Move web flow into `backends/web.py`**

Copy the body of current `process_code`, `detect_submit_status`, `detect_redeem_status`, and template imports from `automation.py` into `WebRedeemBackend` methods. Shared utilities (`get_browser_window`, `activate_window`, `get_search_region`, `click_image`, `paste_text`, `clear_input_box`, `random_delay`, locate helpers) stay in `automation.py` and are imported by the web backend.

Skeleton:

```python
from __future__ import annotations

import time

import pyautogui

from automation import (
    clear_input_box,
    click_image,
    get_browser_window,
    get_search_region,
    paste_text,
    # keep using detect_* either moved here or imported if still in automation
)
from config import (
    AFTER_CLICK_WAIT,
    AFTER_PASTE_WAIT,
    AFTER_REDEEM_WAIT,
    AFTER_SUBMIT_WAIT,
    ERROR_REFRESH_WAIT,
    MODE_WINDOW_KEYWORDS,
    REDEEM_BUTTON_IMG,
    SUBMIT_BUTTON_IMG,
)


class WebRedeemBackend:
    name = "web"
    default_window_keyword = MODE_WINDOW_KEYWORDS["web"]

    def find_window(self, keyword: str):
        return get_browser_window(keyword)

    def get_search_region(self, window):
        return get_search_region(window)

    def process_code(self, code: str, region: tuple[int, int, int, int]) -> tuple[str, str]:
        # migrate exact logic from automation.process_code
        ...

    def on_non_success(self, code: str, status: str, region: tuple[int, int, int, int]) -> None:
        pyautogui.press("f5")
        time.sleep(ERROR_REFRESH_WAIT)
```

Move `detect_submit_status` / `detect_redeem_status` into `backends/web.py` (or `automation.py` as private helpers imported only by web). Prefer moving into `backends/web.py` to keep game-free.

Keep `automation.process_code` as a thin wrapper calling `WebRedeemBackend().process_code(...)` temporarily so nothing breaks mid-migration:

```python
def process_code(code: str, index: int, total: int, region) -> tuple[str, str]:
    from backends.web import WebRedeemBackend
    return WebRedeemBackend().process_code(code, region)
```

(`index`/`total` were unused in the body — preserve signature for compatibility.)

- [ ] **Step 3: Smoke import**

```bash
python -c "from backends.web import WebRedeemBackend; b=WebRedeemBackend(); print(b.name, b.default_window_keyword)"
```

Expected: `web Redeem Pokémon TCG Live Codes`

- [ ] **Step 4: Commit**

```bash
git add backends automation.py
git commit -m "refactor: extract WebRedeemBackend behind RedeemBackend protocol"
```

---

### Task 5: GameRedeemBackend

**Files:**
- Create: `backends/game.py`
- Modify: `backends/__init__.py` — `get_backend(mode: str) -> RedeemBackend`
- Modify: `tests/test_backend_factory.py`

**Interfaces:**
- Consumes: vision helpers, `GAME_*` config, `automation` click/paste/activate
- Produces: `GameRedeemBackend`, `get_backend("web"|"game")`

- [ ] **Step 1: Write factory tests**

`tests/test_backend_factory.py`:

```python
from backends import get_backend
from config import DEFAULT_REDEEM_MODE, MODE_WINDOW_KEYWORDS


def test_default_mode_is_game():
    assert DEFAULT_REDEEM_MODE == "game"


def test_get_backend_game():
    b = get_backend("game")
    assert b.name == "game"
    assert b.default_window_keyword == MODE_WINDOW_KEYWORDS["game"]


def test_get_backend_web():
    b = get_backend("web")
    assert b.name == "web"
    assert b.default_window_keyword == MODE_WINDOW_KEYWORDS["web"]
```

- [ ] **Step 2: Run — expect fail** (factory missing)

```bash
python -m pytest tests/test_backend_factory.py -v
```

- [ ] **Step 3: Implement `GameRedeemBackend`**

Behavior must match the spec:

1. Resolve click targets in order: OCR text → multi-scale template → relative point.
2. Clear / paste / submit.
3. Poll until timeout:
   - OCR full region (or rewards subregion) → `classify_status_text` → return FAILED/DUPLICATE
   - If `collect_all` template matches as enabled (or OCR finds `COLLECT ALL` and disabled template does not dominate) → click collect → return SUCCESS
   - Optional: if rewards content appears and collect works → SUCCESS
4. Else TIMEOUT.
5. `on_non_success`: `time.sleep(GAME_NON_SUCCESS_WAIT)` only (no F5).

Illustrative structure (implement fully; wire real imports):

```python
class GameRedeemBackend:
    name = "game"
    default_window_keyword = MODE_WINDOW_KEYWORDS["game"]

    def find_window(self, keyword: str):
        return get_browser_window(keyword)  # same title search utility

    def get_search_region(self, window):
        return get_search_region(window)

    def _click_labeled(self, region, label: str, template_key: str, rel_key: str) -> None:
        from config import (
            CONFIDENCE,
            GAME_MULTISCALE_MAX,
            GAME_MULTISCALE_MIN,
            GAME_MULTISCALE_STEP,
            GAME_OCR_ENABLED,
            GAME_RELATIVE_POINTS,
            GAME_TESSERACT_CMD,
            get_template_paths,
        )
        from vision.layout import point_from_relative
        from vision.multiscale import locate_template_multiscale
        from vision.ocr import find_text_center
        import pyautogui

        pos = None
        if GAME_OCR_ENABLED:
            pos = find_text_center(region, label, GAME_TESSERACT_CMD)
        if pos is None:
            paths = get_template_paths("game")
            pos = locate_template_multiscale(
                paths[template_key],
                region,
                min_scale=GAME_MULTISCALE_MIN,
                max_scale=GAME_MULTISCALE_MAX,
                step=GAME_MULTISCALE_STEP,
                confidence=CONFIDENCE,
            )
        if pos is None:
            rel = GAME_RELATIVE_POINTS[rel_key]
            pos = point_from_relative(region, rel[0], rel[1])
        pyautogui.click(pos[0], pos[1])

    def process_code(self, code: str, region):
        # clear via click input + ctrl-a/backspace (reuse automation helpers where possible)
        # paste_text(code); click SUBMIT CODE; poll status; maybe COLLECT ALL
        ...

    def on_non_success(self, code, status, region):
        time.sleep(GAME_NON_SUCCESS_WAIT)
```

For input clearing without a reliable web-style template, click relative/OCR input then `ctrl+a` / `backspace` / paste (same as `paste_text` which already selects-all).

Status poll loop sketch:

```python
start = time.time()
while time.time() - start < GAME_STATUS_TIMEOUT:
    text = ocr_region_text(region, GAME_TESSERACT_CMD) if GAME_OCR_ENABLED else ""
    classified = classify_status_text(text, GAME_FAILED_TEXT_HINTS, GAME_DUPLICATE_TEXT_HINTS)
    if classified:
        return classified, f"OCR: {classified}"

    # try collect_all enabled
    paths = get_template_paths("game")
    collect = locate_template_multiscale(paths["collect_all"], region, ...)
    if collect:
        pyautogui.click(*collect)
        time.sleep(GAME_AFTER_COLLECT_WAIT)
        return "SUCCESS", "COLLECT ALL clicked"

    # OCR fallback for COLLECT ALL
    collect_ocr = find_text_center(region, "COLLECT ALL", GAME_TESSERACT_CMD) if GAME_OCR_ENABLED else None
    if collect_ocr:
        pyautogui.click(*collect_ocr)
        time.sleep(GAME_AFTER_COLLECT_WAIT)
        return "SUCCESS", "COLLECT ALL via OCR"

    time.sleep(GAME_STATUS_POLL_INTERVAL)
return "TIMEOUT", "game status timeout"
```

Note: clicking disabled `COLLECT ALL` is a risk — if both enabled/disabled templates exist, prefer enabled-only match; if only OCR, wait until rewards text changes away from the idle instruction string before clicking.

Idle instruction substring to ignore as success: `Scan 2D Codes` / `enter codes from`.

- [ ] **Step 4: Factory**

`backends/__init__.py`:

```python
from backends.base import RedeemBackend
from backends.game import GameRedeemBackend
from backends.web import WebRedeemBackend


def get_backend(mode: str) -> RedeemBackend:
    if mode == "web":
        return WebRedeemBackend()
    if mode == "game":
        return GameRedeemBackend()
    raise ValueError(f"Unknown redeem mode: {mode}")
```

- [ ] **Step 5: Tests pass**

```bash
python -m pytest tests/test_backend_factory.py tests/test_status_text.py tests/test_layout.py tests/test_multiscale.py -v
```

Expected: all PASS

- [ ] **Step 6: Commit**

```bash
git add backends tests/test_backend_factory.py
git commit -m "feat: add GameRedeemBackend with OCR and template fallbacks"
```

---

### Task 6: Wire main_window mode selector and shared loop

**Files:**
- Modify: `main_window.py`
- Modify: `template_manager.py` (use `get_template_paths` for active/default mode — at least web paths under `templates/web`)
- Modify: `template_debug_window.py` only if imports break

**Interfaces:**
- Consumes: `get_backend`, `DEFAULT_REDEEM_MODE`, `MODE_WINDOW_KEYWORDS`, `activate_window`
- Produces: UI mode combobox; run loop uses `backend.process_code` / `backend.on_non_success`

- [ ] **Step 1: Add mode combobox to `build_ui`**

Near the window keyword row:

```python
self.mode_var = tk.StringVar(value=DEFAULT_REDEEM_MODE)
ttk.Label(top_frame, text="兑换模式:").grid(row=0, column=...)  # shift columns as needed
self.mode_combo = ttk.Combobox(
    top_frame,
    textvariable=self.mode_var,
    values=["game", "web"],
    state="readonly",
    width=10,
)
self.mode_combo.grid(...)
self.mode_combo.bind("<<ComboboxSelected>>", self.on_mode_changed)

# Display labels (optional mapping for users):
# show Chinese via a separate display map if desired:
# GAME → 游戏内兑换, WEB → 网页兑换
```

Prefer user-visible labels:

```python
MODE_LABELS = {"game": "游戏内兑换", "web": "网页兑换"}
LABEL_TO_MODE = {v: k for k, v in MODE_LABELS.items()}
self.mode_label_var = tk.StringVar(value=MODE_LABELS[DEFAULT_REDEEM_MODE])
self.mode_combo = ttk.Combobox(..., textvariable=self.mode_label_var, values=list(MODE_LABELS.values()), state="readonly")
```

- [ ] **Step 2: `on_mode_changed`**

```python
def on_mode_changed(self, event=None):
    mode = LABEL_TO_MODE[self.mode_label_var.get()]
    self.window_keyword_var.set(MODE_WINDOW_KEYWORDS[mode])
```

Call once in `__init__` after build so keyword matches default game mode.

- [ ] **Step 3: Disable mode switching while running**

In `start_run`, set `self.mode_combo.configure(state="disabled")`.
When the worker finishes (end of `run_redeem_task` and early error paths), `self.root.after(0, lambda: self.mode_combo.configure(state="readonly"))`.

- [ ] **Step 4: Update `run_redeem_task` to use backend**

Replace direct `process_code` / F5 logic:

```python
mode = LABEL_TO_MODE[self.mode_label_var.get()]
backend = get_backend(mode)
if mode == "game":
    self.log("游戏内模式：请确认已停在 SHOP → REDEEM。")

window = backend.find_window(keyword)
activate_window(window)
region = backend.get_search_region(window)

# inside loop:
status, detail = backend.process_code(code, region)
if status != "SUCCESS":
    screenshot_path = save_debug_screenshot(code, status.lower(), region)
    detail = f"{detail} | 截图: {screenshot_path}"
    backend.on_non_success(code, status, region)
```

Remove unconditional `pyautogui.press("f5")` from the UI loop (web backend owns it).

Exception path that currently F5s should call `backend.on_non_success` instead.

- [ ] **Step 5: Fix `template_manager` paths**

Point `TEMPLATE_PATHS` usage at `get_template_paths("web")` or support both; minimum fix so debug tools find files under `templates/web/`.

- [ ] **Step 6: Manual smoke (no game required for UI)**

```bash
python app.py
```

Check: default mode 游戏内兑换; keyword becomes `Pokémon TCG Live`; switch to 网页兑换 updates keyword; start without codes still validates.

- [ ] **Step 7: Commit**

```bash
git add main_window.py template_manager.py template_debug_window.py
git commit -m "feat: add redeem mode switcher and backend-driven run loop"
```

---

### Task 7: Capture game templates + end-to-end manual verification

**Files:**
- Create: `templates/game/*.png` via the existing image debug UI (user/agent captures from live client)
- Optionally tune: `GAME_RELATIVE_POINTS`, hint strings in `config.py`

**Interfaces:**
- Consumes: running PTCG Live on REDEEM screen
- Produces: working game templates; verified SUCCESS/FAILED/DUPLICATE/TIMEOUT paths

- [ ] **Step 1: Capture templates**

With game on `SHOP → REDEEM`, use 图像调试 menu to capture and save:
- `input_box.png`
- `submit_button.png`
- `collect_all.png` (enabled state)
- optional `collect_all_disabled.png`

Ensure `template_manager` lists game keys when mode is game (if not done in Task 6, fix listing to `get_template_paths(current_mode)`).

- [ ] **Step 2: Install Tesseract (optional but recommended)**

Install OS Tesseract OCR; set `GAME_TESSERACT_CMD` if not on PATH. Confirm:

```bash
python -c "import pytesseract; print(pytesseract.get_tesseract_version())"
```

If unavailable, verify template/relative fallback still clicks.

- [ ] **Step 3: Manual E2E checklist**

- Game mode + valid code → SUCCESS, code removed from input, COLLECT ALL clicked
- Invalid code → FAILED (or TIMEOUT if no text match — then add hint/template)
- Duplicate → DUPLICATE
- Stop button mid-run → STOPPED
- Web mode regression: one success + one failure still F5-refreshes
- Resize game window moderately; confirm submit still works without new captures when OCR works

- [ ] **Step 4: Commit templates and config tuning**

```bash
git add templates/game config.py
git commit -m "chore: add in-game redeem templates and tune relative anchors"
```

---

## Plan Self-Review

| Spec requirement | Task |
|------------------|------|
| Mode switch UI, default game | Task 6 |
| Backend strategy split | Tasks 4–5 |
| User already on REDEEM (no auto-nav) | Task 5/6 logs only |
| OCR + relative + multiscale (game only) | Tasks 2–3, 5 |
| Status: text → COLLECT ALL → timeout | Task 5 |
| Configurable English hints | Task 1 config + Task 2 |
| Web unchanged F5 behavior | Task 4 `on_non_success` |
| Template dir split | Task 1 |
| Unit tests for pure logic | Tasks 2–3, 5 |
| Manual E2E | Task 7 |

No intentional TBD placeholders remain; relative coordinates are initial guesses to be tuned in Task 7 against real captures.
