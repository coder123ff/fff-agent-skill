"""Read-only viewing and citation checking for source repositories (repo type). All code-reading operations are pinned to the version recorded in source.md.

  studykit repo info --repo <repo path>                        repository overview (used during import)
  studykit repo clone --url <URL> --source <material>          shallow clone into <material>/_src/<name> (call only after user consent)
  studykit repo status --source <material>                     whether the pinned commit matches the current HEAD
  studykit repo ls --source <material> [--path <dir>] [--depth 2]       directory tree at the pinned version (file count per directory)
  studykit repo show --source <material> --path <file> [--lines A-B]
  studykit repo grep --source <material> --pattern <regex> [--path <path or glob> ...] [--fixed] [-i] [--max 200]
                     the regex is POSIX ERE as in git grep -E: no (?i) or \\d Perl syntax; use -i for case-insensitive, [0-9] for digits
  studykit repo check-refs --source <material> --file <doc> [--file ...] [--tagged-only]
                     relative --file paths are resolved in order: current directory -> workspace root -> material directory
  studykit repo history --source <material> --path <file> [--lines A-B] [--max 10]

show/grep/check-refs/history can also omit --source and use --repo <path> [--rev <commit>] (when source.md does not exist yet during import).

The material's _meta/source.md needs these lines:
  - type: repo
  - path: <repository worktree path, absolute or relative to the material directory>
  - vcs: git | archive
  - commit: <commit hash; for archive, version tag>
For git repositories all reads use `git show <commit>:<path>`, so worktree changes and later commits do not affect citations;
for archives (official archive snapshots without .git) files are read directly from the worktree and treated as immutable. Paths always use / and are relative to the repository root.

Git operations use GitPython (git still must be installed on the system); archive snapshot searches use `git grep --no-index`.

Citation formats (recognized by check-refs):
- `path:line` or `path:start-end` in backticks, optionally with `@commit`; when citing code from another material, prefix with a tag: `[caffeine] path:line`.
- a path alone in backticks, `path` (with / and a common extension): only the path is checked for existence; a file ending with it (only the last directory levels given) counts as shorthand and is not an error.
- `path:line` outside backticks (with / and a common extension), and card `- source:` lines (no backticks required).
"""
from __future__ import annotations

import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

os.environ.setdefault("GIT_PYTHON_REFRESH", "quiet")  # import does not fail when git is missing; report when used
import git  # noqa: E402

from .common import emit, find_root, read_meta, source_dir, workspace_file, write  # noqa: E402

GIT_TIMEOUT = 300
SHOW_MAX_LINES = 400
GREP_MAX_FILE = 2 * 1024 * 1024
BUILD_FILES = ("pom.xml", "build.gradle", "build.gradle.kts", "settings.gradle", "settings.gradle.kts", "build.xml",
               "package.json", "go.mod", "Cargo.toml", "pyproject.toml", "setup.py", "CMakeLists.txt", "Makefile",
               "configure", "meson.build", "WORKSPACE", "MODULE.bazel", "BUILD.bazel", "build.sbt", "mix.exs", "Gemfile")
BT_SPAN = re.compile(r"`([^`\n]+)`")
REF_LINE = re.compile(r"(?:\[([\w.-]+)\]\s+)?([^\s`]+?):(\d+)(?:[-–~](\d+))?(?:@([0-9a-fA-F]{7,40}))?")
REF_PATH = re.compile(r"(?:\[([\w.-]+)\]\s+)?(\S+)")
REF_PLAIN = re.compile(r"(?<![\w/.-])((?:[\w.-]+/)*[\w.-]+\.[A-Za-z]\w*):(\d+)(?:[-–~](\d+))?(?:@([0-9a-fA-F]{7,40}))?")
FILE_EXT = re.compile(r"\.(java|kt|kts|scala|go|rs|c|h|cc|cpp|hpp|py|js|ts|tsx|jsx|rb|php|cs|swift|m|mm|sh|ps1|sql|proto|"
                      r"gradle|xml|json|ya?ml|toml|ini|conf|cfg|properties|md|adoc|rst|txt|html?|css)$", re.I)


def die(msg):
    sys.exit(msg)


def require_git():
    try:
        git.refresh()
    except Exception:  # noqa: BLE001
        die("git not found. The repo material type requires git (see hints in `studykit env`)")


def open_git(path: Path) -> git.Repo:
    require_git()
    try:
        return git.Repo(path)
    except (git.InvalidGitRepositoryError, git.NoSuchPathError):
        die(f"not a git repository: {path}")


