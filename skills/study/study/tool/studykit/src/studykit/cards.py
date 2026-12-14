"""卡片文件格式校验。本模块是卡片格式的权威定义。

  studykit cards check <cards/<单元>.md> [...] [--root <工作区根>]

单元是 chNN(book)或 uNN(repo、web、topic)。
检查:id 唯一且形如 <单元>-NNN,前缀与文件名一致;8 个元数据字段
(type source due stability difficulty reps lapses last_review)齐全且顺序固定;due 是合法日期,
last_review 是合法日期或 `-`(从未复习);stability、difficulty 是非负数,reps、lapses 是非负整数;
type 为 basic/cloze;存在 **Q:** 与 **A:**;cloze 含 {{cN::...}}。
调度字段的含义见 review.py(FSRS)。新卡的初始值:due 今天、stability 0、difficulty 0、reps 0、lapses 0、last_review -。
有问题时逐条打印并以退出码 1 结束。
"""
from __future__ import annotations

import datetime as dt
import re
import sys
from pathlib import Path

from .common import find_root, workspace_file

ORDER = ["type", "source", "due", "stability", "difficulty", "reps", "lapses", "last_review"]
NEW_CARD = {"stability": "0", "difficulty": "0", "reps": "0", "lapses": "0", "last_review": "-"}
HEAD = re.compile(r"^## card ((?:ch|u)\d{2}-\d{3})\s*$")
UNIT_STEM = re.compile(r"^(?:ch|u)\d{2}$")
META = re.compile(r"^- (\w+): (.*?)\s*$")


def check(path: Path):
    problems, seen = [], set()
    cur, keys, body, meta = None, [], [], {}
    in_meta = False

    def close():
        if cur is None:
            return
        if keys != ORDER:
            problems.append(f"{cur}: 元数据字段或顺序不对,应为 {ORDER},实际 {keys}")
        text = "\n".join(body)
        if "**Q:**" not in text or "**A:**" not in text:
            problems.append(f"{cur}: 缺少 **Q:** 或 **A:**")
        if meta.get("type") == "cloze" and not re.search(r"\{\{c\d+::.+?\}\}", text):
            problems.append(f"{cur}: cloze 卡缺少 {{{{c1::...}}}}")

    for raw in path.read_text(encoding="utf-8").split("\n"):
        line = raw.rstrip("\r")
        m = HEAD.match(line)
        if line.startswith("## card"):
            close()
            if not m:
                problems.append(f"标题格式不对: {line!r}")
                cur, keys, body, meta = None, [], [], {}
                continue
            cur = m.group(1)
            if UNIT_STEM.match(path.stem) and not cur.startswith(path.stem + "-"):
                problems.append(f"{cur}: id 前缀与文件名 {path.stem} 不一致")
            if cur in seen:
                problems.append(f"{cur}: id 重复")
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
    return problems


def validate_values(path: Path):
    """二次扫描,逐卡检查取值是否合法。"""
    problems = []
    cur, vals = None, {}
    for raw in path.read_text(encoding="utf-8").split("\n") + ["## card END"]:
        line = raw.rstrip("\r")
        if line.startswith("## card"):
            if cur:
                try:
                    dt.date.fromisoformat(vals.get("due", ""))
                except ValueError:
                    problems.append(f"{cur}: due 不是合法日期 {vals.get('due')!r}")
                for k in ("reps", "lapses"):
                    if not re.fullmatch(r"\d+", vals.get(k, "")):
                        problems.append(f"{cur}: {k} 应为非负整数,实际 {vals.get(k)!r}")
                for k in ("stability", "difficulty"):
                    if not re.fullmatch(r"\d+(\.\d+)?", vals.get(k, "")):
                        problems.append(f"{cur}: {k} 应为非负数,实际 {vals.get(k)!r}")
                last = vals.get("last_review", "")
                if last != "-":
                    try:
                        dt.date.fromisoformat(last)
                    except ValueError:
                        problems.append(f"{cur}: last_review 应为日期或 -,实际 {last!r}")
                if vals.get("type") not in ("basic", "cloze"):
                    problems.append(f"{cur}: type 应为 basic 或 cloze,实际 {vals.get('type')!r}")
            m = HEAD.match(line)
            cur, vals = (m.group(1) if m else None), {}
            continue
        mm = META.match(line)
        if cur and mm and mm.group(1) in ORDER:
            vals.setdefault(mm.group(1), mm.group(2))
    return problems


def workspace_root(given: str | None) -> Path | None:
    """--root 给了就用它;否则取当前目录及父目录里第一个含 `_config/` 的;都没有则 None(只按当前目录找)。"""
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
            p = workspace_file(root, arg)  # 相对路径:当前目录找不到时按工作区根和资料名找
        if not p.is_file():
            print(f"{p}: 文件不存在")
            bad += 1
            continue
        problems = check(p) + validate_values(p)
        count = len(re.findall(r"^## card ", p.read_text(encoding="utf-8"), re.M))
        if problems:
            bad += 1
            print(f"{p}: {count} 张卡,{len(problems)} 个问题")
            for x in problems:
                print("  -", x)
        else:
            print(f"{p}: {count} 张卡,格式全部通过")
    sys.exit(1 if bad else 0)


def register(sub):
    p = sub.add_parser("cards", help="卡片格式校验")
    s = p.add_subparsers(dest="cards_cmd", required=True)
    q = s.add_parser("check", help="校验卡片文件")
    q.add_argument("files", nargs="+")
    q.add_argument("--root", help="工作区根:相对路径的文件在当前目录找不到时,按它找")
    q.set_defaults(fn=cmd_check)
