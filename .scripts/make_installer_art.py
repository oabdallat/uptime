"""Draws the Inno Setup wizard artwork (light and dark) from the Uptime mark.

The PNGs are committed under `.scripts/assets/installer/`, so a normal build needs nothing
from here. Run it again after the mark or the palette changes:

    uv run python .scripts/make_installer_art.py
"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ART_DIR = Path(__file__).resolve().parent / "assets" / "installer"

# Welcome / finish panel and header badge, at 100 / 125 / 150 / 200 % display scaling.
PANEL_SIZES = [(164, 314), (192, 386), (246, 459), (328, 604)]
BADGE_SIZES = [(55, 55), (64, 68), (83, 80), (110, 106)]

# Same palette as the loading screen and the app itself.
THEMES = {
    "light": {"bg": (243, 245, 248), "accent": (5, 150, 105), "fg": (20, 23, 31), "muted": (93, 101, 119)},
    "dark": {"bg": (10, 11, 14), "accent": (52, 211, 153), "fg": (241, 243, 247), "muted": (144, 150, 166)},
}

SUPERSAMPLE = 4
FONT_BOLD = "C:/Windows/Fonts/segoeuib.ttf"
FONT_REGULAR = "C:/Windows/Fonts/segoeui.ttf"


def draw_mark(canvas: Image.Image, center: tuple[float, float], size: float, color: tuple[int, int, int]) -> None:
    """The logo (a 270-degree ring with round ends and a dot), drawn on a 256 unit grid."""
    unit = size / 256
    cx, cy = center
    left, top = cx - size / 2, cy - size / 2

    def at(x: float, y: float) -> tuple[float, float]:
        return left + x * unit, top + y * unit

    def disc(x: float, y: float, r: float) -> tuple[float, float, float, float]:
        px, py = at(x, y)
        return px - r * unit, py - r * unit, px + r * unit, py + r * unit

    draw = ImageDraw.Draw(canvas)
    draw.arc(disc(128, 128, 96), start=0, end=270, fill=color, width=round(36 * unit))
    draw.ellipse(disc(206, 128, 18), fill=color)  # round end, right
    draw.ellipse(disc(128, 50, 18), fill=color)  # round end, top
    draw.ellipse(disc(183.15, 72.85, 24), fill=color)  # the dot


def font(path: str, size: float) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    try:
        return ImageFont.truetype(path, round(size))
    except OSError:
        return ImageFont.load_default()


def centered_text(
    canvas: Image.Image, text: str, center_x: float, top: float, face: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    color: tuple[int, int, int],
) -> None:
    draw = ImageDraw.Draw(canvas)
    width = draw.textlength(text, font=face)
    draw.text((center_x - width / 2, top), text, font=face, fill=color)


def render_panel(width: int, height: int, theme: str) -> Image.Image:
    colors = THEMES[theme]
    scale = SUPERSAMPLE
    w, h = width * scale, height * scale
    unit = w / 164  # layout is designed at 164 px wide

    canvas = Image.new("RGB", (w, h), colors["bg"])
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    glow_draw = ImageDraw.Draw(glow)
    radius = 70 * unit
    for step in range(24, 0, -1):  # soft halo behind the mark
        r = radius * step / 24
        alpha = round(26 * (1 - step / 24) ** 2)
        glow_draw.ellipse((w / 2 - r, h * 0.36 - r, w / 2 + r, h * 0.36 + r), fill=(*colors["accent"], alpha))
    canvas.paste(glow, (0, 0), glow)

    draw_mark(canvas, (w / 2, h * 0.36), 76 * unit, colors["accent"])
    centered_text(canvas, "Uptime", w / 2, h * 0.36 + 52 * unit, font(FONT_BOLD, 24 * unit), colors["fg"])
    centered_text(
        canvas, "Your projects, watched.", w / 2, h * 0.36 + 86 * unit, font(FONT_REGULAR, 10.5 * unit), colors["muted"]
    )
    return canvas.resize((width, height), Image.Resampling.LANCZOS)


def render_badge(width: int, height: int, theme: str) -> Image.Image:
    scale = SUPERSAMPLE
    canvas = Image.new("RGBA", (width * scale, height * scale), (0, 0, 0, 0))
    size = min(width, height) * 0.78 * scale
    draw_mark(canvas, (width * scale / 2, height * scale / 2), size, THEMES[theme]["accent"])
    return canvas.resize((width, height), Image.Resampling.LANCZOS)


def main() -> None:
    ART_DIR.mkdir(parents=True, exist_ok=True)
    for theme in THEMES:
        for width, height in PANEL_SIZES:
            render_panel(width, height, theme).save(ART_DIR / f"panel-{theme}-{width}x{height}.png", optimize=True)
        for width, height in BADGE_SIZES:
            render_badge(width, height, theme).save(ART_DIR / f"badge-{theme}-{width}x{height}.png", optimize=True)
    print(f"Wrote {len(list(ART_DIR.glob('*.png')))} images to {ART_DIR}")


if __name__ == "__main__":
    main()