def is_shallow(r: git.Repo) -> bool:
    return os.path.exists(os.path.join(r.git_dir, "shallow"))


def dirty_count(r: git.Repo) -> int:
    changed = {d.a_path for d in r.index.diff(None)}
    try:
        changed |= {d.a_path for d in r.index.diff("HEAD")}
    except git.BadName:
        pass
    return len(changed)


def norm_path(p: str) -> str:
    q = p.replace("\\", "/").strip()
    while q.startswith("./"):
        q = q[2:]
    parts = PurePosixPath(q).parts
    if not q or q.startswith(("/", "-")) or re.match(r"^[A-Za-z]:", q) or ".." in parts:
        die(f"path must be relative to the repository root, use / separators, and contain no ..: {p!r}")
    return q


@dataclass
class Repo:
    root: Path
    vcs: str            # git | archive
    rev: str            # git: full commit hash; archive: version tag
    material: str = ""
    git: git.Repo | None = field(default=None, repr=False)
    _files: list | None = field(default=None, repr=False)
    _cache: dict = field(default_factory=dict, repr=False)

    @property
    def short(self):
        return self.rev[:9] if self.vcs == "git" else self.rev

    def files(self) -> list[str]:
        if self._files is None:
            if self.vcs == "git":
                out = self.git.git.ls_tree("-r", "--name-only", "-z", self.rev)
                self._files = [f for f in out.split("\0") if f]
            else:
                self._files = walk_files(self.root)
        return self._files

    def read(self, path: str, rev: str | None = None) -> bytes | None:
        rev = rev or self.rev
        key = (rev, path)
        if key not in self._cache:
            if self.vcs == "git":
                try:
                    self._cache[key] = (self.git.commit(rev).tree / path).data_stream.read()
                except (KeyError, ValueError, git.BadName):
                    self._cache[key] = None
            else:
                f = (self.root / path).resolve()
                ok = f.is_file() and f.is_relative_to(self.root)
                self._cache[key] = f.read_bytes() if ok else None
        return self._cache[key]


def walk_files(root: Path, cap: int = 300_000) -> list[str]:
    out = []
    for d, dirs, names in os.walk(root):
        dirs[:] = sorted(x for x in dirs if x != ".git")
        rel = Path(d).relative_to(root).as_posix()
        for n in sorted(names):
            out.append(n if rel == "." else f"{rel}/{n}")
            if len(out) >= cap:
                return out
    return out


def detect_vcs(path: Path) -> str:
    return "git" if (path / ".git").exists() else "archive"


def resolve_rev(r: git.Repo, rev: str) -> str:
    try:
        return r.commit(rev).hexsha
    except (git.BadName, ValueError):
        hint = "; the repository is a shallow clone and may not contain this commit; with user consent run `git fetch --unshallow` if needed" if is_shallow(r) else ""
        die(f"commit {rev} not found in repository {r.working_dir}{hint}")


def read_source_txt(path: Path) -> dict:
    """Repo-library convention: SOURCE.txt in the entry containing the repository, one `key: value` per line. Git entries are <entry>/repo,
    archive entries are <entry>/src/<name>-src, so search two levels up."""
    for f in (path / "SOURCE.txt", path.parent / "SOURCE.txt", path.parent.parent / "SOURCE.txt"):
        if f.is_file():
            info = {}
            for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
                k, sep, v = line.partition(":")
                if sep and k.strip():
                    info[k.strip()] = v.strip()
            return {"file": str(f), **info}
    return {}


def open_repo(args) -> Repo:
    if getattr(args, "source", None):
        src = source_dir(args.source, args.root)
        meta = read_meta(src)
        if meta.get("type") != "repo":
            die(f"{src.name} is not a repo material (_meta/source.md has type {meta.get('type')!r})")
        if not meta.get("path"):
            die(f"{src.name}/_meta/source.md is missing the `- path:` line")
        path = Path(meta["path"])
        path = (path if path.is_absolute() else src / path).resolve()
        if not path.is_dir():
            die(f"repository directory does not exist: {path}")
        vcs = meta.get("vcs") or detect_vcs(path)
        rev = meta.get("commit", "")
        material = src.name
    elif getattr(args, "repo", None):
        path = Path(args.repo).resolve()
        if not path.is_dir():
            die(f"repository directory does not exist: {path}")
        vcs = detect_vcs(path)
        rev = getattr(args, "rev", None) or ""
        material = ""
    else:
        die("need --source <material> or --repo <repo path>")
    repo = None
    if vcs == "git":
        repo = open_git(path)
        rev = resolve_rev(repo, rev or "HEAD")
    elif not rev:
        rev = read_source_txt(path).get("version") or "snapshot"
    return Repo(path, vcs, rev, material, repo)


