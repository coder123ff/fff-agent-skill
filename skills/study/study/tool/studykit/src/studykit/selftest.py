"""Build a small workspace in a temp directory and run every subcommand once: a PDF book, an EPUB book, a web
collection (local HTML, no network), a git repository and an archive snapshot (git parts are skipped when git is not
installed).

  studykit selftest

Run after installing or upgrading; exits 0 when everything passes, otherwise prints failures and exits 1. Never reads
or writes a real workspace.
"""
from __future__ import annotations

import contextlib
import datetime as dt
import io
import json
import os
import re
import shutil
import sys
import tempfile
import traceback
import zipfile
from pathlib import Path

from . import __version__


def _pdf_bytes() -> bytes:
    def esc(s):
        return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    def text(font, size, x, y, s):
        return f"BT /{font} {size} Tf {x} {y} Td ({esc(s)}) Tj ET\n"

    long = "This paragraph explains the demo code below and is long enough to look like body text."
    p1 = (text("F1", 14, 40, 560, "Chapter 1 Demo") + text("F1", 9, 40, 530, long)
          + text("F1", 9, 40, 518, long) + text("F1", 9, 40, 490, "Listing 1.1 Demo code")
          + text("F2", 9, 60, 470, "def f(x):") + text("F2", 9, 81.6, 459, "y = x + 1")
          + text("F2", 9, 81.6, 448, "return y") + text("F1", 9, 40, 420, "Figure 1.1 Demo figure")
          + text("F1", 9, 40, 390, long))
    p2 = text("F1", 12, 40, 560, "1.1 Details") + text("F1", 9, 40, 530, long) + text("F1", 9, 40, 518, long)
    objs = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R 5 0 R] /Count 2 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 420 600] /Resources << /Font << /F1 7 0 R /F2 8 0 R >> >> /Contents 4 0 R >>",
        f"<< /Length {len(p1)} >>\nstream\n{p1}endstream",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 420 600] /Resources << /Font << /F1 7 0 R /F2 8 0 R >> >> /Contents 6 0 R >>",
        f"<< /Length {len(p2)} >>\nstream\n{p2}endstream",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Courier /Encoding /WinAnsiEncoding >>",
    ]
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




def _png() -> bytes:
    import io

    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (1, 1), (255, 0, 0)).save(buf, format="PNG")
    return buf.getvalue()


def _epub(path: Path, png: bytes) -> None:
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("mimetype", "application/epub+zip", compress_type=zipfile.ZIP_STORED)
        z.writestr("META-INF/container.xml",
                   '<?xml version="1.0"?><container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
                   '<rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>')
        z.writestr("OEBPS/content.opf",
                   '<?xml version="1.0"?><package xmlns="http://www.idpf.org/2007/opf" version="3.0">'
                   '<metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>Demo</dc:title></metadata>'
                   '<manifest><item id="c1" href="text/ch1.xhtml" media-type="application/xhtml+xml"/>'
                   '<item id="img" href="images/fig1.png" media-type="image/png"/></manifest>'
                   '<spine><itemref idref="c1"/></spine></package>')
        z.writestr("OEBPS/text/ch1.xhtml",
                   '<html><body><h1>第 1 章 演示</h1><p>正文段落。</p>'
                   '<figure><img src="../images/fig1.png" alt="演示图"/><figcaption>图 1.1　演示图</figcaption></figure>'
                   '<pre>def f(x):\n    return x</pre></body></html>')
        z.writestr("OEBPS/images/fig1.png", png)


NEW = "- stability: 0\n- difficulty: 0\n- reps: 0\n- lapses: 0\n- last_review: -\n"
CARD = ("# ch01 Cards: demo\n\n## card ch01-001\n- type: basic\n- source: Chapter 1 p.1\n- due: 2000-01-01\n" + NEW
        + "\n**Q:** question\n**A:** answer\n")
