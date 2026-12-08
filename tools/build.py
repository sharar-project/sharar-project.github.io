"""Build the site from src/ into two outputs:

  dist/  for the claude.ai artifact: dist/index.html has no <!doctype> (the artifact host wraps the main page),
         the other pages carry their own.
  site/  for GitHub Pages: every page is a complete HTML document.

Pages: the umbrella home, the Sharar project overview, the blog index, and the posts. Nothing lists the posts by hand:
every src/posts/<slug>.html is a post at blog/<slug>/, and its own header (load_posts) fills the blog index, the side
menu, the feed, the sitemap and the search index (site/search.json, read by src/partials/search.html).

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
PAGES = [  # (source, output, path back to the site root, current nav item, name in search results); the posts are added below
    ("index.html", "index.html", "", "", "Home"),
    ("sharar.html", "projects/sharar/index.html", "../../", "overview", "Sharar overview"),
    ("blog.html", "blog/index.html", "../", "blog", "Blog"),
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
SIDE_POSTS = 6  # the side menu lists this many of the newest posts; "All posts" has the rest
FAVICON_FILES = ('<link rel="icon" type="image/png" sizes="32x32" href="{root}favicon-32.png?v=2">\n'
                 '<link rel="icon" href="{root}favicon.ico?v=2" sizes="any">\n'
                 '<link rel="icon" type="image/svg+xml" href="{root}favicon.svg?v=2">\n'
                 '<link rel="apple-touch-icon" sizes="180x180" href="{root}apple-touch-icon.png?v=2">')  # bump v to refresh caches
MIME = {".jpg": "jpeg", ".jpeg": "jpeg", ".png": "png"}  # {{IMG:...}} data URIs
MONTHS = "January February March April May June July August September October November December".split()
FEED = "blog/feed.xml"  # Atom feed of the posts, for feed readers and search engines
CHANGED = {}  # source -> date of its last commit (last_change)
CARD_KEEPS = 6  # a post card names every author up to this many, else the first two "et al."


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
        paths += [p for p in [(SRC / src).with_suffix(".card.svg")] if p.exists()]
        git = lambda *a: subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
        try:
            CHANGED[src] = git("log", "-1", "--format=%cI", "--", *map(str, paths)) or None \
                if git("rev-parse", "--is-shallow-repository") == "false" else None
        except (OSError, subprocess.CalledProcessError):
            CHANGED[src] = None
    return CHANGED[src]


def load_posts():
    """The posts, newest first. Every src/posts/<slug>.html is one, served at blog/<slug>/. Its header is its record:
    <h1>, <meta name="description">, <p class="authors"> and <p class="postdate"> (the date line; data-published gives
    the day when the line shows only a month). The listings also read these optional tags from its head:

      <meta name="post:topic" content="Quantization">        the card's red label
      <meta name="post:short" content="...">                 its name in menus and search (default: the title up to ":")
      <meta name="post:summary" content="...">               the card's text (default: the description)
      <meta name="post:byline" content="Emara, Chang">       the card's authors (default: their last names)
      <meta name="post:moved-from" content="old-slug, ...">  earlier addresses, which redirect here

    and the card's picture from src/posts/<slug>.card.svg, if there is one."""
    posts = []
    for path in (SRC / "posts").glob("*.html"):
        page, slug = path.read_text(), path.stem
        tag = lambda name, default="": (re.search(rf'<meta name="post:{name}" content="([^"]*)"', page) or [0, default])[1]
        d = re.search(r'class="postdate"(?: data-published="([\d-]+)")?>[^<]*?(' + "|".join(MONTHS) + r')(?: (\d+),)? (\d{4})', page)
        date = d and (d.group(1) or f"{d.group(4)}-{MONTHS.index(d.group(2)) + 1:02d}" + (f"-{int(d.group(3)):02d}" if d.group(3) else ""))
        title = text_of(re.search(r"<h1[^>]*>(.*?)</h1>", page, re.S)) or text_of(re.search(r"<title>(.*?)</title>", page, re.S))
        desc = re.search(r'<meta name="description" content="([^"]*)"', page).group(1)
        authors = [n.strip() for n in text_of(re.search(r'<p class="authors">(.*?)</p>', page, re.S)).split(",") if n.strip()]
        last = [n.split()[-1] for n in authors]
        card = path.with_suffix(".card.svg")
        posts.append({
            "slug": slug, "src": f"posts/{path.name}", "out": f"blog/{slug}/index.html", "url": url_of(f"blog/{slug}/index.html"),
            "title": title, "desc": html.unescape(desc), "authors": authors, "published": date,
            "shown": d and f"{d.group(2)} {int(d.group(3))}, {d.group(4)}" if d and d.group(3) else d and f"{d.group(2)} {d.group(4)}",
            "topic": tag("topic"), "short": tag("short", title.split(":")[0]), "summary": tag("summary", desc),
            "byline": tag("byline", ", ".join(last if len(last) <= CARD_KEEPS else last[:2] + ["et al."])),
            "card": card.read_text().strip() if card.exists() else "",
            "moved": [s.strip() for s in tag("moved-from").split(",") if s.strip()]})
    return sorted(posts, key=lambda p: (p["published"] or "", p["slug"]), reverse=True)


