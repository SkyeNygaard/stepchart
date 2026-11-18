"""Make a self-contained play.html next to a song's .sm file: plays the song, scrolls the arrows, and lets you play
with the arrow keys (or A S W D). A button lets it play itself instead. Two optional ticks let you check sync by ear:
one on every beat line (is the tempo grid on the music?) and one on every step (are the steps on the music?).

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
 body{margin:0;background:#0d0f14;color:#e8e8ee;font:15px/1.4 system-ui,sans-serif;display:flex;flex-direction:column;align-items:center}
 h1{font-size:19px;margin:14px 0 2px} .sub{color:#9aa0b0;margin-bottom:8px;text-align:center}
 .row{display:flex;gap:14px;flex-wrap:wrap;justify-content:center;align-items:center;margin:6px 0;max-width:680px} #diffs{gap:6px}
 button{background:#1e222d;color:#e8e8ee;border:1px solid #343a4a;border-radius:7px;padding:6px 13px;font:inherit;cursor:pointer}
 button.on{background:#3b6cf6;border-color:#3b6cf6} canvas{border-radius:10px;margin:8px 0;outline:none}
 #stars,#starlab{display:grid;grid-template-columns:repeat(5,44px)} #stars button{background:none;border:0;padding:0;font-size:32px;line-height:1.1;color:#343a4a}
 #stars:hover button,#stars button.on{color:#ffb020} #stars button:hover~button{color:#343a4a}
 #starlab{font-size:11px;color:#9aa0b0;white-space:nowrap;margin-top:-4px} #starlab span{text-align:center} #starlab span:first-child{text-align:left} #starlab span:nth-child(2){grid-column:3} #starlab span:nth-child(3){grid-column:5}
 audio{width:min(560px,94vw)} label{color:#9aa0b0} a{color:#7aa7ff} kbd{background:#1e222d;border:1px solid #343a4a;border-radius:4px;padding:1px 6px}
 details{color:#9aa0b0;max-width:640px} summary{cursor:pointer}
</style>
<h1>__TITLE__</h1><div class="sub" id="sub"></div>
<div class="row" id="diffs"></div>
<canvas id="c"></canvas>
<audio id="a" src="__MUSIC__" controls preload="auto"></audio>
<div class="row"><span><kbd>←</kbd><kbd>↓</kbd><kbd>↑</kbd><kbd>→</kbd> or <kbd>A</kbd><kbd>S</kbd><kbd>W</kbd><kbd>D</kbd> to step · <kbd>Space</kbd> start / pause · <kbd>R</kbd> restart</span>
 <button id="auto">watch it play itself</button></div>
<div class="row"><label>speed <input type="range" id="speed" min="250" max="1100" value="560"></label>
 <label title="If your hits are judged early or late even when they feel right (Bluetooth speakers add delay), move this">audio delay <input type="range" id="delay" min="-100" max="300" value="0"> <span id="delayv">0</span> ms</label></div>
<details><summary>Check the sync by ear</summary>
 <div class="row"><label><input type="checkbox" id="beat"> tick on every beat (is the tempo grid on the music?)</label>
 <label><input type="checkbox" id="tick"> tick on every step (are the steps on the music?)</label></div></details>
<div class="row" id="rate"><span style="color:#9aa0b0">How fun was this chart?</span>
 <div><div id="stars"><button data-r="1" aria-label="1 star: not for me">★</button><button data-r="2" aria-label="2 stars">★</button><button data-r="3" aria-label="3 stars: OK">★</button><button data-r="4" aria-label="4 stars">★</button><button data-r="5" aria-label="5 stars: fun">★</button></div><div id="starlab"><span>not for me</span><span>ok</span><span>fun</span></div></div></div>
<div class="row" id="tags" style="gap:8px"></div>
<div class="row"><input id="note" placeholder="anything else? (optional)" style="width:min(420px,80vw);background:#1e222d;color:#e8e8ee;border:1px solid #343a4a;border-radius:7px;padding:6px 10px;font:inherit">
 <button id="save">save</button> <span id="saved" style="color:#7dff9a;min-width:9em"></span></div>
<div class="row"><a href="../index.html">← all songs</a></div>
<script>
const D = __DATA__;
const W = 400, H = 640, cv = document.getElementById('c'), g = cv.getContext('2d'), au = document.getElementById('a');
const dpr = Math.max(1, window.devicePixelRatio || 1); cv.width = W * dpr; cv.height = H * dpr; cv.style.width = W + 'px'; cv.style.height = H + 'px'; g.scale(dpr, dpr);
const COLS = [80, 160, 240, 320], ROT = [Math.PI/2, 0, Math.PI, -Math.PI/2], Y0 = 92;       // Left, Down, Up, Right
const QCOL = {4: ['#ff6b7a','#d92743'], 8: ['#6aa5ff','#2a62e0'], 12: ['#c58bff','#8a3fe0'], 16: ['#ffe27a','#e0a514'], 24: ['#ff8fd8','#d63fa6'], 32: ['#ffb36b','#e0741f'], 48: ['#7ff0f0','#1fb3b3'], 64: ['#6bea9c','#1fa85a']};
const COLOR = q => QCOL[q] || ['#c8ccd6','#7a8090'];   // by note value, as StepMania's and ITG's note skins; 192nds grey
const KEYS = {ArrowLeft:0, ArrowDown:1, ArrowUp:2, ArrowRight:3, KeyA:0, KeyS:1, KeyW:2, KeyD:3};
// timing windows in seconds, as in the arcade game: name, colour, points
const WINS = [[0.0225,'MARVELOUS','#8ff7ff',3],[0.045,'PERFECT','#ffe680',3],[0.09,'GREAT','#7dff9a',2],[0.135,'GOOD','#8fb6ff',1],[0.18,'ALMOST','#ffa8e4',0]];
let cur = D.charts.reduce((a, b) => Math.abs(b.meter - 5) < Math.abs(a.meter - 5) ? b : a), ac = null, tickNext = 0, beatNext = 0, lastT = 0, auto = false;
let st, p0, holds, down = [0,0,0,0], pressedAt = [0,0,0,0], rings = [], playing, combo, maxCombo, counts, pts, judged, flash, done, errs;
const el = id => document.getElementById(id);
try { for (const k of ['speed','delay']) if (localStorage['ddr_'+k]) el(k).value = localStorage['ddr_'+k]; } catch(e) {}
for (const k of ['speed','delay']) el(k).oninput = () => { try { localStorage['ddr_'+k] = el(k).value; } catch(e) {} el('delayv').textContent = el('delay').value; };
el('delayv').textContent = el('delay').value;
el('auto').onclick = () => { auto = !auto; el('auto').classList.toggle('on', auto); el('auto').blur(); reset(); };
function reset(){ const t = au.currentTime; st = cur.notes.map(n => n[0] < t - 0.2 ? 3 : 0); p0 = cur.notes.findIndex(n => n[0] >= t - 0.2); if (p0 < 0) p0 = cur.notes.length;
  holds = []; rings = []; playing = false; combo = 0; maxCombo = 0; counts = {MARVELOUS:0,PERFECT:0,GREAT:0,GOOD:0,ALMOST:0,MISS:0,OK:0,NG:0}; pts = 0; judged = 0; flash = null; done = false; errs = [];
  tickNext = p0; beatNext = D.beats.findIndex(b => b[0] >= t); if (beatNext < 0) beatNext = D.beats.length; }
const diffs = el('diffs');
const many = D.charts.length > 6;       // one chart per level: show just the numbers
function pick(ch){ cur = ch; [...diffs.children].forEach((b, i) => b.classList.toggle('on', D.charts[i] === ch)); reset();
  el('sub').textContent = `${D.artist ? D.artist + ' · ' : ''}${D.bpm} · level ${ch.meter}${ch.name != 'Edit' ? ' (' + ch.name + ')' : ''} · ${ch.notes.length} arrows${ch.on != null ? ' · ' + Math.round(100 * ch.on) + '% on a sound' : ''}`; }
D.charts.forEach(ch => { const b = document.createElement('button'); b.textContent = many ? ch.meter : `${ch.name} ${ch.meter}`; b.title = ch.name == 'Edit' ? 'level ' + ch.meter : ch.name;
  if (ch.on != null && ch.on < 0.75){ b.style.borderStyle = 'dashed'; b.title += ' - a stretch for this song: under three quarters of its steps sit on a sound, the rest follow the beat'; }
  if (many) b.style.padding = '5px 9px'; b.onclick = () => { pick(ch); b.blur(); }; diffs.appendChild(b); });
pick(cur);
au.addEventListener('seeked', reset); au.addEventListener('ended', () => { done = true; });
au.addEventListener('play', () => { ac = ac || new AudioContext(); ac.resume(); });
// a steadier clock than audio.currentTime alone, which advances in small jumps
let aT = 0, aW = 0;
function clock(){ const w = performance.now()/1000, ct = au.currentTime; if (au.paused) { aT = ct; aW = w; return ct; }
  let est = aT + (w - aW) * au.playbackRate; if (Math.abs(est - ct) > 0.06) { aT = ct; aW = w; return ct; } aT += (ct - est) * 0.03; return est; }
function judge(name, color, points, keepsCombo, col){ counts[name]++; flash = {name, color, t: performance.now()};
  if (col !== undefined && name != 'MISS' && name != 'NG') rings.push({c: col, color, t: performance.now()});
  if (name == 'OK' || name == 'NG') return; judged++; pts += points;
  if (keepsCombo) { combo++; maxCombo = Math.max(maxCombo, combo); } else combo = 0; }
function hit(c, t){ const N = cur.notes; let best = -1, bd = 1e9;
  for (let i = p0; i < N.length && N[i][0] < t + 0.2; i++) if (st[i] === 0 && N[i][1] === c){ const d = Math.abs(N[i][0] - t); if (d < bd){ bd = d; best = i; } }
  if (best < 0 || bd > 0.18) return;
  const w = WINS.find(x => bd <= x[0]); st[best] = 1; errs.push(t - N[best][0]); judge(w[1], w[2], w[3], w[3] >= 2, c);
  if (N[best][3] > N[best][0]) holds.push({i: best, c, end: N[best][3], let: null}); }
addEventListener('keydown', e => {
  if (e.target.tagName == 'INPUT' && e.target.type != 'range' && e.target.type != 'checkbox') return;
  if (e.code == 'Space'){ e.preventDefault(); au.paused ? au.play() : au.pause(); return; }
  if (e.code == 'KeyR'){ au.currentTime = 0; reset(); return; }
  const c = KEYS[e.code]; if (c === undefined) return; e.preventDefault(); if (e.repeat) return;
  down[c] = 1; pressedAt[c] = performance.now(); if (au.paused || auto) return; playing = true; hit(c, clock() - el('delay').value/1000); });
addEventListener('keyup', e => { const c = KEYS[e.code]; if (c !== undefined) down[c] = 0; });
// rating: what you think of this chart at this level, 1 to 5 stars (a click on a star sends it), saved by the app to songs/ratings.jsonl
const TAGS = ['too sparse', 'too dense', 'off the beat', 'awkward arrows', 'repetitive', 'too many jumps', 'too many holds', 'great patterns'];
TAGS.forEach(t => { const b = document.createElement('button'); b.textContent = t; b.style.padding = '3px 9px'; b.style.fontSize = '13px'; b.onclick = () => { b.classList.toggle('on'); b.blur(); }; el('tags').appendChild(b); });
// a click on a star picks it; "save" sends stars, tags and note together (until 11-17 a star click sent at once, so a note typed after it was lost)
let stars = 0; const setStars = r => { stars = r; document.querySelectorAll('#stars button').forEach(x => x.classList.toggle('on', +x.dataset.r <= r)); };
document.querySelectorAll('#stars button').forEach(b => b.onclick = () => { b.blur(); setStars(+b.dataset.r); });
el('save').onclick = async () => { el('save').blur();
  if (!stars) { el('saved').textContent = 'pick 1 to 5 stars first'; return setTimeout(() => el('saved').textContent = '', 4000); }
  const total = cur.notes.filter((n, i) => st[i] !== 3).length;
  const body = {song: decodeURIComponent(location.pathname.split('/').slice(-2)[0]), title: D.title, artist: D.artist, level: cur.meter, difficulty: cur.name, rating: stars, scale: 5,
    tags: [...el('tags').children].filter(x => x.classList.contains('on')).map(x => x.textContent), note: el('note').value,
    played: playing ? {percent: judged ? +(100 * pts / (3 * judged)).toFixed(1) : null, judged, of: total, counts, heard_s: +au.currentTime.toFixed(0)} : null};
  try { const r = await fetch('/rate', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)}); if (!r.ok) throw 0;
    el('saved').textContent = `saved: ${stars} of 5, thank you`; [...el('tags').children].forEach(x => x.classList.remove('on')); el('note').value = ''; setStars(0); }
  catch (e) { el('saved').textContent = 'not saved: open this page through the app'; }
  setTimeout(() => el('saved').textContent = '', 4000); };
function shape(){ g.beginPath(); g.moveTo(0, 28); g.lineTo(-26, 2); g.lineTo(-11, 2); g.lineTo(-11, -26); g.lineTo(11, -26); g.lineTo(11, 2); g.lineTo(26, 2); g.closePath(); }
function arrow(x, y, rot, cols, alpha){ g.save(); g.translate(x, y); g.rotate(rot); g.globalAlpha = alpha; shape();
  const gr = g.createLinearGradient(0, -26, 0, 28); gr.addColorStop(0, cols[0]); gr.addColorStop(1, cols[1]); g.fillStyle = gr; g.fill();
  g.lineJoin = 'round'; g.lineWidth = 3.5; g.strokeStyle = '#0d0f14'; g.stroke(); g.lineWidth = 1.2; g.strokeStyle = 'rgba(255,255,255,.75)'; g.stroke(); g.restore(); }
function receptor(c, lit){ g.save(); g.translate(COLS[c], Y0); g.rotate(ROT[c]); const k = lit ? 0.93 : 1; g.scale(k, k); shape();
  g.fillStyle = lit ? 'rgba(255,255,255,.22)' : 'rgba(255,255,255,.04)'; g.fill(); g.lineJoin = 'round'; g.lineWidth = 2.5; g.strokeStyle = lit ? '#ffffff' : '#7c8499'; g.stroke(); g.restore(); }
function blip(when, hz, vol){ const o = ac.createOscillator(), v = ac.createGain(); o.frequency.value = hz; v.gain.setValueAtTime(vol, when);
  v.gain.exponentialRampToValueAtTime(0.001, when + 0.04); o.connect(v).connect(ac.destination); o.start(when); o.stop(when + 0.05); }
function text(s, y, size, color, alpha){ g.save(); g.globalAlpha = alpha ?? 1; g.font = `700 ${size}px system-ui`; g.textAlign = 'center'; g.fillStyle = color; g.fillText(s, W / 2, y); g.restore(); }
function frame(){
  const raw = clock(), t = raw - el('delay').value/1000, sp = +el('speed').value, N = cur.notes, B = D.beats, now = performance.now();
  if (raw < lastT - 0.05) reset(); lastT = raw;
  if (ac && !au.paused){
    while (tickNext < N.length && N[tickNext][0] < raw + 0.12){ if (el('tick').checked && N[tickNext][0] >= raw - 0.02) blip(ac.currentTime + Math.max(0, N[tickNext][0] - raw), 1500, 0.2); tickNext++; }
    while (beatNext < B.length && B[beatNext][0] < raw + 0.12){ if (el('beat').checked && B[beatNext][0] >= raw - 0.02) blip(ac.currentTime + Math.max(0, B[beatNext][0] - raw), B[beatNext][1] ? 880 : 590, 0.3); beatNext++; } }
  // notes that went by: a miss when you are playing; taken silently when the page plays itself
  while (p0 < N.length && N[p0][0] < t - (auto ? 0 : 0.18)){
    if (auto && st[p0] === 0){ st[p0] = 1; rings.push({c: N[p0][1], color: '#ffffff', t: now}); if (N[p0][3] > N[p0][0]) holds.push({i: p0, c: N[p0][1], end: N[p0][3], let: null}); }
    else if (playing && st[p0] === 0){ st[p0] = 2; judge('MISS', '#ff6464', 0, false); }
    p0++; }
  for (let k = holds.length - 1; k >= 0; k--){ const h = holds[k];
    if (t >= h.end - 0.1){ if (!auto) judge('OK', '#7dff9a', 0, true, h.c); holds.splice(k, 1); }
    else if (!auto && !down[h.c]){ h.let = h.let ?? t; if (t - h.let > 0.25){ st[h.i] = 2; judge('NG', '#ff6464'); holds.splice(k, 1); } } else h.let = null; }
  // background and lanes
  g.fillStyle = '#090a0f'; g.fillRect(0, 0, W, H);
  for (let c = 0; c < 4; c++){ g.fillStyle = c % 2 ? 'rgba(255,255,255,.018)' : 'rgba(255,255,255,.035)'; g.fillRect(COLS[c] - 40, 0, 80, H); }
  for (const b of B){ const y = Y0 + (b[0] - t) * sp; if (y > Y0 - 40 && y < H){ g.fillStyle = b[1] ? 'rgba(255,255,255,.20)' : 'rgba(255,255,255,.07)'; g.fillRect(40, y - 0.5, 320, b[1] ? 1.5 : 1); } }
  if (el('beat').checked) for (const b of B) if (b[0] <= t && t - b[0] < 0.06){ g.fillStyle = b[1] ? 'rgba(255,255,255,.8)' : 'rgba(255,255,255,.4)'; g.fillRect(40, Y0 - 1, 320, 2); }
  for (let c = 0; c < 4; c++) receptor(c, down[c] || holds.some(h => h.c === c && h.let === null && (auto || down[c])));
  // hold bodies, then arrows
  const live = playing || auto, first = Math.max(0, p0 - 60);
  for (let pass = 0; pass < 2; pass++) for (let i = first; i < N.length; i++){ const n = N[i], y = Y0 + (n[0] - t) * sp, ye = Y0 + (n[3] - t) * sp;
    if (y > H + 40) break; if (ye < -40) continue;
    const isHold = n[3] > n[0], held = st[i] === 1 && holds.some(h => h.i === i), taken = st[i] === 1 && !held, missed = st[i] === 2;
    if (taken || st[i] === 3 || (!live && y < Y0 - 2 && !(isHold && ye > Y0))) continue;
    if (pass == 0 && isHold){ const top = held ? Y0 : Math.max(y, !live ? Y0 : -50); if (ye > top){ g.globalAlpha = missed ? 0.3 : 1;
        const gr = g.createLinearGradient(0, top, 0, ye); gr.addColorStop(0, held ? '#9dffcb' : '#4fd08e'); gr.addColorStop(1, held ? '#4fd08e' : '#1f8a58');
        g.fillStyle = gr; g.beginPath(); g.roundRect(COLS[n[1]] - 15, top, 30, ye - top, 9); g.fill(); g.globalAlpha = 1; } }
    if (pass == 1 && !held && (live || y >= Y0 - 2)) arrow(COLS[n[1]], y, ROT[n[1]], missed ? ['#4a5060','#333846'] : COLOR(n[2]), missed ? 0.45 : 1); }
  // a short ring where a step was hit
  rings = rings.filter(r => now - r.t < 220);
  for (const r of rings){ const k = (now - r.t) / 220; g.save(); g.globalAlpha = 0.8 * (1 - k); g.lineWidth = 3; g.strokeStyle = r.color; g.beginPath(); g.arc(COLS[r.c], Y0, 30 + 16 * k, 0, 7); g.stroke(); g.restore(); }
  // song progress, score, feedback
  if (au.duration){ g.fillStyle = 'rgba(255,255,255,.08)'; g.fillRect(0, 0, W, 3); g.fillStyle = '#3b6cf6'; g.fillRect(0, 0, W * au.currentTime / au.duration, 3); }
  if (playing){ g.save(); g.font = '600 14px system-ui'; g.fillStyle = '#c9cede'; g.textAlign = 'left'; g.fillText(judged ? (100 * pts / (3 * judged)).toFixed(1) + '%' : '', 12, 24);
    g.textAlign = 'right'; g.fillText(combo > 1 ? combo + ' combo' : '', W - 12, 24); g.restore();
    if (flash && now - flash.t < 450){ const k = (now - flash.t) / 450, quiet = flash.name == 'MISS' || flash.name == 'NG';
      text(flash.name.toLowerCase(), 250 - 10 * k, quiet ? 17 : 26, flash.color, (quiet ? 0.6 : 1) * (1 - k * k)); } }
  if (au.paused && !done) { g.fillStyle = 'rgba(9,10,15,.55)'; g.fillRect(0, 200, W, 120); text(au.currentTime > 0.5 ? 'Paused' : 'Press Space to start', 255, 24, '#ffffff'); text(auto ? 'watching' : 'then step with the arrow keys or A S W D', 285, 14, '#9aa0b0'); }
  if (done && playing){ g.fillStyle = 'rgba(9,10,15,.92)'; g.beginPath(); g.roundRect(40, 130, 320, 400, 14); g.fill();
    const total = N.filter((n, i) => st[i] !== 3).length, pct = 100 * pts / (3 * Math.max(total, 1));
    const grade = pct >= 99 ? 'AAA' : pct >= 95 ? 'AA' : pct >= 89 ? 'A' : pct >= 80 ? 'B' : pct >= 65 ? 'C' : 'D';
    text(grade, 200, 54, '#ffe680'); text(pct.toFixed(1) + '%', 240, 26, '#ffffff'); text('max combo ' + maxCombo, 268, 15, '#9aa0b0');
    ['MARVELOUS','PERFECT','GREAT','GOOD','ALMOST','MISS'].forEach((k, j) => text(k + '   ' + counts[k], 304 + 25 * j, 16, k == 'MISS' ? '#ff6464' : '#e8e8ee'));
    text('holds kept ' + counts.OK + ' of ' + (counts.OK + counts.NG), 468, 14, '#9aa0b0');
    if (errs.length > 20){ const m = 1000 * errs.reduce((a, b) => a + b, 0) / errs.length; text(Math.abs(m) < 8 ? 'your timing: centred' : `you hit ${Math.abs(m).toFixed(0)} ms ${m > 0 ? 'late' : 'early'} on average`, 494, 14, '#9aa0b0'); }
    text('R to play again', 518, 13, '#6a7186'); }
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
            q = next((v for v, k in ((4, 1), (8, 2), (12, 3), (16, 4), (24, 6), (32, 8), (48, 12), (64, 16)) if abs(frac * k - round(frac * k)) < 1e-3), 192)   # its note value
            if n.note_type == NoteType.TAP:
                notes.append([t, n.column, q, t])
            elif n.note_type in (NoteType.HOLD_HEAD, NoteType.ROLL_HEAD):
                open_holds[n.column] = len(notes); notes.append([t, n.column, q, t])
            elif n.note_type == NoteType.TAIL and n.column in open_holds:
                notes[open_holds.pop(n.column)][3] = t
        charts.append({"name": ch.difficulty, "meter": int(ch.meter), "notes": notes})
    charts.sort(key=lambda c: c["meter"])
    last = max((n[3] for c in charts for n in c["notes"]), default=0) + 4
    return {"title": sf.title, "artist": sf.artist, "music": sf.music, "bpm": bpm_txt, "charts": charts, "beats": [b for b in beats if b[0] <= last]}


def write(folder):
    folder = pathlib.Path(folder)
    sm = next(folder.glob("*.sm"))
    d = chart_json(sm)
    if (folder / "info.json").exists():                           # each level's share of steps that sit on a sound (generate.py)
        on = {c["level"]: c.get("on_sound") for c in json.loads((folder / "info.json").read_text()).get("charts", [])}
        for c in d["charts"]:
            c["on"] = on.get(c["meter"])
    html = PAGE.replace("__TITLE__", d["title"]).replace("__MUSIC__", d["music"]).replace("__DATA__", json.dumps(d, separators=(",", ":")))
    (folder / "play.html").write_text(html)
    return folder / "play.html"


if __name__ == "__main__":
    for f in sys.argv[1:]:
        print(write(f))
