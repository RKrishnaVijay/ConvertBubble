"""The function the app calls: convert(input_path, target[, out_dir]) -> output_path.

It finds the shortest chain of converters in the graph and runs it step by
step. Steps in the middle write to a temporary folder that is always deleted.
"""
import shutil
import tempfile
from pathlib import Path

from . import engines
# Importing these fills the graph. Order matters for ties: LibreOffice, then Word, then Pandoc.
from . import images, pdf, pdfdocx, office, word, markup  # noqa: F401, I001
from .errors import ConversionError
from .graph import FORMATS, find_path, node
from .naming import output_folder, output_path


def convert(input_path, target: str, out_dir=None, available=None, edges=None) -> Path:
    """Convert a file and return where the result was written.

    out_dir: where the result goes (created if needed); None = next to the input.
    available: engine ids to use; None = whatever is installed.
    It never replaces an existing file. Raises ConversionError with a
    user-friendly message on any failure.
    """
    src = Path(input_path)
    if not src.is_file():
        raise ConversionError("That file can't be found. It may have been moved or deleted.")
    target = node(target)
    if available is None:
        available = engines.available()

    path = find_path(src.suffix, target, available, edges)
    if path is None:
        raise ConversionError(_why_not(src, target, available, edges))

    out_dir = _ensure_dir(out_dir)
    fmt = FORMATS.get(target)
    dest = output_folder(src, target.replace("-", " "), out_dir) if fmt and fmt.folder \
        else output_path(src, target, out_dir)
    try:
        with tempfile.TemporaryDirectory(prefix="convertbubble-") as tmp:
            current = src
            for i, edge in enumerate(path):
                last = i == len(path) - 1
                step_out = dest if last else Path(tmp, f"step{i}.{edge.dst}")
                edge.func(current, step_out)
                current = step_out
    except Exception as exc:
        _remove_partial(dest)
        if isinstance(exc, ConversionError):
            raise
        if isinstance(exc, PermissionError):
            msg = "Windows wouldn't let me write there. Is the file open in another program?"
        else:
            msg = "This file couldn't be converted. It may be damaged or password-protected."
        raise ConversionError(msg) from exc
    return dest


def _why_not(src: Path, target: str, available, edges) -> str:
    kind = node(src.suffix).upper() or "this kind of"
    to = FORMATS[target].label if target in FORMATS else target.upper()
    full = find_path(src.suffix, target, None, edges)
    if full:  # possible, but an engine is missing
        missing = next(e.engine for e in full if e.engine not in available)
        return f"Install {engines.LABELS.get(missing, missing)} to convert {kind} files to {to}."
    return f"Sorry, {kind} files can't be converted to {to}."


MERGE = "merge"  # special menu choice: several PDFs -> one


def merge(paths, out_dir=None) -> Path:
    """Join PDFs in the given order into '<first name> merged.pdf' in out_dir."""
    paths = [Path(p) for p in paths]
    if not all(p.is_file() for p in paths):
        raise ConversionError("One of the files can't be found. It may have been moved or deleted.")
    out_dir = _ensure_dir(out_dir)
    dest = output_path(paths[0].with_name(paths[0].stem + " merged.pdf"), "pdf", out_dir)
    try:
        pdf.merge_pdfs(paths, dest)
    except Exception as exc:
        _remove_partial(dest)
        raise ConversionError("These PDFs couldn't be merged. One may be damaged "
                              "or password-protected.") from exc
    return dest


def _ensure_dir(out_dir) -> Path | None:
    """Create the output folder if it is missing. None means 'next to the input'."""
    if out_dir is None:
        return None
    try:
        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        return out_dir
    except OSError as exc:
        raise ConversionError("The output folder can't be created. Right-click the "
                              "bubble to choose another one.") from exc


def _remove_partial(dest: Path) -> None:
    """Delete a half-written output. dest is always a name we just picked as new."""
    try:
        if dest.is_dir():
            shutil.rmtree(dest)
        elif dest.exists():
            dest.unlink()
    except OSError:
        pass  # leaving a partial file is better than crashing here
