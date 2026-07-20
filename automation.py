from __future__ import annotations

import random
import sys
import time

import pyautogui
import pygetwindow as gw
import pyperclip

from config import (
    RANDOM_DELAY_MAX,
    RANDOM_DELAY_MIN,
    REGION_PADDING_BOTTOM,
    REGION_PADDING_LEFT,
    REGION_PADDING_RIGHT,
    REGION_PADDING_TOP,
)
from vision.layout import point_from_relative

_DPI_AWARENESS_SET = False


def ensure_dpi_awareness() -> None:
    """Make Win32 / screenshot coordinates agree under display scaling."""
    global _DPI_AWARENESS_SET
    if _DPI_AWARENESS_SET or sys.platform != "win32":
        return
    try:
        ctypes = __import__("ctypes")
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)  # PER_MONITOR_AWARE
        except Exception:
            ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass
    _DPI_AWARENESS_SET = True


def find_game_window(keyword: str):
    ensure_dpi_awareness()
    all_titles = gw.getAllTitles()
    matched = []

    for title in all_titles:
        if title and keyword.lower() in title.lower():
            matched.extend(gw.getWindowsWithTitle(title))

    unique = []
    seen = set()
    for w in matched:
        key = (w.title, w.left, w.top, w.width, w.height)
        if key not in seen:
            seen.add(key)
            unique.append(w)

    if not unique:
        raise RuntimeError(
            f"未找到标题包含关键字 [{keyword}] 的窗口。\n"
            f"请确认 Pokémon TCG Live 已打开，并尝试更宽松的关键字。"
        )

    return max(unique, key=lambda w: w.width * w.height)


# Backward-compatible alias used by older call sites / debug helpers.
get_browser_window = find_game_window


def activate_window(window) -> None:
    try:
        if window.isMinimized:
            window.restore()
            time.sleep(0.8)
        window.activate()
        time.sleep(1.0)
    except Exception as e:
        print(f"窗口激活失败，继续尝试使用当前窗口: {e}")


def _client_region_win32(window) -> tuple[int, int, int, int] | None:
    """Return screen (x, y, w, h) of the HWND client area (excludes title bar)."""
    if sys.platform != "win32":
        return None
    hwnd = getattr(window, "_hWnd", None) or getattr(window, "hWnd", None)
    if not hwnd:
        return None
    try:
        import ctypes
        from ctypes import wintypes

        rect = wintypes.RECT()
        if not ctypes.windll.user32.GetClientRect(int(hwnd), ctypes.byref(rect)):
            return None
        pt = wintypes.POINT(0, 0)
        if not ctypes.windll.user32.ClientToScreen(int(hwnd), ctypes.byref(pt)):
            return None
        w = int(rect.right - rect.left)
        h = int(rect.bottom - rect.top)
        if w <= 1 or h <= 1:
            return None
        return (int(pt.x), int(pt.y), w, h)
    except Exception:
        return None


def get_client_region(window) -> tuple[int, int, int, int]:
    ensure_dpi_awareness()
    client = _client_region_win32(window)
    if client is not None:
        x, y, w, h = client
        x = max(x + REGION_PADDING_LEFT, 0)
        y = max(y + REGION_PADDING_TOP, 0)
        w = max(w - REGION_PADDING_LEFT - REGION_PADDING_RIGHT, 1)
        h = max(h - REGION_PADDING_TOP - REGION_PADDING_BOTTOM, 1)
        return (x, y, w, h)

    x = max(window.left + REGION_PADDING_LEFT, 0)
    y = max(window.top + REGION_PADDING_TOP, 0)
    w = max(window.width - REGION_PADDING_LEFT - REGION_PADDING_RIGHT, 1)
    h = max(window.height - REGION_PADDING_TOP - REGION_PADDING_BOTTOM, 1)
    return (x, y, w, h)


def random_delay() -> float:
    delay = random.uniform(RANDOM_DELAY_MIN, RANDOM_DELAY_MAX)
    time.sleep(delay)
    return delay


def click_relative(
    region: tuple[int, int, int, int],
    rel_x: float,
    rel_y: float,
    *,
    do_click: bool = True,
) -> tuple[int, int]:
    pos = point_from_relative(region, rel_x, rel_y)
    if do_click:
        pyautogui.click(pos[0], pos[1])
        random_delay()
    return pos


def move_relative(
    region: tuple[int, int, int, int],
    rel_x: float,
    rel_y: float,
) -> tuple[int, int]:
    pos = point_from_relative(region, rel_x, rel_y)
    pyautogui.moveTo(pos[0], pos[1])
    return pos


def paste_text(text: str) -> None:
    pyperclip.copy(text)
    time.sleep(0.1)
    pyautogui.hotkey("ctrl", "a")
    time.sleep(0.1)
    pyautogui.hotkey("ctrl", "v")
