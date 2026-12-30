"""List all materials in the workspace, with each material's unit count and unit counts per status.

  studykit sources [--root <workspace root>]

A material = materials/<type>/<name>/ (containing _meta/source.md); the legacy layout (direct subdirectories of the root) is still supported with a migration notice.
Status comes from the _meta/progress.md table (the Unit column is chNN/uNN).
Subdirectories containing .pdf/.epub without source.md are listed as pending (books awaiting import).
"""
from __future__ import annotations

from .common import UNIT, emit, find_root, contract_problems, layout_problems, read_meta, sources


def progress(src):
    from .progress import read_table  # reuse the escaped-pipe-aware table parser

    f = src / "_meta" / "progress.md"
    rows = []
    if f.is_file():
        _path, _lines, table = read_table(src)
        for unit, row in table.items():
            cells = row["cells"]
            if UNIT.match(cells[0]):
                rows.append({"unit": cells[0], "title": cells[1], "status": cells[2]})
    return rows


def cmd_sources(args):
    root = find_root(args.root)
    out = []
    for src in sources(root):
        meta = read_meta(src)
        rows = progress(src)
        counts = {}
        for r in rows:
            counts[r["status"] or "unknown"] = counts.get(r["status"] or "unknown", 0) + 1
        out.append({"material": src.name, "type": meta.get("type", ""), "genre": meta.get("genre", ""),
                    "title": meta.get("title", ""), "path": src.relative_to(root).as_posix(),
                    "units": len(rows), "status": counts})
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
    p = sub.add_parser("sources", help="list all materials and unit counts per status")
    p.add_argument("--root")
    p.set_defaults(fn=cmd_sources)
