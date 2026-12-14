"""PDF 文本层的版面还原:用 PDFium(pypdfium2)给出的逐字坐标,排成等宽文本。

为什么不用现成的 layout 文本:pdftotext 不能 pip 安装,还会丢代码缩进;pypdf 的 layout 模式
在 CJK 字体切换处会把多段文字算到同一横坐标(实测把 "a、b、c" 排成 "a、bc")。PDFium 的逐字坐标可靠,
所以这里自己排版,只做分章规则(pdf.py)需要的事:行、行首缩进、行内空白、段间空行。

规则:
- 只取裁切框(CropBox)内的字符:印刷用的隐藏信息(如页面底边外的编码文字)会留下乱码行;
- 同一位置重复绘制的同一个字(加粗、描边效果)只保留一次;旋转文字(侧边栏)丢弃并计数;
- 字号取宽松字框(loose char box)的高度,不用 PDF 的 Tf 字号(很多 PDF 用文本矩阵缩放,Tf 恒为 1);
- 按基线聚类成行,上标、下标归入所在行;
- 行首缩进按"列宽"换算成空格:CJK 书列宽 = 汉字宽度的一半,西文书列宽 = 正文字符宽度的中位数;
  等宽字体的行(代码)按它自己的字宽换算,4 个空格的缩进就是 4 列;
- 行内:两字之间有可见空隙时补空格(CJK 字之间只在空隙超过 1 个字宽时才补),
  空隙超过约 2 列时按横坐标对齐到列(表格、代码注释、图中的并排标签);
- 两行基线距离超过 1.9 倍字号时插入空行(段落、图表与正文之间)。

输出:每页一个字符串;另给出每页里等宽字体行的行号集合,供分章规则识别代码块。
"""
from __future__ import annotations

import ctypes
import math
import re
import statistics
from dataclasses import dataclass

import pypdfium2 as pdfium
import pypdfium2.raw as raw

WIDE = re.compile("[ᄀ-ᅟ⺀-〾ぁ-㏿㐀-䶿一-鿿ꀀ-꓏가-힣豈-﫿︰-﹏＀-｠￠-￦]")
LIGATURES = {"ﬀ": "ff", "ﬁ": "fi", "ﬂ": "fl", "ﬃ": "ffi", "ﬄ": "ffl", "ﬅ": "st", "ﬆ": "st"}
SKIP = {"\r", "\n", "\x00", "￾", "￿"}
LINE_TOL = 0.45      # 基线差 < 行高 × 该值:同一行(容纳上标、下标)
GAP_SPACE = 0.15     # 字距 > 字号 × 该值:补一个空格
GAP_CJK = 0.9        # 两个 CJK 字之间,字距 > 字号 × 该值才补空格(排版的字间距不算)
GAP_ALIGN = 2.2      # 字距 > 列宽 × 该值:按横坐标对齐到列
BLANK_LINE = 1.9     # 行距 > 字号 × 该值:插入空行


@dataclass
class Char:
    c: str
    x: float      # 起笔位置(origin x)
    x1: float     # 字框右边
    y: float      # 基线
    size: float   # 字号(宽松字框高度)
    wide: bool


def _chars(page: pdfium.PdfPage, stats: dict) -> list[Char]:
    tp = page.get_textpage()
    left, bottom, right, top = page.get_cropbox()
    out, seen = [], set()
    ox, oy = ctypes.c_double(), ctypes.c_double()
    try:
        for i in range(tp.count_chars()):
            if raw.FPDFText_IsGenerated(tp, i) == 1:  # PDFium 自己推断补的空格和换行
                continue
            code = raw.FPDFText_GetUnicode(tp, i)
            c = chr(code) if code < 0x110000 else "�"
            if c in SKIP:
                continue
            ang = raw.FPDFText_GetCharAngle(tp, i)
            if ang > 0.01 and abs(ang - 2 * math.pi) > 0.01:
                stats["rotated"] += 1
                continue
            x0, b, x1, t = tp.get_charbox(i, loose=True)
            raw.FPDFText_GetCharOrigin(tp, i, ox, oy)
            cx, cy = (x0 + x1) / 2, (b + t) / 2
            if not (left - 1 <= cx <= right + 1 and bottom - 1 <= cy <= top + 1):
                stats["outside"] += 1
                continue
            if c == "\x02":  # PDFium 用 U+0002 表示行末连字符
                c = "-"
            c = LIGATURES.get(c, c)  # 连字拆回普通字母,便于搜索
            if ord(c) < 0x20 and c != "\t":
                stats["control"] += 1
                continue
            if c.isspace() and c != "　":  # 全角空格是排版内容(图题编号后、页眉),保留
                c = " "
            key = (c, round(ox.value), round(oy.value))
            if c != " " and key in seen:
                stats["overprint"] += 1
                continue
            seen.add(key)
            out.append(Char(c, ox.value, x1, oy.value, max(t - b, 0.1), bool(WIDE.match(c))))
    finally:
        tp.close()
    return out


