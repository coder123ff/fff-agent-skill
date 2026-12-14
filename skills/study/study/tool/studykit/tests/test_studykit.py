import datetime as dt
import json
import subprocess
import sys

from studykit import pdf, progress, repo, review, sections, web
from studykit.figures import _caption, norm_id


def test_selftest_passes():
    r = subprocess.run([sys.executable, "-m", "studykit", "selftest"], capture_output=True)
    assert r.returncode == 0, r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace")


def test_running_head_only_matches_page_label():
    assert pdf.running_head("2.2 标记位图    9", "9")
    assert pdf.running_head("10　　第 2 章　并发标记", "10")
    assert pdf.running_head("9", "9")
    assert not pdf.running_head("每 8 个字节就会对应标记位图中的 1 个比特", "9")
    assert not pdf.running_head("2.2 标记位图", None)


def test_caption_detection():
    assert _caption("图 2.2　标记位图和区域的内部结构")[:2] == ("图", "2.2")
    assert _caption("代码清单 19.1　基本类型和引用类型")[:2] == ("代码清单", "19.1")
    assert _caption("### Listing 14.1 The Kiada ReplicaSet object manifest")[:2] == ("Listing", "14.1")
    assert _caption("图 2.2 表示堆中的一个区域。位图中的黑色表示已标记。") is None
    assert _caption("Figure 3.1 shows how the pieces fit together and why the scheduler needs them.") is None
    assert norm_id("Figure 2.2") == norm_id("图2.2") == norm_id("图 2.2")


def test_page_label_roundtrip():
    spec = {"page_offset": 20, "body_start_pdf": 21, "roman_offset": 4}
    assert pdf.page_label(29, spec) == "9"
    assert pdf.page_label(8, spec) == "iv"
    assert pdf.pdf_page_of("9", spec) == 29
    assert pdf.pdf_page_of("p.iv", spec) == 8


def test_fsrs_schedule():
    base = dt.date(2026, 1, 1)
    new = {"due": "2026-01-01", "stability": 0.0, "difficulty": 0.0, "reps": 0, "lapses": 0, "last_review": "-"}
    good = review.schedule(new, 2, base)
    assert good["reps"] == 1 and good["lapses"] == 0 and good["last_review"] == "2026-01-01"
    assert good["interval"] >= 1 and float(good["stability"]) > 0
    again = review.schedule(new, 0, base)
    assert again["interval"] == 1 and again["lapses"] == 0  # 新卡忘了不算遗忘
    reviewed = {"due": good["due"], "stability": float(good["stability"]), "difficulty": float(good["difficulty"]),
                "reps": 1, "lapses": 0, "last_review": "2026-01-01"}
    day = dt.date.fromisoformat(good["due"])
    later = review.schedule(reviewed, 2, day)
    assert later["interval"] > good["interval"]
    forgot = review.schedule(reviewed, 0, day)
    assert forgot["lapses"] == 1 and forgot["interval"] == 1


def test_extract_refs():
    text = ("见 `src/a/B.java:12-30` 和 `[caffeine] core/C.java:5@a618bb9`,"
            "不是引用:`localhost:8080`、`https://x.org:443/a`、`put`、`isBounded()`、`README`\n"
            "路径 `src/a/B.java`,反引号外 src/a/B.java:3,行号颠倒 `src/a/B.java:9000-8000`\n"
            "- source: u03 src/a/B.java:12@a618bb9;勘误 E01\n")
    refs = [(tag, path, a, b, rev) for _no, tag, path, a, b, rev, _raw in repo.extract_refs(text)]
    # 先反引号里的(按出现顺序),再不在反引号里的
    assert refs == [(None, "src/a/B.java", 12, 30, None), ("caffeine", "core/C.java", 5, 5, "a618bb9"),
                    (None, "src/a/B.java", None, None, None), (None, "src/a/B.java", 9000, 8000, None),
                    (None, "src/a/B.java", 3, 3, None), (None, "src/a/B.java", 12, 12, "a618bb9")]
    assert not repo.looks_like_file("caffeine/src/main/**/*.java") and not repo.looks_like_file("<资料>/_units/uNN.md")


