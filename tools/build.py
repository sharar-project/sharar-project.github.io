"""Build the site from src/ into two outputs:

  dist/  for the claude.ai artifact: dist/index.html has no <!doctype> (the artifact host wraps the main page),
         the other pages carry their own.
  site/  for GitHub Pages: every page is a complete HTML document.

Pages: the umbrella home, the Sharar project (overview and models), the blog index, and posts. The paper post reads
data/results.json (the paper's main results); the quantized-LLM repair post reads data/wsp-repair.json.

    python3 tools/build.py
"""
import base64
import html
import json
import re
import subprocess
from pathlib import Path

SITE = "Sharar"  # the umbrella site's name; one place to change it
BASE = "https://sharar-project.github.io/"  # the live site: canonical links, share cards and the sitemap point here
ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
PARTS = {p.name: p.read_text() for p in (SRC / "partials").iterdir()}
HEAD = ('<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n'
        '<style>:root{padding-top:env(safe-area-inset-top,0px);padding-bottom:env(safe-area-inset-bottom,0px)}'
        'body{margin:0}img{max-width:100%}[hidden]{display:none!important}</style>\n')
PAGES = [  # (source, output, path back to the site root, current nav item, unused)
    ("index.html", "index.html", "", "", ""),
    ("sharar.html", "projects/sharar/index.html", "../../", "overview", ""),
    ("blog.html", "blog/index.html", "../", "blog", ""),
    ("posts/sharar-paper.html", "blog/hibana/index.html", "../../", "blog", ""),
    ("posts/repairing-quantized-llm.html", "blog/repairing-quantized-llm/index.html", "../../", "blog", ""),
    ("posts/hidraft.html", "blog/hidraft/index.html", "../../", "blog", ""),
]
LOGO = ('<svg class="logo" width="24" height="24" viewBox="0 0 100 100" aria-hidden="true"><defs>'
        '<linearGradient id="{id}" x1="0" y1="1" x2="1" y2="0"><stop offset="0" stop-color="#a31f34" stop-opacity="0.1"/>'
        '<stop offset="0.7" stop-color="#a31f34" stop-opacity="0.9"/></linearGradient></defs>'
        '<path d="M56 24 L6 94 L78 46 Z" fill="url(#{id})"/>'
        '<path d="M70.5 10.4 L73.9 28.4 L91.7 32.4 L75.7 41.2 L77.4 59.4 L64.1 46.8 L47.3 54.1 L55.1 37.5 L43.0 23.8 '
        'L61.2 26.1 Z" fill="#a31f34" stroke="#a31f34" stroke-width="7" stroke-linejoin="round"/></svg>')
# favicon: the board's 16 px form, a plain star (the trail does not survive at that size)
FAVICON = ('<link rel="icon" type="image/svg+xml" href="data:image/svg+xml,'
           "%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'%3E%3Cpath d='M50 10 L60 36.2 L88 37.6 L66.2 55.3 "
           "L73.5 82.4 L50 67 L26.5 82.4 L33.8 55.3 L12 37.6 L40 36.2 Z' fill='%23a31f34' stroke='%23a31f34' "
           "stroke-width='10' stroke-linejoin='round'/%3E%3C/svg%3E\">")
SIDE_CUR = {"index.html": "home", "sharar.html": "overview", "blog.html": "blog",
            "posts/sharar-paper.html": "paper", "posts/repairing-quantized-llm.html": "repair",
            "posts/hidraft.html": "hidraft"}
FAVICON_FILES = ('<link rel="icon" type="image/png" sizes="32x32" href="{root}favicon-32.png?v=2">\n'
                 '<link rel="icon" href="{root}favicon.ico?v=2" sizes="any">\n'
                 '<link rel="icon" type="image/svg+xml" href="{root}favicon.svg?v=2">\n'
                 '<link rel="apple-touch-icon" sizes="180x180" href="{root}apple-touch-icon.png?v=2">')  # bump v to refresh caches
MIME = {".jpg": "jpeg", ".jpeg": "jpeg", ".png": "png"}  # {{IMG:...}} data URIs
MONTHS = "January February March April May June July August September October November December".split()
FEED = "blog/feed.xml"  # Atom feed of the posts, for feed readers and search engines
CHANGED = {}  # source -> date of its last commit (last_change)
MOVED = {"blog/sharar-paper/index.html": "blog/hibana/", "blog/draftselect/index.html": "blog/hidraft/"}  # old address -> new one; GitHub Pages serves a redirect page
RESULTS = json.loads((ROOT / "data/results.json").read_text())


