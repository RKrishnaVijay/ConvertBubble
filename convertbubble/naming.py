"""Choose where a converted file goes, never overwriting.

By default the output goes next to the original; pass folder to put it elsewhere.
"""
from pathlib import Path


def normalize_ext(ext: str) -> str:
    """'PDF', '.pdf' and ' pdf ' all become 'pdf'."""
    return ext.strip().lstrip(".").lower()


def unique_path(folder: Path, stem: str, suffix: str = "") -> Path:
    """Return folder/stem+suffix, or 'stem (1)', 'stem (2)', ... if it is taken.

    suffix is e.g. '.txt' for a file, or '' for a folder.
    """
    candidate = folder / f"{stem}{suffix}"
    n = 1
    while candidate.exists():
        candidate = folder / f"{stem} ({n}){suffix}"
        n += 1
    return candidate


def output_path(input_path: Path, target_ext: str, folder: Path | None = None) -> Path:
    """report.pdf + 'txt' -> report.txt (or 'report (1).txt' if that exists)."""
    input_path = Path(input_path)
    folder = Path(folder) if folder else input_path.parent
    return unique_path(folder, input_path.stem, "." + normalize_ext(target_ext))


def output_folder(input_path: Path, label: str, folder: Path | None = None) -> Path:
    """report.pdf + 'pages' -> folder 'report pages' (or 'report pages (1)')."""
    input_path = Path(input_path)
    folder = Path(folder) if folder else input_path.parent
    return unique_path(folder, f"{input_path.stem} {label}")