def test_web_snapshot_generic_article():
    html = """<html><head><title>T - Blog</title><meta name="author" content="Ann Lee">
    <meta property="article:published_time" content="2025-03-04T10:00:00Z"></head><body>
    <header><nav>Home About</nav></header>
    <article><h1>T - Blog</h1><h2>Why</h2><p>Paragraph one is long enough to count as real body text for sure here.</p>
    <pre><code class="language-java">int x = 1;
if (x &gt; 0) {
    x++;
}</code></pre><div class="share-buttons">Share on X</div>
    <p>Paragraph two is also long enough to count as real body text, with more words added.</p>
    <p>Paragraph three keeps going so that the article passes the minimum length threshold easily.</p></article>
    <footer>Copyright</footer></body></html>"""
    snap = web.snapshot(html.replace("\n", "\r\n").encode(), "https://blog.example.com/p/1")
    md = snap["markdown"]
    assert snap["meta"]["author"] == "Ann Lee" and snap["meta"]["published"] == "2025-03-04"
    assert md.startswith("## Why")
    assert "```java\nint x = 1;\nif (x > 0) {\n    x++;\n}\n```" in md
    assert "Home About" not in md and "Copyright" not in md


def test_sections_markdown_blocks():
    text = ("# 第 1 章 演示\n\n<!-- p.1 -->\n\n## 1.1 甲\n\n正文" + "字" * 100 + "\n\n```\na\n\n<!-- p.9 -->\nb\n```\n\n"
            "<!-- p.2 -->\n\n## 1.2 乙\n\n![图](https://x/a.png)\n\n<!-- url: x -->\n")
    secs = sections.split_sections(text)
    assert [s["title"] for s in secs] == ["1.1 甲", "1.2 乙"]
    # 代码块里的注释不是页码标记;小节标题前的页码标记归上一节(书页从上一节末尾翻到下一页)
    assert secs[0]["code_blocks"] == 1 and secs[0]["pages"] == ["1", "2"]
    assert secs[1]["pages"] == ["2"] and secs[1]["images"] == 1


def test_sections_cut_at_shallowest_repeated_level():
    text = ("# 文章\n\n## 背景\n\n正文" + "字" * 100 + "\n\n### 细节\n\n更多\n\n| a | b |\n|---|---|\n| 1 | 2 |\n\n"
            "## 做法\n\n正文\n\n```\n# 不是标题\n```\n")
    secs = sections.split_sections(text)
    assert [s["title"] for s in secs] == ["背景", "做法"] and secs[0]["level"] == 1
    assert secs[0]["md_tables"] == 1 and secs[1]["code_blocks"] == 1
    epub_like = "# 第 3 章\n\n## 第 3 章 标题\n\n### 甲\n\n正文\n\n### 乙\n\n正文\n"
    assert [s["title"] for s in sections.split_sections(epub_like)] == ["第 3 章 标题", "甲", "乙"]


def test_web_heading_demotion_skips_code():
    html = ("<html><head><title>R</title></head><body><article><h1>R</h1><h2>Use</h2>"
            "<p>Ruby example follows, and this paragraph is long enough to be kept as body text by the extractor.</p>"
            "<pre># client code\ncb = CircuitBreaker.new\n</pre>"
            "<p>Another paragraph that is long enough to be kept as body text by the extractor, really.</p></article></body></html>")
    md = web.snapshot(html, "https://x.org/r")["markdown"]
    assert "# client code" in md and "## client code" not in md


def test_cards_check_resolves_against_root(tmp_path):
    (tmp_path / "_config").mkdir()
    (tmp_path / "book" / "cards").mkdir(parents=True)
    card = tmp_path / "book" / "cards" / "ch01.md"
    card.write_text("# ch01 卡片:演示\n\n## card ch01-001\n- type: basic\n- source: 第1章 p.1\n- due: 2000-01-01\n"
                    "- stability: 0\n- difficulty: 0\n- reps: 0\n- lapses: 0\n- last_review: -\n\n**Q:** 问题\n**A:** 答案\n",
                    encoding="utf-8")
    r = subprocess.run([sys.executable, "-m", "studykit", "cards", "check", "book/cards/ch01.md", "--root", str(tmp_path)],
                       capture_output=True, cwd=tmp_path.parent)
    assert r.returncode == 0, r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace")


