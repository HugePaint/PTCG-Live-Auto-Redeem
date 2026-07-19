from __future__ import annotations

import time

import pyautogui

from automation import get_browser_window, paste_text, random_delay
from config import (
    AFTER_CLICK_WAIT,
    AFTER_PASTE_WAIT,
    CONFIDENCE,
    DEBUG_STATUS,
    GAME_AFTER_COLLECT_WAIT,
    GAME_AFTER_SUBMIT_WAIT,
    GAME_DUPLICATE_TEXT_HINTS,
    GAME_FAILED_TEXT_HINTS,
    GAME_MULTISCALE_MAX,
    GAME_MULTISCALE_MIN,
    GAME_MULTISCALE_STEP,
    GAME_NON_SUCCESS_WAIT,
    GAME_OCR_ENABLED,
    GAME_REGION_PADDING_BOTTOM,
    GAME_REGION_PADDING_LEFT,
    GAME_REGION_PADDING_RIGHT,
    GAME_REGION_PADDING_TOP,
    GAME_RELATIVE_POINTS,
    GAME_STATUS_POLL_INTERVAL,
    GAME_STATUS_TIMEOUT,
    GAME_TESSERACT_CMD,
    MODE_WINDOW_KEYWORDS,
    get_template_paths,
)
from vision.layout import point_from_relative
from vision.multiscale import locate_template_multiscale
from vision.ocr import find_text_center, ocr_region_text
from vision.status_text import classify_status_text

_IDLE_REWARD_HINTS = (
    "scan 2d codes",
    "enter codes from",
)


class GameRedeemBackend:
    name = "game"
    default_window_keyword = MODE_WINDOW_KEYWORDS["game"]

    def find_window(self, keyword: str):
        return get_browser_window(keyword)

    def get_search_region(self, window):
        x = max(window.left + GAME_REGION_PADDING_LEFT, 0)
        y = max(window.top + GAME_REGION_PADDING_TOP, 0)
        w = max(window.width - GAME_REGION_PADDING_LEFT - GAME_REGION_PADDING_RIGHT, 1)
        h = max(window.height - GAME_REGION_PADDING_TOP - GAME_REGION_PADDING_BOTTOM, 1)
        return (x, y, w, h)

    def _resolve_point(
        self,
        region: tuple[int, int, int, int],
        label: str,
        template_key: str,
        rel_key: str,
    ) -> tuple[int, int]:
        pos = None
        if GAME_OCR_ENABLED:
            pos = find_text_center(region, label, GAME_TESSERACT_CMD)
            if pos is not None and DEBUG_STATUS:
                print(f"GameRedeemBackend: OCR found '{label}' at {pos}")

        if pos is None:
            paths = get_template_paths("game")
            template_path = paths.get(template_key)
            if template_path is not None:
                pos = locate_template_multiscale(
                    template_path,
                    region,
                    min_scale=GAME_MULTISCALE_MIN,
                    max_scale=GAME_MULTISCALE_MAX,
                    step=GAME_MULTISCALE_STEP,
                    confidence=CONFIDENCE,
                )
                if pos is not None and DEBUG_STATUS:
                    print(f"GameRedeemBackend: template '{template_key}' at {pos}")

        if pos is None:
            rel = GAME_RELATIVE_POINTS[rel_key]
            pos = point_from_relative(region, rel[0], rel[1])
            if DEBUG_STATUS:
                print(f"GameRedeemBackend: relative '{rel_key}' at {pos}")

        return pos

    def _click_labeled(
        self,
        region: tuple[int, int, int, int],
        label: str,
        template_key: str,
        rel_key: str,
    ) -> None:
        pos = self._resolve_point(region, label, template_key, rel_key)
        pyautogui.click(pos[0], pos[1])
        random_delay()

    def _clear_and_paste(self, code: str, region: tuple[int, int, int, int]) -> None:
        self._click_labeled(region, "ENTER YOUR CODE", "input_box", "input_center")
        time.sleep(0.2)
        pyautogui.hotkey("ctrl", "a")
        time.sleep(0.1)
        pyautogui.press("backspace")
        time.sleep(AFTER_CLICK_WAIT)
        paste_text(code)
        time.sleep(AFTER_PASTE_WAIT)

    def _rewards_look_idle(self, text: str) -> bool:
        normalized = " ".join(text.lower().split())
        return any(hint in normalized for hint in _IDLE_REWARD_HINTS)

    def _locate_game_template(
        self,
        template_key: str,
        region: tuple[int, int, int, int],
        confidence: float = CONFIDENCE,
    ) -> tuple[int, int] | None:
        paths = get_template_paths("game")
        template_path = paths.get(template_key)
        if template_path is None or not template_path.exists():
            return None
        return locate_template_multiscale(
            template_path,
            region,
            min_scale=GAME_MULTISCALE_MIN,
            max_scale=GAME_MULTISCALE_MAX,
            step=GAME_MULTISCALE_STEP,
            confidence=confidence,
        )

    def _try_collect(self, region: tuple[int, int, int, int], text: str) -> tuple[str, str] | None:
        # Only skip when OCR positively shows the idle rewards blurb.
        if text.strip() and self._rewards_look_idle(text):
            return None

        collect = self._locate_game_template("collect_all", region)
        if collect is not None and DEBUG_STATUS:
            print(f"GameRedeemBackend: collect_all template at {collect}")

        if collect is None and GAME_OCR_ENABLED:
            collect = find_text_center(region, "COLLECT ALL", GAME_TESSERACT_CMD)
            if collect is not None and DEBUG_STATUS:
                print(f"GameRedeemBackend: COLLECT ALL OCR at {collect}")

        # If enabled not found but disabled matches, wait for rewards to become claimable.
        if collect is None:
            disabled = self._locate_game_template("collect_all_disabled", region)
            if disabled is not None:
                if DEBUG_STATUS:
                    print("GameRedeemBackend: collect_all still disabled")
                return None

        # Last resort: relative anchor (do not require OCR text — Tesseract may be absent).
        if collect is None:
            rel = GAME_RELATIVE_POINTS["collect_all_center"]
            collect = point_from_relative(region, rel[0], rel[1])
            if DEBUG_STATUS:
                print(f"GameRedeemBackend: collect_all relative at {collect}")

        pyautogui.click(collect[0], collect[1])
        random_delay()
        time.sleep(GAME_AFTER_COLLECT_WAIT)
        return "SUCCESS", "COLLECT ALL clicked"

    def process_code(self, code: str, region: tuple[int, int, int, int]) -> tuple[str, str]:
        self._clear_and_paste(code, region)
        self._click_labeled(region, "SUBMIT CODE", "submit_button", "submit_center")
        time.sleep(GAME_AFTER_SUBMIT_WAIT)

        start = time.time()
        while time.time() - start < GAME_STATUS_TIMEOUT:
            text = ocr_region_text(region, GAME_TESSERACT_CMD) if GAME_OCR_ENABLED else ""
            classified = classify_status_text(
                text,
                GAME_FAILED_TEXT_HINTS,
                GAME_DUPLICATE_TEXT_HINTS,
            )
            if classified:
                return classified, f"OCR: {classified}"

            collected = self._try_collect(region, text)
            if collected is not None:
                return collected

            time.sleep(GAME_STATUS_POLL_INTERVAL)

        return "TIMEOUT", "game status timeout"

    def on_non_success(self, code: str, status: str, region: tuple[int, int, int, int]) -> None:
        time.sleep(GAME_NON_SUCCESS_WAIT)
