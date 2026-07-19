from vision.status_text import classify_status_text

FAILED = ("invalid", "not valid", "unable to redeem")
DUP = ("already redeemed", "previously redeemed", "already")


def test_classify_invalid():
    assert classify_status_text("Code is invalid", FAILED, DUP) == "FAILED"


def test_classify_duplicate():
    assert classify_status_text("This code was already redeemed", FAILED, DUP) == "DUPLICATE"


def test_classify_unknown():
    assert classify_status_text("Scan 2D Codes or enter codes", FAILED, DUP) is None


def test_classify_empty():
    assert classify_status_text("", FAILED, DUP) is None
