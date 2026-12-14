"""有文本层 PDF 的探测与分章提取。

子命令:
  studykit pdf textlayer <book.pdf> [--sample 20]      判断有没有文本层(扫描件没有)
  studykit pdf pages --pdf P.pdf --first A [--last B]  打印这些页的版面文本(读目录页、核对页脚页码用)
  studykit pdf find --pdf P.pdf --pattern "^第.+章" [--lines 3]   在每页前几行找正则,定位章节起始页
  studykit pdf extract --pdf P.pdf --out <书>/_text --spec spec.json   按 spec 拆成分章 Markdown

spec.json 示例:
{
  "page_offset": 18,        # 书印页码 = PDF 页码 - page_offset(正文)
  "body_start_pdf": 19,     # 从这一 PDF 页起使用阿拉伯数字页码
  "roman_offset": 2,        # 此页之前:罗马数字页码 = PDF 页码 - roman_offset
  "extra_header_footer": [], # 额外的页眉页脚正则(可选)
  "cjk": true,              # 可选,缺省时按全书 CJK 字符占比自动判断
  "chapters": [{"slug": "ch03-sidecar", "title": "Chapter 3: The Sidecar Pattern", "start": 39, "end": 48}]
}

文本层由 PDFium 的逐字坐标还原成等宽版面(见 pdftext.py),保留代码缩进。分章规则:
去页眉页脚;软连字符(U+2010/U+00AD)断词合并去掉连字符,行末 ASCII 连字符保留
(复合词不被破坏);缩进明显的块保留为 ``` 代码块并保持换行缩进;其余按段落重排;
短行单独成块且无句末标点的当作小标题;每页前插入 <!-- p.N --> 页码标记。

中日文排版模式:段落首行缩进而续行顶格;合并行时 CJK 字符之间不加空格,并去掉两端排版产生的空格;
字母间距文本(如 "f i e l d")合并;带行号的源码行("123: ...")及其续行、注释行
组成代码块;"2.5.1 xxx""第2章"式行为小标题;①/●式列表项和 "A xxx" 脚注单独成段。
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

from . import __version__, pdftext
from .common import emit, tool_dir

ROMAN = ["", "i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x", "xi", "xii", "xiii", "xiv",
         "xv", "xvi", "xvii", "xviii", "xix", "xx", "xxi", "xxii", "xxiii", "xxiv", "xxv", "xxvi",
         "xxvii", "xxviii", "xxix", "xxx"]

HDR_FTR = [
    re.compile(r"^\s*\S.*\|\s*(\d{1,4}|[ivxlc]{1,6})\s*$"),
    re.compile(r"^\s*(\d{1,4}|[ivxlc]{1,6})\s*\|\s*\S.*$"),
    re.compile(r"^\s*(\d{1,4}|[ivxlc]{1,6})\s*$"),
]
SLUG = re.compile(r"ch\d{2}-[a-z0-9]+(-[a-z0-9]+)*")
SENT_END = re.compile(r"[.!?:;)\"'”’…]$")
CODE_CHARS = re.compile(r"[$={}()<>;|\\/#]|--|::")
CODE_LINE = re.compile(r"^\$ |^[-\w.]+:(\s|$)|[={}<>;|\\]|--|::")
SOFT_HYPHENS = ("‐", "­")


# ---------- 文本层(带缓存:find/pages/extract 常对同一本书连续调用) ----------

def layout_pages(pdf: str | Path) -> tuple[list[str], list[list[int]], dict]:
    """(每页版面文本, 每页等宽字体行的行号, 过滤统计)。"""
    p = Path(pdf).resolve()
    if not p.is_file():
        sys.exit(f"找不到 PDF: {pdf}")
    st = p.stat()
    engine = Path(pdftext.__file__).read_bytes()  # 引擎代码一变,缓存自动失效
    key = hashlib.sha1(f"{__version__}|{p}|{st.st_size}|{st.st_mtime_ns}".encode() + engine).hexdigest()[:16]
    cache = tool_dir("cache") / f"layout-{key}.json"
    if cache.is_file():
        data = json.loads(cache.read_text(encoding="utf-8"))
        return data["pages"], data["mono"], data["stats"]
    pages, mono, stats = pdftext.document_layout(str(p))
    cache.write_text(json.dumps({"pages": pages, "mono": mono, "stats": stats}, ensure_ascii=False), encoding="utf-8")
    return pages, mono, stats


# ---------- 西文排版 ----------

def indent(line):
    return len(line) - len(line.lstrip(" "))


def running_head(line, label):
    """页眉页脚:本页书印页码单独成行,或与标题隔着 2 个以上空白(含全角空格)排在行首/行尾。"""
    if not label:
        return False
    s = line.strip()
    lab = re.escape(label)
    if re.fullmatch(lab, s, re.I) or re.match(rf"{lab}(\s{{2,}}|　)\S", s, re.I) \
            or re.search(rf"\S(\s{{2,}}|　){lab}$", s, re.I):
        return True
    # 标题较长时版面换算可能只剩 1 个空格;限定短行,避免误删以数字结尾的正文首行
    return len(s) <= 50 and not SENT_END.search(s[:-len(label)].rstrip()) and \
        bool(re.match(rf"{lab}\s\S", s, re.I) or re.search(rf"\S\s{lab}$", s, re.I))


def strip_header_footer(lines, extra, label=None):
    """返回保留下来的行号。"""
    pats = HDR_FTR + [re.compile(p) for p in extra]
    nonempty = [i for i, l in enumerate(lines) if l.strip()]
    edge = set(nonempty[:2] + nonempty[-2:])
    return [i for i, l in enumerate(lines)
            if not (i in edge and (running_head(l, label) or any(p.match(l) for p in pats)))]


def page_lines(text, extra, label, mono):
    """去掉页眉页脚后的行,以及每行是否为等宽字体(代码)。"""
    raw = [l.rstrip() for l in text.replace("\r", "").split("\n")]
    keep = strip_header_footer(raw, extra, label)
    mono = set(mono or ())
    return [raw[i] for i in keep], [i in mono for i in keep]


def join_prose(lines):
    out = ""
    for raw in lines:
        s = raw.strip()
        if not out:
            out = s
        elif out[-1] in SOFT_HYPHENS:
            out = out[:-1] + s
        elif out.endswith("-") and len(out) > 1 and out[-2].isalpha() and s[:1].islower():
            out += s
        else:
            out += " " + s
    return out


def split_paragraphs(block):
    """同一块内,上一行以句末标点结尾且明显短于本块最长行时视为段落边界。"""
    longest = max(len(l.strip()) for l in block)
    paras, cur = [], [block[0]]
    for prev, line in zip(block, block[1:]):
        if SENT_END.search(prev.strip()) and len(prev.strip()) < 0.7 * longest:
            paras.append(cur)
            cur = [line]
        else:
            cur.append(line)
    paras.append(cur)
    return paras


def convert_page(text, extra, label=None, mono=None):
    lines, is_mono = page_lines(text, extra, label, mono)
    nonblank = [l for l in lines if l.strip()]
    if not nonblank:
        return "", 0
    base = sorted(indent(l) for l in nonblank)[len(nonblank) // 4]  # 取偏小分位当作正文缩进
    out, i, code_blocks = [], 0, 0
    n = len(lines)
    while i < n:
        if not lines[i].strip():
            i += 1
            continue
        if indent(lines[i]) >= base + 3 or is_mono[i]:
            block, has_mono = [], is_mono[i]
            # 等宽块只收等宽行;缩进块遇到等宽行就断开(图题、说明不并进代码)
            while i < n and (not lines[i].strip()
                             or (is_mono[i] if has_mono else (indent(lines[i]) >= base + 3 and not is_mono[i]))):
                block.append(lines[i])
                i += 1
            while block and not block[-1].strip():
                block.pop()
            texts = [l.strip() for l in block if l.strip()]
            if has_mono:  # 等宽字体:代码,不再猜
                pass
            elif len(texts) <= 3 and all(len(t) <= 70 and not CODE_CHARS.search(t) for t in texts):
                out.extend("### " + t for t in texts)  # 居中的章题/小标题,不是代码
                continue
            elif not any(CODE_LINE.search(t) for t in texts) and \
                    sum(len(t.split()) for t in texts) / len(texts) >= 5:
                out.extend(join_prose(p) for p in split_paragraphs(texts))  # 缩进的引文/说明,是正文
                continue
            ind = min(indent(l) for l in block if l.strip())
            out.append("```\n" + "\n".join(l[ind:] if l.strip() else "" for l in block) + "\n```")
            code_blocks += 1
            continue
        block = []
        while i < n and lines[i].strip() and indent(lines[i]) < base + 3 and not is_mono[i]:
            block.append(lines[i])
            i += 1
        if len(block) == 1 and len(block[0].strip()) <= 80 and not SENT_END.search(block[0].strip()):
            out.append("### " + block[0].strip())
            continue
        for para in split_paragraphs(block):
            out.append(join_prose(para))
    return "\n\n".join(out), code_blocks


# ---------- 中日文排版 ----------

CJK = "　-〿぀-ヿ㐀-䶿一-鿿＀-￯"
CJK_CHAR = re.compile(f"[{CJK}]")
CJK_SPACE = re.compile(f"(?<=[{CJK}]) +(?=[{CJK}])")
MULTI_SPACE = re.compile(r"(?<=\S) {2,}(?=\S)")
LETTER_SPACED = re.compile(r"(?<![\w*])[A-Za-z0-9_*](?: [A-Za-z0-9_*]){2,}[A-Za-z0-9_]*(?![\w*])")
EMPTY_PARENS = re.compile(r"(?<=\w) ?\( \)")
CJK_SENT_END = re.compile(r"[。！？：；…”」』.!?:;]$")
NUM_CODE = re.compile(r"^\d{1,5}:(\s|$)")
COMMENT = re.compile(r"^(/\*|\*/|\*|//)")
SECTION = re.compile(r"^(第\s*\d+\s*章|\d+(\.\d+)+\s)")
LIST_ITEM = re.compile(r"^([①-⑳●•・■□◆]|[(（]\d+[)）])")
FOOTNOTE = re.compile(r"^[A-Z] [^\x00-\x7f]")
CAPTION = re.compile(r"^(图|表|代码清单)\s*\d+\.\d+　")


def width(line):
    return sum(2 if CJK_CHAR.match(c) else 1 for c in line)


def is_cjk_book(pages):
    text = "".join(pages)
    chars = sum(1 for c in text if not c.isspace())
    return chars > 0 and len(CJK_CHAR.findall(text)) / chars > 0.2


def norm_cjk(s):
    s = MULTI_SPACE.sub(" ", s)  # 版面对齐留下的多个空格(标题编号后、两端对齐)
    s = CJK_SPACE.sub("", s)
    s = LETTER_SPACED.sub(lambda m: m.group(0).replace(" ", ""), s)
    return EMPTY_PARENS.sub("()", s)


def join_cjk(parts):
    out = ""
    for s in parts:
        s = norm_cjk(s.strip())
        if not out:
            out = s
        elif CJK_CHAR.match(s[:1]) or CJK_CHAR.match(out[-1]) or out.endswith("_"):
            out += s
        else:
            out += " " + s
    return out


def convert_page_cjk(text, extra, label=None, mono=None):
    lines, is_mono = page_lines(text, extra, label, mono)
    nonblank = [l for l in lines if l.strip()]
    if not nonblank:
        return "", 0
    base = sorted(indent(l) for l in nonblank)[len(nonblank) // 4]
    full = 0.85 * max(width(l) for l in nonblank)  # 排满一行的宽度
    n = len(lines)
    out, code_blocks, i = [], 0, 0

    def special(j, after_blank):
        s = lines[j].strip()
        return (is_mono[j] or NUM_CODE.match(s) or LIST_ITEM.match(s) or CAPTION.match(s)
                or (after_blank and (FOOTNOTE.match(s) or SECTION.match(s))))

    def next_nonblank(j):
        while j < n and not lines[j].strip():
            j += 1
        return j

    while i < n:
        s = lines[i].strip()
        if not s:
            i += 1
            continue
        after_blank = i == 0 or not lines[i - 1].strip()
        if NUM_CODE.match(s) or is_mono[i]:
            block = []
            while i < n:
                t = lines[i].strip()
                if t and not (is_mono[i] or NUM_CODE.match(t) or COMMENT.match(t)
                              or (indent(lines[i]) > base and not CJK_CHAR.search(t))):
                    break
                if t:
                    block.append(lines[i])
                i += 1
            ind = min(indent(l) for l in block)
            out.append("```\n" + "\n".join(l[ind:] for l in block) + "\n```")
            code_blocks += 1
            continue
        if after_blank and SECTION.match(s) and len(s) <= 40 and not re.search("[。，]", s):
            out.append("### " + norm_cjk(s).replace("　", " "))  # 小节编号后的全角空格统一成半角
            i += 1
            continue
        if LIST_ITEM.match(s) or FOOTNOTE.match(s) or CAPTION.match(s):
            ind0, parts, last = indent(lines[i]), [s], lines[i]
            i += 1
            while True:  # 仅当上一行排满时才有续行
                j = next_nonblank(i)
                if j >= n or width(last) < full or base + 3 <= indent(lines[j]) <= ind0 or special(j, j > i):
                    break
                parts.append(lines[j])
                last = lines[j]
                i = j + 1
            out.append(join_cjk(parts))
            continue
        parts = [s]
        i += 1
        while True:
            j = next_nonblank(i)
            if j >= n:
                break
            if j > i and CJK_SENT_END.search(parts[-1].strip()):
                break  # 句末 + 空行:段落结束
            if indent(lines[j]) >= base + 3 or special(j, j > i):
                break
            parts.append(lines[j])
            i = j + 1
        out.append(join_cjk(parts))
    return "\n\n".join(out), code_blocks


# ---------- 页码 ----------

def page_label(pdf_no, spec):
    if pdf_no >= spec["body_start_pdf"]:
        return str(pdf_no - spec["page_offset"])
    k = pdf_no - spec.get("roman_offset", 0)
    return ROMAN[k] if 0 < k < len(ROMAN) else f"pdf{pdf_no}"


def pdf_page_of(label: str, spec) -> int | None:
    """书印页码(如 "9"、"iv")→ PDF 页码;认不出时返回 None。"""
    label = label.strip().lower().removeprefix("p.")
    if label.isdigit():
        return int(label) + spec["page_offset"]
    if label in ROMAN[1:]:
        return ROMAN.index(label) + spec.get("roman_offset", 0)
    if label.startswith("pdf") and label[3:].isdigit():
        return int(label[3:])
    return None


# ---------- 子命令 ----------

def cmd_textlayer(args):
    import pypdfium2 as pdfium

    doc = pdfium.PdfDocument(args.pdf)
    try:
        n = len(doc)
        idxs = sorted({round(i * (n - 1) / max(args.sample - 1, 1)) for i in range(min(args.sample, n))})
        counts = []
        for i in idxs:
            page = doc[i]
            tp = page.get_textpage()
            counts.append(len(tp.get_text_bounded().strip()))
            tp.close()
            page.close()
    finally:
        doc.close()
    avg = sum(counts) / max(len(counts), 1)
    good = sum(1 for c in counts if c >= 50) / max(len(counts), 1)
    emit({"pages": n, "sampled": len(counts), "avg_chars_per_page": round(avg, 1),
          "pages_with_text_ratio": round(good, 2), "has_text_layer": avg >= 100 and good >= 0.6}, indent=None)


def cmd_pages(args):
    pages, _, _ = layout_pages(args.pdf)
    last = args.last or args.first
    for no in range(args.first, min(last, len(pages)) + 1):
        print(f"===== PDF 第 {no} 页 =====")
        print(pages[no - 1])


def cmd_find(args):
    pages, _, _ = layout_pages(args.pdf)
    pat = re.compile(args.pattern, re.I)
    hits = []
    for no, text in enumerate(pages, 1):
        first = [l.strip() for l in text.split("\n") if l.strip()][: args.lines]
        if any(pat.search(l) for l in first):
            hits.append({"pdf_page": no, "head": first})
    emit({"total_pages": len(pages), "hits": hits})


def load_spec(path) -> dict:
    spec = json.loads(Path(path).read_text(encoding="utf-8"))
    bad = [c["slug"] for c in spec["chapters"] if not SLUG.fullmatch(c["slug"])]
    if bad:
        sys.exit(f"slug 必须形如 ch03-sidecar(ch + 两位数字 + 小写短横线标题):{bad}")
    return spec


def cmd_extract(args):
    spec = load_spec(args.spec)
    pages, mono, stats = layout_pages(args.pdf)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    extra = spec.get("extra_header_footer", [])
    cjk = spec.get("cjk")
    if cjk is None:
        cjk = is_cjk_book(pages)
    convert = convert_page_cjk if cjk else convert_page
    report = []
    for ch in spec["chapters"]:
        start, end = ch["start"], min(ch["end"], len(pages))
        parts = [f"# {ch['title']}", "",
                 f"页码范围:书印 {page_label(start, spec)}–{page_label(end, spec)}"
                 f"(PDF 第 {start}–{end} 页,page_offset = {spec['page_offset']})", ""]
        bad_pages, total_code, chars = [], 0, 0
        for no in range(start, end + 1):
            body, codes = convert(pages[no - 1], extra, page_label(no, spec), mono[no - 1])
            total_code += codes
            chars += len(body)
            if len(body) < 50 or "�" in body:
                bad_pages.append(page_label(no, spec))
            parts += [f"<!-- p.{page_label(no, spec)} -->", "", body, ""]
        path = out_dir / f"{ch['slug']}.md"
        path.write_text("\n".join(parts), encoding="utf-8", newline="\n")
        report.append({"file": path.name, "pages": end - start + 1, "chars": chars,
                       "code_blocks": total_code, "suspect_pages": bad_pages})
    rotated = [page_label(no, spec) for no in stats["rotated_pages"]]
    emit({"engine": f"studykit {__version__} (pdfium)", "cjk": bool(cjk),
          "rotated_text_pages": rotated,
          "dropped": {"outside_cropbox": stats["outside"], "overprint": stats["overprint"],
                      "control_chars": stats["control"], "rotated_chars": stats["rotated"]},
          "chapters": report})


def register(sub):
    p = sub.add_parser("pdf", help="PDF:文本层探测、版面文本、定位章节、分章提取")
    s = p.add_subparsers(dest="pdf_cmd", required=True)
    q = s.add_parser("textlayer", help="抽样判断有没有文本层")
    q.add_argument("pdf")
    q.add_argument("--sample", type=int, default=20)
    q.set_defaults(fn=cmd_textlayer)
    q = s.add_parser("pages", help="打印若干页的版面文本")
    q.add_argument("--pdf", required=True)
    q.add_argument("--first", type=int, required=True)
    q.add_argument("--last", type=int)
    q.set_defaults(fn=cmd_pages)
    q = s.add_parser("find", help="在每页前几行查找正则")
    q.add_argument("--pdf", required=True)
    q.add_argument("--pattern", required=True)
    q.add_argument("--lines", type=int, default=3)
    q.set_defaults(fn=cmd_find)
    q = s.add_parser("extract", help="按 spec 拆成分章 Markdown")
    q.add_argument("--pdf", required=True)
    q.add_argument("--out", required=True)
    q.add_argument("--spec", required=True)
    q.set_defaults(fn=cmd_extract)
