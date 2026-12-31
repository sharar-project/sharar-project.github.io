"""The site's docs, read from the Hibana repository at every build, so they are written in one place: there.

DOCS lists the pages. A page's name comes from the table in the repository's docs/README.md, and its text from the file. A link to another page here stays on the site; any other relative link goes to the file on GitHub.
The repository also keeps notes for people working on Hibana; those are not listed here, and `skip` leaves out such
sections of a page (the page says so at its end, with links).

The words are never changed, only how they are laid out: long files become several pages, long paragraphs break between
sentences, a table with whole paragraphs in it becomes a list that opens row by row, and long side topics start folded.
"""
import html
import os
import posixpath
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit

from copying import clips, mark

HERE = Path(__file__).resolve().parent
try:
    from markdown_it import MarkdownIt
    from markdown_it.token import Token
except ImportError:  # the packages in tools/requirements.txt are missing: put a copy in .cache/, so every build works without a setup step
    packages = HERE.parent / ".cache/packages"
    if not (packages / "markdown_it").exists():
        wanted = ["install", "-q", "--require-hashes", "--target", str(packages), "-r", str(HERE / "requirements.txt")]
        for tool in ([sys.executable, "-m", "pip"], ["uv", "pip"]):
            try:
                if subprocess.run([*tool, *wanted], stdout=sys.stderr).returncode == 0:
                    break
            except FileNotFoundError:
                pass
        else:
            sys.exit("The docs need a Markdown reader: run pip install -r tools/requirements.txt")
    sys.path.insert(0, str(packages))
    from markdown_it import MarkdownIt
    from markdown_it.token import Token

REPO = "https://github.com/sharar-project/hibana"
BRANCH = "main"
CACHE = HERE.parent / ".cache/hibana.git"
DOCS = [  # (menu heading, address under docs/, file in the repository, sections, the line under the title)
    ("Get started", "", "README.md", {"only": ["Quick start", "Requirements", "Commands"]},
     "Install Hibana on a DGX Spark, start a model, and connect your coding agent or any OpenAI client."),
    # "split": a long file becomes one page for each of its sections, with the line under each title
    ("Operations", "operations", "docs/operations.md", {"skip": ["Development"], "split": {
        "Prerequisites": "The hardware, drivers and disk space Hibana needs, and what each model downloads.",
        "Install and serve": "Install Hibana, start and stop a model, and run it in the background.",
        "Settings": "Every setting, its default, and how to change it.",
        "Serving profiles": "Choose between exact, fast and throughput.",
        "Request traces": "Record requests, check on a running server, and manage the SSD cache and memory.",
        "Numerical limits": "Why the same prompt can give slightly different answers."}}, ""),
    ("API", "api", "docs/api.md", {"split": {
        "": "The addresses an app can call, and what each one does.",
        "Chat controls": "The options a chat request can set, such as thinking, sampling and streaming.",
        "Refused tool calls": "What Hibana does when a model keeps repeating a tool call that was denied.",
        "Constrained output": "Make a model answer in a fixed format, such as a JSON schema.",
        "Images": "Send images to the models that can read them.",
        "Anthropic Messages": "Connect Claude Code and other apps built for Anthropic's API."}}, ""),
    ("Multiple Sparks", "tensor-parallel", "docs/tensor-parallel.md", {"skip": ["Design", "Profiling", "The link"]},
     "Split one model across two or four Sparks, for faster replies or a model too big for one."),
    ("Multiple Sparks", "data-parallel", "docs/data-parallel.md", {}, "Run a copy of a model on each Spark behind one address, to serve more requests at once."),
]
CHEVRON = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m6 9 6 6 6-6"/></svg>'  # Lucide: chevron-down
SITE = "https://sharar-project.github.io/"
COPY = ('<button class="copy" type="button" aria-label="Copy" title="Copy"><svg viewBox="0 0 24 24" aria-hidden="true">'  # Lucide: copy
        '<rect width="14" height="14" x="8" y="8"/><path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"/></svg></button>')


