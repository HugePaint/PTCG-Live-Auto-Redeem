from datetime import datetime
from pathlib import Path

import pyautogui

from config import ANOMALY_LOG_FILE, DEBUG_DIR, FAILED_CODES_FILE, RESULTS_FILE


def ensure_dirs() -> None:
    DEBUG_DIR.mkdir(parents=True, exist_ok=True)


def append_result(code: str, status: str, detail: str = "") -> None:
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if detail:
        line = f"{now} | {code} | {status} | {detail}\n"
    else:
        line = f"{now} | {code} | {status}\n"

    with RESULTS_FILE.open("a", encoding="utf-8") as f:
        f.write(line)


def append_failed_code(code: str) -> bool:
    code = code.strip()
    if not code:
        return False

    existing = set()
    if FAILED_CODES_FILE.exists():
        existing = {
            line.strip()
            for line in FAILED_CODES_FILE.read_text(encoding="utf-8").splitlines()
            if line.strip()
        }

    if code in existing:
        return False

    with FAILED_CODES_FILE.open("a", encoding="utf-8") as f:
        f.write(code + "\n")

    return True


def append_anomaly(
    step: str,
    detail: str,
    *,
    code: str = "",
    ocr_text: str = "",
    screenshot_path: Path | None = None,
) -> None:
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    parts = [now, f"step={step}"]
    if code:
        parts.append(f"code={code}")
    parts.append(detail)
    if ocr_text:
        compact = " ".join(ocr_text.split())
        parts.append(f"ocr={compact[:200]}")
    if screenshot_path is not None:
        parts.append(f"shot={screenshot_path}")
    with ANOMALY_LOG_FILE.open("a", encoding="utf-8") as f:
        f.write(" | ".join(parts) + "\n")


def save_debug_screenshot(code: str, tag: str, region=None) -> Path:
    now_str = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_code = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in code)[:40]
    safe_tag = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in tag)[:40]
    path = DEBUG_DIR / f"{now_str}_{safe_tag}_{safe_code}.png"

    if region is None:
        screenshot = pyautogui.screenshot()
    else:
        screenshot = pyautogui.screenshot(region=region)

    screenshot.save(path)
    return path
