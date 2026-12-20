"""PDF to Word through pdf2docx (optional).

pdf2docx is MIT-licensed but needs PyMuPDF, which is AGPL-3.0 (or a paid
commercial licence). That matters if you give the app to others, so it is
not in requirements.txt: install requirements-optional.txt to enable it.
"""
import logging
from pathlib import Path

from .graph import converter


@converter(["pdf"], "docx", "pdf2docx", lossy=True,
           note="Layout rebuilt from the PDF; complex pages may differ")
def pdf_to_docx(src: Path, dest: Path) -> None:
    from pdf2docx import Converter   # imported only when needed: it is slow to load

    # pdf2docx logs every step including the full file path: silence it.
    logging.disable(logging.INFO)
    try:
        conv = Converter(str(src))
        try:
            conv.convert(str(dest))
        finally:
            conv.close()
    finally:
        logging.disable(logging.NOTSET)
