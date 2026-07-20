from __future__ import annotations

from game_flow import GameRedeemFlow


def _patch_collect(monkeypatch, flow: GameRedeemFlow, ocr_seq: list[str]):
    monkeypatch.setattr(flow, "click_named", lambda _n: (0, 0))
    monkeypatch.setattr(flow, "_wait_redeeming_clear", lambda: None)
    monkeypatch.setattr("game_flow.time.sleep", lambda _t: None)
    monkeypatch.setattr("game_flow.save_debug_screenshot", lambda *_a, **_k: "shot.png")
    monkeypatch.setattr("game_flow.append_anomaly", lambda *_a, **_k: None)
    seq = list(ocr_seq)

    def fake_ocr(name: str) -> str:
        if not seq:
            return ""
        text = seq.pop(0)
        flow.last_ocr_text = " ".join(text.split())
        return text

    monkeypatch.setattr(flow, "ocr_named", fake_ocr)


def test_collect_batch_success_when_back_on_redeem(monkeypatch):
    flow = GameRedeemFlow((0, 0, 1280, 720), verbose=False)
    flow.pending_codes = ["A", "B"]
    _patch_collect(monkeypatch, flow, ["ENTER YOUR CODE", "SCANNED"])
    results = flow.collect_batch()
    assert results == [
        ("A", "SUCCESS", "batch collect (2)"),
        ("B", "SUCCESS", "batch collect (2)"),
    ]
    assert flow.pending_codes == []


def test_collect_batch_uncollected_on_confirm_timeout(monkeypatch):
    flow = GameRedeemFlow((0, 0, 1280, 720), verbose=False)
    flow.pending_codes = ["A"]
    monkeypatch.setattr("game_flow.COLLECT_CONFIRM_TIMEOUT", 0.01)
    monkeypatch.setattr("game_flow.STATUS_POLL_INTERVAL", 0)
    _patch_collect(monkeypatch, flow, ["", ""] * 20)
    results = flow.collect_batch()
    assert len(results) == 1
    assert results[0][0] == "A"
    assert results[0][1] == "UNCOLLECTED"
    assert flow.pending_codes == []


def test_collect_batch_stop_mid_chain_uncollected(monkeypatch):
    flow = GameRedeemFlow(
        (0, 0, 1280, 720),
        verbose=False,
        should_stop=lambda: True,
    )
    flow.pending_codes = ["A", "B"]
    _patch_collect(monkeypatch, flow, [])
    results = flow.collect_batch()
    assert all(s == "UNCOLLECTED" for _, s, _ in results)
    assert flow.pending_codes == []


def test_flush_pending_uncollected():
    flow = GameRedeemFlow((0, 0, 1280, 720), verbose=False)
    flow.pending_codes = ["X", "Y"]
    results = flow.flush_pending_uncollected("用户停止")
    assert results == [
        ("X", "UNCOLLECTED", "用户停止"),
        ("Y", "UNCOLLECTED", "用户停止"),
    ]
    assert flow.pending_codes == []
