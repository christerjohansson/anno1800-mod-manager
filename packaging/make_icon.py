"""Ritar appikonen: ett mässingskugghjul på en valnötsbricka.

Kräver Pillow:  .venv\\Scripts\\python.exe -m pip install pillow
Kör:            .venv\\Scripts\\python.exe packaging\\make_icon.py

Skriver:
  frontend\\icon.png      (512x512, fönsterikonen i skrivbordsappen)
  packaging\\icon.png     (512x512, till dokumentationen)
  packaging\\icon.ico     (16–256 px, exe-filens och installationens ikon)
"""

from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
PACKAGING = ROOT / "packaging"
FRONTEND = ROOT / "frontend"

GOLD_TOP = (250, 228, 172)
GOLD_MID = (206, 166, 96)
GOLD_BOTTOM = (122, 88, 44)
WOOD_INNER = (58, 41, 27)
WOOD_OUTER = (22, 15, 10)


def vertical_gradient(size: int, top: tuple[int, int, int], mid: tuple[int, int, int], bottom: tuple[int, int, int]) -> Image.Image:
    img = Image.new("RGB", (size, size))
    pixels = img.load()

    def lerp(a: tuple[int, int, int], b: tuple[int, int, int], t: float) -> tuple[int, int, int]:
        return (round(a[0] + (b[0] - a[0]) * t), round(a[1] + (b[1] - a[1]) * t), round(a[2] + (b[2] - a[2]) * t))

    for y in range(size):
        t = y / max(1, size - 1)
        color = lerp(top, mid, t / 0.5) if t < 0.5 else lerp(mid, bottom, (t - 0.5) / 0.5)
        for x in range(size):
            pixels[x, y] = color
    return img


def gear_polygon(cx: float, cy: float, teeth: int, r_root: float, r_tip: float, tooth: float = 0.34, gap: float = 0.56) -> list[tuple[float, float]]:
    points: list[tuple[float, float]] = []
    step = 2 * math.pi / teeth
    for i in range(teeth):
        center = i * step - math.pi / 2
        for radius, offset in ((r_root, -gap / 2), (r_tip, -tooth / 2), (r_tip, tooth / 2), (r_root, gap / 2)):
            angle = center + offset * step
            points.append((cx + radius * math.cos(angle), cy + radius * math.sin(angle)))
    return points


def make_emblem(size: int = 512, sup: int = 4) -> Image.Image:
    """Returnerar emblemet som RGBA-bild i storleken size x size."""
    s = size * sup
    k = s / 512.0
    gradient = vertical_gradient(s, GOLD_TOP, GOLD_MID, GOLD_BOTTOM)
    wood = vertical_gradient(s, WOOD_INNER, (40, 28, 19), WOOD_OUTER)
    canvas = Image.new("RGBA", (s, s), (0, 0, 0, 0))

    def mask_from(draw_fn) -> Image.Image:
        mask = Image.new("L", (s, s), 0)
        draw_fn(ImageDraw.Draw(mask))
        return mask

    def paste(color_img: Image.Image, mask: Image.Image) -> None:
        layer = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        layer.paste(color_img, (0, 0), mask)
        canvas.alpha_composite(layer)

    cx = cy = s / 2

    def disc(radius: int):
        return lambda d: d.ellipse([cx - radius * k, cy - radius * k, cx + radius * k, cy + radius * k], fill=255)

    def ring(outer: int, inner: int):
        return lambda d: (d.ellipse([cx - outer * k, cy - outer * k, cx + outer * k, cy + outer * k], fill=255),
                          d.ellipse([cx - inner * k, cy - inner * k, cx + inner * k, cy + inner * k], fill=0))

    # 1. Valnötsbricka med mässingskant
    paste(wood, mask_from(disc(250)))
    paste(gradient, mask_from(ring(250, 232)))
    # inre tunn mässingslinje
    paste(gradient, mask_from(ring(222, 216)))

    # 2. Kugghjulet
    gear_mask = Image.new("L", (s, s), 0)
    points = gear_polygon(cx, cy, 10, 150 * k, 186 * k)
    ImageDraw.Draw(gear_mask).polygon(points, fill=255)
    # skugga under kugghjulet
    shadow = gear_mask.filter(__import__("PIL.ImageFilter", fromlist=["GaussianBlur"]).GaussianBlur(6 * k))
    shadow_layer = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    shadow_layer.paste(Image.new("RGB", (s, s), (0, 0, 0)), (int(3 * k), int(5 * k)), shadow)
    shadow_layer.putalpha(shadow_layer.getchannel("A").point(lambda v: int(v * 0.55)))
    canvas.alpha_composite(shadow_layer)
    paste(gradient, gear_mask)

    # 3. Mörk urgröpning, inre mässingsring och nav
    paste(wood, mask_from(disc(96)))
    paste(gradient, mask_from(ring(96, 82)))
    paste(gradient, mask_from(disc(34)))
    paste(wood, mask_from(disc(12)))

    return canvas.resize((size, size), Image.LANCZOS)


def main() -> int:
    FRONTEND.mkdir(parents=True, exist_ok=True)
    PACKAGING.mkdir(parents=True, exist_ok=True)
    emblem = make_emblem(512)
    emblem.save(FRONTEND / "icon.png")
    emblem.save(PACKAGING / "icon.png")
    emblem.save(PACKAGING / "icon.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print("skrev", FRONTEND / "icon.png")
    print("skrev", PACKAGING / "icon.png")
    print("skrev", PACKAGING / "icon.ico")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
