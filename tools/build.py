"""Build the site from src/ into two outputs:

  dist/  for the claude.ai artifact: dist/index.html has no <!doctype> (the artifact host wraps the main page),
         the other pages carry their own.
  site/  for GitHub Pages: every page is a complete HTML document.

Pages: the umbrella home, the Hibana project overview, the models, the docs (from the Hibana repository, docs.py), the blog index, and the posts. Nothing lists the posts by hand:
every src/posts/<slug>.html is a post at blog/<slug>/, and its own header (load_posts) fills the blog index, the side
menu, the feed, the sitemap and the search index (site/search.json, read by src/partials/search.html).

    python3 tools/build.py
"""
import base64
import difflib
import functools
import html
import io
import json
import os
import re
import subprocess
import sys
import zipfile
from pathlib import Path
from urllib.parse import quote

import copying
import docs

SITE = "Hibana"  # the umbrella site's name; one place to change it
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
    ("overview.html", "projects/hibana/index.html", "../../", "overview", "Hibana overview"),
    ("models.html", "models/index.html", "../", "models", "Models"),
    ("blog.html", "blog/index.html", "../", "blog", "Blog"),
    ("brand.html", "brand/index.html", "../", "brand", "Brand"),  # linked from the footer only
]
# the Hibana logo from the Hibana UI library (hibana-logo.svg); the word follows the text color, the footer brightens the spark
# The nav size of the library's logo, 117 by 23 pixels: the spark is only scaled; the letters' stems, tops and feet are
# moved onto whole pixels (under a pixel each), as a font's hinting does. For larger sizes use the library's own logo.
LOGO = ('<svg class="logo" id="{id}" viewBox="0 0 117 23" role="img" aria-label="Hibana">'
        '<g transform="translate(-0.6053 -1.3200) scale(0.101333)"><path fill="#b0102a" d="M128 182.25 86 240H22L102 130V16H154V130L234 240H170ZM77.5 140.8 6 105.9 28.7 59.4 88.5 88.6V125.6ZM178.5 140.8 167.5 125.6V88.6L227.3 59.4 250 105.9Z"/></g>'
        '<path fill="currentColor" d="M33 23V4H36V13.16L34.58 12H46.42L45 13.16V4H48V23H45V13.84L46.42 15H34.58L36 13.84V23ZM52 23V9H55V23ZM52 7V4H55V7ZM65.15 23Q63.7 23 62.59 22.66Q61.49 21.99 60.89 20.81L60.81 23H58V4H61V11.07Q61.54 10.1 62.63 9.39Q63.71 9 65.15 9Q66.96 9 68.28 9.61Q69.58 10.56 70.29 11.91Q71 13.67 71 16.01Q71 18.19 70.29 19.79Q69.58 21.44 68.28 22.39Q66.96 23 65.15 23ZM64.6 20.7Q66.16 20.7 67.08 19.45Q68 18.2 68 16.01Q68 13.64 67.09 12.23Q66.17 11.3 64.64 11.3Q63.5 11.3 62.68 11.67Q61.86 12.08 61.43 13.27Q61 14.46 61 16.01Q61 17.45 61.43 18.51Q61.86 19.56 62.67 20.13Q63.48 20.7 64.6 20.7ZM77.69 23Q75.58 23 74.29 22.28Q73 21.22 73 19.43Q73 17.66 74.08 16.66Q75.15 15.66 77.38 15.23L82 14.25Q82 12.49 81.29 11.77Q80.57 11.22 79.17 11.22Q77.91 11.22 77.19 11.64Q76.46 12.04 76.2 13.27L73.23 13.08Q73.62 11.21 75.17 9.94Q76.72 9 79.17 9Q81.97 9 83.49 10.25Q85 11.63 85 14.44V19.71Q85 20.23 85.19 20.42Q85.38 20.62 85.8 20.62H86.3V23Q86.15 23 85.83 23Q85.5 23 85.17 23Q84.25 23 83.59 22.79Q82.93 22.49 82.59 21.78Q82.25 21.08 82.25 19.92L82.54 20.07Q82.33 20.98 81.64 21.73Q80.97 22.49 79.94 22.91Q78.92 23 77.69 23ZM78.2 20.94Q79.38 20.94 80.22 20.47Q81.07 20 81.54 19.18Q82 18.35 82 17.29V16.45L78.18 17.2Q76.99 17.43 76.5 17.91Q76 18.39 76 19.15Q76 20 76.58 20.46Q77.16 20.94 78.2 20.94ZM88 23V9H90.72L90.84 12.6L90.47 12.39Q90.71 11.32 91.38 10.43Q92.06 9.53 93.03 9.1Q94.01 9 95.16 9Q96.78 9 97.85 9.39Q98.91 10.12 99.46 11.34Q100 12.22 100 13.92V23H97V14.95Q97 13.6 96.74 12.67Q96.48 11.84 95.88 11.56Q95.28 11.25 94.3 11.25Q92.81 11.25 91.9 11.9Q91 12.91 91 14.95V23ZM107.69 23Q105.58 23 104.29 22.28Q103 21.22 103 19.43Q103 17.66 104.08 16.66Q105.15 15.66 107.38 15.23L112 14.25Q112 12.49 111.29 11.77Q110.57 11.22 109.17 11.22Q107.91 11.22 107.19 11.64Q106.46 12.04 106.2 13.27L103.23 13.08Q103.62 11.21 105.17 9.94Q106.72 9 109.17 9Q111.97 9 113.49 10.25Q115 11.63 115 14.44V19.71Q115 20.23 115.19 20.42Q115.38 20.62 115.8 20.62H116.3V23Q116.15 23 115.83 23Q115.5 23 115.17 23Q114.25 23 113.59 22.79Q112.93 22.49 112.59 21.78Q112.25 21.08 112.25 19.92L112.54 20.07Q112.33 20.98 111.64 21.73Q110.97 22.49 109.94 22.91Q108.92 23 107.69 23ZM108.2 20.94Q109.38 20.94 110.22 20.47Q111.07 20 111.54 19.18Q112 18.35 112 17.29V16.45L108.18 17.2Q106.99 17.43 106.5 17.91Q106 18.39 106 19.15Q106 20 106.58 20.46Q107.16 20.94 108.2 20.94Z"/></svg>')
