"""源码仓库(repo 类型)的只读查看与引用核对。读代码的操作都钉在 source.md 记录的版本上。

  studykit repo info --repo <仓库路径>                         仓库概况(导入时用)
  studykit repo clone --url <URL> --source <资料>              浅克隆到 <资料>/_src/<名称>(经用户同意后才调用)
  studykit repo status --source <资料>                         钉住的提交与当前 HEAD 是否一致
  studykit repo ls --source <资料> [--path <目录>] [--depth 2]       钉住版本的目录树(每个目录的文件数)
  studykit repo show --source <资料> --path <文件> [--lines A-B]
  studykit repo grep --source <资料> --pattern <正则> [--path <路径或通配> ...] [--fixed] [-i] [--max 200]
                     正则是 git grep -E 的 POSIX 扩展正则:不支持 (?i)、反斜杠加 d 等 Perl 写法,忽略大小写用 -i,数字写 [0-9]
  studykit repo check-refs --source <资料> --file <文档> [--file ...] [--tagged-only]
                     --file 的相对路径依次按 当前目录 → 工作区根 → 资料文件夹 解析
  studykit repo history --source <资料> --path <文件> [--lines A-B] [--max 10]

show/grep/check-refs/history 也可以不给 --source,改给 --repo <路径> [--rev <提交>](导入阶段还没有 source.md 时用)。

资料的 _meta/source.md 需要这几行:
  - type: repo
  - path: <仓库工作树路径,绝对路径或相对资料文件夹>
  - vcs: git | archive
  - commit: <提交号;archive 写版本标签>
git 仓库一律读 `git show <commit>:<path>`,工作树里的改动和之后的新提交都不影响引用;
archive(没有 .git 的官方归档快照)直接读工作树文件,视为不可变。路径一律用 / 分隔,相对仓库根。

git 操作用 GitPython(仍需要系统里有 git);归档快照的搜索用 `git grep --no-index`。

引用格式(check-refs 识别):
- 反引号里的 `path:行` 或 `path:起-止`,可带 `@提交`;引用别的资料的代码时在前面加标签:`[caffeine] path:行`。
- 反引号里只写路径的 `path`(带 / 和常见扩展名):只核对路径存在;仓库里有文件以它结尾(只写了后几级目录)算简写,不报错。
- 不在反引号里的 path:行(带 / 和常见扩展名),以及卡片的 `- source:` 行(不需要反引号)。
"""
from __future__ import annotations

import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

os.environ.setdefault("GIT_PYTHON_REFRESH", "quiet")  # 没装 git 时 import 不报错,用到时再提示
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
        die("找不到 git。源码仓库类型需要 git(安装方法见 `studykit env` 的 hints)")


def open_git(path: Path) -> git.Repo:
    require_git()
    try:
        return git.Repo(path)
    except (git.InvalidGitRepositoryError, git.NoSuchPathError):
        die(f"不是 git 仓库:{path}")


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
        die(f"路径应相对仓库根、用 / 分隔且不含 ..:{p!r}")
    return q


@dataclass
class Repo:
    root: Path
    vcs: str            # git | archive
    rev: str            # git:完整提交号;archive:版本标签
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
        hint = ";仓库是浅克隆,可能不含这个提交,需要时经用户同意运行 `git fetch --unshallow`" if is_shallow(r) else ""
        die(f"仓库 {r.working_dir} 里找不到提交 {rev}{hint}")


def read_source_txt(path: Path) -> dict:
    """源码库约定:仓库所在条目里的 SOURCE.txt,`键: 值` 每行一项。git 条目是 <条目>/repo,
    归档条目是 <条目>/src/<名称>-src,所以向上找两级。"""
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
            die(f"{src.name} 不是 repo 类型的资料(_meta/source.md 的 type 为 {meta.get('type')!r})")
        if not meta.get("path"):
            die(f"{src.name}/_meta/source.md 缺少 `- path:` 行")
        path = Path(meta["path"])
        path = (path if path.is_absolute() else src / path).resolve()
        if not path.is_dir():
            die(f"仓库目录不存在:{path}")
        vcs = meta.get("vcs") or detect_vcs(path)
        rev = meta.get("commit", "")
        material = src.name
    elif getattr(args, "repo", None):
        path = Path(args.repo).resolve()
        if not path.is_dir():
            die(f"仓库目录不存在:{path}")
        vcs = detect_vcs(path)
        rev = getattr(args, "rev", None) or ""
        material = ""
    else:
        die("需要 --source <资料> 或 --repo <仓库路径>")
    repo = None
    if vcs == "git":
        repo = open_git(path)
        rev = resolve_rev(repo, rev or "HEAD")
    elif not rev:
        rev = read_source_txt(path).get("版本") or "snapshot"
    return Repo(path, vcs, rev, material, repo)