def test_check_refs_resolves_file_against_root_and_source(tmp_path):
    (tmp_path / "_config").mkdir()
    (tmp_path / "repo" / "lib").mkdir(parents=True)
    (tmp_path / "repo" / "lib" / "a.java").write_text("class A {\n  int x;\n}\n", encoding="utf-8")
    src = tmp_path / "demo"
    (src / "_meta").mkdir(parents=True)
    (src / "_meta" / "source.md").write_text("# demo\n- type: repo\n- path: ../repo\n- vcs: archive\n- commit: demo-1.0\n",
                                             encoding="utf-8")
    (src / "cards").mkdir()
    (src / "cards" / "u01.md").write_text("- source: u01 lib/a.java:2@demo-1.0\n", encoding="utf-8")
    for arg in ("demo/cards/u01.md", "cards/u01.md"):
        r = subprocess.run([sys.executable, "-m", "studykit", "repo", "check-refs", "--source", "demo", "--file", arg,
                            "--root", str(tmp_path)], capture_output=True, cwd=tmp_path.parent)
        assert r.returncode == 0, r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace")
        assert json.loads(r.stdout.decode("utf-8"))["checked"] == 1
    r = subprocess.run([sys.executable, "-m", "studykit", "repo", "check-refs", "--source", "demo", "--file", "nope.md",
                        "--root", str(tmp_path)], capture_output=True, cwd=tmp_path.parent)
    assert r.returncode != 0 and "文件不存在" in r.stderr.decode("utf-8", "replace")


def test_progress_transitions():
    ok = lambda c, t, ty="book", u="ch01": progress.check_transition(c, t, ty, u) is None
    assert ok("未开始", "预习") and ok("预习", "已讲") and ok("已讲", "已测") and ok("已测", "已沉淀")
    assert ok("已沉淀", "已复习") and ok("已复习", "已沉淀")  # 遗忘回退
    assert ok("已讲", "预习") and ok("已测", "已讲")  # 回退重做
    assert ok("已讲", "已讲")  # 同状态更新(测验未通过)
    assert ok("未开始", "跳过") and ok("已复习", "跳过") and ok("跳过", "未开始")
    assert not ok("未开始", "已讲") and not ok("未开始", "已测") and not ok("跳过", "预习")
    assert ok("已复习", "已讲")  # 回退重做允许任意步
    assert not ok("未开始", "已备课") and not ok("预习", "已备课")  # book 无备课
    assert not ok("未开始", "已备课", "web", "u01")
    assert ok("未开始", "已备课", "repo", "u01") and ok("未开始", "已备课", "topic", "u01")
    assert not ok("未开始", "已备课", "repo", "u00") and ok("未开始", "预习", "repo", "u00")
    assert not ok("未开始", "预习", "repo", "u01") and not ok("未开始", "预习", "topic", "u01")
    assert not ok("未开始", "学完了") and not ok("坏状态", "预习")


def test_progress_set_and_sync(tmp_path):
    (tmp_path / "_config").mkdir()
    src = tmp_path / "book"
    (src / "_meta").mkdir(parents=True)
    (src / "_meta" / "source.md").write_text("# demo\n- type: book\n", encoding="utf-8")
    (src / "_meta" / "progress.md").write_text(
        "# 学习进度\n\n| 单元 | 标题 | 状态 | 模式 | 测验 | 更新 |\n|---|---|---|---|---|---|\n"
        "| ch01 | 演示 | 未开始 |  |  | 2000-01-01 |\n", encoding="utf-8")
    (src / "cards").mkdir()
    (src / "cards" / "ch01.md").write_text(
        "# ch01 卡片:演示\n\n## card ch01-001\n- type: basic\n- source: 第1章 p.1\n- due: 2000-01-01\n"
        "- stability: 0\n- difficulty: 0\n- reps: 0\n- lapses: 0\n- last_review: -\n\n**Q:** 问\n**A:** 答\n",
        encoding="utf-8")
    run = lambda *a: subprocess.run([sys.executable, "-m", "studykit", *a], capture_output=True, cwd=tmp_path)
    r = run("progress", "set", "--source", "book", "--unit", "ch01", "--status", "预习", "--mode", "ask-first")
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")
    assert json.loads(r.stdout.decode("utf-8"))["to"] == "预习"
    r = run("progress", "set", "--source", "book", "--unit", "ch01", "--status", "已讲")
    assert r.returncode == 0
    r = run("progress", "set", "--source", "book", "--unit", "ch01", "--status", "已沉淀")  # 跳过 已测
    assert r.returncode != 0 and "只能前进一步" in r.stderr.decode("utf-8", "replace")
    r = run("progress", "set", "--source", "book", "--unit", "ch01", "--status", "已测", "--quiz", "85%")
    assert r.returncode == 0
    run("progress", "set", "--source", "book", "--unit", "ch01", "--status", "已沉淀")
    run("progress", "set", "--source", "book", "--unit", "ch01", "--status", "已复习")
    r = run("review", "sync")  # 新卡间隔 0 天,应回退 已沉淀
    assert r.returncode == 0
    changes = json.loads(r.stdout.decode("utf-8"))["changes"]
    assert changes and changes[0]["from"] == "已复习" and changes[0]["to"] == "已沉淀"
    text = (src / "_meta" / "progress.md").read_text(encoding="utf-8")
    assert "| ch01 | 演示 | 已沉淀 | ask-first | 85% |" in text


