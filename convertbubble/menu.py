"""What the radial menu shows for the dropped files (no Qt, so it is tested).

Top ring: categories (Images, Documents, PDF tools). A category with only
one format shows that format directly instead.
"""
from dataclasses import dataclass, field
from pathlib import Path

from .converter import MERGE
from .engines import LABELS, hint
from .graph import CATEGORIES, FORMATS, node, options


@dataclass
class MenuItem:
    id: str                 # target format id, MERGE, or "cat:<name>"
    label: str
    subtitle: str = ""
    enabled: bool = True
    note: str = ""          # shown in the centre disc while hovering
    lossy: bool = False
    children: list = field(default_factory=list)   # non-empty for a category


def _item(opt) -> MenuItem:
    fmt, last = FORMATS[opt.target], opt.path[-1]
    label = last.label or fmt.label
    sub = fmt.subtitle or (fmt.label if last.label else "")
    if opt.via:
        if sub == FORMATS[opt.via[-1]].label:
            sub = ""   # avoid "Split PDF / PDF via PDF"
        via = "via " + " + ".join(FORMATS[v].label for v in opt.via)
        sub = f"{sub} {via}" if sub else via
    if not opt.available:
        missing = opt.missing[0]
        return MenuItem(opt.target, label, f"Needs {LABELS.get(missing, missing)}",
                        enabled=False, note=hint(missing), lossy=opt.lossy)
    notes = ". ".join(list(dict.fromkeys(e.note for e in opt.path if e.note))[-2:])
    if opt.lossy:
        notes = "Lossy. " + notes
    return MenuItem(opt.target, label, sub, note=notes, lossy=opt.lossy)


def items_for(paths, available) -> list[MenuItem]:
    """Flat list of format items for the dropped files.

    Several files: only targets every file has; enabled only if enabled for all.
    """
    paths = [Path(p) for p in paths]
    if not paths:
        return []
    per_file = [{o.target: o for o in options(p.suffix, available)} for p in paths]
    items = []
    for target, opt in per_file[0].items():
        others = [f.get(target) for f in per_file[1:]]
        if None in others:
            continue
        item = _item(opt)
        if item.enabled and not all(o.available for o in others):
            bad = next(o for o in others if not o.available)
            item = _item(bad)   # show why it is greyed
        items.append(item)
    if len(paths) > 1 and all(node(p.suffix) == "pdf" for p in paths):
        items.append(MenuItem(MERGE, "Merge PDF", "PDF", note="Joins the PDFs in order"))
    return items


def category_of(item: MenuItem) -> str:
    return "PDF tools" if item.id == MERGE else FORMATS[item.id].category


def build_menu(paths, available) -> list[MenuItem]:
    """The top ring: categories with their formats inside."""
    items = items_for(paths, available)
    groups = {c: [i for i in items if category_of(i) == c] for c in CATEGORIES}
    groups = {c: g for c, g in groups.items() if g}
    if len(groups) == 1:            # nothing to choose between: show formats directly
        return next(iter(groups.values()))
    top = []
    for name, group in groups.items():
        if len(group) == 1:         # a lone format doesn't need its own ring
            top.append(group[0])
        else:
            ready = sum(i.enabled for i in group)
            top.append(MenuItem(f"cat:{name}", name, f"{ready} of {len(group)} ›" if ready < len(group)
                                else f"{len(group)} formats ›",
                                enabled=ready > 0, note="", children=group))
    return top