def parse_lines(spec: str | None, total: int):
    if not spec:
        return 1, total
    m = re.fullmatch(r"(\d+)(?:[-–~,](\d+))?", spec.strip())
    if not m:
        die(f"--lines should look like 120 or 120-160, got {spec!r}")
    a = int(m.group(1))
    b = int(m.group(2) or a)
    if a < 1:
        die(f"line number out of range: {spec}")
    if b < a:
        die("line range is reversed")
    return a, min(b, total)


def decode(data: bytes) -> list[str]:
    return data.decode("utf-8", "replace").replace("\r\n", "\n").split("\n")


# ---------- subcommands ----------

def cmd_info(args):
    root = Path(args.repo).resolve()
    if not root.is_dir():
        die(f"repository directory does not exist: {root}")
    vcs = detect_vcs(root)
    info = {"path": str(root), "vcs": vcs}
    if vcs == "git":
        r = open_git(root)
        head = r.head.commit
        try:
            desc = r.git.describe("--tags", "--always")
        except git.GitCommandError:
            desc = ""
        info.update({
            "head": head.hexsha,
            "describe": desc,
            "remote": next((rm.url for rm in r.remotes if rm.name == "origin"), r.remotes[0].url if r.remotes else ""),
            "shallow": is_shallow(r),
            "dirty_files": dirty_count(r),
            "head_date": head.committed_datetime.date().isoformat(),
        })
        files = [f for f in r.git.ls_files("-z").split("\0") if f]
    else:
        files = walk_files(root)
    exts, tops = {}, {}
    for f in files:
        ext = PurePosixPath(f).suffix.lower() or PurePosixPath(f).name
        exts[ext] = exts.get(ext, 0) + 1
        top = f.split("/", 1)[0] + ("/" if "/" in f else "")
        tops[top] = tops.get(top, 0) + 1
    base = {PurePosixPath(f).name for f in files}
    test_like = re.compile(r"(^|/)(test|tests|testing|src/test|__tests__)/|(Test|Tests|_test|Spec)\.\w+$|(^|/)test_[^/]+\.py$")
    info.update({
        "files": len(files),
        "extensions": dict(sorted(exts.items(), key=lambda x: -x[1])[:15]),
        "top_level": dict(sorted(tops.items(), key=lambda x: (-x[1], x[0]))[:40]),
        "build_files_at_root": [b for b in BUILD_FILES if (root / b).is_file()],
        "build_files_total": {b: sum(1 for f in files if PurePosixPath(f).name == b) for b in BUILD_FILES if b in base},
        "docs": sorted({f for f in files if re.match(r"^(README|CONTRIBUTING|ARCHITECTURE|DESIGN|HACKING)[^/]*$", f, re.I)}
                       | {t for t in tops if t.lower() in ("doc/", "docs/", "design/", "wiki/")}),
        "test_files": sum(1 for f in files if test_like.search(f)),
        "source_txt": read_source_txt(root),
    })
    emit(info)