# favicon: the white spark on a red square, as in the Hibana dashboard
FAVICON = '<link rel="icon" type="image/svg+xml" href="data:image/svg+xml,' + quote((SRC / "static/favicon.svg").read_text().strip()) + '">'
# light or dark, set before the first paint: the visitor's choice (the button in site-links.html), else the system's
THEME = ('<script>(() => { let t; try { t = localStorage.getItem("theme"); } catch {} '
         'document.documentElement.dataset.theme = t || (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"); })()</script>\n')
MONO = "GeistMono-Variable.woff2"
SIDE_POSTS = 6  # the side menu lists this many of the newest posts; "All posts" has the rest
FAVICON_FILES = ('<link rel="icon" type="image/png" sizes="32x32" href="{root}favicon-32.png?v=3">\n'
                 '<link rel="icon" href="{root}favicon.ico?v=3" sizes="any">\n'
                 '<link rel="icon" type="image/svg+xml" href="{root}favicon.svg?v=3">\n'
                 '<link rel="apple-touch-icon" sizes="180x180" href="{root}apple-touch-icon.png?v=3">')  # bump v to refresh caches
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


REPO = "sharar-project/hibana"  # the repository whose stars the top bar shows


@functools.cache
def stars():
    """The repository's star count, asked once per build and written into the pages. None if GitHub does not answer."""
    kept = ROOT / ".cache/stars"  # tools/serve.py rebuilds with the last count: GitHub answers only 60 times an hour
    if os.environ.get("HIBANA_SITE_REUSE") and kept.exists():
        return int(kept.read_text())
    token = os.environ.get("GH_TOKEN")
    # curl, because Python from python.org has no certificates on a Mac; the token goes through stdin, not the command line
    r = subprocess.run(["curl", "-fsS", "--max-time", "5", "-H", "@-", f"https://api.github.com/repos/{REPO}"],
                       input=f"Authorization: Bearer {token}\n" if token else "", capture_output=True, text=True)
    try:
        n = int(json.loads(r.stdout)["stargazers_count"])
        kept.parent.mkdir(exist_ok=True)
        kept.write_text(str(n))
        return n
    except (ValueError, KeyError):
        print(f"no star count, the top bar says GitHub instead: {r.stderr.strip()}", file=sys.stderr)


