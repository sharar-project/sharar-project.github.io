# Hibana website

A static site: `tools/build.py` assembles `src/` and `data/` into `site/` (published) and `dist/` (artifact preview). Edit the
sources; both outputs are overwritten by every build. A push to `main` goes live, so work on a branch and leave pushing and
merging to the person you work for.

`README.md` is the reference. Read its section before you touch:

- **Posts**: adding, renaming or listing a blog post, or its card
- **Models**: any model, speed or quality number; the list is `docs/models.json` in the hibana repository, `data/models.json` only its copy
- **Docs**: anything under `/docs/`; the words live in the hibana repository, only the layout is here
- **Motion**: any animation or transition
- **Links**: any link between pages
- **Fonts**, **Favicons**, **Search engines**: those files, and the verification keys in `src/static/`

## Design

- **Theme last.** `src/partials/theme.css` is added after each page's own CSS and restyles it, so a rule in a page or in
  `site.css` may be overridden there. Check it first when a style does not take.
- **Tokens.** Use the color variables (`--ink`, `--surface`, `--accent`...). Light values are in `site.css`, dark ones in
  `theme.css`. The older posts declare their own light copy: change a light color in `site.css` and in every
  `src/posts/*.html` that has it.
- **Card drawings** (`*.card.svg`) use fixed hex colors, which `theme.css` maps to dark mode one by one. A new hex needs a line there.
- **Look**: square corners, Hibana Sans and Geist Mono at weights 400 and 500, Lucide icons (makers' logos come from
  `src/icons/`), one red accent. Pages appear at once, with numbers and text already in place.
- **Post width**: in the HiDraft post, paragraphs run as wide as the figures. This is a choice; keep it.
- **Writing**: plain, short sentences a newcomer to Hibana can follow. Every claim and number needs a source in the posts,
  the docs or `data/`.

## Accessibility

- Text reaches 4.5:1 on the background it sits on, in light and dark, including labels in figures and on the red panels.
- Everything a mouse can do works from the keyboard, with a visible focus outline (white on red or black).
- `role="presentation"` on a heading is deliberate: it keeps the page's outline in order. New headings go down one level at a time.
- Captions that change by themselves are `aria-live="off"` while they play and `polite` once paused.

## Checking a change

There is no test suite. Preview with `python3 tools/serve.py` (http://localhost:8010, reloads on save; port 8010 may already
be serving this checkout). A change is done when:

1. `python3 tools/build.py` finishes without an error.
2. You have looked at every page it affects at 1440, 390 and 320 pixels wide, in light and dark. A change to
   `src/partials/` affects all of them: check at least Home, How it works, Models, a docs page, Blog and a post.
3. None of them scrolls sideways or logs an error in the console.
4. Anything that moves holds still with reduced motion on.
5. `README.md` still describes what you changed.