def slug(t):
    t = re.sub(r"<[^>]+>|\\\(|\\\)|\\[a-zA-Z]+", "", t)
    return re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")


def post_toc(page):
    """A post's "On this page" list: each <section id> with its <h2>, and the <h3>s inside it, which get ids here."""
    items, out, last = [], [], 0
    for m in re.finditer(r'<section id="([\w-]+)">', page):
        sid, end = m.group(1), page.find("</section>", m.end())
        body = page[m.end():end]
        h2 = re.search(r"<h2[^>]*>(.*?)</h2>", body, re.S)
        if not h2:
            continue
        items.append(f'    <a class="toc-link" href="#{sid}">{h2.group(1).strip()}</a>')
        def add_id(h):
            t = h.group(2).strip()
            hid = f"{sid}-{slug(t)}"
            items.append(f'    <a class="toc-link toc-sub" href="#{hid}">{t}</a>')
            return f'<h3{h.group(1)} id="{hid}">{h.group(2)}</h3>'
        body = re.sub(r"<h3((?:(?! id=)[^>])*)>(.*?)</h3>", add_id, body, flags=re.S)
        out.append(page[last:m.end()] + body); last = end
    out.append(page[last:])
    return "".join(out), "\n".join(items)


def site_links(current):
    """The top bar's site menu, the same on every page; the page's own sections live in the side menu."""
    links = PARTS["site-links.html"]
    for item in ("home", "overview", "blog"):
        links = links.replace(f" {{{{NAV_{item}}}}}", ' aria-current="page"' if item == (current or "home") else "")
    return links


def url_of(out):
    """The live URL of an output file, in the form search engines should list (a folder, not its index.html)."""
    return BASE + (out[:-len("index.html")] if out.endswith("index.html") else out)


def text_of(m):
    return html.unescape(re.sub(r"<sup>.*?</sup>|<[^>]+>", "", m.group(1))).strip() if m else ""


def last_change(src):
    """When a page last changed, from git: the newest commit that touched its source, the images it shows or the data
    it reads (not the shared menus and footer). None outside a full git checkout (a shallow clone dates every file to
    its one commit)."""
    if src not in CHANGED:
        text = (SRC / src).read_text()
        paths = [SRC / src] + [SRC / "assets" / n for n in re.findall(r"\{\{IMG:([\w.-]+)\}\}", text)]
        paths += [ROOT / "data" / n for n in re.findall(r"/\*__DATA:([\w.-]+)__\*/", text)]
        paths += [ROOT / "data/results.json"] if "/*__RESULTS__*/" in text else []
        git = lambda *a: subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
        try:
            CHANGED[src] = git("log", "-1", "--format=%cI", "--", *map(str, paths)) or None \
                if git("rev-parse", "--is-shallow-repository") == "false" else None
        except (OSError, subprocess.CalledProcessError):
            CHANGED[src] = None
    return CHANGED[src]


def post_info(page, out, src):
    """A post's header as data: title, description, authors, publication date (the date line, or its data-published
    attribute when the line shows only a month) and last change."""
    d = re.search(r'class="postdate"(?: data-published="([\d-]+)")?>[^<]*?(' + "|".join(MONTHS) + r')(?: (\d+),)? (\d{4})', page)
    date = d and (d.group(1) or f"{d.group(4)}-{MONTHS.index(d.group(2)) + 1:02d}" + (f"-{int(d.group(3)):02d}" if d.group(3) else ""))
    return {"title": text_of(re.search(r"<h1[^>]*>(.*?)</h1>", page, re.S)) or text_of(re.search(r"<title>(.*?)</title>", page, re.S)),
            "desc": html.unescape(re.search(r'<meta name="description" content="([^"]*)"', page).group(1)),
            "authors": [n.strip() for n in text_of(re.search(r'<p class="authors">(.*?)</p>', page, re.S)).split(",") if n.strip()],
            "published": date, "modified": last_change(src), "url": url_of(out)}


def is_post(out):
    return out.startswith("blog/") and out != "blog/index.html"


