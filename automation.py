import random
import time
from pathlib import Path

import pyautogui
import pyperclip
import pygetwindow as gw

from config import (
    CONFIDENCE,
    DEBUG_STATUS,
    INPUT_BOX_IMG,
    REGION_PADDING_BOTTOM,
    REGION_PADDING_LEFT,
    REGION_PADDING_RIGHT,
    REGION_PADDING_TOP,
    SEARCH_TIMEOUT,
    RANDOM_DELAY_MAX,
    RANDOM_DELAY_MIN,
)


def get_browser_window(keyword: str):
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
            f"可尝试改成更宽松的值，比如 Chrome、redeem.tcg.pokemon.com 等。"
        )

    return max(unique, key=lambda w: w.width * w.height)


def activate_window(window) -> None:
    try:
        if window.isMinimized:
            window.restore()
            time.sleep(0.8)
        window.activate()
        time.sleep(1.0)
    except Exception as e:
        print(f"窗口激活失败，继续尝试使用当前窗口: {e}")


def get_search_region(window):
    x = max(window.left + REGION_PADDING_LEFT, 0)
    y = max(window.top + REGION_PADDING_TOP, 0)
    w = max(window.width - REGION_PADDING_LEFT - REGION_PADDING_RIGHT, 1)
    h = max(window.height - REGION_PADDING_TOP - REGION_PADDING_BOTTOM, 1)
    return (x, y, w, h)


def wait_and_locate_center(
    image_path: Path,
    desc: str,
    region,
    timeout: float = SEARCH_TIMEOUT,
    confidence: float = CONFIDENCE,
):
    if not image_path.exists():
        raise FileNotFoundError(f"模板图片不存在: {image_path}")

    start = time.time()
    while time.time() - start < timeout:
        try:
            pos = pyautogui.locateCenterOnScreen(
                str(image_path),
                confidence=confidence,
                grayscale=False,
                region=region,
            )
            if pos is not None:
                return pos
        except pyautogui.ImageNotFoundException:
            time.sleep(0.5)
            continue
    raise TimeoutError(f"在区域 {region} 内，{timeout} 秒内未找到: {desc}")


def locate_on_screen_optional(image_path: Path, region, confidence: float = CONFIDENCE):
    if not image_path.exists():
        if DEBUG_STATUS:
            print(f"locate_on_screen_optional: 模板图片不存在: {image_path}")
        return None
    try:
        result = pyautogui.locateOnScreen(
            str(image_path),
            minSearchTime=1.0,
            confidence=confidence,
            grayscale=False,
            region=region,
        )
        if result is not None:
            if DEBUG_STATUS:
                print(f"locate_on_screen_optional: 找到 {image_path}，位置: {result}")
            return result
    except pyautogui.ImageNotFoundException:
        if DEBUG_STATUS:
            print(f"locate_on_screen_optional: 在区域 {region} 内未找到: {image_path}")
        return None
    return None

def random_delay() -> None:
    """生成一个范围内的随机延迟"""
    delay = random.uniform(RANDOM_DELAY_MIN, RANDOM_DELAY_MAX)
    time.sleep(delay)
    return delay

def click_image(image_path: Path, desc: str, region):
    if DEBUG_STATUS:
        print(f"正在寻找 {desc}，区域: {region}")
    pos = wait_and_locate_center(image_path, desc, region=region)
    pyautogui.click(pos.x, pos.y)
    random_delay()
    return pos


def paste_text(text: str) -> None:
    pyperclip.copy(text)
    time.sleep(0.1)
    pyautogui.hotkey("ctrl", "a")
    time.sleep(0.1)
    pyautogui.hotkey("ctrl", "v")


def clear_input_box(region) -> None:
    click_image(INPUT_BOX_IMG, "输入框", region)
    time.sleep(0.2)
    pyautogui.hotkey("ctrl", "a")
    time.sleep(0.1)
    pyautogui.press("backspace")
    time.sleep(0.1)


def process_code(code: str, index: int, total: int, region) -> tuple[str, str]:
    from backends.web import WebRedeemBackend

    return WebRedeemBackend().process_code(code, region)
