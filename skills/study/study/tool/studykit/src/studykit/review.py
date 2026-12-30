"""Review scheduling (FSRS) for the learning workspace, across materials and types. Run at the workspace root or any subdirectory, or pass --root.

  studykit review today
  studykit review due [--date YYYY-MM-DD] [--source material] [--limit N] [--count]
  studykit review grade --file <material>/cards/<unit>.md --id <card id> --grade 0|1|2|3 [--date YYYY-MM-DD]
  studykit review queue [--date YYYY-MM-DD]
  studykit review units [--source material]
  studykit review sync [--source material] [--date YYYY-MM-DD]   sync progress table consolidated <-> reviewed according to consolidation

Grades: 0 forgot, 1 fuzzy, 2 remembered, 3 easy, corresponding to FSRS Again/Hard/Good/Easy.
Scheduling uses FSRS (py-fsrs, Anki's default spaced-repetition algorithm), scheduled by day: no minute-level learning steps; intervals are at least one day after each grade.
units outputs each unit's card consolidation: when every card in the unit has a current interval (due - last_review) >= MASTERED_INTERVAL days,
consolidated=true, and study-review sets the unit status to "reviewed" accordingly (otherwise it stays "consolidated").
JSON material is the material folder name; source is the card's source field.
Card format: see cards.py: `## card <id>` followed immediately by 8 `- key: value` metadata lines.
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import re
import sys
import tempfile

from fsrs import Card, Rating, Scheduler, State

from .common import emit, find_root, sources, workspace_file

HEAD = re.compile(r"^## card (\S+)\s*$")
META = re.compile(r"^- (\w+):\s*(.*?)\s*$")
QA = re.compile(r"\*\*Q:\*\*\s*(.*?)\s*\*\*A:\*\*\s*(.*)", re.S)
SCHED_KEYS = ("due", "stability", "difficulty", "reps", "lapses", "last_review")
UNIT = re.compile(r"^(?:ch|u)\d{2,3}$")
MASTERED_INTERVAL = 21  # days; a unit counts as "reviewed" (in long-term memory) only when all its cards reach this interval
RATINGS = {0: Rating.Again, 1: Rating.Hard, 2: Rating.Good, 3: Rating.Easy}
SCHEDULER = Scheduler(learning_steps=(), relearning_steps=(), enable_fuzzing=False)


def get_date(value):
    return dt.date.fromisoformat(value) if value else dt.date.today()


def parse(text):
    lines = text.split("\n")
    cards, cur, in_meta = [], None, False
    for i, raw in enumerate(lines):
        line = raw.rstrip("\r")
        m = HEAD.match(line)
        if m:
            cur = {"id": m.group(1), "meta": {}, "meta_idx": {}, "body": []}
            cards.append(cur)
            in_meta = True
            continue
        if cur is None:
            continue
        if in_meta:
            mm = META.match(line)
            if mm:
                cur["meta"][mm.group(1)] = mm.group(2)
                cur["meta_idx"][mm.group(1)] = i
                continue
            if line.strip() == "" and not cur["meta"]:
                continue
            in_meta = False
        cur["body"].append(line)
    return lines, cards


def card_sources(root):
    return [b for b in sources(root) if (b / "cards").is_dir()]


def card_files(src):
    return sorted(f for f in (src / "cards").glob("*.md") if UNIT.match(f.stem))


def num(v, default=0.0):
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def date_or_none(v):
    try:
        return dt.date.fromisoformat(v)
    except (TypeError, ValueError):
        return None


def card_view(root, path, card):
    body = "\n".join(card["body"]).strip()
    m = QA.search(body)
    front, back = (m.group(1), m.group(2)) if m else (body, "")
    meta = card["meta"]
    due, last = date_or_none(meta.get("due")), date_or_none(meta.get("last_review"))
    return {
        "material": path.parent.parent.name,
        "file": path.relative_to(root).as_posix(),
        "id": card["id"],
        "type": meta.get("type", "basic"),
        "source": meta.get("source", ""),
        "due": meta.get("due", ""),
        "stability": num(meta.get("stability")),
        "difficulty": num(meta.get("difficulty")),
        "reps": int(num(meta.get("reps"))),
        "lapses": int(num(meta.get("lapses"))),
        "last_review": meta.get("last_review", "-"),
        "interval": (due - last).days if due and last else 0,
        "front": front,
        "back": back,
    }


def all_cards(root, source_filter=None):
    out = []
    for src in card_sources(root):
        if source_filter and src.name != source_filter:
            continue
        for path in card_files(src):
            _, cards = parse(path.read_text(encoding="utf-8"))
            out.extend(card_view(root, path, c) for c in cards)
    return out


def at_noon(d: dt.date) -> dt.datetime:
    return dt.datetime(d.year, d.month, d.day, 12, tzinfo=dt.timezone.utc)


def schedule(card, grade, base):
    """card is the result of card_view; return the scheduling fields to write back."""
    reviewed = card["reps"] > 0 and card["stability"] > 0
    fc = Card(
        state=State.Review if reviewed else State.Learning,
        step=None if reviewed else 0,
        stability=card["stability"] if reviewed else None,
        difficulty=card["difficulty"] if reviewed else None,
        due=at_noon(date_or_none(card["due"]) or base),
        last_review=at_noon(date_or_none(card["last_review"])) if reviewed and date_or_none(card["last_review"]) else None,
    )
    new, _log = SCHEDULER.review_card(fc, RATINGS[grade], review_datetime=at_noon(base))
    due = max(new.due.date(), base + dt.timedelta(days=1))
    return {
        "due": due.isoformat(),
        "stability": f"{new.stability:.2f}",
        "difficulty": f"{new.difficulty:.2f}",
        "reps": card["reps"] + 1,
        "lapses": card["lapses"] + (1 if grade == 0 and reviewed else 0),
        "last_review": base.isoformat(),
        "interval": (due - base).days,
    }


def cmd_today(args):
    print(get_date(args.date).isoformat())


def cmd_due(args):
    root = find_root(args.root)
    today = get_date(args.date).isoformat()
    due = [c for c in all_cards(root, args.source) if c["due"] and c["due"] <= today]
    due.sort(key=lambda c: (c["due"], -c["difficulty"]))  # earliest due first; within the same day, harder first
    if args.count:
        by_source = {}
        for c in due:
            by_source[c["material"]] = by_source.get(c["material"], 0) + 1
        overdue = sum(1 for c in due if c["due"] < today)
        emit({"date": today, "due": len(due), "overdue": overdue, "by_material": by_source}, indent=None)
        return
    if args.limit:
        due = due[: args.limit]
    emit(due, indent=2)


def cmd_grade(args):
    root = find_root(args.root)
    path = workspace_file(root, args.file)
    if not path.is_relative_to(root) or not path.is_file():
        sys.exit(f"file is outside the workspace or does not exist: {args.file}")
    with open(path, encoding="utf-8", newline="") as f:  # do not translate newlines; preserve \r for writing back unchanged
        text = f.read()
    lines, cards = parse(text)
    target = next((c for c in cards if c["id"] == args.id), None)
    if target is None:
        sys.exit(f"card not found: {args.id}")
    missing = [k for k in SCHED_KEYS if k not in target["meta_idx"]]
    if missing:
        sys.exit(f"card is missing scheduling fields: {missing}")
    new = schedule(card_view(root, path, target), args.grade, get_date(args.date))
    for key in SCHED_KEYS:
        idx = target["meta_idx"][key]
        tail = "\r" if lines[idx].endswith("\r") else ""
        lines[idx] = f"- {key}: {new[key]}{tail}"
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:  # preserve the file's existing newline style
            f.write("\n".join(lines))
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    emit({"id": args.id, **new}, indent=None)


def unit_views(root, source_filter=None):
    """Consolidation status for each unit with cards (also used by progress sync)."""
    out = []
    for src in card_sources(root):
        if source_filter and src.name != source_filter:
            continue
        for path in card_files(src):
            _, cards = parse(path.read_text(encoding="utf-8"))
            views = [card_view(root, path, c) for c in cards]
            if not views:
                continue
            out.append({
                "material": src.name,
                "unit": path.stem,
                "cards": len(views),
                "min_interval": min(v["interval"] for v in views),
                "unreviewed": sum(1 for v in views if v["reps"] == 0),
                "consolidated": all(v["interval"] >= MASTERED_INTERVAL for v in views),
            })
    return out


def cmd_units(args):
    root = find_root(args.root)
    emit({"mastered_interval": MASTERED_INTERVAL, "units": unit_views(root, args.source)}, indent=None)


def cmd_sync(args):
    from .progress import sync_units

    root = find_root(args.root)
    changes = sync_units(root, args.source, get_date(args.date).isoformat())
    emit({"changes": changes}, indent=None)


def cmd_queue(args):
    root = find_root(args.root)
    base = get_date(args.date)
    today = base.isoformat()
    week = (base + dt.timedelta(days=7)).isoformat()
    for src in card_sources(root):
        rows, total, n_due, n_over, n_week = [], 0, 0, 0, 0
        upcoming = {}
        for path in card_files(src):
            _, cards = parse(path.read_text(encoding="utf-8"))
            c_total = c_due = c_over = c_week = 0
            for card in cards:
                due = card["meta"].get("due", "")
                c_total += 1
                if not due:
                    continue
                if due < today:
                    c_over += 1
                if due <= today:
                    c_due += 1
                elif due <= week:
                    c_week += 1
                    upcoming[due] = upcoming.get(due, 0) + 1
            rows.append((path.stem, c_total, c_due, c_over, c_week))
            total += c_total
            n_due += c_due
            n_over += c_over
            n_week += c_week
        out = [
            "# Review queue",
            "",
            f"> Generated by `studykit review queue`. Do not edit by hand. Updated: {today}",
            "",
            f"- Total cards: {total}",
            f"- Due today (including overdue): {n_due} (overdue {n_over})",
            f"- Due in the next 7 days: {n_week}",
            "",
            "## By unit",
            "",
            "| Unit | Cards | Due today | Overdue | Next 7 days |",
            "|---|---|---|---|---|",
        ]
        out += [f"| {r[0]} | {r[1]} | {r[2]} | {r[3]} | {r[4]} |" for r in rows]
        out += ["", "## Next 7 days", ""]
        out += [f"- {d}: {n} cards" for d, n in sorted(upcoming.items())] or ["- None"]
        (src / "review").mkdir(exist_ok=True)
        with open(src / "review" / "queue.md", "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(out) + "\n")
        print(f"{src.name}: {total} total, {n_due} due today, {n_week} due in the next 7 days")


def register(sub):
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--root", help="workspace root (directory containing _config/); if omitted, search upward from the current directory")
    p = sub.add_parser("review", help="spaced review scheduling")
    s = p.add_subparsers(dest="review_cmd", required=True)
    q = s.add_parser("today", parents=[common])
    q.add_argument("--date")
    q.set_defaults(fn=cmd_today)
    q = s.add_parser("due", parents=[common], help="list due cards (JSON)")
    q.add_argument("--date")
    q.add_argument("--source")
    q.add_argument("--limit", type=int, default=0)
    q.add_argument("--count", action="store_true")
    q.set_defaults(fn=cmd_due)
    q = s.add_parser("grade", parents=[common], help="grade a card and write back scheduling fields")
    q.add_argument("--file", required=True)
    q.add_argument("--id", required=True)
    q.add_argument("--grade", type=int, required=True, choices=[0, 1, 2, 3])
    q.add_argument("--date")
    q.set_defaults(fn=cmd_grade)
    q = s.add_parser("queue", parents=[common], help="refresh each material's review/queue.md")
    q.add_argument("--date")
    q.set_defaults(fn=cmd_queue)
    q = s.add_parser("units", parents=[common], help="card consolidation status per unit")
    q.add_argument("--source")
    q.set_defaults(fn=cmd_units)
    q = s.add_parser("sync", parents=[common], help="sync progress table consolidated <-> reviewed based on consolidation")
    q.add_argument("--source")
    q.add_argument("--date")
    q.set_defaults(fn=cmd_sync)
