from pathlib import Path

import layout_store as ls


def test_set_and_save_load_override(tmp_path: Path, monkeypatch):
    override = tmp_path / "layout_override.json"
    monkeypatch.setattr(ls, "LAYOUT_OVERRIDE_FILE", override)
    ls.reset_to_defaults()
    ls.set_click_point("input", 0.31, 0.75)
    ls.set_ocr_roi("error_band", (0.1, 0.6, 0.4, 0.7))
    path = ls.save_override(override)
    assert path.exists()

    ls.reset_to_defaults()
    assert ls.get_click_points()["input"][1] != 0.75
    assert ls.load_override(override)
    assert ls.get_click_points()["input"] == (0.31, 0.75)
    assert ls.get_ocr_rois()["error_band"][1] == 0.6


def test_roi_normalize_swapped():
    ls.reset_to_defaults()
    ls.set_ocr_roi("wait_band", (0.8, 0.9, 0.2, 0.3))
    l, t, r, b = ls.get_ocr_rois()["wait_band"]
    assert l < r and t < b
