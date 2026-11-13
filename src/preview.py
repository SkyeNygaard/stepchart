"""Make a self-contained preview.html next to a song's .sm file: plays the song and scrolls the arrows, with an optional
click on every step so you can hear whether the chart is on the music.

  python src/preview.py songs/SomeSong        (or several folders)

The page reads the chart back through the standard `simfile` library, i.e. it shows what StepMania would see in the file,
not what the generator meant to write.
"""
import json, pathlib, sys
import simfile
from simfile.notes import NoteData, NoteType
from simfile.timing import TimingData
from simfile.timing.engine import TimingEngine

PAGE = r"""<!doctype html><meta charset="utf-8"><title>__TITLE__ – chart preview</title>
<style>
 body{margin:0;background:#101218;color:#e8e8ee;font:15px/1.4 system-ui,sans-serif;display:flex;flex-direction:column;align-items:center}
 h1{font-size:18px;margin:14px 0 2px} .sub{color:#9aa0b0;margin-bottom:8px;text-align:center}
 .row{display:flex;gap:8px;flex-wrap:wrap;justify-content:center;align-items:center;margin:6px 0}
 button{background:#232733;color:#e8e8ee;border:1px solid #3a4052;border-radius:6px;padding:6px 12px;font:inherit;cursor:pointer}
 button.on{background:#3b6cf6;border-color:#3b6cf6} canvas{background:#0a0b10;border-radius:8px;margin:8px 0}
 audio{width:min(560px,94vw)} label{color:#9aa0b0}
</style>
<h1>__TITLE__</h1><div class="sub" id="sub"></div>
<div class="row" id="diffs"></div>
<canvas id="c" width="360" height="560"></canvas>
<audio id="a" src="__MUSIC__" controls preload="auto"></audio>
<div class="row"><label><input type="checkbox" id="tick" checked> click on every step</label>
 <label>scroll speed <input type="range" id="speed" min="200" max="900" value="480"></label></div>
<script>
const D = __DATA__;
const cv = document.getElementById('c'), g = cv.getContext('2d'), au = document.getElementById('a');
const COLS = [60, 140, 220, 300], ROT = [Math.PI/2, 0, Math.PI, -Math.PI/2], Y0 = 70;   // Left, Down, Up, Right
const COLOR = q => q==4 ? '#ff4d5e' : q==8 ? '#4d8dff' : q==16 ? '#ffd23f' : '#3fdc7a';     // quarter, 8th, 16th, other
let cur = D.charts[Math.min(3, D.charts.length-1)], ac = null, next = 0, lastT = 0;
const diffs = document.getElementById('diffs');
function pick(ch){ cur = ch; next = 0; [...diffs.children].forEach(b => b.classList.toggle('on', b.textContent.startsWith(ch.name)));
  document.getElementById('sub').textContent = `${D.bpm} · ${ch.name} level ${ch.meter} · ${ch.notes.length} steps`; }
D.charts.forEach(ch => { const b = document.createElement('button'); b.textContent = `${ch.name} ${ch.meter}`; b.onclick = () => pick(ch); diffs.appendChild(b); });
pick(cur);
function arrow(x, y, rot, fill, stroke){ g.save(); g.translate(x, y); g.rotate(rot); g.beginPath();
  g.moveTo(0, 26); g.lineTo(-24, 0); g.lineTo(-10, 0); g.lineTo(-10, -24); g.lineTo(10, -24); g.lineTo(10, 0); g.lineTo(24, 0); g.closePath();
  if (fill){ g.fillStyle = fill; g.fill(); } g.lineWidth = 3; g.strokeStyle = stroke; g.stroke(); g.restore(); }
function blip(when){ const o = ac.createOscillator(), v = ac.createGain(); o.frequency.value = 1500; v.gain.setValueAtTime(0.25, when);
  v.gain.exponentialRampToValueAtTime(0.001, when + 0.04); o.connect(v).connect(ac.destination); o.start(when); o.stop(when + 0.05); }
au.addEventListener('play', () => { ac = ac || new AudioContext(); ac.resume(); });
function frame(){
  const t = au.currentTime, sp = +document.getElementById('speed').value, N = cur.notes;
  if (t < lastT - 0.05 || t > lastT + 0.5) next = N.findIndex(n => n[0] >= t) < 0 ? N.length : N.findIndex(n => n[0] >= t);   // seek
  lastT = t;
  if (ac && !au.paused && document.getElementById('tick').checked)
    while (next < N.length && N[next][0] < t + 0.12){ if (N[next][0] >= t - 0.02) blip(ac.currentTime + Math.max(0, N[next][0] - t)); next++; }
  g.clearRect(0, 0, cv.width, cv.height);
  for (const b of D.beats){ const y = Y0 + (b[0] - t) * sp; if (y > 0 && y < cv.height){ g.fillStyle = b[1] ? '#3a4052' : '#1c1f2a'; g.fillRect(20, y - 1, 320, b[1] ? 2 : 1); } }
  const hit = [0, 0, 0, 0];
  for (const n of N){ const y = Y0 + (n[0] - t) * sp, ye = Y0 + (n[3] - t) * sp;
    if (n[0] <= t && t - n[0] < 0.1) hit[n[1]] = 1; if (n[3] > n[0] && n[0] <= t && t <= n[3]) hit[n[1]] = 1;
    if (ye < -40 || y > cv.height + 40) continue;
    if (n[3] > n[0]){ g.fillStyle = '#2f9e6a'; const top = Math.max(y, Y0); if (ye > top) g.fillRect(COLS[n[1]] - 14, top, 28, ye - top); }
    if (y >= Y0 - 2) arrow(COLS[n[1]], y, ROT[n[1]], COLOR(n[2]), '#0a0b10'); }
  for (let c = 0; c < 4; c++) arrow(COLS[c], Y0, ROT[c], hit[c] ? '#ffffff' : null, '#8088a0');
  requestAnimationFrame(frame);
}
frame();
</script>"""