def star_button():
    """The text and label of the GitHub button: a star and the count (1,234 as 1.2k), or just the name."""
    n = stars()
    if n is None:
        return "<span>GitHub</span>", "Hibana on GitHub"
    short = str(n) if n < 1000 else f"{n // 100 / 10:g}k"
    star = ('<svg class="star" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '  # Lucide: star
            'aria-hidden="true"><path d="M12 2l3.09 6.26L22 9.27l-5 4.87 1.18 6.88L12 17.77l-6.18 3.25L7 14.14 2 9.27l6.91-1.01z"/></svg>')
    return f"{star}<span>{short}</span>", f"Hibana on GitHub, {n:,} star{'' if n == 1 else 's'}"


def site_links(current):
    """The top bar's site menu, the same on every page; the page's own sections live in the side menu."""
    text, label = star_button()
    links = PARTS["site-links.html"].replace("{{STARS}}", text).replace("{{STARS_LABEL}}", label)
    for item in ("home", "overview", "models", "docs", "blog"):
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

      <meta name="post:topic" content="Quantization">        its topics, comma-separated: the card's labels and the blog's filters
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
            "topics": [t.strip() for t in html.unescape(tag("topic")).split(",") if t.strip()] or ["Blog"], "short": tag("short", title.split(":")[0]), "summary": tag("summary", desc),
            "byline": tag("byline", ", ".join(last if len(last) <= CARD_KEEPS else last[:2] + ["et al."])),
            "card": card.read_text().strip() if card.exists() else "",
            "moved": [s.strip() for s in tag("moved-from").split(",") if s.strip()]})
    return sorted(posts, key=lambda p: (p["published"] or "", p["slug"]), reverse=True)


def slug_of(topic):
    return re.sub(r"[^a-z0-9]+", "-", topic.lower()).strip("-")


def post_card(p, lead=False, tag="h3"):
    """A post's card for the blog index and the pages that feature it. `lead`: the large one, the blog's newest post. `tag`: its heading's level."""
    fill = {"tag": tag, "path": f'blog/{p["slug"]}/', "plain": ("" if p["card"] else " plain") + (" lead" if lead else ""),
            "topics": "|".join(map(slug_of, p["topics"])),
            "labels": ('<span class="kicker latest">Latest</span>' if lead else "") + "".join(f'<span class="kicker">{html.escape(t)}</span>' for t in p["topics"]),
            "thumb": f'<div class="thumb" aria-hidden="true">\n{p["card"]}\n  </div>' if p["card"] else "",
            "title": html.escape(p["title"], quote=False), "byline": " · ".join(filter(None, [p["shown"], html.escape(p["byline"])])),
            "summary": p["summary"]}
    return re.sub(r"\{\{POST_(\w+)\}\}", lambda m: fill[m.group(1)], PARTS["post-card.html"]).strip()


def topic_bar():
    """The blog's filters: every topic of the posts, the newest first. None while there is only one."""
    topics = list(dict.fromkeys(t for p in POSTS for t in p["topics"]))
    button = lambda t, n, on="false": f'<button type="button" data-topic="{slug_of(t) if t else ""}" aria-pressed="{on}">{html.escape(t or "All posts")} <small>{n}</small></button>'
    return "" if len(topics) < 2 else '<div class="topics" role="group" aria-label="Filter by topic">' + button("", len(POSTS), "true") + "".join(
        button(t, sum(t in p["topics"] for p in POSTS)) for t in topics) + "</div>"


