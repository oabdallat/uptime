#!/usr/bin/env python3
"""Generates the app icons from the Uptime "Orbit" mark: a three-quarter ring
with a live dot in its open quarter, in the frontend's primary colour (Aura's
emerald-500).

Usage:
    uv run python .scripts/generate_icon.py
"""

import math
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
OUTPUTS = [
    ROOT / "backend" / "assets" / "icon.ico",
    ROOT / "frontend" / "public" / "favicon.ico",
]

_PRIMARY = (16, 185, 129)  # Aura emerald-500 (#10b981), the frontend's primary
_GRID = 256  # design grid the geometry below is expressed in
_SUPERSAMPLE = 4  # draw at 4x, then downscale for smooth edges


def _draw_orbit(size: int) -> Image.Image:
    scale = size * _SUPERSAMPLE / _GRID
    canvas = size * _SUPERSAMPLE
    mask = Image.new("L", (canvas, canvas), 0)
    draw = ImageDraw.Draw(mask)

    def box(cx: float, cy: float, r: float) -> list[float]:
        return [(cx - r) * scale, (cy - r) * scale, (cx + r) * scale, (cy + r) * scale]

    centre, outer, inner, cap = 128, 96, 60, 18
    ring_r = (outer + inner) / 2

    # 270° ring (3 o'clock clockwise to 12 o'clock) with round ends.
    draw.pieslice(box(centre, centre, outer), start=0, end=270, fill=255)
    draw.ellipse(box(centre, centre, inner), fill=0)
    draw.ellipse(box(centre + ring_r, centre, cap), fill=255)
    draw.ellipse(box(centre, centre - ring_r, cap), fill=255)

    # Live dot, centred in the open quarter (45° up-right).
    angle = math.radians(45)
    draw.ellipse(
        box(centre + ring_r * math.cos(angle), centre - ring_r * math.sin(angle), 24),
        fill=255,
    )

    mask = mask.resize((size, size), Image.Resampling.LANCZOS)
    img = Image.new("RGBA", (size, size), (*_PRIMARY, 0))
    img.putalpha(mask)
    return img


def main() -> None:
    sizes = [16, 24, 32, 48, 64, 128, 256]
    largest = _draw_orbit(256)
    for path in OUTPUTS:
        path.parent.mkdir(parents=True, exist_ok=True)
        largest.save(path, sizes=[(s, s) for s in sizes])
        print(f"Wrote {path}")


if __name__ == "__main__":
    main()
