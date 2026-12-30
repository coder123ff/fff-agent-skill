"""Figure/table/listing index and original-page rendering for the book type. In extracted chapter text figures only
leave caption fragments behind and layout is lost, so original pages are needed when teaching figures and code
listings.

  studykit figures index --source <book>              scan captions in _text/ and write <book>/_meta/figures.md (generated; do not edit)
  studykit figures show --source <book> --id "Figure 2.2" [--pages 1] [--scale 2]
                                                      render the PDF page containing the figure, or extract the EPUB image; print image paths
  studykit page render --source <book> (--page 9 | --pdf-page 29) [--count 1] [--scale 2]
                                                      render any original book page as PNG

Images go to studykit/render/ under the system temp directory and are cleaned up after two days; nothing is written to
the workspace.
--source may be a book folder path or a book folder name in the workspace (with --root). For web snapshot images use
`studykit web images/image`.
"""
from __future__ import annotations

import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

from .common import emit, source_dir, source_type, tool_dir

CAPTION_CJK = re.compile(r"^(图|表|代码清单|清单|代码)\s*(\d+(?:[.\-－]\d+)?)　\s*(.*)$")
CAPTION_CJK_SPACE = re.compile(r"^(图|表|代码清单|清单|代码)\s*(\d+(?:[.\-－]\d+)?) +(\S.*)$")
CAPTION_WEST = re.compile(r"^(Figure|Fig\.|Table|Listing|Example)\s+(\d+(?:[.\-]\d+)?)[.:]?\s+(.*)$")
PROSE_AFTER = re.compile(r"(shows?|illustrates?|depicts?|summari[sz]es|lists?|presents?|contains?|gives|is|are|was|has|"
                         r"and|or|in|on|of|from|to|with|for|above|below|again)\b", re.I)
# Canonical English kinds for output; Chinese caption words are still parsed from Chinese books.
KIND = {"图": "Figure", "表": "Table", "代码清单": "Listing", "清单": "Listing", "代码": "Listing",
        "Figure": "Figure", "Fig.": "Figure", "Table": "Table", "Listing": "Listing", "Example": "Listing"}
PAGE = re.compile(r"^<!-- p\.(\S+) -->$")
IMG = re.compile(r"<!-- img: (\S+) -->")
CH_FILE = re.compile(r"^(ch\d{2,3})-.*\.md$")
ID_PREFIX = re.compile(r"^(代码清单|清单|代码|figure|fig\.|图|table|表|listing|example)(.+)$", re.I)
ID_KIND = {"代码清单": "listing", "清单": "listing", "代码": "listing", "图": "figure", "表": "table",
           "fig": "figure", "fig.": "figure", "example": "listing"}


@dataclass
class Figure:
    id: str        # canonical id, e.g. "Figure 2.2", "Listing 19.1"
    kind: str      # Figure / Table / Listing
    title: str
    chapter: str   # chNN
    page: str      # printed page; empty for EPUB without page markers
    locator: str   # pdf:29 or epub:<image path inside the package>; empty if not located


def norm_id(s: str) -> str:
    """"图2.2", "图 2.2", "Figure 2.2", "Fig. 2.2" all normalize to the same key."""
    compact = re.sub(r"\s+", "", s)
    m = ID_PREFIX.match(compact)
    if m:
        word = m.group(1)
        kind = ID_KIND.get(word, word.lower())
        if kind.startswith("fig"):
            kind = "figure"
        return f"{kind}{m.group(2).lower()}"
    return compact.lower()