def git(*args):
    return subprocess.run(["git", "--git-dir", str(CACHE), *args], capture_output=True, text=True, check=True).stdout


def fetch():
    """The newest commit of the repository, in .cache/. Without a connection the last copy is used, if there is one."""
    if CACHE.exists() and os.environ.get("HIBANA_SITE_REUSE"):  # tools/serve.py, after its first build
        return
    try:
        if CACHE.exists():
            git("fetch", "-q", "origin", f"+{BRANCH}:{BRANCH}")
        else:  # the history without the old files: enough to date each page
            subprocess.run(["git", "clone", "-q", "--bare", "--single-branch", "--branch", BRANCH, "--filter=blob:none", f"{REPO}.git", str(CACHE)],
                           capture_output=True, text=True, check=True)
    except subprocess.CalledProcessError as e:
        if not CACHE.exists():
            sys.exit(f"could not read the docs from {REPO}: {e.stderr.strip()}")
        print(f"docs: using the copy from the last build ({e.stderr.strip()})", file=sys.stderr)


def anchor(text, seen):
    """A heading's id, as GitHub makes it, so links written for GitHub work here."""
    base = re.sub(r"[^\w\- ]", "", text.strip().lower()).replace(" ", "-")
    n = seen[base] = seen.get(base, -1) + 1
    return f"{base}-{n}" if n else base


def plain(inline):
    return "".join(t.content for t in inline.children if t.type in ("text", "code_inline"))


def split(tokens, level="h2"):
    """Tokens in parts, by heading: [heading, id, tokens], the first being what comes before any heading. The page's own
    title is dropped. Headings get their ids at the first split."""
    parts, seen, i = [["", "", []]], {}, 0
    while i < len(tokens):
        t = tokens[i]
        if t.type == "heading_open":
            name = plain(tokens[i + 1])
            if t.attrGet("id") is None:
                t.attrSet("id", anchor(name, seen))
            if t.tag == "h1":
                i += 3
                continue
            if t.tag == level:
                parts.append([name, t.attrGet("id"), []])
        parts[-1][2].append(t)
        i += 1
    return parts


def title(source):
    return re.search(r"^# (.+)$", source, re.M)[1]


def words(tokens):
    return sum(len(plain(t).split()) for t in tokens if t.type == "inline")


def pieces(children, least, ends):
    """A run of text in pieces of at least `least` words, cut only after a sentence (or whatever `ends` matches), never
    inside parentheses, links or bold text."""
    out, now, count, inside, left = [], [], 0, 0, sum(len(c.content.split()) for c in children)
    for k, c in enumerate(children):
        if c.type == "softbreak":
            c = Token("text", "", 0, content=" ")
        inside += c.nesting
        if c.type != "text":
            now.append(c)
            count += len(c.content.split())
            continue
        start = 0
        for m in re.finditer(r"[()]|" + ends, c.content):
            if m[0] in "()":
                inside += 1 if m[0] == "(" else -1
                continue
            before, after = c.content[start:m.end()], c.content[m.end():].lstrip()
            follows = after[:1] or next((d.content.lstrip()[:1] if d.type == "text" else "A" for d in children[k + 1:] if d.type != "softbreak"), "")
            if inside or re.search(r"\b(?:e\.g|i\.e|vs|cf|etc|approx)\.$", c.content[:m.end()].rstrip()) or not (m[0][0] == ";" or follows.isupper()):
                continue
            size = count + len(before.split())
            if size >= least and left - size >= 12:
                out.append(now + [Token("text", "", 0, content=before.rstrip())])
                now, left, count, start = [], left - size, 0, m.end()
        rest = c.content[start:]
        now.append(Token("text", "", 0, content=rest if now or start == 0 else rest.lstrip()))
        count += len(rest.split())
    return out + [now]


SENTENCE = r"[.!?](?= |$)"


