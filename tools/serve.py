"""Preview the site with hot reload: python3 tools/serve.py [port], then open http://localhost:8010

Saving any file in src/, data/ or tools/ rebuilds the site and reloads the open pages. If the build fails, the pages show
why and reload once it is fixed. The first build gets the newest docs and star count; rebuilds reuse them, so they are quick.
Pages come from site/ (as published), and what only the preview has (icons/) from dist/. Nothing here is published.
"""
import http.server
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WATCHED = [ROOT / d for d in ("src", "data", "tools")]
STATE = {"version": f"{time.time()}", "error": ""}
SCRIPT = b"""<script>
(() => {  /* added by tools/serve.py: reload after each rebuild, show a failed one */
  let seen = null, box = null;
  const check = async () => {
    try {
      const r = await fetch("/__live", { cache: "no-store" }), version = r.headers.get("X-Version"), error = await r.text();
      if (error) {
        if (!box) { box = document.createElement("pre"); box.style.cssText = "position:fixed;inset:auto 0 0;z-index:9999;max-height:60vh;overflow:auto;margin:0;padding:20px;background:#000;color:#fff;border-top:4px solid #f45058;font:13px/1.5 ui-monospace,monospace;white-space:pre-wrap"; document.body.append(box); }
        box.textContent = "The site did not build:\\n\\n" + error;
      } else if (box) { box.remove(); box = null; }
      if (seen !== null && seen !== version && !error) return location.reload();
      if (!error) seen = version;
    } catch {}  /* the server is stopped or restarting */
    setTimeout(check, document.hidden ? 2000 : 400);
  };
  check();
})();
</script>"""


def snapshot():
    out = {}
    for top in WATCHED:
        for folder, dirs, files in os.walk(top):
            dirs[:] = [d for d in dirs if not d.startswith((".", "__"))]
            for f in files:
                if not f.startswith(".") and not f.endswith(("~", ".swp", ".tmp")):
                    try:
                        s = os.stat(os.path.join(folder, f))
                        out[os.path.join(folder, f)] = (s.st_mtime_ns, s.st_size)
                    except FileNotFoundError:  # replaced while we looked
                        pass
    return out


def build(first=False):
    start = time.time()
    r = subprocess.run([sys.executable, str(ROOT / "tools/build.py")], cwd=ROOT, capture_output=True, text=True,
                       env={**os.environ, **({} if first else {"HIBANA_SITE_REUSE": "1"})})
    STATE["error"] = (r.stderr.strip() or "unknown error") if r.returncode else ""
    if not r.returncode:
        STATE["version"] = f"{time.time()}"
    print(time.strftime("%H:%M:%S"), f"build failed\n{STATE['error']}" if r.returncode else f"built in {time.time() - start:.1f}s", flush=True)


def watch(old):
    while True:
        time.sleep(0.25)
        new = snapshot()
        if new != old:
            names = sorted({os.path.relpath(p, ROOT) for p in old.keys() | new.keys() if old.get(p) != new.get(p)})
            print(time.strftime("%H:%M:%S"), "changed:", ", ".join(names[:4]) + (f" and {len(names) - 4} more" if len(names) > 4 else ""), flush=True)
            old = new  # a save during the build starts another one
            build()


class Handler(http.server.SimpleHTTPRequestHandler):
    def translate_path(self, path):
        self.directory = str(ROOT / "site")
        found = super().translate_path(path)
        if not os.path.exists(found):
            self.directory = str(ROOT / "dist")
            other = super().translate_path(path)
            found = other if os.path.exists(other) else found
        return found

    def do_GET(self):
        if self.path == "/__live":
            return self.reply(STATE["error"].encode(), "text/plain; charset=utf-8")
        path = self.translate_path(self.path)
        if os.path.isdir(path) and self.path.split("?")[0].endswith("/"):
            path = os.path.join(path, "index.html")
        if path.endswith(".html") and os.path.isfile(path):
            return self.reply(Path(path).read_bytes().replace(b"</body>", SCRIPT + b"\n</body>"), "text/html; charset=utf-8")
        super().do_GET()

    def reply(self, body, kind):
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Version", STATE["version"])
        self.end_headers()
        self.wfile.write(body)

    def end_headers(self):
        # fonts are kept, as on the real site, so changing pages here looks the way it will there
        self.send_header("Cache-Control", "max-age=3600" if self.path.endswith(".woff2") else "no-store")
        super().end_headers()

    def log_message(self, *args):
        pass


class Server(http.server.ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        if not isinstance(sys.exc_info()[1], ConnectionError):  # a page that closed mid-request is not news
            super().handle_error(request, client_address)


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8010
    try:
        server = Server(("127.0.0.1", port), Handler)
    except OSError:
        sys.exit(f"port {port} is taken; stop the other preview or pass another port: python3 tools/serve.py {port + 1}")
    files = snapshot()
    build(first=True)
    threading.Thread(target=watch, args=(files,), daemon=True).start()
    print(f"http://localhost:{port} reloads when you save. Ctrl-C stops it.", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print()
