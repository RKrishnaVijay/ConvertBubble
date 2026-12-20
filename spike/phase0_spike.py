"""Phase 0 feasibility spike: PDF -> PNG pages, long image, TXT, merge, split.

Everything runs locally; nothing touches the network.

Usage:
    py -3.10 spike/phase0_spike.py              # uses a generated sample PDF
    py -3.10 spike/phase0_spike.py some.pdf     # uses your own PDF
Outputs go to spike/out/ (created if missing).
"""
import sys
import time
from pathlib import Path

import pypdfium2 as pdfium          # rendering + text (BSD-3 / Apache-2.0)
from pypdf import PdfReader, PdfWriter  # merge / split (BSD-3)
from PIL import Image               # stitching (MIT-CMU)

OUT = Path(__file__).parent / "out"
SCALE = 150 / 72  # render at 150 DPI (PDF units are 1/72 inch)


def make_sample_pdf(path: Path, pages: int = 5) -> None:
    """Write a tiny multi-page text PDF by hand, so the spike needs no extra library."""
    objs = []  # PDF objects, numbered from 1
    font_id, pages_id = 1, 2
    objs.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    objs.append(b"")  # Pages object placeholder, filled in below
    kids = []
    for n in range(1, pages + 1):
        text = f"BT /F1 28 Tf 72 700 Td (ConvertBubble sample page {n}) Tj ET".encode()
        objs.append(b"<< /Length %d >>\nstream\n" % len(text) + text + b"\nendstream")
        content_id = len(objs)
        objs.append(
            b"<< /Type /Page /Parent %d 0 R /MediaBox [0 0 612 792] "
            b"/Resources << /Font << /F1 %d 0 R >> >> /Contents %d 0 R >>"
            % (pages_id, font_id, content_id)
        )
        kids.append(len(objs))
    objs[pages_id - 1] = b"<< /Type /Pages /Kids [%s] /Count %d >>" % (
        b" ".join(b"%d 0 R" % k for k in kids), len(kids))
    objs.append(b"<< /Type /Catalog /Pages %d 0 R >>" % pages_id)
    root_id = len(objs)

    data, offsets = bytearray(b"%PDF-1.4\n"), []
    for i, body in enumerate(objs, start=1):
        offsets.append(len(data))
        data += b"%d 0 obj\n" % i + body + b"\nendobj\n"
    xref = len(data)
    data += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
    data += b"".join(b"%010d 00000 n \n" % o for o in offsets)
    data += b"trailer\n<< /Size %d /Root %d 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (
        len(objs) + 1, root_id, xref)
    path.write_bytes(bytes(data))


def timed(label, results):
    """Decorator-ish helper: run fn, store elapsed ms under label."""
    def wrap(fn):
        t0 = time.perf_counter()
        value = fn()
        results[label] = (time.perf_counter() - t0) * 1000
        return value
    return wrap


def to_png_pages(src: Path) -> list[Path]:
    pdf = pdfium.PdfDocument(src)
    paths = []
    for i in range(len(pdf)):
        img = pdf[i].render(scale=SCALE).to_pil()
        p = OUT / f"{src.stem}_page{i + 1}.png"
        img.save(p)
        paths.append(p)
    pdf.close()
    return paths


def to_long_image(src: Path) -> Path:
    """Render every page and stack them vertically into one PNG."""
    pdf = pdfium.PdfDocument(src)
    images = [pdf[i].render(scale=SCALE).to_pil() for i in range(len(pdf))]
    pdf.close()
    width = max(im.width for im in images)
    canvas = Image.new("RGB", (width, sum(im.height for im in images)), "white")
    y = 0
    for im in images:
        canvas.paste(im, ((width - im.width) // 2, y))  # centre narrower pages
        y += im.height
    out = OUT / f"{src.stem}_long.png"
    canvas.save(out)
    return out


def to_txt(src: Path) -> Path:
    pdf = pdfium.PdfDocument(src)
    parts = []
    for i in range(len(pdf)):
        textpage = pdf[i].get_textpage()
        parts.append(textpage.get_text_range())
        textpage.close()
    pdf.close()
    out = OUT / f"{src.stem}.txt"
    out.write_text("\n\f\n".join(parts), encoding="utf-8")  # form feed between pages
    return out


def merge(sources: list[Path]) -> Path:
    writer = PdfWriter()
    for s in sources:
        writer.append(str(s))
    out = OUT / "merged.pdf"
    with open(out, "wb") as f:
        writer.write(f)
    return out


def split(src: Path) -> list[Path]:
    """One output PDF per page."""
    reader = PdfReader(str(src))
    paths = []
    for i, page in enumerate(reader.pages, start=1):
        writer = PdfWriter()
        writer.add_page(page)
        p = OUT / f"{src.stem}_split{i}.pdf"
        with open(p, "wb") as f:
            writer.write(f)
        paths.append(p)
    return paths


def main() -> None:
    OUT.mkdir(exist_ok=True)
    if len(sys.argv) > 1:
        src = Path(sys.argv[1])
    else:
        src = OUT / "sample.pdf"
        make_sample_pdf(src)

    pages = len(PdfReader(str(src)).pages)
    print(f"Input: {src.name} ({pages} pages, {src.stat().st_size // 1024} KB)")

    t = {}
    pngs = timed("PNG pages", t)(lambda: to_png_pages(src))
    long_img = timed("Long image", t)(lambda: to_long_image(src))
    txt = timed("TXT export", t)(lambda: to_txt(src))
    merged = timed("Merge (x2)", t)(lambda: merge([src, src]))
    parts = timed("Split", t)(lambda: split(src))

    # Quick sanity checks so the spike fails loudly if something is off.
    assert len(pngs) == pages and len(parts) == pages
    assert len(PdfReader(str(merged)).pages) == pages * 2
    with Image.open(long_img) as im:
        long_size = im.size

    print(f"  PNG pages : {len(pngs)} files")
    print(f"  Long image: {long_img.name} {long_size[0]}x{long_size[1]}px")
    print(f"  TXT       : {txt.name} ({len(txt.read_text(encoding='utf-8'))} chars)")
    print(f"  Merged    : {merged.name} ({pages * 2} pages)")
    print(f"  Split     : {len(parts)} files")
    print("\nTimings (ms):")
    for label, ms in t.items():
        print(f"  {label:<11} {ms:8.1f}")
    print(f"\nOutputs in: {OUT.name}/")


if __name__ == "__main__":
    main()