def _lines(chars: list[Char]) -> list[list[Char]]:
    lines: list[list[Char]] = []
    ref_y = ref_size = None
    for ch in sorted(chars, key=lambda k: (-k.y, k.x)):
        if lines and ref_y - ch.y < LINE_TOL * max(ch.size, ref_size):
            lines[-1].append(ch)
            if ch.c != " " and ch.size > ref_size:  # 行的基准用本行最大的字
                ref_y, ref_size = ch.y, ch.size
        else:
            lines.append([ch])
            ref_y, ref_size = ch.y, ch.size
    out = []
    for line in lines:
        line.sort(key=lambda k: k.x)
        while line and line[0].c == " ":
            line.pop(0)
        if line:
            out.append(line)
    return out


def _col_width(lines: list[list[Char]]) -> float:
    """1 列的宽度。CJK 页:相邻汉字起笔间距的中位数的一半(1 个汉字 = 2 列);西文页:字符起笔间距的中位数。"""
    wide = [b.x - a.x for line in lines for a, b in zip(line, line[1:])
            if a.wide and b.wide and 0 < b.x - a.x < 1.5 * a.size]
    if len(wide) >= 20:
        return statistics.median(wide) / 2
    adv = [d for line in lines for d in _advances(line)]
    return statistics.median(adv) if adv else 5.0


def _advances(line: list[Char]) -> list[float]:
    """同一行里紧挨着的两个非空白字符的起笔间距(中间隔着空格字符或明显空隙的不算)。"""
    out = []
    for a, b in zip(line, line[1:]):
        if a.c == " " or b.c == " " or a.wide or b.wide:
            continue
        d = b.x - a.x
        if 0 < d < 1.2 * a.size:
            out.append(d)
    return out


def _code_prefix(line: list[Char]) -> list[Char]:
    """行首到第一个大空隙(>1.5 字号)为止的部分:代码行右侧常有正文字体的旁注或中文注释。"""
    solid = [k for k, ch in enumerate(line) if ch.c != " "]
    for a, b in zip(solid, solid[1:]):
        if line[b].x - line[a].x1 > 1.5 * line[a].size:
            return line[: a + 1]
    return line


