def point_from_relative(
    region: tuple[int, int, int, int],
    rel_x: float,
    rel_y: float,
) -> tuple[int, int]:
    left, top, width, height = region
    return (int(left + width * rel_x), int(top + height * rel_y))
