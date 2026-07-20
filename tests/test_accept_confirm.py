from __future__ import annotations

from game_flow import GameRedeemFlow
from vision.status_text import (
    is_input_cleared,
    is_scanned_only,
    normalize_ocr,
    rewards_changed,
)


def test_normalize_ocr():
    assert normalize_ocr("  THAT   CODE  ") == "that code"


def test_is_scanned_only():
    assert is_scanned_only("SCANNED")
    assert is_scanned_only("Scanned.")
    assert not is_scanned_only("")
    assert not is_scanned_only("SCANNED THAT CODE IS NOT VALID")
    assert not is_scanned_only("THAT CODE IS NOT VALID")


def test_is_input_cleared():
    assert is_input_cleared("ENTER YOUR CODE", "AB-CD")
    assert is_input_cleared("", "AB-CD")
    assert not is_input_cleared("AB-CD-EF", "AB-CD-EF")
    assert not is_input_cleared("xx ABCDEF yy", "AB-CD-EF")


def test_rewards_changed():
    assert rewards_changed("placeholder", "1 Mega Pack CODE123")
    assert not rewards_changed("same", "same")
    assert not rewards_changed("before", "")
    assert not rewards_changed("", "")


def _patch_submit_side_effects(monkeypatch, flow: GameRedeemFlow, ocr_seq: list[str]):
    monkeypatch.setattr(flow, "click_named", lambda _n: (0, 0))
    monkeypatch.setattr("game_flow.paste_text", lambda _c: None)
    monkeypatch.setattr("game_flow.time.sleep", lambda _t: None)
    monkeypatch.setattr("game_flow.pyautogui.hotkey", lambda *_a, **_k: None)
    monkeypatch.setattr("game_flow.pyautogui.press", lambda *_a, **_k: None)
    monkeypatch.setattr(
        "game_flow.save_debug_screenshot",
        lambda *_a, **_k: "shot.png",
    )
    monkeypatch.setattr("game_flow.append_anomaly", lambda *_a, **_k: None)

    seq = list(ocr_seq)

    def fake_ocr(name: str) -> str:
        if not seq:
            return ""
        # Each ocr_named consumes one scripted value in order.
        text = seq.pop(0)
        flow.last_ocr_text = " ".join(text.split())
        return text

    monkeypatch.setattr(flow, "ocr_named", fake_ocr)


def test_submit_empty_then_scanned_cleared_pending(monkeypatch):
    flow = GameRedeemFlow((0, 0, 1280, 720), verbose=False, batch_size=10)
    # rewards baseline, then poll: empty, empty, status=SCANNED, input cleared, rewards same
    _patch_submit_side_effects(
        monkeypatch,
        flow,
        [
            "Scan 2D Codes placeholder",  # rewards_before
            "",  # error empty
            "",  # error empty again
            "SCANNED",  # error
            "ENTER YOUR CODE",  # input
            "Scan 2D Codes placeholder",  # rewards now (unchanged; cleared signal wins)
        ],
    )
    # Speed up timeout path if sequence ends early — not needed here.
    status, detail = flow.submit_one("AB-CD")
    assert status == "PENDING"
    assert flow.pending_codes == ["AB-CD"]
    assert "cleared=True" in detail


def test_submit_failed_ocr(monkeypatch):
    flow = GameRedeemFlow((0, 0, 1280, 720), verbose=False)
    _patch_submit_side_effects(
        monkeypatch,
        flow,
        [
            "placeholder",
            "THAT CODE IS NOT VALID.",
        ],
    )
    status, _detail = flow.submit_one("BAD")
    assert status == "FAILED"
    assert flow.pending_codes == []


def test_submit_rewards_changed_pending(monkeypatch):
    flow = GameRedeemFlow((0, 0, 1280, 720), verbose=False)
    _patch_submit_side_effects(
        monkeypatch,
        flow,
        [
            "empty rewards text",
            "SCANNED something else",  # not scanned-only, not failed hint alone... 
            # "something else" without failed hints — check accept via rewards
            "AB-CD still in input",
            "1 Mega Pack\nAB-CD",
        ],
    )
    # Wait: "SCANNED something else" is not scanned-only; not FAILED; then input not cleared;
    # rewards changed → PENDING. But classify might return None. Good.
    # Actually need failed hints not matching. "something else" is fine.
    status, detail = flow.submit_one("AB-CD")
    assert status == "PENDING"
    assert "rewards=True" in detail


def test_submit_empty_until_timeout_error(monkeypatch):
    flow = GameRedeemFlow((0, 0, 1280, 720), verbose=False)
    monkeypatch.setattr("game_flow.ACCEPT_TIMEOUT", 0.01)
    monkeypatch.setattr("game_flow.ANOMALY_WAIT", 0)
    monkeypatch.setattr("game_flow.EMPTY_OCR_RETRY_WAIT", 0)

    _patch_submit_side_effects(
        monkeypatch,
        flow,
        ["baseline"] + [""] * 50,
    )
    anomalies = []

    def track_anomaly(step, detail, **kwargs):
        anomalies.append(step)
        flow.anomaly_count += 1

    monkeypatch.setattr(flow, "record_anomaly", track_anomaly)
    # Re-apply ocr mock after record_anomaly patch — _patch already set ocr_named
    status, _detail = flow.submit_one("ZZ")
    assert status == "ERROR"
    assert flow.pending_codes == []
    assert "empty_ocr" in anomalies
    assert "accept_timeout" in anomalies
