#!/usr/bin/env python3
"""把学习套件(study + study-*)安装到目标工程或用户目录,并自检。仅用标准库。

用法(<skill-dir> 为 study 技能目录;没有系统 Python 时把 `python -I` 换成 `uv run --no-project`):
  python -I <skill-dir>/scripts/install.py install --target <工程目录> [--agents claude,agents] [--force]
  python -I <skill-dir>/scripts/install.py install --user [--agents claude,agents] [--force]
  python -I <skill-dir>/scripts/install.py check   --target <工程目录> | --user

技能用到的命令行工具 studykit 以源码形式放在 study/tool/studykit/,随技能一起复制;
它由 study-setup 技能在首次使用时用 `uv tool install <源码目录>` 构建并安装。本脚本不安装 studykit,只检查和提示。

--agents 决定装到哪些技能目录:
  claude  -> .claude/skills/   Claude Code
  agents  -> .agents/skills/   Codex、Gemini CLI 等遵循 Agent Skills 跨客户端约定的 agent
默认两者都装。用 --user 时装到 ~/.claude/skills 和 ~/.agents/skills,对本机所有工程生效。

只复制套件自己的技能目录(见 SUITE),不碰目标里的其他技能和文件。
目标里已有同名技能时默认不覆盖,加 --force 才覆盖(会先整个删除旧的同名技能目录)。
"""
import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

SUITE = ["study", "study-setup",
         "study-init-book", "study-init-repo", "study-init-web", "study-init-topic",
         "study-code-trace", "study-synthesize",
         "study-preview", "study-teach", "study-code-teach", "study-lab", "study-quiz", "study-teach-audit",
         "study-notes", "study-cards", "study-cards-audit", "study-review"]
TYPES = ["book", "repo", "web", "topic"]
REQUIRED = {
    "study": ["SKILL.md", "references/conventions.md", "references/teaching.md", "references/install.md", "references/flows.md",
              "scripts/install.py"] + [f"references/types/{t}.md" for t in TYPES],
    "study-setup": ["SKILL.md", "templates/learner.md", "templates/preferences.md", "templates/contract.md"],
    "study-notes": ["SKILL.md"] + [f"templates/{t}.md" for t in TYPES],
}
TOOL_REL = "study/tool/studykit"
AGENT_DIRS = {"claude": Path(".claude/skills"), "agents": Path(".agents/skills")}
IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", ".venv", "dist", ".pytest_cache", "*.egg-info")


def source_dir():
    return Path(__file__).resolve().parents[2]  # .../skills/study/scripts/install.py -> .../skills


def bases(args):
    root = Path.home() if args.user else Path(args.target).resolve()
    if not args.user and not root.is_dir():
        sys.exit(f"目标工程目录不存在: {root}")
    agents = [a.strip() for a in args.agents.split(",") if a.strip()]
    bad = [a for a in agents if a not in AGENT_DIRS]
    if bad:
        sys.exit(f"未知的 --agents 取值 {bad},可选 {list(AGENT_DIRS)}")
    return [root / AGENT_DIRS[a] for a in agents]


def check_dir(base):
    problems = []
    for name in SUITE:
        d = base / name
        if not (d / "SKILL.md").is_file():
            problems.append(f"缺少技能 {name}")
            continue
        for rel in REQUIRED.get(name, ["SKILL.md"]):
            if not (d / rel).is_file():
                problems.append(f"{name}: 缺少 {rel}")
        head = (d / "SKILL.md").read_text(encoding="utf-8").split("---")
        if len(head) < 3 or f"name: {name}" not in head[1]:
            problems.append(f"{name}: SKILL.md frontmatter 的 name 与目录名不一致")
    if tool_version(base)[0] is None:
        problems.append(f"{TOOL_REL}/pyproject.toml 缺失或没有 version")
    return problems


