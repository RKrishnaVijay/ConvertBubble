"""Find the conversion engines installed on this PC.

Detection only checks that files exist: nothing is run and nothing touches
the network. The result is remembered so the rest of the app can ask
available() and location() without searching again.
"""
import os
import shutil
import subprocess
from dataclasses import dataclass
from importlib.util import find_spec
from typing import Callable

from .errors import ConversionError


@dataclass(frozen=True)
class Engine:
    id: str
    label: str
    find: Callable[[], str | None]   # returns where it is, or None


def find_program(names, folders, which=shutil.which, isfile=os.path.isfile) -> str | None:
    """First of names found on PATH, else in one of folders. None if nowhere."""
    for name in names:
        if which(name):
            return which(name)
    for folder in folders:
        for name in names:
            if folder and isfile(os.path.join(folder, name)):
                return os.path.join(folder, name)
    return None


def _env_path(var, *parts) -> str | None:
    base = os.environ.get(var)
    return os.path.join(base, *parts) if base else None


def _python_modules(*modules) -> Callable[[], str | None]:
    return lambda: "built in" if all(find_spec(m) for m in modules) else None


def _find_word() -> str | None:
    """Microsoft Word, driven through PowerShell. Returns PowerShell's path if
    Word is registered for automation, else None. Reads the registry only."""
    try:
        import winreg
        winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, r"Word.Application\CLSID"))
    except (ImportError, OSError):
        return None
    return find_program(["powershell.exe"], [_env_path("SystemRoot", "System32",
                                                       "WindowsPowerShell", "v1.0")])


ENGINES = [
    Engine("pillow", "Pillow", _python_modules("PIL")),
    Engine("pdf", "pypdfium2 + pypdf", _python_modules("pypdfium2", "pypdf")),
    Engine("libreoffice", "LibreOffice", lambda: find_program(
        ["soffice.com", "soffice.exe", "soffice"],   # .com waits for the conversion
        [_env_path("ProgramFiles", "LibreOffice", "program"),
         _env_path("ProgramFiles(x86)", "LibreOffice", "program"),
         _env_path("LOCALAPPDATA", "Programs", "LibreOffice", "program")])),
    Engine("pandoc", "Pandoc", lambda: find_program(
        ["pandoc.exe", "pandoc"],
        [_env_path("LOCALAPPDATA", "Pandoc"), _env_path("ProgramFiles", "Pandoc")])),
    Engine("word", "Microsoft Word", _find_word),
    Engine("pdf2docx", "pdf2docx", _python_modules("pdf2docx")),   # optional, see README
]
LABELS = {e.id: e.label for e in ENGINES}

_found: dict[str, str | None] = {}   # engine id -> location, from the last detect()


def detect(engines=None, overrides=None, isfile=os.path.isfile) -> dict[str, str | None]:
    """Look for every engine and remember the result.

    overrides: {engine id: path to its program}, e.g. a portable LibreOffice.
    """
    overrides = overrides or {}
    result = {}
    for e in ENGINES if engines is None else engines:
        custom = overrides.get(e.id)
        result[e.id] = custom if custom and isfile(custom) else e.find()
    _found.clear()
    _found.update(result)
    return dict(result)


def available() -> set[str]:
    if not _found:
        detect()
    return {k for k, v in _found.items() if v}


def location(engine_id: str) -> str | None:
    if not _found:
        detect()
    return _found.get(engine_id)


def summary() -> dict[str, bool]:
    """What to record in settings: yes/no per engine, never the paths."""
    if not _found:
        detect()
    return {k: bool(v) for k, v in _found.items()}


HINTS = {"pdf2docx": "Install the optional pdf2docx package to enable (see README)"}


def hint(engine_id: str) -> str:
    return HINTS.get(engine_id, f"Install {LABELS.get(engine_id, engine_id)} to enable")


def run(engine_id: str, args: list[str], timeout: int = 180, env=None) -> None:
    """Run an engine's program with args, hidden, and raise a friendly error on failure."""
    exe = location(engine_id)
    name = LABELS.get(engine_id, engine_id)
    if not exe:
        raise ConversionError(f"{hint(engine_id)}.")
    try:
        done = subprocess.run([exe, *args], capture_output=True, timeout=timeout,
                              env={**os.environ, **env} if env else None,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except subprocess.TimeoutExpired as exc:
        raise ConversionError(f"{name} took too long and was stopped.") from exc
    except OSError as exc:
        raise ConversionError(f"{name} couldn't be started.") from exc
    if done.returncode != 0:  # its output may contain paths, so it is not shown
        raise ConversionError(f"{name} couldn't convert this file.")