def test_sources_new_and_legacy_layout(tmp_path):
    (tmp_path / "_config").mkdir()
    # 新布局 materials/<type>/<name>
    new = tmp_path / "materials" / "book" / "newbook"
    (new / "_meta").mkdir(parents=True)
    (new / "_meta" / "source.md").write_text("# 新书\n- type: book\n", encoding="utf-8")
    # 旧布局:根的直接子目录
    old = tmp_path / "oldbook"
    (old / "_meta").mkdir(parents=True)
    (old / "_meta" / "source.md").write_text("# 旧书\n- type: book\n", encoding="utf-8")
    r = subprocess.run([sys.executable, "-m", "studykit", "sources"], capture_output=True, cwd=tmp_path)
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")
    data = json.loads(r.stdout.decode("utf-8"))
    by = {m["material"]: m for m in data["materials"]}
    assert set(by) == {"newbook", "oldbook"}
    assert by["newbook"]["path"] == "materials/book/newbook"
    assert by["oldbook"]["path"] == "oldbook"
    probs = data["layout_problems"]
    assert any("oldbook" in p and "旧布局" in p for p in probs), probs
    # 类型目录与 source.md 不一致要报出来
    bad = tmp_path / "materials" / "repo" / "wrongtype"
    (bad / "_meta").mkdir(parents=True)
    (bad / "_meta" / "source.md").write_text("# 错\n- type: book\n", encoding="utf-8")
    r = subprocess.run([sys.executable, "-m", "studykit", "sources"], capture_output=True, cwd=tmp_path)
    probs = json.loads(r.stdout.decode("utf-8"))["layout_problems"]
    assert any("wrongtype" in p and "不一致" in p for p in probs), probs
    # --source 用资料名能定位到新布局
    r = subprocess.run([sys.executable, "-m", "studykit", "sections", "--source", "newbook", "--unit", "ch01"],
                       capture_output=True, cwd=tmp_path)
    assert "找不到唯一" in r.stderr.decode("utf-8", "replace") or r.returncode != 0  # 定位到了目录但没有单元文件


# ---- 契约一致性:文档、技能、代码三处说法必须一致 ----

import importlib.util
import re
from pathlib import Path

from studykit import CONTRACT_VERSION, __version__, common

STUDY = Path(__file__).resolve().parents[3]  # .../skills/study/study
SUITE_DIR = STUDY.parent                       # .../skills/study
CONVENTIONS = (STUDY / "references" / "conventions.md").read_text(encoding="utf-8")