def _caption(block: str):
    if block.startswith("```"):
        return None
    block = re.sub(r"^#{1,6}\s+", "", block)  # western layout may mark a short caption line as a heading
    first = block.split("\n", 1)[0].strip()
    m = CAPTION_CJK.match(first)
    if m:
        return m.group(1), m.group(2), m.group(3)
    m = CAPTION_CJK_SPACE.match(first)
    # In EPUB the full-width space is normalized to a normal space: "图 2.1 表示……。" is prose; a caption is short
    # and has no full stop.
    if m and len(block) <= 60 and "。" not in block:
        return m.group(1), m.group(2), m.group(3)
    m = CAPTION_WEST.match(first)
    # Western captions have no full-width space to rely on: "Figure 3.1 shows how ..." is prose. A caption is its own
    # short paragraph, and the text after the number does not start with a common verb or preposition.
    if m and len(block) <= 160 and "\n" not in block.strip() and not PROSE_AFTER.match(m.group(3)):
        return m.group(1), m.group(2), m.group(3)
    return None


def book_dir(given: str, root: str | None) -> Path:
    """The book folder. During import there is no source.md yet, so only the book file is required; when source.md
    exists the type must be book."""
    book = source_dir(given, root)
    if (book / "_meta" / "source.md").is_file() and source_type(book) != "book":
        sys.exit(f"{book.name} is not a book material; figures and page only apply to books "
                 f"(for web snapshot images use `studykit web images`)")
    return book


def book_source(book: Path):
    """Return ("pdf", path, spec) or ("epub", path, None)."""
    pdfs = sorted(book.glob("*.pdf"))
    epubs = sorted(book.glob("*.epub"))
    if len(pdfs) + len(epubs) != 1:
        sys.exit(f"{book} must contain exactly one book file (.pdf or .epub), found "
                 f"{[p.name for p in pdfs + epubs]}")
    if pdfs:
        spec_path = book / "_meta" / "extract_spec.json"
        spec = json.loads(spec_path.read_text(encoding="utf-8")) if spec_path.is_file() else None
        return "pdf", pdfs[0], spec
    return "epub", epubs[0], None


def scan(book: Path) -> list[Figure]:
    from .pdf import pdf_page_of

    kind, _src, spec = book_source(book)
    figs: list[Figure] = []
    seen = set()
    for f in sorted((book / "_text").glob("ch*.md")):
        m = CH_FILE.match(f.name)
        if not m:
            continue
        chapter = m.group(1)
        page = ""
        blocks = f.read_text(encoding="utf-8").split("\n\n")
        for i, block in enumerate(blocks):
            s = block.strip()
            pm = PAGE.match(s)
            if pm:
                page = pm.group(1)
                continue
            cap = _caption(s)
            if not cap:
                continue
            word, num, title = cap
            fid = f"{KIND[word]} {num}"
            key = norm_id(fid)
            if key in seen:
                continue
            seen.add(key)
            locator = ""
            if kind == "pdf" and spec and page:
                no = pdf_page_of(page, spec)
                locator = f"pdf:{no}" if no else ""
            elif kind == "epub":
                near = blocks[max(i - 2, 0): i + 3]  # image markers usually sit right before or after the caption
                imgs = [x for b in near for x in IMG.findall(b)]
                locator = f"epub:{imgs[0]}" if imgs else ""
            figs.append(Figure(fid, KIND[word], re.sub(r"\s+", " ", title).strip()[:80], chapter, page, locator))
    return figs


def write_index(book: Path, figs: list[Figure]) -> Path:
    out = book / "_meta" / "figures.md"
    lines = [
        "# Figure and listing index",
        "",
        "> Generated by `studykit figures index` from captions in `_text/`; do not edit by hand. "
        "To view an original figure: `studykit figures show --source <book> --id \"Figure 2.2\"`.",
        "",
        "| ID | Kind | Title | Chapter | Page | Locator |",
        "|---|---|---|---|---|---|",
    ]
    lines += [f"| {f.id} | {f.kind} | {f.title.replace('|', '/')} | {f.chapter} | {f.page} | {f.locator} |" for f in figs]
    out.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return out


# ---------- rendering ----------

