"""book 类型的图表清单与原书页面渲染。分章文本里图只剩标签碎片、版式会丢,讲到图和代码清单时要看原页面。

  studykit figures index --source <书>              扫描 _text/ 的图题,写 <书>/_meta/figures.md(生成文件,勿手改)
  studykit figures show --source <书> --id "图 2.2" [--pages 1] [--scale 2]
                                                渲染该图所在的原书页(PDF),或取出原图文件(EPUB),输出图片路径
  studykit page render --source <书> (--page 9 | --pdf-page 29) [--count 1] [--scale 2]
                                                渲染原书任意页为 PNG

图片写到系统临时目录下的 studykit/render/,两天后自动清理,不写进工作区。
--source 可以是书文件夹路径,也可以是工作区里的书文件夹名(配合 --root)。网页快照的图用 `studykit web images/image`。
"""
from __future__ import annotations

import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

from .common import emit, source_dir, source_type, tool_dir

CAPTION_CJK = re.compile(r"^(图|表|代码清单|清单|代码)\s*(\d+[.\-－]\d+)　\s*(.*)$")
CAPTION_CJK_SPACE = re.compile(r"^(图|表|代码清单|清单|代码)\s*(\d+[.\-－]\d+) +(\S.*)$")
CAPTION_WEST = re.compile(r"^(Figure|Fig\.|Table|Listing|Example)\s+(\d+[.\-]\d+)[.:]?\s+(.*)$")
PROSE_AFTER = re.compile(r"(shows?|illustrates?|depicts?|summari[sz]es|lists?|presents?|contains?|gives|is|are|was|has|"
                         r"and|or|in|on|of|from|to|with|for|above|below|again)\b", re.I)
KIND = {"图": "图", "表": "表", "代码清单": "代码清单", "清单": "代码清单", "代码": "代码清单",
        "Figure": "图", "Fig.": "图", "Table": "表", "Listing": "代码清单", "Example": "代码清单"}
PAGE = re.compile(r"^<!-- p\.(\S+) -->$")
IMG = re.compile(r"<!-- img: (\S+) -->")
CH_FILE = re.compile(r"^(ch\d{2})-.*\.md$")


@dataclass
class Figure:
    id: str        # 规范化编号,如 "图 2.2"、"代码清单 19.1"
    kind: str      # 图 / 表 / 代码清单
    title: str
    chapter: str   # chNN
    page: str      # 书印页码,EPUB 无页码时为空
    locator: str   # pdf:29 或 epub:<包内图片路径>,未找到时为空


def norm_id(s: str) -> str:
    """"图2.2" "图 2.2" "Figure 2.2" 都规范成同一个键。"""
    s = re.sub(r"\s+", "", s).lower()
    return s.replace("figure", "图").replace("fig.", "图").replace("table", "表").replace("listing", "代码清单")


def _caption(block: str):
    if block.startswith("```"):
        return None
    block = re.sub(r"^#{1,6}\s+", "", block)  # 西文排版会把短的图题行标成小标题
    first = block.split("\n", 1)[0].strip()
    m = CAPTION_CJK.match(first)
    if m:
        return m.group(1), m.group(2), m.group(3)
    m = CAPTION_CJK_SPACE.match(first)
    # EPUB 里全角空格会被规整成普通空格:"图 2.1 表示……。" 是正文,图题短且没有句号
    if m and len(block) <= 60 and "。" not in block:
        return m.group(1), m.group(2), m.group(3)
    m = CAPTION_WEST.match(first)
    # 西文没有全角空格可依赖:"Figure 3.1 shows how ..." 是正文。图题是单独一段、较短,
    # 编号后紧跟的不是正文常见的动词/介词
    if m and len(block) <= 160 and "\n" not in block.strip() and not PROSE_AFTER.match(m.group(3)):
        return m.group(1), m.group(2), m.group(3)
    return None


def book_dir(given: str, root: str | None) -> Path:
    """书的文件夹。导入过程中还没有 source.md,此时只要求文件夹里有原书;有 source.md 时类型必须是 book。"""
    book = source_dir(given, root)
    if (book / "_meta" / "source.md").is_file() and source_type(book) != "book":
        sys.exit(f"{book.name} 不是 book 类型的资料;figures 和 page 只适用于书(网页快照的图用 `studykit web images`)")
    return book


