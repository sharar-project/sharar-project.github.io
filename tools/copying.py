"""What the copy buttons of the docs and the posts need: a post as Markdown, and the paperclip beside each heading.

A paperclip copies its section from the page's Markdown file (src/partials/copy.html), so it names a heading of that file
by position: `clips` finds it, and leaves out the paperclip of a heading the file does not have."""
import html
import re
import sys
from html.parser import HTMLParser

CLIP = ('<button class="clip" type="button" data-n="%d" data-id="%s" aria-label="Copy this section" title="Copy section"><svg viewBox="0 0 24 24" aria-hidden="true">'  # Lucide: paperclip
        '<path d="m16 6-8.414 8.586a2 2 0 0 0 2.829 2.829l8.414-8.586a4 4 0 1 0-5.657-5.657l-8.379 8.551a6 6 0 1 0 8.485 8.485l8.379-8.551"/></svg></button>')
VOID = {"img", "br", "input", "meta", "link", "hr", "source", "path", "rect"}


class Node(list):
    """An element: its tag, attributes and children (nodes and strings)."""
    def __init__(self, tag, attrs=()):
        self.tag, self.at, self.cls = tag, dict(attrs), (dict(attrs).get("class") or "").split()

    def all(self, tag):
        for c in self:
            if isinstance(c, Node):
                if c.tag == tag:
                    yield c
                yield from c.all(tag)


