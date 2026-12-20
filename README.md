# ConvertBubble

A small Windows desktop app: a floating round button that converts files
**locally**. Nothing is uploaded. Image, PDF and Pandoc conversions make no network calls; Word and LibreOffice are separate programs and may fetch images that a document links from the web.

## Run it

```powershell
.\.venv\Scripts\python.exe -m convertbubble
```

- **Drag** the bubble anywhere; it snaps to the nearest left or right edge
  and remembers where it was (`%APPDATA%\ConvertBubble\ConvertBubble.ini`).
- **Drop** one or more files on it to open the radial menu. The first ring shows
  categories (Images, Documents, PDF tools); pick one to get a second ring with
  the formats. A category with a single format shows that format directly.
  - The segment under the mouse turns violet and pops out; its quality note
    appears in the centre. An **amber dot** marks a lossy conversion.
  - **Greyed** segments need an engine that isn't installed; hovering one shows
    what to install.
  - Click the centre (or press Escape/Backspace) to go back; Escape on the first
    ring or a click outside closes the menu. Arrow keys and Enter also work.
- While converting, a violet arc spins. Green ring = done, red ring = error;
  a message appears beside the bubble.
- Converted files all go to one folder: **Documents\ConvertBubble** by default.
- **Click** the bubble after a conversion to show the result in Explorer.
- **Right-click** for: Open converted files, Change output folder…, Show last
  result, Engines (what was found, and Check again), Quit.

## Setup

Needs Python 3.10 on Windows 10/11. No admin rights required.

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest
```

### Optional engines

Image and PDF conversions work out of the box. These unlock more; the app
finds them at startup (right-click → Engines → Check again after installing):

| Engine | Unlocks | Where to get it | Looked for in |
|---|---|---|---|
| Microsoft Word | DOCX/DOC/RTF to PDF (used if LibreOffice is missing) | already on many PCs | registered for automation (registry check) |
| pdf2docx (Python) | PDF to DOCX, and on to ODT/Markdown/HTML | `pip install -r requirements-optional.txt` | installed in the venv |
| LibreOffice | Word/Excel/PowerPoint/ODF/RTF to PDF, DOCX/ODT, TXT | libreoffice.org | PATH, `Program Files\LibreOffice`, `%LOCALAPPDATA%\Programs\LibreOffice` |
| Pandoc (2.19+) | Markdown/HTML/DOCX between each other, TXT | pandoc.org (per-user MSI or zip, no admin) | PATH, `%LOCALAPPDATA%\Pandoc`, `Program Files\Pandoc` |

A program somewhere else (e.g. a portable LibreOffice) can be set in the ini file:
`[engine_paths]` `libreoffice=D:/Apps/LibreOfficePortable/.../soffice.com`.
Detection only checks that files exist. The ini records which engines were
found (yes/no), never their paths. Pandoc runs with `--sandbox`, so it never
fetches anything. LibreOffice runs headless with a private profile, but it has
no such switch: a document that links to images on the web may make it try to
fetch them. The same goes for Word, which runs hidden, read-only, with
macros force-disabled. Images, PDF, pdf2docx and Pandoc conversions make no
network calls.

**Licence note for pdf2docx:** pdf2docx is MIT, but it needs PyMuPDF, which is
AGPL-3.0 (or a paid commercial licence). That is why it is optional and not in
`requirements.txt`. Fine for personal use; if you distribute the app with it,
the AGPL applies.

## Build the .exe

One windowed file, `dist\ConvertBubble.exe` (about 50 MB), made with PyInstaller.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\.venv\Scripts\python.exe packaging\build.py
```

`build.py` draws the icon, runs PyInstaller with `packaging\ConvertBubble.spec`,
then runs the new exe's self-test and prints PASSED or FAILED. You can run the
self-test yourself at any time (no window opens; the result is a JSON file):

```powershell
.\dist\ConvertBubble.exe --self-test selftest.json
```

- **pdf2docx is left out by default**, because PyMuPDF is AGPL-3.0: bundling it
  into an exe you give to others puts the whole app under the AGPL. In that
  build, PDF → DOCX shows greyed. To include it anyway (e.g. for yourself):
  `.\.venv\Scripts\python.exe packaging\build.py --with-pdf2docx`
- LibreOffice, Pandoc and Word are never bundled: the exe finds them on the PC
  the same way the source version does.
