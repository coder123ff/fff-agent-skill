"""勘误表清单:跨资料列出 _meta/errata.md 里的条目,供批量复核(如 study-review action=errata)。

  studykit errata list [--status 待核实|已核实] [--source 资料] [--count]

只读,不改条目;复核后的更新由技能按 conventions.md「勘误表」的规则写回。
表格列:| id | 位置 | 类型 | 资料说法 | 权威说法 | 来源 | 状态 | 核对日期 |。
"""
from __future__ import annotations

import re
import sys

from .common import emit, find_root, sources

COLS = ["id", "位置", "类型", "资料说法", "权威说法", "来源", "状态", "核对日期"]
ROW = re.compile(r"^\|([^|]*)\|([^|]*)\|([^|]*)\|([^|]*)\|([^|]*)\|([^|]*)\|([^|]*)\|([^|]*)\|\s*$")
ID = re.compile(r"^E\d{2,}$")


def read_errata(src):
    f = src / "_meta" / "errata.md"
    out = []
    if not f.is_file():
        return out
    for line in f.read_text(encoding="utf-8").split("\n"):
        m = ROW.match(line.strip().rstrip("\r"))
        if not m:
            continue
        cells = [c.strip() for c in m.groups()]
        if ID.match(cells[0]):
            out.append({"material": src.name, **dict(zip(COLS, cells))})
    return out


def cmd_list(args):
    root = find_root(args.root)
    if args.status and args.status not in ("待核实", "已核实"):
        sys.exit(f"--status 取值 待核实/已核实,实际 {args.status!r}")
    rows = []
    for src in sources(root):
        if args.source and src.name != args.source:
            continue
        rows.extend(read_errata(src))
    if args.status:
        rows = [r for r in rows if r["状态"] == args.status]
    if args.count:
        by_material = {}
        for r in rows:
            by_material[r["material"]] = by_material.get(r["material"], 0) + 1
        emit({"count": len(rows), "by_material": by_material}, indent=None)
    else:
        emit(rows, indent=2)


def register(sub):
    p = sub.add_parser("errata", help="勘误表清单(跨资料)")
    s = p.add_subparsers(dest="errata_cmd", required=True)
    q = s.add_parser("list", help="列出勘误条目(JSON)")
    q.add_argument("--status")
    q.add_argument("--source")
    q.add_argument("--count", action="store_true")
    q.add_argument("--root")
    q.set_defaults(fn=cmd_list)