def post_card(p):
    """A post's card for the blog index and the pages that feature it."""
    fill = {"path": f'blog/{p["slug"]}/', "plain": "" if p["card"] else " plain", "topic": html.escape(p["topic"] or "Blog"),
            "thumb": f'<div class="thumb" aria-hidden="true">\n{p["card"]}\n  </div>' if p["card"] else "",
            "title": html.escape(p["title"], quote=False), "byline": " · ".join(filter(None, [p["shown"], html.escape(p["byline"])])),
            "summary": p["summary"]}
    return re.sub(r"\{\{POST_(\w+)\}\}", lambda m: fill[m.group(1)], PARTS["post-card.html"]).strip()


POSTS = load_posts()
BY_SRC = {p["src"]: p for p in POSTS}
PAGES += [(p["src"], p["out"], "../../", "blog", p["short"]) for p in POSTS]
MOVED = {f"blog/{old}/index.html": f'blog/{p["slug"]}/' for p in POSTS for old in p["moved"]}  # old address -> new one; GitHub Pages serves a redirect page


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
        info = BY_SRC[src]
        h1, authors, date = info["title"], info["authors"], info["published"]
        data = {"@context": "https://schema.org", "@type": "BlogPosting", "headline": h1, "description": desc,
                "url": url_of(out), "author": [{"@type": "Person", "name": n} for n in authors],
                "publisher": {"@type": "Organization", "name": SITE, "url": BASE}}
        if date:
            data["datePublished"] = date
        if last_change(src):
            data["dateModified"] = last_change(src)
        if image:
            data["image"] = f"{BASE}assets/{image}"
        tags.append('<script type="application/ld+json">' + json.dumps(data).replace("</", "<\\/") + "</script>")
        tags.append(f'<meta name="citation_title" content="{a(h1)}">')
        tags += [f'<meta name="citation_author" content="{a(n)}">' for n in authors]
        if date:
            tags.append(f'<meta name="citation_publication_date" content="{date.replace("-", "/")}">')
    return "\n".join(tags)


def render(src, root, current, sub, text=None, out=None, hosted=False):
    """One page, ready to serve. `text` replaces the source file's contents (tools/edit.py renders unsaved markup).
    With `out` (the page's output path) the head gets the search and share tags. `hosted` is the copy for GitHub Pages:
    its images are files in assets/ and its links name folders (blog/hidraft/). The artifact preview has no server to
    resolve a folder and loads nothing from other hosts, so there links name index.html and images are data URIs."""
    page = (SRC / src).read_text() if text is None else text
    page = re.sub(r'<meta name="post:[\w-]+" content="[^"]*">\n?', "", page)  # read by load_posts, not part of the page
    nav = PARTS["nav.html"]
    side = PARTS["sidebar.html"].replace("<!--__SIDE_POSTS__-->", "\n".join(
        f'  <a class="side-link" href="{{{{ROOT}}}}blog/{p["slug"]}/">{html.escape(p["short"])}</a>' for p in POSTS[:SIDE_POSTS]))
    if src.startswith("posts/"):  # a post's side menu lists its own chapters; the site menu's drawer script is reused
        page, toc = post_toc(page)
        side = PARTS["post-toc.html"].replace("<!--__TOC__-->", toc) + side[side.index("</aside>") + len("</aside>"):]
    else:  # the site menu marks the page being read: the first entry that links to it
        here = 'href="{{ROOT}}%s"' % {s: o for s, o, *_ in PAGES}[src].removesuffix("index.html")
        side = side.replace(here, here + ' aria-current="page"', 1)
    side += PARTS["search.html"]
    page = (page.replace("/*__SITE_CSS__*/", PARTS["site.css"])
                .replace("/*__SIDE_CSS__*/", PARTS["side.css"] + PARTS["search.css"])
                .replace("<!--__NAV__-->", nav)
                .replace("<!--__SITE_LINKS__-->", site_links(current))
                .replace("<!--__SIDEBAR__-->", side)
                .replace("<!--__FOOTER__-->", PARTS["footer.html"])
                .replace("<!--__POSTS__-->", "\n".join(map(post_card, POSTS)))  # every post, newest first
                .replace("/*__RESULTS__*/", (ROOT / "data/results.json").read_text().replace("</", "<\\/")))
    page = re.sub(r"<!--__POST:([\w-]+)__-->", lambda m: post_card(BY_SRC[f"posts/{m.group(1)}.html"]), page)  # one post's card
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
    # a link to a page of the site is written as its folder: href="{{ROOT}}blog/hidraft/#results"
    page = re.sub(r'href="\{\{ROOT\}\}((?:[\w.-]+/)*)(#[^"]*)?"', lambda m: 'href="%s%s"' % (
        (root + m.group(1) or "./") if hosted else f"{root}{m.group(1)}index.html", m.group(2) or ""), page)
    page = re.sub(r"\{\{IMG:([\w.-]+)\}\}", lambda m: f"{root}assets/{m.group(1)}" if hosted else
                  f"data:image/{MIME[Path(m.group(1)).suffix]};base64,"
                  + base64.b64encode((SRC / "assets" / m.group(1)).read_bytes()).decode(), page)
    return page.replace("{{ROOT}}", root).replace("{{SITE}}", SITE)


