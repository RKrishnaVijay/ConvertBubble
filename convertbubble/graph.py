"""The conversion graph: formats are nodes, converters are edges.

Each converter is registered with @converter(from_exts, to_ext, engine, ...).
To reach a format with no direct converter we chain edges, e.g.
docx -> pdf (LibreOffice) -> png (pypdfium2), picking the shortest chain.
"""
import heapq
import itertools
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .naming import normalize_ext

MAX_STEPS = 3


@dataclass(frozen=True)
class Format:
    label: str
    category: str          # "Images", "Documents" or "PDF tools"
    subtitle: str = ""
    folder: bool = False   # output is a folder of files: can only be the last step


# Every format we can produce, in menu order.
FORMATS = {
    "png": Format("PNG", "Images"),
    "jpg": Format("JPG", "Images"),
    "webp": Format("WEBP", "Images"),
    "bmp": Format("BMP", "Images"),
    "tiff": Format("TIFF", "Images"),
    "pdf": Format("PDF", "Documents"),
    "docx": Format("DOCX", "Documents"),
    "odt": Format("ODT", "Documents"),
    "txt": Format("TXT", "Documents"),
    "md": Format("Markdown", "Documents", "MD"),
    "html": Format("HTML", "Documents"),
    "png-pages": Format("PNG", "PDF tools", "Pages", folder=True),
    "split": Format("Split PDF", "PDF tools", "PDF", folder=True),
}
CATEGORIES = ["Images", "Documents", "PDF tools"]

# Other spellings of the same format.
ALIASES = {"jpeg": "jpg", "tif": "tiff", "htm": "html", "markdown": "md"}


def node(ext_or_name: str) -> str:
    """'.JPEG', 'JPEG' or 'photo.jpeg' -> 'jpg'."""
    text = str(ext_or_name)
    e = normalize_ext(Path(text).suffix or text)
    return ALIASES.get(e, e)


@dataclass(frozen=True)
class Edge:
    src: str
    dst: str
    engine: str
    func: Callable[[Path, Path], None]   # (input file, output path) -> writes output
    lossy: bool = False
    note: str = ""          # quality note shown in the menu
    label: str = ""         # menu label if not the format's, e.g. "Long image"
    chainable: bool = True  # False: never continue from this step (e.g. image -> pdf -> txt)


EDGES: list[Edge] = []


def converter(srcs, dst, engine, *, lossy=False, note="", label="", chainable=True):
    """Decorator: register func as an edge from each of srcs to dst."""
    def wrap(func):
        for s in srcs:
            EDGES.append(Edge(node(s), node(dst), engine, func, lossy, note, label, chainable))
        return func
    return wrap


def all_paths(src, available=None, edges=None) -> dict[str, list[Edge]]:
    """Best chain from src to every format it can reach.

    Best = fewest steps, then fewest lossy steps, then registration order.
    available: set of engine ids allowed; None allows every engine.
    """
    start = node(src)
    usable = [e for e in (EDGES if edges is None else edges)
              if available is None or e.engine in available]
    best = {start: (0, 0)}
    paths: dict[str, list[Edge]] = {start: []}
    order = itertools.count()                 # keeps ties in registration order
    queue = [(0, 0, next(order), start)]
    while queue:
        steps, lossy, _, here = heapq.heappop(queue)
        if (steps, lossy) > best[here] or steps == MAX_STEPS:
            continue
        last = paths[here][-1] if paths[here] else None
        if (last and not last.chainable) or (here in FORMATS and FORMATS[here].folder):
            continue   # dead end: don't build on this step
        for e in usable:
            if e.src != here or e.dst == start:
                continue
            cost = (steps + 1, lossy + e.lossy)
            if e.dst not in best or cost < best[e.dst]:
                best[e.dst] = cost
                paths[e.dst] = paths[here] + [e]
                heapq.heappush(queue, (*cost, next(order), e.dst))
    del paths[start]
    return paths


def find_path(src, dst, available=None, edges=None) -> list[Edge] | None:
    return all_paths(src, available, edges).get(node(dst))


@dataclass(frozen=True)
class Option:
    """One thing the menu can offer for an input format."""
    target: str
    path: tuple[Edge, ...]
    available: bool
    missing: tuple[str, ...] = ()   # engines to install, if not available

    @property
    def lossy(self) -> bool:
        return any(e.lossy for e in self.path)

    @property
    def via(self) -> list[str]:
        """Intermediate formats, e.g. ['pdf'] for docx -> pdf -> png."""
        return [e.dst for e in self.path[:-1]]


def options(src, available, edges=None) -> list[Option]:
    """Every target for src, in menu order. Ones needing a missing engine are
    included with available=False, so the menu can show them greyed out."""
    usable = all_paths(src, available, edges)
    everything = all_paths(src, None, edges)
    result = []
    for target in FORMATS:
        if target in usable:
            result.append(Option(target, tuple(usable[target]), True))
        elif target in everything:
            path = everything[target]
            missing = tuple(dict.fromkeys(e.engine for e in path if e.engine not in available))
            result.append(Option(target, tuple(path), False, missing))
    return result


def support_matrix(edges=None) -> list[tuple[str, str, str, str]]:
    """(from, to, engine, notes) for every direct edge: used for the README."""
    rows = []
    for e in EDGES if edges is None else edges:
        to = e.label or FORMATS[e.dst].label
        rows.append((e.src.upper(), to, e.engine, ("lossy. " if e.lossy else "") + e.note))
    return rows
