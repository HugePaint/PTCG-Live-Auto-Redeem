from vision.layout import point_from_relative


def test_point_from_relative_center():
    region = (100, 200, 400, 300)
    x, y = point_from_relative(region, 0.5, 0.5)
    assert (x, y) == (300, 350)


def test_point_from_relative_origin():
    region = (10, 20, 100, 80)
    assert point_from_relative(region, 0.0, 0.0) == (10, 20)
