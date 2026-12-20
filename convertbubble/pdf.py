"""PDF converters (pypdfium2 for rendering and text, pypdf for page operations)."""
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image
from pypdf import PdfReader, PdfWriter

from .graph import converter

DPI = 150
SCALE = DPI / 72            # PDF sizes are in points (1/72 inch)
MAX_LONG_HEIGHT = 30_000    # px; taller images break viewers and JPEG


@converter(["pdf"], "txt", "pdf", lossy=True, note="Text only; layout and images dropped",
           chainable=False)
def pdf_to_txt(src: Path, dest: Path) -> None:
    pdf = pdfium.PdfDocument(src)
    try:
        parts = []
        for page in pdf:
            textpage = page.get_textpage()
            parts.append(textpage.get_text_range())
            textpage.close()
    finally:
        pdf.close()
    dest.write_text("\n\f\n".join(parts), encoding="utf-8")  # form feed between pages


@converter(["pdf"], "png", "pdf", label="Long image", lossy=True,
           note="All pages stacked, rendered at 150 DPI")
def pdf_to_long_png(src: Path, dest: Path) -> None:
    """All pages stacked top to bottom in one PNG."""
    pdf = pdfium.PdfDocument(src)
    try:
        # Shrink the render scale if the stack would be too tall.
        total_pts = sum(pdf[i].get_size()[1] for i in range(len(pdf)))
        scale = min(SCALE, MAX_LONG_HEIGHT / total_pts)
        images = [page.render(scale=scale).to_pil() for page in pdf]
    finally:
        pdf.close()
    width = max(im.width for im in images)
    canvas = Image.new("RGB", (width, sum(im.height for im in images)), "white")
    y = 0
    for im in images:
        canvas.paste(im, ((width - im.width) // 2, y))  # centre narrower pages
        y += im.height
    canvas.save(dest)


@converter(["pdf"], "png-pages", "pdf", lossy=True, note="One PNG per page at 150 DPI")
def pdf_to_png_pages(src: Path, dest: Path) -> None:
    """One PNG per page, in a new folder."""
    dest.mkdir()
    pdf = pdfium.PdfDocument(src)
    try:
        for i, page in enumerate(pdf, start=1):
            page.render(scale=SCALE).to_pil().save(dest / f"page {i:03d}.png")
    finally:
        pdf.close()


@converter(["pdf"], "split", "pdf", note="One PDF per page, nothing lost")
def split_pdf(src: Path, dest: Path) -> None:
    """One single-page PDF per page, in a new folder."""
    dest.mkdir()
    reader = PdfReader(src)
    for i, page in enumerate(reader.pages, start=1):
        writer = PdfWriter()
        writer.add_page(page)
        with open(dest / f"page {i:03d}.pdf", "wb") as f:
            writer.write(f)


def merge_pdfs(sources: list[Path], dest: Path) -> None:
    """Join several PDFs into dest. Not in the registry: it takes many inputs."""
    writer = PdfWriter()
    for s in sources:
        writer.append(s)
    with open(dest, "wb") as f:
        writer.write(f)
