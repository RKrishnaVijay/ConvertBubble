"""The conversion graph: path finding, chains, lossy marking, missing engines."""
from pathlib import Path

import pytest

import convertbubble.converter  # noqa: F401  (fills the graph with the real converters)
from convertbubble import ConversionError, convert
from convertbubble.graph import Edge, all_paths, find_path, node, options

ALL = {"pillow", "pdf", "libreoffice", "pandoc"}
BUILTIN = {"pillow", "pdf"}


def steps(path):
    return [(e.src, e.dst, e.engine) for e in path]


def test_aliases():
    assert node(".JPEG") == "jpg" and node("tif") == "tiff" and node("Markdown") == "md"


def test_direct_conversion_is_one_step():
    assert steps(find_path("png", "jpg", ALL)) == [("png", "jpg", "pillow")]


def test_docx_to_png_chains_through_pdf():
    assert steps(find_path("docx", "png", ALL)) == [
        ("docx", "pdf", "libreoffice"), ("pdf", "png", "pdf")]


def test_markdown_to_pdf_uses_pandoc_then_libreoffice():
    assert steps(find_path("md", "pdf", ALL)) == [
        ("md", "docx", "pandoc"), ("docx", "pdf", "libreoffice")]


def test_missing_engine_blocks_the_path():
    assert find_path("docx", "png", BUILTIN) is None
    assert find_path("docx", "png", ALL) is not None


def test_image_pdf_is_a_dead_end():
    # png -> pdf -> txt would give an empty text file, so it is never offered.
    assert find_path("png", "txt", ALL) is None
    assert "txt" not in all_paths("png", ALL)


def test_folder_outputs_are_never_intermediate():
    assert all(e.dst != "png-pages" for p in all_paths("docx", ALL).values() for e in p[:-1])


def test_chains_are_capped_at_three_steps():
    assert all(len(p) <= 3 for p in all_paths("md", ALL).values())
    assert find_path("md", "jpg", ALL) is None   # would need md->docx->pdf->png->jpg


def test_options_grey_out_missing_engines_and_mark_lossy():
    by_target = {o.target: o for o in options("docx", BUILTIN)}
    assert not by_target["pdf"].available and by_target["pdf"].missing == ("libreoffice",)
    pdf_opts = {o.target: o for o in options("pdf", BUILTIN)}
    assert pdf_opts["jpg"].available and pdf_opts["jpg"].via == ["png"]
    assert pdf_opts["jpg"].lossy                    # chain with a lossy step
    assert not pdf_opts["split"].lossy


# --- tie-breaking and running chains, on a small fake graph ---------------

def _write(tag):
    def func(src, dest):
        dest.write_text(src.read_text() + tag)
    return func


FAKE = [
    Edge("aaa", "pdf", "fake", _write(">lossy"), lossy=True),
    Edge("aaa", "txt", "fake", _write(">txt")),
    Edge("txt", "pdf", "fake", _write(">pdf")),
    Edge("pdf", "md", "fake", _write(">md")),
]


def test_shortest_path_wins_even_if_lossy():
    assert steps(find_path("aaa", "pdf", {"fake"}, FAKE)) == [("aaa", "pdf", "fake")]


def test_equal_length_prefers_lossless():
    edges = [Edge("aaa", "png", "fake", _write("1"), lossy=True),
             Edge("aaa", "png", "fake", _write("2"))]
    assert not find_path("aaa", "png", {"fake"}, edges)[0].lossy


def test_chain_runs_each_step_and_cleans_up(tmp_path):
    src = tmp_path / "in.aaa"
    src.write_text("start")
    out = convert(src, "md", tmp_path / "out", {"fake"}, FAKE)
    assert out.name == "in.md"
    assert out.read_text() == "start>lossy>md"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["in.aaa", "out"]


def test_failing_middle_step_leaves_nothing(tmp_path):
    def boom(src, dest):
        raise RuntimeError("engine crashed")
    edges = [Edge("aaa", "pdf", "fake", _write("x")), Edge("pdf", "md", "fake", boom)]
    src = tmp_path / "in.aaa"
    src.write_text("start")
    with pytest.raises(ConversionError):
        convert(src, "md", tmp_path / "out", {"fake"}, edges)
    assert list((tmp_path / "out").iterdir()) == []


def test_missing_engine_message_says_what_to_install(tmp_path):
    src = tmp_path / "letter.docx"
    src.write_bytes(b"not used")
    with pytest.raises(ConversionError, match="Install LibreOffice to convert DOCX files to PDF"):
        convert(src, "pdf", tmp_path, BUILTIN)


def test_real_chain_pdf_to_jpg(sample_pdf, tmp_path):
    from PIL import Image
    out = convert(sample_pdf, "jpg", tmp_path / "out", BUILTIN)
    with Image.open(out) as im:
        assert im.format == "JPEG" and im.height > im.width * 3
