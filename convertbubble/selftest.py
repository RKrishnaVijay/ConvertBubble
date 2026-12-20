"""Quick check that a built executable has working engines.

Run:  ConvertBubble.exe --self-test result.json
A windowed app can't print, so the result is written to a JSON file:
which engines were found (yes/no) and whether a few real conversions worked.
It uses small generated files in a temporary folder; no user files, no paths.
"""
import json
import tempfile
from pathlib import Path

from PIL import Image

from . import engines
from .converter import convert


def run(result_file: str) -> int:
    checks = {}
    with tempfile.TemporaryDirectory(prefix="convertbubble-selftest-") as tmp:
        png = Path(tmp, "sample.png")
        Image.new("RGB", (200, 120), "purple").save(png)
        steps = [("png -> jpg (Pillow)", png, "jpg"),
                 ("png -> pdf (Pillow)", png, "pdf")]
        for name, src, target in steps:
            checks[name] = _try(lambda: convert(src, target, Path(tmp, "out")))
        pdf = Path(tmp, "out", "sample.pdf")
        checks["pdf -> long png (pypdfium2)"] = _try(lambda: convert(pdf, "png", Path(tmp, "out2")))
        checks["pdf -> split (pypdf)"] = _try(lambda: convert(pdf, "split", Path(tmp, "out2")))
    report = {"engines": engines.summary(), "checks": checks,
              "ok": all(v == "ok" for v in checks.values())}
    Path(result_file).write_text(json.dumps(report, indent=2), encoding="utf-8")
    return 0 if report["ok"] else 1


def _try(fn) -> str:
    try:
        fn()
        return "ok"
    except Exception as exc:   # report the kind of failure only, never paths
        return f"failed: {type(exc).__name__}"
