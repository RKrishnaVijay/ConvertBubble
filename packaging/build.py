"""Build dist/ConvertBubble.exe.

    .\.venv\Scripts\python.exe packaging\build.py                  # without pdf2docx
    .\.venv\Scripts\python.exe packaging\build.py --with-pdf2docx  # includes it (AGPL!)

Then it runs the exe's self-test and prints the result.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main():
    os.chdir(ROOT)   # dist/ and build/ are created here (both git-ignored)
    if "--with-pdf2docx" in sys.argv:
        os.environ["CB_WITH_PDF2DOCX"] = "1"
    subprocess.run([sys.executable, "packaging/make_icon.py"], check=True)
    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
                    "packaging/ConvertBubble.spec"], check=True)

    exe = ROOT / "dist" / "ConvertBubble.exe"
    result = ROOT / "build" / "selftest.json"
    subprocess.run([str(exe), "--self-test", str(result)], timeout=180)
    report = json.loads(result.read_text(encoding="utf-8"))
    print("\nSelf-test:", "PASSED" if report["ok"] else "FAILED")
    for name, outcome in report["checks"].items():
        print(f"  {name}: {outcome}")
    print("Engines found:", ", ".join(k for k, v in report["engines"].items() if v))
    print(f"\nBuilt dist/ConvertBubble.exe ({exe.stat().st_size // (1024 * 1024)} MB)")
    sys.exit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
