"""Convert EPUB body HTML to block Markdown. Preprocessing uses BeautifulSoup, conversion uses markdownify.

  - h1–h6 are written as ##–###### (# is reserved for chapter titles); <pre> becomes a ``` code block with line breaks and indentation preserved, and curly quotes are normalized to straight quotes;
  - images are written as `<!-- img: package path -->`, followed by a bracketed alt marker when alt text exists, so `studykit figures` can locate the original image;
  - epub:type="pagebreak" / role="doc-pagebreak" become `<!-- p.N -->` page markers; hidden and aria-hidden elements are removed;
  - blocks are separated by a blank line; * and _ are not escaped (common in code identifiers).
"""
from __future__ import annotations

import posixpath
import re

from bs4 import BeautifulSoup, NavigableString
from markdownify import MarkdownConverter

PAGE_TOKEN = "⁣PAGE:{}⁣"
PAGE_RE = re.compile("⁣PAGE:([^⁣]*)⁣")
QUOTES = str.maketrans({"“": '"', "”": '"', "‘": "'", "’": "'"})
LIGATURES = str.maketrans({"ﬀ": "ff", "ﬁ": "fi", "ﬂ": "fl", "ﬃ": "ffi", "ﬄ": "ffl", "ﬅ": "st", "ﬆ": "st"})
MATH_OPS = {"×": "\\times ", "·": "\\cdot ", "−": "-", "≤": "\\le ", "≥": "\\ge ", "≠": "\\ne ",
            "±": "\\pm ", "∞": "\\infty ", "∑": "\\sum ", "→": "\\to ", "∈": "\\in "}


def _math_latex(el) -> str:
    ann = el.find("annotation", attrs={"encoding": re.compile("tex", re.I)})
    if ann and ann.get_text(strip=True):
        return ann.get_text(strip=True)
    if el.get("alttext"):
        return el.get("alttext").strip()
    node = el.find("semantics")
    if node and node.contents:
        node = node.contents[0]
    else:
        node = el

    def conv(n) -> str:
        if isinstance(n, NavigableString):
            return str(n)
        tag = getattr(n, "name", None)
        if tag in ("annotation", "annotation-xml"):
            return ""
        kids = [conv(c) for c in n.children]
        if tag in ("math", "mrow", "semantics", "mstyle", "mpadded", "menclose", "mphantom"):
            return "".join(kids)
        if tag in ("mi", "mn", "mo", "mtext", "ms"):
            t = n.get_text().strip()
            if tag == "mtext":
                return "\\text{" + t + "}"
            if tag == "mo":
                return MATH_OPS.get(t, t)
            return t
        if tag == "mfrac" and len(kids) >= 2:
            return f"\\frac{{{kids[0]}}}{{{kids[1]}}}"
        if tag == "msup" and len(kids) >= 2:
            return f"{{{kids[0]}}}^{{{kids[1]}}}"
        if tag == "msub" and len(kids) >= 2:
            return f"{{{kids[0]}}}_{{{kids[1]}}}"
        if tag == "msubsup" and len(kids) >= 3:
            return f"{{{kids[0]}}}_{{{kids[1]}}}^{{{kids[2]}}}"
        if tag == "msqrt":
            return "\\sqrt{" + "".join(kids) + "}"
        if tag == "mroot" and len(kids) >= 2:
            return f"\\sqrt[{kids[1]}]{{{kids[0]}}}"
        if tag == "mfenced":
            op, cl = n.get("open", "("), n.get("close", ")")
            return op + ",".join(kids) + cl
        if tag == "mtable":
            return "\\begin{matrix}" + " \\\\ ".join(kids) + "\\end{matrix}"
        if tag == "mtr":
            return " & ".join(k for k in kids if k)
        return "".join(kids)

    latex = re.sub(r"\s+", " ", conv(node)).strip()
    if not latex:
        return ""
    if el.get("display") == "block":
        return f" $$ {latex} $$ "
    return f" ${latex}$ "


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
        return f" <!-- img: {path} -->" + (f" [image: {alt}]" if alt else "") + " "

    convert_image = convert_img  # <image xlink:href> inside SVG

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
    for ruby in soup.find_all("ruby"):
        rt = ruby.find("rt")
        if rt is not None:
            reading = rt.get_text(strip=True)
            rt.extract()
            for rp in ruby.find_all("rp"):
                rp.decompose()
            base = "".join(ruby.get_text())
            ruby.replace_with(NavigableString(f"{base}({reading})" if reading else base))
    for math in reversed(soup.find_all("math")):
        latex = _math_latex(math)
        if latex:
            math.replace_with(NavigableString(latex))
        else:
            math.decompose()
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
    md = md.translate(LIGATURES)
    md = re.sub(r"[ \t]+\n", "\n", md)
    md = re.sub(r"\n{3,}", "\n\n", md)
    return md.strip()
