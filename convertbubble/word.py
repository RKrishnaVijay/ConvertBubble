"""Word documents to PDF through Microsoft Word, if it is installed.

Word is driven by a short PowerShell script (no extra Python packages).
Macros are force-disabled, the file opens read-only, and Word quits
afterwards. Paths are passed in environment variables, so no quoting is
needed. Like LibreOffice, Word may try to fetch images linked from the web.
"""
from pathlib import Path

from . import engines
from .graph import converter

SCRIPT = r"""
$ErrorActionPreference = 'Stop'
$word = New-Object -ComObject Word.Application
try {
    $word.Visible = $false
    $word.DisplayAlerts = 0              # no pop-up dialogs
    $word.AutomationSecurity = 3         # never run macros
    # Open(FileName, ConfirmConversions, ReadOnly, AddToRecentFiles)
    $doc = $word.Documents.Open($env:CB_SRC, $false, $true, $false)
    try { $doc.SaveAs2($env:CB_DEST, 17) }   # 17 = PDF
    finally { $doc.Close(0) }                # 0 = don't save changes
}
finally {
    $word.Quit()
    [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($word)
}
"""


# LibreOffice is registered first, so Word is used when LibreOffice is missing.
@converter(["docx", "doc", "rtf"], "pdf", "word", note="Exported by Microsoft Word")
def word_to_pdf(src: Path, dest: Path) -> None:
    engines.run("word", ["-NoProfile", "-NonInteractive", "-Command", SCRIPT],
                timeout=180, env={"CB_SRC": str(Path(src).resolve()),
                                  "CB_DEST": str(Path(dest).resolve())})