def _mono_width(line: list[Char]) -> float | None:
    """等宽字体的行(代码):行首代码部分相邻字符的起笔间距几乎一样。返回字宽,不是则 None。"""
    line = _code_prefix(line)
    if any(ch.wide for ch in line):
        return None
    adv = _advances(line)
    if len(adv) < 6:
        return None
    adv.sort()
    lo, hi = adv[len(adv) // 10], adv[-1 - len(adv) // 10]
    return statistics.median(adv) if hi <= 1.06 * lo else None


def _render_line(line: list[Char], left: float, cw: float, run: tuple[float, float] | None) -> str:
    mono = run is not None
    code_end = len(_code_prefix(line)) if run else 0  # 代码部分之后(旁注)按正文规则排
    parts: list[str] = []
    cur = 0
    prev: Char | None = None
    for idx, ch in enumerate(line):
        if ch.c == " ":
            continue
        if run and idx >= code_end:
            run, mono = None, False
        if run:
            block_left, unit = run
            col = round((block_left - left) / cw) + round((ch.x - block_left) / unit)
        else:
            col = round((ch.x - left) / cw)
        if prev is None:
            n = max(col, 0)
        else:
            gap = ch.x - prev.x1
            if mono:
                n = max(col - cur, 0)  # 代码:严格按列,保留对齐用的多个空格
            elif gap > GAP_ALIGN * cw:
                n = max(col - cur, 1)
            elif prev.wide and ch.wide:
                n = 1 if gap > GAP_CJK * ch.size else 0
            elif prev.c.isascii() and prev.c.isdigit() and 0.7 * ch.size <= gap <= 1.05 * ch.size \
                    and (ch.wide or _cjk_line(line)):
                # 编号后空 1 个汉字宽(如 "图 2.2　标题"、"2.2　小节"):中文排版的全角空格,分章规则靠它认图题
                parts.append("　")
                parts.append(ch.c)
                cur += 2 + (2 if ch.wide else len(ch.c))
                prev = ch
                continue
            elif len(prev.c) > 1 and gap < 0.4 * ch.size:  # 连字的字框偏窄,别在它后面误加空格
                n = 0
            elif gap > GAP_SPACE * max(ch.size, prev.size) or _space_between(line, prev, ch):
                n = 1
            else:
                n = 0
        parts.append(" " * n)
        parts.append(ch.c)
        cur += n + (2 if ch.wide else len(ch.c))
        prev = ch
    return "".join(parts).rstrip()


def _cjk_line(line: list[Char]) -> bool:
    return any(ch.wide for ch in line)


def _space_between(line: list[Char], a: Char, b: Char) -> bool:
    """PDF 里显式写了空格字符(且不是 CJK 字之间的排版空格)。"""
    return any(ch.c == " " and a.x < ch.x < b.x for ch in line)


def page_layout(page: pdfium.PdfPage, stats: dict) -> tuple[str, list[int]]:
    chars = _chars(page, stats)
    if not chars:
        return "", []
    left = min(ch.x for ch in chars if ch.c != " ")
    lines = _lines(chars)
    cw = _col_width(lines)
    runs = _mono_runs(lines)
    out: list[str] = []
    mono_rows: list[int] = []
    prev_y = prev_size = None
    for k, line in enumerate(lines):
        size = statistics.median(ch.size for ch in line if ch.c != " ")
        y = max(line, key=lambda c: c.size).y
        if prev_y is not None and prev_y - y > BLANK_LINE * max(size, prev_size):
            out.append("")
        run = runs.get(k)
        if run:
            mono_rows.append(len(out))
        out.append(_render_line(line, left, cw, run))
        prev_y, prev_size = y, size
    return "\n".join(out), mono_rows


def _mono_runs(lines: list[list[Char]]) -> dict[int, tuple[float, float]]:
    """把连续的等宽字体行归成代码块,返回 {行号: (块最左起笔 x, 代码字宽)}。

    块内的短行(如只有行号的空代码行 "6:")字太少判断不了字体,只要字号相同、没有 CJK,也并入前后的块。
    整块的缩进按块最左边的位置算,块内各行按代码字宽算,这样 2 格、4 格缩进都原样保留。
    """
    widths = [_mono_width(line) for line in lines]
    sizes = [statistics.median(ch.size for ch in line if ch.c != " ") for line in lines]

    def short_ok(k, ref):
        line = _code_prefix(lines[k])
        return (widths[k] is None and not any(ch.wide for ch in line)
                and len([c for c in line if c.c != " "]) <= 12 and abs(sizes[k] - sizes[ref]) <= 0.1 * sizes[ref])

    runs: dict[int, tuple[float, float]] = {}
    k = 0
    while k < len(lines):
        if widths[k] is None:
            k += 1
            continue
        j = k + 1
        while j < len(lines) and (widths[j] is not None and abs(widths[j] - widths[k]) <= 0.05 * widths[k]
                                  or (short_ok(j, k) and j + 1 < len(lines) and widths[j + 1] is not None)):
            j += 1
        if j - k >= 2:
            unit = statistics.median(w for w in widths[k:j] if w)
            block_left = min(lines[m][0].x for m in range(k, j))
            for m in range(k, j):
                runs[m] = (block_left, unit)
        k = j
    return runs


def new_stats() -> dict:
    return {"rotated": 0, "outside": 0, "control": 0, "overprint": 0, "rotated_pages": []}


def document_layout(path: str) -> tuple[list[str], list[list[int]], dict]:
    """返回(每页文本, 每页等宽行的行号, 过滤统计)。"""
    doc = pdfium.PdfDocument(path)
    try:
        stats = new_stats()
        pages, monos = [], []
        for i in range(len(doc)):
            page = doc[i]
            before = stats["rotated"]
            text, mono = page_layout(page, stats)
            if stats["rotated"] > before:
                stats["rotated_pages"].append(i + 1)
            pages.append(text)
            monos.append(mono)
            page.close()
        return pages, monos, stats
    finally:
        doc.close()
