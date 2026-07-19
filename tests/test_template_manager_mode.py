from pathlib import Path

from PIL import Image

from template_manager import TemplateManager


def test_set_mode_same_mode_keeps_staged(tmp_path: Path, monkeypatch):
    manager = TemplateManager(mode="game")
    name = "collect_all"
    img = Image.new("RGB", (10, 10), (1, 2, 3))
    manager.staged_images[name] = img

    manager.set_mode("game")
    assert name in manager.staged_images


def test_set_mode_switch_clears_staged():
    manager = TemplateManager(mode="game")
    manager.staged_images["collect_all"] = Image.new("RGB", (4, 4), (9, 9, 9))
    manager.set_mode("web")
    assert manager.staged_images == {}
    assert manager.mode == "web"