def post_copies(page, src):
    """A post with its copy buttons: "Copy post" with its links at the top, and a paperclip on each heading of its sections."""
    text = POST_TEXT[src] = copying.post_markdown(page, BY_SRC[src]["url"], BASE)
    button = (f'<button class="btn" type="button" data-md="{{{{ROOT}}}}blog/{BY_SRC[src]["slug"]}.md"><svg viewBox="0 0 24 24" aria-hidden="true"><rect width="14" height="14" x="8" y="8"/>'  # Lucide: copy
              '<path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"/></svg><span>Copy post</span></button>')
    head, end, rest = page.partition("</header>")
    head = re.sub(r'(<div class="links">.*?)(\s*</div>)', lambda m: f"{m[1]}\n      {button}{m[2]}", head, count=1, flags=re.S) if '<div class="links">' in head else f'{head}<div class="links">{button}</div>'
    # the section's own headings; one with a Copy button beside it (BibTeX) has no need of another
    rest = re.sub(r'(<section id="([\w-]+)">(?:\s*<p class="eyebrow">[^<]*</p>)?\s*<h2[^>]*>)(.*?)</h2>', lambda m: f"{m[1]}{m[3]}{copying.mark(m[2], m[3])}</h2>", rest, flags=re.S)
    rest = re.sub(r'<h3 id="([^"]+)">(.*?)</h3>', lambda m: f'<h3 id="{m[1]}">{m[2]}{copying.mark(m[1], m[2])}</h3>' if m[2].strip() else m[0], rest, flags=re.S)
    return copying.clips(head + end + rest, text, src) + PARTS["copy.html"]


def post_pager(p):
    """The posts before and after this one, for its end."""
    at = POSTS.index(p)
    links = "".join(f'<a class="{kind.lower()}" href="{{{{ROOT}}}}blog/{POSTS[k]["slug"]}/"><span>{kind} post</span>{html.escape(POSTS[k]["title"], quote=False)}</a>'
                    for kind, k in (("Previous", at + 1), ("Next", at - 1)) if 0 <= k < len(POSTS))
    return f'<nav class="pager" aria-label="More posts">{links}</nav>\n  ' if links else ""


POSTS = load_posts()
POST_TEXT = {}  # each post as Markdown, by source (post_copies)
BY_SRC = {p["src"]: p for p in POSTS}
PAGES += [(p["src"], p["out"], "../../", "blog", p["short"]) for p in POSTS]
DOCS = docs.load()
DOC_TEXT = {}  # the docs pages' markup: they have no file in src/
for d in DOCS:
    src = f'docs/{d["slug"] or "index"}'
    DOC_TEXT[src] = docs.fill(d, DOCS, (SRC / "docs.html").read_text())
    CHANGED[src] = d["updated"]
    PAGES.append((src, f'docs/{d["slug"] + "/" if d["slug"] else ""}index.html', "../" * (d["slug"].count("/") + 2 if d["slug"] else 1), "docs", f'Docs: {d["name"]}'))
MOVED = {f"blog/{old}/index.html": f'blog/{p["slug"]}/' for p in POSTS for old in p["moved"]}  # old address -> new one; GitHub Pages serves a redirect page
MOVED["projects/sharar/index.html"] = "projects/hibana/"  # the overview, before the site was renamed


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


