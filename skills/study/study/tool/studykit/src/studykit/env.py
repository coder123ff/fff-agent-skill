"""Environment checks and dates.

  studykit env      PDF/EPUB extraction and web fetching work on any machine with studykit installed; this checks external tools:
                    git (needed for source repositories), ocrmypdf and tesseract (only needed for scanned OCR)
  studykit today    today's date YYYY-MM-DD
  studykit tmpdir [--remove PATH]   create a working temporary directory under the system temp directory and print its path; --remove deletes it
"""
from __future__ import annotations

import datetime as dt
import importlib.metadata as md
import os
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from . import __version__
from .common import emit

OCR_HINT = ("OCR is only needed for scanned documents (no text layer): install ocrmypdf and tesseract (with the needed language packs such as chi_sim);"
            " see https://ocrmypdf.readthedocs.io/en/latest/installation.html for installation instructions on each platform")


def _ver(name):
    try:
        return md.version(name)
    except md.PackageNotFoundError:
        return None


GIT_HINT = ("Learning source repositories requires git: on Windows `winget install --id Git.Git -e`; on macOS `xcode-select --install` or "
            "`brew install git`; on Linux use your distribution's package manager (e.g. `apt install git`)")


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
        hints.append("tesseract is missing the Simplified Chinese language pack chi_sim (ignore for Western-language books)")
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
        path = Path(tempfile.mkdtemp(prefix=TMP_PREFIX))
        try:
            os.chmod(path, 0o700)
        except OSError:
            pass
        print(path.resolve())
        return
    target = Path(args.remove).resolve()
    base = Path(tempfile.gettempdir()).resolve()
    # only delete directories created by this command, to prevent accidental deletion
    if target.parent != base or not target.name.startswith(TMP_PREFIX):
        sys.exit(f"refusing to delete: {target} is not a temporary directory created by `studykit tmpdir`")
    shutil.rmtree(target, ignore_errors=True)
    print(f"deleted {target}")


def register(sub):
    sub.add_parser("env", help="environment check").set_defaults(fn=cmd_env)
    sub.add_parser("today", help="today's date").set_defaults(fn=cmd_today)
    p = sub.add_parser("tmpdir", help="create or remove a temporary working directory")
    p.add_argument("--remove", metavar="PATH")
    p.set_defaults(fn=cmd_tmpdir)
