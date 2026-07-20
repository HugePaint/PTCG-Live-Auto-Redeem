from game_flow import GameRedeemFlow


def test_should_collect_at_batch_size():
    flow = GameRedeemFlow((0, 0, 1280, 720), batch_size=3, verbose=False)
    assert not flow.should_collect()
    flow.pending_codes = ["a", "b"]
    assert not flow.should_collect()
    flow.pending_codes = ["a", "b", "c"]
    assert flow.should_collect()


def test_should_collect_default_ten():
    flow = GameRedeemFlow((0, 0, 1280, 720), verbose=False)
    flow.pending_codes = [str(i) for i in range(9)]
    assert not flow.should_collect()
    flow.pending_codes.append("10")
    assert flow.should_collect()


def test_empty_pending_collect_returns_empty():
    flow = GameRedeemFlow((0, 0, 1280, 720), verbose=False)
    assert flow.collect_batch() == []


def test_status_callback_emits_pending():
    seen = []
    flow = GameRedeemFlow(
        (0, 0, 1280, 720),
        on_status=lambda s: seen.append(s),
        verbose=False,
        batch_size=10,
    )
    flow.pending_codes = ["x"]
    flow._set_step("queued", "x")
    assert seen
    assert seen[-1]["pending"] == 1
    assert seen[-1]["code"] == "x"
    assert seen[-1]["step"] == "queued"
