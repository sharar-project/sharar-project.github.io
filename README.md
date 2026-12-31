# sharar-project.github.io

The Hibana website, served at https://sharar-project.github.io. Every push to `main` builds the pages with
`tools/build.py` and deploys them through GitHub Actions (`.github/workflows/pages.yml`).

An umbrella site for model- and hardware-specific inference projects, with Hibana as the first project. `src/` holds
the pages, `src/partials/` the shared CSS, navs, footer, post card and search box; `tools/build.py` assembles them. The
umbrella's working name is the `SITE` constant in `tools/build.py`.

| Page | Source | Address |
|---|---|---|
| Umbrella home | `src/index.html` | `/` |
| Hibana overview | `src/overview.html` | `/projects/hibana/` |
| Models | `src/models.html`, `docs/models.json` in sharar-project/hibana | `/models/` |
| Docs | `src/docs.html`, text from the [hibana](https://github.com/sharar-project/hibana) repository | `/docs/` |
| Blog index | `src/blog.html` | `/blog/` |
| Brand (footer link only) | `src/brand.html`, files in `src/brand/` | `/brand/` |
| A post | `src/posts/<slug>.html` | `/blog/<slug>/` |

```bash
uv run --no-project --with matplotlib --with numpy python -I tools/export_data.py   # paper post: main results
python3 tools/build.py                                                             # writes dist/ and site/
```

- `site/` is the GitHub Pages output (the table above); CI builds it, so it is not committed.
- `dist/` is the same for a claude.ai artifact preview (its main page has no doctype; the host adds one).
- Preview locally: `python3 tools/serve.py`, then open http://localhost:8010. Saving a file rebuilds the site and reloads the page.
- Edit a page visually: `python3 tools/edit.py` (the repair post; pass another source such as `posts/hibana.html`)
  and open http://localhost:8001. Click any paragraph, heading, list item or table cell and type; Save (Cmd/Ctrl+S)
  writes only the changed text back into `src/`, formulas stay LaTeX. Figures and scripts are edited in the source.
- Each open pull request from this repository is built into https://sharar-project.github.io/pr-preview/pr-<number>/
  and deployed with `main`; the workflow comments the link on the PR and drops the preview when it closes.
- To comment on a preview, select text and click **Comment**: GitHub opens a new issue, labelled `review`, that
  quotes the passage (formulas as LaTeX), links back to it and names the PR. The deploy workflow adds the button
  (`tools/preview-comment.js`, via `tools/preview_comments.py`) to previews only, never to the live site.

A post can inline its own data with `/*__DATA:<name>.json__*/` (reads `data/<name>.json`) and its own images with
`{{IMG:<file>}}` (`src/assets/`, JPEG or PNG). The repair post reads `data/wsp-repair.json` and the 3D surface
render `src/assets/wsp-input-surface.png`.

## Docs

The docs are written in the hibana repository, not here. Every build reads them from its `main` branch (`tools/docs.py`), and
the site is rebuilt daily, so a change there shows here within a day; to see it at once, run **Deploy site** under Actions.
`DOCS` in `tools/docs.py` lists the pages. To add one, add a line; its name comes from the table in
hibana's `docs/README.md`. A long file can be split into a page for each section (`split`), with a line under each title; the
build says so when a section is new. Only the layout is ours, never the words: long paragraphs break between sentences, big
tables open row by row, and long side topics start folded. The build stops if a listed file or section is gone, and the live site stays as it was.
`python3 tools/build.py` gets the Markdown reader (`tools/requirements.txt`) by itself and keeps it in `.cache/`.

## Copying

Every docs page and post is also saved as Markdown (`docs/<page>.md`, `blog/<slug>.md`). "Copy page" and "Copy post" copy that
file; the paperclip beside a heading copies its section, with a link to it. `tools/copying.py` writes the posts' Markdown and
places the paperclips (the build says so if a heading has none), and `src/partials/copy.html` does the copying. A post's
interactive figures come along as their captions, pictures and tables.

## Motion

Motion is short and has a reason: a press answers, and what opens shows where it came from. The rules are at the end of
`src/partials/theme.css`, the Models page's in `move()` in `src/models.html`, the logo's on the home page,
and the three diagrams' in `src/overview.html`, where each is a short list of tiles and steps. Search, page
changes, lists and anything done from the keyboard stay instant, and `prefers-reduced-motion` turns movement off.

## Posts

To add a post, write `src/posts/<slug>.html`. That is the only step: the build finds every file in `src/posts/`, serves
it at `/blog/<slug>/`, and fills the blog index, the side menu, the feed, the sitemap and the search index from the
post's own header. Posts are ordered by date, newest first.

The build reads the post's `<h1>`, `<meta name="description">`, `<p class="authors">` and `<p class="postdate">`. A
post can also say how the listings show it, with these optional tags in its head:

| Tag | Used for | Default |
|---|---|---|
| `<meta name="post:topic" content="Quantization">` | its topics, comma-separated: the labels on its card and the filters on the blog | `Blog` |
| `<meta name="post:short" content="...">` | its name in the side menu and in search results | the title up to `:` |
| `<meta name="post:summary" content="...">` | the text on its card | the description |
| `<meta name="post:byline" content="Emara, Chang">` | the authors on its card | their last names (the first two and "et al." past six) |
| `<meta name="post:moved-from" content="old-slug">` | earlier addresses of the post, which redirect to it | none |

The picture on the card is `src/posts/<slug>.card.svg` (480 by 270); without it the card is text only. To rename a
post, rename the file and name the old slug in `post:moved-from`. `<!--__POSTS__-->` in a page becomes every post's
card (the blog index, the newest one large), `<!--__TOPICS__-->` the topic filters, and `<!--__POST:<slug>__-->` one post's card (the overview's "From the blog").

