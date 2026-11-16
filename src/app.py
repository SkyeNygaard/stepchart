"""The local app: a page that lists your songs, plays them as a game, and takes new songs by drag and drop.

  .venv/bin/python src/app.py            then open http://localhost:8811
  .venv/bin/python src/app.py --device mps   (faster; only when no training job is using the GPU)

Runs on this computer only (it listens on 127.0.0.1). Dropped files are saved under songs/_uploads/ and the generated
song folder (chart, audio, play page) goes to songs/<title>/. Ratings given on a play page are appended to
songs/ratings.jsonl (song, level, rating, tags, note, and how the play went). Standard library only - no web framework.
"""
import argparse, http.server, json, os, pathlib, re, sys, threading, time, urllib.parse
ROOT = pathlib.Path(__file__).resolve().parent.parent
os.chdir(ROOT)
sys.path.insert(0, str(ROOT / "src"))
from library import index_html, write_index, AUDIO

LOCK = threading.Lock()                     # one song at a time
STATE = {}


def models():
    """Loaded on first use, so the page itself comes up instantly."""
    if "models" not in STATE:
        import torch
        from generate import load_placer
        from arrows import load_model as load_arrows
        meta = json.load(open("runs/meta.json"))
        dev = torch.device(STATE["device"])
        STATE.update(meta=meta, dev=dev, models=(load_placer(meta["placer"], dev)[0], load_arrows(meta["arrows"], dev)))
    return STATE["meta"], STATE["models"], STATE["dev"]


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(ROOT / "songs"), **k)

    def log_message(self, *a):
        pass

    def reply(self, code, body, ctype="application/json"):
        body = body if isinstance(body, bytes) else body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(body))); self.send_header("Cache-Control", "no-store")
        self.end_headers(); self.wfile.write(body)

    def do_GET(self):
        path = urllib.parse.urlparse(self.path).path
        if path in ("/", "/index.html"):
            return self.reply(200, index_html(), "text/html; charset=utf-8")
        f = pathlib.Path(self.translate_path(self.path))
        rng = re.match(r"bytes=(\d*)-(\d*)", self.headers.get("Range", ""))
        if not (rng and f.is_file()):
            return super().do_GET()
        # browsers need byte ranges to seek inside audio; the standard handler does not offer them
        size = f.stat().st_size
        a = int(rng.group(1)) if rng.group(1) else max(size - int(rng.group(2) or 0), 0)
        b = min(int(rng.group(2)), size - 1) if rng.group(1) and rng.group(2) else size - 1
        if a > b:
            return self.send_error(416)
        self.send_response(206)
        self.send_header("Content-Type", self.guess_type(str(f))); self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Range", f"bytes {a}-{b}/{size}"); self.send_header("Content-Length", str(b - a + 1))
        self.end_headers()
        with open(f, "rb") as fh:
            fh.seek(a); left = b - a + 1
            while left > 0:
                chunk = fh.read(min(1 << 16, left))
                if not chunk:
                    break
                try:
                    self.wfile.write(chunk)
                except (BrokenPipeError, ConnectionResetError):
                    return
                left -= len(chunk)

    def do_POST(self):
        route = urllib.parse.urlparse(self.path).path
        if route == "/rate":                                   # a rating from the play page: one line in songs/ratings.jsonl
            try:
                body = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length", 0)), 20000)))
                body["when"] = time.strftime("%Y-%m-%d %H:%M:%S")
                info = ROOT / "songs" / pathlib.PurePosixPath(str(body.get("song", ""))).name / "info.json"
                if info.exists():                               # which models wrote the chart being rated
                    body["models"] = json.loads(info.read_text()).get("models")
                with LOCK, open(ROOT / "songs" / "ratings.jsonl", "a") as fh:
                    fh.write(json.dumps(body) + "\n")
                return self.reply(200, "{}")
            except Exception as e:
                return self.reply(400, json.dumps({"error": repr(e)[:200]}))
        if route != "/add":
            return self.send_error(404)
        name = pathlib.PurePosixPath(urllib.parse.unquote(self.headers.get("X-Filename", "song")).replace("\\", "/")).name
        name = re.sub(r"[^\w .,'()&!+\[\]-]", "_", name).strip(". ") or "song"
        size = int(self.headers.get("Content-Length", 0))
        if pathlib.Path(name).suffix.lower() not in AUDIO:
            self.rfile.read(size)
            return self.reply(200, json.dumps({"error": "not an audio file I can read (mp3, m4a, flac, wav, ogg)"}))
        if size > 300e6:
            return self.reply(200, json.dumps({"error": "file is larger than 300 MB"}))
        up = ROOT / "songs" / "_uploads"; up.mkdir(parents=True, exist_ok=True)
        with open(up / name, "wb") as fh:
            left = size
            while left > 0:
                chunk = self.rfile.read(min(1 << 20, left))
                if not chunk:
                    break
                fh.write(chunk); left -= len(chunk)
        try:
            with LOCK:
                from generate import make
                meta, mods, dev = models()
                want = self.headers.get("X-Rhythm", "bars")         # which rhythm model: "bars", "steps" or "both" (the page's choice)
                for r in (["steps", "bars"] if want == "both" else [want if want in ("bars", "steps") else "bars"]):
                    info = make(up / name, meta=meta, models=mods, dev=dev, rhythm=r)
                write_index()
            self.reply(200, json.dumps({"title": info["title"], "play": "/" + urllib.parse.quote(pathlib.Path(info["folder"]).name) + "/play.html"}))
        except Exception as e:
            self.reply(200, json.dumps({"error": f"could not make a chart: {e!r}"[:300]}))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8811)
    ap.add_argument("--device", default="cpu", help="cpu (default, safe while a training job owns the GPU) or mps")
    a = ap.parse_args()
    STATE["device"] = a.device
    (ROOT / "songs").mkdir(exist_ok=True)
    print(f"Song to dance chart: http://localhost:{a.port}   (charts are written on the {a.device})", flush=True)
    http.server.ThreadingHTTPServer(("127.0.0.1", a.port), Handler).serve_forever()
