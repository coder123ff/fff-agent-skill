"""Shared helpers for all subcommands: output encoding, JSON, temp dirs/cache, workspace and material lookup.

A material is `materials/<type>/<material-name>/` with `_meta/source.md`, which has a line `- type: book|repo|web|topic`.
The legacy layout (direct child directories of the workspace root) is still supported; `studykit sources` reports it
and suggests migration. Material names are unique within a workspace.
A unit is the smallest learning chunk: book uses chNN, other types use uNN.
"""
from __future__ import annotations

import json
import os
import re
import sys
import tempfile
import time
from pathlib import Path

CACHE_MAX_AGE = 2 * 24 * 3600  # seconds; cache files and rendered images older than this are cleaned up
TYPES = ("book", "repo", "web", "topic")
GENRES = ("technical", "nonfiction", "math", "language", "paper")
UNIT = re.compile(r"^(?:ch|u)\d{2,3}$")
UNIT_FILE = re.compile(r"^((?:ch|u)\d{2,3})-[a-z0-9]+(?:-[a-z0-9]+)*\.md$")
META_LINE = re.compile(r"^- ([^\s:]+):[ \t]*(.*?)\s*$")
# Directory holding unit materials: book and web store source snapshots (_text); repo and topic store generated guides
# or synthesis texts (_units).
UNIT_DIRS = {"book": "_text", "web": "_text", "repo": "_units", "topic": "_units"}
_atexit_registered = False


def setup_stdio() -> None:
    # Windows consoles default to GBK and \\r\\n line endings; normalize to UTF-8 + \\n so callers do not need to care.
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):  # during selftest stdout is replaced with StringIO
            s.reconfigure(encoding="utf-8", newline="\n")
    global _atexit_registered
    if _atexit_registered:
        return
    _atexit_registered = True
    # When output is piped to something like `| head`, the pipe closes early and the interpreter complains at exit
    # with "Exception ignored ... OSError". atexit runs before stdout is flushed by the interpreter: flush first,
    # and only if flushing fails (pipe closed) point stdout at the null device.
    def _flush_or_silence():
        import os

        try:
            sys.stdout.flush()
        except (OSError, ValueError):
            try:
                devnull = os.open(os.devnull, os.O_WRONLY)
                os.dup2(devnull, sys.stdout.fileno())
            except (OSError, ValueError, AttributeError):
                pass

    import atexit

    atexit.register(_flush_or_silence)


def _pipe_closed() -> None:
    """Point stdout at the null device so the interpreter does not report another write error at exit."""
    import os

    try:
        devnull = os.open(os.devnull, os.O_WRONLY)
        os.dup2(devnull, sys.stdout.fileno())
    except (OSError, ValueError, AttributeError):
        pass


def emit(obj, indent: int | None = 1) -> None:
    write(json.dumps(obj, ensure_ascii=False, indent=indent) + "\n")


def write(text: str) -> None:
    """Write one line to stdout. If the pipe was closed (OSError on Windows), exit quietly with code 0."""
    try:
        sys.stdout.write(text)
    except OSError:
        _pipe_closed()
        sys.exit(0)


def tool_dir(name: str) -> Path:
    """A studykit-specific subdirectory of the system temp dir (cache / render), removing expired files."""
    d = Path(tempfile.gettempdir()) / "studykit" / name
    d.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(d, 0o700)
    except OSError:
        pass
    now = time.time()
    for f in d.iterdir():
        try:
            if f.is_file() and now - f.stat().st_mtime > CACHE_MAX_AGE:
                f.unlink()
        except OSError:
            pass
    return d


def find_root(given: str | None) -> Path:
    """Workspace root: first directory containing `_config/` among the current directory and its parents; otherwise
    the single direct child directory of the current directory containing `_config/` (e.g. `study/` inside a project);
    if none exists, use the current directory.

    Do not use markers like .claude/ or AGENTS.md: skills may be installed at user level, and material directories may
    have their own AGENTS.md.
    """
    if given:
        return Path(given).resolve()
    here = Path.cwd().resolve()
    for d in (here, *here.parents):
        if (d / "_config").is_dir():
            return d
    subs = [d for d in here.iterdir() if d.is_dir() and (d / "_config").is_dir()]
    if len(subs) == 1:
        return subs[0]
    if len(subs) > 1:
        sys.exit(f"multiple workspaces in the current directory {[d.name for d in subs]}; specify one with --root")
    return here


def is_source(d: Path) -> bool:
    return d.is_dir() and not d.name.startswith(("_", ".")) and (d / "_meta" / "source.md").is_file()


def sources(root: Path):
    """All materials: new layout materials/<type>/<name> first, legacy layout (direct children of root) for
    compatibility. Only the first directory with a given name is returned."""
    seen = set()
    mroot = root / "materials"
    if mroot.is_dir():
        for tdir in sorted(mroot.iterdir()):
            if tdir.is_dir() and not tdir.name.startswith(("_", ".")):
                for d in sorted(tdir.iterdir()):
                    if is_source(d) and d.name not in seen:
                        seen.add(d.name)
                        yield d
    for d in sorted(root.iterdir()):
        if is_source(d) and d.name not in seen:
            seen.add(d.name)
            yield d


def source_lookup(root: Path, name: str) -> list[Path]:
    """Find directories by material name (including duplicates) for --source resolution."""
    hits = []
    mroot = root / "materials"
    if mroot.is_dir():
        for tdir in sorted(mroot.iterdir()):
            if tdir.is_dir() and not tdir.name.startswith(("_", ".")):
                d = tdir / name
                if is_source(d):
                    hits.append(d)
    d = root / name
    if is_source(d):
        hits.append(d)
    return hits