def load_icons():
    """The logo catalog (src/icons/README.md): every file in providers/ and models/, by file name."""
    icons = {}
    for f in sorted((SRC / "icons").glob("*/*.svg")):
        name, svg = f.stem, f.read_text()
        root = re.search(r"<svg\b[^>]*>", svg)
        art = re.sub(r"<title>.*?</title>|<!--.*?-->", "", svg[root.end():svg.rindex("</svg>")], flags=re.S).strip() if root else ""
        colors = set(re.findall(r'\bfill="([^"]*)"', (root[0] if root else "") + art)) - {"currentColor", "none", "#000", "#000000", "black"}
        why = ("the name can only have small letters, numbers and dashes" if not re.fullmatch(r"[a-z0-9-]+", name) else
               "another icon has the same name" if name in icons else
               "it has no filled shapes" if not art else
               f"it has its own colors ({', '.join(sorted(colors))}); use the maker's one-color version" if colors else
               "it is not plain filled shapes (outlines, gradients, styles, scripts and images are not allowed)"
               if re.search(r"<(?!/?(?:path|circle|ellipse|rect|polygon|g)\b)|stroke|style=|class=|url\(|href|\bon\w+=", art) else "")
        if why:
            sys.exit(f"{f.relative_to(ROOT)}: {why}. See src/icons/README.md")
        rule = re.search(r'fill-rule="(\w+)"', root[0])
        title = re.search(r"<title>(.*?)</title>", svg)
        icons[name] = {"title": title[1] if title else name, "model": f.parent.name == "models",
                       "art": f'<g fill-rule="{rule[1] if rule else "nonzero"}">' + re.sub(r' fill="(?!none)[^"]*"', "", art) + "</g>"}
    return icons


def model_icons(models, icons):
    """The icons the models ask for by name."""
    for m in models:
        name = m["icon"]
        if not name:
            print(f"note: {m['name']} has no icon, so its card shows the box")
        elif name not in icons:
            near = difflib.get_close_matches(name.lower(), icons, 4, .5)
            sys.exit(f'{m["name"]}: no icon is named "{name}".' + (f" Did you mean {', '.join(near)}?" if near else "") + " All names: dist/icons/index.html")
    return {m["icon"]: {"art": icons[m["icon"]]["art"]} for m in models if m["icon"]}


def model_sections(models):
    """The models as plain sections: what search engines, the site search and readers without scripts get."""
    x = lambda t: html.escape(t, quote=False)
    def about(m):
        v, q, n = m.get("speed"), m.get("quality"), m["sparks"]
        return " ".join(filter(None, [
            f'{x(m["about"])} By {x(m["maker"])}. {m["parameters"]} parameters, {m["gb"]["model"] + m["gb"]["w3"]} GB download.',
            "Reads images." if m["images"] != "no" else "", f"Needs {n[0]} Sparks." if n[0] > 1 else "",
            f'{v["tok_s"]:.0f} tokens per second for one request ({x(v["test"])}).' if v else "",
            f'Quality: {q["score"]:.1f}% ({x(q["full"])}).' if q else "",
            f'Start it with <code>uv run hibana serve {m["id"]}{f" --tp {n[0]}" if n[0] > 1 else ""}</code>.']))
    return f'<div class="v plain"><h1>{len(models)} models</h1>\n' + "\n".join(
        f'<section id="{m["id"]}"><h2>{x(m["name"])}</h2><p>{about(m)}</p></section>' for m in models) + "</div>"


ICONS = load_icons()
MODELS = json.loads((ROOT / "data/models.json").read_text())  # every model Hibana runs, newest first (README, "Models")
MODEL_ICONS = model_icons(MODELS, ICONS)



# the brand page: src/brand/ is served file by file at brand/kit/, and as one zip
BRAND = SRC / "brand"
BRAND_FILES = sorted(p for p in BRAND.rglob("*") if p.is_file() and not p.name.startswith("."))


def brand_zip():
    """src/brand/ as a zip with fixed dates, so the same files always give the same zip."""
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        for p in BRAND_FILES:
            z.writestr(zipfile.ZipInfo(f"hibana-logo-kit/{p.relative_to(BRAND)}", (2026, 1, 1, 0, 0, 0)), p.read_bytes(), zipfile.ZIP_DEFLATED)
    return out.getvalue()


