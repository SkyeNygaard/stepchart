"""Charts for many songs at once, and the songs/index.html page that lists everything generated so far.

  python src/library.py list.tsv            each line: path <TAB> title <TAB> artist   (title and artist may be empty)
  python src/library.py some/folder         every audio file under it, titles from the files' tags
  python src/library.py                     only rebuild songs/index.html
"""
import html, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))

AUDIO = {".mp3", ".ogg", ".wav", ".flac", ".m4a", ".aac", ".opus", ".aiff", ".wma"}
PAGE = """<!doctype html><meta charset='utf-8'><title>Song to dance chart</title>
<style>body{font:16px/1.5 system-ui;background:#101218;color:#e8e8ee;max-width:900px;margin:32px auto;padding:0 16px}a{color:#7aa7ff;text-decoration:none}
a:hover{text-decoration:underline}td,th{padding:6px 14px 6px 0;text-align:left;border-bottom:1px solid #2a2f3c;vertical-align:top}p,small{color:#9aa0b0}
#drop{border:2px dashed #3a4052;border-radius:12px;padding:28px;text-align:center;color:#9aa0b0;cursor:pointer;margin:18px 0}
#drop.over{border-color:#3b6cf6;color:#e8e8ee;background:#161a26}#status{min-height:1.5em;color:#ffd23f}</style>
<h1>Song → dance chart</h1>
<div id='drop'>Drop songs here (mp3, m4a, flac, wav, ogg) or click to choose.<br><small>Each takes a few minutes (the whole song is used as it is, and a chart is written for every level it can carry); then it opens ready to play.</small></div>
<p><label>Rhythm: <select id='rhythm'><option value='bars'>varied: one bar at a time, in a style drawn for the song</option><option value='steps'>steady: step by step, closer to what most charters would write</option><option value='both'>both versions, side by side</option></select></label></p>
<input id='pick' type='file' accept='audio/*' multiple hidden><div id='status'></div>
<p>Click a song to play it with the arrow keys. On the play page, “click on every beat” lets you hear whether the tempo grid is on the music.</p>
<table><tr><th>song</th><th>artist</th><th>tempo found</th><th>length</th><th>levels</th><th>charting style</th></tr>__ROWS__</table>
<script>
const drop = document.getElementById('drop'), pick = document.getElementById('pick'), status = document.getElementById('status');
if (!location.protocol.startsWith('http')) { drop.innerHTML = 'To add songs by dropping them here, start the app:<br><code>.venv/bin/python src/app.py</code> and open http://localhost:8811'; }
else {
  async function add(files){ let last = null;
    for (const f of files){ status.textContent = 'Listening to ' + f.name + ' and writing its charts…';
      const r = await fetch('/add', {method: 'POST', headers: {'X-Filename': encodeURIComponent(f.name), 'X-Rhythm': document.getElementById('rhythm').value}, body: f}); const j = await r.json();
      if (j.error){ status.textContent = f.name + ': ' + j.error; return; } last = j; }
    if (last) location.href = files.length == 1 ? last.play : '/'; }
  drop.onclick = () => pick.click(); pick.onchange = () => add([...pick.files]);
  drop.ondragover = e => { e.preventDefault(); drop.classList.add('over'); }; drop.ondragleave = () => drop.classList.remove('over');
  drop.ondrop = e => { e.preventDefault(); drop.classList.remove('over'); add([...e.dataTransfer.files]); };
}
</script>"""


STYLE = ["", "changeable", "steady and sparse", "lots of rests", "steady and busy", "sixteenth-heavy", "many rhythms, off-beats", "middle of the road", "outlier"]   # src/bars.py style codes


def index_html(songs="songs"):
    rows = []
    infos = sorted(((json.loads(f.read_text()), f) for f in pathlib.Path(songs).glob("*/info.json")),
                   key=lambda x: (x[0].get("artist", "").lower(), x[0].get("title", "").lower()))
    for r, f in infos:
        name = f.parent.name
        tempo = f"{r['bpm']:g} BPM" + ("" if r["steady"] else " (wanders)")
        lv = [c["level"] for c in r["charts"]]
        levels = f"{min(lv)} to {max(lv)} ({len(lv)} charts)" if len(lv) > 6 else " · ".join(map(str, lv))
        rows.append(f"<tr><td><a href='{html.escape(name, quote=True)}/play.html'>{html.escape(r.get('title', name))}</a></td><td>{html.escape(r.get('artist', ''))}</td>"
                    f"<td>{tempo}</td><td>{r['seconds'] / 60:.1f} min</td><td>{levels}</td><td>{STYLE[r['style_code']] if r.get('style_code') else 'steady (step by step)'}</td></tr>")
    return PAGE.replace("__ROWS__", "".join(rows))


def write_index(songs="songs"):
    pathlib.Path(songs, "index.html").write_text(index_html(songs))


if __name__ == "__main__":
    if len(sys.argv) > 1:
        import torch
        from arrows import load_model as load_arrows
        from generate import make, load_placer
        src = pathlib.Path(sys.argv[1])
        jobs = ([(p, None, None) for p in sorted(src.rglob("*")) if p.suffix.lower() in AUDIO] if src.is_dir() else
                [((l.split("\t") + ["", ""])[:3]) for l in src.read_text().splitlines() if l.strip()])
        meta = json.load(open("runs/meta.json"))
        dev = torch.device(sys.argv[2] if len(sys.argv) > 2 else "mps"); rhythm = sys.argv[3] if len(sys.argv) > 3 else None   # "steps": the step-by-step versions
        models = (load_placer(meta["placer"], dev)[0], load_arrows(meta["arrows"], dev))
        for path, title, artist in jobs:
            try:
                info = make(path, title=title or None, artist=artist or None, meta=meta, models=models, dev=dev, rhythm=rhythm)
                print(f"{info['title'][:34]:34s} | {info['bpm']:g} BPM {'steady' if info['steady'] else 'wanders'} | "
                      + " ".join(f"{c['difficulty'][:3]} {c['level']} ({c['steps']})" for c in info["charts"])
                      + f" | sync {info['charts'][-1]['sync_shift_ms']:+d} ms" if info["charts"] else " | no charts", flush=True)
            except Exception as e:
                print("FAILED", path, repr(e)[:200], flush=True)
    else:                                   # no arguments: refresh every play page (after the page design changes) and the index
        import preview
        for f in sorted(pathlib.Path("songs").glob("*/info.json")):
            preview.write(f.parent)
    write_index()
    print("wrote songs/index.html")
