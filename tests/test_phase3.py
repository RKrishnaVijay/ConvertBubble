"""Phase 3: PDF -> DOCX (pdf2docx) and DOCX -> PDF (LibreOffice or Word)."""
from pathlib import Path

import pytest

from convertbubble import ConversionError, convert, engines
from convertbubble.graph import find_path
from convertbubble.menu import items_for

BUILTIN = {"pillow", "pdf"}


def engines_used(src, dst, available):
    return [e.engine for e in find_path(src, dst, available) or []]


def test_docx_to_pdf_prefers_libreoffice_then_word():
    assert engines_used("docx", "pdf", BUILTIN | {"libreoffice", "word"}) == ["libreoffice"]
    assert engines_used("docx", "pdf", BUILTIN | {"word"}) == ["word"]
    assert engines_used("odt", "pdf", BUILTIN | {"word"}) == []   # Word isn't used for ODT


def test_pdf_to_docx_needs_pdf2docx():
    assert engines_used("pdf", "docx", BUILTIN) == []
    assert engines_used("pdf", "docx", BUILTIN | {"pdf2docx"}) == ["pdf2docx"]
    docx = {i.id: i for i in items_for([Path("a.pdf")], BUILTIN)}["docx"]
    assert not docx.enabled and "pdf2docx" in docx.note


def test_pdf_to_markdown_chains_through_docx():
    assert engines_used("pdf", "md", BUILTIN | {"pdf2docx", "pandoc"}) == ["pdf2docx", "pandoc"]


def test_word_runs_hidden_with_macros_off(monkeypatch, tmp_path):
    seen = {}

    def run(engine_id, args, timeout=180, env=None):
        seen.update(engine=engine_id, args=args, env=env)
        Path(env["CB_DEST"]).write_bytes(b"%PDF-1.4 fake")
    monkeypatch.setattr(engines, "run", run)
    src = tmp_path / "letter.docx"
    src.write_bytes(b"pretend")
    out = convert(src, "pdf", tmp_path / "out", BUILTIN | {"word"})
    assert out == tmp_path / "out" / "letter.pdf" and out.exists()
    script = seen["args"][seen["args"].index("-Command") + 1]
    assert seen["engine"] == "word" and "-NonInteractive" in seen["args"]
    assert "AutomationSecurity = 3" in script and "DisplayAlerts = 0" in script
    assert Path(seen["env"]["CB_SRC"]).is_absolute() and str(src) not in script  # paths via env only


def test_word_failure_is_friendly(monkeypatch, tmp_path):
    def run(engine_id, args, timeout=180, env=None):
        raise ConversionError("Microsoft Word couldn't convert this file.")
    monkeypatch.setattr(engines, "run", run)
    src = tmp_path / "letter.docx"
    src.write_bytes(b"pretend")
    with pytest.raises(ConversionError, match="Word couldn't convert"):
        convert(src, "pdf", tmp_path / "out", BUILTIN | {"word"})
    assert list((tmp_path / "out").iterdir()) == []


def test_real_pdf_to_docx_and_no_paths_printed(sample_pdf, tmp_path, capfd):
    pytest.importorskip("pdf2docx")
    import docx
    out = convert(sample_pdf, "docx", tmp_path / "out", BUILTIN | {"pdf2docx"})
    text = " ".join(p.text for p in docx.Document(out).paragraphs)
    assert "Sample page 1" in text and "Sample page 3" in text
    printed = capfd.readouterr()
    assert str(tmp_path) not in printed.out + printed.err   # pdf2docx's path logging is silenced