KIT = brand_zip()


def download(path, kind=""):
    """A link that downloads one file of the kit, named by its type (Lucide's download icon)."""
    assert (BRAND / path).is_file(), f"no {path} in src/brand/"
    k = Path(path).suffix[1:]
    key = f' data-k="{k}"' if kind else ""
    return (f'<a href="{{{{ROOT}}}}brand/kit/{path}" download{key}><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 15V3"/>'
            f'<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="m7 10 5 5 5-5"/></svg>{k.upper()}</a>')


def logo_tiles():
    """The brand page's four logos. Each names its files by color; the page's switch picks one. The name alone is black or white."""
    tiles = []
    for name, title, width in (("horizontal", "Logo", 380), ("wordmark", "Name", 300), ("symbol", "Symbol", 170), ("stacked", "Stacked logo", 230)):
        files = {}
        for tone in ("color", "color-on-dark", "white", "black"):
            t = {"color": "black", "color-on-dark": "white"}.get(tone, tone) if name == "wordmark" else tone
            files[tone] = {k: f"{d}/hibana-{name}-{t}.{k}" for d, k in (("logo", "svg"), ("png", "png"), ("print", "pdf")) if (BRAND / f"{d}/hibana-{name}-{t}.{k}").is_file()}
        links = "".join(download(f, "k") for f in files["color"].values())
        tiles.append(f"""<div data-files='{json.dumps(files)}'><div class="pic"><img style="--w:{width}px" src="{{{{ROOT}}}}brand/kit/{files["color"]["svg"]}" alt="Hibana {title.lower()}"></div>"""
                     f'<div class="row"><h3>{title}</h3><nav class="get" aria-label="Download the {title.lower()}">{links}</nav></div></div>')
    return "\n      ".join(tiles)