def tool_version(base):
    """技能包里 studykit 源码的版本(读 pyproject.toml)和源码目录。"""
    d = base / TOOL_REL
    try:
        text = (d / "pyproject.toml").read_text(encoding="utf-8")
    except OSError:
        return None, d
    m = re.search(r'^version\s*=\s*"([^"]+)"', text, re.M)
    return (m.group(1) if m else None), d


def installed_version():
    exe = shutil.which("studykit")
    if not exe:
        return None
    r = subprocess.run([exe, "--version"], capture_output=True)
    out = r.stdout.decode("utf-8", "replace").strip()
    return out.split()[-1] if r.returncode == 0 and out else None


def vtuple(v):
    return tuple(int(x) for x in re.findall(r"\d+", v or "0"))


def check_env(base):
    notes = []
    if shutil.which("uv") is None:
        notes.append("未找到 uv:安装 studykit 需要它。Windows `winget install --id=astral-sh.uv -e`;"
                     "macOS/Linux `curl -LsSf https://astral.sh/uv/install.sh | sh`")
    want, tool_dir = tool_version(base)
    have = installed_version()
    if want and have is None:
        notes.append(f"studykit 未安装:首次使用时 study-setup 会安装,或手动 `uv tool install --force {tool_dir}`")
    elif want and vtuple(have) < vtuple(want):
        notes.append(f"studykit {have} 比技能包里的 {want} 旧:`uv tool install --force {tool_dir}`")
    if shutil.which("git") is None:
        notes.append("未找到 git:学源码仓库需要它")
    return notes


def run_selftest():
    """已安装 studykit 时跑它的自检;没装时跳过,由 check_env 提示。"""
    exe = shutil.which("studykit")
    if not exe:
        return None, "跳过 studykit 自检(未安装)"
    r = subprocess.run([exe, "selftest"], capture_output=True)
    out = r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace")
    return (None, out.strip()) if r.returncode == 0 else (f"studykit 自检失败:\n{out}", None)


def cmd_install(args):
    src = source_dir()
    missing = check_dir(src)
    if missing:
        sys.exit("源套件不完整,停止安装:\n  " + "\n  ".join(missing))
    for base in bases(args):
        if base.resolve() == src.resolve():
            print(f"{base}: 就是源目录,跳过")
            continue
        exists = [n for n in SUITE if (base / n).exists()]
        if exists and not args.force:
            sys.exit(f"{base} 已有同名技能 {exists}。确认要覆盖时加 --force")
        base.mkdir(parents=True, exist_ok=True)
        for name in SUITE:
            dst = base / name
            if dst.exists():
                shutil.rmtree(dst)
            shutil.copytree(src / name, dst, ignore=IGNORE)
        print(f"{base}: 已安装 {len(SUITE)} 个技能")
    cmd_check(args)


def cmd_check(args):
    ok = True
    checked = []
    for base in bases(args):
        problems = check_dir(base)
        if problems:
            ok = False
            print(f"{base}: 有问题")
            for p in problems:
                print("  -", p)
        else:
            print(f"{base}: {len(SUITE)} 个技能齐全,studykit 源码版本 {tool_version(base)[0]}")
            checked.append(base)
    if checked:
        err, info = run_selftest()
        if err:
            ok = False
            print(err)
        else:
            print(info)
        for n in check_env(checked[0]):
            print("提示:", n)
    sys.exit(0 if ok else 1)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, fn in (("install", cmd_install), ("check", cmd_check)):
        p = sub.add_parser(name)
        g = p.add_mutually_exclusive_group(required=True)
        g.add_argument("--target", help="目标工程根目录")
        g.add_argument("--user", action="store_true", help="装到用户目录,对所有工程生效")
        p.add_argument("--agents", default="claude,agents")
        if name == "install":
            p.add_argument("--force", action="store_true")
        p.set_defaults(fn=fn)
    args = ap.parse_args()
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8", newline="\n")
    args.fn(args)


if __name__ == "__main__":
    main()
