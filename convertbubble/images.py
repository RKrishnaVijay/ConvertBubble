"""Image converters (Pillow): PNG, JPG, WEBP, BMP, TIFF, and image to PDF."""
from pathlib import Path

from PIL import Image

from .graph import converter

# format id -> Pillow's name for it
PILLOW = {"png": "PNG", "jpg": "JPEG", "webp": "WEBP", "bmp": "BMP", "tiff": "TIFF"}
LOSSY = {"jpg", "webp"}      # these re-encode with some quality loss
NO_ALPHA = {"jpg", "pdf"}    # these can't keep transparency
WEBP_MAX = 16383             # WebP can't store a side longer than this


def _flatten(im: Image.Image) -> Image.Image:
    """Put a transparent image on a white background."""
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        bg = Image.new("RGB", im.size, "white")
        bg.paste(im, mask=im.getchannel("A"))
        return bg
    return im.convert("RGB")


def convert_image(src: Path, dest: Path) -> None:
    """Convert to whatever format dest's extension says."""
    target = dest.suffix.lstrip(".").lower()
    with Image.open(src) as im:
        out = _flatten(im) if target in NO_ALPHA else im
        if target == "webp" and max(out.size) > WEBP_MAX:
            out = out.copy()
            out.thumbnail((WEBP_MAX, WEBP_MAX))   # e.g. a long image from a PDF
        if target == "pdf":
            out.save(dest, format="PDF")
        elif target in LOSSY:
            out.save(dest, format=PILLOW[target], quality=90)
        else:
            out.save(dest, format=PILLOW[target])


# Register every image format -> every other one.
NOTES = {"jpg": "Re-encoded at quality 90",
         "webp": "Re-encoded at quality 90; shrunk if taller than 16,383 px"}
for _dst in PILLOW:
    _srcs = [s for s in PILLOW if s != _dst]
    converter(_srcs, _dst, "pillow", lossy=_dst in LOSSY, note=NOTES.get(_dst, ""))(convert_image)

# Image -> PDF never continues further (an image PDF has no text to extract).
converter(list(PILLOW), "pdf", "pillow", lossy=True, chainable=False,
          note="Image placed on one page, stored as JPEG")(convert_image)
