from vision.layout import point_from_relative, roi_from_relative


def test_point_from_relative_reference_resolution():
    region = (100, 50, 1280, 720)
    # input (0.300, 0.806) → screen
    x, y = point_from_relative(region, 0.300, 0.806)
    assert x == 100 + int(1280 * 0.300)
    assert y == 50 + int(720 * 0.806)


def test_point_collect_sidebar():
    region = (0, 0, 1280, 720)
    x, y = point_from_relative(region, 0.825, 0.931)
    assert x == int(1280 * 0.825)
    assert y == int(720 * 0.931)


def test_roi_from_relative():
    region = (10, 20, 1000, 500)
    x, y, w, h = roi_from_relative(region, (0.1, 0.2, 0.4, 0.5))
    assert x == 10 + int(1000 * 0.1)
    assert y == 20 + int(500 * 0.2)
    assert w == int(1000 * 0.3)
    assert h == int(500 * 0.3)
