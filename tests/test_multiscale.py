from pathlib import Path

from PIL import Image, ImageDraw

from vision.multiscale import locate_template_in_image


def test_locate_template_in_image_scaled(tmp_path: Path):
    screen = Image.new("RGB", (120, 120), (255, 255, 255))
    draw = ImageDraw.Draw(screen)
    # Distinctive L-shape marker centered near (40, 45)
    draw.rectangle((30, 40, 49, 49), fill=(200, 20, 20))
    draw.rectangle((30, 40, 39, 59), fill=(200, 20, 20))

    template = Image.new("RGB", (20, 20), (255, 255, 255))
    tdraw = ImageDraw.Draw(template)
    tdraw.rectangle((0, 0, 19, 9), fill=(200, 20, 20))
    tdraw.rectangle((0, 0, 9, 19), fill=(200, 20, 20))
    t_path = tmp_path / "t.png"
    template.save(t_path)

    center = locate_template_in_image(
        screen,
        t_path,
        min_scale=0.9,
        max_scale=1.1,
        step=0.05,
        confidence=0.8,
    )
    assert center is not None
    cx, cy = center
    assert 35 <= cx <= 45
    assert 45 <= cy <= 55