def relax(tokens):
    """The same text with room to breathe: long paragraphs, list items and table cells in pieces, and an opening
    "**Topic.**" marked as a small heading."""
    out = []
    for i, t in enumerate(tokens):
        if t.type != "inline":
            out.append(t)
            continue
        cell, long = tokens[i - 1].type == "td_open", len(plain(t).split())
        if cell and long > 45:
            parts = pieces(t.children, 24, SENTENCE + r"|;(?= )")
        elif tokens[i - 1].type == "paragraph_open" and long > 60:
            parts = pieces(t.children, 34, SENTENCE)
        else:
            parts = [t.children]
        if tokens[i - 1].type == "paragraph_open" and t.children and t.children[0].type == "strong_open":
            t.children[0].attrSet("class", "topic")
        if len(parts) == 1:
            out.append(t)
            continue
        for k, part in enumerate(parts):
            if cell or k:
                out.append(Token("paragraph_open", "p", 1, block=True))
            else:
                out[-1].hidden = False
            out.append(Token("inline", "", 0, children=part, content=t.content, block=True))
            if cell or k < len(parts) - 1:
                out.append(Token("paragraph_close", "p", -1, block=True))
        if not cell:
            tokens[i + 1].hidden = False
    return out


def load():
    """Every docs page: {slug, file, group, name, desc, body, sections, markdown, updated}."""
    fetch()
    md = MarkdownIt("commonmark", {"html": False}).enable(["table", "strikethrough"])
    # names: the rows "| [Name](file.md) | Contents |" of docs/README.md
    index = {posixpath.normpath(f"docs/{f}"): n for n, f in
             re.findall(r"^\| \[([^\]]+)\]\(([^)]+)\) \|", git("show", f"{BRANCH}:docs/README.md"), re.M)}
    pages, files = [], set(git("ls-tree", "-r", "-t", "--name-only", BRANCH).splitlines())
    for group, slug, file, pick, desc in DOCS:
        if file not in files:
            sys.exit(f"docs: {file} is no longer in {REPO}; update DOCS in tools/docs.py")
        source = git("show", f"{BRANCH}:{file}")
        parts = split(md.parse(source))
        for name in pick.get("only", []) + pick.get("skip", []):
            if name not in [p[0] for p in parts]:
                sys.exit(f'docs: {file} has no section "{name}" any more; update DOCS in tools/docs.py')
        left_out = [p for p in parts if p[0] in pick.get("skip", [])]
        if "only" in pick:  # part of the README: its first section is the page
            parts = [p for p in parts if p[0] in pick["only"]]
            name, parts[0] = parts[0][0], ["", "", parts[0][2][3:]]
        else:
            parts = [p for p in parts if p not in left_out]
            name = index.get(file) or sys.exit(f"docs: {file} is not in the table of docs/README.md")
        base = {"file": file, "group": group, "source": source, "updated": git("log", "-1", "--format=%cI", BRANCH, "--", file).strip()}
        if "split" in pick:
            new = []
            for k, (part, aid, tokens) in enumerate(p for p in parts if p[2]):
                if part not in pick["split"]:
                    print(f'docs: {file} has a new section "{part}"; give it a line in DOCS in tools/docs.py', file=sys.stderr)
                new.append({**base, "slug": f"{slug}/{aid}" if k else slug, "name": part or title(source), "id": aid, "desc": pick["split"].get(part, ""),
                            "parts": split(tokens[3:] if part else tokens, "h3"), "split": True, "left_out": []})
            new[-1]["left_out"] = left_out
        else:
            new = [{**base, "slug": slug, "name": name, "id": "", "desc": desc, "parts": parts, "split": False, "left_out": left_out}]
        for p in new:
            p["ids"] = {t.attrGet("id") for q in p["parts"] for t in q[2] if t.type == "heading_open"}
        pages += new
    address = lambda p: f'docs/{p["slug"] + "/" if p["slug"] else ""}'
    first = {p["file"]: p for p in reversed(pages)}

    def target(page, href):
        """Where a link of a page leads from the site."""
        u = urlsplit(href)
        if u.scheme or u.netloc:
            return href
        path = posixpath.normpath(posixpath.join(posixpath.dirname(page["file"]), u.path)) if u.path else page["file"]
        frag = f"#{u.fragment}" if u.fragment else ""
        if path in first and not frag:
            return "{{ROOT}}" + address(first[path])
        for to in pages:
            if to["file"] == path and frag and u.fragment in (to["id"], *to["ids"]):
                at = "" if u.fragment == to["id"] else frag
                return at if to is page and at else "{{ROOT}}" + address(to) + at
        if path not in files:
            print(f"docs: {page['file']} links to {href}, which is not in the repository", file=sys.stderr)
        return f"{REPO}/blob/{BRANCH}/{path}{frag}"

    def markdown(page):
        """The page as Markdown, with whole addresses, for "Copy page" and "View as Markdown"."""
        lines, out = page["source"].splitlines(), [f"# {page['name']}"]
        for name, _, tokens in page["parts"]:
            spans = [t.map for t in tokens if t.map and t.level == 0]
            if spans:
                out.append("\n".join(lines[spans[0][0]:spans[-1][1]]).strip())
        full = lambda m: "](" + target(page, m[1]).replace("{{ROOT}}", SITE) + ")"
        text = re.sub(r"\]\(([^)\s]+)\)", full, "\n\n".join(out))
        return re.sub(r"\]\(#", f"]({SITE}{address(page)}#", text) + "\n"

    def opening(page, tokens):
        """The tokens with each table that holds whole paragraphs turned into rows that open one at a time."""
        out, i = [], 0
        while i < len(tokens):
            if tokens[i].type != "table_open":
                out.append(tokens[i])
                i += 1
                continue
            end = next(k for k in range(i, len(tokens)) if tokens[k].type == "table_close")
            cells = [t for t in tokens[i:end] if t.type == "inline"]
            columns = sum(t.type == "th_open" for t in tokens[i:end])
            if columns < 3 or max(len(plain(c).split()) for c in cells) < 60:
                out += tokens[i:end + 1]
                i = end + 1
                continue
            heads, rows = [html.escape(plain(c)) for c in cells[:columns]], []
            for k in range(columns, len(cells), columns):
                row = cells[k:k + columns]
                name = re.search(r"\bHIBANA_[A-Z0-9_]+", plain(row[-1]))  # the variable people look for, shown while closed
                body = "".join(f'<h4 role="presentation">{h}</h4>' + md.renderer.render(relax([Token("paragraph_open", "p", 1), c, Token("paragraph_close", "p", -1)]), md.options, {})
                               for h, c in zip(heads[1:], row[1:]))
                rows.append(f'<details class="row" id="{anchor(plain(row[0]), page.setdefault("rows", {i: 0 for i in page["ids"]}))}"><summary><span>'
                            + md.renderer.renderInline(row[0].children, md.options, {}) + "</span>" + (f'<span class="var" aria-hidden="true">{name[0]}</span>' if name else "")
                            + f"{CHEVRON}</summary><div>{body}</div></details>")
            out.append(Token("html_block", "", 0, content='<div class="rows"><button class="all" type="button" aria-pressed="false">Open all</button>' + "".join(rows) + "</div>\n"))
            i = end + 1
        return out

    def show(page, tokens):
        for t in tokens:
            for c in t.children or []:
                if c.type == "link_open":
                    c.attrSet("href", target(page, c.attrGet("href")))
                elif c.type == "image":
                    sys.exit(f"docs: {page['file']} has an image, which the site does not copy yet; add that to tools/docs.py")
        out = md.renderer.render(relax(opening(page, tokens)), md.options, {})
        # text that would read as one of the build's own placeholders
        out = re.sub(r"\{\{(?!ROOT\}\})", "&#123;&#123;", out).replace("/*__", "/&#42;__")
        out = re.sub(r'<a href="(https?://[^"]*)"', r'<a href="\1" target="_blank" rel="noopener"', out)
        out = out.replace("<table>", '<div class="table" tabindex="0" role="group" aria-label="Table"><table>').replace("</table>", "</table></div>")
        out = re.sub(r'(?<=<code class="language-bash">).*?(?=</code>)', lambda m: re.sub(r"(?m)(^|(?<= ))# .*$", r"<i>\g<0></i>", m[0]), out, flags=re.S)
        out = re.sub(r'<h3 id="([^"]+)">(.*?)</h3>', lambda m: f'<h3 id="{m[1]}">{m[2]}{mark(m[1], m[2])}</h3>', out)
        return re.sub(r"<pre>(.*?)</pre>", lambda m: f'<div class="pre"><pre tabindex="0" role="group" aria-label="Code">{m[1]}</pre>{COPY}</div>', out, flags=re.S)

    def section(page, aid, tokens):
        long = page["split"] and words(tokens) > 200  # a side topic of a page: folded
        for t in tokens[:3:2]:
            t.tag = "h2"
            t.attrs.pop("id", None)
        head = show(page, tokens[:3]).strip()
        body = show(page, tokens[3:])
        if long:
            return f'<section id="{aid}">{mark(aid, head)}<details class="fold"><summary>{head}{CHEVRON}</summary>\n{body}</details></section>'
        return f'<section id="{aid}">\n{head.replace("</h2>", mark(aid, head) + "</h2>")}\n{body}</section>'

    for p in pages:
        p["sections"] = [(n, i) for n, i, _ in p["parts"] if i]
        p["markdown"] = markdown(p)  # before show(), which changes the links
        p["body"] = clips("\n".join(section(p, i, t) if i else show(p, t) for _, i, t in p["parts"]), p["markdown"], f'docs/{p["slug"]}')
        p["more"] = [(n, f'{REPO}/blob/{BRANCH}/{p["file"]}#{i}') for n, i, _ in p["left_out"]]
    return pages


