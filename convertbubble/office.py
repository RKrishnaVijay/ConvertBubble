"""Office documents through LibreOffice, run headless (no window).

Note: a document that links to images on the web may make LibreOffice try
to fetch them while converting. Pandoc has --sandbox; LibreOffice has no
equivalent switch, so this is not locked down yet.

LibreOffice names its output itself, so we convert into a temporary folder
and then move the result to the name we picked.
"""
import shutil
import tempfile
from pathlib import Path

from . import engines
from .errors import ConversionError
from .graph import converter

WORD = ["docx", "doc", "odt", "rtf"]
SHEETS = ["xlsx", "xls", "ods", "csv"]
SLIDES = ["pptx", "ppt", "odp"]
# LibreOffice filter names where the plain extension isn't enough: UTF-8 text
# (the default would use the Windows code page and garble e.g. Korean).
FILTERS = {"txt": "txt:Text (encoded):UTF8"}


@converter(WORD, "pdf", "libreoffice", note="Layout may shift slightly")
@converter(SHEETS, "pdf", "libreoffice", note="Each sheet becomes pages")
@converter(SLIDES, "pdf", "libreoffice", note="One page per slide")
@converter(["doc", "odt", "rtf"], "docx", "libreoffice", note="Complex formatting may shift")
@converter(["docx", "doc", "rtf"], "odt", "libreoffice", note="Complex formatting may shift")
@converter(WORD, "txt", "libreoffice", lossy=True, note="Text only (UTF-8); formatting dropped")
def office_convert(src: Path, dest: Path) -> None:
    ext = dest.suffix.lstrip(".").lower()
    with tempfile.TemporaryDirectory(prefix="convertbubble-lo-") as tmp:
        out_dir = Path(tmp, "out")
        # A private profile, so it works even if LibreOffice is already open.
        profile = Path(tmp, "profile").as_uri()
        engines.run("libreoffice", [
            f"-env:UserInstallation={profile}", "--headless", "--norestore",
            "--convert-to", FILTERS.get(ext, ext), "--outdir", str(out_dir), str(src)])
        produced = out_dir / f"{src.stem}.{ext}"
        if not produced.exists():
            raise ConversionError("LibreOffice couldn't convert this file.")
        shutil.move(produced, dest)
