from pathlib import Path
import sys
import pyautogui


def get_base_dir() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent


VERSION = "0.1.0"
MAIN_WINDOW_TITLE = f"PTCG Live Auto Redeem v{VERSION}"
DEBUG_STATUS = 1

BASE_DIR = get_base_dir()

RESULTS_FILE = Path("results.txt")
FAILED_CODES_FILE = Path("failed_codes.txt")
ANOMALY_LOG_FILE = Path("anomaly_log.txt")
DEBUG_DIR = Path("debug_screenshots")

WINDOW_TITLE_KEYWORD = "Pokemon TCG Live"

# Reference game client resolution used to calibrate relative coords.
REFERENCE_SIZE = (1280, 720)

# =========================
# Runtime
# =========================
pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.25

START_DELAY = 1.0
BATCH_SIZE = 10

RANDOM_DELAY_MIN = 0.1
RANDOM_DELAY_MAX = 0.6

AFTER_CLICK_WAIT = 0.15
AFTER_PASTE_WAIT = 0.15
AFTER_SUBMIT_WAIT = 2.0
AFTER_COLLECT_WAIT = 6.0
AFTER_DONE_WAIT = 3.0
NON_SUCCESS_WAIT = 0.8
ANOMALY_WAIT = 1.0

STATUS_POLL_INTERVAL = 0.4
REDEEMING_TIMEOUT = 30.0
STATUS_TIMEOUT = 6.0
ACCEPT_TIMEOUT = 8.0
COLLECT_CONFIRM_TIMEOUT = 8.0
EMPTY_OCR_RETRY_WAIT = STATUS_POLL_INTERVAL

# Client region padding inside the OS window (title bar / borders).
REGION_PADDING_LEFT = 0
REGION_PADDING_TOP = 0
REGION_PADDING_RIGHT = 0
REGION_PADDING_BOTTOM = 0

# =========================
# OCR (PaddleOCR tiny + ONNX Runtime CPU)
# =========================
OCR_ENABLED = True
OCR_ENGINE = "onnxruntime"
OCR_DET_MODEL = "PP-OCRv6_tiny_det"
OCR_REC_MODEL = "PP-OCRv6_tiny_rec"
OCR_DEVICE = "cpu"

FAILED_TEXT_HINTS = (
    "that code is not valid",
    "not valid",
    "invalid",
    "unable to redeem",
    "cannot redeem",
)
DUPLICATE_TEXT_HINTS = (
    "you have already redeemed that code",
    "already redeemed",
    "previously redeemed",
    "already been redeemed",
)
WAIT_TEXT_HINTS = (
    "redeeming your codes",
    "redeeming",
    "loading",
)
SCANNED_ONLY_TEXT = "scanned"
INPUT_CLEARED_HINTS = ("enter your code",)

# Click points as fractions of client width/height.
# Calibrated from layout_override.json (1280x720 client).
CLICK_POINTS: dict[str, tuple[float, float]] = {
    "input": (0.294, 0.768),
    "submit": (0.300, 0.846),
    "collect_all_sidebar": (0.822, 0.905),
    "collect_all_fullscreen": (0.500, 0.951),
    "done": (0.500, 0.889),
}

# OCR ROIs as (left, top, right, bottom) fractions of client size.
OCR_ROIS: dict[str, tuple[float, float, float, float]] = {
    "error_band": (0.122, 0.694, 0.483, 0.743),
    "input_band": (0.122, 0.745, 0.483, 0.795),
    "rewards_band": (0.687, 0.279, 0.790, 0.399),
    "wait_band": (0.250, 0.500, 0.750, 0.850),
    "anomaly_band": (0.150, 0.200, 0.850, 0.900),
}