UCARD = ("# u01 Cards: demo\n\n## card u01-001\n- type: cloze\n- source: u01 src/demo/core.py:2@{rev}\n- due: 2000-01-01\n"
         + NEW + "\n**Q:** increment {{{{c1::inc}}}} by one\n**A:** \n")

WECHAT = """<html><head><meta charset="utf-8"><meta property="og:title" content="演示文章">
<meta property="og:site_name" content="演示号"></head><body>
<div class="nav">导航 首页 归档</div>
<div id="js_content" style="visibility: hidden;">
<h2>一、背景</h2><p>这是一篇演示文章的第一段,讲 <code>put</code> 的写入路径,足够长以便被识别为正文内容。</p>
<p>第二段继续说明为什么要这样设计,并引用 <a href="https://docs.example.com/x">官方文档</a>。</p>
<p><img data-src="https://img.example.com/a.png" src="data:image/gif;base64,AAAA" alt="结构图"></p>
<h2>二、代码</h2>
<figure class="highlight"><table><tr><td class="gutter"><pre>1
2</pre></td><td class="code"><pre>def put(k, v):
    table[k] = v</pre></td></tr></table></figure>
<p>最后一段总结全文,同样足够长,确保正文长度超过定位阈值,避免被判为过短的页面内容。</p>
</div>
<div class="comments">评论区 精彩留言</div>
<script>var ct = "1700000000";</script>
</body></html>"""


def make_git_repo(path: Path) -> str | None:
    """Create a one-commit test repository with GitPython. Writes the object database directly so hooks are not
    triggered, commits are not signed, and the user's git identity config is not read."""
    os.environ.setdefault("GIT_PYTHON_REFRESH", "quiet")
    import git

    try:
        git.refresh()
    except Exception:  # noqa: BLE001
        return None
    (path / "src" / "demo").mkdir(parents=True)
    (path / "src" / "demo" / "core.py").write_text("def inc(x):\n    return x + 1\n\n\ndef dec(x):\n    return x - 1\n",
                                                   encoding="utf-8")
    repo = git.Repo.init(path)
    repo.index.add(["src/demo/core.py"])
    who = git.Actor("studykit", "selftest@example.invalid")
    return repo.index.commit("demo", author=who, committer=who).hexsha


def source_md(title, type_, **kw):
    return f"# {title}\n- type: {type_}\n" + "".join(f"- {k}: {v}\n" for k, v in kw.items())