def render_pdf_pages(pdf: Path, first: int, count: int, scale: float, stem: str) -> list[str]:
    import pypdfium2 as pdfium

    doc = pdfium.PdfDocument(str(pdf))
    paths = []
    try:
        n = len(doc)
        if not 1 <= first <= n:
            sys.exit(f"PDF page {first} is out of range 1–{n}")
        out_dir = tool_dir("render")
        for no in range(first, min(first + count, n + 1)):
            page = doc[no - 1]
            bm = page.render(scale=scale)
            out = out_dir / f"{stem}-pdf{no}-x{scale:g}.png"
            bm.to_pil().save(out, format="PNG")
            paths.append(str(out.resolve()))
            bm.close()
            page.close()
    finally:
        doc.close()
    return paths


def cmd_index(args):
    book = book_dir(args.source, args.root)
    figs = scan(book)
    out = write_index(book, figs)
    by_kind = {}
    for f in figs:
        by_kind[f.kind] = by_kind.get(f.kind, 0) + 1
    emit({"file": str(out), "total": len(figs), "by_kind": by_kind,
          "unlocated": [f.id for f in figs if not f.locator]})


def cmd_show(args):
    book = book_dir(args.source, args.root)
    kind, src, _spec = book_source(book)
    key = norm_id(args.id)
    fig = next((f for f in scan(book) if norm_id(f.id) == key), None)
    if fig is None:
        sys.exit(f"could not find {args.id}. Run `studykit figures index --source {book.name}` first and check the ids "
                 f"in _meta/figures.md")
    if not fig.locator:
        sys.exit(f"{fig.id} has no locator (PDF is missing _meta/extract_spec.json, or no image was found near the "
                 f"caption in the EPUB)")
    where, _, target = fig.locator.partition(":")
    if where == "pdf":
        images = render_pdf_pages(src, int(target), args.pages, args.scale, book.name)
    else:
        from .epub import read_member

        out = tool_dir("render") / f"{book.name}-{Path(target).name}"
        out.write_bytes(read_member(src, target))
        images = [str(out.resolve())]
    emit({**asdict(fig), "images": images})


def cmd_render(args):
    book = book_dir(args.source, args.root)
    kind, src, spec = book_source(book)
    if kind != "pdf":
        sys.exit("page render only applies to PDF; for EPUB images use figures show")
    if args.pdf_page:
        first = args.pdf_page
    else:
        from .pdf import pdf_page_of

        if not spec:
            sys.exit("_meta/extract_spec.json is missing, so printed pages cannot be converted to PDF pages; "
                     "use --pdf-page instead")
        first = pdf_page_of(args.page, spec)
        if first is None:
            sys.exit(f"unrecognized page {args.page!r} (use a printed page like 9 or iv, or pdf29)")
    emit({"material": book.name, "pdf_page": first,
          "images": render_pdf_pages(src, first, args.count, args.scale, book.name)})


def register(sub):
    p = sub.add_parser("figures", help="figure index; view the original page of a figure")
    s = p.add_subparsers(dest="figures_cmd", required=True)
    q = s.add_parser("index", help="generate <book>/_meta/figures.md")
    q.add_argument("--source", required=True)
    q.add_argument("--root")
    q.set_defaults(fn=cmd_index)
    q = s.add_parser("show", help="render the original book page containing a figure")
    q.add_argument("--source", required=True)
    q.add_argument("--id", required=True, help='e.g. "Figure 2.2", "Listing 19.1"')
    q.add_argument("--pages", type=int, default=1,
                   help="number of pages to render starting at the caption page (use 2 when a figure or listing spans pages)")
    q.add_argument("--scale", type=float, default=2.0)
    q.add_argument("--root")
    q.set_defaults(fn=cmd_show)

    p = sub.add_parser("page", help="render original book pages")
    s = p.add_subparsers(dest="page_cmd", required=True)
    q = s.add_parser("render", help="render original book pages as PNG")
    q.add_argument("--source", required=True)
    g = q.add_mutually_exclusive_group(required=True)
    g.add_argument("--page", help="printed page, e.g. 9 or iv")
    g.add_argument("--pdf-page", type=int)
    q.add_argument("--count", type=int, default=1)
    q.add_argument("--scale", type=float, default=2.0)
    q.add_argument("--root")
    q.set_defaults(fn=cmd_render)
