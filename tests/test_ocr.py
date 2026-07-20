from __future__ import annotations

from PIL import Image

from config import DUPLICATE_TEXT_HINTS, FAILED_TEXT_HINTS, WAIT_TEXT_HINTS
from vision import ocr as ocr_mod
from vision.status_text import classify_status_text


class _FakeResult:
    def __init__(self, texts: list[str]):
        self.rec_texts = texts


class _FakeEngine:
    def __init__(self, texts: list[str]):
        self.texts = texts
        self.calls = 0

    def predict(self, _arr):
        self.calls += 1
        return [_FakeResult(self.texts)]


def test_ocr_image_text_joins_rec_texts(monkeypatch):
    engine = _FakeEngine(["THAT CODE IS", "NOT VALID."])
    monkeypatch.setattr(ocr_mod, "_get_ocr", lambda: engine)
    monkeypatch.setattr(ocr_mod, "_ocr_failed", False)
    monkeypatch.setattr(ocr_mod, "_warned", False)

    text = ocr_mod.ocr_image_text(Image.new("RGB", (40, 12), "white"))
    assert text == "THAT CODE IS NOT VALID."
    assert engine.calls == 1
    assert (
        classify_status_text(text, FAILED_TEXT_HINTS, DUPLICATE_TEXT_HINTS, WAIT_TEXT_HINTS)
        == "FAILED"
    )


def test_ocr_image_text_empty_when_engine_missing(monkeypatch):
    monkeypatch.setattr(ocr_mod, "_get_ocr", lambda: None)
    text = ocr_mod.ocr_image_text(Image.new("RGB", (10, 10), "white"))
    assert text == ""


def test_extract_rec_texts_from_dict():
    assert ocr_mod._extract_rec_texts([{"rec_texts": ["A", "", "B"]}]) == ["A", "B"]