def full_page(page):
    """A rendered page as a complete document. Its own head part (icons, <title>, meta, fonts, its first <style>) goes
    in <head>: Safari only finds the tab icon there."""
    cut = page.index("</style>") + len("</style>")
    return HEAD + page[:cut] + "\n</head>\n<body>\n" + page[cut:] + "\n</body>\n</html>\n"


def search_rows(page, out, name):
    """A page's rows of the search index: one for the page (its description and whatever comes before its first
    section) and one per <section id>, so a result opens the page at that section. {u: address from the site root,
    p: page name, h: section heading, x: text}."""
    def text(part):
        part = re.sub(r"<sup\b.*?</sup>|</?(?:a|b|i|em|strong|code|sub|mark|u)\b[^>]*>", "", part, flags=re.S)
        return re.sub(r" ([,.;:)])", r"\1", " ".join(html.unescape(re.sub(r"<[^>]+>", " ", part)).split()))
    desc = html.unescape(re.search(r'<meta name="description" content="([^"]*)"', page).group(1))
    body = page[page.index("</head>"):]
    # not the words of this page: code and styles, figure labels, menus, buttons, the search box, cards that link to other posts
    body = re.sub(r'<(script|style|svg|nav|aside|footer|dialog|button)\b.*?</\1>|<a class="post-card.*?</a>|<h1\b.*?</h1>', " ", body, flags=re.S)
    here = out.removesuffix("index.html")
    marks = list(re.finditer(r'<section\b[^>]*\bid="([\w-]+)"[^>]*>', body))
    lead = text(body[:marks[0].start() if marks else None])
    rows = [{"u": here, "p": name, "h": "", "x": lead if desc in lead else f"{desc} {lead}".strip()}]
    for m in marks:
        part = body[m.end():body.find("</section>", m.end())]
        h2 = re.search(r"<h2[^>]*>(.*?)</h2>", part, re.S)
        rows.append({"u": f"{here}#{m.group(1)}", "p": name, "h": text(h2.group(1)) if h2 else "",
                     "x": text(part.replace(h2.group(0), "", 1) if h2 else part)})
    return [r for r in rows if r["x"]]


def feed(posts):
    """The blog's Atom feed, newest post first."""
    x = lambda t: html.escape(t, quote=False)
    stamp = lambda d: d if "T" in d else d + "-01" * (2 - d.count("-")) + "T00:00:00Z"  # Atom wants a full date-time
    posts = sorted(posts, key=lambda p: stamp(p["published"] or "1970"), reverse=True)
    entries = []
    for p in posts:
        published = stamp(p["published"]) if p["published"] else None
        updated = last_change(p["src"]) or published or "1970-01-01T00:00:00Z"
        entries.append("  <entry>\n"
            f'    <title>{x(p["title"])}</title>\n    <link href="{p["url"]}"/>\n    <id>{p["url"]}</id>\n'
            + (f"    <published>{published}</published>\n" if published else "")
            + f"    <updated>{updated}</updated>\n"
            + "".join(f"    <author><name>{x(n)}</name></author>\n" for n in p["authors"])
            + f'    <summary>{x(p["desc"])}</summary>\n  </entry>\n')
    updated = max((last_change(p["src"]) or stamp(p["published"] or "1970")) for p in posts)
    return ('<?xml version="1.0" encoding="utf-8"?>\n<feed xmlns="http://www.w3.org/2005/Atom">\n'
            f"  <title>{SITE} blog</title>\n  <link href=\"{BASE}blog/\"/>\n  <link rel=\"self\" href=\"{BASE}{FEED}\"/>\n"
            f"  <id>{BASE}blog/</id>\n  <updated>{updated}</updated>\n  <author><name>{SITE}</name></author>\n"
            + "".join(entries) + "</feed>\n")


def main():
    rows = []
    for src, out, root, current, sub in PAGES:
        page = render(src, root, current, sub, out=out)
        assert "{{" not in page and "<!--__" not in page, f"unfilled placeholder in {src}"
        # GitHub Pages serves the icon and image files; the artifact preview cannot, so it inlines them
        files = full_page(render(src, root, current, sub, out=out, hosted=True)).replace(
            "<!--FAVICON-->", FAVICON_FILES.format(root=root))
        rows += search_rows(files, out, sub)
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
    (ROOT / "site" / FEED).write_text(feed(POSTS))
    # the search box on every page reads this; the artifact preview's copy names index.html, as its links do
    (ROOT / "site/search.json").write_text(json.dumps(rows, ensure_ascii=False, separators=(",", ":")))
    (ROOT / "dist/search.json").write_text(json.dumps(
        [{**r, "u": re.sub(r"(?=#|$)", "index.html", r["u"], count=1)} for r in rows], ensure_ascii=False, separators=(",", ":")))


if __name__ == "__main__":
    main()
