"""Markup conversions through Pandoc.

--sandbox stops Pandoc reading other files or fetching remote images,
so a conversion never touches the network (needs Pandoc 2.19 or newer).
No Pandoc -> PDF: that needs LaTeX. PDF comes via DOCX and LibreOffice.
"""
from pathlib import Path

from . import engines
from .graph import converter

# Extra Pandoc options per output type.
WRITER_ARGS = {".html": ["--standalone"], ".md": ["-t", "gfm"], ".txt": ["-t", "plain"]}


# Decorators register bottom-up; DOCX goes first so chains prefer it over ODT.
@converter(["md", "html", "docx"], "txt", "pandoc", lossy=True, note="Text only; formatting dropped")
@converter(["docx"], "html", "pandoc", lossy=True, note="Images not kept")
@converter(["html", "docx"], "md", "pandoc", lossy=True, note="Formatting simplified; images not kept")
@converter(["md"], "odt", "pandoc", note="Basic styles only")
@converter(["md"], "html", "pandoc", note="Standalone web page")
@converter(["md", "html"], "docx", "pandoc", note="Basic styles only")
def pandoc_convert(src: Path, dest: Path) -> None:
    args = ["--sandbox", *WRITER_ARGS.get(dest.suffix.lower(), []), str(src), "-o", str(dest)]
    engines.run("pandoc", args, timeout=120)
