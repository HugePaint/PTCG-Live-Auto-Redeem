from backends.game import GameRedeemBackend
from config import GAME_RELATIVE_POINTS
from vision.layout import point_from_relative


def test_try_collect_falls_back_to_relative_when_ocr_empty(monkeypatch):
    backend = GameRedeemBackend()
    region = (0, 0, 1000, 1000)
    clicks = []

    monkeypatch.setattr(backend, "_locate_game_template", lambda *a, **k: None)
    monkeypatch.setattr("backends.game.find_text_center", lambda *a, **k: None)
    monkeypatch.setattr("backends.game.GAME_OCR_ENABLED", False)
    monkeypatch.setattr("backends.game.pyautogui.click", lambda x, y: clicks.append((x, y)))
    monkeypatch.setattr("backends.game.random_delay", lambda: None)
    monkeypatch.setattr("backends.game.time.sleep", lambda *_: None)

    status, detail = backend._try_collect(region, "")
    assert status == "SUCCESS"
    rel = GAME_RELATIVE_POINTS["collect_all_center"]
    expected = point_from_relative(region, rel[0], rel[1])
    assert clicks == [expected]
