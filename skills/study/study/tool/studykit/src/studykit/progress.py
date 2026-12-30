"""Progress table reading and state-transition validation. All status writes go through here; skills never edit the
table by hand.

  studykit progress set --source <material> --unit <unit> --status <status> [--mode <mode>] [--quiz <NN%>]
                        [--skip-audit] [--skip-quiz] [--no-cards] [--reason <text>] [--force]

Status chain: not-started → prepared → previewed → taught → quizzed → consolidated → reviewed; plus skipped.
Transition rules (matching the "Progress table" section of conventions.md):
- advance one step; book/web and repo u00 have no preparation step, so not-started → previewed is allowed;
- roll back any number of steps (redo teaching, preview, preparation, etc.);
- update columns in the same status (only mode/quiz, e.g. staying taught when a quiz fails);
- any status → skipped; skipped → not-started (restore); skipped → any other status is rejected;
- entering `quizzed` requires a passing quiz record in quizzes/<unit>.md and a passed teaching audit in sessions/;
- entering `consolidated` requires a valid, non-empty cards/<unit>.md;
- --skip-audit / --skip-quiz / --no-cards bypass their gate but require --reason, which is logged in today's session file;
- --force skips transition and gate validation (still validates status values and unit existence), for rare fix-up scenarios.
Updated column is written automatically with today's date. Writes are atomic (temp file + replace) and preserve the
file's existing newline style. `|` inside table cells is escaped as `\\|` so titles round-trip.
`studykit review sync` uses the same rules to sync consolidated ↔ reviewed.
"""
from __future__ import annotations

import datetime as dt
import os
import re
import sys
import tempfile
from pathlib import Path

from .common import UNIT, emit, find_root, source_dir, source_lookup, source_type

STATES = ["not-started", "prepared", "previewed", "taught", "quizzed", "consolidated", "reviewed"]
SKIPPED = "skipped"
MODES = ("explain-first", "ask-first")
PREP_TYPES = ("repo", "topic")  # types with a preparation step
ROW = re.compile(r"^\|([^|]*)\|([^|]*)\|([^|]*)\|([^|]*)\|([^|]*)\|([^|]*)\|\s*$")
QUIZ = re.compile(r"^\d{1,3}%$")
AUDIT_HEAD = re.compile(r"^## Teach audit (\S+)\s*$")


def no_prep(type_: str, unit: str) -> bool:
    """Whether the unit has no preparation step: all book/web units, and repo u00 (repository map)."""
    return type_ not in PREP_TYPES or (type_ == "repo" and unit == "u00")


def check_transition(current: str, target: str, type_: str, unit: str) -> str | None:
    """Return None if allowed, otherwise the rejection reason."""
    if target not in STATES and target != SKIPPED:
        return f"unknown status {target!r}; expected one of: {'/'.join(STATES + [SKIPPED])}"
    if current not in STATES and current != SKIPPED:
        return f"current status {current!r} in the table is invalid; fix the table first"
    if current == target:
        return None  # same-status update (mode/quiz column)
    if target == "prepared" and no_prep(type_, unit):
        return f"{type_} unit {unit} has no preparation step and cannot be set to prepared"
    if target == SKIPPED:
        return None
    if current == SKIPPED:
        return None if target == "not-started" else "restore a skipped unit to not-started before studying it"
    ci, ti = STATES.index(current), STATES.index(target)
    if ti < ci:
        return None  # roll back to redo
    if ti == ci + 1:
        return None
    if current == "not-started" and target == "previewed" and no_prep(type_, unit):
        return None
    return (f"cannot move directly from {current} to {target} (only one step forward, roll back to redo, "
            f"or skip after user confirmation)")


