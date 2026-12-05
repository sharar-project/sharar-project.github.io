"""Tell Bing (and the other IndexNow engines: Yandex, Naver, Seznam) which pages changed, so they re-crawl them now
instead of on their own schedule. Google does not take IndexNow; it reads the sitemap's <lastmod>.

    python3 tools/indexnow.py changed site/sitemap.xml   # URLs whose <lastmod> differs from the live sitemap's
    python3 tools/indexnow.py ping URL...                # submit them (run after the deploy, so they fetch the new page)

The key is public by design: the engines check that the file https://sharar-project.github.io/<key>.txt holds it.
"""
import json
import re
import sys
import urllib.request
from pathlib import Path

HOST = "sharar-project.github.io"
KEYS = list((Path(__file__).resolve().parent.parent / "src/static").glob("*.txt"))
KEYS = [p for p in KEYS if re.fullmatch(r"[0-9a-f]{32}", p.stem)]
assert len(KEYS) == 1, "expected one IndexNow key file src/static/<32 hex>.txt"
KEY = KEYS[0].stem


def pages(xml):
    """{url: lastmod or ''} of a sitemap."""
    return dict(re.findall(r"<loc>([^<]+)</loc>(?:<lastmod>([^<]+)</lastmod>)?", xml))


def changed(new_path):
    new = pages(Path(new_path).read_text())
    try:
        with urllib.request.urlopen(f"https://{HOST}/sitemap.xml", timeout=30) as r:
            live = pages(r.read().decode())
    except OSError:
        live = {}  # no live sitemap yet: every page is new
    return [u for u, d in new.items() if d and live.get(u) != d]  # no <lastmod> (a shallow build): say nothing


def ping(urls):
    body = json.dumps({"host": HOST, "key": KEY, "keyLocation": f"https://{HOST}/{KEY}.txt", "urlList": urls}).encode()
    req = urllib.request.Request("https://api.indexnow.org/indexnow", data=body, method="POST",
                                 headers={"Content-Type": "application/json; charset=utf-8"})
    with urllib.request.urlopen(req, timeout=30) as r:
        print(r.status, "submitted", len(urls), "URLs:", *urls, sep="\n  ")


if __name__ == "__main__":
    if sys.argv[1] == "changed":
        print(" ".join(changed(sys.argv[2])))
    elif sys.argv[1] == "ping" and sys.argv[2:]:
        ping(sys.argv[2:])