Each post ends with links to the posts before and after it, which the build adds.

On a post the side menu is its "On this page" list (`src/partials/post-toc.html`): `build.py` builds it from the
post's `<section id>`s and their `<h2>`s, plus the `<h3>`s inside them, which it gives ids. A new project gets
`src/<name>.html`, an entry in `PAGES` in `tools/build.py`, and a card on the home page.

## Models

The models are written in one place, `docs/models.json` in sharar-project/hibana, and read at every build (`tools/models.py`), so a new
model goes there, newest first. The site shows it after its next build: a push to `main`, or the daily one. The Models page, the list on
Home (the newest seven that run on one Spark), the model counts and the site search all use it.

`data/models.json` is a copy in the same format. The site uses it only while Hibana's file is missing or has a mistake (the build then
warns and says what to fix), so update the copy now and then.

| Field | Meaning |
|---|---|
| `id` | the name `hibana serve` takes; also the model's address, `/models/#<id>` |
| `maker` | who made it; also picks the logo (`src/icons/README.md`) |
| `download_gb` | download sizes: the `model` with its default drafter, and its 3-bit copy `w3` (0 if it has none) |
| `images` | `yes`, `no`, or `optional` (needs `HIBANA_VISION=1`) |
| `sparks` | how many Sparks it can run on |
| `first` | optional: what to do before starting it |
| `speed` | optional: tokens per second for one request on one Spark, the `test`, and `vllm` on the same test |
| `quality` | optional: the fast profile's `score` in percent, the `test` (short and `full` name), and the `exact` profile's score |

Leave out `speed` or `quality` until the Hibana team has measured it; the page then says it is not published. The tests differ between
models, so the page never sorts by them. The current numbers come from `data/results.json`, the Hibana and HiDraft posts,
`docs/{muse,qwen4,inkling,nemotron}.md` in sharar-project/hibana at cab3020, and its pull requests 42 (NemoChonk) and 51 (Muse's quality).

## Links

A link to a page of the site names its folder and never `index.html`: `href="{{ROOT}}blog/hidraft/#results"`, or
`href="{{ROOT}}"` for the home page. GitHub Pages serves the folder, so the address bar shows
`sharar-project.github.io/blog/hidraft/` (and `/blog/hidraft` redirects there). The artifact preview in `dist/` has
no server to resolve a folder, so the build writes `index.html` into its links.

## Site search

The Search button in the top bar (or `/`, or Cmd/Ctrl+K) opens a search over every page. The build writes
`site/search.json`, one row per page and one per `<section id>`, so a result opens the page at the section that
matched. `src/partials/search.html` holds the box and its script, with no library; it loads the index the first time
the box opens. A row matches when it has every word typed. `?q=<words>` on any address opens the search with those
words. Text inside figures (`<svg>`), scripts and menus is not indexed.

Data for the paper post comes from the paper figure builders in `~/.local/share/sharar` (bench-figures-rerun-1027,
bench-figures-flare-1102); the hill-climb steps and accuracy table follow the paper on `main`.

## Favicons

`src/static/` holds the favicon files (`favicon.ico`, `favicon.svg`, `favicon-32.png`, `apple-touch-icon.png`), copied to the
site root by the build. After changing the logo, re-render them with `tools/make_favicons.py`.
`google404a936e966ecd39.html` there is the Google Search Console ownership file: keep it, or the site drops out of
Search Console.

## Search engines

The build writes `site/sitemap.xml`, with each page's `<lastmod>` taken from git: the last commit that changed its
source, its images or its data (CI checks out the full history for this). It also writes an Atom feed of the posts,
`site/blog/feed.xml`. Every page links to the feed, and posts get schema.org `BlogPosting` data with `datePublished`
and `dateModified`. A post whose date line shows only a month gives its day in `data-published="YYYY-MM-DD"` on
`<p class="postdate">`.

After each deploy, `tools/indexnow.py` sends the pages whose `<lastmod>` changed to IndexNow (Bing, Yandex, Naver,
Seznam). Google does not use IndexNow; it reads the sitemap. The key file `src/static/72aa5548f6006c14eb299f1a7e3a6447.txt`
is public by design: keep it at the site root.

## Fonts

`src/fonts/` holds the site's two fonts, both under the SIL Open Font License (see the license files there):

- **Hibana Sans** is [Zalando Sans](https://github.com/zalando/sans) cut to two weights (its 412 and 474, used as 400 and 500), normal width
  and Latin characters. It has its own name because that license reserves "Zalando" for the original.
- **Geist Mono** 1.10.0 comes from [Vercel](https://github.com/vercel/geist-font), unchanged.

The build puts Hibana Sans inside each page (48 KB), so text never shows in Arial first and then moves. Geist Mono is a file.

## Photo credits

`src/assets/` holds cropped photos from Wikimedia Commons, inlined into the home page at build time:

| File | Source | Author | License |
|---|---|---|---|
| `dgx-spark.jpg` | [Nvidia DGX Spark oblique view dllu.jpg](https://commons.wikimedia.org/wiki/File:Nvidia_DGX_Spark_oblique_view_dllu.jpg) | Daniel Lu | CC BY-SA 4.0 |
| `mac-studio.jpg` | [Mac Studio (2022) front.jpg](https://commons.wikimedia.org/wiki/File:Mac_Studio_(2022)_front.jpg) | Yasu | CC BY-SA 3.0 |
| `strix-halo-hp-z2-mini.jpg` | frame 00:03:56 of 超级核显来袭！AMD新品现场体验 on Commons | 极客湾 Geekerwan | CC BY 3.0 |

The crops of the CC BY-SA photos are shared under the same licenses.
