"""列出工作区里的全部资料,以及每份资料的单元数和各状态的单元数。

  studykit sources [--root <工作区根>]

资料 = materials/<类型>/<资料名>/(含 _meta/source.md);旧布局(根的直接子目录)兼容并提示迁移。
状态取自 _meta/progress.md 的表格("单元"列为 chNN/uNN)。
含 .pdf/.epub 但没有 source.md 的子目录列为 pending(待导入的书)。
"""
from __future__ import annotations

import re

from .common import UNIT, emit, find_root, contract_problems, layout_problems, read_meta, sources

ROW = re.compile(r"^\|\s*((?:ch|u)\d{2})\s*\|\s*([^|]*?)\s*\|\s*([^|]*?)\s*\|")


def progress(src):
    f = src / "_meta" / "progress.md"
    rows = []
    if f.is_file():
        for line in f.read_text(encoding="utf-8").split("\n"):
            m = ROW.match(line.strip())
            if m and UNIT.match(m.group(1)):
                rows.append({"unit": m.group(1), "title": m.group(2), "status": m.group(3)})
    return rows


def cmd_sources(args):
    root = find_root(args.root)
    out = []
    for src in sources(root):
        meta = read_meta(src)
        rows = progress(src)
        counts = {}
        for r in rows:
            counts[r["status"] or "未知"] = counts.get(r["status"] or "未知", 0) + 1
        out.append({"material": src.name, "type": meta.get("type", ""), "title": meta.get("title", ""),
                    "path": src.relative_to(root).as_posix(), "units": len(rows), "status": counts})
    candidates = list(root.iterdir())
    mroot = root / "materials"
    if mroot.is_dir():
        for tdir in sorted(mroot.iterdir()):
            if tdir.is_dir() and not tdir.name.startswith(("_", ".")):
                candidates.extend(tdir.iterdir())
    pending = [d.relative_to(root).as_posix() for d in sorted(candidates)
               if d.is_dir() and not d.name.startswith(("_", ".")) and not (d / "_meta" / "source.md").is_file()
               and (any(d.glob("*.pdf")) or any(d.glob("*.epub")))]
    emit({"root": str(root), "materials": out, "pending_books": pending, "layout_problems": layout_problems(root),
          "contract_problems": contract_problems(root)})


def register(sub):
    p = sub.add_parser("sources", help="列出全部资料及各状态的单元数")
    p.add_argument("--root")
    p.set_defaults(fn=cmd_sources)
