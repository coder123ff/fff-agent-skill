"""EPUB chapter extraction: read the package structure with ebooklib and convert body text with htmlmd (BeautifulSoup + markdownify).

  studykit epub toc --epub B.epub          list spine documents (index, file, char count, first heading) and TOC entries to help decide chapter splits
  studykit epub extract --epub B.epub --out <book>/_text --spec spec.json   merge spine ranges into chapter Markdown according to spec

Example spec.json: {"chapters": [{"slug": "ch01-intro", "title": "Chapter 1: Intro", "start": 5, "end": 7}]}
start/end are the spine indices shown by toc (inclusive on both ends).

EPUB has no stable page numbers, so each spine document starts with <!-- doc: filename -->, each h1-h4 heading is written as a Markdown heading;
EPUBs with epub:type="pagebreak" page markers output <!-- p.N -->. Images are written as <!-- img: path --> markers (relative to the OPF directory)
(followed by a bracketed alt marker when alt text exists) so `studykit figures` can locate the original image. <pre> is preserved as a ``` code block; lists, tables and paragraphs are output as blocks.
"""
from __future__ import annotations

import argparse
import posixpath
import re
import sys
import warnings
from pathlib import Path, PurePosixPath

import ebooklib
from ebooklib import epub

from .common import emit
from .htmlmd import html_to_md

SLUG = re.compile(r"ch\d{2,3}-[a-z0-9]+(-[a-z0-9]+)*")
EXTRACT_HELP = """spec.json format:
{
  "chapters": [
    {"slug": "ch03-sidecar", "title": "Chapter 3: The Sidecar Pattern", "start": 5, "end": 7}
  ]
}
start/end are spine indices from `studykit epub toc` (inclusive on both ends). Slugs are ch + two or three digits
plus a lowercase hyphenated title."""


def open_epub(path):
    with warnings.catch_warnings():  # ebooklib emits UserWarning/FutureWarning for common cases like a missing NCX
        warnings.simplefilter("ignore")
        try:
            return epub.read_epub(str(path), {"ignore_ncx": False})
        except Exception as e:  # noqa: BLE001
            sys.exit(f"Could not read EPUB: {path}: {e}")


class Book:
    """EPUB spine order, table of contents and body text. Image paths are relative to the OPF directory (ebooklib item names)."""

    def __init__(self, path):
        self.b = open_epub(path)
        title = self.b.get_metadata("DC", "title")
        self.title = (title[0][0] if title else "").strip()
        self.items = []
        for idref, _linear in self.b.spine:
            item = self.b.get_item_with_id(idref)
            if item is not None and item.get_type() == ebooklib.ITEM_DOCUMENT:
                self.items.append(item)
        self.spine = [i.get_name() for i in self.items]
        self.toc = []
        self._walk_toc(self.b.toc)

    def _walk_toc(self, nodes):
        for n in nodes:
            if isinstance(n, tuple):  # (Section, [child nodes])
                sec, kids = n
                if getattr(sec, "href", None):
                    self.toc.append({"title": (sec.title or "").strip(), "file": sec.href.split("#")[0]})
                self._walk_toc(kids)
            elif getattr(n, "href", None):
                self.toc.append({"title": re.sub(r"\s+", " ", n.title or "").strip(), "file": n.href.split("#")[0]})

    def text(self, idx):
        item = self.items[idx]
        raw = item.get_content().decode("utf-8", "replace")
        return html_to_md(raw, posixpath.dirname(item.get_name()))


def cmd_toc(args):
    b = Book(args.epub)
    toc_by_file = {}
    stem = lambda p: posixpath.splitext(p)[0]  # noqa: E731  some EPUBs list .html in the TOC while spine files are .xhtml
    for e in b.toc:
        toc_by_file.setdefault(stem(e["file"]), e["title"])
    rows = []
    for i, f in enumerate(b.spine):
        md = b.text(i)
        first = next((l.lstrip("# ").strip() for l in md.split("\n") if l.strip() and not l.startswith("<!--")), "")
        rows.append({"index": i, "file": PurePosixPath(f).name, "chars": len(md),
                     "toc_title": toc_by_file.get(stem(f), ""), "first_line": first[:80]})
    emit({"title": b.title, "spine_count": len(b.spine), "spine": rows})


def cmd_extract(args):
    import json

    spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    bad = [c["slug"] for c in spec["chapters"] if not SLUG.fullmatch(c["slug"])]
    if bad:
        sys.exit(f"slug must look like ch03-sidecar (ch + two or three digits + lowercase hyphenated title): {bad}")
    b = Book(args.epub)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    report = []
    for ch in spec["chapters"]:
        parts = [f"# {ch['title']}", "", f"Source: EPUB spine document(s) {ch['start']}–{ch['end']} (where <!-- p.N --> markers exist, cite print pages; otherwise cite chapter title plus section title)", ""]
        chars, codes, imgs = 0, 0, 0
        for i in range(ch["start"], min(ch["end"], len(b.spine) - 1) + 1):
            md = b.text(i)
            chars += len(md)
            codes += md.count("```") // 2
            imgs += md.count("<!-- img: ")
            parts += [f"<!-- doc: {PurePosixPath(b.spine[i]).name} -->", "", md, ""]
        path = out / f"{ch['slug']}.md"
        path.write_text("\n".join(parts), encoding="utf-8", newline="\n")
        report.append({"file": path.name, "docs": ch["end"] - ch["start"] + 1, "chars": chars,
                       "code_blocks": codes, "images": imgs, "suspect": chars < 200})
    emit(report)


def read_member(epub_path, member) -> bytes:
    """Extract a file from the EPUB using the path in `<!-- img: path -->` (images)."""
    item = open_epub(epub_path).get_item_with_href(member)
    if item is None:
        sys.exit(f"EPUB does not contain {member}")
    return item.get_content()


def register(sub):
    p = sub.add_parser("epub", help="EPUB: table of contents and chapter extraction")
    s = p.add_subparsers(dest="epub_cmd", required=True)
    q = s.add_parser("toc", help="List spine documents and TOC entries")
    q.add_argument("--epub", required=True)
    q.set_defaults(fn=cmd_toc)
    q = s.add_parser("extract", help="Extract chapter Markdown according to spec", epilog=EXTRACT_HELP,
                     formatter_class=argparse.RawDescriptionHelpFormatter)
    q.add_argument("--epub", required=True)
    q.add_argument("--out", required=True)
    q.add_argument("--spec", required=True)
    q.set_defaults(fn=cmd_extract)
