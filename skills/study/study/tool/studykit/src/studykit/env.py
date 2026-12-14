"""环境检查与日期。

  studykit env      PDF/EPUB 提取和网页抓取在任何装了 studykit 的机器上都可用;这里检查外部工具:
                    git(源码仓库类型需要)、ocrmypdf 与 tesseract(仅扫描件 OCR 需要)
  studykit today    今天的日期 YYYY-MM-DD
  studykit tmpdir [--remove PATH]   在系统临时目录建一个工作用的临时目录并打印路径;--remove 删除它
"""
from __future__ import annotations

import datetime as dt
import importlib.metadata as md
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from . import __version__
from .common import emit

OCR_HINT = ("只有扫描件(无文本层)才需要 OCR:安装 ocrmypdf 和 tesseract(含 chi_sim 等所需语言包),"
            "各系统的安装方法见 https://ocrmypdf.readthedocs.io/en/latest/installation.html")


def _ver(name):
    try:
        return md.version(name)
    except md.PackageNotFoundError:
        return None


GIT_HINT = ("学源码仓库需要 git:Windows `winget install --id Git.Git -e`;macOS `xcode-select --install` 或 "
            "`brew install git`;Linux 用发行版的包管理器(如 `apt install git`)")


def git_version():
    import os

    os.environ.setdefault("GIT_PYTHON_REFRESH", "quiet")
    import git

    try:
        git.refresh()
        return ".".join(str(x) for x in git.Git().version_info)
    except Exception:  # noqa: BLE001
        return None


def cmd_env(_args):
    bins = {n: shutil.which(n) for n in ("git", "ocrmypdf", "tesseract")}
    git = git_version()
    langs = []
    if bins["tesseract"]:
        try:
            r = subprocess.run([bins["tesseract"], "--list-langs"], capture_output=True, text=True, timeout=20)
            langs = [x.strip() for x in r.stdout.splitlines()[1:] if x.strip()]
        except Exception as e:  # noqa: BLE001
            langs = [f"error: {e}"]
    hints = []
    if not git:
        hints.append(GIT_HINT)
    ocr_ready = bool(bins["ocrmypdf"] and bins["tesseract"])
    if not ocr_ready:
        hints.append(OCR_HINT)
    elif "chi_sim" not in langs:
        hints.append("tesseract 缺少中文语言包 chi_sim(只读西文书可忽略)")
    emit({
        "studykit": __version__,
        "python": sys.version.split()[0],
        "platform": f"{platform.system()} {platform.machine()}",
        "libs": {n: _ver(n) for n in ("pypdfium2", "pillow", "ebooklib", "markdownify", "beautifulsoup4",
                                       "markdown-it-py", "trafilatura", "requests", "gitpython", "fsrs")},
        "pdf_extract_ready": True,
        "epub_extract_ready": True,
        "render_ready": True,
        "web_fetch_ready": True,
        "repo_ready": bool(git),
        "git": git,
        "ocr_ready": ocr_ready,
        "bins": bins,
        "tesseract_langs": langs,
        "hints": hints,
    })


def cmd_today(_args):
    print(dt.date.today().isoformat())


TMP_PREFIX = "studykit-tmp-"


def cmd_tmpdir(args):
    if not args.remove:
        print(Path(tempfile.mkdtemp(prefix=TMP_PREFIX)).resolve())
        return
    target = Path(args.remove).resolve()
    base = Path(tempfile.gettempdir()).resolve()
    # 只删本命令建的目录,防止误删
    if target.parent != base or not target.name.startswith(TMP_PREFIX):
        sys.exit(f"拒绝删除:{target} 不是 `studykit tmpdir` 建的临时目录")
    shutil.rmtree(target, ignore_errors=True)
    print(f"已删除 {target}")


def register(sub):
    sub.add_parser("env", help="环境检查").set_defaults(fn=cmd_env)
    sub.add_parser("today", help="今天的日期").set_defaults(fn=cmd_today)
    p = sub.add_parser("tmpdir", help="建立或删除临时工作目录")
    p.add_argument("--remove", metavar="PATH")
    p.set_defaults(fn=cmd_tmpdir)