def book_source(book: Path):
    """返回 ("pdf", 路径, spec) 或 ("epub", 路径, None)。"""
    pdfs = sorted(book.glob("*.pdf"))
    epubs = sorted(book.glob("*.epub"))
    if len(pdfs) + len(epubs) != 1:
        sys.exit(f"{book} 下应恰好有一个原书文件(.pdf 或 .epub),实际 {[p.name for p in pdfs + epubs]}")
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
                near = blocks[max(i - 2, 0): i + 3]  # 图片标记通常紧挨在图题前后
                imgs = [x for b in near for x in IMG.findall(b)]
                locator = f"epub:{imgs[0]}" if imgs else ""
            figs.append(Figure(fid, KIND[word], re.sub(r"\s+", " ", title).strip()[:80], chapter, page, locator))
    return figs


def write_index(book: Path, figs: list[Figure]) -> Path:
    out = book / "_meta" / "figures.md"
    lines = [
        "# 图表清单",
        "",
        "> 由 `studykit figures index` 根据 `_text/` 的图题生成,请勿手改。"
        "看原图:`studykit figures show --source <书> --id \"图 2.2\"`。",
        "",
        "| 编号 | 类型 | 标题 | 章 | 书页 | 定位 |",
        "|---|---|---|---|---|---|",
    ]
    lines += [f"| {f.id} | {f.kind} | {f.title.replace('|', '/')} | {f.chapter} | {f.page} | {f.locator} |" for f in figs]
    out.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return out


# ---------- 渲染 ----------

def render_pdf_pages(pdf: Path, first: int, count: int, scale: float, stem: str) -> list[str]:
    import pypdfium2 as pdfium

    doc = pdfium.PdfDocument(str(pdf))
    paths = []
    try:
        n = len(doc)
        if not 1 <= first <= n:
            sys.exit(f"PDF 页码 {first} 超出范围 1–{n}")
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
        sys.exit(f"找不到 {args.id}。先运行 `studykit figures index --source {book.name}` 并查看 _meta/figures.md 里的编号")
    if not fig.locator:
        sys.exit(f"{fig.id} 没有定位信息(PDF 缺 _meta/extract_spec.json,或 EPUB 图题附近没有图片)")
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
        sys.exit("page render 只适用于 PDF;EPUB 的图用 figures show 取原图")
    if args.pdf_page:
        first = args.pdf_page
    else:
        from .pdf import pdf_page_of

        if not spec:
            sys.exit("缺少 _meta/extract_spec.json,无法把书印页码换算成 PDF 页码;改用 --pdf-page")
        first = pdf_page_of(args.page, spec)
        if first is None:
            sys.exit(f"认不出页码 {args.page!r}(书印页码如 9、iv,或 pdf29)")
    emit({"material": book.name, "pdf_page": first, "images": render_pdf_pages(src, first, args.count, args.scale, book.name)})


def register(sub):
    p = sub.add_parser("figures", help="图表清单;看某张图的原书页面")
    s = p.add_subparsers(dest="figures_cmd", required=True)
    q = s.add_parser("index", help="生成 <书>/_meta/figures.md")
    q.add_argument("--source", required=True)
    q.add_argument("--root")
    q.set_defaults(fn=cmd_index)
    q = s.add_parser("show", help="渲染某张图所在的原书页面")
    q.add_argument("--source", required=True)
    q.add_argument("--id", required=True, help='如 "图 2.2"、"代码清单 19.1"、"Figure 3.4"')
    q.add_argument("--pages", type=int, default=1, help="从图题所在页起渲染几页(图或代码跨页时用 2)")
    q.add_argument("--scale", type=float, default=2.0)
    q.add_argument("--root")
    q.set_defaults(fn=cmd_show)

    p = sub.add_parser("page", help="渲染原书页面")
    s = p.add_subparsers(dest="page_cmd", required=True)
    q = s.add_parser("render", help="渲染原书页为 PNG")
    q.add_argument("--source", required=True)
    g = q.add_mutually_exclusive_group(required=True)
    g.add_argument("--page", help="书印页码,如 9、iv")
    g.add_argument("--pdf-page", type=int)
    q.add_argument("--count", type=int, default=1)
    q.add_argument("--scale", type=float, default=2.0)
    q.add_argument("--root")
    q.set_defaults(fn=cmd_render)