def _install_module():
    spec = importlib.util.spec_from_file_location("study_install", STUDY / "scripts" / "install.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_version_files_agree():
    pyproject = (STUDY / "tool" / "studykit" / "pyproject.toml").read_text(encoding="utf-8")
    assert re.search(r'^version\s*=\s*"([^"]+)"', pyproject, re.M).group(1) == __version__


def test_contract_version_matches_conventions():
    m = re.search(r"^契约版本:\s*(\d+)", CONVENTIONS, re.M)
    assert m and int(m.group(1)) == CONTRACT_VERSION
    template = (SUITE_DIR / "study-setup" / "templates" / "contract.md").read_text(encoding="utf-8")
    assert re.search(rf"^- contract:\s*{CONTRACT_VERSION}\s*$", template, re.M)


def test_conventions_state_chain_matches_code():
    chain = " → ".join(progress.STATES)
    assert chain in CONVENTIONS, f"conventions.md 的状态链应为:{chain}"
    assert progress.SKIPPED in CONVENTIONS


def test_conventions_types_match_code():
    for t in common.TYPES:
        assert (STUDY / "references" / "types" / f"{t}.md").is_file(), t
        assert f"`{t}`" in CONVENTIONS
    assert set(common.UNIT_DIRS) == set(common.TYPES)


def test_type_profiles_have_required_sections():
    required = ["识别", "source.md", "流程", "单元与材料", "引用格式", "核对出处", "预习", "讲解", "测验", "笔记",
                "卡片", "时效与版本"]
    for t in common.TYPES:
        text = (STUDY / "references" / "types" / f"{t}.md").read_text(encoding="utf-8")
        titles = [h.strip() for h in re.findall(r"^##\s+(.+)$", text, re.M)]
        missing = [s for s in required if not any(h.startswith(s) for h in titles)]
        assert not missing, f"{t}.md 缺少小节 {missing}"


def test_install_suite_matches_directories():
    mod = _install_module()
    on_disk = sorted(p.name for p in SUITE_DIR.iterdir() if (p / "SKILL.md").is_file())
    assert sorted(mod.SUITE) == on_disk
    assert mod.check_dir(SUITE_DIR) == []


def test_fork_skills_listed_in_entry_match_frontmatter():
    entry = (STUDY / "SKILL.md").read_text(encoding="utf-8")
    listed = set(re.findall(r"`(study-[a-z-]+)`", re.search(r"\*\*fork 技能\*\*.*", entry).group(0)))
    actual = set()
    for p in SUITE_DIR.glob("*/SKILL.md"):
        front = p.read_text(encoding="utf-8").split("---")[1]
        if re.search(r"^context:\s*fork\s*$", front, re.M) and p.parent.name != "study":
            actual.add(p.parent.name)
    # 入口列出的是"各导入技能"这类概括,展开后要覆盖全部 init 技能
    listed |= {n for n in actual if n.startswith("study-init-")} if "各导入技能" in entry else set()
    assert actual == listed, (actual - listed, listed - actual)


def test_contract_problems(tmp_path):
    (tmp_path / "_config").mkdir()
    assert common.contract_problems(tmp_path) == []  # 没有文件按版本 1 处理
    (tmp_path / "_config" / "contract.md").write_text(f"- contract: {CONTRACT_VERSION}\n", encoding="utf-8")
    assert common.contract_problems(tmp_path) == []
    (tmp_path / "_config" / "contract.md").write_text(f"- contract: {CONTRACT_VERSION + 1}\n", encoding="utf-8")
    assert "升级 studykit" in common.contract_problems(tmp_path)[0]
    (tmp_path / "_config" / "contract.md").write_text("乱写\n", encoding="utf-8")
    assert "无法判断" in common.contract_problems(tmp_path)[0]


# ---- 补充覆盖:复习巩固判定、钉住提交读源码 ----

def test_unit_views_consolidation(tmp_path):
    (tmp_path / "_config").mkdir()
    cards = tmp_path / "book" / "cards"
    cards.mkdir(parents=True)
    (tmp_path / "book" / "_meta").mkdir()
    (tmp_path / "book" / "_meta" / "source.md").write_text("# demo\n- type: book\n", encoding="utf-8")

    def card(n, stability, reps, last, due):
        return (f"## card ch01-{n:03d}\n- type: basic\n- source: 第1章 p.1\n- due: {due}\n- stability: {stability}\n"
                f"- difficulty: 5\n- reps: {reps}\n- lapses: 0\n- last_review: {last}\n\n**Q:** q{n}\n**A:** a{n}\n\n")

    (cards / "ch01.md").write_text("# ch01 卡片:演示\n\n" + card(1, 40, 3, "2026-01-01", "2026-02-10")
                                   + card(2, 3, 1, "2026-01-01", "2026-01-04"), encoding="utf-8")
    view = review.unit_views(tmp_path)[0]
    assert view["cards"] == 2 and view["consolidated"] is False  # 有一张间隔不足 21 天
    (cards / "ch01.md").write_text("# ch01 卡片:演示\n\n" + card(1, 40, 3, "2026-01-01", "2026-02-10")
                                   + card(2, 30, 2, "2026-01-01", "2026-01-31"), encoding="utf-8")
    assert review.unit_views(tmp_path)[0]["consolidated"] is True


def test_repo_show_reads_pinned_commit_not_worktree(tmp_path):
    from studykit import selftest

    (tmp_path / "r").mkdir()
    sha = selftest.make_git_repo(tmp_path / "r")
    if sha is None:
        return  # 没有 git 可用,跳过
    (tmp_path / "r" / "src" / "demo" / "core.py").write_text("def inc(x):\n    return x + 100\n", encoding="utf-8")
    ws = tmp_path / "ws"
    (ws / "_config").mkdir(parents=True)
    src = ws / "demo"
    (src / "_meta").mkdir(parents=True)
    (src / "_meta" / "source.md").write_text(
        f"# demo\n- type: repo\n- path: {(tmp_path / 'r').as_posix()}\n- vcs: git\n- commit: {sha}\n", encoding="utf-8")
    r = subprocess.run([sys.executable, "-m", "studykit", "repo", "show", "--source", "demo", "--path", "src/demo/core.py",
                        "--root", str(ws)], capture_output=True, cwd=ws)
    out = r.stdout.decode("utf-8", "replace")
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")
    assert "return x + 1" in out and "x + 100" not in out  # 读的是钉住的提交