def _split_cells(raw: str) -> list[str] | None:
    """Split a pipe-table row into cells, honoring escaped pipes; older rows with unescaped pipes in the title keep
    working by treating the extra cells as part of the title."""
    s = raw.rstrip("\r").strip()
    if not (s.startswith("|") and s.endswith("|")):
        return None
    parts = re.split(r"(?<!\\)\|", s[1:-1])
    cells = [p.strip().replace("\\|", "|") for p in parts]
    if len(cells) == 6:
        return cells
    if len(cells) > 6:
        # Unit | Title | Status | Mode | Quiz | Updated, with unescaped pipes in Title (and possibly others)
        return [cells[0], " | ".join(cells[1:-4]), *cells[-4:]]
    return None


def _escape_cell(value: str) -> str:
    return value.replace("|", "\\|")


def read_table(src: Path):
    """Read progress.md and return (path, lines, rows). rows: unit id → {idx: line number, cells: 6 columns}.
    Preserves \\r so the file can be written back unchanged."""
    path = src / "_meta" / "progress.md"
    if not path.is_file():
        sys.exit(f"{src.name}/_meta/progress.md does not exist: the material has not been imported")
    with open(path, encoding="utf-8", newline="") as f:
        lines = f.read().split("\n")
    rows = {}
    for i, raw in enumerate(lines):
        cells = _split_cells(raw)
        if not cells:
            continue
        if UNIT.match(cells[0]):
            if cells[0] in rows:
                sys.exit(f"unit {cells[0]} appears on multiple rows in {src.name}/_meta/progress.md; fix the table first")
            rows[cells[0]] = {"idx": i, "cells": cells}
    return path, lines, rows


def write_table(path: Path, lines: list[str]) -> None:
    """Atomic write-back preserving the original newline style."""
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
            f.write("\n".join(lines))
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def set_row(lines: list[str], row: dict, *, status: str | None = None,
            mode: str | None = None, quiz: str | None = None, today: str | None = None) -> dict:
    """Update the status/mode/quiz/updated columns of one row and return a change summary. The caller validates the
    transition first."""
    cells = row["cells"]
    old = cells[2]
    if status is not None:
        cells[2] = status
    if mode is not None:
        cells[3] = mode
    if quiz is not None:
        cells[4] = quiz
    cells[5] = today or dt.date.today().isoformat()
    idx = row["idx"]
    tail = "\r" if lines[idx].endswith("\r") else ""
    lines[idx] = "| " + " | ".join(_escape_cell(c) for c in cells) + " |" + tail
    return {"unit": cells[0], "from": old, "to": cells[2], "mode": cells[3], "quiz": cells[4], "date": cells[5]}


def quiz_result(src: Path, unit: str) -> dict | None:
    """Latest round in quizzes/<unit>.md: parsed Result and Total (if any)."""
    path = src / "quizzes" / f"{unit}.md"
    if not path.is_file():
        return None
    lines = path.read_text(encoding="utf-8").split("\n")
    starts = [i for i, l in enumerate(lines) if re.match(r"^## Round\b", l)]
    if not starts:
        return None
    block = lines[starts[-1]:]
    rec: dict[str, str] = {"questions": 0}
    for raw in block[1:]:
        line = raw.strip()
        m = re.match(r"^(?:-\s*)?(Result|Total):\s*(.*)$", line)
        if m:
            rec[m.group(1).lower()] = m.group(2).strip()
        elif line.startswith("|") and not re.match(r"^\|\s*[-:]+\s*\|", line):
            if not line.lower().startswith("| #") and not line.lower().startswith("|#"):
                rec["questions"] += 1
    return rec


def latest_audit(src: Path, unit: str) -> dict | None:
    """Most recent `## Teach audit <unit>` section across sessions/*.md."""
    sessions = src / "sessions"
    if not sessions.is_dir():
        return None
    found = None
    for f in sorted(sessions.glob("*.md")):
        lines = f.read_text(encoding="utf-8").split("\n")
        i = 0
        while i < len(lines):
            m = AUDIT_HEAD.match(lines[i])
            if not m or m.group(1) != unit:
                i += 1
                continue
            j = i + 1
            while j < len(lines) and not lines[j].startswith("## "):
                j += 1
            rec: dict[str, str] = {"file": f.name}
            for raw in lines[i + 1:j]:
                mm = re.match(r"^-\s*([A-Za-z]+):\s*(.*?)\s*$", raw.strip())
                if mm:
                    rec[mm.group(1).lower()] = mm.group(2)
            found = rec
            i = j
    return found


