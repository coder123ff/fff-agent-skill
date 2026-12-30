import datetime as dt
import json
import os
import re
import shutil
import stat
import subprocess
import sys
from pathlib import Path

from studykit import (CONTRACT_VERSION, __version__, cards, common, epub, figures, htmlmd, pdf, pdftext,
                      progress, repo, review, sections, web)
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
    assert norm_id("Figure 2.2") == norm_id("图2.2") == norm_id("图 2.2") == norm_id("Fig. 2.2") == "figure2.2"
    assert norm_id("代码清单 14.1") == norm_id("Listing 14.1") == "listing14.1"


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
    assert again["interval"] == 1 and again["lapses"] == 0  # forgetting a new card is not counted as a lapse
    reviewed = {"due": good["due"], "stability": float(good["stability"]), "difficulty": float(good["difficulty"]),
                "reps": 1, "lapses": 0, "last_review": "2026-01-01"}
    day = dt.date.fromisoformat(good["due"])
    later = review.schedule(reviewed, 2, day)
    assert later["interval"] > good["interval"]
    forgot = review.schedule(reviewed, 0, day)
    assert forgot["lapses"] == 1 and forgot["interval"] == 1


def test_extract_refs():
    text = ("See `src/a/B.java:12-30` and `[caffeine] core/C.java:5@a618bb9`, "
            "not references: `localhost:8080`, `https://x.org:443/a`, `put`, `isBounded()`, `README`\n"
            "path `src/a/B.java`, outside backticks src/a/B.java:3, reversed lines `src/a/B.java:9000-8000`\n"
            "- source: u03 src/a/B.java:12@a618bb9; erratum E01\n")
    refs = [(tag, path, a, b, rev) for _no, tag, path, a, b, rev, _raw in repo.extract_refs(text)]
    # backticked refs first (in order of appearance), then non-backticked refs
    assert refs == [(None, "src/a/B.java", 12, 30, None), ("caffeine", "core/C.java", 5, 5, "a618bb9"),
                    (None, "src/a/B.java", None, None, None), (None, "src/a/B.java", 9000, 8000, None),
                    (None, "src/a/B.java", 3, 3, None), (None, "src/a/B.java", 12, 12, "a618bb9")]
    assert not repo.looks_like_file("caffeine/src/main/**/*.java") and not repo.looks_like_file("<material>/_units/uNN.md")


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
    # comments inside code blocks are not page markers; a page marker before a heading belongs to the previous section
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
    card.write_text("# ch01 Cards: demo\n\n## card ch01-001\n- type: basic\n- source: Chapter 1 p.1\n- due: 2000-01-01\n"
                    "- stability: 0\n- difficulty: 0\n- reps: 0\n- lapses: 0\n- last_review: -\n\n**Q:** question\n**A:** answer\n",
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
    assert r.returncode != 0 and "file not found" in r.stderr.decode("utf-8", "replace").lower()


def test_progress_transitions():
    ok = lambda c, t, ty="book", u="ch01": progress.check_transition(c, t, ty, u) is None
    assert ok("not-started", "previewed") and ok("previewed", "taught") and ok("taught", "quizzed") and ok("quizzed", "consolidated")
    assert ok("consolidated", "reviewed") and ok("reviewed", "consolidated")  # forgetting rolls back
    assert ok("taught", "previewed") and ok("quizzed", "taught")  # roll back to redo
    assert ok("taught", "taught")  # same-status update (failed quiz)
    assert ok("not-started", "skipped") and ok("reviewed", "skipped") and ok("skipped", "not-started")
    assert not ok("not-started", "taught") and not ok("not-started", "quizzed") and not ok("skipped", "previewed")
    assert ok("reviewed", "taught")  # roll back any number of steps
    assert not ok("not-started", "prepared") and not ok("previewed", "prepared")  # book has no preparation
    assert not ok("not-started", "prepared", "web", "u01")
    assert ok("not-started", "prepared", "repo", "u01") and ok("not-started", "prepared", "topic", "u01")
    assert not ok("not-started", "prepared", "repo", "u00") and ok("not-started", "previewed", "repo", "u00")
    assert not ok("not-started", "previewed", "repo", "u01") and not ok("not-started", "previewed", "topic", "u01")
    assert not ok("not-started", "finished") and not ok("bad-status", "previewed")


def test_progress_set_and_sync(tmp_path):
    (tmp_path / "_config").mkdir()
    src = tmp_path / "book"
    (src / "_meta").mkdir(parents=True)
    (src / "_meta" / "source.md").write_text("# demo\n- type: book\n", encoding="utf-8")
    (src / "_meta" / "progress.md").write_text(
        "# Learning progress\n\n| Unit | Title | Status | Mode | Quiz | Updated |\n|---|---|---|---|---|---|\n"
        "| ch01 | Demo | not-started |  |  | 2000-01-01 |\n", encoding="utf-8")
    (src / "cards").mkdir()
    (src / "cards" / "ch01.md").write_text(
        "# ch01 Cards: demo\n\n## card ch01-001\n- type: basic\n- source: Chapter 1 p.1\n- due: 2000-01-01\n"
        "- stability: 0\n- difficulty: 0\n- reps: 0\n- lapses: 0\n- last_review: -\n\n**Q:** q\n**A:** a\n",
        encoding="utf-8")
    run = lambda *a: subprocess.run([sys.executable, "-m", "studykit", *a], capture_output=True, cwd=tmp_path)
    r = run("progress", "set", "--source", "book", "--unit", "ch01", "--status", "previewed", "--mode", "ask-first")
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")
    assert json.loads(r.stdout.decode("utf-8"))["to"] == "previewed"
    r = run("progress", "set", "--source", "book", "--unit", "ch01", "--status", "taught")
    assert r.returncode == 0
    r = run("progress", "set", "--source", "book", "--unit", "ch01", "--status", "consolidated")  # skips quizzed
    assert r.returncode != 0 and "only one step forward" in r.stderr.decode("utf-8", "replace")
    r = run("progress", "set", "--source", "book", "--unit", "ch01", "--status", "quizzed", "--quiz", "85%")
    assert r.returncode != 0  # gated until quiz and audit records exist
    (src / "quizzes").mkdir()
    (src / "quizzes" / "ch01.md").write_text(
        "# ch01 Quiz: demo\n\n## Round 1 (2026-01-01)\n"
        "| # | Level | Core | Question | Answer summary | Score | Source |\n|---|---|---|---|---|---|---|\n"
        "| 1 | recall | yes | q | a | 2 | Chapter 1 p.1 |\n\nTotal: 2/2\nResult: passed\n", encoding="utf-8")
    (src / "sessions").mkdir()
    (src / "sessions" / "2026-01-01.md").write_text(
        "## Teach audit ch01\n- Result: passed\n- Sampled: 1 points (completeness: 1 sections; independent: no)\n"
        "- Gaps: none\n- Independent: no\n", encoding="utf-8")
    r = run("progress", "set", "--source", "book", "--unit", "ch01", "--status", "quizzed", "--quiz", "85%")
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")
    run("progress", "set", "--source", "book", "--unit", "ch01", "--status", "consolidated")
    run("progress", "set", "--source", "book", "--unit", "ch01", "--status", "reviewed")
    r = run("review", "sync")  # new card interval is 0 days, should roll back to consolidated
    assert r.returncode == 0
    changes = json.loads(r.stdout.decode("utf-8"))["changes"]
    assert changes and changes[0]["from"] == "reviewed" and changes[0]["to"] == "consolidated"
    text = (src / "_meta" / "progress.md").read_text(encoding="utf-8")
    assert "| ch01 | Demo | consolidated | ask-first | 85% |" in text


def test_sources_new_and_legacy_layout(tmp_path):
    (tmp_path / "_config").mkdir()
    # new layout: materials/<type>/<name>
    new = tmp_path / "materials" / "book" / "newbook"
    (new / "_meta").mkdir(parents=True)
    (new / "_meta" / "source.md").write_text("# New book\n- type: book\n", encoding="utf-8")
    # legacy layout: direct child of the root
    old = tmp_path / "oldbook"
    (old / "_meta").mkdir(parents=True)
    (old / "_meta" / "source.md").write_text("# Old book\n- type: book\n", encoding="utf-8")
    r = subprocess.run([sys.executable, "-m", "studykit", "sources"], capture_output=True, cwd=tmp_path)
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")
    data = json.loads(r.stdout.decode("utf-8"))
    by = {m["material"]: m for m in data["materials"]}
    assert set(by) == {"newbook", "oldbook"}
    assert by["newbook"]["path"] == "materials/book/newbook"
    assert by["oldbook"]["path"] == "oldbook"
    probs = data["layout_problems"]
    assert any("oldbook" in p and "legacy layout" in p for p in probs), probs
    # type directory and source.md mismatch must be reported
    bad = tmp_path / "materials" / "repo" / "wrongtype"
    (bad / "_meta").mkdir(parents=True)
    (bad / "_meta" / "source.md").write_text("# Wrong\n- type: book\n", encoding="utf-8")
    r = subprocess.run([sys.executable, "-m", "studykit", "sources"], capture_output=True, cwd=tmp_path)
    probs = json.loads(r.stdout.decode("utf-8"))["layout_problems"]
    assert any("wrongtype" in p and "does not match" in p for p in probs), probs
    # --source accepts the material name and finds the new layout
    r = subprocess.run([sys.executable, "-m", "studykit", "sections", "--source", "newbook", "--unit", "ch01"],
                       capture_output=True, cwd=tmp_path)
    assert "no unique" in r.stderr.decode("utf-8", "replace") or r.returncode != 0  # found the dir, but no unit file


# ---- contract consistency: docs, skills, and code must agree ----

STUDY = Path(__file__).resolve().parents[3]  # .../skills/study/study
SUITE_DIR = STUDY.parent                       # .../skills/study
CONVENTIONS = (STUDY / "references" / "conventions.md").read_text(encoding="utf-8")


def test_version_files_agree():
    pyproject = (STUDY / "tool" / "studykit" / "pyproject.toml").read_text(encoding="utf-8")
    assert re.search(r'^version\s*=\s*"([^"]+)"', pyproject, re.M).group(1) == __version__


def test_contract_version_matches_conventions():
    m = re.search(r"^Contract version:\s*(\d+)", CONVENTIONS, re.M)
    assert m and int(m.group(1)) == CONTRACT_VERSION
    template = (STUDY / "references" / "templates" / "setup" / "contract.md").read_text(encoding="utf-8")
    assert re.search(rf"^- contract:\s*{CONTRACT_VERSION}\s*$", template, re.M)


def test_conventions_state_chain_matches_code():
    chain = " → ".join(progress.STATES)
    assert chain in CONVENTIONS, f"conventions.md status chain should be: {chain}"
    assert progress.SKIPPED in CONVENTIONS


def test_conventions_types_match_code():
    for t in common.TYPES:
        assert (STUDY / "references" / "types" / f"{t}.md").is_file(), t
        assert f"`{t}`" in CONVENTIONS
    assert set(common.UNIT_DIRS) == set(common.TYPES)


def test_type_profiles_have_required_sections():
    required = ["Identification", "source.md", "Workflow", "Units and materials", "Citation format", "Verifying citations",
                "Preview", "Teach", "Quiz", "Notes", "Cards", "Time sensitivity and versions"]
    for t in common.TYPES:
        text = (STUDY / "references" / "types" / f"{t}.md").read_text(encoding="utf-8")
        titles = [h.strip() for h in re.findall(r"^##\s+(.+)$", text, re.M)]
        missing = [s for s in required if not any(h.startswith(s) for h in titles)]
        assert not missing, f"{t}.md is missing sections {missing}"


def test_one_skill_layout_and_frontmatter():
    assert sorted(p.name for p in SUITE_DIR.iterdir() if p.is_dir()) == ["study"]
    skill = STUDY / "SKILL.md"
    text = skill.read_text(encoding="utf-8")
    front = text.split("---", 2)[1]
    keys = set(re.findall(r"^([a-z-]+):", front, re.M))
    assert keys <= {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
    assert re.search(r"^name:\s*study\s*$", front, re.M)
    description = re.search(r'^description:\s*"([^"]*)"', front, re.M).group(1)
    assert len(description) < 500 and re.search(r"[A-Za-z]", description)
    for banned in ("user-invocable", "context:", "background:"):
        assert banned not in front, banned
    # every former internal skill is now a stage reference file
    stages = {p.stem for p in (STUDY / "references" / "stages").glob("*.md")}
    assert stages == {"setup", "init-book", "init-repo", "init-web", "init-topic", "code-trace", "synthesize",
                      "preview", "teach", "code-teach", "teach-audit", "quiz", "lab", "notes", "cards",
                      "cards-audit", "review"}
    assert not list(SUITE_DIR.glob("study-*"))
    assert "Independent: no" in text and "references/stages/" in text


def test_contract_problems(tmp_path):
    (tmp_path / "_config").mkdir()
    probs = common.contract_problems(tmp_path)  # missing file is treated as version 1, which is now old
    assert probs and "older" in probs[0]
    (tmp_path / "_config" / "contract.md").write_text(f"- contract: {CONTRACT_VERSION}\n", encoding="utf-8")
    assert common.contract_problems(tmp_path) == []
    (tmp_path / "_config" / "contract.md").write_text(f"- contract: {CONTRACT_VERSION + 1}\n", encoding="utf-8")
    assert "upgrade studykit" in common.contract_problems(tmp_path)[0]
    (tmp_path / "_config" / "contract.md").write_text("garbage\n", encoding="utf-8")
    assert "cannot determine" in common.contract_problems(tmp_path)[0]


# ---- additional coverage: review consolidation and pinned-commit source reading ----

def test_unit_views_consolidation(tmp_path):
    (tmp_path / "_config").mkdir()
    cards = tmp_path / "book" / "cards"
    cards.mkdir(parents=True)
    (tmp_path / "book" / "_meta").mkdir()
    (tmp_path / "book" / "_meta" / "source.md").write_text("# demo\n- type: book\n", encoding="utf-8")

    def card(n, stability, reps, last, due):
        return (f"## card ch01-{n:03d}\n- type: basic\n- source: Chapter 1 p.1\n- due: {due}\n- stability: {stability}\n"
                f"- difficulty: 5\n- reps: {reps}\n- lapses: 0\n- last_review: {last}\n\n**Q:** q{n}\n**A:** a{n}\n\n")

    (cards / "ch01.md").write_text("# ch01 Cards: demo\n\n" + card(1, 40, 3, "2026-01-01", "2026-02-10")
                                   + card(2, 3, 1, "2026-01-01", "2026-01-04"), encoding="utf-8")
    view = review.unit_views(tmp_path)[0]
    assert view["cards"] == 2 and view["consolidated"] is False  # one card has an interval under 21 days
    (cards / "ch01.md").write_text("# ch01 Cards: demo\n\n" + card(1, 40, 3, "2026-01-01", "2026-02-10")
                                   + card(2, 30, 2, "2026-01-01", "2026-01-31"), encoding="utf-8")
    assert review.unit_views(tmp_path)[0]["consolidated"] is True


def test_repo_show_reads_pinned_commit_not_worktree(tmp_path):
    from studykit import selftest

    (tmp_path / "r").mkdir()
    sha = selftest.make_git_repo(tmp_path / "r")
    if sha is None:
        return  # git not available; skip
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
    assert "return x + 1" in out and "x + 100" not in out  # reads the pinned commit


# ---- genre, teaching record and single-skill contract ----

def test_genre_profiles_and_type_profiles():
    assert common.GENRES == ("technical", "nonfiction", "math", "language", "paper")
    for g in common.GENRES:
        text = (STUDY / "references" / "genres" / f"{g}.md").read_text(encoding="utf-8")
        titles = re.findall(r"^##\s+(.+)$", text, re.M)
        for needed in ("Points", "Teaching", "Exercises", "Quiz", "Cards"):
            assert needed in titles, (g, needed)
    for t in common.TYPES:
        text = (STUDY / "references" / "types" / f"{t}.md").read_text(encoding="utf-8")
        assert re.search(r"^- genre:", text, re.M), t
    conv = CONVENTIONS
    assert "genres/<genre>.md" in conv
    assert "literary works" in conv.lower() and "comic" in conv.lower() and "vertical" in conv.lower()
    language = (STUDY / "references" / "genres" / "language.md").read_text(encoding="utf-8").lower()
    assert "two-way" in language and "original" in language
    math = (STUDY / "references" / "genres" / "math.md").read_text(encoding="utf-8").lower()
    assert "hint" in math and "exercise" in math
    paper = (STUDY / "references" / "genres" / "paper.md").read_text(encoding="utf-8").lower()
    assert "critique" in paper and "quiz" in paper


def test_teaching_record_and_audit_documented():
    conv = CONVENTIONS
    assert "_meta/teaching/<unit>.md" in conv
    assert "before it is sent" in conv
    for stage in ("teach", "code-teach"):
        text = (STUDY / "references" / "stages" / f"{stage}.md").read_text(encoding="utf-8")
        assert "_meta/teaching/" in text
    audit = (STUDY / "references" / "stages" / "teach-audit.md").read_text(encoding="utf-8")
    assert "_meta/teaching/" in audit and "Independent: yes|no" in audit and "sample" in audit.lower()
    assert "latest round" in conv.lower() and "skip-audit" in conv and "--no-cards" in conv
    assert "Migrating from contract version 2" in conv


def test_source_genre_read_and_validated(tmp_path):
    src = tmp_path / "m"
    (src / "_meta").mkdir(parents=True)
    (src / "_meta" / "source.md").write_text("# T\n- type: book\n- genre: math\n", encoding="utf-8")
    assert common.source_genre(src) == "math"
    (src / "_meta" / "source.md").write_text("# T\n- type: book\n- genre: poetry\n", encoding="utf-8")
    try:
        common.source_genre(src)
        assert False, "invalid genre should exit"
    except SystemExit:
        pass


# ---- progress gates, escaping and skips ----

def _book_ws(tmp_path):
    (tmp_path / "_config").mkdir()
    src = tmp_path / "materials" / "book" / "demo"
    (src / "_meta").mkdir(parents=True)
    (src / "_meta" / "source.md").write_text("# Demo\n- type: book\n- genre: technical\n", encoding="utf-8")
    (src / "_meta" / "progress.md").write_text(
        "# Learning progress\n\n| Unit | Title | Status | Mode | Quiz | Updated |\n|---|---|---|---|---|---|\n"
        "| ch01 | Demo | not-started |  |  | 2000-01-01 |\n"
        "| ch02 | Other | not-started |  |  | 2000-01-01 |\n", encoding="utf-8")
    return src


def _run(tmp_path, *args):
    return subprocess.run([sys.executable, "-m", "studykit", *args], capture_output=True, cwd=tmp_path)


def _write_quiz(src, unit, result):
    (src / "quizzes").mkdir(exist_ok=True)
    (src / "quizzes" / f"{unit}.md").write_text(
        f"# {unit} Quiz: Demo\n\n## Round 1 (2026-01-01)\n"
        "| # | Level | Core | Question | Answer summary | Score | Source |\n|---|---|---|---|---|---|---|\n"
        "| 1 | recall | yes | q | a | 2 | Chapter 1 p.1 |\n\n"
        f"Total: 2/2\nResult: {result}\n", encoding="utf-8")


def _write_audit(src, unit, result):
    (src / "sessions").mkdir(exist_ok=True)
    path = src / "sessions" / "2026-01-01.md"
    prefix = path.read_text(encoding="utf-8") + "\n" if path.exists() else ""
    path.write_text(prefix + f"## Teach audit {unit}\n- Result: {result}\n- Sampled: 1 points "
                             f"(completeness: 1 sections; independent: yes)\n- Gaps: none\n- Independent: yes\n",
                    encoding="utf-8")


def _write_card(src, unit):
    (src / "cards").mkdir(exist_ok=True)
    (src / "cards" / f"{unit}.md").write_text(
        f"# {unit} Cards: Demo\n\n## card {unit}-001\n- type: basic\n- source: Chapter 1 p.1\n- due: 2000-01-01\n"
        "- stability: 0\n- difficulty: 0\n- reps: 0\n- lapses: 0\n- last_review: -\n\n**Q:** q\n**A:** a\n",
        encoding="utf-8")


def test_progress_gates_quiz_audit_cards_and_skip_logging(tmp_path):
    src = _book_ws(tmp_path)
    assert _run(tmp_path, "progress", "set", "--source", "demo", "--unit", "ch01",
                "--status", "previewed").returncode == 0
    assert _run(tmp_path, "progress", "set", "--source", "demo", "--unit", "ch01",
                "--status", "taught").returncode == 0
    r = _run(tmp_path, "progress", "set", "--source", "demo", "--unit", "ch01", "--status", "quizzed", "--quiz", "80%")
    assert r.returncode != 0 and "no teaching audit" in r.stderr.decode()
    _write_audit(src, "ch01", "gaps")
    _write_quiz(src, "ch01", "failed")
    r = _run(tmp_path, "progress", "set", "--source", "demo", "--unit", "ch01", "--status", "quizzed", "--quiz", "80%")
    assert r.returncode != 0 and "latest audit result" in r.stderr.decode()
    _write_audit(src, "ch01", "passed")
    r = _run(tmp_path, "progress", "set", "--source", "demo", "--unit", "ch01", "--status", "quizzed", "--quiz", "80%")
    assert r.returncode != 0 and "quiz not passed" in r.stderr.decode()
    _write_quiz(src, "ch01", "passed")
    r = _run(tmp_path, "progress", "set", "--source", "demo", "--unit", "ch01", "--status", "quizzed", "--quiz", "80%")
    assert r.returncode == 0, r.stderr.decode()
    r = _run(tmp_path, "progress", "set", "--source", "demo", "--unit", "ch01", "--status", "consolidated")
    assert r.returncode != 0 and "cards invalid" in r.stderr.decode()
    (src / "cards").mkdir()
    (src / "cards" / "ch01.md").write_text("# ch01 Cards: Demo\n", encoding="utf-8")
    r = _run(tmp_path, "progress", "set", "--source", "demo", "--unit", "ch01", "--status", "consolidated")
    assert r.returncode != 0  # empty cards rejected
    _write_card(src, "ch01")
    r = _run(tmp_path, "progress", "set", "--source", "demo", "--unit", "ch01", "--status", "consolidated")
    assert r.returncode == 0, r.stderr.decode()

    # skip flags require a reason and log it in the session file
    for flag in ("previewed", "taught"):
        assert _run(tmp_path, "progress", "set", "--source", "demo", "--unit", "ch02",
                    "--status", flag).returncode == 0
    r = _run(tmp_path, "progress", "set", "--source", "demo", "--unit", "ch02", "--status", "quizzed",
             "--quiz", "70%", "--skip-audit", "--skip-quiz")
    assert r.returncode != 0 and "--reason is required" in r.stderr.decode()
    r = _run(tmp_path, "progress", "set", "--source", "demo", "--unit", "ch02", "--status", "quizzed",
             "--quiz", "70%", "--skip-audit", "--skip-quiz", "--reason", "user chose to skip")
    assert r.returncode == 0, r.stderr.decode()
    r = _run(tmp_path, "progress", "set", "--source", "demo", "--unit", "ch02", "--status", "consolidated",
             "--no-cards", "--reason", "no cards wanted")
    assert r.returncode == 0, r.stderr.decode()
    sessions = list((src / "sessions").glob("*.md"))
    text = "\n".join(p.read_text(encoding="utf-8") for p in sessions)
    assert "user chose to skip" in text and "no cards wanted" in text and "## Progress skip ch02" in text


def test_progress_pipe_title_roundtrips(tmp_path):
    src = _book_ws(tmp_path)
    tbl = src / "_meta" / "progress.md"
    tbl.write_text(tbl.read_text(encoding="utf-8").replace("| ch01 | Demo |", "| ch01 | A | B |"), encoding="utf-8")
    r = _run(tmp_path, "progress", "set", "--source", "demo", "--unit", "ch01", "--status", "previewed")
    assert r.returncode == 0, r.stderr.decode()
    saved = tbl.read_text(encoding="utf-8")
    assert "| ch01 | A \\| B | previewed |" in saved
    r = _run(tmp_path, "sources")
    data = json.loads(r.stdout.decode())
    # sources counts ch01; a title with | survives parsing
    assert any(m["material"] == "demo" and m["units"] == 2 for m in data["materials"])
    r = _run(tmp_path, "progress", "set", "--source", "demo", "--unit", "ch01", "--status", "taught")
    assert r.returncode == 0
    assert "| ch01 | A \\| B | taught |" in tbl.read_text(encoding="utf-8")


def test_cards_check_rejects_empty_and_review_grade_is_atomic(tmp_path):
    (tmp_path / "_config").mkdir()
    book = tmp_path / "materials" / "book" / "demo"
    (book / "_meta").mkdir(parents=True)
    (book / "_meta" / "source.md").write_text("# Demo\n- type: book\n", encoding="utf-8")
    (book / "cards").mkdir()
    empty = book / "cards" / "ch01.md"
    empty.write_text("# ch01 Cards: Demo\n\n", encoding="utf-8")
    r = _run(tmp_path, "cards", "check", "materials/book/demo/cards/ch01.md")
    assert r.returncode != 0 and "no cards found" in r.stdout.decode()
    _write_card(book, "ch01")
    r = _run(tmp_path, "review", "grade", "--file", "materials/book/demo/cards/ch01.md", "--id", "ch01-001", "--grade", "2")
    assert r.returncode == 0, r.stderr.decode()
    assert not list((book / "cards").glob("*.tmp"))
    assert "reps: 1" in (book / "cards" / "ch01.md").read_text(encoding="utf-8")


# ---- web local-file restriction ----

def test_web_image_local_file_restriction(tmp_path):
    ws = tmp_path
    (ws / "_config").mkdir()
    src = ws / "materials" / "web" / "demo"
    (src / "_meta").mkdir(parents=True)
    (src / "_text").mkdir()
    (src / "_meta" / "source.md").write_text("# Web\n- type: web\n- genre: technical\n", encoding="utf-8")
    saved = tmp_path / "saved"
    saved.mkdir()
    (saved / "a.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"x" * 20)
    (tmp_path / "secret.png").write_bytes(b"\x89PNG\r\n\x1a\nsecret")
    snap = src / "_text" / "u01-demo.md"
    snap.write_text(
        "# Demo\n\n<!-- url: https://x.test/a -->\n<!-- capture: saved-html -->\n"
        f"<!-- saved-from: {saved.as_posix()} -->\n\n"
        f"![ok]({(saved / 'a.png').as_uri()})\n\n![bad]({(tmp_path / 'secret.png').as_uri()})\n",
        encoding="utf-8")
    r = _run(ws, "web", "image", "--source", "demo", "--unit", "u01", "--n", "1", "--root", str(ws))
    assert r.returncode == 0, r.stderr.decode()
    r = _run(ws, "web", "image", "--source", "demo", "--unit", "u01", "--n", "2", "--root", str(ws))
    assert r.returncode != 0 and "escapes" in r.stderr.decode()
    # a remotely fetched snapshot may never use file: images
    snap.write_text(snap.read_text(encoding="utf-8").replace("saved-html", "fetch"), encoding="utf-8")
    r = _run(ws, "web", "image", "--source", "demo", "--unit", "u01", "--n", "1", "--root", str(ws))
    assert r.returncode != 0 and "only allowed for saved-html" in r.stderr.decode()
    # saved-html relative image becomes a file URI inside the saved dir
    page = saved / "page.html"
    page.write_text("<html><body><article><h2>H</h2><p>Long enough body text for extraction to keep this paragraph "
                    "as real article content with several words.</p><p><img src='a.png' alt='pic'></p>"
                    "<p>Another paragraph with enough text so the article is accepted and retained.</p>"
                    "</article></body></html>", encoding="utf-8")
    rep = web.snapshot(page.read_bytes(), "https://x.test/page", saved)
    assert (saved / "a.png").as_uri() in rep["markdown"]


def test_web_fetch_records_saved_from(tmp_path):
    ws = tmp_path
    (ws / "_config").mkdir()
    src = ws / "materials" / "web" / "demo"
    (src / "_meta").mkdir(parents=True)
    (src / "_meta" / "source.md").write_text("# Web\n- type: web\n- genre: technical\n", encoding="utf-8")
    saved = tmp_path / "saved"
    saved.mkdir()
    page = saved / "p.html"
    page.write_text("<html><body><article><h1>T</h1><h2>Why</h2>"
                    "<p>Paragraph one is long enough to count as real body text for extraction here.</p>"
                    "<p>Paragraph two is also long enough to count as real body text, with more words added.</p>"
                    "</article></body></html>", encoding="utf-8")
    r = _run(ws, "web", "fetch", "--source", "demo", "--unit", "u01", "--slug", "demo", "--html", str(page))
    assert r.returncode == 0, r.stderr.decode()
    snap = (src / "_text" / "u01-demo.md").read_text(encoding="utf-8")
    assert f"<!-- saved-from: {saved.resolve().as_posix()} -->" in snap


# ---- PDF/EPUB extraction and layout ----

def _make_pdf(pages_content):
    objs = ["<< /Type /Catalog /Pages 2 0 R >>", None]
    n_pages = len(pages_content)
    first_page = 3
    font1 = first_page + 2 * n_pages
    font2 = font1 + 1
    kids = []
    for i, content in enumerate(pages_content):
        pno, cno = first_page + 2 * i, first_page + 2 * i + 1
        kids.append(f"{pno} 0 R")
        objs.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 420 600] /Resources << /Font << /F1 {font1} 0 R "
                    f"/F2 {font2} 0 R >> >> /Contents {cno} 0 R >>")
        objs.append(f"<< /Length {len(content)} >>\nstream\n{content}endstream")
    objs[1] = f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {n_pages} >>"
    objs.append("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
    objs.append("<< /Type /Font /Subtype /Type1 /BaseFont /Courier /Encoding /WinAnsiEncoding >>")
    out = b"%PDF-1.4\n"
    offsets = []
    for i, o in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n{o}\nendobj\n".encode("latin-1")
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    out += "".join(f"{off:010d} 00000 n \n" for off in offsets).encode()
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return out


def _pdf_text(x, y, s, font="F1", size=9):
    s = s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    return f"BT /{font} {size} Tf {x} {y} Td ({s}) Tj ET\n"


def test_pdf_two_columns_and_deskew(tmp_path):
    left = ["Left column line one.", "Left column line two.", "Left column line three.", "Left column line four."]
    right = ["Right column line one.", "Right column line two.", "Right column line three.", "Right column line four."]
    page1 = "".join(_pdf_text(40, 540 - i * 14, l) + _pdf_text(240, 540 - i * 14, r)
                    for i, (l, r) in enumerate(zip(left, right)))
    page2 = ("BT /F1 9 Tf 0.9998 0.02 -0.02 0.9998 40 520 Tm (Skewed line one is readable) Tj "
             "0 -14 Td (Skewed line two is readable) Tj ET\n")
    path = tmp_path / "layout.pdf"
    path.write_bytes(_make_pdf([page1, page2]))
    pages, _mono, stats = pdftext.document_layout(str(path))
    assert "Left column line four." in pages[0] and "Right column line one." in pages[0]
    assert pages[0].index("Left column line four.") < pages[0].index("Right column line one.")
    assert "Skewed line one is readable" in pages[1] and "Skewed line two is readable" in pages[1]
    assert stats["rotated"] == 0


def test_pdf_headers_preserve_exercises_and_repeated_lines(tmp_path):
    assert not pdf.running_head("Exercise 4. Solve x + 3 = 7", "7")
    assert not pdf.running_head("Then graph y = 3x + 7", "7")
    assert pdf.running_head("7", "7")
    assert pdf.running_head("2.2 Title    9", "9")
    page = (_pdf_text(40, 580, "7") + _pdf_text(40, 540, "Exercise 4. Solve x + 3 = 7")
            + _pdf_text(40, 526, "Then graph y = 3x + 7"))
    page2 = (_pdf_text(40, 580, "8") + _pdf_text(40, 540, "Exercise 5. Solve x + 4 = 9")
             + _pdf_text(40, 526, "Then graph y = 4x + 9"))
    path = tmp_path / "header.pdf"
    path.write_bytes(_make_pdf([page, page2]))
    pages, _mono, _stats = pdftext.document_layout(str(path))
    repeated = pdf.repeated_edge_lines(pages)
    body, _ = pdf.convert_page(pages[0], [], "7", None, repeated)
    assert "Exercise 4. Solve x + 3 = 7" in body and "Then graph y = 3x + 7" in body
    assert "\n7\n" not in body
    # a line repeated on page edges across pages is removed; a body line ending in a number is not
    rep = pdf.repeated_edge_lines(["Demo Watermark\nBody text one here.\n", "Demo Watermark\nBody text two here.\n"])
    assert rep and "demo watermark" in rep
    out, _ = pdf.convert_page("Demo Watermark\nExercise 4. Solve x + 3 = 7\n", [], "7", None, rep)
    assert "Demo Watermark" not in out and "Exercise 4. Solve x + 3 = 7" in out


def test_pdf_first_line_indent_text_and_cjk_split():
    text = ("This is a body paragraph that spans\nmultiple lines in the paragraph.\n"
            "    This first-line indented paragraph starts here and continues\n"
            "across a second line with more words.\nAnother normal paragraph follows after this one.\n")
    out, code = pdf.convert_page(text, [], None)
    assert code == 0 and "### This first-line" not in out
    assert "This first-line indented paragraph starts here and continues across a second line with more words." in out
    cjk = ("这是第一段正文内容，讲了一个概念，并且足够长。\n1.2 这一节标题\n"
           "这是下一段正文内容，继续讲解这个问题。\nExercise 4. 求解 x + 3 = 7\n习题 5 计算 y = 3x + 7\n")
    out2, _ = pdf.convert_page_cjk(cjk, [], None)
    assert "### 1.2 这一节标题" in out2
    assert "\n\nExercise 4. 求解 x + 3 = 7\n\n" in out2
    assert "\n\n习题 5 计算 y = 3x + 7" in out2
    assert "继续讲解这个问题。Exercise" not in out2


def test_pdf_ligatures_and_integer_captions():
    assert pdftext.expand_ligatures("efﬁcient ﬂow ﬀ") == "efficient flow ff"
    assert _caption("Figure 1: Demo caption")[:2] == ("Figure", "1")
    assert _caption("### Figure 1: Demo caption")[:2] == ("Figure", "1")
    assert _caption("图 1　演示图")[:2] == ("图", "1")
    assert _caption("Figure 1 shows how this works and why it matters.") is None


def test_sections_top_level_numbered_headings():
    text = ("# Book\n\n## 1 Introduction\n\nBody one.\n\n## 2 Background\n\nBody two.\n\n"
            "## 3 Methods\n\nBody three.\n")
    secs = sections.split_sections(text)
    assert [s["title"] for s in secs] == ["1 Introduction", "2 Background", "3 Methods"]
    assert [s["level"] for s in secs] == [1, 1, 1]
    epub_like = "# Ch\n\n## Chapter 1\n\n### 1.1 A\n\nBody\n\n### 1.1 B\n\nBody\n"
    # when numbered headings exist, they define the sub-sections
    assert [s["title"] for s in sections.split_sections(epub_like)] == ["1.1 A", "1.1 B"]


def test_html_to_markdown_mathml_ruby_and_ligatures():
    raw = ("<html><body><p>Ruby <ruby>漢<rt>かん</rt></ruby> and math "
           "<math><mfrac><mi>a</mi><mi>b</mi></mfrac></math> with efﬁcient ligature.</p>"
           "<p><math><annotation encoding='application/x-tex'>x^2 + y^2</annotation></math></p>"
           "</body></html>")
    md = htmlmd.html_to_md(raw)
    assert "漢(かん)" in md
    assert "\\frac{a}{b}" in md and "$" in md
    assert "x^2 + y^2" in md
    assert "efficient" in md and "ﬁ" not in md


def test_three_digit_unit_ids_everywhere():
    assert common.UNIT.match("ch100") and common.UNIT.match("u123")
    assert common.UNIT_FILE.match("ch100-intro.md")
    assert web.UNIT_RE.match("u100")
    assert cards.HEAD.match("## card ch100-001")
    assert cards.UNIT_STEM.match("ch100")
    assert pdf.SLUG.fullmatch("ch100-intro") and epub.SLUG.fullmatch("ch100-intro")
    assert figures.CH_FILE.match("ch100-intro.md")
    assert review.UNIT.match("u100")


def test_spec_format_in_extract_help():
    for cmd, needle in (("pdf", "page_offset"), ("epub", "chapters")):
        r = subprocess.run([sys.executable, "-m", "studykit", cmd, "extract", "--help"], capture_output=True)
        out = r.stdout.decode("utf-8", "replace")
        assert r.returncode == 0 and needle in out and "spec.json" in out


def test_private_temp_directories(tmp_path):
    if os.name != "posix":
        return
    d = common.tool_dir("perm-test")
    assert stat.S_IMODE(d.stat().st_mode) == 0o700
    r = subprocess.run([sys.executable, "-m", "studykit", "tmpdir"], capture_output=True)
    assert r.returncode == 0
    p = Path(r.stdout.decode().strip())
    try:
        assert stat.S_IMODE(p.stat().st_mode) == 0o700
    finally:
        shutil.rmtree(p, ignore_errors=True)


# ---- additional regression coverage ----

def test_progress_latest_audit_and_quiz_round_decide(tmp_path):
    src = _book_ws(tmp_path)
    _write_audit(src, "ch01", "passed")
    _write_audit(src, "ch01", "gaps")  # later audit overrides
    _write_quiz(src, "ch01", "passed")
    (src / "quizzes" / "ch01.md").write_text(
        (src / "quizzes" / "ch01.md").read_text(encoding="utf-8").rstrip()
        + "\n\n## Round 2 (2026-01-02)\n"
          "| # | Level | Core | Question | Answer summary | Score | Source |\n|---|---|---|---|---|---|---|\n"
          "| 1 | recall | yes | q | a | 0 | Chapter 1 p.1 |\n\nTotal: 0/2\nResult: failed\n", encoding="utf-8")
    for st in ("previewed", "taught"):
        assert _run(tmp_path, "progress", "set", "--source", "demo", "--unit", "ch01", "--status", st).returncode == 0
    r = _run(tmp_path, "progress", "set", "--source", "demo", "--unit", "ch01", "--status", "quizzed", "--quiz", "0%")
    assert r.returncode != 0 and "latest audit result" in r.stderr.decode()
    _write_audit(src, "ch01", "passed")
    r = _run(tmp_path, "progress", "set", "--source", "demo", "--unit", "ch01", "--status", "quizzed", "--quiz", "0%")
    assert r.returncode != 0 and "latest quiz result" in r.stderr.decode()


def test_sources_reports_genre(tmp_path):
    (tmp_path / "_config").mkdir()
    src = tmp_path / "materials" / "book" / "demo"
    (src / "_meta").mkdir(parents=True)
    (src / "_meta" / "source.md").write_text("# Demo\n- type: book\n- genre: math\n", encoding="utf-8")
    r = _run(tmp_path, "sources")
    data = json.loads(r.stdout.decode())
    assert data["materials"][0]["genre"] == "math"


def test_pdf_body_line_ending_in_page_label_not_stripped():
    text = "The answer is 7\nExercise 4. Solve x + 3 = 7\n7\n"
    out, _ = pdf.convert_page(text, [], "7")
    assert "Exercise 4. Solve x + 3 = 7" in out
    assert "The answer is 7" in out
    assert out.strip() != "7"


def test_html_to_markdown_nested_math():
    raw = ("<html><body><p><math><mrow><msup><mi>x</mi><mn>2</mn></msup>"
           "<mo>+</mo><msqrt><mi>y</mi></msqrt><mo>+</mo><mtext>const</mtext></mrow></math></p></body></html>")
    md = htmlmd.html_to_md(raw)
    assert "{x}^{2}" in md and "\\sqrt{y}" in md and "\\text{const}" in md


def test_cards_validate_values_rejects_bad_fields(tmp_path):
    bad = tmp_path / "ch01.md"
    bad.write_text("# ch01 Cards: x\n\n## card ch01-001\n- type: weird\n- source: Chapter 1 p.1\n- due: nope\n"
                   "- stability: -1\n- difficulty: x\n- reps: a\n- lapses: -2\n- last_review: nope\n\n"
                   "**Q:** q\n**A:** a\n", encoding="utf-8")
    probs = cards.validate_values(bad)
    assert any("due is not a valid date" in p for p in probs)
    assert any("type should be basic or cloze" in p for p in probs)
    assert any("reps should be a non-negative integer" in p for p in probs)


def test_epub_extract_accepts_three_digit_slug(tmp_path):
    from studykit import selftest

    epub_path = tmp_path / "demo.epub"
    selftest._epub(epub_path, selftest._png())
    spec = tmp_path / "spec.json"
    spec.write_text(json.dumps({"chapters": [{"slug": "ch100-demo", "title": "Chapter 100", "start": 0, "end": 0}]}),
                    encoding="utf-8")
    out = tmp_path / "out"
    r = subprocess.run([sys.executable, "-m", "studykit", "epub", "extract", "--epub", str(epub_path),
                        "--out", str(out), "--spec", str(spec)], capture_output=True)
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")
    assert (out / "ch100-demo.md").is_file()


def test_pdf_extract_reports_suspect_pages(tmp_path):
    pdf_path = tmp_path / "book.pdf"
    page1 = _pdf_text(40, 540, "Chapter 1 enough content on this page to be a normal chapter opening line.")
    page2 = ""  # blank/short page
    pdf_path.write_bytes(_make_pdf([page1, page2]))
    spec = tmp_path / "spec.json"
    spec.write_text(json.dumps({"page_offset": 0, "body_start_pdf": 1,
                                "chapters": [{"slug": "ch01-demo", "title": "Chapter 1", "start": 1, "end": 2}]}),
                    encoding="utf-8")
    out = tmp_path / "out"
    r = subprocess.run([sys.executable, "-m", "studykit", "pdf", "extract", "--pdf", str(pdf_path),
                        "--out", str(out), "--spec", str(spec)], capture_output=True)
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")
    report = json.loads(r.stdout.decode())["chapters"][0]
    assert "2" in report["suspect_pages"]


def test_conventions_contract_v3_migration_and_gates():
    assert CONTRACT_VERSION == 3 and "Contract version: 3" in CONVENTIONS
    assert "Migrating from contract version 2" in CONVENTIONS
    assert "no-cards" in CONVENTIONS and "--skip-audit" in CONVENTIONS and "--reason" in CONVENTIONS
    assert "per-question" in CONVENTIONS.lower() or "immediately after grading" in CONVENTIONS
