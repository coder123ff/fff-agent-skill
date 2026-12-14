"""网页文章(web 类型)快照:抓取或读取另存的 HTML,抽出正文,写成 Markdown。

  studykit web fetch --source <合集> --unit u03 --slug <英文短名> (--url <URL> | --html <另存的.html> [--url <原地址>])
  studykit web images --source <合集> --unit u03                列出快照里的图片
  studykit web image --source <合集> --unit u03 --n 2           把第 2 张图取到系统临时目录(看图用)

抓取用 requests(通用浏览器 UA,不带任何个人信息,遵循系统代理),正文和元数据抽取用 trafilatura,
抽取前用 BeautifulSoup 做两件 trafilatura 不管的事:懒加载图片(data-src 等)补成 src,
代码块旁的行号栏去掉、代码表格还原成 <pre>。

快照写到 <合集>/_text/uNN-<slug>.md,已有同编号的单元时拒绝覆盖。文件开头是 `# 标题` 和元数据注释
(url、author、site、published、fetched、capture),正文是标准 Markdown:## 起的小节、``` 代码块、
![alt](url) 图片、[文本](url) 链接、表格。
"""
from __future__ import annotations

import datetime as dt
import mimetypes
import re
import shutil
import sys
import warnings
from pathlib import Path
from urllib.parse import unquote, urlparse
from urllib.request import url2pathname

import requests
import trafilatura
from bs4 import BeautifulSoup

from .common import emit, source_dir, tool_dir

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
MAX_HTML = 8 * 1024 * 1024
MAX_IMAGE = 15 * 1024 * 1024
UNIT_RE = re.compile(r"^u\d{2}$")
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
LAZY_SRC = ("data-src", "data-original", "data-actualsrc", "data-lazy-src", "data-url")
GUTTER = re.compile(r"gutter|line-numbers-rows|linenos|lineno|hljs-ln-numbers|pre-numbering|code-line-number", re.I)
IMAGE_MD = re.compile(r"!\[([^\]]*)\]\(([^)\s]+)\)")


def check_http(url: str) -> str:
    u = urlparse(url)
    if u.scheme not in ("http", "https") or not u.netloc:
        sys.exit(f"只接受 http/https 地址,实际 {url!r}")
    return url


def download(url: str, limit: int, accept: str, referer: str | None = None, timeout: int = 30):
    """返回 (内容字节, 最终 URL, Content-Type)。超过 limit 字节时报错。"""
    check_http(url)
    headers = {"User-Agent": UA, "Accept": accept, "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8"}
    if referer:
        headers["Referer"] = referer
    try:
        with requests.get(url, headers=headers, timeout=timeout, stream=True) as r:
            r.raise_for_status()
            check_http(r.url)
            chunks, size = [], 0
            for chunk in r.iter_content(64 * 1024):
                size += len(chunk)
                if size > limit:
                    sys.exit(f"内容超过 {limit // 1024 // 1024} MB 上限:{url}")
                chunks.append(chunk)
            return b"".join(chunks), r.url, r.headers.get("Content-Type", "")
    except requests.RequestException as e:
        sys.exit(f"抓取失败:{url}:{e}")


def preclean(raw: bytes | str, html_dir: Path | None) -> tuple[str, BeautifulSoup]:
    """补懒加载图片、去代码行号栏、把代码表格还原成 <pre>;另存网页里的相对图片指向本地文件。"""
    soup = BeautifulSoup(raw, "lxml")
    for img in soup.find_all("img"):
        src = img.get("src") or ""
        lazy = next((img.get(k) for k in LAZY_SRC if img.get(k)), None)
        if lazy and (not src or src.startswith("data:")):
            img["src"] = lazy
        src = img.get("src") or ""
        if html_dir is not None and src and not re.match(r"^[a-z][a-z0-9+.-]*:", src, re.I) and not src.startswith("//"):
            local = (html_dir / unquote(src.split("?")[0])).resolve()
            if local.is_file():
                img["src"] = local.as_uri()
    for el in soup.find_all(class_=GUTTER):
        el.decompose()
    for table in soup.find_all("table"):
        pres = table.find_all("pre")
        if pres:
            box = soup.new_tag("div")
            for pre in pres:
                box.append(pre.extract())
            table.replace_with(box)
    # Windows 上另存的网页是 \r\n 换行,trafilatura 遇到它会丢掉小节标题;统一成 \n
    return str(soup).replace("\r\n", "\n").replace("\r", "\n"), soup


def fallback_meta(soup: BeautifulSoup, raw: str) -> dict:
    """trafilatura 没识别出的字段的后备:常见 meta 标签、微信公众号的页面变量、JSON-LD。"""
    def meta(*names):
        for n in names:
            tag = soup.find("meta", attrs={"property": n}) or soup.find("meta", attrs={"name": n})
            if tag and tag.get("content"):
                return tag["content"].strip()
        return ""

    published = meta("article:published_time", "og:article:published_time", "publishdate", "date")
    if not published:
        m = re.search(r'"datePublished"\s*:\s*"([^"]+)"', raw) or re.search(r'\bct\s*=\s*"(\d{10})"', raw)
        published = m.group(1) if m else ""
    wx_name = soup.find(id="js_name")
    return {"title": meta("og:title", "twitter:title"),
            "author": meta("author", "article:author", "og:article:author") or (wx_name.get_text(strip=True) if wx_name else ""),
            "published": published, "site": meta("og:site_name")}


