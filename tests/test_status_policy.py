"""Policy checks for terminal status handling in the UI loop."""


def test_uncollected_keeps_input_and_goes_to_failed():
    status = "UNCOLLECTED"
    remove = status in ("SUCCESS", "FAILED")
    failed = status not in ("SUCCESS", "PENDING", "STOPPED")
    assert not remove
    assert failed


def test_stopped_not_failed_file():
    status = "STOPPED"
    failed = status not in ("SUCCESS", "PENDING", "STOPPED")
    assert not failed