def card_problems(src: Path, unit: str) -> list[str]:
    path = src / "cards" / f"{unit}.md"
    if not path.is_file():
        return [f"cards/{unit}.md does not exist"]
    from .cards import check, validate_values

    problems = check(path) + validate_values(path)
    if not problems and not re.search(r"^## card ", path.read_text(encoding="utf-8"), re.M):
        problems.append("card file is empty")
    return problems


def _gate_reasons(src: Path, unit: str, target: str, args) -> tuple[list[str], list[str]]:
    """Return (blocking errors, bypassed gate names) for entering target."""
    errors, skipped = [], []
    if target == "quizzed":
        audit = latest_audit(src, unit)
        if args.skip_audit:
            skipped.append("audit")
        elif not audit or audit.get("result", "").lower() != "passed":
            detail = "no teaching audit record" if not audit else f"latest audit result is {audit.get('result', 'missing')!r}"
            errors.append(f"cannot set quizzed: teaching audit not passed ({detail}); run the teach-audit stage first, "
                          f"or pass --skip-audit --reason \"...\"")
        quiz = quiz_result(src, unit)
        if args.skip_quiz:
            skipped.append("quiz")
        elif not quiz or quiz.get("result", "").lower() != "passed":
            detail = "no quiz record" if not quiz else f"latest quiz result is {quiz.get('result', 'missing')!r}"
            errors.append(f"cannot set quizzed: quiz not passed ({detail}); write the quiz result first, "
                          f"or pass --skip-quiz --reason \"...\"")
    if target == "consolidated":
        problems = card_problems(src, unit)
        if args.no_cards:
            skipped.append("cards")
        elif problems:
            errors.append(f"cannot set consolidated: cards invalid ({'; '.join(problems[:3])}); fix the cards, "
                          f"or pass --no-cards --reason \"...\"")
    return errors, skipped


def _log_skips(root: Path, src: Path, unit: str, target: str, skipped: list[str], reason: str) -> str:
    sessions = src / "sessions"
    sessions.mkdir(parents=True, exist_ok=True)
    path = sessions / f"{dt.date.today().isoformat()}.md"
    prefix = "" if not path.exists() or path.stat().st_size == 0 else "\n"
    block = (f"{prefix}## Progress skip {unit}\n"
             f"- Gates skipped: {', '.join(skipped)}\n"
             f"- Status: {src.name} {unit} → {target}\n"
             f"- Reason: {reason}\n")
    with open(path, "a", encoding="utf-8", newline="\n") as f:
        f.write(block)
    return path.relative_to(root).as_posix() if path.is_relative_to(root) else str(path)


