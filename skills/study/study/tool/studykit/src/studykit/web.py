"""Snapshots of web articles (web type): fetch or read a saved HTML file, extract the body, and write Markdown.

  studykit web fetch --source <material> --unit u03 --slug <short-english-name> (--url <URL> | --html <saved.html> [--url <original-url>])
  studykit web images --source <material> --unit u03                list images in the snapshot
  studykit web image --source <material> --unit u03 --n 2           fetch the 2nd image to a system temp directory (for viewing)

Fetching uses requests (generic browser UA, no personal information, honors the system proxy); body and metadata extraction use trafilatura.
Before extraction, BeautifulSoup handles two things trafilatura does not: fills lazy-loaded images (data-src etc.) into src,
and removes code line-number gutters and restores code tables to <pre>.

Snapshots are written to <material>/_text/uNN-<slug>.md; refuses to overwrite when a unit with the same number already exists.
The file starts with `# Title` and metadata comments (url, author, site, published, fetched, capture); the body is standard Markdown: ## sections, ``` code blocks,
![alt](url) images, [text](url) links, tables.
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
UNIT_RE = re.compile(r"^u\d{2,3}$")
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
LAZY_SRC = ("data-src", "data-original", "data-actualsrc", "data-lazy-src", "data-url")
GUTTER = re.compile(r"gutter|line-numbers-rows|linenos|lineno|hljs-ln-numbers|pre-numbering|code-line-number", re.I)
IMAGE_MD = re.compile(r"!\[([^\]]*)\]\(([^)\s]+)\)")


def check_http(url: str) -> str:
    u = urlparse(url)
    if u.scheme not in ("http", "https") or not u.netloc:
        sys.exit(f"Only http/https URLs are accepted, got {url!r}")
    return url


def download(url: str, limit: int, accept: str, referer: str | None = None, timeout: int = 30):
    """Return (content bytes, final URL, Content-Type). Raise an error if content exceeds limit bytes."""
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
                    sys.exit(f"Content exceeds the {limit // 1024 // 1024} MB limit: {url}")
                chunks.append(chunk)
            return b"".join(chunks), r.url, r.headers.get("Content-Type", "")
    except requests.RequestException as e:
        sys.exit(f"Fetch failed: {url}: {e}")


def preclean(raw: bytes | str, html_dir: Path | None) -> tuple[str, BeautifulSoup]:
    """Fill lazy-loaded images, remove code line-number gutters, restore code tables to <pre>; point relative images in saved web pages to local files."""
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
    # Saved web pages on Windows use \r\n line endings, and trafilatura drops section headings with them; normalize to \n
    return str(soup).replace("\r\n", "\n").replace("\r", "\n"), soup


def fallback_meta(soup: BeautifulSoup, raw: str) -> dict:
    """Fallback for fields trafilatura did not recognize: common meta tags, WeChat page variables, JSON-LD."""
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
    """Counts of section headings, images, and code blocks in the original page (whole page, including navigation etc.), to compare with the snapshot; large differences suggest the body may be missing a section."""
    body = soup.body or soup
    # count only images in the body that actually have a src (navigation icons, avatars, lazy-load placeholders don't count)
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
        "title": re.sub(r"\s+", " ", title).strip() or "(untitled)",
        "author": re.sub(r"\s+", " ", (doc.author if doc and doc.author else "") or fb["author"]).strip(),
        "published": norm_date((doc.date if doc and doc.date else "") or fb["published"]),
        "site": (doc.sitename if doc and doc.sitename else "") or fb["site"] or (urlparse(url).netloc if url else ""),
    }
    # # is reserved for the snapshot title: an h1 at the start of the body is the article title (possibly with a site suffix), so drop it; demote other h1s to ##
    out, in_code = [], False
    for line in md.split("\n"):
        if line.startswith(("```", "~~~")):
            in_code = not in_code
        elif line.startswith("# ") and not in_code:  # don't touch # comments inside code blocks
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
        sys.exit(f"web unit id should look like u03 (up to three digits), got {args.unit!r}")
    if not SLUG_RE.match(args.slug):
        sys.exit(f"slug may contain only lowercase letters, digits and hyphens, got {args.slug!r}")
    if not args.url and not args.html:
        sys.exit("Need --url or --html")
    src = source_dir(args.source, args.root)
    out_dir = src / "_text"
    existing = sorted(out_dir.glob(f"{args.unit}-*.md")) if out_dir.is_dir() else []
    if existing:
        sys.exit(f"{args.unit} already exists ({existing[0].name}); not overwriting; use the next number for a new article")
    saved_from = ""
    if args.html:
        hp = Path(args.html).resolve()
        if not hp.is_file():
            sys.exit(f"File not found: {hp}")
        raw, url, capture, html_dir = hp.read_bytes(), (check_http(args.url) if args.url else ""), "saved-html", hp.parent
        saved_from = str(hp.parent.resolve())
    else:
        raw, url, ctype = download(args.url, MAX_HTML, "text/html,application/xhtml+xml;q=0.9,*/*;q=0.5", timeout=args.timeout)
        if ctype and not re.search(r"html|xml", ctype, re.I):
            hint = "; for PDFs, import as the book type" if "pdf" in ctype.lower() else ""
            sys.exit(f"Not a web page (Content-Type: {ctype}){hint}")
        capture, html_dir = "fetch", None
    snap = snapshot(raw, url, html_dir)
    meta, md = snap["meta"], snap["markdown"]
    head = [f"# {meta['title']}", ""]
    head += [f"<!-- {k}: {v.replace('-->', '')} -->" for k, v in (
        ("url", url), ("author", meta["author"]), ("site", meta["site"]), ("published", meta["published"]),
        ("fetched", dt.date.today().isoformat()), ("capture", capture), ("saved-from", saved_from)) if v]
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{args.unit}-{args.slug}.md"
    path.write_text("\n".join(head) + "\n\n" + md + "\n", encoding="utf-8", newline="\n")
    st = stats(md)
    warnings_ = []
    if st["chars"] < 500:
        warnings_.append("Body is under 500 characters: might be a JS-rendered page, a login wall, or body extraction failure. Ask the user to save the page in a browser (.html) and re-import with --html")
    if st["headings"] == 0 and st["chars"] > 6000:
        warnings_.append("Body is long but has no section headings; sections cannot split it into sections, so divide by paragraph topic when teaching")
    if not meta["published"]:
        warnings_.append("Could not identify a publication date; confirm manually when judging time sensitivity")
    page = snap["page"]
    if page["code_blocks"] > st["code_blocks"] + 1 or page["headings"] > st["headings"] + 6:
        warnings_.append(f"Original page has {page['headings']} section headings and {page['code_blocks']} code blocks, snapshot has only "
                         f"{st['headings']} and {st['code_blocks']}: content may be missing (or they may be navigation/sidebar headings); spot-check the middle against the original page")
    emit({"file": f"{src.name}/_text/{path.name}", **meta, "url": url, "capture": capture, "extractor": "trafilatura",
          **st, "page": page, "warnings": warnings_})


def snapshot_file(args) -> tuple[Path, Path]:
    src = source_dir(args.source, args.root)
    files = sorted((src / "_text").glob(f"{args.unit}-*.md"))
    if len(files) != 1:
        sys.exit(f"No unique {args.unit}-*.md found under {src.name}/_text")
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
        sys.exit(f"{args.unit} has only {len(imgs)} images")
    item = imgs[args.n - 1]
    stem = f"{src.name}-{args.unit}-img{args.n}"
    out_dir = tool_dir("render")
    if item["src"].startswith("file:"):
        cap = re.search(r"<!-- capture: (.+?) -->", text)
        saved = re.search(r"<!-- saved-from: (.+?) -->", text)
        if not cap or cap.group(1).strip() != "saved-html" or not saved:
            sys.exit("local file image is only allowed for saved-html snapshots that record their original HTML directory")
        base = Path(saved.group(1).strip()).resolve()
        p = Path(url2pathname(urlparse(item["src"]).path)).resolve()
        if not p.is_relative_to(base):
            sys.exit(f"local image path escapes the saved HTML directory: {p}")
        if not p.is_file():
            sys.exit(f"Local image not found: {p}")
        out = out_dir / (stem + p.suffix.lower())
        shutil.copyfile(p, out)
    else:
        page = re.search(r"<!-- url: (\S+) -->", text)
        data, _final, ctype = download(item["src"], MAX_IMAGE, "image/*", referer=page.group(1) if page else None)
        mime = ctype.split(";")[0].strip().lower()
        if not mime.startswith("image/"):
            sys.exit(f"Not an image (Content-Type: {ctype})")
        out = out_dir / (stem + (mimetypes.guess_extension(mime) or ".img"))
        out.write_bytes(data)
    emit({**item, "image": str(out.resolve())})


def register(sub):
    p = sub.add_parser("web", help="Web articles: fetch body snapshots, list and fetch images")
    s = p.add_subparsers(dest="web_cmd", required=True)
    q = s.add_parser("fetch", help="Fetch a web page (or read a saved HTML file) and write a snapshot")
    q.add_argument("--source", required=True)
    q.add_argument("--unit", required=True)
    q.add_argument("--slug", required=True)
    q.add_argument("--url")
    q.add_argument("--html", help="web page file saved from a browser (for JS-rendered pages or login walls)")
    q.add_argument("--timeout", type=int, default=30)
    q.add_argument("--root")
    q.set_defaults(fn=cmd_fetch)
    for name, fn, hlp in (("images", cmd_images, "List images in the snapshot"), ("image", cmd_image, "Fetch an image to a system temp directory")):
        q = s.add_parser(name, help=hlp)
        q.add_argument("--source", required=True)
        q.add_argument("--unit", required=True)
        if name == "image":
            q.add_argument("--n", type=int, required=True)
        q.add_argument("--root")
        q.set_defaults(fn=fn)
