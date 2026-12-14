"""各子命令共用的小工具:输出编码、JSON、临时目录与缓存、工作区与资料定位。

资料(material)= `materials/<类型>/<资料名>/`,含 `_meta/source.md`,里面有一行 `- type: book|repo|web|topic`。
旧布局(工作区根的直接子目录)仍兼容,`studykit sources` 会提示迁移。资料名在工作区内唯一。
单元 = 学习的最小粒度,book 用 chNN,其他类型用 uNN。
"""
from __future__ import annotations

import json
import re
import sys
import tempfile
import time
from pathlib import Path

CACHE_MAX_AGE = 2 * 24 * 3600  # 秒;缓存和渲染图超过这个时间自动清理
TYPES = ("book", "repo", "web", "topic")
UNIT = re.compile(r"^(?:ch|u)\d{2}$")
UNIT_FILE = re.compile(r"^((?:ch|u)\d{2})-[a-z0-9]+(?:-[a-z0-9]+)*\.md$")
META_LINE = re.compile(r"^- ([^\s:]+):[ \t]*(.*?)\s*$")
# 单元材料所在目录:book、web 是原文快照(_text),repo、topic 是备课生成的导读或综合文本(_units)
UNIT_DIRS = {"book": "_text", "web": "_text", "repo": "_units", "topic": "_units"}
_atexit_registered = False


def setup_stdio() -> None:
    # Windows 控制台默认 GBK 且换行为 \r\n;统一为 UTF-8 + \n,调用方无需再处理编码和回车
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):  # 自检时 stdout 被换成 StringIO
            s.reconfigure(encoding="utf-8", newline="\n")
    global _atexit_registered
    if _atexit_registered:
        return
    _atexit_registered = True
    # 输出接到 `| head` 之类提前关闭的管道时,解释器退出阶段会报 "Exception ignored ... OSError"。
    # atexit 在解释器刷新 stdout 之前运行:先自己刷新,只有刷新失败(管道已关)才把 stdout 指向空设备。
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
    """把 stdout 指向空设备,免得退出时解释器再报一次写入错误。"""
    import os

    try:
        devnull = os.open(os.devnull, os.O_WRONLY)
        os.dup2(devnull, sys.stdout.fileno())
    except (OSError, ValueError, AttributeError):
        pass


def emit(obj, indent: int | None = 1) -> None:
    write(json.dumps(obj, ensure_ascii=False, indent=indent) + "\n")


def write(text: str) -> None:
    """写一行到 stdout。管道被对方关闭(Windows 上表现为 OSError)时安静结束,退出码 0。"""
    try:
        sys.stdout.write(text)
    except OSError:
        _pipe_closed()
        sys.exit(0)


def tool_dir(name: str) -> Path:
    """系统临时目录下 studykit 专用的子目录(cache / render),顺带清掉过期文件。"""
    d = Path(tempfile.gettempdir()) / "studykit" / name
    d.mkdir(parents=True, exist_ok=True)
    now = time.time()
    for f in d.iterdir():
        try:
            if f.is_file() and now - f.stat().st_mtime > CACHE_MAX_AGE:
                f.unlink()
        except OSError:
            pass
    return d