def render(src, root, current, sub, text=None, out=None, hosted=False):
    """One page, ready to serve. `text` replaces the source file's contents (tools/edit.py renders unsaved markup).
    With `out` (the page's output path) the head gets the search and share tags. `hosted` is the copy for GitHub Pages:
    its images are files in assets/ and its links name folders (blog/hidraft/). The artifact preview has no server to
    resolve a folder and loads nothing from other hosts, so there links name index.html and images are data URIs."""
    page = text if text is not None else DOC_TEXT.get(src) or (SRC / src).read_text()
    page = re.sub(r'<meta name="post:[\w-]+" content="[^"]*">\n?', "", page)  # read by load_posts, not part of the page
    nav = PARTS["nav.html"]
    side = PARTS["sidebar.html"].replace("<!--__SIDE_POSTS__-->", "\n".join(
        f'  <a class="side-link" href="{{{{ROOT}}}}blog/{p["slug"]}/">{html.escape(p["short"])}</a>' for p in POSTS[:SIDE_POSTS]))
    if src.startswith("posts/"):  # a post's side menu lists its own chapters; the site menu's drawer script is reused
        page, toc = post_toc(page)
        if src in BY_SRC:  # before the post's own last lines
            at = page.rindex("<footer>") if "<footer>" in page else page.index("<script") if "<script" in page else len(page)
            page = post_copies(page[:at] + post_pager(BY_SRC[src]) + page[at:], src)
        side = PARTS["post-toc.html"].replace("<!--__TOC__-->", toc) + side[side.index("</aside>") + len("</aside>"):]
    else:  # the site menu marks the page being read: the first entry that links to it
        here = 'href="{{ROOT}}%s"' % {s: o for s, o, *_ in PAGES}.get(src, out).removesuffix("index.html")
        side = side.replace(here, here + ' aria-current="page"', 1)
    side += PARTS["search.html"]
    page = (page.replace("/*__SITE_CSS__*/", PARTS["site.css"])
                .replace("/*__SIDE_CSS__*/", PARTS["side.css"] + PARTS["search.css"])
                .replace("<!--__NAV__-->", nav)
                .replace("<!--__SITE_LINKS__-->", site_links(current))
                .replace("<!--__SIDEBAR__-->", side)
                .replace("<!--__FOOTER__-->", PARTS["footer.html"])
                .replace("<!--__COPY__-->", PARTS["copy.html"])
                .replace("<!--__MODELS__-->", model_sections(MODELS)).replace("{{MODEL_COUNT}}", str(len(MODELS)))
                .replace("<!--__LOGO_TILES__-->", logo_tiles()).replace("{{KIT_SIZE}}", f"{len(KIT) / 1000:.0f} KB")
                .replace("/*__FIT_ICON__*/", PARTS["fit-icon.js"]).replace("/*__ICONS__*/{}", json.dumps(MODEL_ICONS))
                .replace("<!--__POSTS__-->", "\n".join(post_card(p, i == 0, "h2") for i, p in enumerate(POSTS)))
                .replace("<!--__TOPICS__-->", topic_bar())  # every post, newest first
                .replace("/*__RESULTS__*/", (ROOT / "data/results.json").read_text().replace("</", "<\\/")))
    page = re.sub(r"\{\{GET:([\w./-]+)\}\}", lambda m: download(m.group(1)), page)  # one file of the brand kit
    page = re.sub(r"<!--__POST:([\w-]+)__-->", lambda m: post_card(BY_SRC[f"posts/{m.group(1)}.html"]), page)  # one post's card
    # any other data file: /*__DATA:name.json__*/ inlines data/name.json
    page = re.sub(r"/\*__DATA:([\w.-]+)__\*/", lambda m: (ROOT / "data" / m.group(1)).read_text().strip().replace("</", "<\\/"), page)
    # the logo; each use gets its own id
    page = re.sub(r"\{\{LOGO:(\w+)\}\}", lambda m: LOGO.format(id="lg-" + m.group(1)), page)
    if out:  # the share image: the page's <meta name="share-image" content="file"> if it has one, else its first image
        named = re.search(r'<meta name="share-image" content="([\w.-]+)">\n?', page)
        first = named or re.search(r"\{\{IMG:([\w.-]+)\}\}", page)
        page = page.replace(named.group(0), "") if named else page
        page = page.replace("</title>", "</title>\n" + search_meta(page, out, first and first.group(1), src), 1)
    page = page.replace("</style>", PARTS["theme.css"] + "</style>", 1)  # the Hibana UI look, after the page's own rules
    preload = f'<link rel="preload" as="font" type="font/woff2" href="{root}fonts/{MONO}" crossorigin>\n' if hosted else ""
    page = page.replace("<title>", preload + THEME + "<!--FAVICON-->\n<title>", 1)
    # a link to a page of the site is written as its folder: href="{{ROOT}}blog/hidraft/#results"
    page = re.sub(r'href="\{\{ROOT\}\}((?:[\w.-]+/)*)(#[^"]*)?"', lambda m: 'href="%s%s"' % (
        (root + m.group(1) or "./") if hosted else f"{root}{m.group(1)}index.html", m.group(2) or ""), page)
    page = re.sub(r"\{\{IMG:([\w.-]+)\}\}", lambda m: f"{root}assets/{m.group(1)}" if hosted else
                  f"data:image/{MIME[Path(m.group(1)).suffix]};base64,"
                  + base64.b64encode((SRC / "assets" / m.group(1)).read_bytes()).decode(), page)
    # Hibana Sans is inside every page (48 KB), so the text is never drawn in Arial first and then moved when a font file
    # arrives; Geist Mono, bigger and only for labels and code, is a file on the site, asked for early (MONO)
    page = re.sub(r"\{\{FONT:([\w.-]+)\}\}", lambda m: f"{root}fonts/{m.group(1)}" if hosted and m.group(1) == MONO else
                  "data:font/woff2;base64," + base64.b64encode((SRC / "fonts" / m.group(1)).read_bytes()).decode(), page)
    return page.replace("{{ROOT}}", root).replace("{{SITE}}", SITE)


