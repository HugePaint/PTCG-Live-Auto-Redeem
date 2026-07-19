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
