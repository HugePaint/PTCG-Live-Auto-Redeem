from __future__ import annotations

import time

import pyautogui

from automation import (
    clear_input_box,
    click_image,
    get_browser_window,
    get_search_region,
    locate_on_screen_optional,
    paste_text,
)
from config import (
    AFTER_CLICK_WAIT,
    AFTER_PASTE_WAIT,
    AFTER_REDEEM_WAIT,
    AFTER_SUBMIT_WAIT,
    CODE_FAIL_IMG,
    CODE_SUCCESS_IMG,
    DEBUG_STATUS,
    DUPLICATE_IMG,
    ERROR_REFRESH_WAIT,
    MODE_WINDOW_KEYWORDS,
    RECAPTCHA_IMG,
    REDEEM_BUTTON_IMG,
    STATUS_POLL_INTERVAL,
    STATUS_TIMEOUT,
    SUBMIT_BUTTON_IMG,
    SUCCESS_IMG,
)


def detect_submit_status(region) -> tuple[str, str]:
    """
    submit_status: SUBMITTED / RECAPTCHA / DUPLICATE / FAILED / TIMEOUT
    """
    start = time.time()

    while time.time() - start < STATUS_TIMEOUT:
        if locate_on_screen_optional(CODE_SUCCESS_IMG, region):
            if DEBUG_STATUS:
                print("detect_submit_status: 匹配到 code_success.png，状态为 SUBMITTED")
            return "SUBMITTED", "匹配到 CODE_SUCCESS.png"

        if locate_on_screen_optional(CODE_FAIL_IMG, region):
            if DEBUG_STATUS:
                print("detect_submit_status: 匹配到 code_fail.png，状态为 FAILED")
            return "FAILED", "匹配到 code_fail.png"

        if locate_on_screen_optional(RECAPTCHA_IMG, region):
            if DEBUG_STATUS:
                print("detect_submit_status: 匹配到 recaptcha.png，状态为 RECAPTCHA")
            return "RECAPTCHA", "匹配到 recaptcha.png"

        if locate_on_screen_optional(DUPLICATE_IMG, region):
            if DEBUG_STATUS:
                print("detect_submit_status: 匹配到 duplicate.png，状态为 DUPLICATE")
            return "DUPLICATE", "匹配到 duplicate.png"

        time.sleep(STATUS_POLL_INTERVAL)

    return "TIMEOUT", f"Submit 在 {STATUS_TIMEOUT} 秒内未识别到状态提示"


def detect_redeem_status(region) -> tuple[str, str]:
    """
    redeem_status: SUCCESS / TIMEOUT
    """
    start = time.time()

    while time.time() - start < STATUS_TIMEOUT:
        if locate_on_screen_optional(SUCCESS_IMG, region):
            if DEBUG_STATUS:
                print("detect_redeem_status: 匹配到 success.png，状态为 SUCCESS")
            return "SUCCESS", "匹配到 success.png"

        time.sleep(STATUS_POLL_INTERVAL)

    return "TIMEOUT", f"Redeem 在 {STATUS_TIMEOUT} 秒内未识别到状态提示"


class WebRedeemBackend:
    name = "web"
    default_window_keyword = MODE_WINDOW_KEYWORDS["web"]

    def find_window(self, keyword: str):
        return get_browser_window(keyword)

    def get_search_region(self, window):
        return get_search_region(window)

    def process_code(self, code: str, region: tuple[int, int, int, int]) -> tuple[str, str]:
        clear_input_box(region)
        time.sleep(AFTER_CLICK_WAIT)

        paste_text(code)
        time.sleep(AFTER_PASTE_WAIT)

        click_image(SUBMIT_BUTTON_IMG, "SUBMIT CODE", region)
        time.sleep(AFTER_SUBMIT_WAIT)
        status, detail = detect_submit_status(region)

        if status != "SUBMITTED":
            return status, detail

        click_image(REDEEM_BUTTON_IMG, "REDEEM", region)
        time.sleep(AFTER_REDEEM_WAIT)

        status, detail = detect_redeem_status(region)
        return status, detail

    def on_non_success(self, code: str, status: str, region: tuple[int, int, int, int]) -> None:
        pyautogui.press("f5")
        time.sleep(ERROR_REFRESH_WAIT)