def full_page(page):
    """A rendered page as a complete document. Its own head part (icons, <title>, meta, fonts, its first <style>) goes
    in <head>: Safari only finds the tab icon there."""
    cut = page.index("</style>") + len("</style>")
    # the first stop for the keyboard: past the menu, to the page's <main> (a post's is #top)
    main = re.search(r'<main\b[^>]*>', page)
    skip = ""
    if main:
        name = (re.search(r'\bid="([^"]+)"', main[0]) or [0, "main"])[1]
        tag = main[0][:-1] + ("" if ' id="' in main[0] else ' id="main"') + ' tabindex="-1">'
        page = page.replace(main[0], tag, 1)
        skip = f'<a class="skip" href="#{name}">Skip to content</a>\n'
    return HEAD + page[:cut] + "\n</head>\n<body>\n" + skip + page[cut:] + "\n</body>\n</html>\n"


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
    # a docs table shown as rows that open: each row is a result of its own
    opened = [(m[1], text(m[2]), text(m[3])) for m in re.finditer(r'<details class="row" id="([^"]+)"><summary><span>(.*?)</span>(?:<span class="var".*?</span>)?.*?</summary>(.*?)</details>', body, re.S)]
    body = re.sub(r'<details class="row".*?</details>', " ", body, flags=re.S)
    marks = list(re.finditer(r'<section\b[^>]*\bid="([\w-]+)"[^>]*>', body))
    lead = text(body[:marks[0].start() if marks else None])
    rows = [{"u": here, "p": name, "h": "", "x": lead if desc in lead else f"{desc} {lead}".strip()}]
    for m in marks:
        part = body[m.end():body.find("</section>", m.end())]
        h2 = re.search(r"<h2[^>]*>(.*?)</h2>", part, re.S)
        rows.append({"u": f"{here}#{m.group(1)}", "p": name, "h": text(h2.group(1)) if h2 else "",
                     "x": text(part.replace(h2.group(0), "", 1) if h2 else part)})
    rows += [{"u": f"{here}#{i}", "p": name, "h": h, "x": x} for i, h, x in opened]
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
        for base, text in (("dist", inline('<meta charset="utf-8">\n' + page if out == "index.html" else full_page(page))), ("site", files)):
            p = ROOT / base / out
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text)
            print(p.relative_to(ROOT), len(text))

    for base in ("dist", "site"):  # each docs page and post as Markdown
        for p in POSTS:
            (ROOT / base / "blog" / f'{p["slug"]}.md').write_text(POST_TEXT[p["src"]])
        for d in DOCS:
            (ROOT / base / "docs" / f'{d["slug"] or "index"}.md').write_text(d["markdown"])

    # the icon catalog, for people adding a model: local preview only, never site/
    (ROOT / "dist/icons").mkdir(parents=True, exist_ok=True)
    page = render("icons-catalog.html", "../", "icons", "Icons", out="icons/index.html").replace("/*__ALL_ICONS__*/{}", json.dumps(ICONS))
    (ROOT / "dist/icons/index.html").write_text(full_page(page).replace("<!--FAVICON-->", FAVICON))

    for base in ("dist", "site"):
        for f in BRAND_FILES:
            p = ROOT / base / "brand/kit" / f.relative_to(BRAND)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(f.read_bytes())
        (ROOT / base / "brand/hibana-logo-kit.zip").write_bytes(KIT)

    # site-wide files served from the root (favicons; tools/make_favicons.py renders them from favicon.svg)
    for f in (SRC / "static").iterdir():
        (ROOT / "site" / f.name).write_bytes(f.read_bytes())
    for kind in ("assets", "fonts"):  # images and fonts as files: search engines index the images, pages stay small
        (ROOT / "site" / kind).mkdir(exist_ok=True)
        for f in (SRC / kind).iterdir():
            (ROOT / "site" / kind / f.name).write_bytes(f.read_bytes())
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
