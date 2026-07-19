from pathlib import Path
from typing import Literal
import sys
import pyautogui


def get_base_dir() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent

VERSION = "0.0.3"
MAIN_WINDOW_TITLE = f"PTCG Live Auto Redeem v{VERSION}"
DEBUG_STATUS = 1

BASE_DIR = get_base_dir()

RESULTS_FILE = Path("results.txt")
FAILED_CODES_FILE = Path("failed_codes.txt")

TEMPLATE_DIR = BASE_DIR / "templates"
TEMPLATE_DIR_WEB = TEMPLATE_DIR / "web"
TEMPLATE_DIR_GAME = TEMPLATE_DIR / "game"
DEBUG_DIR = Path("debug_screenshots")
TEMPLATE_BACKUP_DIR = Path("template_backups")

RedeemMode = Literal["web", "game"]
DEFAULT_REDEEM_MODE: RedeemMode = "game"

MODE_WINDOW_KEYWORDS: dict[str, str] = {
    "web": "Redeem Pokémon TCG Live Codes",
    "game": "Pokemon TCG Live",
}

WINDOW_TITLE_KEYWORD = MODE_WINDOW_KEYWORDS[DEFAULT_REDEEM_MODE]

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


TEMPLATE_PATHS = get_template_paths("web")
INPUT_BOX_IMG = TEMPLATE_PATHS["input_box"]
SUBMIT_BUTTON_IMG = TEMPLATE_PATHS["submit_button"]
REDEEM_BUTTON_IMG = TEMPLATE_PATHS["redeem_button"]

SUCCESS_IMG = TEMPLATE_PATHS["success"]
RECAPTCHA_IMG = TEMPLATE_PATHS["recaptcha"]
CODE_SUCCESS_IMG = TEMPLATE_PATHS["code_success"]
CODE_FAIL_IMG = TEMPLATE_PATHS["code_fail"]
DUPLICATE_IMG = TEMPLATE_PATHS["duplicate"]

# =========================
# 运行配置
# =========================
pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.25

START_DELAY = 1.0
CONFIDENCE = 0.9
SEARCH_TIMEOUT = 3.1
STATUS_TIMEOUT = 5.0
STATUS_POLL_INTERVAL = 1.0

RANDOM_DELAY_MIN = 0.1
RANDOM_DELAY_MAX = 1.2

AFTER_CLICK_WAIT = 0.1
AFTER_PASTE_WAIT = 0.1
AFTER_SUBMIT_WAIT = 3.0
AFTER_REDEEM_WAIT = 3.0

ERROR_REFRESH_WAIT = 8.0

REGION_PADDING_LEFT = 10
REGION_PADDING_TOP = 120
REGION_PADDING_RIGHT = 10
REGION_PADDING_BOTTOM = 20

# Game window: keep bottom edge so COLLECT ALL is inside the search region.
GAME_REGION_PADDING_LEFT = 10
GAME_REGION_PADDING_TOP = 100
GAME_REGION_PADDING_RIGHT = 10
GAME_REGION_PADDING_BOTTOM = 0

# =========================
# Game-mode vision / timing
# =========================
GAME_OCR_ENABLED = True
GAME_TESSERACT_CMD: str | None = None
GAME_MULTISCALE_MIN = 0.75
GAME_MULTISCALE_MAX = 1.25
GAME_MULTISCALE_STEP = 0.05
GAME_AFTER_SUBMIT_WAIT = 2.0
GAME_AFTER_COLLECT_WAIT = 2.0
GAME_NON_SUCCESS_WAIT = 1.5
GAME_STATUS_TIMEOUT = 8.0
GAME_STATUS_POLL_INTERVAL = 0.5

GAME_RELATIVE_POINTS = {
    "input_center": (0.28, 0.62),
    "submit_center": (0.28, 0.78),
    # Rewards panel footer button (right sidebar, near bottom).
    "collect_all_center": (0.84, 0.93),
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