- `dist\` and `build\` are git-ignored; only the spec and scripts are committed.
- A one-file exe unpacks itself to `%TEMP%` on every start (a second or two),
  and removes that copy when you Quit. If you kill it from Task Manager, a
  leftover `_MEI…` folder can stay in `%TEMP%`; it is safe to delete.
- Windows SmartScreen may warn the first time because the exe isn't signed:
  "More info" → "Run anyway".

## How conversion works: the graph

Formats are nodes and converters are edges, each registered as
`@converter(from_exts, to_ext, engine, lossy=..., note=...)`. When there is
no direct converter, the shortest chain is used (fewest steps, then fewest
lossy steps), for example:

- DOCX → PDF (LibreOffice) → PNG long image (pypdfium2)
- Markdown → DOCX (Pandoc) → PDF (LibreOffice or Word)
- PDF → DOCX (pdf2docx) → Markdown (Pandoc)
- PDF → PNG (pypdfium2) → JPG (Pillow)

Chains are capped at 3 steps. A chain is lossy if any step is. Steps in the
middle write to a temporary folder that is always deleted. Image → PDF is a
dead end (an image PDF has no text), and folder outputs (PNG pages, Split PDF)
can only be the last step.

```python
from convertbubble import convert, find_path, options

convert("report.pdf", "txt")                 # -> report.txt next to the original
convert("letter.docx", "png", "C:/Out")      # -> C:/Out/letter.png via PDF
[ (e.src, e.dst, e.engine) for e in find_path("md", "pdf") ]
# [('md', 'docx', 'pandoc'), ('docx', 'pdf', 'libreoffice')]
```

- An existing file is never replaced: you get `report (1).txt`, and so on.
- `png-pages` and `split` produce a folder (`report png pages`, `report split`).
- Failures raise `ConversionError` with a short, friendly message, e.g.
  "Install LibreOffice to convert DOCX files to PDF."

## Support matrix

**Needs** says what must be installed besides the app itself. "Built in" means
it works out of the box (Pillow, pypdfium2 and pypdf ship with the app). The
others are optional engines, see [Optional engines](#optional-engines); without
them the menu shows these conversions greyed, with a hint.

### Direct conversions (one step)

| From | To | Needs | Lossy | Notes |
|---|---|---|---|---|
| JPG, WEBP, BMP, TIFF | PNG | Built in | no | |
| PNG, WEBP, BMP, TIFF | JPG | Built in | yes | Re-encoded at quality 90 |
| PNG, JPG, BMP, TIFF | WEBP | Built in | yes | Re-encoded at quality 90; shrunk if taller than 16,383 px |
| PNG, JPG, WEBP, TIFF | BMP | Built in | no | |
| PNG, JPG, WEBP, BMP | TIFF | Built in | no | |
| PNG, JPG, WEBP, BMP, TIFF | PDF | Built in | yes | Image placed on one page, stored as JPEG |
| PDF | TXT | Built in | yes | Text only; layout and images dropped |
| PDF | PNG (long image) | Built in | yes | All pages stacked, rendered at 150 DPI |
| PDF | PNG (one per page) | Built in | yes | One PNG per page at 150 DPI |
| PDF | Split PDF | Built in | no | One PDF per page, nothing lost |
| Several PDFs | Merge PDF | Built in | no | Joined in the order dropped |
| DOCX, DOC, RTF | PDF | **LibreOffice or Word** | no | LibreOffice is used if both are installed |
| ODT | PDF | **LibreOffice** | no | Layout may shift slightly |
| XLSX, XLS, ODS, CSV | PDF | **LibreOffice** | no | Each sheet becomes pages |
| PPTX, PPT, ODP | PDF | **LibreOffice** | no | One page per slide |
| DOC, ODT, RTF | DOCX | **LibreOffice** | no | Complex formatting may shift |
| DOCX, DOC, RTF | ODT | **LibreOffice** | no | Complex formatting may shift |
| DOCX, DOC, ODT, RTF | TXT | **LibreOffice** | yes | Text only (UTF-8); formatting dropped |
| PDF | DOCX | **pdf2docx** (optional, AGPL, see Licenses) | yes | Layout rebuilt from the PDF; complex pages may differ |
| MD, HTML | DOCX | **Pandoc** | no | Basic styles only |
| MD | HTML | **Pandoc** | no | Standalone web page |
| MD | ODT | **Pandoc** | no | Basic styles only |
| HTML, DOCX | Markdown | **Pandoc** | yes | Formatting simplified; images not kept |
| DOCX | HTML | **Pandoc** | yes | Images not kept |
| MD, HTML, DOCX | TXT | **Pandoc** | yes | Text only; formatting dropped |

### Chained conversions (common examples)

Anything reachable by chaining the steps above, up to 3 steps, is also offered
and labelled "via …" in the menu. A chain needs the engine of **every** step:

| From | To | Route | Needs |
|---|---|---|---|
| PDF | JPG, WEBP, BMP, TIFF | via PNG | Built in |
| DOCX, DOC, RTF | PNG, JPG, … or Split PDF | via PDF | LibreOffice or Word |
| DOCX | TXT | direct, or via PDF | LibreOffice, Word or Pandoc (any one) |
| ODT, XLSX, PPTX, … | PNG, JPG, … or Split PDF | via PDF | LibreOffice |
| MD, HTML | PDF, PNG | via DOCX (+ PDF) | Pandoc **and** (LibreOffice or Word) |
| PDF | Markdown, HTML | via DOCX | pdf2docx **and** Pandoc |
| PDF | ODT | via DOCX | pdf2docx **and** (LibreOffice or Pandoc) |

Aliases: JPEG = JPG, TIF = TIFF, HTM = HTML, MARKDOWN = MD.
Not supported (on purpose, for now): EPUB, HWP/HWPX.

### What has been tested, and how

- **Real engines, in the automated tests** (`pytest`, on small generated files):
  - pypdfium2 / pypdf: PDF → TXT, long PNG, PNG pages, Split PDF, Merge PDF.
  - Pillow: PNG → JPG, PNG → PDF, and PNG → JPG / WEBP as the last step of
    PDF → JPG and PDF → WEBP (including the WebP size limit).
  - pdf2docx: PDF → DOCX, plus a check that no file paths are printed. This
    test is skipped if pdf2docx isn't installed.
- **Real engines, in the exe self-test** (`ConvertBubble.exe --self-test`):
  PNG → JPG, PNG → PDF, PDF → long PNG and Split PDF.
- **Fake engines only:** LibreOffice, Microsoft Word and Pandoc. The tests
  replace the real program with a stand-in that checks the arguments the app
  passes (headless mode and private profile, UTF-8 text filter, macros off for
  Word, `--sandbox` for Pandoc), writes a dummy output, and lets the chain and
  clean-up logic run. They don't prove that the real programs produce correct
  files.
- **Not exercised by any test:** BMP and TIFF, JPG or WEBP as inputs, and
  Pandoc/LibreOffice chains beyond DOCX → PDF → PNG. These share the code paths
  tested above.

## Licenses

- **ConvertBubble** itself is released under the [MIT License](LICENSE).
- **Qt for Python (PySide6)**, used for the bubble and menu, is licensed under
  the **LGPL-3.0**. The app uses it unmodified, as a library.
- **pdf2docx** (MIT) is optional because it pulls in **PyMuPDF**, which is
  licensed under the **AGPL-3.0** (or a paid commercial licence). For that
  reason it is **not bundled**: it isn't in `requirements.txt`, and the `.exe`
  is built without it unless you pass `--with-pdf2docx`. Without it, PDF → DOCX
  is simply greyed out.
- The other bundled libraries use permissive licences: pypdf (BSD-3-Clause),
  pypdfium2 (BSD-3-Clause / Apache-2.0, with PDFium under Apache-2.0/BSD) and
  Pillow (MIT-CMU). PyInstaller's GPL licence has an exception, so it does not
  apply to the built app.
- LibreOffice, Microsoft Word and Pandoc are separate programs that the app
  runs if you have installed them; they are never bundled.

## Layout

```
convertbubble/
  graph.py       formats, @converter edges, shortest-path search, options
  engines.py     find installed engines (files only), run them hidden
  converter.py   convert() runs a chain; merge()
  menu.py        what the radial menu shows: categories, greyed, lossy (no Qt)
  naming.py      output names, never overwriting
  images.py      Pillow converters
  pdf.py         pypdfium2 / pypdf converters
  office.py      LibreOffice converters (headless)
  word.py        Microsoft Word to PDF (PowerShell automation)
  pdfdocx.py     PDF to DOCX with pdf2docx (optional)
  markup.py      Pandoc converters (--sandbox)
  errors.py      ConversionError
  ui/
    geometry.py     ring angles, hover-by-angle, fitting, edge snapping (no Qt, tested)
    bubble.py       the floating bubble: drag, drop, states, right-click menu
    radial_menu.py  the two-level ring menu and its animations
    toast.py        the message beside the bubble
    worker.py       background conversion thread
    app.py          starts the app
  selftest.py    --self-test: checks a built exe's engines
packaging/       PyInstaller spec, build script, icon maker
tests/           pytest tests (tiny generated files; fake engines)
spike/           Phase 0 feasibility script
```
