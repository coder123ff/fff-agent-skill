"""List the sections of a unit and the figures, tables, listings, footnotes and code blocks in each section, as the
basis for the teaching coverage checklist.

  studykit sections --source <material> --unit ch02|u03 [--root <workspace root>]

Unit files are found by material type: book and web in _text/, repo and topic in _units/.
Markdown is split into blocks with markdown-it-py, then into sections by ##–###### headings (# is the unit title and
is not a section). When a unit has 2 or more numbered headings (like "2.5.1 SATB"), only numbered headings count as
sections so figure label fragments are not mistaken for sections; otherwise split at the shallowest heading level that
occurs at least twice (e.g. web ## sections, leaving ### inside a section), and deeper headings are counted as section
content. Content before the first heading is recorded as "(Beginning)"; HTML comments such as metadata and link lists
are not body text.
"""
from __future__ import annotations

import re

from markdown_it import MarkdownIt

from .common import emit, source_dir, source_type, unit_file
from .figures import IMG, KIND, PAGE, _caption

NUMBERED = re.compile(r"^(\d+(?:\.\d+)*)[.、]?\s+\S")
FOOTNOTE = re.compile(r"^[A-Z] [^\x00-\x7f]")  # Chinese page footnotes "A 详情请参考……"; ①-style items are lists
MD_IMG = re.compile(r"!\[[^\]]*\]\([^)\s]+\)")  # web snapshots use standard Markdown images
COMMENT = re.compile(r"^(?:<!--.*?-->\s*)+$", re.S)
MD = MarkdownIt("commonmark").enable("table")
KIND_KEYS = {"Figure": "figures", "Table": "tables", "Listing": "listings"}


def blocks(text: str):
    """Top-level blocks: [(type, source text, heading text or None, heading level)]."""
    lines = text.split("\n")
    toks = MD.parse(text)
    out = []
    for i, t in enumerate(toks):
        if t.level != 0 or t.map is None or t.nesting < 0:
            continue
        src = "\n".join(lines[t.map[0]:t.map[1]]).strip()
        if t.type == "heading_open":
            out.append(("heading", src, toks[i + 1].content.strip(), int(t.tag[1])))
        else:
            out.append((t.type, src, None, 0))
    return out


def split_sections(text: str):
    bl = blocks(text)
    cands = [(i, title, level) for i, (kind, src, title, level) in enumerate(bl)
             if kind == "heading" and level >= 2 and not _caption(src)]  # captions marked as headings are not sections
    numbered = [(i, t, lv) for i, t, lv in cands if NUMBERED.match(t)]
    if len(numbered) >= 2:
        cands = numbered
    else:
        levels = sorted({lv for _i, _t, lv in cands})
        cut = next((lv for lv in levels if sum(1 for c in cands if c[2] == lv) >= 2), levels[-1] if levels else 2)
        cands = [c for c in cands if c[2] <= cut]
    heads = [(i, t) for i, t, _lv in cands]
    depth = {i: lv - 1 for i, _t, lv in cands}
    bounds = [(-1, "(Beginning)")] + heads
    out, page = [], ""
    for k, (start, title) in enumerate(bounds):
        end = bounds[k + 1][0] if k + 1 < len(bounds) else len(bl)
        nm = NUMBERED.match(title)
        level = nm.group(1).count(".") + 1 if nm else depth.get(start)
        if nm and nm.group(1).isdigit():
            level = 1
        sec = {"title": title, "level": level, "pages": [page] if page else [], "chars": 0, "figures": [], "tables": [],
               "listings": [], "code_blocks": 0, "md_tables": 0, "footnotes": 0, "images": 0}
        for kind, src, htitle, _lv in bl[start + 1: end]:
            if kind == "heading" and htitle is not None and _lv == 1:
                continue  # unit title
            pm = PAGE.match(src)
            if pm:
                page = pm.group(1)
                if page not in sec["pages"]:
                    sec["pages"].append(page)
                continue
            if kind in ("fence", "code_block"):
                sec["code_blocks"] += 1
                continue
            if kind == "table_open":
                sec["md_tables"] += 1
            sec["images"] += len(IMG.findall(src)) + len(MD_IMG.findall(src))
            if kind == "html_block" and COMMENT.match(src):
                continue
            sec["chars"] += len(src)
            cap = _caption(src)
            if cap:
                canonical = KIND[cap[0]]
                fid = f"{canonical} {cap[1]}"
                sec[KIND_KEYS[canonical]].append(fid)
            elif FOOTNOTE.match(src) and len(src) < 300:
                sec["footnotes"] += 1
        if k == 0 and sec["chars"] < 80 and not any(sec[x] for x in ("figures", "tables", "listings", "code_blocks", "md_tables")):
            continue  # the opening only has a title and page range (or metadata comments); do not list it
        out.append(sec)
    return out


def cmd_sections(args):
    src = source_dir(args.source, args.root)
    f = unit_file(src, args.unit)
    secs = split_sections(f.read_text(encoding="utf-8"))
    if source_type(src) != "book":  # only books have page numbers and figure/listing ids; omit always-empty fields
        for s in secs:
            for key in ("pages", "figures", "tables", "listings", "footnotes"):
                s.pop(key, None)
    for i, s in enumerate(secs, 1):
        s["index"] = i
    emit({"material": src.name, "unit": args.unit, "file": f"{f.parent.name}/{f.name}", "sections": secs})


def register(sub):
    p = sub.add_parser("sections", help="sections of a unit and each section's figures, listings and footnotes")
    p.add_argument("--source", required=True)
    p.add_argument("--unit", required=True)
    p.add_argument("--root")
    p.set_defaults(fn=cmd_sections)
