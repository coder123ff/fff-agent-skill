"""进度表读写与状态迁移校验。状态写入一律走这里,技能不手改表格。

  studykit progress set --source <资料> --unit <单元> --status <状态> [--mode <模式>] [--quiz <NN%>] [--force]

状态链:未开始 → 已备课 → 预习 → 已讲 → 已测 → 已沉淀 → 已复习;另有 跳过。
迁移规则(与 conventions.md「进度表」一节一致):
- 前进一步;book/web 和 repo 的 u00 没有备课环节,允许 未开始 → 预习;
- 回退任意步(重讲、重预习、重新备课等重做场景);
- 同状态更新(只改 模式/测验 列,如测验未通过保持 已讲);
- 任何状态 → 跳过;跳过 → 未开始(恢复);跳过 → 其他状态拒绝;
- --force 跳过迁移校验(仍校验状态取值和单元存在),用于罕见的修正场景。
更新列自动写今天。写回是原子的(临时文件 + 替换),保留文件原有换行风格。
`studykit review sync` 用同一套规则同步 已沉淀 ↔ 已复习。
"""
from __future__ import annotations

import datetime as dt
import os
import re
import sys
import tempfile
from pathlib import Path

from .common import UNIT, emit, find_root, source_dir, source_lookup, source_type

STATES = ["未开始", "已备课", "预习", "已讲", "已测", "已沉淀", "已复习"]
SKIPPED = "跳过"
MODES = ("explain-first", "ask-first")
PREP_TYPES = ("repo", "topic")  # 有备课环节的类型
ROW = re.compile(r"^\|([^|]*)\|([^|]*)\|([^|]*)\|([^|]*)\|([^|]*)\|([^|]*)\|\s*$")
QUIZ = re.compile(r"^\d{1,3}%$")


def no_prep(type_: str, unit: str) -> bool:
    """该单元没有备课环节:book/web 全部,repo 的 u00(仓库地图)。"""
    return type_ not in PREP_TYPES or (type_ == "repo" and unit == "u00")


def check_transition(current: str, target: str, type_: str, unit: str) -> str | None:
    """返回 None 表示允许,否则返回拒绝理由。"""
    if target not in STATES and target != SKIPPED:
        return f"未知状态 {target!r},取值:{'/'.join(STATES + [SKIPPED])}"
    if current not in STATES and current != SKIPPED:
        return f"表格里当前状态 {current!r} 不合法,先修正表格"
    if current == target:
        return None  # 同状态更新(模式/测验列)
    if target == "已备课" and no_prep(type_, unit):
        return f"{type_} 的 {unit} 没有备课环节,不能设为 已备课"
    if target == SKIPPED:
        return None
    if current == SKIPPED:
        return None if target == "未开始" else "跳过的单元要先恢复为 未开始 再学"
    ci, ti = STATES.index(current), STATES.index(target)
    if ti < ci:
        return None  # 回退重做
    if ti == ci + 1:
        return None
    if current == "未开始" and target == "预习" and no_prep(type_, unit):
        return None
    return f"不能从 {current} 直接到 {target}(只能前进一步、回退重做,或经用户确认跳过)"


def read_table(src: Path):
    """读 progress.md,返回 (path, lines, rows)。rows: 单元号 → {idx: 行号, cells: 6 列}。保留 \\r 以便原样写回。"""
    path = src / "_meta" / "progress.md"
    if not path.is_file():
        sys.exit(f"{src.name}/_meta/progress.md 不存在:资料还没导入")
    with open(path, encoding="utf-8", newline="") as f:
        lines = f.read().split("\n")
    rows = {}
    for i, raw in enumerate(lines):
        m = ROW.match(raw.rstrip("\r"))
        if not m:
            continue
        cells = [c.strip() for c in m.groups()]
        if UNIT.match(cells[0]):
            if cells[0] in rows:
                sys.exit(f"{src.name}/_meta/progress.md 里单元 {cells[0]} 有多行,先修正表格")
            rows[cells[0]] = {"idx": i, "cells": cells}
    return path, lines, rows