def cmd_clone(args):
    url = args.url.strip()
    if url.startswith("-") or not re.match(r"^(https://|ssh://|git@[\w.-]+:)[^\s]+$", url):
        die(f"only https://, ssh://, or git@host: repository URLs are accepted, got {url!r}")
    src = Path(source_dir(args.source, args.root))
    name = args.name or re.sub(r"\.git$", "", url.rstrip("/").rsplit("/", 1)[-1].rsplit(":", 1)[-1])
    name = re.sub(r"[^A-Za-z0-9._-]", "-", name).strip(".-") or "repo"
    dest = src / "_src" / name
    if dest.exists():
        die(f"destination already exists, not overwriting: {dest}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    require_git()
    try:  # GitPython rejects unsafe protocols such as ext:: and dangerous options by default
        cloned = git.Repo.clone_from(url, dest, depth=args.depth)
    except git.GitCommandError as e:
        die(f"git clone failed: {e.stderr.strip() if e.stderr else e}")
    head = cloned.head.commit.hexsha
    emit({"path": dest.relative_to(src).as_posix(), "abs_path": str(dest), "head": head, "depth": args.depth})


def cmd_status(args):
    repo = open_repo(args)
    if repo.vcs != "git":
        emit({"material": repo.material, "vcs": "archive", "version": repo.rev,
              "note": "archive snapshot is treated as immutable; no drift check"})
        return
    head = repo.git.head.commit.hexsha
    dirty = dirty_count(repo.git)
    emit({
        "material": repo.material, "vcs": "git", "pinned": repo.rev, "head": head,
        "drift": head != repo.rev, "dirty_files": dirty, "shallow": is_shallow(repo.git),
        "note": "teaching and citations always read the pinned commit; drift or dirty only means the worktree differs from it" if head != repo.rev or dirty else "",
    })


def cmd_show(args):
    repo = open_repo(args)
    path = norm_path(args.path)
    data = repo.read(path)
    if data is None:
        cands = [f for f in repo.files() if f.endswith("/" + path) or PurePosixPath(f).name == path][:8]
        die(f"{repo.short} has no such path: {path}" + (f"; candidates: {cands}" if cands else ""))
    if b"\0" in data[:8000]:
        die(f"{path} is a binary file")
    lines = decode(data)
    if lines and lines[-1] == "":
        lines = lines[:-1]
    total = len(lines)
    a, b = parse_lines(args.lines, total)
    truncated = False
    if not args.lines and total > SHOW_MAX_LINES:
        b, truncated = SHOW_MAX_LINES, True
    if a > total:
        die(f"line number out of range: file has {total} lines")
    width = len(str(b))
    write(f"# {path} @{repo.short}  lines {a}-{b} of {total}\n")
    for i in range(a, b + 1):
        write(f"{i:>{width}} | {lines[i - 1]}\n")
    if truncated:
        write(f"... file has {total} lines; showing only the first {SHOW_MAX_LINES}; use --lines to select a range\n")


def cmd_ls(args):
    repo = open_repo(args)
    base = norm_path(args.path).rstrip("/") + "/" if args.path else ""
    files = [f for f in repo.files() if f.startswith(base)]
    if base and not files:
        die(f"{repo.short} has no directory {args.path}")
    dirs: dict[str, int] = {}
    top_files = []
    for f in files:
        rest = f[len(base):].split("/")
        if len(rest) == 1:
            top_files.append(rest[0])
        for d in range(1, min(len(rest), args.depth + 1)):
            key = base + "/".join(rest[:d]) + "/"
            dirs[key] = dirs.get(key, 0) + 1
    write(f"# {base or '(repository root)'} @{repo.short}: {len(files)} files\n")
    for d in sorted(dirs):
        write(f"{d}  ({dirs[d]})\n")
    for f in sorted(top_files)[:200]:
        write(base + f + "\n")
    if len(top_files) > 200:
        write(f"... {len(top_files) - 200} more files\n")


def cmd_grep(args):
    repo = open_repo(args)
    specs = [norm_path(p) if not any(c in p for c in "*?[") else p.replace("\\", "/") for p in (args.path or [])]
    opts = ["-n", "-I", "--no-color", "--full-name"] + (["-i"] if args.ignore_case else [])
    opts += ["-F" if args.fixed else "-E", "-e", args.pattern]
    require_git()
    try:
        if repo.vcs == "git":
            out = repo.git.git.grep(*opts, repo.rev, "--", *specs)
        else:  # archive snapshot has no repository; git grep --no-index searches the directory directly
            out = git.Git(str(repo.root)).grep("--no-index", "--exclude-standard", *opts, "--", *specs)
    except git.GitCommandError as e:
        if e.status == 1:  # no matches
            out = ""
        else:
            die(f"git grep failed: {e.stderr.strip() if e.stderr else e}")
    prefix = repo.rev + ":"
    lines = [line[len(prefix):] if line.startswith(prefix) else line for line in out.splitlines()]
    total = len(lines)
    write(f"# grep {args.pattern!r} @{repo.short}: {total} matching lines" + (f", showing only the first {args.max}" if total > args.max else "") + "\n")
    for line in lines[:args.max]:
        write(line[:300] + "\n")


def looks_like_file(path: str) -> bool:
    """Relative path containing / with a common source or document extension; globs and placeholders do not count (avoid treating `put`, `isBounded()`, `a/*.java`, `<material>/x.md` as files)."""
    return "/" in path and not re.search(r"[*?\[<>{}$]", path) and bool(FILE_EXT.search(path))


def extract_refs(text: str):
    """Return [(doc line number, tag, path, start, end, commit, raw)]. start is None when only a path is given without a line number; then only path existence is checked.

    Recognizes three forms:
    1. `path:line` / `path:start-end` in backticks, optionally with a `[material]` tag and `@commit`;
    2. a path alone in backticks, `path` (requires / and a common extension; a filename matching a file in the repository counts as "shorthand" and is not an error);
    3. `path:line` outside backticks (requires / and a common extension), plus `path:line` in `- source:` lines.
    """
    out = []
    for no, line in enumerate(text.split("\n"), 1):
        for m in BT_SPAN.finditer(line):
            inner = m.group(1).strip()
            lm = REF_LINE.fullmatch(inner)
            if lm:
                tag, path, a, b, rev = lm.groups()
                if "://" in path or path.startswith(("http", "www.")):
                    continue
                if "/" not in path and not re.search(r"\.[A-Za-z]\w*$", path):
                    continue  # not a file reference (e.g. host:port)
                out.append((no, tag, path, int(a), int(b or a), rev, m.group(0)))
                continue
            pm = REF_PATH.fullmatch(inner)
            if pm and looks_like_file(pm.group(2)) and "://" not in pm.group(2):
                out.append((no, pm.group(1), pm.group(2), None, None, None, m.group(0)))
        if line.startswith("- source:"):
            body = BT_SPAN.sub("", line)
        else:
            body = BT_SPAN.sub(" ", line)  # backticked refs were handled above
        for m in REF_PLAIN.finditer(body):
            path, a, b, rev = m.groups()
            if not (line.startswith("- source:") or looks_like_file(path)):
                continue
            out.append((no, None, path, int(a), int(b or a), rev, m.group(0)))
    return out


def cmd_check_refs(args):
    repo = open_repo(args)
    names = set(repo.files())
    problems, checked, other = [], 0, 0
    # relative --file paths are resolved in order: current directory -> workspace root -> material directory; <material>/... maps by material name
    bases = [find_root(args.root)]
    if getattr(args, "source", None):
        bases.append(source_dir(args.source, args.root))
    for doc in args.file:
        d = Path(doc)
        if not d.is_file():
            d = next((b / doc for b in bases if (b / doc).is_file()), d)
        if not d.is_file():
            d = workspace_file(bases[0], doc)
        if not d.is_file():
            die(f"file not found: {doc} (looked in current directory, {bases[0]}, and the material directory)")
        for no, tag, path, a, b, rev, raw in extract_refs(d.read_text(encoding="utf-8")):
            if tag and repo.material and tag != repo.material:
                other += 1
                continue
            if not tag and args.tagged_only:
                continue
            checked += 1
            where = {"doc": d.as_posix(), "doc_line": no, "ref": raw}
            p = path.replace("\\", "/")
            while p.startswith("./"):
                p = p[2:]
            if a is None:  # path only: must exist; a file ending with it (only last directory levels given) counts as shorthand, not an error
                if p not in names and not any(f.endswith("/" + p) for f in names):
                    problems.append({**where, "error": f"{repo.short} has no such path"})
                continue
            use_rev = None
            if rev and repo.vcs == "git" and not repo.rev.startswith(rev.lower()):
                try:
                    use_rev = repo.git.commit(rev).hexsha
                except (git.BadName, ValueError):
                    problems.append({**where, "error": f"referenced commit {rev} is not in the local repository (pinned: {repo.short})"})
                    continue
            if use_rev is None and p not in names:
                cands = [f for f in names if f.endswith("/" + p)][:5]
                problems.append({**where, "error": "path is incomplete; use the full path relative to the repository root" if cands else f"{repo.short} has no such path",
                                 **({"candidates": cands} if cands else {})})
                continue
            data = repo.read(p, use_rev)
            if data is None:
                problems.append({**where, "error": f"cannot read {p}"})
                continue
            lines = decode(data)
            n = len(lines) - (1 if lines and lines[-1] == "" else 0)
            if b < a:
                problems.append({**where, "error": "line range is reversed"})
            elif not 1 <= a <= b <= n:
                problems.append({**where, "error": f"line number out of range: file has {n} lines"})
    note = ""
    if checked == 0:
        note = "no references to this material's code in the document" if other else "no checkable references found (path:line in backticks, path alone in backticks, path:line outside backticks)"
        if args.tagged_only and other:
            note += f"; {other} reference(s) tagged with another material name; --tagged-only only checks [{repo.material}]"
    emit({"material": repo.material, "rev": repo.short, "checked": checked, "ok": checked - len(problems),
          "skipped_other_material": other, "problems": problems, **({"note": note} if note else {})})
    sys.exit(1 if problems else 0)


def cmd_history(args):
    repo = open_repo(args)
    if repo.vcs != "git":
        emit({"material": repo.material, "vcs": "archive", "commits": [], "note": "archive snapshot has no version history"})
        return
    path = norm_path(args.path)
    shallow = is_shallow(repo.git)
    commits = []
    if args.lines:  # only git log -L can provide line-range history
        a, b = parse_lines(args.lines, 10**9)
        try:
            out = repo.git.git.log(repo.rev, "-n", str(args.max), "--format=%H", "-s", f"-L{a},{b}:{path}")
        except git.GitCommandError as e:
            die(f"git log failed: {e.stderr.strip() if e.stderr else e}")
        shas = [x for x in out.splitlines() if re.fullmatch(r"[0-9a-f]{40,64}", x)]
        found = [repo.git.commit(x) for x in shas]
    else:
        found = list(repo.git.iter_commits(repo.rev, paths=path, max_count=args.max))
    for c in found:
        commits.append({"commit": c.hexsha[:12], "date": c.committed_datetime.date().isoformat(),
                        "author": c.author.name, "subject": c.summary})
    note = ""
    if shallow:
        note = ("A shallow clone contains very little history; teaching \"evolution\" needs full history; with user consent run "
                f"`git -C \"{repo.root}\" fetch --unshallow`")
    emit({"material": repo.material, "path": path, "lines": args.lines or "", "shallow": shallow,
          "commits": commits, "note": note})


def register(sub):
    common = argparse_parent()
    p = sub.add_parser("repo", help="source repository: overview, pinned-version code reading, search, path:line citation checking, history")
    s = p.add_subparsers(dest="repo_cmd", required=True)
    q = s.add_parser("info", help="repository overview (used during import)")
    q.add_argument("--repo", required=True)
    q.set_defaults(fn=cmd_info)
    q = s.add_parser("clone", help="shallow clone into <material>/_src/<name>")
    q.add_argument("--url", required=True)
    q.add_argument("--source", required=True)
    q.add_argument("--name")
    q.add_argument("--depth", type=int, default=1)
    q.add_argument("--root")
    q.set_defaults(fn=cmd_clone)
    q = s.add_parser("status", parents=[common], help="whether the pinned commit matches the worktree")
    q.set_defaults(fn=cmd_status)
    q = s.add_parser("ls", parents=[common], help="directory tree at the pinned version")
    q.add_argument("--path", help="directory to start from; defaults to repository root")
    q.add_argument("--depth", type=int, default=2)
    q.set_defaults(fn=cmd_ls)
    q = s.add_parser("show", parents=[common], help="print a file at the pinned version with line numbers")
    q.add_argument("--path", required=True)
    q.add_argument("--lines")
    q.set_defaults(fn=cmd_show)
    q = s.add_parser("grep", parents=[common], help="search in the pinned version")
    q.add_argument("--pattern", required=True, help="POSIX ERE as in git grep -E; use -i for case-insensitive search")
    q.add_argument("--path", action="append", help="limit to a path (directory, file, or glob); repeatable")
    q.add_argument("--fixed", action="store_true", help="literal search, not regex")
    q.add_argument("-i", "--ignore-case", action="store_true")
    q.add_argument("--max", type=int, default=200)
    q.set_defaults(fn=cmd_grep)
    q = s.add_parser("check-refs", parents=[common], help="check path:line citations in documents")
    q.add_argument("--file", action="append", required=True)
    q.add_argument("--tagged-only", action="store_true", help="check only references tagged with [material] (for topic documents)")
    q.set_defaults(fn=cmd_check_refs)
    q = s.add_parser("history", parents=[common], help="commit history for a file or code range")
    q.add_argument("--path", required=True)
    q.add_argument("--lines")
    q.add_argument("--max", type=int, default=10)
    q.set_defaults(fn=cmd_history)


def argparse_parent():
    import argparse

    common = argparse.ArgumentParser(add_help=False)
    g = common.add_mutually_exclusive_group()
    g.add_argument("--source", help="repo material folder name or path")
    g.add_argument("--repo", help="repository path (when source.md is not available)")
    common.add_argument("--rev", help="with --repo: commit to read; defaults to HEAD")
    common.add_argument("--root", help="workspace root")
    return common