def search_meta(page, out, image, src):
    """Tags for search engines and link previews: canonical URL, Open Graph / Twitter cards, the blog's feed, and for
    posts the article data (schema.org JSON-LD and Google Scholar's citation_* tags) read from the post's own header."""
    title = text_of(re.search(r"<title>(.*?)</title>", page, re.S))
    desc = html.unescape(re.search(r'<meta name="description" content="([^"]*)"', page).group(1))
    a = lambda t: html.escape(t, quote=True)
    tags = [f'<link rel="canonical" href="{url_of(out)}">',
            f'<link rel="alternate" type="application/atom+xml" title="{SITE} blog" href="{BASE}{FEED}">',
            f'<meta property="og:site_name" content="{SITE}">',
            f'<meta property="og:type" content="{"article" if is_post(out) else "website"}">',
            f'<meta property="og:url" content="{url_of(out)}">',
            f'<meta property="og:title" content="{a(title)}">',
            f'<meta property="og:description" content="{a(desc)}">',
            f'<meta name="twitter:card" content="{"summary_large_image" if image else "summary"}">']
    if image:
        tags.append(f'<meta property="og:image" content="{BASE}assets/{image}">')
    if is_post(out):
        info = post_info(page, out, src)
        h1, authors, date = info["title"], info["authors"], info["published"]
        data = {"@context": "https://schema.org", "@type": "BlogPosting", "headline": h1, "description": desc,
                "url": url_of(out), "author": [{"@type": "Person", "name": n} for n in authors],
                "publisher": {"@type": "Organization", "name": SITE, "url": BASE}}
        if date:
            data["datePublished"] = date
        if info["modified"]:
            data["dateModified"] = info["modified"]
        if image:
            data["image"] = f"{BASE}assets/{image}"
        tags.append('<script type="application/ld+json">' + json.dumps(data).replace("</", "<\\/") + "</script>")
        tags.append(f'<meta name="citation_title" content="{a(h1)}">')
        tags += [f'<meta name="citation_author" content="{a(n)}">' for n in authors]
        if date:
            tags.append(f'<meta name="citation_publication_date" content="{date.replace("-", "/")}">')
    return "\n".join(tags)


def render(src, root, current, sub, text=None, out=None, img_files=False):
    """One page, ready to serve. `text` replaces the source file's contents (tools/edit.py renders unsaved markup).
    With `out` (the page's output path) the head gets the search and share tags; with `img_files` the images are links
    to assets/ (GitHub Pages) instead of data URIs (the artifact preview loads nothing from other hosts)."""
    page = (SRC / src).read_text() if text is None else text
    nav = PARTS["nav.html"]
    side = PARTS["sidebar.html"]
    if src.startswith("posts/"):  # a post's side menu lists its own chapters; the site menu's drawer script is reused
        page, toc = post_toc(page)
        side = PARTS["post-toc.html"].replace("<!--__TOC__-->", toc) + side[side.index("</aside>") + len("</aside>"):]
    for item in ("home", "overview", "paper", "blog", "repair", "hidraft"):
        side = side.replace(f" {{{{SIDE_{item}}}}}", ' aria-current="page"' if item == SIDE_CUR.get(src) else "")
    page = (page.replace("/*__SITE_CSS__*/", PARTS["site.css"])
                .replace("/*__SIDE_CSS__*/", PARTS["side.css"])
                .replace("<!--__NAV__-->", nav)
                .replace("<!--__SITE_LINKS__-->", site_links(current))
                .replace("<!--__SIDEBAR__-->", side)
                .replace("<!--__FOOTER__-->", PARTS["footer.html"])
                .replace("<!--__POST_CARD__-->", PARTS["post-card.html"])
                .replace("/*__RESULTS__*/", (ROOT / "data/results.json").read_text().replace("</", "<\\/")))
    # any other data file: /*__DATA:name.json__*/ inlines data/name.json
    page = re.sub(r"/\*__DATA:([\w.-]+)__\*/", lambda m: (ROOT / "data" / m.group(1)).read_text().strip().replace("</", "<\\/"), page)
    # the logo (canvas board "14 · Shooting star"); each use gets its own gradient id
    page = re.sub(r"\{\{LOGO:(\w+)\}\}", lambda m: LOGO.format(id="lg-" + m.group(1)), page)
    if out:  # the share image: the page's <meta name="share-image" content="file"> if it has one, else its first image
        named = re.search(r'<meta name="share-image" content="([\w.-]+)">\n?', page)
        first = named or re.search(r"\{\{IMG:([\w.-]+)\}\}", page)
        page = page.replace(named.group(0), "") if named else page
        page = page.replace("</title>", "</title>\n" + search_meta(page, out, first and first.group(1), src), 1)
    page = page.replace("<title>", "<!--FAVICON-->\n<title>", 1)
    page = re.sub(r"\{\{IMG:([\w.-]+)\}\}", lambda m: f"{root}assets/{m.group(1)}" if img_files else
                  f"data:image/{MIME[Path(m.group(1)).suffix]};base64,"
                  + base64.b64encode((SRC / "assets" / m.group(1)).read_bytes()).decode(), page)
    return page.replace("{{ROOT}}", root).replace("{{SITE}}", SITE)


