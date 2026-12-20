"""Draw the bubble icon (dark circle, soft white rings) as a multi-size .ico."""
from pathlib import Path

from PIL import Image, ImageDraw

OUT = Path(__file__).with_name("convertbubble.ico")


def draw(size: int) -> Image.Image:
    big = size * 4                       # draw large, then shrink: smooth edges
    im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c, r = big / 2, big / 2 - big * 0.02
    d.ellipse((c - r, c - r, c + r, c + r), fill=(28, 28, 30, 235))
    for frac, alpha in ((0.62, 60), (0.48, 115), (0.34, 240)):
        rr = r * frac
        layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ImageDraw.Draw(layer).ellipse((c - rr, c - rr, c + rr, c + rr), fill=(255, 255, 255, alpha))
        im = Image.alpha_composite(im, layer)
    return im.resize((size, size), Image.LANCZOS)


if __name__ == "__main__":
    draw(256).save(OUT, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print(f"Wrote {OUT.name}")
