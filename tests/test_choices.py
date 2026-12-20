"""The menu model (categories, greyed items, lossy marks) and merging."""
import shutil
from pathlib import Path

import pytest
from pypdf import PdfReader

from convertbubble import MERGE, ConversionError, merge
from convertbubble.menu import build_menu, items_for
from convertbubble.ui.worker import _summary

ALL = {"pillow", "pdf", "libreoffice", "pandoc"}
BUILTIN = {"pillow", "pdf"}


def ids(items):
    return [i.id for i in items]


def test_pdf_top_ring_has_categories():
    top = build_menu([Path("a.pdf")], BUILTIN)
    assert [i.label for i in top] == ["Images", "Documents", "PDF tools"]
    assert ids(top[1].children) == ["docx", "odt", "txt", "md", "html"]   # via DOCX
    assert not top[1].children[0].enabled                # DOCX needs pdf2docx
    images = top[0].children
    assert ids(images) == ["png", "jpg", "webp", "bmp", "tiff"]
    assert images[0].label == "Long image" and images[0].subtitle == "PNG"
    assert images[1].subtitle == "via PNG" and images[1].lossy
    assert ids(top[2].children) == ["png-pages", "split"]


def test_one_category_skips_the_first_ring(monkeypatch):
    import convertbubble.menu as menu
    from convertbubble.menu import MenuItem
    docs = [MenuItem("pdf", "PDF"), MenuItem("txt", "TXT")]
    monkeypatch.setattr(menu, "items_for", lambda paths, available: docs)
    assert build_menu([Path("a.x")], ALL) == docs


def test_missing_engine_items_are_greyed_with_a_hint():
    docs = {i.id: i for i in items_for([Path("a.docx")], BUILTIN)}
    assert not docs["pdf"].enabled
    assert docs["pdf"].subtitle == "Needs LibreOffice"
    assert docs["pdf"].note == "Install LibreOffice to enable"
    top = build_menu([Path("a.docx")], BUILTIN)
    assert all(not c.enabled for c in top)              # every category is greyed
    assert "0 of" in top[0].subtitle


def test_installed_engines_enable_chains():
    items = {i.id: i for i in items_for([Path("a.docx")], ALL)}
    assert items["pdf"].enabled and not items["pdf"].lossy
    assert items["png"].enabled and items["png"].subtitle == "PNG via PDF"
    assert items["split"].subtitle == "via PDF"


def test_several_pdfs_add_merge_to_pdf_tools():
    top = build_menu([Path("a.pdf"), Path("b.PDF")], BUILTIN)
    tools = next(i for i in top if i.label == "PDF tools")
    assert ids(tools.children)[-1] == MERGE


def test_mixed_files_share_only_common_targets():
    assert ids(items_for([Path("a.png"), Path("b.jpg")], BUILTIN)) == ["webp", "bmp", "tiff", "pdf"]
    assert items_for([Path("a.pdf"), Path("b.zip")], BUILTIN) == []
    assert items_for([], BUILTIN) == []


def test_unknown_type_has_no_menu():
    assert build_menu([Path("a.zip")], ALL) == []


def test_merge_keeps_order_and_never_overwrites(sample_pdf, tmp_path):
    other = tmp_path / "other.pdf"
    shutil.copy(sample_pdf, other)
    out = merge([sample_pdf, other])
    assert out.name == "report merged.pdf"
    assert len(PdfReader(out).pages) == 6
    assert merge([sample_pdf, other]).name == "report merged (1).pdf"


def test_merge_bad_file_is_friendly(sample_pdf, tmp_path):
    bad = tmp_path / "bad.pdf"
    bad.write_bytes(b"nope")
    with pytest.raises(ConversionError, match="couldn't be merged"):
        merge([sample_pdf, bad])
    assert not (tmp_path / "report merged.pdf").exists()


def test_merge_into_out_dir(sample_pdf, tmp_path):
    out_dir = tmp_path / "Converted"
    assert merge([sample_pdf, sample_pdf], out_dir) == out_dir / "report merged.pdf"


def test_summary_messages_use_names_not_paths():
    out = Path("C:/Users/someone/Documents/report.txt")
    ok, msg, last = _summary(1, [out], [])
    assert ok and msg == "Saved report.txt" and "someone" not in msg
    assert _summary(3, [out] * 3, []) == (True, "Converted 3 files", out)
    assert _summary(1, [], ["Oops."]) == (False, "Oops.", None)
    ok, msg, _ = _summary(3, [out, out], ["Oops."])
    assert not ok and msg == "Converted 2 of 3 files. Oops."
