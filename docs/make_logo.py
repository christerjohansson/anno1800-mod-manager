"""Ritar README-logotypen docs/logo.png (mässingskugghjul + text).

Kräver Pillow:  .venv\\Scripts\\python.exe -m pip install pillow
Kör:            .venv\\Scripts\\python.exe docs\\make_logo.py
"""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "packaging"))
from make_icon import make_emblem, vertical_gradient  # noqa: E402

FONTS = ROOT / "frontend" / "fonts"
OUT = ROOT / "docs" / "logo.png"

W, H = 1700, 440


def font(name: str, size: int, variation: str | None = None) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(str(FONTS / name), size)
    if variation:
        try:
            f.set_variation_by_name(variation)
        except Exception:  # noqa: BLE001
            pass
    return f


def tracked_text(draw: ImageDraw.ImageDraw, x: float, y: float, text: str, f: ImageFont.FreeTypeFont, fill, tracking: float) -> float:
    for ch in text:
        draw.text((x, y), ch, font=f, fill=fill)
        x += draw.textlength(ch, font=f) + tracking
    return x


def tracked_width(draw: ImageDraw.ImageDraw, text: str, f: ImageFont.FreeTypeFont, tracking: float) -> float:
    return sum(draw.textlength(ch, font=f) + tracking for ch in text) - tracking


def main() -> int:
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gold_line = (201, 164, 92)
    gold_soft = (238, 212, 151)

    f_small = font("Cinzel.ttf", 40)
    f_big = font("Cinzel.ttf", 124)
    f_tag = font("CormorantGaramond-Italic.ttf", 46)

    probe = ImageDraw.Draw(canvas)
    text_w = max(
        tracked_width(probe, "ANNO 1800", f_small, 16),
        probe.textlength("MOD MANAGER", font=f_big),
        probe.textlength("Modprofiler i mässing & ånga", font=f_tag),
    )
    emblem_size = 250
    gap = 54
    total = emblem_size + gap + text_w
    left = (W - total) / 2
    emblem = make_emblem(emblem_size)
    canvas.alpha_composite(emblem, (int(left), (H - emblem_size) // 2))

    tx = left + emblem_size + gap
    # ANNO 1800
    tracked_text(probe, tx + 4, 52, "ANNO 1800", f_small, gold_line, 16)
    # MOD MANAGER med guldig gradient
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).text((tx, 92), "MOD MANAGER", font=f_big, fill=255)
    gradient = vertical_gradient(H, (252, 232, 180), (222, 183, 110), (150, 110, 58)).resize((W, H))
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    layer.paste(gradient, (0, 0), mask)
    canvas.alpha_composite(layer)
    # skugglinje under texten för djup
    shadow_mask = mask.filter(__import__("PIL.ImageFilter", fromlist=["GaussianBlur"]).GaussianBlur(3))
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    shadow.paste(Image.new("RGB", (W, H), (0, 0, 0)), (0, 5), shadow_mask)
    shadow.putalpha(shadow.getchannel("A").point(lambda v: int(v * 0.5)))
    canvas.alpha_composite(shadow)
    canvas.alpha_composite(layer)

    # Linje med diamant
    y_rule = 250
    x_end = tx + text_w
    probe.line([(tx + 4, y_rule), (tx + text_w * 0.5 - 22, y_rule)], fill=gold_line, width=2)
    probe.line([(tx + text_w * 0.5 + 22, y_rule), (x_end, y_rule)], fill=gold_line, width=2)
    cx, cy, r = tx + text_w * 0.5, y_rule, 9
    probe.polygon([(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)], fill=gold_line)

    # Tagline
    probe.text((tx + 2, 282), "Modprofiler i mässing & ånga", font=f_tag, fill=gold_soft)

    canvas.save(OUT)
    print("skrev", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
