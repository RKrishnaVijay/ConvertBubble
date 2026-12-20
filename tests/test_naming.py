from pathlib import Path

from convertbubble.naming import normalize_ext, output_folder, output_path


def test_normalize_ext():
    assert normalize_ext("PDF") == "pdf"
    assert normalize_ext(".Txt") == "txt"
    assert normalize_ext("  png ") == "png"


def test_output_goes_next_to_input(tmp_path):
    src = tmp_path / "report.pdf"
    assert output_path(src, "txt") == tmp_path / "report.txt"


def test_extension_is_normalised(tmp_path):
    assert output_path(tmp_path / "a.pdf", ".TXT").name == "a.txt"


def test_dots_in_name_are_kept(tmp_path):
    assert output_path(tmp_path / "my.report.v2.pdf", "txt").name == "my.report.v2.txt"


def test_existing_file_gets_numeric_suffix(tmp_path):
    (tmp_path / "report.txt").write_text("keep me")
    assert output_path(tmp_path / "report.pdf", "txt").name == "report (1).txt"


def test_suffix_counts_up(tmp_path):
    for name in ["report.txt", "report (1).txt", "report (2).txt"]:
        (tmp_path / name).write_text("x")
    assert output_path(tmp_path / "report.pdf", "txt").name == "report (3).txt"


def test_folder_output_and_clash(tmp_path):
    src = tmp_path / "report.pdf"
    assert output_folder(src, "pages") == tmp_path / "report pages"
    (tmp_path / "report pages").mkdir()
    assert output_folder(src, "pages").name == "report pages (1)"


def test_accepts_plain_strings(tmp_path):
    assert output_path(str(tmp_path / "x.png"), "jpg") == Path(tmp_path / "x.jpg")


def test_output_can_go_to_another_folder(tmp_path):
    out = tmp_path / "converted"
    out.mkdir()
    assert output_path(tmp_path / "report.pdf", "txt", out) == out / "report.txt"
    (out / "report.txt").write_text("x")
    assert output_path(tmp_path / "report.pdf", "txt", out).name == "report (1).txt"
    assert output_folder(tmp_path / "report.pdf", "split", out) == out / "report split"
