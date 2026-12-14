"""在临时目录里造一个小工作区,把所有子命令跑一遍:一本 PDF 书、一本 EPUB 书、一个网页合集(本地 HTML,
不联网)、一个 git 仓库和一个归档快照(没装 git 时跳过 git 部分)。

  studykit selftest

安装或升级后运行;全部通过时退出码 0,否则打印失败项并以 1 结束。不读写真实工作区。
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
CARD = ("# ch01 卡片:演示\n\n## card ch01-001\n- type: basic\n- source: 第1章 p.1\n- due: 2000-01-01\n" + NEW
        + "\n**Q:** 问题\n**A:** 答案\n")
UCARD = ("# u01 卡片:演示\n\n## card u01-001\n- type: cloze\n- source: u01 src/demo/core.py:2@{rev}\n- due: 2000-01-01\n"
         + NEW + "\n**Q:** 计数在 {{{{c1::inc}}}} 里加一\n**A:** \n")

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
    """用 GitPython 建一个只有一次提交的测试仓库。直接写对象库,不触发钩子、不签名、不读用户的 git 身份配置。"""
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
        """在本进程里跑一条子命令(工作目录是临时工作区),返回 stdout;退出码不符时记为失败。"""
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
            failures.append(f"studykit {' '.join(argv)} → 退出码 {code}\n{out.getvalue()}{err.getvalue()}")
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
        expect(env.get("pdf_extract_ready") is True, "env: pdf_extract_ready 不为 true")
        expect(len(run("today").strip()) == 10, "today: 输出不是 YYYY-MM-DD")
        made = Path(run("tmpdir").strip())
        expect(made.is_dir(), "tmpdir: 没有建出目录")
        run("tmpdir", "--remove", str(made))
        expect(not made.exists(), "tmpdir --remove: 目录还在")
        run("tmpdir", "--remove", str(tmp), ok=1)  # 不是 tmpdir 建的目录,必须拒绝

        # ---- book:PDF ----
        expect(js(run("pdf", "textlayer", str(pdf))).get("pages") == 2, "pdf textlayer: 页数不对")
        hits = js(run("pdf", "find", "--pdf", str(pdf), "--pattern", "^Chapter")).get("hits", [])
        expect([h["pdf_page"] for h in hits] == [1], f"pdf find: 应命中第 1 页,实际 {hits}")
        run("pdf", "extract", "--pdf", str(pdf), "--out", str(pbook / "_text"), "--spec", str(pbook / "_meta" / "extract_spec.json"))
        md = (pbook / "_text" / "ch01-demo.md").read_text(encoding="utf-8") if (pbook / "_text" / "ch01-demo.md").is_file() else ""
        expect(re.search(r"def f\(x\):\n {2,}y = x \+ 1\n {2,}return y", md), f"pdf extract: 代码缩进没有保留\n{md}")
        expect("<!-- p.1 -->" in md and "<!-- p.2 -->" in md, "pdf extract: 缺页码标记")
        run("figures", "index", "--source", str(pbook))
        idx = (pbook / "_meta" / "figures.md").read_text(encoding="utf-8") if (pbook / "_meta" / "figures.md").is_file() else ""
        expect("| 代码清单 1.1 |" in idx and "| 图 1.1 |" in idx and "pdf:1" in idx, "figures index: 图表清单不完整")
        imgs = js(run("figures", "show", "--source", str(pbook), "--id", "Figure 1.1")).get("images", [])
        expect(bool(imgs) and Path(imgs[0]).read_bytes()[:8] == b"\x89PNG\r\n\x1a\n", "figures show: 没有生成 PNG")
        rendered = js(run("page", "render", "--source", str(pbook), "--page", "2"))
        expect(rendered.get("pdf_page") == 2 and len(rendered.get("images", [])) == 1, "page render: 结果不对")
        secs = js(run("sections", "--source", str(pbook), "--unit", "ch01")).get("sections", [])
        expect(any(s["title"] == "1.1 Details" for s in secs), f"sections: 没找到小节 1.1,实际 {[s['title'] for s in secs]}")

        # ---- book:EPUB ----
        epub = ebook / "demo-epub.epub"
        png = _png()
        _epub(epub, png)
        expect(js(run("epub", "toc", "--epub", str(epub))).get("spine_count") == 1, "epub toc: spine 数不对")
        espec = tmp / "espec.json"
        espec.write_text(json.dumps({"chapters": [{"slug": "ch01-demo", "title": "第 1 章", "start": 0, "end": 0}]}), encoding="utf-8")
        run("epub", "extract", "--epub", str(epub), "--out", str(ebook / "_text"), "--spec", str(espec))
        run("figures", "index", "--source", str(ebook))
        eimgs = js(run("figures", "show", "--source", str(ebook), "--id", "图1.1")).get("images", [])
        expect(bool(eimgs) and Path(eimgs[0]).read_bytes() == png, "figures show(EPUB): 没取出原图")

        # ---- web:本地 HTML,不联网 ----
        wsrc = tmp / "materials" / "web" / "demo-web"
        (wsrc / "_meta").mkdir(parents=True)
        (wsrc / "_meta" / "source.md").write_text(source_md("演示合集", "web"), encoding="utf-8")
        page = tmp / "saved.html"
        page.write_text(WECHAT, encoding="utf-8")
        rep = js(run("web", "fetch", "--source", "demo-web", "--unit", "u01", "--slug", "demo",
                     "--html", str(page), "--url", "https://mp.example.com/s/abc"))
        snap = (wsrc / "_text" / "u01-demo.md")
        text = snap.read_text(encoding="utf-8") if snap.is_file() else ""
        expect(text.startswith("# 演示文章") and "<!-- published: 2023-11-14 -->" in text, f"web fetch: 标题或发布日期不对 {rep}")
        expect("## 一、背景" in text and "`put`" in text, "web fetch: 小节标题或行内代码丢失")
        expect("```\ndef put(k, v):\n    table[k] = v\n```" in text, f"web fetch: 代码块不对(行号栏没去掉或缩进丢失)\n{text}")
        expect("![结构图](https://img.example.com/a.png)" in text, "web fetch: 懒加载图片没取到")
        expect("导航" not in text and "评论区" not in text, "web fetch: 混入了导航或评论")
        expect("[官方文档](https://docs.example.com/x)" in text, "web fetch: 外链丢失")
        run("web", "fetch", "--source", "demo-web", "--unit", "u01", "--slug", "again", "--html", str(page), ok=1)
        wsecs = js(run("sections", "--source", "demo-web", "--unit", "u01")).get("sections", [])
        expect([s["title"] for s in wsecs] == ["一、背景", "二、代码"], f"sections(web): 小节不对 {[s['title'] for s in wsecs]}")
        expect(js(run("web", "images", "--source", "demo-web", "--unit", "u01")).get("images", [{}])[0].get("section") == "一、背景",
               "web images: 图片所在小节不对")

        # ---- repo:git 仓库与归档快照 ----
        rsrc = tmp / "materials" / "repo" / "demo-repo"
        (rsrc / "_meta").mkdir(parents=True)
        rev = None
        try:
            rev = make_git_repo(tmp / "repo-git")
        except Exception as e:  # noqa: BLE001
            failures.append(f"建测试 git 仓库失败:{e}")
        if rev:
            (rsrc / "_meta" / "source.md").write_text(
                source_md("demo repo", "repo", path=str(tmp / "repo-git"), vcs="git", commit=rev), encoding="utf-8")
            info = js(run("repo", "info", "--repo", str(tmp / "repo-git")))
            expect(info.get("head") == rev and info.get("files") == 1, f"repo info: 结果不对 {info}")
            st = js(run("repo", "status", "--source", "demo-repo"))
            expect(st.get("drift") is False, f"repo status: 不应漂移 {st}")
            shown = run("repo", "show", "--source", "demo-repo", "--path", "src/demo/core.py", "--lines", "5-6")
            expect("5 | def dec(x):" in shown and "6 |     return x - 1" in shown, f"repo show: 输出不对\n{shown}")
            (tmp / "repo-git" / "src" / "demo" / "core.py").write_text("changed\n", encoding="utf-8")
            shown = run("repo", "show", "--source", "demo-repo", "--path", "src/demo/core.py", "--lines", "1")
            expect("def inc(x):" in shown, "repo show: 应读钉住的提交而不是工作树")
            expect(js(run("repo", "status", "--source", "demo-repo")).get("dirty_files") == 1, "repo status: 没发现工作树改动")
            ls = run("repo", "ls", "--source", "demo-repo")
            expect("src/  (1)" in ls and "src/demo/  (1)" in ls, f"repo ls: 输出不对\n{ls}")
            g = run("repo", "grep", "--source", "demo-repo", "--pattern", "return x")
            expect("2 处" in g and "src/demo/core.py:2:" in g, f"repo grep: 结果不对\n{g}")
            guide = rsrc / "guide.md"
            guide.write_text("入口 `src/demo/core.py:1-2`,另见 `localhost:8080`。\n", encoding="utf-8")
            ok = js(run("repo", "check-refs", "--source", "demo-repo", "--file", str(guide)))
            expect(ok.get("checked") == 1 and not ok.get("problems"), f"check-refs: 正确引用被判错 {ok}")
            guide.write_text("`src/demo/core.py:9` `core.py:1` `[other] x/y.py:1`\n", encoding="utf-8")
            bad = js(run("repo", "check-refs", "--source", "demo-repo", "--file", str(guide), ok=1))
            errs = [p.get("error", "") for p in bad.get("problems", [])]
            expect(len(errs) == 2 and "行号超出范围" in errs[0] and "路径不完整" in errs[1] and bad.get("skipped_other_material") == 1,
                   f"check-refs: 错误引用没查出来 {bad}")
            hist = js(run("repo", "history", "--source", "demo-repo", "--path", "src/demo/core.py", "--lines", "1-2"))
            expect(len(hist.get("commits", [])) == 1, f"repo history: 结果不对 {hist}")
            (rsrc / "cards").mkdir()
            ucard = rsrc / "cards" / "u01.md"
            ucard.write_text(UCARD.format(rev=rev[:9]), encoding="utf-8")
            run("cards", "check", str(ucard))
            cref = js(run("repo", "check-refs", "--source", "demo-repo", "--file", str(ucard)))
            expect(cref.get("checked") == 1 and not cref.get("problems"), f"check-refs(卡片 source 行): {cref}")
        else:
            skipped.append("git 部分(未安装 git)")
        arch = tmp / "repo-archive"
        (arch / "lib").mkdir(parents=True)
        (arch / "lib" / "a.java").write_text("class A {\n  int x;\n}\n", encoding="utf-8")
        asrc = tmp / "materials" / "repo" / "demo-archive"
        (asrc / "_meta").mkdir(parents=True)
        (asrc / "_meta" / "source.md").write_text(source_md("archive", "repo", path=str(arch), vcs="archive", commit="demo-1.0"),
                                                  encoding="utf-8")
        expect("2 |   int x;" in run("repo", "show", "--source", "demo-archive", "--path", "lib/a.java"), "repo show(归档): 输出不对")
        aguide = asrc / "guide.md"
        aguide.write_text("`lib/a.java:2` `lib/a.java:7`\n", encoding="utf-8")
        expect(len(js(run("repo", "check-refs", "--source", "demo-archive", "--file", str(aguide), ok=1)).get("problems", [])) == 1,
               "check-refs(归档): 结果不对")
        expect("lib/a.java:2:" in run("repo", "grep", "--source", "demo-archive", "--pattern", "int x"), "repo grep(归档): 没命中")
        run("repo", "show", "--source", "demo-archive", "--path", "../x", ok=1)  # 越界路径必须拒绝

        # ---- 卡片与复习 ----
        (pbook / "cards").mkdir()
        card = pbook / "cards" / "ch01.md"
        card.write_text(CARD, encoding="utf-8")
        run("cards", "check", str(card))
        broken = tmp / "broken.md"
        broken.write_text(CARD.replace("- difficulty: 0\n", ""), encoding="utf-8")
        run("cards", "check", str(broken), ok=1)
        mismatch = pbook / "cards" / "ch02.md"
        mismatch.write_text(CARD, encoding="utf-8")
        run("cards", "check", str(mismatch), ok=1)  # id 前缀与文件名不一致
        mismatch.unlink()
        due = js(run("review", "due", "--count"))
        expect(due.get("due") == (2 if rev else 1), f"review due: 到期数不对 {due}")
        g = js(run("review", "grade", "--file", "demo-pdf/cards/ch01.md", "--id", "ch01-001", "--grade", "2"))
        expect(g.get("interval", 0) >= 1 and g.get("reps") == 1 and g.get("last_review") == dt.date.today().isoformat(),
               f"review grade: 调度结果不对 {g}")
        run("cards", "check", str(card))  # 评分写回后格式仍然合法
        units = js(run("review", "units")).get("units", [])
        expect({u["unit"] for u in units} == ({"ch01", "u01"} if rev else {"ch01"}), f"review units: 结果不对 {units}")
        run("review", "queue")
        expect((pbook / "review" / "queue.md").is_file(), "review queue: 没生成 queue.md")

        # ---- 进度表状态迁移 ----
        table = ("# 学习进度\n\n| 单元 | 标题 | 状态 | 模式 | 测验 | 更新 |\n|---|---|---|---|---|---|\n"
                 "| ch01 | 演示 | 未开始 |  |  | 2000-01-01 |\n")
        (pbook / "_meta" / "progress.md").write_text(table, encoding="utf-8")
        run("progress", "set", "--source", "demo-pdf", "--unit", "ch01", "--status", "预习", "--mode", "explain-first")
        run("progress", "set", "--source", "demo-pdf", "--unit", "ch01", "--status", "已讲")
        run("progress", "set", "--source", "demo-pdf", "--unit", "ch01", "--status", "已测", "--quiz", "80%")
        run("progress", "set", "--source", "demo-pdf", "--unit", "ch01", "--status", "已讲")  # 回退重讲
        run("progress", "set", "--source", "demo-pdf", "--unit", "ch01", "--status", "已测", "--quiz", "90%")
        run("progress", "set", "--source", "demo-pdf", "--unit", "ch01", "--status", "已沉淀")
        run("progress", "set", "--source", "demo-pdf", "--unit", "ch01", "--status", "已复习")
        run("progress", "set", "--source", "demo-pdf", "--unit", "ch01", "--status", "未开始")  # 回退重学
        run("progress", "set", "--source", "demo-pdf", "--unit", "ch01", "--status", "已测", ok=1)  # 前跳多步
        run("progress", "set", "--source", "demo-pdf", "--unit", "ch01", "--status", "已备课", ok=1)  # book 无备课
        run("progress", "set", "--source", "demo-pdf", "--unit", "ch99", "--status", "预习", ok=1)  # 单元不存在
        run("progress", "set", "--source", "demo-pdf", "--unit", "ch01", "--status", "学完了", ok=1)  # 非法状态
        run("progress", "set", "--source", "demo-pdf", "--unit", "ch01", "--status", "跳过")
        run("progress", "set", "--source", "demo-pdf", "--unit", "ch01", "--status", "预习", ok=1)  # 跳过→预习 拒绝
        run("progress", "set", "--source", "demo-pdf", "--unit", "ch01", "--status", "未开始")
        run("progress", "set", "--source", "demo-pdf", "--unit", "ch01", "--status", "已复习", "--force")  # force 修正
        row = next(l for l in (pbook / "_meta" / "progress.md").read_text(encoding="utf-8").split("\n") if l.startswith("| ch01"))
        expect("已复习" in row and dt.date.today().isoformat() in row and "90%" in row, f"progress set: 写回不对 {row}")
        sync = js(run("review", "sync"))  # ch01 卡片间隔不足 21 天,应回退 已沉淀
        expect(any(c.get("to") == "已沉淀" for c in sync.get("changes", [])), f"review sync: 应回退 已沉淀 {sync}")
        (pbook / "_meta" / "progress.md").unlink()
        (wsrc / "_meta" / "progress.md").write_text(
            "# 学习进度\n\n| 单元 | 标题 | 状态 | 模式 | 测验 | 更新 |\n|---|---|---|---|---|---|\n"
            "| u01 | 演示 | 未开始 |  |  | 2000-01-01 |\n", encoding="utf-8")
        run("progress", "set", "--source", "demo-web", "--unit", "u01", "--status", "预习")  # web 未开始→预习
        run("progress", "set", "--source", "demo-web", "--unit", "u01", "--status", "已备课", ok=1)
        (wsrc / "_meta" / "progress.md").unlink()
        if rev:
            (rsrc / "_meta" / "progress.md").write_text(
                "# 学习进度\n\n| 单元 | 标题 | 状态 | 模式 | 测验 | 更新 |\n|---|---|---|---|---|---|\n"
                "| u00 | 地图 | 未开始 |  |  | 2000-01-01 |\n| u01 | 演示 | 未开始 |  |  | 2000-01-01 |\n",
                encoding="utf-8")
            run("progress", "set", "--source", "demo-repo", "--unit", "u00", "--status", "预习")  # u00 免备课
            run("progress", "set", "--source", "demo-repo", "--unit", "u01", "--status", "预习", ok=1)  # repo 需备课
            run("progress", "set", "--source", "demo-repo", "--unit", "u01", "--status", "已备课")
            run("progress", "set", "--source", "demo-repo", "--unit", "u01", "--status", "预习")
            (rsrc / "_meta" / "progress.md").unlink()

        srcs = js(run("sources")).get("materials", [])
        expect({(s["material"], s["type"]) for s in srcs} >= {("demo-pdf", "book"), ("demo-web", "web"), ("demo-archive", "repo")},
               f"sources: 结果不对 {srcs}")

        # ---- 勘误清单 ----
        (pbook / "_meta" / "errata.md").write_text(
            "# 勘误表\n\n| id | 位置 | 类型 | 资料说法 | 权威说法 | 来源 | 状态 | 核对日期 |\n"
            "|---|---|---|---|---|---|---|---|\n"
            "| E01 | 第1章 p.1 | 过时 | 旧说法 | 新说法 | 官方文档 | 待核实 | 2000-01-01 |\n"
            "| E02 | 第1章 p.2 | 错误 | 错说法 | 对说法 | RFC | 已核实 | 2000-01-02 |\n", encoding="utf-8")
        pending = js(run("errata", "list", "--status", "待核实"))
        expect(len(pending) == 1 and pending[0]["id"] == "E01" and pending[0]["material"] == "demo-pdf",
               f"errata list: 待核实过滤不对 {pending}")
        expect(js(run("errata", "list", "--count")).get("count") == 2, "errata list --count: 总数不对")
    finally:
        os.chdir(old_cwd)
        shutil.rmtree(tmp, ignore_errors=True)

    if failures:
        print(f"studykit {__version__} 自检失败 {len(failures)} 项:")
        for f in failures:
            print("  -", f)
        sys.exit(1)
    extra = f";跳过:{'、'.join(skipped)}" if skipped else ""
    print(f"studykit {__version__} 自检通过(PDF/EPUB 提取与渲染、图表清单、网页快照、源码仓库读取与引用核对、"
          f"小节、卡片校验、复习调度、进度状态迁移{extra})")


def register(sub):
    sub.add_parser("selftest", help="在临时目录自检全部功能").set_defaults(fn=cmd_selftest)
