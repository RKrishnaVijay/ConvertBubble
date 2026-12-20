# PyInstaller spec: one windowed ConvertBubble.exe. Build with packaging/build.py.
import os
from pathlib import Path

ROOT = Path(SPECPATH).parent

# pdf2docx needs PyMuPDF (AGPL-3.0). Left out unless asked for, because
# bundling it into an exe you give to others puts the whole app under the AGPL.
WITH_PDF2DOCX = os.environ.get("CB_WITH_PDF2DOCX") == "1"
excludes = ["tkinter", "pytest", "_pytest", "IPython"]
if not WITH_PDF2DOCX:
    excludes += ["pdf2docx", "fitz", "pymupdf", "cv2", "numpy", "docx", "fontTools", "fire"]

a = Analysis(
    [str(ROOT / "packaging" / "launch.py")],
    pathex=[str(ROOT)],
    hiddenimports=["pdf2docx"] if WITH_PDF2DOCX else [],
    excludes=excludes,
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="ConvertBubble",
    console=False,          # windowed: no console window
    icon=str(ROOT / "packaging" / "convertbubble.ico"),
    upx=False,              # UPX-packed exes trip antivirus scanners more often
    runtime_tmpdir=None,    # unpacks to %TEMP% on each start, cleaned up on exit
)
