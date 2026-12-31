"""The models Hibana runs, newest first, read from docs/models.json in the Hibana repository at every build (README, "Models").

data/models.json is a copy in the same format, used only while that file is missing or cannot be used.
"""
import json
import re
import sys
from pathlib import Path

import docs

FILE = "docs/models.json"
COPY = Path(__file__).resolve().parent.parent / "data/models.json"


def number(v):
    return type(v) in (int, float) and v >= 0


def problem(models):
    """Why the site cannot show this list, or "". The pages put these texts in their markup, so none may hold any."""
    if not isinstance(models, list) or not models:
        return "it is not a list of models"
    seen = set()
    for i, m in enumerate(models):
        if not isinstance(m, dict) or not re.fullmatch(r"[a-z0-9-]+", str(m.get("id"))) or m["id"] in seen:
            return f"model {i + 1} needs an id of its own, in small letters, numbers and dashes"
        seen.add(m["id"])
        size, speed, quality = m.get("download_gb"), m.get("speed"), m.get("quality")
        texts = [m.get(k) for k in ("name", "maker", "parameters", "about", "huggingface")] + [m.get("first", "")]
        ok = {"download_gb": isinstance(size, dict) and number(size.get("model")) and number(size.get("w3")),
              "images": m.get("images") in ("yes", "no", "optional"),
              "sparks": isinstance(m.get("sparks"), list) and m["sparks"] and all(type(n) is int and n > 0 for n in m["sparks"]),
              "speed": speed is None or isinstance(speed, dict) and number(speed.get("tok_s")) and number(speed.get("vllm", 0)),
              "quality": quality is None or isinstance(quality, dict) and number(quality.get("score")) and number(quality.get("exact"))}
        if bad := [k for k, good in ok.items() if not good]:
            return f"{m['id']}: check {', '.join(bad)}"
        texts += [speed.get("test")] if speed else []
        texts += [quality.get("test"), quality.get("full")] if quality else []
        if any(not isinstance(t, str) or re.search(r'[<>&"]', t) for t in texts):
            return f"{m['id']}: a text is missing, or has one of < > & \""
    return "" if any(1 in m["sparks"] for m in models) else "no model runs on one Spark, so Home has nothing to show"


def icon(m, icons):
    """The model's own symbol if src/icons/ has one, else its maker's logo, else "" (a plain box)."""
    key = lambda t: re.sub(r"[^a-z0-9]", "", t.lower())
    for text, own in ((m["name"], True), (m["maker"], False)):
        for name_of in (lambda n: n, lambda n: icons[n]["title"]):  # by file name first, then by title
            for n in icons:
                if icons[n]["model"] == own and key(name_of(n)) == key(text):
                    return n
    print(f"note: no logo for {m['maker']}, so {m['name']} shows the box (src/icons/README.md)", file=sys.stderr)
    return ""


def load(icons):
    """The list, each model with its icon, and when it last changed ("" for the copy, which git dates). Runs after docs.load, which fetches the repository."""
    models, updated = None, ""
    if FILE in docs.git("ls-tree", "-r", "--name-only", docs.BRANCH).splitlines():
        try:
            models = json.loads(docs.git("show", f"{docs.BRANCH}:{FILE}"))
            why = problem(models)
        except ValueError as e:
            why = str(e)
        if why:
            print(f"::warning::models: Hibana's {FILE} cannot be used ({why}), so the site shows data/models.json", file=sys.stderr)
            models = None
        else:
            updated = docs.git("log", "-1", "--format=%cI", docs.BRANCH, "--", FILE).strip()
    if models is None:
        models = json.loads(COPY.read_text())
        if why := problem(models):
            sys.exit(f"data/models.json: {why}")
    return [{**m, "icon": icon(m, icons)} for m in models], updated
