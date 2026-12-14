"""EPUB 分章提取:用 ebooklib 读包结构,用 htmlmd(BeautifulSoup + markdownify)转正文。

  studykit epub toc --epub B.epub          列出 spine 文档(序号、文件、字数、首个标题)和 TOC 条目,帮助决定分章
  studykit epub extract --epub B.epub --out <书>/_text --spec spec.json   按 spec 把 spine 区间合并成分章 Markdown

spec.json 示例:{"chapters": [{"slug": "ch01-intro", "title": "Chapter 1: Intro", "start": 5, "end": 7}]}
start/end 是 toc 输出里的 spine 序号(含两端)。

EPUB 没有稳定页码,所以每个 spine 文档开头写 <!-- doc: 文件名 -->,每个 h1-h4 标题写成 Markdown 标题;
带 epub:type="pagebreak" 页码标记的 EPUB 输出 <!-- p.N -->。图片写成 <!-- img: 路径 --> 标记(相对 OPF 所在目录)
(有 alt 时后跟 [图:alt]),供 `studykit figures` 定位原图。<pre> 保留为 ``` 代码块,列表、表格、段落按块输出。
"""
from __future__ import annotations

import posixpath
import re
import sys
import warnings
from pathlib import Path, PurePosixPath

import ebooklib
from ebooklib import epub

from .common import emit
from .htmlmd import html_to_md

SLUG = re.compile(r"ch\d{2}-[a-z0-9]+(-[a-z0-9]+)*")


def open_epub(path):
    with warnings.catch_warnings():  # ebooklib 对缺 NCX 等常见情况会发 UserWarning/FutureWarning
        warnings.simplefilter("ignore")
        try:
            return epub.read_epub(str(path), {"ignore_ncx": False})
        except Exception as e:  # noqa: BLE001
            sys.exit(f"读不了 EPUB:{path}:{e}")


class Book:
    """EPUB 的 spine 顺序、目录和正文。图片路径都相对 OPF 所在目录(ebooklib 的 item 名称)。"""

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
            if isinstance(n, tuple):  # (Section, [子节点])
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
    stem = lambda p: posixpath.splitext(p)[0]  # noqa: E731  部分 EPUB 的 TOC 写 .html 而 spine 是 .xhtml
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
        sys.exit(f"slug 必须形如 ch03-sidecar(ch + 两位数字 + 小写短横线标题):{bad}")
    b = Book(args.epub)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    report = []
    for ch in spec["chapters"]:
        parts = [f"# {ch['title']}", "", f"来源:EPUB spine 文档 {ch['start']}–{ch['end']}(有 <!-- p.N --> 标记处按书印页码引用;没有标记时用章名加小节标题)", ""]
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
    """按 `<!-- img: 路径 -->` 里的路径取出 EPUB 里的文件(图片)。"""
    item = open_epub(epub_path).get_item_with_href(member)
    if item is None:
        sys.exit(f"EPUB 里没有 {member}")
    return item.get_content()


def register(sub):
    p = sub.add_parser("epub", help="EPUB:目录与分章提取")
    s = p.add_subparsers(dest="epub_cmd", required=True)
    q = s.add_parser("toc", help="列出 spine 文档和 TOC")
    q.add_argument("--epub", required=True)
    q.set_defaults(fn=cmd_toc)
    q = s.add_parser("extract", help="按 spec 拆成分章 Markdown")
    q.add_argument("--epub", required=True)
    q.add_argument("--out", required=True)
    q.add_argument("--spec", required=True)
    q.set_defaults(fn=cmd_extract)
