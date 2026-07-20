from __future__ import annotations


def point_from_relative(
    region: tuple[int, int, int, int],
    rel_x: float,
    rel_y: float,
) -> tuple[int, int]:
    left, top, width, height = region
    return (int(left + width * rel_x), int(top + height * rel_y))


def roi_from_relative(
    region: tuple[int, int, int, int],
    rel_box: tuple[float, float, float, float],
) -> tuple[int, int, int, int]:
    """Convert relative (l,t,r,b) fractions to absolute screen region (x,y,w,h)."""
    left, top, width, height = region
    rl, rt, rr, rb = rel_box
    x = int(left + width * rl)
    y = int(top + height * rt)
    w = max(int(width * (rr - rl)), 1)
    h = max(int(height * (rb - rt)), 1)
    return (x, y, w, h)
