"""Reconstruct PDF text-layer layout: lay out per-character coordinates from PDFium (pypdfium2) as monospace text.

Why not use ready-made layout text: pdftotext cannot be installed via pip and drops code indentation;
pypdf's layout mode puts multiple text runs at the same x coordinate when CJK fonts switch (in testing it laid out "a、b、c" as "a、bc").
PDFium's per-character coordinates are reliable, so we do our own layout here and only handle what the chapter-splitting rules (pdf.py) need: lines, line-start indentation, intra-line whitespace, blank lines between paragraphs.

Rules:
- Take only characters inside the CropBox: hidden print information (such as encoded text outside the page bottom edge) leaves garbled lines;
- Keep the same character drawn repeatedly at the same position (bold, stroke effects) only once; deskew slightly skewed pages by the median character angle, and drop truly rotated text (sidebars) and count it;
- Use the height of the loose char box as the font size, not the PDF Tf size (many PDFs use text-matrix scaling and Tf stays 1);
- Cluster by baseline into lines, assigning superscripts and subscripts to their line;
- Detect a two-column page from a vertical gutter and lay out the left column before the right column;
- Convert line-start indentation to spaces by "column width": CJK books use half a Han character width per column, Latin books use the median body character width;
  monospace lines (code) use their own character width, so a 4-space indent is 4 columns;
- Within a line: insert a space when there is a visible gap between two characters (between CJK characters, only when the gap exceeds 1 character width),
  align to columns by x coordinate when the gap exceeds about 2 columns (tables, code comments, side-by-side labels in figures);
- Insert a blank line when the baseline distance between two lines exceeds 1.9 times the font size (between paragraphs, figures and body text).

Output: one string per page; also the set of line numbers of monospace lines on each page, for the chapter-splitting rules to recognize code blocks.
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
LINE_TOL = 0.45      # baseline diff < line height × this value: same line (accommodates superscripts/subscripts)
GAP_SPACE = 0.15     # letter gap > font size × this value: insert one space
GAP_CJK = 0.9        # between two CJK characters, insert a space only when gap > font size × this value (typesetting spacing does not count)
GAP_ALIGN = 2.2      # gap > column width × this value: align to columns by x coordinate
BLANK_LINE = 1.9     # line spacing > font size × this value: insert a blank line


@dataclass
class Char:
    c: str
    x: float      # starting pen position (origin x)
    x1: float     # right edge of the char box
    y: float      # baseline
    size: float   # font size (height of loose char box)
    wide: bool


def expand_ligatures(s: str) -> str:
    """Expand PDF ligature glyphs back into ordinary letters for searchability."""
    return "".join(LIGATURES.get(c, c) for c in s)


def _norm_angle(a: float) -> float:
    a = math.fmod(a, 2 * math.pi)
    if a > math.pi:
        a -= 2 * math.pi
    elif a < -math.pi:
        a += 2 * math.pi
    return a


def _chars(page: pdfium.PdfPage, stats: dict) -> list[Char]:
    tp = page.get_textpage()
    left, bottom, right, top = page.get_cropbox()
    raw_chars = []
    ox, oy = ctypes.c_double(), ctypes.c_double()
    try:
        for i in range(tp.count_chars()):
            if raw.FPDFText_IsGenerated(tp, i) == 1:  # spaces and line breaks inferred by PDFium itself
                continue
            code = raw.FPDFText_GetUnicode(tp, i)
            c = chr(code) if code < 0x110000 else "�"
            if c in SKIP:
                continue
            ang = _norm_angle(float(raw.FPDFText_GetCharAngle(tp, i)))
            x0, b, x1, t = tp.get_charbox(i, loose=True)
            raw.FPDFText_GetCharOrigin(tp, i, ox, oy)
            raw_chars.append((c, x0, b, x1, t, ox.value, oy.value, ang))
    finally:
        tp.close()
    upright = [r for r in raw_chars if abs(r[7]) <= 0.35]
    skew = statistics.median([r[7] for r in upright]) if upright else 0.0
    if abs(skew) < 0.005:
        skew = 0.0
    # A slight median rotation (a skewed scan) is corrected; characters rotated away from the page skew are sidebars.
    cos_a, sin_a = math.cos(-skew), math.sin(-skew)
    pcx, pcy = (left + right) / 2, (bottom + top) / 2
    out, seen = [], set()
    for c, x0, b, x1, t, x, y, ang in raw_chars:
        if abs(ang) > 0.35 or abs(_norm_angle(ang - skew)) > 0.12:
            stats["rotated"] += 1
            continue
        if c == "\x02":  # PDFium uses U+0002 for a line-end hyphen
            c = "-"
        c = LIGATURES.get(c, c)  # split ligatures back into ordinary letters for searchability
        if ord(c) < 0x20 and c != "\t":
            stats["control"] += 1
            continue
        if c.isspace() and c != "　":  # full-width space is typeset content (after figure numbers, headers); keep it
            c = " "
        if abs(skew) > 0.005:
            dx, dy = x - pcx, y - pcy
            x, y = pcx + dx * cos_a - dy * sin_a, pcy + dx * sin_a + dy * cos_a
            w = max(x1 - x0, 0.4 * max(t - b, 0.1))
            x1 = x + w * cos_a
            cx = x + w * cos_a / 2
            cy = y + max(t - b, 0.1) / 2
        else:
            cx, cy = (x0 + x1) / 2, (b + t) / 2
        if not (left - 1 <= cx <= right + 1 and bottom - 1 <= cy <= top + 1):
            stats["outside"] += 1
            continue
        key = (c, round(x), round(y))
        if c != " " and key in seen:
            stats["overprint"] += 1
            continue
        seen.add(key)
        out.append(Char(c, x, x1, y, max(t - b, 0.1), bool(WIDE.match(c))))
    return out


def _lines(chars: list[Char]) -> list[list[Char]]:
    lines: list[list[Char]] = []
    ref_y = ref_size = None
    for ch in sorted(chars, key=lambda k: (-k.y, k.x)):
        if lines and ref_y - ch.y < LINE_TOL * max(ch.size, ref_size):
            lines[-1].append(ch)
            if ch.c != " " and ch.size > ref_size:  # use the largest character in the line as its reference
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
    """Width of 1 column. CJK pages: half the median starting-pen spacing between adjacent Han characters (1 Han character = 2 columns); Latin pages: median starting-pen spacing of characters."""
    wide = [b.x - a.x for line in lines for a, b in zip(line, line[1:])
            if a.wide and b.wide and 0 < b.x - a.x < 1.5 * a.size]
    if len(wide) >= 20:
        return statistics.median(wide) / 2
    adv = [d for line in lines for d in _advances(line)]
    return statistics.median(adv) if adv else 5.0


def _advances(line: list[Char]) -> list[float]:
    """Starting-pen spacing between two adjacent non-whitespace characters on the same line (excluding pairs separated by a space character or an obvious gap)."""
    out = []
    for a, b in zip(line, line[1:]):
        if a.c == " " or b.c == " " or a.wide or b.wide:
            continue
        d = b.x - a.x
        if 0 < d < 1.2 * a.size:
            out.append(d)
    return out


def _code_prefix(line: list[Char]) -> list[Char]:
    """Part from line start to the first large gap (>1.5 font size): code lines often have marginal notes or Chinese comments in body font to the right."""
    solid = [k for k, ch in enumerate(line) if ch.c != " "]
    for a, b in zip(solid, solid[1:]):
        if line[b].x - line[a].x1 > 1.5 * line[a].size:
            return line[: a + 1]
    return line


def _mono_width(line: list[Char]) -> float | None:
    """Monospace lines (code): starting-pen spacing of adjacent characters in the leading code part is nearly constant. Returns the character width, or None if not monospace."""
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
    code_end = len(_code_prefix(line)) if run else 0  # after the code part (marginal notes), lay out by body-text rules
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
                n = max(col - cur, 0)  # code: strictly by column, preserving multiple spaces used for alignment
            elif gap > GAP_ALIGN * cw:
                n = max(col - cur, 1)
            elif prev.wide and ch.wide:
                n = 1 if gap > GAP_CJK * ch.size else 0
            elif prev.c.isascii() and prev.c.isdigit() and 0.7 * ch.size <= gap <= 1.05 * ch.size \
                    and (ch.wide or _cjk_line(line)):
                # 1 Han-character-wide space after a number (full-width space after figure and section numbers):
                # the full-width space left by CJK typesetting; the chapter rules rely on it to recognize captions
                parts.append("　")
                parts.append(ch.c)
                cur += 2 + (2 if ch.wide else len(ch.c))
                prev = ch
                continue
            elif len(prev.c) > 1 and gap < 0.4 * ch.size:  # ligature char boxes are narrow; don't add a stray space after them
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
    """A space character was explicitly present in the PDF (and it is not typesetting spacing between CJK characters)."""
    return any(ch.c == " " and a.x < ch.x < b.x for ch in line)


def _column_split(chars: list[Char], page_width: float) -> tuple[list[Char], list[Char]] | None:
    """Detect a two-column page from a vertical gutter with substantial text on both sides."""
    solid = [ch for ch in chars if ch.c != " "]
    if len(solid) < 20:
        return None
    intervals = sorted((ch.x, max(ch.x1, ch.x + 0.5)) for ch in solid)
    merged: list[list[float]] = []
    for a, b in intervals:
        if merged and a <= merged[-1][1] + 0.6:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    if len(merged) < 2:
        return None
    minx, maxx = merged[0][0], merged[-1][1]
    content_w = maxx - minx
    sizes = sorted(ch.size for ch in solid)
    med_size = sizes[len(sizes) // 2]
    best = None
    for i in range(len(merged) - 1):
        gap = merged[i + 1][0] - merged[i][1]
        if gap < max(8.0, 0.02 * page_width, 1.2 * med_size) or gap < 0.025 * content_w:
            continue
        mid = (merged[i][1] + merged[i + 1][0]) / 2
        left = [ch for ch in solid if ch.x < mid]
        right = [ch for ch in solid if ch.x >= mid]
        if len(left) < 0.2 * len(solid) or len(right) < 0.2 * len(solid):
            continue
        if len({round(ch.y / max(ch.size, 1)) for ch in left}) < 4 or \
                len({round(ch.y / max(ch.size, 1)) for ch in right}) < 4:
            continue
        ly0, ly1 = min(ch.y for ch in left), max(ch.y for ch in left)
        ry0, ry1 = min(ch.y for ch in right), max(ch.y for ch in right)
        overlap = min(ly1, ry1) - max(ly0, ry0)
        if overlap <= 0.5 * min(ly1 - ly0, ry1 - ry0):
            continue
        if best is None or gap > best[0]:
            best = (gap, mid)
    if best is None:
        return None
    mid = best[1]
    return [ch for ch in chars if ch.c == " " or ch.x < mid], [ch for ch in chars if ch.c != " " and ch.x >= mid]


def _layout_lines(chars: list[Char]) -> tuple[list[str], list[int]]:
    non_space = [ch for ch in chars if ch.c != " "]
    if not non_space:
        return [], []
    left = min(ch.x for ch in non_space)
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
    return out, mono_rows


def page_layout(page: pdfium.PdfPage, stats: dict) -> tuple[str, list[int]]:
    chars = _chars(page, stats)
    if not chars:
        return "", []
    _left, _bottom, right, _top = page.get_cropbox()
    split = _column_split(chars, max(right - _left, 1.0))
    if split:
        ll, lm = _layout_lines(split[0])
        rl, rm = _layout_lines(split[1])
        if ll and rl:
            return "\n".join(ll + [""] + rl), lm + [len(ll) + 1 + m for m in rm]
    lines, mono = _layout_lines(chars)
    return "\n".join(lines), mono


def _mono_runs(lines: list[list[Char]]) -> dict[int, tuple[float, float]]:
    """Group consecutive monospace lines into code blocks; returns {line index: (leftmost pen x of block, code char width)}.

    Short lines inside a block (such as a blank code line showing only a line number "6:") have too few characters to determine the font;
    if they have the same font size and no CJK, merge them into the surrounding block.
    The block's indentation is computed from its leftmost position, and each line in the block uses the code char width,
    so 2-space and 4-space indentation are preserved exactly.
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
    """Return (per-page text, per-page line numbers of monospace lines, filter stats)."""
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
