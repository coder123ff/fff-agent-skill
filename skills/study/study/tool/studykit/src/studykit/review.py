"""学习工作区的复习调度(FSRS),跨资料、跨类型。在工作区根目录或其任意子目录运行,或加 --root。

  studykit review today
  studykit review due [--date YYYY-MM-DD] [--source 资料] [--limit N] [--count]
  studykit review grade --file <资料>/cards/<单元>.md --id <卡片id> --grade 0|1|2|3 [--date YYYY-MM-DD]
  studykit review queue [--date YYYY-MM-DD]
  studykit review units [--source 资料]
  studykit review sync [--source 资料] [--date YYYY-MM-DD]   按巩固情况同步进度表 已沉淀 ↔ 已复习

评分:0 忘了, 1 模糊, 2 想起, 3 轻松,对应 FSRS 的 Again/Hard/Good/Easy。
调度用 FSRS(py-fsrs,Anki 默认的间隔重复算法),按天调度:不使用分钟级的学习步,每次评分后下一次至少隔一天。
units 输出每个单元卡片的巩固情况:该单元所有卡当前间隔(due − last_review)>= MASTERED_INTERVAL 天时
consolidated=true,study-review 据此把单元状态设为"已复习"(否则保持"已沉淀")。
JSON 里的 material 是资料文件夹名;source 是卡片的出处字段。
卡片格式见 cards.py:`## card <id>` 后紧跟 8 行 `- key: value` 元数据。
"""
from __future__ import annotations

import argparse
import datetime as dt
import re
import sys

from fsrs import Card, Rating, Scheduler, State

from .common import emit, find_root, sources, workspace_file

HEAD = re.compile(r"^## card (\S+)\s*$")
META = re.compile(r"^- (\w+):\s*(.*?)\s*$")
QA = re.compile(r"\*\*Q:\*\*\s*(.*?)\s*\*\*A:\*\*\s*(.*)", re.S)
SCHED_KEYS = ("due", "stability", "difficulty", "reps", "lapses", "last_review")
UNIT = re.compile(r"^(?:ch|u)\d{2}$")
MASTERED_INTERVAL = 21  # 天;一个单元所有卡的间隔都达到它,才算"已复习"(进入长期记忆)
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
    """card 是 card_view 的结果;返回要写回的调度字段。"""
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
    due.sort(key=lambda c: (c["due"], -c["difficulty"]))  # 先到期的先复习,同一天里难的先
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
        sys.exit(f"文件不在工作区内或不存在: {args.file}")
    with open(path, encoding="utf-8", newline="") as f:  # 不转换换行,保留 \r 以便原样写回
        text = f.read()
    lines, cards = parse(text)
    target = next((c for c in cards if c["id"] == args.id), None)
    if target is None:
        sys.exit(f"找不到卡片: {args.id}")
    missing = [k for k in SCHED_KEYS if k not in target["meta_idx"]]
    if missing:
        sys.exit(f"卡片缺少调度字段: {missing}")
    new = schedule(card_view(root, path, target), args.grade, get_date(args.date))
    for key in SCHED_KEYS:
        idx = target["meta_idx"][key]
        tail = "\r" if lines[idx].endswith("\r") else ""
        lines[idx] = f"- {key}: {new[key]}{tail}"
    with open(path, "w", encoding="utf-8", newline="") as f:  # 原样保留文件已有的换行风格
        f.write("\n".join(lines))
    emit({"id": args.id, **new}, indent=None)


def unit_views(root, source_filter=None):
    """每个有卡片的单元的巩固情况(progress sync 也用)。"""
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
            "# 复习队列",
            "",
            f"> 由 `studykit review queue` 自动生成,请勿手改。更新日期:{today}",
            "",
            f"- 卡片总数:{total}",
            f"- 今日到期(含逾期):{n_due}(其中逾期 {n_over})",
            f"- 未来 7 天到期:{n_week}",
            "",
            "## 按单元",
            "",
            "| 单元 | 卡片数 | 今日到期 | 逾期 | 未来7天 |",
            "|---|---|---|---|---|",
        ]
        out += [f"| {r[0]} | {r[1]} | {r[2]} | {r[3]} | {r[4]} |" for r in rows]
        out += ["", "## 未来 7 天", ""]
        out += [f"- {d}:{n} 张" for d, n in sorted(upcoming.items())] or ["- 无"]
        (src / "review").mkdir(exist_ok=True)
        with open(src / "review" / "queue.md", "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(out) + "\n")
        print(f"{src.name}: 总 {total},今日到期 {n_due},未来7天 {n_week}")


def register(sub):
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--root", help="工作区根(含 _config/ 的目录);省略时从当前目录向上找")
    p = sub.add_parser("review", help="间隔复习调度")
    s = p.add_subparsers(dest="review_cmd", required=True)
    q = s.add_parser("today", parents=[common])
    q.add_argument("--date")
    q.set_defaults(fn=cmd_today)
    q = s.add_parser("due", parents=[common], help="列出到期卡片(JSON)")
    q.add_argument("--date")
    q.add_argument("--source")
    q.add_argument("--limit", type=int, default=0)
    q.add_argument("--count", action="store_true")
    q.set_defaults(fn=cmd_due)
    q = s.add_parser("grade", parents=[common], help="评分并回写调度字段")
    q.add_argument("--file", required=True)
    q.add_argument("--id", required=True)
    q.add_argument("--grade", type=int, required=True, choices=[0, 1, 2, 3])
    q.add_argument("--date")
    q.set_defaults(fn=cmd_grade)
    q = s.add_parser("queue", parents=[common], help="刷新各资料的 review/queue.md")
    q.add_argument("--date")
    q.set_defaults(fn=cmd_queue)
    q = s.add_parser("units", parents=[common], help="各单元卡片巩固情况")
    q.add_argument("--source")
    q.set_defaults(fn=cmd_units)
    q = s.add_parser("sync", parents=[common], help="按巩固情况同步进度表的 已沉淀 ↔ 已复习")
    q.add_argument("--source")
    q.add_argument("--date")
    q.set_defaults(fn=cmd_sync)