def parse_lines(spec: str | None, total: int):
    if not spec:
        return 1, total
    m = re.fullmatch(r"(\d+)(?:[-–~,](\d+))?", spec.strip())
    if not m:
        die(f"--lines 应形如 120 或 120-160,实际 {spec!r}")
    a = int(m.group(1))
    b = int(m.group(2) or a)
    if a < 1 or b < a:
        die(f"行号范围不合法:{spec}")
    return a, min(b, total)


def decode(data: bytes) -> list[str]:
    return data.decode("utf-8", "replace").replace("\r\n", "\n").split("\n")


# ---------- 子命令 ----------

def cmd_info(args):
    root = Path(args.repo).resolve()
    if not root.is_dir():
        die(f"仓库目录不存在:{root}")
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
        die(f"只接受 https://、ssh:// 或 git@host: 形式的仓库地址,实际 {url!r}")
    src = Path(source_dir(args.source, args.root))
    name = args.name or re.sub(r"\.git$", "", url.rstrip("/").rsplit("/", 1)[-1].rsplit(":", 1)[-1])
    name = re.sub(r"[^A-Za-z0-9._-]", "-", name).strip(".-") or "repo"
    dest = src / "_src" / name
    if dest.exists():
        die(f"目标已存在,不覆盖:{dest}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    require_git()
    try:  # GitPython 默认拒绝 ext:: 等不安全协议和危险选项
        cloned = git.Repo.clone_from(url, dest, depth=args.depth)
    except git.GitCommandError as e:
        die(f"git clone 失败:{e.stderr.strip() if e.stderr else e}")
    head = cloned.head.commit.hexsha
    emit({"path": dest.relative_to(src).as_posix(), "abs_path": str(dest), "head": head, "depth": args.depth})


def cmd_status(args):
    repo = open_repo(args)
    if repo.vcs != "git":
        emit({"material": repo.material, "vcs": "archive", "version": repo.rev,
              "note": "归档快照视为不可变,不做漂移检查"})
        return
    head = repo.git.head.commit.hexsha
    dirty = dirty_count(repo.git)
    emit({
        "material": repo.material, "vcs": "git", "pinned": repo.rev, "head": head,
        "drift": head != repo.rev, "dirty_files": dirty, "shallow": is_shallow(repo.git),
        "note": "讲解和引用始终读钉住的提交;drift 或 dirty 只说明工作树与之不同" if head != repo.rev or dirty else "",
    })


def cmd_show(args):
    repo = open_repo(args)
    path = norm_path(args.path)
    data = repo.read(path)
    if data is None:
        cands = [f for f in repo.files() if f.endswith("/" + path) or PurePosixPath(f).name == path][:8]
        die(f"{repo.short} 里没有 {path}" + (f";可能是:{cands}" if cands else ""))
    if b"\0" in data[:8000]:
        die(f"{path} 是二进制文件")
    lines = decode(data)
    if lines and lines[-1] == "":
        lines = lines[:-1]
    total = len(lines)
    a, b = parse_lines(args.lines, total)
    truncated = False
    if not args.lines and total > SHOW_MAX_LINES:
        b, truncated = SHOW_MAX_LINES, True
    if a > total:
        die(f"{path} 只有 {total} 行")
    width = len(str(b))
    write(f"# {path} @{repo.short}  第 {a}-{b} 行 / 共 {total} 行\n")
    for i in range(a, b + 1):
        write(f"{i:>{width}} | {lines[i - 1]}\n")
    if truncated:
        write(f"…… 文件共 {total} 行,只显示前 {SHOW_MAX_LINES} 行;用 --lines 指定范围\n")


def cmd_ls(args):
    repo = open_repo(args)
    base = norm_path(args.path).rstrip("/") + "/" if args.path else ""
    files = [f for f in repo.files() if f.startswith(base)]
    if base and not files:
        die(f"{repo.short} 里没有目录 {args.path}")
    dirs: dict[str, int] = {}
    top_files = []
    for f in files:
        rest = f[len(base):].split("/")
        if len(rest) == 1:
            top_files.append(rest[0])
        for d in range(1, min(len(rest), args.depth + 1)):
            key = base + "/".join(rest[:d]) + "/"
            dirs[key] = dirs.get(key, 0) + 1
    write(f"# {base or '(仓库根)'} @{repo.short}:{len(files)} 个文件\n")
    for d in sorted(dirs):
        write(f"{d}  ({dirs[d]})\n")
    for f in sorted(top_files)[:200]:
        write(base + f + "\n")
    if len(top_files) > 200:
        write(f"…… 还有 {len(top_files) - 200} 个文件\n")


def cmd_grep(args):
    repo = open_repo(args)
    specs = [norm_path(p) if not any(c in p for c in "*?[") else p.replace("\\", "/") for p in (args.path or [])]
    opts = ["-n", "-I", "--no-color", "--full-name"] + (["-i"] if args.ignore_case else [])
    opts += ["-F" if args.fixed else "-E", "-e", args.pattern]
    require_git()
    try:
        if repo.vcs == "git":
            out = repo.git.git.grep(*opts, repo.rev, "--", *specs)
        else:  # 归档快照没有仓库,git grep --no-index 直接搜目录
            out = git.Git(str(repo.root)).grep("--no-index", "--exclude-standard", *opts, "--", *specs)
    except git.GitCommandError as e:
        if e.status == 1:  # 没有匹配
            out = ""
        else:
            die(f"git grep 失败:{e.stderr.strip() if e.stderr else e}")
    prefix = repo.rev + ":"
    lines = [line[len(prefix):] if line.startswith(prefix) else line for line in out.splitlines()]
    total = len(lines)
    write(f"# grep {args.pattern!r} @{repo.short}:{total} 处" + (f",只显示前 {args.max} 处" if total > args.max else "") + "\n")
    for line in lines[:args.max]:
        write(line[:300] + "\n")


def looks_like_file(path: str) -> bool:
    """带 / 的相对路径,且扩展名是常见的源码或文档类型;通配符和占位符不算(避免把 `put`、`isBounded()`、`a/*.java`、`<资料>/x.md` 当成文件)。"""
    return "/" in path and not re.search(r"[*?\[<>{}$]", path) and bool(FILE_EXT.search(path))


def extract_refs(text: str):
    """返回 [(文档行号, 标签, 路径, 起, 止, 提交, 原文)]。起为 None 表示只写了路径、没写行号,只核对路径是否存在。

    识别三类:
    1. 反引号里的 `path:行` / `path:起-止`,可带 `[资料名]` 标签和 `@提交`;
    2. 反引号里只写路径的 `path`(要求带 / 和常见扩展名;文件名和仓库里某个文件相同算"简写",不报错);
    3. 不在反引号里的 path:行(要求带 / 和常见扩展名),以及 `- source:` 行里的 path:行。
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
                    continue  # 像 host:port 这样的不是文件引用
                out.append((no, tag, path, int(a), int(b or a), rev, m.group(0)))
                continue
            pm = REF_PATH.fullmatch(inner)
            if pm and looks_like_file(pm.group(2)) and "://" not in pm.group(2):
                out.append((no, pm.group(1), pm.group(2), None, None, None, m.group(0)))
        if line.startswith("- source:"):
            body = BT_SPAN.sub("", line)
        else:
            body = BT_SPAN.sub(" ", line)  # 反引号里的已经在上面处理过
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
    # --file 的相对路径依次按 当前目录 → 工作区根 → 资料文件夹 解析;<资料名>/… 的写法按资料名映射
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
            die(f"文件不存在:{doc}(已依次按当前目录、{bases[0]}、资料文件夹查找)")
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
            if a is None:  # 只写了路径:路径必须存在;仓库里某个文件以它结尾(只写了后几级目录)算简写,不报错
                if p not in names and not any(f.endswith("/" + p) for f in names):
                    problems.append({**where, "error": f"{repo.short} 里没有这个路径"})
                continue
            use_rev = None
            if rev and repo.vcs == "git" and not repo.rev.startswith(rev.lower()):
                try:
                    use_rev = repo.git.commit(rev).hexsha
                except (git.BadName, ValueError):
                    problems.append({**where, "error": f"引用的提交 {rev} 不在本地仓库(钉住的是 {repo.short})"})
                    continue
            if use_rev is None and p not in names:
                cands = [f for f in names if f.endswith("/" + p)][:5]
                problems.append({**where, "error": "路径不完整,应写相对仓库根的完整路径" if cands else f"{repo.short} 里没有这个路径",
                                 **({"candidates": cands} if cands else {})})
                continue
            data = repo.read(p, use_rev)
            if data is None:
                problems.append({**where, "error": f"读不到 {p}"})
                continue
            lines = decode(data)
            n = len(lines) - (1 if lines and lines[-1] == "" else 0)
            if b < a:
                problems.append({**where, "error": "起止行号颠倒"})
            elif not 1 <= a <= b <= n:
                problems.append({**where, "error": f"行号超出范围:文件共 {n} 行"})
    note = ""
    if checked == 0:
        note = "文档里没有引用本资料的代码" if other else "没有找到可核对的引用(反引号里的 path:行、反引号里只写路径的 path、不在反引号里的 path:行)"
        if args.tagged_only and other:
            note += f";{other} 处标的是别的资料名,--tagged-only 只核对 [{repo.material}] 的"
    emit({"material": repo.material, "rev": repo.short, "checked": checked, "ok": checked - len(problems),
          "skipped_other_material": other, "problems": problems, **({"note": note} if note else {})})
    sys.exit(1 if problems else 0)


def cmd_history(args):
    repo = open_repo(args)
    if repo.vcs != "git":
        emit({"material": repo.material, "vcs": "archive", "commits": [], "note": "归档快照没有版本历史"})
        return
    path = norm_path(args.path)
    shallow = is_shallow(repo.git)
    commits = []
    if args.lines:  # 行范围的历史只有 git log -L 能给
        a, b = parse_lines(args.lines, 10**9)
        try:
            out = repo.git.git.log(repo.rev, "-n", str(args.max), "--format=%H", "-s", f"-L{a},{b}:{path}")
        except git.GitCommandError as e:
            die(f"git log 失败:{e.stderr.strip() if e.stderr else e}")
        shas = [x for x in out.splitlines() if re.fullmatch(r"[0-9a-f]{40,64}", x)]
        found = [repo.git.commit(x) for x in shas]
    else:
        found = list(repo.git.iter_commits(repo.rev, paths=path, max_count=args.max))
    for c in found:
        commits.append({"commit": c.hexsha[:12], "date": c.committed_datetime.date().isoformat(),
                        "author": c.author.name, "subject": c.summary})
    note = ""
    if shallow:
        note = ("浅克隆只含很少的历史,讲\"演进\"前需要完整历史;经用户同意后运行 "
                f"`git -C \"{repo.root}\" fetch --unshallow`")
    emit({"material": repo.material, "path": path, "lines": args.lines or "", "shallow": shallow,
          "commits": commits, "note": note})


def register(sub):
    common = argparse_parent()
    p = sub.add_parser("repo", help="源码仓库:概况、钉版本读代码、搜索、核对 path:line 引用、历史")
    s = p.add_subparsers(dest="repo_cmd", required=True)
    q = s.add_parser("info", help="仓库概况(导入时用)")
    q.add_argument("--repo", required=True)
    q.set_defaults(fn=cmd_info)
    q = s.add_parser("clone", help="浅克隆到 <资料>/_src/<名称>")
    q.add_argument("--url", required=True)
    q.add_argument("--source", required=True)
    q.add_argument("--name")
    q.add_argument("--depth", type=int, default=1)
    q.add_argument("--root")
    q.set_defaults(fn=cmd_clone)
    q = s.add_parser("status", parents=[common], help="钉住的提交与工作树是否一致")
    q.set_defaults(fn=cmd_status)
    q = s.add_parser("ls", parents=[common], help="钉住版本的目录树")
    q.add_argument("--path", help="从哪个目录开始,默认仓库根")
    q.add_argument("--depth", type=int, default=2)
    q.set_defaults(fn=cmd_ls)
    q = s.add_parser("show", parents=[common], help="带行号输出钉住版本里的文件")
    q.add_argument("--path", required=True)
    q.add_argument("--lines")
    q.set_defaults(fn=cmd_show)
    q = s.add_parser("grep", parents=[common], help="在钉住的版本里搜索")
    q.add_argument("--pattern", required=True, help="git grep -E 的扩展正则;忽略大小写用 -i")
    q.add_argument("--path", action="append", help="限定路径(目录、文件或通配),可重复")
    q.add_argument("--fixed", action="store_true", help="按字面搜索,不当正则")
    q.add_argument("-i", "--ignore-case", action="store_true")
    q.add_argument("--max", type=int, default=200)
    q.set_defaults(fn=cmd_grep)
    q = s.add_parser("check-refs", parents=[common], help="核对文档里的 path:line 引用")
    q.add_argument("--file", action="append", required=True)
    q.add_argument("--tagged-only", action="store_true", help="只核对带 [资料名] 标签的引用(专题文档用)")
    q.set_defaults(fn=cmd_check_refs)
    q = s.add_parser("history", parents=[common], help="文件或代码段的提交历史")
    q.add_argument("--path", required=True)
    q.add_argument("--lines")
    q.add_argument("--max", type=int, default=10)
    q.set_defaults(fn=cmd_history)


def argparse_parent():
    import argparse

    common = argparse.ArgumentParser(add_help=False)
    g = common.add_mutually_exclusive_group()
    g.add_argument("--source", help="repo 类型的资料文件夹名或路径")
    g.add_argument("--repo", help="仓库路径(没有 source.md 时用)")
    common.add_argument("--rev", help="配合 --repo:要读的提交,默认 HEAD")
    common.add_argument("--root", help="工作区根")
    return common
