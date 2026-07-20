from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

import pyautogui

from automation import click_relative, paste_text
from config import (
    AFTER_CLICK_WAIT,
    AFTER_COLLECT_WAIT,
    AFTER_DONE_WAIT,
    AFTER_PASTE_WAIT,
    AFTER_SUBMIT_WAIT,
    ANOMALY_WAIT,
    BATCH_SIZE,
    DUPLICATE_TEXT_HINTS,
    FAILED_TEXT_HINTS,
    NON_SUCCESS_WAIT,
    OCR_ENABLED,
    REDEEMING_TIMEOUT,
    STATUS_POLL_INTERVAL,
    STATUS_TIMEOUT,
    TESSERACT_CMD,
    WAIT_TEXT_HINTS,
)
from layout_store import get_click_points, get_ocr_rois
from logger_utils import append_anomaly, save_debug_screenshot
from vision.layout import point_from_relative, roi_from_relative
from vision.ocr import ocr_region_text
from vision.status_text import classify_status_text

LogFn = Callable[[str], None]
StatusFn = Callable[[dict[str, Any]], None]
StopFn = Callable[[], bool]


class GameRedeemFlow:
    """Coordinate-click redeem flow with batch collect and non-fatal anomalies."""

    def __init__(
        self,
        region: tuple[int, int, int, int],
        *,
        log: LogFn | None = None,
        on_status: StatusFn | None = None,
        should_stop: StopFn | None = None,
        verbose: bool = True,
        batch_size: int = BATCH_SIZE,
    ):
        self.region = region
        self.log = log or (lambda _m: None)
        self.on_status = on_status or (lambda _s: None)
        self.should_stop = should_stop or (lambda: False)
        self.verbose = verbose
        self.batch_size = batch_size
        self.pending_codes: list[str] = []
        self.anomaly_count = 0
        self.last_ocr_text = ""
        self.current_step = "idle"
        self.current_code = ""

    def _emit_status(self) -> None:
        self.on_status(
            {
                "step": self.current_step,
                "code": self.current_code,
                "pending": len(self.pending_codes),
                "batch_size": self.batch_size,
                "last_ocr": self.last_ocr_text,
                "anomaly_count": self.anomaly_count,
            }
        )

    def _set_step(self, step: str, code: str = "") -> None:
        self.current_step = step
        if code:
            self.current_code = code
        self._emit_status()

    def click_named(self, name: str) -> tuple[int, int]:
        rel = get_click_points()[name]
        pos = click_relative(self.region, rel[0], rel[1])
        if self.verbose:
            self.log(f"click {name} → rel=({rel[0]:.3f},{rel[1]:.3f}) → screen={pos}")
        return pos

    def ocr_named(self, roi_name: str) -> str:
        if not OCR_ENABLED:
            self.last_ocr_text = ""
            return ""
        abs_roi = roi_from_relative(self.region, get_ocr_rois()[roi_name])
        text = ocr_region_text(abs_roi, TESSERACT_CMD)
        self.last_ocr_text = " ".join(text.split())
        classified = classify_status_text(
            text,
            FAILED_TEXT_HINTS,
            DUPLICATE_TEXT_HINTS,
            WAIT_TEXT_HINTS,
        )
        if self.verbose:
            self.log(
                f"ocr {roi_name} → {abs_roi} → classify={classified or 'NONE'} "
                f"text={self.last_ocr_text[:120]!r}"
            )
        self._emit_status()
        return text

    def record_anomaly(self, step: str, detail: str, *, code: str = "", ocr_text: str = "") -> None:
        self.anomaly_count += 1
        shot = save_debug_screenshot(code or "batch", f"anomaly_{step}", self.region)
        append_anomaly(step, detail, code=code, ocr_text=ocr_text, screenshot_path=shot)
        self.log(f"ANOMALY [{step}] {detail} | 截图: {shot}")
        self._emit_status()
        time.sleep(ANOMALY_WAIT)

    def should_collect(self) -> bool:
        return len(self.pending_codes) >= self.batch_size

    def submit_one(self, code: str) -> tuple[str, str]:
        """Submit one code. Returns (FAILED|DUPLICATE|PENDING|ERROR|STOPPED, detail)."""
        self._set_step("submit", code)
        try:
            self.click_named("input")
            time.sleep(AFTER_CLICK_WAIT)
            pyautogui.hotkey("ctrl", "a")
            time.sleep(0.05)
            pyautogui.press("backspace")
            time.sleep(AFTER_CLICK_WAIT)
            paste_text(code)
            time.sleep(AFTER_PASTE_WAIT)
            self.click_named("submit")
            time.sleep(AFTER_SUBMIT_WAIT)

            if self.should_stop():
                return "STOPPED", "用户请求停止"

            start = time.time()
            clear_polls = 0
            while time.time() - start < STATUS_TIMEOUT:
                if self.should_stop():
                    return "STOPPED", "用户请求停止"
                text = self.ocr_named("error_band")
                classified = classify_status_text(
                    text,
                    FAILED_TEXT_HINTS,
                    DUPLICATE_TEXT_HINTS,
                    WAIT_TEXT_HINTS,
                )
                if classified == "FAILED":
                    shot = save_debug_screenshot(code, "failed", self.region)
                    time.sleep(NON_SUCCESS_WAIT)
                    return "FAILED", f"OCR: {self.last_ocr_text} | 截图: {shot}"
                if classified == "DUPLICATE":
                    shot = save_debug_screenshot(code, "duplicate", self.region)
                    time.sleep(NON_SUCCESS_WAIT)
                    return "DUPLICATE", f"OCR: {self.last_ocr_text} | 截图: {shot}"
                if classified == "WAIT":
                    self.record_anomaly(
                        "submit_wait",
                        "unexpected wait text during submit",
                        code=code,
                        ocr_text=text,
                    )
                    clear_polls = 0
                elif classified is None:
                    clear_polls += 1
                    # No known error after a couple polls → accepted into rewards.
                    if clear_polls >= 2 and time.time() - start >= 0.8:
                        break
                time.sleep(STATUS_POLL_INTERVAL)

            self.pending_codes.append(code)
            self._set_step("queued", code)
            return "PENDING", f"queued ({len(self.pending_codes)}/{self.batch_size})"

        except pyautogui.FailSafeException:
            raise
        except Exception as e:
            shot = save_debug_screenshot(code, "error", self.region)
            self.record_anomaly("submit_exception", str(e), code=code)
            return "ERROR", f"{e} | 截图: {shot}"

    def _wait_redeeming_clear(self) -> None:
        self._set_step("wait_redeeming")
        start = time.time()
        saw_wait = False
        while time.time() - start < REDEEMING_TIMEOUT:
            if self.should_stop():
                return
            text = self.ocr_named("wait_band")
            classified = classify_status_text(
                text,
                FAILED_TEXT_HINTS,
                DUPLICATE_TEXT_HINTS,
                WAIT_TEXT_HINTS,
            )
            if classified == "WAIT":
                saw_wait = True
                time.sleep(STATUS_POLL_INTERVAL)
                continue
            if saw_wait:
                # Was redeeming, now gone.
                return
            # Never saw wait text — give a short grace then proceed.
            if time.time() - start > 2.0:
                return
            time.sleep(STATUS_POLL_INTERVAL)

        self.record_anomaly(
            "redeeming_timeout",
            f"wait exceeded {REDEEMING_TIMEOUT}s",
            ocr_text=self.last_ocr_text,
        )

    def collect_batch(self) -> list[tuple[str, str, str]]:
        """Run collect chain for current pending codes. Returns list of (code, status, detail)."""
        if not self.pending_codes:
            return []

        batch = list(self.pending_codes)
        self._set_step("collect_sidebar")
        results: list[tuple[str, str, str]] = []

        try:
            self.click_named("collect_all_sidebar")
            time.sleep(AFTER_COLLECT_WAIT)
            self._wait_redeeming_clear()

            if self.should_stop():
                for code in batch:
                    results.append((code, "STOPPED", "停止于领取链"))
                self.pending_codes.clear()
                self._emit_status()
                return results

            self._set_step("collect_fullscreen")
            self.click_named("collect_all_fullscreen")
            time.sleep(AFTER_COLLECT_WAIT)

            self._set_step("done")
            self.click_named("done")
            time.sleep(AFTER_DONE_WAIT)

            for code in batch:
                results.append((code, "SUCCESS", f"batch collect ({len(batch)})"))
            self.pending_codes.clear()
            self._set_step("idle")
            return results

        except pyautogui.FailSafeException:
            raise
        except Exception as e:
            self.record_anomaly("collect_exception", str(e), ocr_text=self.last_ocr_text)
            shot = save_debug_screenshot("batch", "collect_error", self.region)
            for code in batch:
                results.append((code, "ERROR", f"collect failed: {e} | 截图: {shot}"))
            self.pending_codes.clear()
            self._emit_status()
            return results

    def resolve_point(self, name: str) -> tuple[int, int]:
        rel = get_click_points()[name]
        return point_from_relative(self.region, rel[0], rel[1])
