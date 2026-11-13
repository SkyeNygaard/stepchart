"""Generate charts for every audio file in a folder and write songs/index.html linking to each preview.

  python src/demo.py data/demo_audio "Kevin MacLeod"
"""
import html, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import torch
from place import load_model as load_placer
from arrows import load_model as load_arrows
from generate import make

if __name__ == "__main__":
    folder, artist = pathlib.Path(sys.argv[1]), sys.argv[2] if len(sys.argv) > 2 else "Unknown artist"
    meta = json.load(open("runs/meta.json"))
    dev = torch.device("mps" if torch.backends.mps.is_available() else "cpu")
    models = (load_placer(meta["placer"], dev)[0], load_arrows(meta["arrows"], dev))
    rows = []
    for f in sorted(p for p in folder.iterdir() if p.suffix.lower() in (".mp3", ".ogg", ".wav", ".flac", ".m4a")):
        info = make(f, artist=artist, meta=meta, models=models, dev=dev)
        rows.append(info)
        print(f.stem, "|", f"{info['bpm']:g} BPM", "steady" if info["steady"] else "wandering tempo", "|",
              " ".join(f"{c['difficulty'][:3]} {c['level']} ({c['steps']} steps, sync {c['sync_shift_ms']:+d} ms)" for c in info["charts"]), flush=True)
    json.dump(rows, open("songs/demo_summary.json", "w"), indent=1)
    tr = "".join(
        f"<tr><td><a href='{html.escape(pathlib.Path(r['folder']).name)}/preview.html'>{html.escape(pathlib.Path(r['folder']).name)}</a></td>"
        f"<td>{r['bpm']:g} BPM{'' if r['steady'] else ' (tempo wanders)'}</td><td>{r['seconds'] / 60:.1f} min</td>"
        f"<td>{' · '.join(str(c['level']) for c in r['charts'])}</td><td>{' · '.join(str(c['steps']) for c in r['charts'])}</td></tr>" for r in rows)
    pathlib.Path("songs/index.html").write_text(
        "<!doctype html><meta charset='utf-8'><title>Generated charts</title><style>body{font:16px/1.5 system-ui;background:#101218;color:#e8e8ee;"
        "max-width:860px;margin:40px auto;padding:0 16px}a{color:#7aa7ff}td,th{padding:6px 14px 6px 0;text-align:left;border-bottom:1px solid #2a2f3c}"
        "p{color:#9aa0b0}</style><h1>Generated charts</h1><p>Each link plays the song with its machine-made chart. Pick a difficulty at the top; "
        "the click on every step lets you hear whether the steps are on the music. Each song folder also holds the .sm file and audio for StepMania.</p>"
        f"<table><tr><th>song</th><th>tempo found</th><th>length</th><th>levels (Beginner → Challenge)</th><th>steps</th></tr>{tr}</table>"
        f"<p>Music: {html.escape(artist)}.</p>")
    print("wrote songs/index.html")
