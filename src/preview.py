"""Make a self-contained play.html next to a song's .sm file: plays the song, scrolls the arrows, and lets you play
with the arrow keys (or D F J K). Before the first key press it plays itself. Two optional clicks let you check sync by
ear: one on every beat line (is the tempo grid on the music?) and one on every step (are the steps on the music?).

  python src/preview.py songs/SomeSong        (or several folders)

The page reads the chart back through the standard `simfile` library, i.e. it shows what StepMania would see in the file,
not what the generator meant to write.
"""
import json, pathlib, sys
import simfile
from simfile.notes import NoteData, NoteType
from simfile.timing import TimingData
from simfile.timing.engine import TimingEngine

PAGE = r"""<!doctype html><meta charset="utf-8"><title>__TITLE__</title>
<style>
 body{margin:0;background:#101218;color:#e8e8ee;font:15px/1.4 system-ui,sans-serif;display:flex;flex-direction:column;align-items:center}
 h1{font-size:18px;margin:14px 0 2px} .sub{color:#9aa0b0;margin-bottom:8px;text-align:center}
 .row{display:flex;gap:12px;flex-wrap:wrap;justify-content:center;align-items:center;margin:6px 0;max-width:640px}
 button{background:#232733;color:#e8e8ee;border:1px solid #3a4052;border-radius:6px;padding:6px 12px;font:inherit;cursor:pointer}
 button.on{background:#3b6cf6;border-color:#3b6cf6} canvas{background:#0a0b10;border-radius:8px;margin:8px 0}
 audio{width:min(560px,94vw)} label{color:#9aa0b0} a{color:#7aa7ff} kbd{background:#232733;border:1px solid #3a4052;border-radius:4px;padding:1px 6px}
</style>
<h1>__TITLE__</h1><div class="sub" id="sub"></div>
<div class="row" id="diffs"></div>
<canvas id="c" width="360" height="600"></canvas>
<audio id="a" src="__MUSIC__" controls preload="auto"></audio>
<div class="row"><span>Play: <kbd>←</kbd> <kbd>↓</kbd> <kbd>↑</kbd> <kbd>→</kbd> or <kbd>D</kbd> <kbd>F</kbd> <kbd>J</kbd> <kbd>K</kbd> · <kbd>Space</kbd> start/pause · <kbd>R</kbd> restart</span></div>
<div class="row"><label><input type="checkbox" id="tick" checked> click on every step</label>
 <label><input type="checkbox" id="beat"> click on every beat (sync check)</label></div>
<div class="row"><label>scroll speed <input type="range" id="speed" min="200" max="1000" value="520"></label>
 <label title="Raise this if hits that feel on time are judged early (Bluetooth speakers add delay)">audio delay <input type="range" id="delay" min="-100" max="300" value="0"> <span id="delayv">0</span> ms</label></div>
<div class="row"><a href="../index.html">← all songs</a></div>
<script>
const D = __DATA__;
const cv = document.getElementById('c'), g = cv.getContext('2d'), au = document.getElementById('a');
const COLS = [60, 140, 220, 300], ROT = [Math.PI/2, 0, Math.PI, -Math.PI/2], Y0 = 70;   // Left, Down, Up, Right
const COLOR = q => q==4 ? '#ff4d5e' : q==8 ? '#4d8dff' : q==16 ? '#ffd23f' : '#3fdc7a';     // quarter, 8th, 16th, other
const KEYS = {ArrowLeft:0, ArrowDown:1, ArrowUp:2, ArrowRight:3, KeyD:0, KeyF:1, KeyJ:2, KeyK:3};
// timing windows in seconds, as in the arcade game: name, colour, points
const WINS = [[0.0225,'MARVELOUS','#7df9ff',3],[0.045,'PERFECT','#ffe066',3],[0.09,'GREAT','#6dff8a',2],[0.135,'GOOD','#7aa7ff',1],[0.18,'ALMOST','#ff9de1',0]];
let cur = D.charts[Math.min(1, D.charts.length-1)], ac = null, tickNext = 0, beatNext = 0, lastT = 0;
let st, p0, holds, down = [0,0,0,0], playing, combo, maxCombo, counts, pts, judged, flash, done;
const el = id => document.getElementById(id);
try { for (const k of ['speed','delay']) if (localStorage['ddr_'+k]) el(k).value = localStorage['ddr_'+k]; } catch(e) {}
for (const k of ['speed','delay']) el(k).oninput = () => { try { localStorage['ddr_'+k] = el(k).value; } catch(e) {} el('delayv').textContent = el('delay').value; };
el('delayv').textContent = el('delay').value;
function reset(){ const t = au.currentTime; st = cur.notes.map(n => n[0] < t - 0.2 ? 3 : 0); p0 = cur.notes.findIndex(n => n[0] >= t - 0.2); if (p0 < 0) p0 = cur.notes.length;
  holds = []; playing = false; combo = 0; maxCombo = 0; counts = {MARVELOUS:0,PERFECT:0,GREAT:0,GOOD:0,ALMOST:0,MISS:0,OK:0,NG:0}; pts = 0; judged = 0; flash = null; done = false;
  tickNext = p0; beatNext = D.beats.findIndex(b => b[0] >= t); if (beatNext < 0) beatNext = D.beats.length; }
const diffs = el('diffs');
function pick(ch){ cur = ch; [...diffs.children].forEach(b => b.classList.toggle('on', b.dataset.n == ch.name)); reset();
  el('sub').textContent = `${D.artist ? D.artist + ' · ' : ''}${D.bpm} · ${ch.name} level ${ch.meter} · ${ch.notes.length} arrows`; }
D.charts.forEach(ch => { const b = document.createElement('button'); b.textContent = `${ch.name} ${ch.meter}`; b.dataset.n = ch.name; b.onclick = () => { pick(ch); b.blur(); }; diffs.appendChild(b); });
pick(cur);
au.addEventListener('seeked', reset); au.addEventListener('ended', () => { done = true; });
au.addEventListener('play', () => { ac = ac || new AudioContext(); ac.resume(); });
// a steadier clock than audio.currentTime alone, which advances in small jumps
let aT = 0, aW = 0;
function clock(){ const w = performance.now()/1000, ct = au.currentTime; if (au.paused) { aT = ct; aW = w; return ct; }
  let est = aT + (w - aW) * au.playbackRate; if (Math.abs(est - ct) > 0.06) { aT = ct; aW = w; return ct; } aT += (ct - est) * 0.03; return est; }
function judge(name, color, points, keepsCombo){ counts[name]++; flash = {name, color, t: performance.now()};
  if (name == 'OK' || name == 'NG') return; judged++; pts += points;
  if (keepsCombo) { combo++; maxCombo = Math.max(maxCombo, combo); } else combo = 0; }
function hit(c, t){ const N = cur.notes; let best = -1, bd = 1e9;
  for (let i = p0; i < N.length && N[i][0] < t + 0.2; i++) if (st[i] === 0 && N[i][1] === c){ const d = Math.abs(N[i][0] - t); if (d < bd){ bd = d; best = i; } }
  if (best < 0 || bd > 0.18) return;
  const w = WINS.find(x => bd <= x[0]); st[best] = 1; judge(w[1], w[2], w[3], w[3] >= 2);
  if (N[best][3] > N[best][0]) holds.push({i: best, c, end: N[best][3], let: null}); }
addEventListener('keydown', e => {
  if (e.code == 'Space'){ e.preventDefault(); au.paused ? au.play() : au.pause(); return; }
  if (e.code == 'KeyR'){ au.currentTime = 0; reset(); return; }
  const c = KEYS[e.code]; if (c === undefined) return; e.preventDefault(); if (e.repeat) return;
  down[c] = 1; if (au.paused) return; playing = true; hit(c, clock() - el('delay').value/1000); });
addEventListener('keyup', e => { const c = KEYS[e.code]; if (c !== undefined) down[c] = 0; });
function arrow(x, y, rot, fill, stroke){ g.save(); g.translate(x, y); g.rotate(rot); g.beginPath();
  g.moveTo(0, 26); g.lineTo(-24, 0); g.lineTo(-10, 0); g.lineTo(-10, -24); g.lineTo(10, -24); g.lineTo(10, 0); g.lineTo(24, 0); g.closePath();
  if (fill){ g.fillStyle = fill; g.fill(); } g.lineWidth = 3; g.strokeStyle = stroke; g.stroke(); g.restore(); }
function blip(when, hz, vol){ const o = ac.createOscillator(), v = ac.createGain(); o.frequency.value = hz; v.gain.setValueAtTime(vol, when);
  v.gain.exponentialRampToValueAtTime(0.001, when + 0.04); o.connect(v).connect(ac.destination); o.start(when); o.stop(when + 0.05); }
function text(s, y, size, color){ g.font = `700 ${size}px system-ui`; g.textAlign = 'center'; g.fillStyle = color; g.fillText(s, 180, y); }
function frame(){
  const raw = clock(), t = raw - el('delay').value/1000, sp = +el('speed').value, N = cur.notes, B = D.beats;
  if (raw < lastT - 0.05) reset(); lastT = raw;
  if (ac && !au.paused){
    while (tickNext < N.length && N[tickNext][0] < raw + 0.12){ if (el('tick').checked && N[tickNext][0] >= raw - 0.02) blip(ac.currentTime + Math.max(0, N[tickNext][0] - raw), 1500, 0.22); tickNext++; }
    while (beatNext < B.length && B[beatNext][0] < raw + 0.12){ if (el('beat').checked && B[beatNext][0] >= raw - 0.02) blip(ac.currentTime + Math.max(0, B[beatNext][0] - raw), B[beatNext][1] ? 880 : 590, 0.3); beatNext++; } }
  while (p0 < N.length && N[p0][0] < t - 0.18){ if (playing && st[p0] === 0){ st[p0] = 2; judge('MISS', '#ff5a5a', 0, false); } p0++; }
  for (let k = holds.length - 1; k >= 0; k--){ const h = holds[k];
    if (t >= h.end - 0.1){ judge('OK', '#6dff8a'); holds.splice(k, 1); }
    else if (!down[h.c]){ h.let = h.let ?? t; if (t - h.let > 0.25){ st[h.i] = 2; judge('NG', '#ff5a5a'); holds.splice(k, 1); } } else h.let = null; }
  g.clearRect(0, 0, cv.width, cv.height);
  let beatGlow = 0;
  for (const b of B){ const y = Y0 + (b[0] - t) * sp; if (b[0] <= t && t - b[0] < 0.07) beatGlow = b[1] ? 2 : 1;
    if (y > 0 && y < cv.height){ g.fillStyle = b[1] ? '#4a5268' : '#232836'; g.fillRect(20, y - 1, 320, b[1] ? 2 : 1); } }
  if (beatGlow){ g.fillStyle = beatGlow == 2 ? 'rgba(255,255,255,.16)' : 'rgba(255,255,255,.07)'; g.fillRect(20, Y0 - 32, 320, 64); }
  const glow = [0, 0, 0, 0];
  for (let i = Math.max(0, p0 - 40); i < N.length; i++){ const n = N[i], y = Y0 + (n[0] - t) * sp, ye = Y0 + (n[3] - t) * sp;
    if (y > cv.height + 40) break;
    if (!playing){ if (n[0] <= t && t - n[0] < 0.1) glow[n[1]] = 1; if (n[3] > n[0] && n[0] <= t && t <= n[3]) glow[n[1]] = 1; }
    if (ye < -40) continue;
    const held = st[i] === 1 && holds.some(h => h.i === i), gone = playing ? (st[i] === 1 && !held) : (y < Y0 - 2 && !(n[3] > n[0] && ye > Y0));
    if (gone) continue;
    if (n[3] > n[0]){ g.fillStyle = st[i] === 2 ? '#33404a' : held ? '#58e0a0' : '#2f9e6a'; const top = (held || !playing) ? Math.max(y, Y0) : y; if (ye > top) g.fillRect(COLS[n[1]] - 14, top, 28, ye - top); }
    if (held) { glow[n[1]] = 1; continue; }
    if (playing ? true : y >= Y0 - 2) arrow(COLS[n[1]], y, ROT[n[1]], st[i] === 2 ? '#3a3f4d' : COLOR(n[2]), '#0a0b10'); }
  for (let c = 0; c < 4; c++) arrow(COLS[c], Y0, ROT[c], (down[c] || glow[c]) ? '#ffffff' : null, '#8088a0');
  if (flash && performance.now() - flash.t < 500) text(flash.name, 250, 30, flash.color);
  if (playing){ if (combo > 3) text(combo + ' combo', 285, 20, '#e8e8ee');
    g.textAlign = 'left'; g.font = '13px system-ui'; g.fillStyle = '#9aa0b0'; g.fillText(judged ? (100 * pts / (3 * judged)).toFixed(1) + '%' : '', 12, 20); }
  else if (!au.paused) text('press an arrow key to play', 590, 13, '#6a7186');
  else text('Space to start', 320, 18, '#6a7186');
  if (done && playing){ g.fillStyle = 'rgba(10,11,16,.88)'; g.fillRect(30, 150, 300, 330);
    const total = N.filter((n, i) => st[i] !== 3).length;
    text((100 * pts / (3 * Math.max(total, 1))).toFixed(1) + '%', 205, 44, '#ffffff'); text('max combo ' + maxCombo, 240, 16, '#9aa0b0');
    ['MARVELOUS','PERFECT','GREAT','GOOD','ALMOST','MISS'].forEach((k, j) => text(k + '  ' + counts[k], 280 + 26 * j, 16, k == 'MISS' ? '#ff5a5a' : '#e8e8ee'));
    text('holds kept ' + counts.OK + ' / ' + (counts.OK + counts.NG), 446, 14, '#9aa0b0'); }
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
    return {"title": sf.title, "artist": sf.artist, "music": sf.music, "bpm": bpm_txt, "charts": charts, "beats": [b for b in beats if b[0] <= last]}


def write(folder):
    folder = pathlib.Path(folder)
    sm = next(folder.glob("*.sm"))
    d = chart_json(sm)
    html = PAGE.replace("__TITLE__", d["title"]).replace("__MUSIC__", d["music"]).replace("__DATA__", json.dumps(d, separators=(",", ":")))
    (folder / "play.html").write_text(html)
    return folder / "play.html"


if __name__ == "__main__":
    for f in sys.argv[1:]:
        print(write(f))
