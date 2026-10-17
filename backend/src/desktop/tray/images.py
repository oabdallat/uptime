from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

_TRAY_IMAGE_SIZE = 256
_DRAW_SCALE = 4  # draw big, then shrink, so the edges stay clean at 16 px
_LOCK_AMBER = (245, 158, 11, 255)
_LOCK_OUTLINE = (30, 41, 59, 255)


def load_tray_image(icon_path: Path) -> Image.Image:
    if icon_path.exists():
        return Image.open(icon_path).convert("RGBA").resize((_TRAY_IMAGE_SIZE, _TRAY_IMAGE_SIZE))
    return Image.new("RGBA", (_TRAY_IMAGE_SIZE, _TRAY_IMAGE_SIZE), (37, 99, 235, 255))


def as_locked(image: Image.Image) -> Image.Image:
    size = image.width * _DRAW_SCALE
    big = image.resize((size, size), Image.Resampling.LANCZOS)
    red, green, blue, alpha = big.split()
    grey = ImageOps.grayscale(Image.merge("RGB", (red, green, blue))).point(lambda v: int(v * 0.55 + 90))
    canvas = Image.merge("RGBA", (grey, grey, grey, alpha.point(lambda v: int(v * 0.75))))

    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    cx, cy, unit = size * 0.5, size * 0.47, size * 0.034
    body = (cx - 5 * unit, cy - 0.2 * unit, cx + 5 * unit, cy + 7 * unit)
    shackle = (cx - 3.2 * unit, cy - 6.4 * unit, cx + 3.2 * unit, cy + 2.2 * unit)
    stroke = int(1.5 * unit)
    halo = 0.9 * unit
    draw.rounded_rectangle(
        (body[0] - halo, body[1] - halo, body[2] + halo, body[3] + halo),
        radius=unit + halo,
        fill=_LOCK_OUTLINE,
    )
    draw.arc(
        (shackle[0] - halo, shackle[1] - halo, shackle[2] + halo, shackle[3] + halo),
        180, 360, fill=_LOCK_OUTLINE, width=int(stroke + 2 * halo),
    )
    draw.arc(shackle, 180, 360, fill=_LOCK_AMBER, width=stroke)
    draw.rectangle((shackle[0], cy - 2.2 * unit, shackle[0] + stroke, cy), fill=_LOCK_AMBER)
    draw.rectangle((shackle[2] - stroke, cy - 2.2 * unit, shackle[2], cy), fill=_LOCK_AMBER)
    draw.rounded_rectangle(body, radius=unit, fill=_LOCK_AMBER)
    draw.ellipse((cx - 0.9 * unit, cy + 2 * unit, cx + 0.9 * unit, cy + 3.8 * unit), fill=_LOCK_OUTLINE)
    draw.rectangle((cx - 0.45 * unit, cy + 3 * unit, cx + 0.45 * unit, cy + 5.2 * unit), fill=_LOCK_OUTLINE)

    locked = Image.alpha_composite(canvas, layer)
    return locked.resize(image.size, Image.Resampling.LANCZOS)