def chart_json(sm_path):
    sf = simfile.open(str(sm_path))
    charts, beats, bpm_txt = [], [], ""
    for ch in sf.charts:
        if (ch.stepstype or "").strip() != "dance-single":
            continue
        eng = TimingEngine(TimingData(sf, ch))
        if not beats:
            bpms = [float(v) for _, v in TimingData(sf, ch).bpms]
            bpm_txt = f"{bpms[0]:.4g} BPM" if len(bpms) == 1 else f"{min(bpms):.0f}–{max(bpms):.0f} BPM (tempo follows the song)"
            b = 0
            while float(eng.time_at(b)) < 1200 and b < 4000:
                beats.append([round(float(eng.time_at(b)), 3), int(b % 4 == 0)]); b += 1
        notes, open_holds = [], {}
        for n in NoteData(ch):
            t = round(float(eng.time_at(n.beat)), 4)
            frac = float(n.beat) % 1
            q = 4 if frac < 1e-3 else 8 if abs(frac - 0.5) < 1e-3 else 16 if abs(frac % 0.25) < 1e-3 else 12
            if n.note_type == NoteType.TAP:
                notes.append([t, n.column, q, t])
            elif n.note_type in (NoteType.HOLD_HEAD, NoteType.ROLL_HEAD):
                open_holds[n.column] = len(notes); notes.append([t, n.column, q, t])
            elif n.note_type == NoteType.TAIL and n.column in open_holds:
                notes[open_holds.pop(n.column)][3] = t
        charts.append({"name": ch.difficulty, "meter": int(ch.meter), "notes": notes})
    last = max((n[3] for c in charts for n in c["notes"]), default=0) + 4
    return {"title": sf.title, "music": sf.music, "bpm": bpm_txt, "charts": charts, "beats": [b for b in beats if b[0] <= last]}


def write(folder):
    folder = pathlib.Path(folder)
    sm = next(folder.glob("*.sm"))
    d = chart_json(sm)
    html = PAGE.replace("__TITLE__", d["title"]).replace("__MUSIC__", d["music"]).replace("__DATA__", json.dumps(d, separators=(",", ":")))
    (folder / "preview.html").write_text(html)
    return folder / "preview.html"


if __name__ == "__main__":
    for f in sys.argv[1:]:
        print(write(f))
