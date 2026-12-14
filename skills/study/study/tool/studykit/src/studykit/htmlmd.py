"""EPUB 正文的 HTML → 分块 Markdown。预处理用 BeautifulSoup,转换用 markdownify。

  - h1–h6 写成 ##–######(# 留给章标题);<pre> 写成 ``` 代码块,换行和缩进不动,弯引号还原成直引号;
  - 图片写成 `<!-- img: 包内路径 -->`,有 alt 时后跟 `[图:alt]`,供 `studykit figures` 定位原图;
  - epub:type="pagebreak" / role="doc-pagebreak" 写成 `<!-- p.N -->` 页码标记;hidden、aria-hidden 的元素去掉;
  - 块之间空一行,不转义 * 和 _(代码标识符里很常见)。
"""
from __future__ import annotations

import posixpath
import re

from bs4 import BeautifulSoup
from markdownify import MarkdownConverter

PAGE_TOKEN = "⁣PAGE:{}⁣"
PAGE_RE = re.compile("⁣PAGE:([^⁣]*)⁣")
QUOTES = str.maketrans({"“": '"', "”": '"', "‘": "'", "’": "'"})


class _EpubConverter(MarkdownConverter):
    def __init__(self, doc_dir: str, **options):
        super().__init__(**options)
        self.doc_dir = doc_dir

    def convert_img(self, el, text, parent_tags):
        src = el.get("src") or el.get("xlink:href") or el.get("href") or ""
        if not src or src.startswith(("data:", "http:", "https:")) or "pre" in parent_tags:
            return ""
        path = posixpath.normpath(posixpath.join(self.doc_dir, src.split("#")[0]))
        alt = re.sub(r"\s+", " ", el.get("alt") or "").strip()
        return f" <!-- img: {path} -->" + (f" [图:{alt}]" if alt else "") + " "

    convert_image = convert_img  # SVG 里的 <image xlink:href>

    def convert_hN(self, n, el, text, parent_tags):
        return super().convert_hN(min(n + 1, 6), el, text, parent_tags)


def _prepare(soup: BeautifulSoup) -> None:
    for el in soup.find_all(True):
        if el.decomposed:
            continue
        kind = el.get("epub:type") or ""
        if "pagebreak" in kind or el.get("role") == "doc-pagebreak":
            label = re.sub(r"^(pg|p)(?=\w)", "", el.get("id") or el.get("aria-label") or el.get("title") or "")
            el.replace_with(PAGE_TOKEN.format(label) if label else "")
        elif el.has_attr("hidden") or el.get("aria-hidden") == "true":
            el.decompose()
    for pre in soup.find_all("pre"):
        for s in pre.find_all(string=True):
            s.replace_with(s.translate(QUOTES))


def html_to_md(raw: str, doc_dir: str = "") -> str:
    soup = BeautifulSoup(raw, "lxml")
    for tag in soup(["script", "style", "head"]):
        tag.decompose()
    _prepare(soup)
    body = soup.body or soup
    md = _EpubConverter(doc_dir, heading_style="ATX", bullets="-", escape_asterisks=False, escape_underscores=False,
                        escape_misc=False, table_infer_header=True, strip_pre="strip").convert_soup(body)
    md = PAGE_RE.sub(lambda m: f"\n\n<!-- p.{m.group(1)} -->\n\n", md)
    md = re.sub(r"[ \t]+\n", "\n", md)
    md = re.sub(r"\n{3,}", "\n\n", md)
    return md.strip()
