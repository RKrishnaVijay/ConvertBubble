"""Engine detection, using fake engines and fake file systems."""
import pytest

from convertbubble import engines
from convertbubble.engines import Engine, find_program
from convertbubble.errors import ConversionError


@pytest.fixture(autouse=True)
def restore_detection():
    yield
    engines.detect()   # put the real result back for other tests


def test_find_program_prefers_path_then_folders():
    on_path = {"pandoc": "X:/bin/pandoc"}
    assert find_program(["pandoc"], [], which=on_path.get, isfile=lambda p: False) == "X:/bin/pandoc"
    files = {"X:/LO/program/soffice.com"}
    found = find_program(["soffice.com"], [None, "X:/nope", "X:/LO/program"],
                         which=lambda n: None, isfile=lambda p: p.replace("\\", "/") in files)
    assert found.replace("\\", "/") == "X:/LO/program/soffice.com"
    assert find_program(["soffice.com"], ["X:/nope"], which=lambda n: None,
                        isfile=lambda p: False) is None


def test_detect_with_fake_engines_records_result():
    fake = [Engine("here", "Here", lambda: "X:/here.exe"), Engine("gone", "Gone", lambda: None)]
    assert engines.detect(fake) == {"here": "X:/here.exe", "gone": None}
    assert engines.available() == {"here"}
    assert engines.location("here") == "X:/here.exe"
    assert engines.summary() == {"here": True, "gone": False}   # yes/no only, no paths


def test_override_path_wins_if_the_file_exists():
    fake = [Engine("lo", "LO", lambda: None)]
    assert engines.detect(fake, {"lo": "D:/Portable/soffice.com"}, isfile=lambda p: True) \
        == {"lo": "D:/Portable/soffice.com"}
    assert engines.detect(fake, {"lo": "D:/missing"}, isfile=lambda p: False) == {"lo": None}


def test_builtin_python_engines_are_found():
    found = engines.detect()
    assert found["pillow"] == "built in" and found["pdf"] == "built in"


def test_running_a_missing_engine_is_friendly():
    engines.detect([Engine("pandoc", "Pandoc", lambda: None)])
    with pytest.raises(ConversionError, match="Install Pandoc to enable"):
        engines.run("pandoc", ["--version"])


def test_failed_engine_hides_its_output(monkeypatch):
    engines.detect([Engine("pandoc", "Pandoc", lambda: "X:/pandoc.exe")])

    class Done:
        returncode = 1
    seen = {}
    monkeypatch.setattr(engines.subprocess, "run",
                        lambda cmd, **kw: seen.setdefault("cmd", cmd) and Done())
    with pytest.raises(ConversionError) as err:
        engines.run("pandoc", ["--sandbox", "C:/Users/someone/a.md"])
    assert "someone" not in str(err.value)
    assert seen["cmd"][:2] == ["X:/pandoc.exe", "--sandbox"]
