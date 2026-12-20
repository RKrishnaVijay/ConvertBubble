"""LibreOffice and Pandoc converters, run against fake programs (neither is
needed to run the tests). Plus a few general convert() checks."""
import shutil
from pathlib import Path

import pytest
from PIL import Image

from convertbubble import ConversionError, convert, engines, options

ALL = {"pillow", "pdf", "libreoffice", "pandoc"}
BUILTIN = {"pillow", "pdf"}


def fake_libreoffice(monkeypatch, sample_pdf, produce=True):
    """Pretend to be soffice: write <outdir>/<stem>.<ext> like the real one does."""
    calls = []

    def run(engine_id, args, timeout=180):
        calls.append((engine_id, args))
        ext = args[args.index("--convert-to") + 1].split(":")[0]
        out_dir = Path(args[args.index("--outdir") + 1])
        src = Path(args[-1])
        if produce:
            out_dir.mkdir(parents=True, exist_ok=True)
            # A real PDF, so a following step (PDF -> PNG) can render it.
            shutil.copy(sample_pdf, out_dir / f"{src.stem}.{ext}")
    monkeypatch.setattr(engines, "run", run)
    return calls


@pytest.fixture
def docx(tmp_path):
    path = tmp_path / "letter.docx"
    path.write_bytes(b"pretend this is Word")
    return path


def test_docx_to_pdf_with_libreoffice(monkeypatch, sample_pdf, docx, tmp_path):
    calls = fake_libreoffice(monkeypatch, sample_pdf)
    out = convert(docx, "pdf", tmp_path / "out", ALL)
    assert out == tmp_path / "out" / "letter.pdf" and out.exists()
    engine, args = calls[0]
    assert engine == "libreoffice" and "--headless" in args
    assert any(a.startswith("-env:UserInstallation=file:") for a in args)  # private profile


def test_docx_to_png_runs_the_two_step_chain(monkeypatch, sample_pdf, docx, tmp_path):
    calls = fake_libreoffice(monkeypatch, sample_pdf)
    out = convert(docx, "png", tmp_path / "out", ALL)
    assert out.name == "letter.png" and len(calls) == 1     # LibreOffice once, then pypdfium2
    with Image.open(out) as im:
        assert im.height > im.width * 3                      # the 3 sample pages stacked


def test_libreoffice_producing_nothing_is_friendly(monkeypatch, sample_pdf, docx, tmp_path):
    fake_libreoffice(monkeypatch, sample_pdf, produce=False)
    with pytest.raises(ConversionError, match="LibreOffice couldn't convert"):
        convert(docx, "pdf", tmp_path / "out", ALL)
    assert list((tmp_path / "out").iterdir()) == []


def test_text_from_libreoffice_is_utf8(monkeypatch, sample_pdf, docx, tmp_path):
    calls = fake_libreoffice(monkeypatch, sample_pdf)
    convert(docx, "txt", tmp_path / "out", {"pdf", "pillow", "libreoffice"})
    args = calls[0][1]
    assert args[args.index("--convert-to") + 1] == "txt:Text (encoded):UTF8"


def test_pandoc_runs_sandboxed(monkeypatch, tmp_path):
    seen = []

    def run(engine_id, args, timeout=180):
        seen.append((engine_id, args))
        Path(args[args.index("-o") + 1]).write_text("<html></html>")
    monkeypatch.setattr(engines, "run", run)
    src = tmp_path / "notes.md"
    src.write_text("# Hello")
    out = convert(src, "html", tmp_path / "out", ALL)
    engine, args = seen[0]
    assert engine == "pandoc" and args[0] == "--sandbox"
    assert args[args.index("-o") + 1] == str(out)


def test_pdf_to_webp_shrinks_very_long_images(long_pdf, tmp_path):
    out = convert(long_pdf, "webp", tmp_path / "out", BUILTIN)
    with Image.open(out) as im:
        assert im.format == "WEBP" and max(im.size) <= 16383


# --- general checks (moved from the old registry tests) --------------------

def test_lookup_ignores_case_and_dots():
    assert options("REPORT.PDF", BUILTIN) == options("pdf", BUILTIN) == options(".pdf", BUILTIN)


def test_unsupported_conversion_is_a_friendly_error(sample_pdf):
    with pytest.raises(ConversionError, match="can't be converted"):
        convert(sample_pdf, "mp3")


def test_missing_file_is_a_friendly_error(tmp_path):
    with pytest.raises(ConversionError, match="can't be found"):
        convert(tmp_path / "gone.pdf", "txt")