def layout_problems(root: Path) -> list[str]:
    """Layout checks: type directory names, agreement between directory and source.md type, legacy layout leftovers,
    duplicate material names."""
    problems, seen = [], {}
    mroot = root / "materials"
    if mroot.is_dir():
        for tdir in sorted(mroot.iterdir()):
            if not tdir.is_dir() or tdir.name.startswith(("_", ".")):
                continue
            if tdir.name not in TYPES:
                problems.append(f"materials/{tdir.name}: type directory must be one of {'/'.join(TYPES)}")
            for d in sorted(tdir.iterdir()):
                if is_source(d):
                    t = read_meta(d).get("type", "")
                    if t != tdir.name:
                        problems.append(f"materials/{tdir.name}/{d.name}: source.md type is {t!r}, "
                                        f"which does not match the type directory")
    for d in sources(root):
        rel = d.relative_to(root).as_posix()
        if "/" not in rel:
            problems.append(f"{d.name}: material is still at the workspace root (legacy layout); move it to "
                            f"materials/{read_meta(d).get('type', '<type>')}/{d.name}")
        if d.name in seen:
            problems.append(f"material name {d.name} is duplicated: {seen[d.name]} and {rel}; "
                            f"material names must be unique")
        seen[d.name] = rel
    return problems


def contract_problems(root: Path) -> list[str]:
    """Problems when the workspace contract version (`- contract: N` in `_config/contract.md`) does not match the tool.
    A missing file is treated as version 1."""
    from . import CONTRACT_VERSION

    f = root / "_config" / "contract.md"
    have = 1
    if f.is_file():
        m = re.search(r"^-\s*contract:\s*(\d+)", f.read_text(encoding="utf-8"), re.M)
        have = int(m.group(1)) if m else 0
    if have == CONTRACT_VERSION:
        return []
    if have == 0:
        return ["_config/contract.md has no `- contract: N` line; cannot determine the workspace contract version"]
    if have < CONTRACT_VERSION:
        return [f"workspace contract version {have} is older than studykit's {CONTRACT_VERSION}: migrate the workspace "
                f"as described in conventions.md, then continue"]
    return [f"workspace contract version {have} is newer than studykit's {CONTRACT_VERSION}: upgrade studykit "
            f"(stage setup action=tool)"]


def workspace_file(root: Path, given: str) -> Path:
    """Resolve a workspace-relative path: try the workspace root first; if the first segment is a material name
    (e.g. <material>/cards/ch01.md), map it to the material directory."""
    p = root / given
    if p.is_file():
        return p.resolve()
    parts = Path(given).parts
    if parts:
        hits = source_lookup(root, parts[0])
        if len(hits) == 1:
            q = hits[0].joinpath(*parts[1:])
            if q.is_file():
                return q.resolve()
    return p.resolve()


def read_meta(src: Path) -> dict:
    """Read the `- key: value` lines of `_meta/source.md` (first occurrence wins), plus `title` (first # heading)."""
    meta: dict[str, str] = {}
    f = src / "_meta" / "source.md"
    if not f.is_file():
        return meta
    for line in f.read_text(encoding="utf-8").split("\n"):
        line = line.rstrip("\r")
        if line.startswith("# ") and "title" not in meta:
            meta["title"] = line[2:].strip()
            continue
        m = META_LINE.match(line)
        if m and m.group(1) not in meta:
            meta[m.group(1)] = m.group(2)
    return meta


def source_type(src: Path) -> str:
    if not (src / "_meta" / "source.md").is_file():
        sys.exit(f"{src.name}/_meta/source.md does not exist: the material has not been imported (or source.md was not "
                 f"written during import)")
    t = read_meta(src).get("type", "")
    if t not in TYPES:
        sys.exit(f"{src.name}/_meta/source.md is missing a valid `- type:` line (one of {'/'.join(TYPES)}), got {t!r}")
    return t


def source_genre(src: Path) -> str:
    """Return the material's genre, or "" when old materials do not declare one yet."""
    g = read_meta(src).get("genre", "")
    if g and g not in GENRES:
        sys.exit(f"{src.name}/_meta/source.md has invalid `- genre: {g}` (one of {'/'.join(GENRES)})")
    return g


def source_dir(given: str, root: str | None = None) -> Path:
    """--source may be a material folder path or a material name inside the workspace (unique match required)."""
    p = Path(given)
    if not p.is_absolute() and not p.exists():
        rt = find_root(root)
        p = rt / given
        if not p.is_dir():
            hits = source_lookup(rt, given)
            if len(hits) == 1:
                p = hits[0]
            elif len(hits) > 1:
                sys.exit(f"material name {given} is duplicated: {[d.relative_to(rt).as_posix() for d in hits]}; "
                         f"specify a path instead")
    p = p.resolve()
    if not p.is_dir():
        hint = "" if root else "; if the material is in another workspace, pass --root <workspace root>"
        sys.exit(f"material folder not found: {given}{hint}")
    return p


def unit_dir(src: Path) -> Path:
    return src / UNIT_DIRS[source_type(src)]


def unit_file(src: Path, unit: str) -> Path:
    if not UNIT.match(unit):
        sys.exit(f"unit id must look like ch03 or u03, got {unit!r}")
    files = sorted(unit_dir(src).glob(f"{unit}-*.md"))
    if len(files) != 1:
        sys.exit(f"no unique {unit}-*.md under {src.name}/{unit_dir(src).name} "
                 f"(found {[f.name for f in files]})")
    return files[0]