def full_page(page):
    """A rendered page as a complete document. Its own head part (icons, <title>, meta, fonts, its first <style>) goes
    in <head>: Safari only finds the tab icon there."""
    cut = page.index("</style>") + len("</style>")
    return HEAD + page[:cut] + "\n</head>\n<body>\n" + page[cut:] + "\n</body>\n</html>\n"


def feed(posts):
    """The blog's Atom feed, newest post first."""
    x = lambda t: html.escape(t, quote=False)
    stamp = lambda d: d if "T" in d else d + "-01" * (2 - d.count("-")) + "T00:00:00Z"  # Atom wants a full date-time
    posts = sorted(posts, key=lambda p: stamp(p["published"] or "1970"), reverse=True)
    entries = []
    for p in posts:
        published = stamp(p["published"]) if p["published"] else None
        updated = p["modified"] or published or "1970-01-01T00:00:00Z"
        entries.append("  <entry>\n"
            f'    <title>{x(p["title"])}</title>\n    <link href="{p["url"]}"/>\n    <id>{p["url"]}</id>\n'
            + (f"    <published>{published}</published>\n" if published else "")
            + f"    <updated>{updated}</updated>\n"
            + "".join(f"    <author><name>{x(n)}</name></author>\n" for n in p["authors"])
            + f'    <summary>{x(p["desc"])}</summary>\n  </entry>\n')
    updated = max((p["modified"] or stamp(p["published"] or "1970")) for p in posts)
    return ('<?xml version="1.0" encoding="utf-8"?>\n<feed xmlns="http://www.w3.org/2005/Atom">\n'
            f"  <title>{SITE} blog</title>\n  <link href=\"{BASE}blog/\"/>\n  <link rel=\"self\" href=\"{BASE}{FEED}\"/>\n"
            f"  <id>{BASE}blog/</id>\n  <updated>{updated}</updated>\n  <author><name>{SITE}</name></author>\n"
            + "".join(entries) + "</feed>\n")


def main():
    posts = []
    for src, out, root, current, sub in PAGES:
        page = render(src, root, current, sub, out=out)
        if is_post(out):
            posts.append(post_info(page, out, src))
        assert "{{" not in page and "<!--__" not in page, f"unfilled placeholder in {src}"
        # GitHub Pages serves the icon and image files; the artifact preview cannot, so it inlines them
        files = full_page(render(src, root, current, sub, out=out, img_files=True)).replace(
            "<!--FAVICON-->", FAVICON_FILES.format(root=root))
        inline = lambda t: t.replace("<!--FAVICON-->", FAVICON)
        for base, text in (("dist", inline(page if out == "index.html" else full_page(page))), ("site", files)):
            p = ROOT / base / out
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text)
            print(p.relative_to(ROOT), len(text))

    # site-wide files served from the root (favicons; tools/make_favicons.py renders them from favicon.svg)
    for f in (SRC / "static").iterdir():
        (ROOT / "site" / f.name).write_bytes(f.read_bytes())
    (ROOT / "site/assets").mkdir(exist_ok=True)
    for f in (SRC / "assets").iterdir():  # images as files: search engines index them, pages stay small
        (ROOT / "site/assets" / f.name).write_bytes(f.read_bytes())
    for old, new in MOVED.items():  # keeps old links working (#anchors too); search engines follow it as a move
        root = "../" * old.count("/")
        (ROOT / "site" / old).parent.mkdir(parents=True, exist_ok=True)
        (ROOT / "site" / old).write_text(
            f'<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n<title>Moved</title>\n'
            f'<link rel="canonical" href="{BASE}{new}">\n'
            f'<meta http-equiv="refresh" content="0; url={root}{new}">\n'
            f'<script>location.replace("{root}{new}" + location.hash)</script>\n</head>\n'
            f'<body><p>This page moved to <a href="{root}{new}">{BASE}{new}</a>.</p></body>\n</html>\n')
    # the sitemap lists every page for search engines; robots.txt (written by the deploy workflow) points to it
    (ROOT / "site/sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"  <url><loc>{url_of(out)}</loc>" + (f"<lastmod>{last_change(src)}</lastmod>" if last_change(src) else "")
                  + "</url>\n" for src, out, *_ in PAGES) + "</urlset>\n")
    (ROOT / "site" / FEED).write_text(feed(posts))


if __name__ == "__main__":
    main()