def fill(page, pages, template):
    """One docs page from src/docs.html."""
    x = lambda t: html.escape(t, quote=True)
    address = lambda p: f'{{{{ROOT}}}}docs/{p["slug"] + "/" if p["slug"] else ""}'
    sections = "".join(f'<a href="#{i}">{x(n)}</a>' for n, i in page["sections"])
    menu, group = [], None
    for p in pages:
        if p["group"] != group:
            group = p["group"]
            menu.append(f"<p>{x(group)}</p>")
        menu.append(f'<a href="{address(p)}"' + (' aria-current="page"' if p is page else "") + f'>{x(p["name"])}</a>')
        if p is page and sections:
            menu.append(f'<div class="in">{sections}</div>')
    at = pages.index(page)
    pager = "".join(f'<a class="{kind.lower()}" href="{address(pages[k])}"><span>{kind}</span>{x(pages[k]["name"])}</a>'
                    for kind, k in (("Previous", at - 1), ("Next", at + 1)) if 0 <= k < len(pages))
    more = ", ".join(f'<a href="{x(u)}" target="_blank" rel="noopener">{x(n)}</a>' for n, u in page["more"])
    parts = {"NAME": x(page["name"]), "GROUP": x(page["group"]), "DESC": x(page["desc"] or f"{page['name']}: Hibana docs."), "LEAD": f'<p class="lead">{x(page["desc"])}</p>' if page["desc"] else "", "MENU": "\n".join(menu), "TOC": f'<p>On this page</p><nav class="list">{sections}</nav>' if sections else "", "PAGER": pager,
             "MORE": f'<p class="more">For developers, on GitHub: {more}</p>' if more else "", "BODY": page["body"], "MD": f'{{{{ROOT}}}}docs/{page["slug"] or "index"}.md',
             "LINKS": f'<a href="{{{{ROOT}}}}docs/{page["slug"] or "index"}.md">View as Markdown</a><a href="{REPO}/edit/{BRANCH}/{page["file"]}" target="_blank" rel="noopener">Edit on GitHub</a>'
                      f'<a href="{REPO}/tree/{BRANCH}/docs" target="_blank" rel="noopener">Developer docs</a>'}
    return re.sub(r"\{\{DOC_(\w+)\}\}", lambda m: parts[m[1]], template)