def cmd_set(args):
    root = find_root(args.root)
    src = source_dir(args.source, args.root)
    type_ = source_type(src)
    if not UNIT.match(args.unit):
        sys.exit(f"unit id must look like ch03 or u03 (up to three digits), got {args.unit!r}")
    if args.status is None and args.mode is None and args.quiz is None:
        sys.exit("provide at least one of --status, --mode, or --quiz")
    if args.mode is not None and args.mode not in MODES:
        sys.exit(f"mode must be one of {'/'.join(MODES)}, got {args.mode!r}")
    if args.quiz is not None and (not QUIZ.match(args.quiz) or int(args.quiz[:-1]) > 100):
        sys.exit(f"quiz column must be 0% to 100%, got {args.quiz!r}")
    skip_flags = [n for n, on in (("skip-audit", args.skip_audit), ("skip-quiz", args.skip_quiz),
                                  ("no-cards", args.no_cards)) if on]
    if skip_flags and not (args.reason and args.reason.strip()):
        sys.exit(f"--reason is required with --{'/--'.join(skip_flags)}")
    path, lines, rows = read_table(src)
    if args.unit not in rows:
        sys.exit(f"unit {args.unit} not found in {src.name}/_meta/progress.md "
                 f"(existing: {', '.join(sorted(rows)) or 'none'})")
    row = rows[args.unit]
    current = row["cells"][2]
    skipped_gates: list[str] = []
    if args.status is not None and not args.force:
        why = check_transition(current, args.status, type_, args.unit)
        if why:
            sys.exit(f"{src.name} {args.unit}: {why}. Add --force only for intentional manual fixes")
        errors, skipped_gates = _gate_reasons(src, args.unit, args.status, args)
        if errors:
            sys.exit(f"{src.name} {args.unit}: " + "; ".join(errors))
    if skip_flags:
        skipped_gates = skipped_gates or [n for n, on in (("audit", args.skip_audit), ("quiz", args.skip_quiz),
                                                          ("cards", args.no_cards)) if on]
        _log_skips(root, src, args.unit, args.status or current, skipped_gates, args.reason.strip())
    changed = set_row(lines, row, status=args.status, mode=args.mode, quiz=args.quiz)
    write_table(path, lines)
    out = {"material": src.name, **changed,
           "forced": bool(args.force and args.status is not None and current != args.status)}
    if skipped_gates:
        out["skipped_gates"] = skipped_gates
    emit(out, indent=None)


def sync_units(root: Path, source_filter: str | None = None, today: str | None = None):
    """Sync consolidated ↔ reviewed from card consolidation status (used by review sync). Returns the change list."""
    from .review import unit_views  # delayed import to avoid a cycle

    changes = []
    for view in unit_views(root, source_filter):
        hits = source_lookup(root, view["material"])
        if len(hits) != 1:
            continue
        src = hits[0]
        if not (src / "_meta" / "progress.md").is_file():
            continue  # cards exist but progress table is missing (incomplete import)
        path, lines, rows = read_table(src)
        row = rows.get(view["unit"])
        if row is None:
            continue
        current = row["cells"][2]
        target = None
        if view["consolidated"] and current == "consolidated":
            target = "reviewed"
        elif not view["consolidated"] and current == "reviewed":
            target = "consolidated"
        if target is None:
            continue
        why = check_transition(current, target, source_type(src), view["unit"])
        if why:  # should not happen; skip conservatively and report
            changes.append({"material": src.name, "unit": view["unit"], "skipped": why})
            continue
        changed = set_row(lines, row, status=target, today=today)
        write_table(path, lines)
        changes.append({"material": src.name, **changed})
    return changes


def register(sub):
    p = sub.add_parser("progress", help="progress table state transitions (validated, gated, atomic write-back)")
    s = p.add_subparsers(dest="progress_cmd", required=True)
    q = s.add_parser("set", help="set the status/mode/quiz columns for one unit")
    q.add_argument("--source", required=True)
    q.add_argument("--unit", required=True)
    q.add_argument("--status")
    q.add_argument("--mode")
    q.add_argument("--quiz")
    q.add_argument("--skip-audit", action="store_true", help="skip the passed teaching-audit gate for quizzed (needs --reason)")
    q.add_argument("--skip-quiz", action="store_true", help="skip the passing quiz gate for quizzed (needs --reason)")
    q.add_argument("--no-cards", action="store_true", help="skip the valid-cards gate for consolidated (needs --reason)")
    q.add_argument("--reason", help="reason for skipping a gate; required with any skip flag and logged in today's session file")
    q.add_argument("--force", action="store_true",
                   help="skip transition and gate validation (still validates values); use only for rare manual fixes")
    q.add_argument("--root")
    q.set_defaults(fn=cmd_set)
