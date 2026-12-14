"""列出一个单元的小节,以及每节包含的图、表、代码清单、脚注和代码块,作为讲解的覆盖清单。

  studykit sections --source <资料> --unit ch02|u03 [--root <工作区根>]

单元文件按资料类型找:book、web 在 _text/,repo、topic 在 _units/。
用 markdown-it-py 把 Markdown 切成块,按 ##–###### 标题分小节(# 是单元标题,不算小节)。
单元内有 2 个以上带编号的标题(如 "2.5.1 SATB")时只认带编号的,避免把图中的标签碎片当成小节;
否则在出现至少 2 次的最浅一级标题处切分(如网页的 ## 切节、### 留在节内),更深的标题算节内内容。
第一个标题之前的内容记为"(开头)";元数据、链接清单之类的 HTML 注释不算正文。
"""
from __future__ import annotations

import re

from markdown_it import MarkdownIt

from .common import emit, source_dir, source_type, unit_file
from .figures import IMG, KIND, PAGE, _caption

NUMBERED = re.compile(r"^(\d+(?:\.\d+)+)\s+\S")
FOOTNOTE = re.compile(r"^[A-Z] [^\x00-\x7f]")  # 中文书页脚注 "A 详情请参考……";①式多是列表,不算
MD_IMG = re.compile(r"!\[[^\]]*\]\([^)\s]+\)")  # 网页快照用标准 Markdown 图片
COMMENT = re.compile(r"^(?:<!--.*?-->\s*)+$", re.S)
MD = MarkdownIt("commonmark").enable("table")


def blocks(text: str):
    """顶层块:[(类型, 源文本, 标题文字或 None, 标题级别)]。"""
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
             if kind == "heading" and level >= 2 and not _caption(src)]  # 被标成标题的图题不算小节
    numbered = [(i, t, lv) for i, t, lv in cands if NUMBERED.match(t)]
    if len(numbered) >= 2:
        cands = numbered
    else:
        levels = sorted({lv for _i, _t, lv in cands})
        cut = next((lv for lv in levels if sum(1 for c in cands if c[2] == lv) >= 2), levels[-1] if levels else 2)
        cands = [c for c in cands if c[2] <= cut]
    heads = [(i, t) for i, t, _lv in cands]
    depth = {i: lv - 1 for i, _t, lv in cands}
    bounds = [(-1, "(开头)")] + heads
    out, page = [], ""
    for k, (start, title) in enumerate(bounds):
        end = bounds[k + 1][0] if k + 1 < len(bounds) else len(bl)
        nm = NUMBERED.match(title)
        level = nm.group(1).count(".") + 1 if nm else depth.get(start)
        sec = {"title": title, "level": level, "pages": [page] if page else [], "chars": 0, "figures": [], "tables": [],
               "listings": [], "code_blocks": 0, "md_tables": 0, "footnotes": 0, "images": 0}
        for kind, src, htitle, _lv in bl[start + 1: end]:
            if kind == "heading" and htitle is not None and _lv == 1:
                continue  # 单元标题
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
                fid = f"{KIND[cap[0]]} {cap[1]}"
                key = {"图": "figures", "表": "tables", "代码清单": "listings"}[KIND[cap[0]]]
                sec[key].append(fid)
            elif FOOTNOTE.match(src) and len(src) < 300:
                sec["footnotes"] += 1
        if k == 0 and sec["chars"] < 80 and not any(sec[x] for x in ("figures", "tables", "listings", "code_blocks", "md_tables")):
            continue  # 开头只有标题和页码范围(或元数据注释),不单列
        out.append(sec)
    return out


def cmd_sections(args):
    src = source_dir(args.source, args.root)
    f = unit_file(src, args.unit)
    secs = split_sections(f.read_text(encoding="utf-8"))
    if source_type(src) != "book":  # 只有书有页码和图表编号,其余类型不输出这些恒为空的字段
        for s in secs:
            for key in ("pages", "figures", "tables", "listings", "footnotes"):
                s.pop(key, None)
    for i, s in enumerate(secs, 1):
        s["index"] = i
    emit({"material": src.name, "unit": args.unit, "file": f"{f.parent.name}/{f.name}", "sections": secs})


def register(sub):
    p = sub.add_parser("sections", help="一个单元的小节与每节的图表、代码清单、脚注")
    p.add_argument("--source", required=True)
    p.add_argument("--unit", required=True)
    p.add_argument("--root")
    p.set_defaults(fn=cmd_sections)
