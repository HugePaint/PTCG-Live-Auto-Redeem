from vision.status_text import classify_status_text

FAILED = ("that code is not valid", "not valid", "invalid")
DUP = ("you have already redeemed that code", "already redeemed", "already")
WAIT = ("redeeming your codes", "loading")


def test_classify_not_valid():
    assert (
        classify_status_text("THAT CODE IS NOT VALID.", FAILED, DUP, WAIT) == "FAILED"
    )


def test_classify_already_redeemed():
    assert (
        classify_status_text("YOU HAVE ALREADY REDEEMED THAT CODE.", FAILED, DUP, WAIT)
        == "DUPLICATE"
    )


def test_classify_wait():
    assert classify_status_text("REDEEMING YOUR CODES", FAILED, DUP, WAIT) == "WAIT"
    assert classify_status_text("Loading", FAILED, DUP, WAIT) == "WAIT"


def test_classify_empty_and_unknown():
    assert classify_status_text("", FAILED, DUP, WAIT) is None
    assert classify_status_text("SCANNED", FAILED, DUP, WAIT) is None


def test_duplicate_preferred_over_short_already():
    # longer duplicate hint should still win via length sort
    text = "you have already redeemed that code"
    assert classify_status_text(text, FAILED, DUP, WAIT) == "DUPLICATE"