def write_table(path: Path, lines: list[str]) -> None:
    """原子写回,保留原有换行风格。"""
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
    """改一行的状态/模式/测验/更新列,返回变更摘要。调用方负责先做迁移校验。"""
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
    lines[idx] = "| " + " | ".join(cells) + " |" + tail
    return {"unit": cells[0], "from": old, "to": cells[2], "mode": cells[3], "quiz": cells[4], "date": cells[5]}


def cmd_set(args):
    root = find_root(args.root)
    src = source_dir(args.source, args.root)
    type_ = source_type(src)
    if not UNIT.match(args.unit):
        sys.exit(f"单元编号应形如 ch03 或 u03,实际 {args.unit!r}")
    if args.status is None and args.mode is None and args.quiz is None:
        sys.exit("至少给 --status、--mode、--quiz 之一")
    if args.mode is not None and args.mode not in MODES:
        sys.exit(f"模式应为 {'/'.join(MODES)},实际 {args.mode!r}")
    if args.quiz is not None and (not QUIZ.match(args.quiz) or int(args.quiz[:-1]) > 100):
        sys.exit(f"测验列应为 0% 到 100%,实际 {args.quiz!r}")
    path, lines, rows = read_table(src)
    if args.unit not in rows:
        sys.exit(f"{src.name}/_meta/progress.md 里没有单元 {args.unit}(现有:{', '.join(sorted(rows)) or '无'})")
    row = rows[args.unit]
    current = row["cells"][2]
    if args.status is not None and not args.force:
        why = check_transition(current, args.status, type_, args.unit)
        if why:
            sys.exit(f"{src.name} {args.unit}: {why}。确属修正场景时加 --force")
    changed = set_row(lines, row, status=args.status, mode=args.mode, quiz=args.quiz)
    write_table(path, lines)
    emit({"material": src.name, **changed,
          "forced": bool(args.force and args.status is not None and current != args.status)}, indent=None)


def sync_units(root: Path, source_filter: str | None = None, today: str | None = None):
    """按卡片巩固情况同步 已沉淀 ↔ 已复习(review sync 用)。返回变更列表。"""
    from .review import unit_views  # 延迟导入,避免循环

    changes = []
    for view in unit_views(root, source_filter):
        hits = source_lookup(root, view["material"])
        if len(hits) != 1:
            continue
        src = hits[0]
        if not (src / "_meta" / "progress.md").is_file():
            continue  # 有卡片但没进度表(导入不完整),跳过
        path, lines, rows = read_table(src)
        row = rows.get(view["unit"])
        if row is None:
            continue
        current = row["cells"][2]
        target = None
        if view["consolidated"] and current == "已沉淀":
            target = "已复习"
        elif not view["consolidated"] and current == "已复习":
            target = "已沉淀"
        if target is None:
            continue
        why = check_transition(current, target, source_type(src), view["unit"])
        if why:  # 理论上不会发生;保守起见跳过并说明
            changes.append({"material": src.name, "unit": view["unit"], "skipped": why})
            continue
        changed = set_row(lines, row, status=target, today=today)
        write_table(path, lines)
        changes.append({"material": src.name, **changed})
    return changes


def register(sub):
    p = sub.add_parser("progress", help="进度表状态迁移(校验合法迁移,原子写回)")
    s = p.add_subparsers(dest="progress_cmd", required=True)
    q = s.add_parser("set", help="改一个单元的状态/模式/测验列")
    q.add_argument("--source", required=True)
    q.add_argument("--unit", required=True)
    q.add_argument("--status")
    q.add_argument("--mode")
    q.add_argument("--quiz")
    q.add_argument("--force", action="store_true", help="跳过迁移校验(仍校验取值),用于罕见的修正场景")
    q.add_argument("--root")
    q.set_defaults(fn=cmd_set)