class Tree(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.path = [Node("root")]
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        node = Node(tag, attrs)
        self.path[-1].append(node)
        if tag not in VOID:
            self.path.append(node)

    def handle_startendtag(self, tag, attrs):
        self.path[-1].append(Node(tag, attrs))

    def handle_endtag(self, tag):
        for i in range(len(self.path) - 1, 0, -1):
            if self.path[i].tag == tag:
                del self.path[i:]
                break

    def handle_data(self, data):
        self.path[-1].append(data)


TEX = {"⋆": r"\star", "≤": r"\le", "≥": r"\ge", "∑": r"\sum", "−": "-", "\u2061": "", "·": r"\cdot", "×": r"\times"}


def tex(n):
    """MathML as TeX: the elements the posts use."""
    if isinstance(n, str):
        return "".join(TEX.get(c, c) for c in n.strip())
    kids = [tex(c) for c in n if isinstance(c, Node) or c.strip()]
    if n.tag == "mspace":
        return r"\quad " if float(n.at.get("width", "0").rstrip("em") or 0) >= 1 else r"\,"
    if n.tag == "mi" and len(kids[0]) > 1 and kids[0].isalpha():
        return rf"\{kids[0]} " if kids[0] in ("max", "min", "arg", "log", "exp") else rf"\text{{{kids[0]}}}"
    if n.tag == "mo" and kids and kids[0].startswith("\\"):
        return kids[0] + " "
    shape = {"msup": "%s^{%s}", "msub": "%s_{%s}", "mfrac": r"\frac{%s}{%s}", "munder": "%s_{%s}", "munderover": "%s_{%s}^{%s}"}.get(n.tag)
    if n.tag == "munder" and kids[0].startswith("\\"):
        shape = r"\operatorname*{%s}_{%s}"
        kids[0] = kids[0].replace("\\", "").replace(" ", r"\,").removesuffix(r"\,")
    return shape % tuple(kids) if shape else "".join(kids)


def post_markdown(page, url, base):
    """A post as Markdown. Its interactive figures cannot come along: their captions, pictures and tables do."""
    main = next(Tree(page).path[0].all("main"))
    out, state = [], {"figure": False, "table": False}

    def address(href):
        return url + href if href.startswith("#") else href.replace("{{ROOT}}", base)

    def inline(n):
        if isinstance(n, str):
            text = re.sub(r"\\\((.+?)\\\)", r"$\1$", re.sub(r"\s+", " ", n), flags=re.S)
            return "".join(p if k % 2 else re.sub(r"([*_`])", r"\\\1", p) for k, p in enumerate(re.split(r"(\$[^$]+\$)", text)))
        text = "".join(map(inline, n))
        if n.tag in ("svg", "button", "script", "style"):
            return ""
        if n.tag in ("b", "strong", "i", "em") and text.strip():
            mark = "**" if n.tag in ("b", "strong") else "*"
            return re.sub(r"^(\s*)(.*?)(\s*)$", lambda m: m[1] + mark + m[2] + mark + m[3], text, flags=re.S)
        if n.tag == "code" or "mono" in n.cls:
            return "`" + "".join(c for c in n if isinstance(c, str)) + "`"
        if n.tag == "a":
            return f"[{text}]({address(n.at.get('href', ''))})"
        if n.tag == "sup":
            return "".join(f"[\\[{line(c)}\\]]({address(c.at['href'])})" if isinstance(c, Node) and c.tag == "a" else inline(c) and f"^{inline(c)}" for c in n if inline(c).strip())
        return "_" + text if n.tag == "sub" else "\n" if n.tag == "br" else text

    def line(n):
        return " ".join("".join(map(inline, n)).split())

    def table(n):
        """Its header rows become one, with the names above added to the names below; spanned cells repeat."""
        def grid(rows):
            full = {}
            for y, row in enumerate(rows):
                x = 0
                for c in (c for c in row if isinstance(c, Node)):
                    while (y, x) in full:
                        x += 1
                    text = line([f" ({line(k)})" if isinstance(k, Node) and k.tag == "i" else k for k in c])
                    for dy in range(int(c.at.get("rowspan", 1))):
                        for dx in range(int(c.at.get("colspan", 1))):
                            full[y + dy, x + dx] = text
                    x += int(c.at.get("colspan", 1))
            width = max(x for _, x in full) + 1
            return [[full.get((y, x), "") for x in range(width)] for y in range(len(rows))]
        head = [" ".join(dict.fromkeys(filter(None, col))) for col in zip(*grid(list(next(n.all("thead")).all("tr"))))]
        row = lambda cells: "| " + " | ".join(c.replace("|", "\\|") for c in cells) + " |"
        return "\n".join([row(head), row(["---"] * len(head)), *map(row, grid(list(next(n.all("tbody")).all("tr"))))])

    def block(n):
        if isinstance(n, str) or n.tag in ("script", "style", "svg", "button", "footer", "nav") or "copyrow" in n.cls and not list(n.all("h2")) and not list(n.all("p")):
            return
        if n.tag == "header":
            for c in n:
                if isinstance(c, Node) and c.tag == "h1":
                    out.append("# " + line(c))
                elif isinstance(c, Node) and c.tag == "p" and "affil" not in c.cls:
                    out.append(line([k for k in c if not (isinstance(k, Node) and k.tag == "sup")]))
            links = [f"[{line(a)}]({address(a.at['href'])})" for a in n.all("a") if not a.at["href"].startswith("#")]
            out.append(" · ".join([f"[Original post]({url})", *links]))
        elif "card" in n.cls:  # a figure
            found = [table(t) for t in n.all("table")]
            out.extend(found)
            out.extend(f"![{i.at.get('alt', '')}]({re.sub(r'{{IMG:([^}]+)}}', base + r'assets/' + chr(92) + '1', i.at['src'])})" for i in n.all("img"))
            state.update(figure=True, table=bool(found))
        elif n.tag in ("h2", "h3", "h4"):
            out.append("#" * int(n.tag[1]) + " " + line(n))
        elif n.tag == "pre":
            text = lambda k: k if isinstance(k, str) else "".join(map(text, k))
            out.append("```\n" + text(n).strip("\n") + "\n```")
        elif n.tag in ("ol", "ul"):
            out.append("\n".join((f"{k}. " if n.tag == "ol" else "- ") + line(c) for k, c in enumerate((c for c in n if isinstance(c, Node)), 1)))
        elif n.tag == "dl":
            kids = [c for c in n if isinstance(c, Node)]
            out.append("\n".join(f"- {line(a)}: {line(b)}" for a, b in zip(kids[::2], kids[1::2])))
        elif n.tag == "math":
            out.append("$$" + re.sub(r" (?=[}_^])", "", tex(n)).strip() + "$$")
        elif "math" in n.cls and not list(n.all("math")):
            out.append("$$" + "".join(c for c in n if isinstance(c, str)).strip().removeprefix("\\[").removesuffix("\\]").strip() + "$$")
        elif "stats" in n.cls:
            out.append("\n".join("- " + " ".join(f"**{line(c)}**" if "big" in c.cls else line(c) for c in s if isinstance(c, Node)) for s in n if isinstance(s, Node)))
        elif n.tag in ("p", "figcaption"):
            text = line(n)
            if state["figure"] and ("figcap" in n.cls) and "Figure" not in text[:10]:
                text = ("Table: " if state["table"] else "Figure: ") + text
            if "figcap" in n.cls:
                state["figure"] = False
            if text and "eyebrow" not in n.cls:
                out.append(text)
        elif n.tag != "summary":
            before = len(out)
            for c in n:
                block(c)
            if "callout" in n.cls:
                out[before:] = ["> " + "\n>\n> ".join(out[before:])]

    for c in main:
        block(c)
    return "\n\n".join(out) + "\n"


def mark(aid, heading):
    """Where a heading's paperclip goes, for `clips` to fill. `heading` is its HTML."""
    return f"<!--clip:{aid}|{html.escape(html.unescape(re.sub(r'<[^>]+>', '', heading)))}-->"


def clips(page, markdown, name):
    """The page with every mark turned into a paperclip that knows which heading of the page's Markdown is its own."""
    key = lambda t: re.sub(r"\W+|_", "", html.unescape(t).lower())
    code, heads = False, []
    for l in markdown.splitlines():
        if l.lstrip().startswith("```"):
            code = not code
        elif not code and re.match(r"#{1,6} ", l):
            heads.append(key(re.sub(r"\]\([^)]*\)", "", l)))
    at = 0

    def fill(m):
        nonlocal at
        k = next((k for k in range(at, len(heads)) if heads[k] == key(m[2])), None)
        if k is None:
            print(f"{name}: no copy button for \"{html.unescape(m[2])}\", which its Markdown does not have", file=sys.stderr)
            return ""
        at = k + 1
        return CLIP % (k, m[1])
    page = re.sub(r"<!--clip:([^|]*)\|(.*?)-->", fill, page)
    # the paperclip stays on the line of the heading's last word
    return re.sub(r'([^\s<>]+)(<button class="clip".*?</button>)(?=</h[23]>)', r'<span class="keep">\1\2</span>', page)