def find_root(given: str | None) -> Path:
    """工作区根:当前目录及各级父目录中第一个含 `_config/` 的;否则当前目录唯一一个含 `_config/`
    的直接子目录(如工程里的 study/);都没有则用当前目录。

    不用 .claude/、AGENTS.md 之类做标记:技能可能装在用户级目录,资料目录里也可能有自己的 AGENTS.md。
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
        sys.exit(f"当前目录下有多个工作区 {[d.name for d in subs]},请用 --root 指定")
    return here


def is_source(d: Path) -> bool:
    return d.is_dir() and not d.name.startswith(("_", ".")) and (d / "_meta" / "source.md").is_file()


def sources(root: Path):
    """全部资料:新布局 materials/<类型>/<资料名> 优先,旧布局(根的直接子目录)兼容。同名只返回一个。"""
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
    """按资料名找目录(含重名的),供 --source 解析。"""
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
    """布局检查:类型目录名、目录与 source.md 的 type 一致性、旧布局残留、资料重名。"""
    problems, seen = [], {}
    mroot = root / "materials"
    if mroot.is_dir():
        for tdir in sorted(mroot.iterdir()):
            if not tdir.is_dir() or tdir.name.startswith(("_", ".")):
                continue
            if tdir.name not in TYPES:
                problems.append(f"materials/{tdir.name}: 类型目录名应为 {'/'.join(TYPES)}")
            for d in sorted(tdir.iterdir()):
                if is_source(d):
                    t = read_meta(d).get("type", "")
                    if t != tdir.name:
                        problems.append(f"materials/{tdir.name}/{d.name}: source.md 的 type 是 {t!r},与类型目录不一致")
    for d in sources(root):
        rel = d.relative_to(root).as_posix()
        if "/" not in rel:
            problems.append(f"{d.name}: 资料还在工作区根目录(旧布局),建议迁到 materials/{read_meta(d).get('type', '<类型>')}/{d.name}")
        if d.name in seen:
            problems.append(f"资料名 {d.name} 重复:{seen[d.name]} 和 {rel};资料名必须唯一")
        seen[d.name] = rel
    return problems


def contract_problems(root: Path) -> list[str]:
    """工作区记录的契约版本(_config/contract.md 的 `- contract: N`)与工具不一致时的提示。没有该文件按版本 1 处理。"""
    from . import CONTRACT_VERSION

    f = root / "_config" / "contract.md"
    have = 1
    if f.is_file():
        m = re.search(r"^-\s*contract:\s*(\d+)", f.read_text(encoding="utf-8"), re.M)
        have = int(m.group(1)) if m else 0
    if have == CONTRACT_VERSION:
        return []
    if have == 0:
        return ["_config/contract.md 里没有 `- contract: N` 一行,无法判断工作区契约版本"]
    if have < CONTRACT_VERSION:
        return [f"工作区契约版本 {have} 低于 studykit 的 {CONTRACT_VERSION}:先按 conventions.md 迁移工作区,再继续"]
    return [f"工作区契约版本 {have} 高于 studykit 的 {CONTRACT_VERSION}:先升级 studykit(study-setup action=tool)"]


def workspace_file(root: Path, given: str) -> Path:
    """工作区内文件的相对路径解析:先按工作区根;首段是资料名时(如 <资料>/cards/ch01.md)映射到资料目录。"""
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
    """读 `_meta/source.md` 里的 `- 键: 值` 行(同名键取第一次出现的),另加 `title`(第一个 # 标题)。"""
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
        sys.exit(f"{src.name}/_meta/source.md 不存在:资料还没导入(或导入时还没写 source.md)")
    t = read_meta(src).get("type", "")
    if t not in TYPES:
        sys.exit(f"{src.name}/_meta/source.md 缺少合法的 `- type:` 行(取值 {'/'.join(TYPES)}),实际 {t!r}")
    return t


def source_dir(given: str, root: str | None = None) -> Path:
    """--source 可以是资料文件夹路径,也可以是工作区里的资料名(按名字在全部资料里找,要求唯一)。"""
    p = Path(given)
    if not p.is_absolute() and not p.exists():
        rt = find_root(root)
        p = rt / given
        if not p.is_dir():
            hits = source_lookup(rt, given)
            if len(hits) == 1:
                p = hits[0]
            elif len(hits) > 1:
                sys.exit(f"资料名 {given} 重复:{[d.relative_to(rt).as_posix() for d in hits]},请用路径指定")
    p = p.resolve()
    if not p.is_dir():
        hint = "" if root else ";资料在别的工作区时加 --root <工作区根>"
        sys.exit(f"找不到资料文件夹: {given}{hint}")
    return p


def unit_dir(src: Path) -> Path:
    return src / UNIT_DIRS[source_type(src)]


def unit_file(src: Path, unit: str) -> Path:
    if not UNIT.match(unit):
        sys.exit(f"单元编号应形如 ch03 或 u03,实际 {unit!r}")
    files = sorted(unit_dir(src).glob(f"{unit}-*.md"))
    if len(files) != 1:
        sys.exit(f"{src.name}/{unit_dir(src).name} 下找不到唯一的 {unit}-*.md(实际 {[f.name for f in files]})")
    return files[0]