def cmd_selftest(_args):
    tmp = Path(tempfile.mkdtemp(prefix="studykit-selftest-"))
    failures, skipped = [], []

    def run(*argv, ok=0):
        """Run one subcommand in-process (working directory is the temp workspace) and return stdout; a mismatched
        exit code is recorded as a failure."""
        from .cli import main

        out, err, code = io.StringIO(), io.StringIO(), 0
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                main(list(argv))
            except SystemExit as e:
                if isinstance(e.code, str):
                    print(e.code, file=sys.stderr)
                    code = 1
                else:
                    code = e.code or 0
            except Exception:  # noqa: BLE001
                traceback.print_exc()
                code = 1
        if code != ok:
            failures.append(f"studykit {' '.join(argv)} -> exit code {code}\n{out.getvalue()}{err.getvalue()}")
        return out.getvalue()

    def expect(cond, what):
        if not cond:
            failures.append(what)

    def js(out):
        try:
            return json.loads(out or "{}")
        except json.JSONDecodeError:
            return {}

    old_cwd = os.getcwd()
    os.chdir(tmp)
    try:
        (tmp / "_config").mkdir()
        pbook, ebook = tmp / "materials" / "book" / "demo-pdf", tmp / "materials" / "book" / "demo-epub"
        for b in (pbook, ebook):
            (b / "_meta").mkdir(parents=True)
            (b / "_meta" / "source.md").write_text(source_md("demo", "book"), encoding="utf-8")
        pdf = pbook / "demo-pdf.pdf"
        pdf.write_bytes(_pdf_bytes())
        spec = {"page_offset": 0, "body_start_pdf": 1, "chapters": [{"slug": "ch01-demo", "title": "Chapter 1", "start": 1, "end": 2}]}
        (pbook / "_meta" / "extract_spec.json").write_text(json.dumps(spec), encoding="utf-8")

        env = js(run("env"))
        expect(env.get("pdf_extract_ready") is True, "env: pdf_extract_ready is not true")
        expect(len(run("today").strip()) == 10, "today: output is not YYYY-MM-DD")
        made = Path(run("tmpdir").strip())
        expect(made.is_dir(), "tmpdir: directory was not created")
        run("tmpdir", "--remove", str(made))
        expect(not made.exists(), "tmpdir --remove: directory still exists")
        run("tmpdir", "--remove", str(tmp), ok=1)  # not created by tmpdir; must refuse

        # ---- book: PDF ----
        expect(js(run("pdf", "textlayer", str(pdf))).get("pages") == 2, "pdf textlayer: wrong page count")
        hits = js(run("pdf", "find", "--pdf", str(pdf), "--pattern", "^Chapter")).get("hits", [])
        expect([h["pdf_page"] for h in hits] == [1], f"pdf find: should hit page 1, got {hits}")
        run("pdf", "extract", "--pdf", str(pdf), "--out", str(pbook / "_text"), "--spec", str(pbook / "_meta" / "extract_spec.json"))
        md = (pbook / "_text" / "ch01-demo.md").read_text(encoding="utf-8") if (pbook / "_text" / "ch01-demo.md").is_file() else ""
        expect(re.search(r"def f\(x\):\n {2,}y = x \+ 1\n {2,}return y", md), f"pdf extract: code indentation was not preserved\n{md}")
        expect("<!-- p.1 -->" in md and "<!-- p.2 -->" in md, "pdf extract: page markers missing")
        run("figures", "index", "--source", str(pbook))
        idx = (pbook / "_meta" / "figures.md").read_text(encoding="utf-8") if (pbook / "_meta" / "figures.md").is_file() else ""
        expect("| Listing 1.1 |" in idx and "| Figure 1.1 |" in idx and "pdf:1" in idx, "figures index: figure index is incomplete")
        imgs = js(run("figures", "show", "--source", str(pbook), "--id", "Figure 1.1")).get("images", [])
        expect(bool(imgs) and Path(imgs[0]).read_bytes()[:8] == b"\x89PNG\r\n\x1a\n", "figures show: no PNG generated")
        rendered = js(run("page", "render", "--source", str(pbook), "--page", "2"))
        expect(rendered.get("pdf_page") == 2 and len(rendered.get("images", [])) == 1, "page render: wrong result")
        secs = js(run("sections", "--source", str(pbook), "--unit", "ch01")).get("sections", [])
        expect(any(s["title"] == "1.1 Details" for s in secs), f"sections: section 1.1 not found, got {[s['title'] for s in secs]}")

        # ---- book: EPUB ----
        epub = ebook / "demo-epub.epub"
        png = _png()
        _epub(epub, png)
        expect(js(run("epub", "toc", "--epub", str(epub))).get("spine_count") == 1, "epub toc: wrong spine count")
        espec = tmp / "espec.json"
        espec.write_text(json.dumps({"chapters": [{"slug": "ch01-demo", "title": "第 1 章", "start": 0, "end": 0}]}), encoding="utf-8")
        run("epub", "extract", "--epub", str(epub), "--out", str(ebook / "_text"), "--spec", str(espec))
        run("figures", "index", "--source", str(ebook))
        eimgs = js(run("figures", "show", "--source", str(ebook), "--id", "Figure 1.1")).get("images", [])
        expect(bool(eimgs) and Path(eimgs[0]).read_bytes() == png, "figures show (EPUB): original image not extracted")

        # ---- web: local HTML, no network ----
        wsrc = tmp / "materials" / "web" / "demo-web"
        (wsrc / "_meta").mkdir(parents=True)
        (wsrc / "_meta" / "source.md").write_text(source_md("演示合集", "web"), encoding="utf-8")
        page = tmp / "saved.html"
        page.write_text(WECHAT, encoding="utf-8")
        rep = js(run("web", "fetch", "--source", "demo-web", "--unit", "u01", "--slug", "demo",
                     "--html", str(page), "--url", "https://mp.example.com/s/abc"))
        snap = (wsrc / "_text" / "u01-demo.md")
        text = snap.read_text(encoding="utf-8") if snap.is_file() else ""
        expect(text.startswith("# 演示文章") and "<!-- published: 2023-11-14 -->" in text, f"web fetch: wrong title or publish date {rep}")
        expect("## 一、背景" in text and "`put`" in text, "web fetch: section headings or inline code lost")
        expect("```\ndef put(k, v):\n    table[k] = v\n```" in text, f"web fetch: wrong code block (line-number gutter not removed or indentation lost)\n{text}")
        expect("![结构图](https://img.example.com/a.png)" in text, "web fetch: lazy-loaded image not captured")
        expect("导航" not in text and "评论区" not in text, "web fetch: navigation or comments leaked into the snapshot")
        expect("[官方文档](https://docs.example.com/x)" in text, "web fetch: external link lost")
        run("web", "fetch", "--source", "demo-web", "--unit", "u01", "--slug", "again", "--html", str(page), ok=1)
        wsecs = js(run("sections", "--source", "demo-web", "--unit", "u01")).get("sections", [])
        expect([s["title"] for s in wsecs] == ["一、背景", "二、代码"], f"sections (web): wrong sections {[s['title'] for s in wsecs]}")
        expect(js(run("web", "images", "--source", "demo-web", "--unit", "u01")).get("images", [{}])[0].get("section") == "一、背景",
               "web images: wrong section for image")

        # ---- repo: git repository and archive snapshot ----
        rsrc = tmp / "materials" / "repo" / "demo-repo"
        (rsrc / "_meta").mkdir(parents=True)
        rev = None
        try:
            rev = make_git_repo(tmp / "repo-git")
        except Exception as e:  # noqa: BLE001
            failures.append(f"failed to create test git repository: {e}")
        if rev:
            (rsrc / "_meta" / "source.md").write_text(
                source_md("demo repo", "repo", path=str(tmp / "repo-git"), vcs="git", commit=rev), encoding="utf-8")
            info = js(run("repo", "info", "--repo", str(tmp / "repo-git")))
            expect(info.get("head") == rev and info.get("files") == 1, f"repo info: wrong result {info}")
            st = js(run("repo", "status", "--source", "demo-repo"))
            expect(st.get("drift") is False, f"repo status: drift should be false {st}")
            shown = run("repo", "show", "--source", "demo-repo", "--path", "src/demo/core.py", "--lines", "5-6")
            expect("5 | def dec(x):" in shown and "6 |     return x - 1" in shown, f"repo show: wrong output\n{shown}")
            (tmp / "repo-git" / "src" / "demo" / "core.py").write_text("changed\n", encoding="utf-8")
            shown = run("repo", "show", "--source", "demo-repo", "--path", "src/demo/core.py", "--lines", "1")
            expect("def inc(x):" in shown, "repo show: should read the pinned commit, not the worktree")
            expect(js(run("repo", "status", "--source", "demo-repo")).get("dirty_files") == 1, "repo status: worktree change not detected")
            ls = run("repo", "ls", "--source", "demo-repo")
            expect("src/  (1)" in ls and "src/demo/  (1)" in ls, f"repo ls: wrong output\n{ls}")
            g = run("repo", "grep", "--source", "demo-repo", "--pattern", "return x")
            expect("2 matching lines" in g and "src/demo/core.py:2:" in g, f"repo grep: wrong output\n{g}")
            guide = rsrc / "guide.md"
            guide.write_text("entry `src/demo/core.py:1-2`, see also `localhost:8080`.\n", encoding="utf-8")
            ok = js(run("repo", "check-refs", "--source", "demo-repo", "--file", str(guide)))
            expect(ok.get("checked") == 1 and not ok.get("problems"), f"check-refs: valid citation rejected {ok}")
            guide.write_text("`src/demo/core.py:9` `core.py:1` `[other] x/y.py:1`\n", encoding="utf-8")
            bad = js(run("repo", "check-refs", "--source", "demo-repo", "--file", str(guide), ok=1))
            errs = [p.get("error", "") for p in bad.get("problems", [])]
            expect(len(errs) == 2 and "line number out of range" in errs[0] and "path is incomplete" in errs[1] and bad.get("skipped_other_material") == 1,
                   f"check-refs: invalid citations not caught {bad}")
            hist = js(run("repo", "history", "--source", "demo-repo", "--path", "src/demo/core.py", "--lines", "1-2"))
            expect(len(hist.get("commits", [])) == 1, f"repo history: wrong result {hist}")
            (rsrc / "cards").mkdir()
            ucard = rsrc / "cards" / "u01.md"
            ucard.write_text(UCARD.format(rev=rev[:9]), encoding="utf-8")
            run("cards", "check", str(ucard))
            cref = js(run("repo", "check-refs", "--source", "demo-repo", "--file", str(ucard)))
            expect(cref.get("checked") == 1 and not cref.get("problems"), f"check-refs (card source line): {cref}")
        else:
            skipped.append("git part (git not installed)")
        arch = tmp / "repo-archive"
        (arch / "lib").mkdir(parents=True)
        (arch / "lib" / "a.java").write_text("class A {\n  int x;\n}\n", encoding="utf-8")
        asrc = tmp / "materials" / "repo" / "demo-archive"
        (asrc / "_meta").mkdir(parents=True)
        (asrc / "_meta" / "source.md").write_text(source_md("archive", "repo", path=str(arch), vcs="archive", commit="demo-1.0"),
                                                  encoding="utf-8")
        expect("2 |   int x;" in run("repo", "show", "--source", "demo-archive", "--path", "lib/a.java"), "repo show (archive): wrong output")
        aguide = asrc / "guide.md"
        aguide.write_text("`lib/a.java:2` `lib/a.java:7`\n", encoding="utf-8")
        expect(len(js(run("repo", "check-refs", "--source", "demo-archive", "--file", str(aguide), ok=1)).get("problems", [])) == 1,
               "check-refs (archive): wrong result")
        expect("lib/a.java:2:" in run("repo", "grep", "--source", "demo-archive", "--pattern", "int x"), "repo grep (archive): no match")
        run("repo", "show", "--source", "demo-archive", "--path", "../x", ok=1)  # path escaping the repository must be rejected

        # ---- cards and review ----
        (pbook / "cards").mkdir()
        card = pbook / "cards" / "ch01.md"
        card.write_text(CARD, encoding="utf-8")
        run("cards", "check", str(card))
        broken = tmp / "broken.md"
        broken.write_text(CARD.replace("- difficulty: 0\n", ""), encoding="utf-8")
        run("cards", "check", str(broken), ok=1)
        mismatch = pbook / "cards" / "ch02.md"
        mismatch.write_text(CARD, encoding="utf-8")
        run("cards", "check", str(mismatch), ok=1)  # id prefix does not match file name
        mismatch.unlink()
        due = js(run("review", "due", "--count"))
        expect(due.get("due") == (2 if rev else 1), f"review due: wrong due count {due}")
        g = js(run("review", "grade", "--file", "demo-pdf/cards/ch01.md", "--id", "ch01-001", "--grade", "2"))
        expect(g.get("interval", 0) >= 1 and g.get("reps") == 1 and g.get("last_review") == dt.date.today().isoformat(),
               f"review grade: wrong scheduling result {g}")
        run("cards", "check", str(card))  # format still valid after grade writes back
        units = js(run("review", "units")).get("units", [])
        expect({u["unit"] for u in units} == ({"ch01", "u01"} if rev else {"ch01"}), f"review units: wrong result {units}")
        run("review", "queue")
        expect((pbook / "review" / "queue.md").is_file(), "review queue: queue.md not generated")

        # ---- progress table transitions ----
        table = ("# Learning progress\n\n| Unit | Title | Status | Mode | Quiz | Updated |\n|---|---|---|---|---|---|\n"
                 "| ch01 | Demo | not-started |  |  | 2000-01-01 |\n")
        (pbook / "_meta" / "progress.md").write_text(table, encoding="utf-8")
        run("progress", "set", "--source", "demo-pdf", "--unit", "ch01", "--status", "previewed", "--mode", "explain-first")
        run("progress", "set", "--source", "demo-pdf", "--unit", "ch01", "--status", "taught")
        run("progress", "set", "--source", "demo-pdf", "--unit", "ch01", "--status", "quizzed", "--quiz", "80%", ok=1)  # gate: no records
        (pbook / "quizzes").mkdir()
        (pbook / "quizzes" / "ch01.md").write_text(
            "# ch01 Quiz: Demo\n\n## Round 1 (2000-01-01)\n"
            "| # | Level | Core | Question | Answer summary | Score | Source |\n|---|---|---|---|---|---|---|\n"
            "| 1 | recall | yes | q1 | a1 | 2 | Chapter 1 p.1 |\n\nTotal: 2/2\nResult: passed\n", encoding="utf-8")
        (pbook / "sessions").mkdir()
        (pbook / "sessions" / "2000-01-01.md").write_text(
            "## Teach audit ch01\n- Result: passed\n- Sampled: 1 points (completeness: 1 sections)\n- Gaps: none\n"
            "- Independent: no\n", encoding="utf-8")
        run("progress", "set", "--source", "demo-pdf", "--unit", "ch01", "--status", "quizzed", "--quiz", "80%")
        run("progress", "set", "--source", "demo-pdf", "--unit", "ch01", "--status", "taught")  # roll back to re-teach
        run("progress", "set", "--source", "demo-pdf", "--unit", "ch01", "--status", "quizzed", "--quiz", "90%")
        run("progress", "set", "--source", "demo-pdf", "--unit", "ch01", "--status", "consolidated")
        run("progress", "set", "--source", "demo-pdf", "--unit", "ch01", "--status", "reviewed")
        run("progress", "set", "--source", "demo-pdf", "--unit", "ch01", "--status", "not-started")  # roll back to relearn
        run("progress", "set", "--source", "demo-pdf", "--unit", "ch01", "--status", "quizzed", ok=1)  # jump forward several steps
        run("progress", "set", "--source", "demo-pdf", "--unit", "ch01", "--status", "prepared", ok=1)  # book has no preparation
        run("progress", "set", "--source", "demo-pdf", "--unit", "ch99", "--status", "previewed", ok=1)  # unknown unit
        run("progress", "set", "--source", "demo-pdf", "--unit", "ch01", "--status", "finished", ok=1)  # invalid status
        run("progress", "set", "--source", "demo-pdf", "--unit", "ch01", "--status", "skipped")
        run("progress", "set", "--source", "demo-pdf", "--unit", "ch01", "--status", "previewed", ok=1)  # skipped → previewed rejected
        run("progress", "set", "--source", "demo-pdf", "--unit", "ch01", "--status", "not-started")
        run("progress", "set", "--source", "demo-pdf", "--unit", "ch01", "--status", "reviewed", "--force")  # forced fix
        row = next(l for l in (pbook / "_meta" / "progress.md").read_text(encoding="utf-8").split("\n") if l.startswith("| ch01"))
        expect("reviewed" in row and dt.date.today().isoformat() in row and "90%" in row, f"progress set: wrong write-back {row}")
        sync = js(run("review", "sync"))  # ch01 card interval under 21 days, should roll back to consolidated
        expect(any(c.get("to") == "consolidated" for c in sync.get("changes", [])), f"review sync: should roll back to consolidated {sync}")
        (pbook / "_meta" / "progress.md").unlink()
        (wsrc / "_meta" / "progress.md").write_text(
            "# Learning progress\n\n| Unit | Title | Status | Mode | Quiz | Updated |\n|---|---|---|---|---|---|\n"
            "| u01 | Demo | not-started |  |  | 2000-01-01 |\n", encoding="utf-8")
        run("progress", "set", "--source", "demo-web", "--unit", "u01", "--status", "previewed")  # web not-started → previewed
        run("progress", "set", "--source", "demo-web", "--unit", "u01", "--status", "prepared", ok=1)
        (wsrc / "_meta" / "progress.md").unlink()
        if rev:
            (rsrc / "_meta" / "progress.md").write_text(
                "# Learning progress\n\n| Unit | Title | Status | Mode | Quiz | Updated |\n|---|---|---|---|---|---|\n"
                "| u00 | Map | not-started |  |  | 2000-01-01 |\n| u01 | Demo | not-started |  |  | 2000-01-01 |\n",
                encoding="utf-8")
            run("progress", "set", "--source", "demo-repo", "--unit", "u00", "--status", "previewed")  # u00 has no preparation
            run("progress", "set", "--source", "demo-repo", "--unit", "u01", "--status", "previewed", ok=1)  # repo needs preparation
            run("progress", "set", "--source", "demo-repo", "--unit", "u01", "--status", "prepared")
            run("progress", "set", "--source", "demo-repo", "--unit", "u01", "--status", "previewed")
            (rsrc / "_meta" / "progress.md").unlink()

        srcs = js(run("sources")).get("materials", [])
        expect({(s["material"], s["type"]) for s in srcs} >= {("demo-pdf", "book"), ("demo-web", "web"), ("demo-archive", "repo")},
               f"sources: wrong result {srcs}")

        # ---- errata listing ----
        (pbook / "_meta" / "errata.md").write_text(
            "# Errata\n\n| id | location | kind | material_claim | authority_claim | source | status | checked |\n"
            "|---|---|---|---|---|---|---|---|\n"
            "| E01 | Chapter 1 p.1 | outdated | old claim | new claim | Official docs | unverified | 2000-01-01 |\n"
            "| E02 | Chapter 1 p.2 | incorrect | wrong claim | right claim | RFC | verified | 2000-01-02 |\n", encoding="utf-8")
        pending = js(run("errata", "list", "--status", "unverified"))
        expect(len(pending) == 1 and pending[0]["id"] == "E01" and pending[0]["material"] == "demo-pdf",
               f"errata list: wrong unverified filter {pending}")
        expect(js(run("errata", "list", "--count")).get("count") == 2, "errata list --count: wrong total")
    finally:
        os.chdir(old_cwd)
        shutil.rmtree(tmp, ignore_errors=True)

    if failures:
        print(f"studykit {__version__} selftest failed: {len(failures)} failure(s):")
        for f in failures:
            print("  -", f)
        sys.exit(1)
    extra = f"; skipped: {'; '.join(skipped)}" if skipped else ""
    print(f"studykit {__version__} selftest passed (PDF/EPUB extraction and rendering, figure index, web snapshots, "
          f"source reading and citation checks, sections, card validation, review scheduling, progress transitions{extra})")


def register(sub):
    sub.add_parser("selftest", help="self-test all features in a temp directory").set_defaults(fn=cmd_selftest)
