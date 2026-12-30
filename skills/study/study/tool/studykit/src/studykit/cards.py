"""Card file format check. This module is the authoritative definition of the card format.

  studykit cards check <cards/<unit>.md> [...] [--root <workspace root>]

Units are chNN (book) or uNN (repo, web, topic).
Checks: ids are unique and shaped like <unit>-NNN, with the prefix matching the filename; the 8 metadata fields
(type source due stability difficulty reps lapses last_review) are present in fixed order; due is a valid date,
last_review is a valid date or `-` (never reviewed); stability and difficulty are non-negative numbers, reps and lapses are non-negative integers;
type is basic/cloze; **Q:** and **A:** exist; cloze contains {{cN::...}}.
See review.py (FSRS) for the meaning of scheduling fields. Initial values for a new card: due today, stability 0, difficulty 0, reps 0, lapses 0, last_review -.
Problems are printed one per line and the command exits with code 1.
"""
from __future__ import annotations

import datetime as dt
import re
import sys
from pathlib import Path

from .common import find_root, workspace_file

ORDER = ["type", "source", "due", "stability", "difficulty", "reps", "lapses", "last_review"]
NEW_CARD = {"stability": "0", "difficulty": "0", "reps": "0", "lapses": "0", "last_review": "-"}
HEAD = re.compile(r"^## card ((?:ch|u)\d{2,3}-\d{3})\s*$")
UNIT_STEM = re.compile(r"^(?:ch|u)\d{2,3}$")
META = re.compile(r"^- (\w+): (.*?)\s*$")


def check(path: Path):
    problems, seen = [], set()
    cur, keys, body, meta = None, [], [], {}
    in_meta = False

    def close():
        if cur is None:
            return
        if keys != ORDER:
            problems.append(f"{cur}: metadata fields or order wrong; expected {ORDER}, got {keys}")
        text = "\n".join(body)
        if "**Q:**" not in text or "**A:**" not in text:
            problems.append(f"{cur}: missing **Q:** or **A:**")
        if meta.get("type") == "cloze" and not re.search(r"\{\{c\d+::.+?\}\}", text):
            problems.append(f"{cur}: cloze card missing {{{{c1::...}}}}")

    for raw in path.read_text(encoding="utf-8").split("\n"):
        line = raw.rstrip("\r")
        m = HEAD.match(line)
        if line.startswith("## card"):
            close()
            if not m:
                problems.append(f"bad heading format: {line!r}")
                cur, keys, body, meta = None, [], [], {}
                continue
            cur = m.group(1)
            if UNIT_STEM.match(path.stem) and not cur.startswith(path.stem + "-"):
                problems.append(f"{cur}: id prefix does not match filename {path.stem}")
            if cur in seen:
                problems.append(f"{cur}: duplicate id")
            seen.add(cur)
            keys, body, meta, in_meta = [], [], {}, True
            continue
        if cur is None:
            continue
        mm = META.match(line) if in_meta else None
        if mm:
            keys.append(mm.group(1))
            meta[mm.group(1)] = mm.group(2)
            continue
        if in_meta and not line.strip() and not keys:
            continue
        in_meta = False
        body.append(line)
    close()
    if not seen:
        problems.append("no cards found in file")
    return problems


def validate_values(path: Path):
    """Second pass: check each card's values are valid."""
    problems = []
    cur, vals = None, {}
    for raw in path.read_text(encoding="utf-8").split("\n") + ["## card END"]:
        line = raw.rstrip("\r")
        if line.startswith("## card"):
            if cur:
                try:
                    dt.date.fromisoformat(vals.get("due", ""))
                except ValueError:
                    problems.append(f"{cur}: due is not a valid date: {vals.get('due')!r}")
                for k in ("reps", "lapses"):
                    if not re.fullmatch(r"\d+", vals.get(k, "")):
                        problems.append(f"{cur}: {k} should be a non-negative integer, got {vals.get(k)!r}")
                for k in ("stability", "difficulty"):
                    if not re.fullmatch(r"\d+(\.\d+)?", vals.get(k, "")):
                        problems.append(f"{cur}: {k} should be a non-negative number, got {vals.get(k)!r}")
                last = vals.get("last_review", "")
                if last != "-":
                    try:
                        dt.date.fromisoformat(last)
                    except ValueError:
                        problems.append(f"{cur}: last_review should be a date or -, got {last!r}")
                if vals.get("type") not in ("basic", "cloze"):
                    problems.append(f"{cur}: type should be basic or cloze, got {vals.get('type')!r}")
            m = HEAD.match(line)
            cur, vals = (m.group(1) if m else None), {}
            continue
        mm = META.match(line)
        if cur and mm and mm.group(1) in ORDER:
            vals.setdefault(mm.group(1), mm.group(2))
    return problems


def workspace_root(given: str | None) -> Path | None:
    """Use --root if given; otherwise the first directory from the current directory upward containing `_config/`; if none, None (look only relative to the current directory)."""
    if given:
        return Path(given).resolve()
    here = Path.cwd().resolve()
    for d in (here, *here.parents):
        if (d / "_config").is_dir():
            return d
    return None


def cmd_check(args):
    root = find_root(args.root) if args.root else workspace_root(args.root)
    bad = 0
    for arg in args.files:
        p = Path(arg)
        if not p.is_file() and not p.is_absolute() and root:
            p = workspace_file(root, arg)  # relative path: if not found in cwd, resolve via workspace root and material name
        if not p.is_file():
            print(f"{p}: file not found")
            bad += 1
            continue
        problems = check(p) + validate_values(p)
        count = len(re.findall(r"^## card ", p.read_text(encoding="utf-8"), re.M))
        if problems:
            bad += 1
            print(f"{p}: {count} cards, {len(problems)} issue(s)")
            for x in problems:
                print("  -", x)
        else:
            print(f"{p}: {count} cards, all checks passed")
    sys.exit(1 if bad else 0)


def register(sub):
    p = sub.add_parser("cards", help="card format check")
    s = p.add_subparsers(dest="cards_cmd", required=True)
    q = s.add_parser("check", help="check card files")
    q.add_argument("files", nargs="+")
    q.add_argument("--root", help="workspace root: resolve relative file paths against it when not found in the current directory")
    q.set_defaults(fn=cmd_check)
