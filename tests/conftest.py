"""Shared fixtures: tiny sample files generated in a temp folder (no real user files)."""
import pytest
from PIL import Image


def _write_sample_pdf(path, pages):
    """Hand-written multi-page text PDF (same idea as the Phase 0 spike)."""
    objs = [b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>", b""]
    kids = []
    for n in range(1, pages + 1):
        text = f"BT /F1 24 Tf 72 700 Td (Sample page {n}) Tj ET".encode()
        objs.append(b"<< /Length %d >>\nstream\n" % len(text) + text + b"\nendstream")
        objs.append(b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
                    b"/Resources << /Font << /F1 1 0 R >> >> /Contents %d 0 R >>" % len(objs))
        kids.append(len(objs))
    objs[1] = b"<< /Type /Pages /Kids [%s] /Count %d >>" % (
        b" ".join(b"%d 0 R" % k for k in kids), len(kids))
    objs.append(b"<< /Type /Catalog /Pages 2 0 R >>")

    data, offsets = bytearray(b"%PDF-1.4\n"), []
    for i, body in enumerate(objs, start=1):
        offsets.append(len(data))
        data += b"%d 0 obj\n" % i + body + b"\nendobj\n"
    xref = len(data)
    data += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
    data += b"".join(b"%010d 00000 n \n" % o for o in offsets)
    data += b"trailer\n<< /Size %d /Root %d 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (
        len(objs) + 1, len(objs), xref)
    path.write_bytes(bytes(data))


@pytest.fixture
def sample_pdf(tmp_path):
    path = tmp_path / "report.pdf"
    _write_sample_pdf(path, pages=3)
    return path


@pytest.fixture
def sample_png(tmp_path):
    path = tmp_path / "picture.png"
    Image.new("RGBA", (40, 30), (200, 0, 200, 128)).save(path)  # semi-transparent
    return path


@pytest.fixture
def long_pdf(tmp_path):
    """12 pages: its long image is taller than WebP allows."""
    path = tmp_path / "long.pdf"
    _write_sample_pdf(path, pages=12)
    return path
