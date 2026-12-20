"""End-to-end checks on tiny generated files."""
import pytest
from PIL import Image
from pypdf import PdfReader

from convertbubble import ConversionError, convert


def test_pdf_to_txt(sample_pdf):
    out = convert(sample_pdf, "txt")
    assert out == sample_pdf.with_suffix(".txt")
    assert "Sample page 3" in out.read_text(encoding="utf-8")


def test_never_overwrites(sample_pdf):
    first = convert(sample_pdf, "txt")
    first.write_text("my edits")
    second = convert(sample_pdf, "txt")
    assert second.name == "report (1).txt"
    assert first.read_text() == "my edits"


def test_pdf_to_long_png(sample_pdf):
    with Image.open(convert(sample_pdf, "png")) as im:
        assert im.height > im.width * 3  # three pages stacked


def test_pdf_to_png_pages(sample_pdf):
    out = convert(sample_pdf, "png-pages")
    assert out.is_dir() and out.name == "report png pages"
    assert len(list(out.glob("*.png"))) == 3


def test_split_pdf(sample_pdf):
    out = convert(sample_pdf, "split")
    files = sorted(out.glob("*.pdf"))
    assert len(files) == 3
    assert all(len(PdfReader(f).pages) == 1 for f in files)


def test_png_to_jpg_flattens_transparency(sample_png):
    with Image.open(convert(sample_png, "jpg")) as im:
        assert im.format == "JPEG" and im.mode == "RGB"


def test_png_to_pdf(sample_png):
    assert len(PdfReader(convert(sample_png, "pdf")).pages) == 1


def test_broken_file_leaves_nothing_behind(tmp_path):
    bad = tmp_path / "broken.pdf"
    bad.write_bytes(b"not really a pdf")
    with pytest.raises(ConversionError) as err:
        convert(bad, "txt")
    assert str(tmp_path) not in str(err.value)       # no paths in messages
    assert sorted(p.name for p in tmp_path.iterdir()) == ["broken.pdf"]


def test_out_dir_is_created_and_used(sample_pdf, tmp_path):
    out_dir = tmp_path / "Converted" / "nested"
    out = convert(sample_pdf, "txt", out_dir)
    assert out == out_dir / "report.txt"
    assert not sample_pdf.with_suffix(".txt").exists()   # nothing next to the original
    assert convert(sample_pdf, "split", out_dir).parent == out_dir


def test_out_dir_that_cannot_be_made_is_friendly(sample_pdf, tmp_path):
    blocker = tmp_path / "afile"
    blocker.write_text("I am a file, not a folder")
    with pytest.raises(ConversionError, match="output folder") as err:
        convert(sample_pdf, "txt", blocker / "sub")
    assert str(tmp_path) not in str(err.value)