def norm_date(s: str) -> str:
    s = (s or "").strip()
    if re.fullmatch(r"\d{10}", s):
        return dt.datetime.fromtimestamp(int(s), dt.timezone.utc).date().isoformat()
    m = re.search(r"(\d{4})[-/年.](\d{1,2})[-/月.](\d{1,2})", s)
    return f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}" if m else ""


def page_counts(soup: BeautifulSoup) -> dict:
    """原页(整页,含导航等)里的小节标题、图片、代码块数量,和快照对照,数量差太多说明正文可能缺了一段。"""
    body = soup.body or soup
    # 图片只数正文里实际有 src 的(导航图标、头像、懒加载占位图不算)
    images = sum(1 for img in body.find_all("img") if (img.get("src") or "").strip())
    return {"headings": len(body.find_all(["h2", "h3", "h4", "h5", "h6"])), "images": images,
            "code_blocks": len(body.find_all("pre"))}


def snapshot(raw: bytes | str, url: str, html_dir: Path | None = None) -> dict:
    html, soup = preclean(raw, html_dir)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        md = trafilatura.extract(html, url=url or None, output_format="markdown", include_images=True,
                                 include_links=True, include_formatting=True, include_tables=True,
                                 include_comments=False, favor_recall=True, deduplicate=True) or ""
        doc = trafilatura.extract_metadata(html, default_url=url or None)
    fb = fallback_meta(soup, html)
    title = (doc.title if doc and doc.title else "") or fb["title"] or (soup.title.get_text(strip=True) if soup.title else "")
    meta = {
        "title": re.sub(r"\s+", " ", title).strip() or "(无标题)",
        "author": re.sub(r"\s+", " ", (doc.author if doc and doc.author else "") or fb["author"]).strip(),
        "published": norm_date((doc.date if doc and doc.date else "") or fb["published"]),
        "site": (doc.sitename if doc and doc.sitename else "") or fb["site"] or (urlparse(url).netloc if url else ""),
    }
    # # 留给快照标题:正文开头的 h1 就是文章标题(可能带站点后缀),去掉;其余 h1 降为 ##
    out, in_code = [], False
    for line in md.split("\n"):
        if line.startswith(("```", "~~~")):
            in_code = not in_code
        elif line.startswith("# ") and not in_code:  # 代码块里的 # 注释不动
            if not any(x.strip() for x in out) and meta["title"].split(" - ")[0] in line:
                continue
            line = "#" + line
        out.append(line)
    md = re.sub(r"\n{3,}", "\n\n", "\n".join(out).strip())
    return {"meta": meta, "markdown": md, "page": page_counts(soup)}


def stats(md: str) -> dict:
    in_code, chars, code = False, 0, 0
    for line in md.split("\n"):
        if line.startswith("```"):
            in_code = not in_code
            code += 1
            continue
        if not in_code:
            chars += len(IMAGE_MD.sub("", line).strip())
    return {"chars": chars, "headings": len(re.findall(r"^#{2,6} ", md, re.M)),
            "images": len(IMAGE_MD.findall(md)), "code_blocks": code // 2,
            "links": len(re.findall(r"(?<!!)\[[^\]]*\]\(https?://", md))}


