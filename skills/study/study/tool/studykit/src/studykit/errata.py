"""Errata listing: list entries from `_meta/errata.md` across materials for batch verification (e.g.
study-review action=errata).

  studykit errata list [--status unverified|verified] [--source <material>] [--count]

Read-only; it does not modify entries. Skills write updated entries following the rules in the "Errata" section of
conventions.md.
Table columns: | id | location | kind | material_claim | authority_claim | source | status | checked |.
"""
from __future__ import annotations

import re
import sys

from .common import emit, find_root, sources

COLS = ["id", "location", "kind", "material_claim", "authority_claim", "source", "status", "checked"]
STATUSES = ("unverified", "verified")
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
    if args.status and args.status not in STATUSES:
        sys.exit(f"--status must be one of {'/'.join(STATUSES)}, got {args.status!r}")
    rows = []
    for src in sources(root):
        if args.source and src.name != args.source:
            continue
        rows.extend(read_errata(src))
    if args.status:
        rows = [r for r in rows if r["status"] == args.status]
    if args.count:
        by_material = {}
        for r in rows:
            by_material[r["material"]] = by_material.get(r["material"], 0) + 1
        emit({"count": len(rows), "by_material": by_material}, indent=None)
    else:
        emit(rows, indent=2)


def register(sub):
    p = sub.add_parser("errata", help="errata listing across materials")
    s = p.add_subparsers(dest="errata_cmd", required=True)
    q = s.add_parser("list", help="list errata entries (JSON)")
    q.add_argument("--status")
    q.add_argument("--source")
    q.add_argument("--count", action="store_true")
    q.add_argument("--root")
    q.set_defaults(fn=cmd_list)