def cmd_fetch(args):
    if not UNIT_RE.match(args.unit):
        sys.exit(f"web 单元编号应形如 u03,实际 {args.unit!r}")
    if not SLUG_RE.match(args.slug):
        sys.exit(f"slug 只用小写字母、数字和短横线,实际 {args.slug!r}")
    if not args.url and not args.html:
        sys.exit("需要 --url 或 --html")
    src = source_dir(args.source, args.root)
    out_dir = src / "_text"
    existing = sorted(out_dir.glob(f"{args.unit}-*.md")) if out_dir.is_dir() else []
    if existing:
        sys.exit(f"{args.unit} 已存在({existing[0].name}),不覆盖;新文章用下一个编号")
    if args.html:
        hp = Path(args.html).resolve()
        if not hp.is_file():
            sys.exit(f"文件不存在:{hp}")
        raw, url, capture, html_dir = hp.read_bytes(), (check_http(args.url) if args.url else ""), "saved-html", hp.parent
    else:
        raw, url, ctype = download(args.url, MAX_HTML, "text/html,application/xhtml+xml;q=0.9,*/*;q=0.5", timeout=args.timeout)
        if ctype and not re.search(r"html|xml", ctype, re.I):
            hint = ";PDF 请按 book 类型导入" if "pdf" in ctype.lower() else ""
            sys.exit(f"不是网页(Content-Type: {ctype}){hint}")
        capture, html_dir = "fetch", None
    snap = snapshot(raw, url, html_dir)
    meta, md = snap["meta"], snap["markdown"]
    head = [f"# {meta['title']}", ""]
    head += [f"<!-- {k}: {v.replace('-->', '')} -->" for k, v in (
        ("url", url), ("author", meta["author"]), ("site", meta["site"]), ("published", meta["published"]),
        ("fetched", dt.date.today().isoformat()), ("capture", capture)) if v]
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{args.unit}-{args.slug}.md"
    path.write_text("\n".join(head) + "\n\n" + md + "\n", encoding="utf-8", newline="\n")
    st = stats(md)
    warnings_ = []
    if st["chars"] < 500:
        warnings_.append("正文不足 500 字:可能是 JS 渲染页、登录墙或正文抽取失败。请用户在浏览器里另存网页(.html)后用 --html 重新导入")
    if st["headings"] == 0 and st["chars"] > 6000:
        warnings_.append("正文较长但没有小节标题,sections 切不出小节,讲解时按段落主题自行划分")
    if not meta["published"]:
        warnings_.append("没识别出发布日期,判断时效时请人工确认")
    page = snap["page"]
    if page["code_blocks"] > st["code_blocks"] + 1 or page["headings"] > st["headings"] + 6:
        warnings_.append(f"原页有 {page['headings']} 个小节标题、{page['code_blocks']} 个代码块,快照只有 {st['headings']} 和 "
                         f"{st['code_blocks']}:可能丢了内容(也可能是导航、侧栏里的标题),请对照原页抽查中段")
    emit({"file": f"{src.name}/_text/{path.name}", **meta, "url": url, "capture": capture, "extractor": "trafilatura",
          **st, "page": page, "warnings": warnings_})


def snapshot_file(args) -> tuple[Path, Path]:
    src = source_dir(args.source, args.root)
    files = sorted((src / "_text").glob(f"{args.unit}-*.md"))
    if len(files) != 1:
        sys.exit(f"{src.name}/_text 下找不到唯一的 {args.unit}-*.md")
    return src, files[0]


def list_images(text: str):
    out, heading, in_code = [], "", False
    for line in text.split("\n"):
        if line.startswith(("```", "~~~")):
            in_code = not in_code
            continue
        if in_code:
            continue
        m = re.match(r"^#{2,6} (.+)$", line)
        if m:
            heading = m.group(1).strip()
        for img in IMAGE_MD.finditer(line):
            out.append({"n": len(out) + 1, "src": img.group(2), "alt": img.group(1), "section": heading})
    return out


def cmd_images(args):
    src, f = snapshot_file(args)
    emit({"material": src.name, "unit": args.unit, "images": list_images(f.read_text(encoding="utf-8"))})


def cmd_image(args):
    src, f = snapshot_file(args)
    text = f.read_text(encoding="utf-8")
    imgs = list_images(text)
    if not 1 <= args.n <= len(imgs):
        sys.exit(f"{args.unit} 只有 {len(imgs)} 张图")
    item = imgs[args.n - 1]
    stem = f"{src.name}-{args.unit}-img{args.n}"
    out_dir = tool_dir("render")
    if item["src"].startswith("file:"):
        p = Path(url2pathname(urlparse(item["src"]).path))
        if not p.is_file():
            sys.exit(f"本地图片不存在:{p}")
        out = out_dir / (stem + p.suffix.lower())
        shutil.copyfile(p, out)
    else:
        page = re.search(r"<!-- url: (\S+) -->", text)
        data, _final, ctype = download(item["src"], MAX_IMAGE, "image/*", referer=page.group(1) if page else None)
        mime = ctype.split(";")[0].strip().lower()
        if not mime.startswith("image/"):
            sys.exit(f"不是图片(Content-Type: {ctype})")
        out = out_dir / (stem + (mimetypes.guess_extension(mime) or ".img"))
        out.write_bytes(data)
    emit({**item, "image": str(out.resolve())})


def register(sub):
    p = sub.add_parser("web", help="网页文章:抓取正文快照、列出和取图")
    s = p.add_subparsers(dest="web_cmd", required=True)
    q = s.add_parser("fetch", help="抓取网页(或读另存的 HTML)写成快照")
    q.add_argument("--source", required=True)
    q.add_argument("--unit", required=True)
    q.add_argument("--slug", required=True)
    q.add_argument("--url")
    q.add_argument("--html", help="浏览器另存的网页文件(JS 渲染页或登录墙时用)")
    q.add_argument("--timeout", type=int, default=30)
    q.add_argument("--root")
    q.set_defaults(fn=cmd_fetch)
    for name, fn, hlp in (("images", cmd_images, "列出快照里的图片"), ("image", cmd_image, "把某张图取到系统临时目录")):
        q = s.add_parser(name, help=hlp)
        q.add_argument("--source", required=True)
        q.add_argument("--unit", required=True)
        if name == "image":
            q.add_argument("--n", type=int, required=True)
        q.add_argument("--root")
        q.set_defaults(fn=fn)
