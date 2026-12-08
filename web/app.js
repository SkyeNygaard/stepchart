'use strict';
// The web page: make charts from a song or a music video (the generator runs in worker.js, entirely in this browser), keep
// them in this browser (IndexedDB), play them (a video plays behind the arrows), and export a song folder ITGmania loads.
// Making is two steps under one progress bar: the worker listens to the whole song (beats, tempo, the steps of every
// level), which says which levels the song really carries, then writes every one of those levels' arrows; the song shows
// when all of it is done. (A song stored before this, or whose arrows failed, has its levels written when picked or
// downloaded.) The player is the canvas game from
// src/preview.py, moved onto the Web Audio clock and given ITGmania's options.
const $ = id => document.getElementById(id);
const store = {   // localStorage can be missing or refuse (private windows, blocked site data): the page works without it
  get(k, d){ try { const v = localStorage.getItem('ddr.' + k); return v == null ? d : JSON.parse(v); } catch (e) { return d; } },
  set(k, v){ try { localStorage.setItem('ddr.' + k, JSON.stringify(v)); } catch (e) {} } };

// ---------------------------------------------------------------- options, as ITGmania names them
const PHONE = matchMedia('(hover: none) and (pointer: coarse)').matches;   // a touch screen and no mouse: taps step, and Options is hidden
const DEF = {mod: 'C', X: 2, C: 350, M: 400, mini: 0, reverse: PHONE, turn: 'none', filter: 70, offset: 0, drag: false};   // drag: not ITGmania's; see "drag to seek". Reverse (targets at the bottom) on phones, by the thumbs (Skye 12-04)
const opt = Object.assign({}, DEF, store.get('options', {}));
delete opt.beatTick; delete opt.stepTick;   // the beat and step ticks are gone; older visits stored them
const LIM = {X: [0.25, 8, 0.25], C: [100, 1200, 10], M: [100, 1200, 10]};
function showOpts(){ const [lo, hi, step] = LIM[opt.mod]; $('o-mod').value = opt.mod; Object.assign($('o-speed'), {min: lo, max: hi, step, value: opt[opt.mod]});
  $('o-mini').value = opt.mini; $('o-miniv').value = opt.mini + '%'; $('o-rev').checked = opt.reverse; $('o-turn').value = opt.turn;
  $('o-filter').value = opt.filter; $('o-filterv').value = opt.filter + '%'; $('o-off').value = opt.offset; $('o-drag').checked = opt.drag; }
$('opts').addEventListener('input', () => {
  const was = opt.turn, m = $('o-mod').value, v = +$('o-speed').value;
  Object.assign(opt, {mini: +$('o-mini').value, reverse: $('o-rev').checked, turn: $('o-turn').value, filter: +$('o-filter').value, offset: +$('o-off').value || 0, drag: $('o-drag').checked});
  if (m != opt.mod){ opt.mod = m; showOpts(); } else if (v >= LIM[m][0] && v <= LIM[m][1]) opt[m] = v;   // half-typed numbers wait
  $('o-miniv').value = opt.mini + '%'; $('o-filterv').value = opt.filter + '%';
  store.set('options', opt); if (opt.turn != was && cur) reset(); });

// ---------------------------------------------------------------- pads and keys: several inputs per panel
// An input is 'key:<KeyboardEvent.code>', 'pad:b<button>' or 'pad:a<axis>+' / '-' (any connected gamepad).
const PANELS = ['←', '↓', '↑', '→'];
const PAD_DEF = [['key:ArrowLeft', 'key:KeyA', 'pad:b14'], ['key:ArrowDown', 'key:KeyS', 'pad:b13'], ['key:ArrowUp', 'key:KeyW', 'pad:b12'], ['key:ArrowRight', 'key:KeyD', 'pad:b15']];
let PAD, panelOf, capture = null;            // capture: panels still to map, in order, while the mapping screen listens
const held = new Set();                      // inputs down right now
const taps = new Map();                      // fingers down on the field: pointerId -> panel
let tapAt = -1e9;                            // when a finger last stepped: the click that follows must not pause
let padDown = new Set(), padSeen = new Set();
const ARROW = {ArrowLeft: '←', ArrowDown: '↓', ArrowUp: '↑', ArrowRight: '→'};
const label = b => b.startsWith('key:') ? ARROW[b.slice(4)] || b.slice(4).replace(/^(Key|Digit)/, '')
  : b.startsWith('pad:b') ? 'Button ' + b.slice(5) : `Axis ${b.slice(5, -1)}${b.endsWith('+') ? '+' : '−'}`;
function setPads(p){ PAD = p; panelOf = {}; p.forEach((bs, c) => bs.forEach(b => panelOf[b] = c)); store.set('pads', p);
  $('keyhint').textContent = [0, 1, 2, 3].map(c => PAD[c].filter(b => b.startsWith('key:')).map(label).join('/') || '?').join(' ');
  const t = $('ptab'); t.replaceChildren();
  PAD.forEach((bs, c) => { const r = t.insertRow(), th = document.createElement('th'), td = r.insertCell(); th.textContent = PANELS[c]; r.prepend(th);
    for (const b of bs) td.append(chip(label(b), () => setPads(PAD.map(q => q.filter(y => y != b)))));
    const add = Object.assign(document.createElement('button'), {type: 'button', textContent: '+', title: 'Add'});
    add.onclick = () => listen([c]); r.insertCell().append(add); }); }
function chip(text, remove){ const s = document.createElement('span'), x = document.createElement('button'); s.className = 'chip'; s.textContent = text;   // a label with a × that removes it
  Object.assign(x, {type: 'button', textContent: '×', title: 'Remove'}); x.onclick = remove; s.append(x); return s; }
function listen(panels){ capture = panels && panels.length ? panels : null; $('cap').textContent = capture ? `Step on ${PANELS[capture[0]]}` : ''; }
function bind(b){ const c = capture.shift(), p = PAD.map(q => q.filter(y => y != b)); p[c].push(b); setPads(p); listen(capture); }
setPads(store.get('pads', PAD_DEF));
$('mapall').onclick = () => listen([0, 1, 2, 3]);
$('preset').onclick = () => { setPads(PAD_DEF.map(q => q.slice())); listen(null); };
$('pads').addEventListener('cancel', e => { if (capture){ e.preventDefault(); listen(null); } });
$('pads').addEventListener('close', () => listen(null));
const isDown = c => PAD[c].some(b => held.has(b)) || [...taps.values()].includes(c);
function press(b, when){
  if (capture) return bind(b);
  const c = panelOf[b]; if (c === undefined) return;
  const was = isDown(c); held.add(b); if (!was) step(c, when); }
function step(c, when){   // panel c pressed, by a key, a pad or a finger
  if (!$('stage').hidden && !document.querySelector('dialog[open]') && src && !auto){ if (!engaged) for (let i = 0; i < p0; i++) if (st[i] === 0) st[i] = 3;   // went by before the first step: not scored
    engaged = true; hit(c, songTime(when) - opt.offset / 1000); } }
function pollPads(){   // gamepads have no events for buttons: look every frame and act on changes
  const pads = navigator.getGamepads ? [...navigator.getGamepads()].filter(Boolean) : [], act = new Set(), now = performance.now();
  let ts = 0;
  for (const p of pads){ const mine = new Set();
    p.buttons.forEach((x, i) => { if (x.pressed || x.value > 0.5) mine.add('pad:b' + i); });
    p.axes.forEach((v, i) => { if (v > 0.5) mine.add(`pad:a${i}+`); if (v < -0.5) mine.add(`pad:a${i}-`); });
    if (!padSeen.has(p.index)){ padSeen.add(p.index); mine.forEach(b => b.startsWith('pad:a') && padDown.add(b)); }   // an axis already off centre when a pad appears is where it rests; a button is the press that revealed the pad
    mine.forEach(b => act.add(b)); ts = Math.max(ts, p.timestamp || 0); }
  const when = ts > now - 100 && ts <= now ? ts : now;   // the pad's own time of change, when it gives a plausible one
  for (const b of act) if (!padDown.has(b)) press(b, when);
  for (const b of padDown) if (!act.has(b)) held.delete(b);
  padDown = act;
  if ($('pads').open){ [...$('ptab').rows].forEach((r, c) => r.classList.toggle('lit', isDown(c)));
    $('gpseen').textContent = pads.length ? pads.map(p => p.id).join('; ') : 'No pad'; } }   // browsers show a pad only after a press
addEventListener('blur', () => held.clear());
addEventListener('keyup', e => held.delete('key:' + e.code));
addEventListener('keydown', e => {
  if (capture){ if (e.code != 'Escape'){ e.preventDefault(); if (!e.repeat) bind('key:' + e.code); } return; }
  const typing = e.target.matches && e.target.matches('input:not([type=checkbox]):not([type=radio]):not([type=range]), select, textarea');
  if (typing){ if (e.key == 'Escape' && !e.target.closest('dialog')){ e.preventDefault(); e.target.blur(); } return; }
  const playing = !$('stage').hidden && !document.querySelector('dialog[open]'), b = 'key:' + e.code;
  if ($('stage').hidden && !document.querySelector('dialog[open]') && wheel(e.code)) return e.preventDefault();
  // a closed dialog hands focus back to the button that opened it: Space or a step must not press that button again
  if (playing && e.target.tagName == 'BUTTON' && (e.code == 'Space' || panelOf[b] !== undefined)) e.target.blur();
  if (panelOf[b] !== undefined){ if (playing) e.preventDefault(); if (!e.repeat) press(b, e.timeStamp); return; }
  if (!playing || e.repeat) return;
  if (e.code == 'Space'){ e.preventDefault(); src ? pause() : play(); }
  else if (e.code == 'KeyR'){ e.preventDefault(); restart(); }
  else if (e.code == 'Escape'){ e.preventDefault(); pause(); }   // Esc only pauses (Skye): quitting is Backspace ("delete" on a Mac),
  else if (e.code == 'Backspace'){ e.preventDefault(); back(); } });   // so a stray Esc or letter never ends a song
for (const [b, d] of [['b-opt', 'opts'], ['b-opt2', 'opts'], ['b-pads', 'pads'], ['b-pads2', 'pads']]) $(b).onclick = () => { pause(); if (d == 'opts') showOpts(); $(d).showModal(); pollPads(); };
document.addEventListener('click', e => { const b = e.target.closest && e.target.closest('#stage button'); if (b) b.blur(); });   // Space must not re-press a button

// ---------------------------------------------------------------- storage: IndexedDB, with this session's memory as the fallback
// A song record: {id, title, artist, file (original name), music (audio file name in the .sm), video (the original file's
// extension for a music video, else ''), levels (what the song carries: [{level, slot, difficulty, steps,
// steps_per_second}]), sm and chart (the charts written so far), complete (all of them written), info, created}. The
// original file is kept in its own store under the same id, so writing another level does not rewrite megabytes of it.
const mem = new Map(), blobs = new Map(), saved = new Set();   // saved: ids whose file is in IndexedDB
let dbp = null, noStore = false;   // noStore: storage refused once (Safari private windows): this visit keeps songs in memory only
const idb = () => dbp || (dbp = new Promise((ok, no) => { const r = indexedDB.open('ddr-chart-gen', 1);
  r.onupgradeneeded = () => { r.result.createObjectStore('songs', {keyPath: 'id'}); r.result.createObjectStore('audio'); };
  r.onsuccess = () => ok(r.result); r.onerror = () => no(r.error); }));
async function tx(mode, f){ if (noStore) throw new Error('storage off'); const d = await idb(); return new Promise((ok, no) => {
  if (mode == 'readonly') setTimeout(() => no(new Error('storage not answering')), 4000);   // after a refused write Safari's next read never answered (writes of a big video may take longer)
  const t = d.transaction(['songs', 'audio'], mode), r = f(t);
  t.oncomplete = () => ok(r && r.result); t.onerror = t.onabort = () => no(t.error || new Error('storage transaction failed')); }); }
function storageNote(e){ noStore = true; Object.assign($('snote'), {hidden: false, textContent: 'Storage blocked: songs not saved', title: e && e.message || e}); }
async function put(song, audio){ if (!audio && !mem.has(song.id)) return;   // deleted while a write for it ran: stays deleted
  mem.set(song.id, song); if (audio) blobs.set(song.id, audio);
  if (!audio && !saved.has(song.id)) return;   // its file did not fit: a record without it could not be played or made again
  try { await tx('readwrite', t => { t.objectStore('songs').put(song); if (audio) t.objectStore('audio').put(audio, song.id); }); saved.add(song.id); } catch (e) { storageNote(e); } }
function upgrade(s){   // records from before levels were written one at a time hold every level they carry
  if (!s.levels){ s.levels = (s.info && s.info.charts || []).map(c => ({level: c.level, slot: SM.indexOf(c.difficulty), difficulty: c.difficulty, steps: c.steps, steps_per_second: c.steps_per_second}));
    s.complete = true; s.video = ''; }   // (their old video fields are ignored)
  return s; }
async function list(){ try { for (const s of await tx('readonly', t => t.objectStore('songs').getAll())) if (!mem.has(s.id)){ mem.set(s.id, upgrade(s)); saved.add(s.id); } } catch (e) {}
  for (const s of mem.values()) if (!s.levels.length) del(s.id);   // nothing to play: never kept
  return sorted(); }
async function getSong(id){ if (!mem.has(id)) await list(); const s = mem.get(id); if (!s) throw new Error('no song with id ' + id); return s; }
async function audioOf(id){ if (!blobs.has(id)){ const b = await tx('readonly', t => t.objectStore('audio').get(id)); if (!b) throw new Error('Audio missing'); blobs.set(id, b); }
  return blobs.get(id); }
async function del(id){ mem.delete(id); blobs.delete(id); blobs.delete(vkey(id)); saved.delete(id);
  try { await tx('readwrite', t => { t.objectStore('songs').delete(id); t.objectStore('audio').delete(id); t.objectStore('audio').delete(vkey(id)); }); } catch (e) {} }
// A cut of a music video (s.vcut = {ext, map}) keeps the whole video file beside its cut sound, under vkey(id), and map says
// which stretches of it the cut plays: [[from, to, at]] = video seconds from-to, heard from second `at` of the cut. The
// player and the cut editor follow the map (the picture jumps at each join). A download leaves it out: ITGmania cannot jump.
const vkey = id => id + ':video';
const videoOf = s => s.video ? audioOf(s.id) : s.vcut ? audioOf(vkey(s.id)) : Promise.resolve(null);
const along = (map, t) => { const m = map.find(([a, b, o]) => t < o + b - a); return m ? m[0] + t - m[2] : null; }   // a cut's second t -> where it comes from (null: past its end)
const vtime = (s, t) => s && s.vcut && t != null ? along(s.vcut.map, Math.max(0, t)) : t;   // a song's second t -> its video's
function cutMap(parts, map = [[0, Infinity, 0]]){   // the parts [[from, to]] of a song (its own map: a cut of a cut) -> a map for the cut of them
  const out = []; let o = 0;
  for (const [a, b] of parts){ for (const [x, y, at] of map){ const lo = Math.max(a, at), hi = Math.min(b, at + y - x); if (hi > lo) out.push([x + lo - at, x + hi - at, o + lo - a]); } o += b - a; }
  return out; }

// ---------------------------------------------------------------- audio helpers
const decodeAt = (ab, rate) => new OfflineAudioContext(1, 1, rate).decodeAudioData(ab).then(stereo);   // decodes and resamples to `rate` (and takes ab)
async function stereo(b){   // more than two channels (5.1): Web Audio's own downmix to two, which keeps the centre channel
  if (b.numberOfChannels <= 2) return b;
  const c = new OfflineAudioContext(2, b.length, b.sampleRate), s = c.createBufferSource(); s.buffer = b; s.connect(c.destination); s.start(); return c.startRendering(); }
function mono(b){   // what ffmpeg's "-ac 1" gave the models in training: (L + R) / sqrt(2) for stereo, not the average
  if (b.numberOfChannels < 2) return b.getChannelData(0).slice();
  const L = b.getChannelData(0), R = b.getChannelData(1), m = new Float32Array(b.length);
  for (let i = 0; i < m.length; i++) m[i] = (L[i] + R[i]) * Math.SQRT1_2;
  return m; }
// The download's music as Ogg Vorbis (libvorbis in WebAssembly, vendor/wasm-media-encoders, loaded on the first download;
// src/vendor_web.py puts it there and names its folder in py/manifest.json). Quality 5: about 160 kbit/s.
let encoder = null;
async function oggOf(b, progress = () => {}){
  if (!encoder) encoder = (async () => {
    const m = await (await fetch('py/manifest.json', {cache: 'no-cache'})).json();
    await new Promise((ok, no) => document.head.append(Object.assign(document.createElement('script'), {src: m.enc + 'dist/umd/WasmMediaEncoder.min.js', onload: ok, onerror: no})));
    return m.enc + 'wasm/ogg.wasm'; })().catch(e => { encoder = null; throw e; });
  const wasm = await encoder;                                  // (first: the script defines WasmMediaEncoder only once it has loaded)
  const enc = await WasmMediaEncoder.createEncoder('audio/ogg', wasm);
  enc.configure({channels: 2, sampleRate: b.sampleRate, vbrQuality: 5});
  const L = b.getChannelData(0), R = b.numberOfChannels > 1 ? b.getChannelData(1) : L, step = b.sampleRate, parts = [];
  for (let i = 0; i < b.length; i += step){   // a second at a time, letting the page breathe every ten
    parts.push(enc.encode([L.subarray(i, i + step), R.subarray(i, i + step)]).slice());   // (the encoder reuses its buffer: copy)
    if (i % (10 * step) == 0){ progress(i / b.length); await new Promise(r => setTimeout(r)); } }
  parts.push(enc.finalize().slice());
  return new Blob(parts, {type: 'audio/ogg'}); }
function wav(b){   // 16-bit stereo WAV (the download's fallback when the Ogg encoder cannot load)
  const L = b.getChannelData(0), R = b.numberOfChannels > 1 ? b.getChannelData(1) : L, n = b.length, sr = b.sampleRate, v = new DataView(new ArrayBuffer(44 + 4 * n));
  const s = (o, t) => { for (let i = 0; i < t.length; i++) v.setUint8(o + i, t.charCodeAt(i)); }, q = x => Math.max(-32768, Math.min(32767, Math.round(x * 32767)));
  s(0, 'RIFF'); v.setUint32(4, 36 + 4 * n, true); s(8, 'WAVEfmt '); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 2, true);
  v.setUint32(24, sr, true); v.setUint32(28, 4 * sr, true); v.setUint16(32, 4, true); v.setUint16(34, 16, true); s(36, 'data'); v.setUint32(40, 4 * n, true);
  for (let i = 0, o = 44; i < n; i++, o += 4){ v.setInt16(o, q(L[i]), true); v.setInt16(o + 2, q(R[i]), true); }
  return new Blob([v], {type: 'audio/wav'}); }

// ---------------------------------------------------------------- zip (stored, no compression: audio and video do not shrink and the .sm is small)
const CRC = new Uint32Array(256).map((_, n) => { for (let k = 0; k < 8; k++) n = n & 1 ? 0xEDB88320 ^ (n >>> 1) : n >>> 1; return n >>> 0; });
function crcAdd(c, u){ for (let i = 0; i < u.length; i++) c = CRC[(c ^ u[i]) & 255] ^ (c >>> 8); return c; }
const crc32 = u => ~crcAdd(~0, u) >>> 0;
// The zip is a Blob made of the files' own Blobs, so a video of hundreds of MB is never copied into this page's memory:
// each file is read once, 8 MB at a time, for its CRC. progress(fraction of the bytes read).
async function zip(files, progress = () => {}){   // [[path, Blob | string]] -> Blob
  const enc = new TextEncoder(), d = new Date(), time = d.getHours() << 11 | d.getMinutes() << 5 | d.getSeconds() >> 1,
    date = (d.getFullYear() - 1980) << 9 | (d.getMonth() + 1) << 5 | d.getDate(), parts = [], dir = [];
  files = files.map(([name, data]) => [name, typeof data == 'string' ? new Blob([enc.encode(data)]) : data]);
  const total = files.reduce((s, [, b]) => s + b.size, 0) || 1;
  let off = 0, read = 0;
  for (const [name, b] of files){
    let crc = ~0;
    for (let i = 0; i < b.size; i += 1 << 23){ const u = new Uint8Array(await b.slice(i, i + (1 << 23)).arrayBuffer()); crc = crcAdd(crc, u); progress((read += u.length) / total); }
    crc = ~crc >>> 0;
    const nm = enc.encode(name), n = b.size, h = new DataView(new ArrayBuffer(30)), c = new DataView(new ArrayBuffer(46));
    if (off + 30 + nm.length + n > 0xFFFFFFFF) throw new Error('Over 4 GB: too big to zip');
    h.setUint32(0, 0x04034b50, true); h.setUint16(4, 20, true); h.setUint16(6, 0x800, true); h.setUint16(10, time, true); h.setUint16(12, date, true);   // 0x800: names are UTF-8
    h.setUint32(14, crc, true); h.setUint32(18, n, true); h.setUint32(22, n, true); h.setUint16(26, nm.length, true);
    c.setUint32(0, 0x02014b50, true); c.setUint16(4, 20, true); c.setUint16(6, 20, true); c.setUint16(8, 0x800, true); c.setUint16(12, time, true); c.setUint16(14, date, true);
    c.setUint32(16, crc, true); c.setUint32(20, n, true); c.setUint32(24, n, true); c.setUint16(28, nm.length, true); c.setUint32(42, off, true);
    parts.push(h, nm, b); dir.push(c, nm); off += 30 + nm.length + n; }
  const e = new DataView(new ArrayBuffer(22)), size = dir.reduce((s, x) => s + x.byteLength, 0);
  e.setUint32(0, 0x06054b50, true); e.setUint16(8, files.length, true); e.setUint16(10, files.length, true); e.setUint32(12, size, true); e.setUint32(16, off, true);
  return new Blob([...parts, ...dir, e], {type: 'application/zip'}); }
function readZip(u){   // for checks: [{name, data}], verifying signatures, names and CRCs
  const v = new DataView(u.buffer, u.byteOffset, u.byteLength), e = u.length - 22, dec = new TextDecoder(), out = [];
  if (v.getUint32(e, true) != 0x06054b50) throw new Error('no end-of-zip record');
  for (let i = 0, p = v.getUint32(e + 16, true); i < v.getUint16(e + 10, true); i++){
    if (v.getUint32(p, true) != 0x02014b50) throw new Error('bad directory entry');
    const crc = v.getUint32(p + 16, true), size = v.getUint32(p + 24, true), nl = v.getUint16(p + 28, true), off = v.getUint32(p + 42, true), name = dec.decode(u.subarray(p + 46, p + 46 + nl));
    if (v.getUint32(off, true) != 0x04034b50 || dec.decode(u.subarray(off + 30, off + 30 + v.getUint16(off + 26, true))) != name) throw new Error('bad local header ' + name);
    const data = u.subarray(off + 30 + nl, off + 30 + nl + size); if (crc32(data) != crc) throw new Error('bad CRC ' + name);
    out.push({name, data}); p += 46 + nl + v.getUint16(p + 30, true) + v.getUint16(p + 32, true); }
  return out; }
function download(blob, name){ const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = name; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 60000); }
const byWhom = s => METHODS.length > 1 && !(s.hide && hideOn()) ? mName(mOf(s)) : '';   // the writer, for names on the way out (not while hidden)
const folderOf = s => s.music.replace(/\.[^.]+$/, '').replace(/\.app$/i, '') + (byWhom(s) ? ` (${byWhom(s)})` : '');   // no trailing .app: Finder shows such a folder as an application; the writer named, so two versions unzip side by side
// A music video is the song's background in ITGmania, its first frame at the moment the music starts (audio time 0, which
// is beat b0 of the chart). Fields as ITGmania reads them (NotesLoaderSM LoadFromBGChangesVector): beat, file, rate,
// crossfade, rewind, loop, effect, file2, transition, color1, color2. "-nosongbg-" keeps ITGmania from switching to the
// still song background at the last beat.
const bgChanges = (file, b0) => `#BGCHANGES:${b0.toFixed(3)}=${file}=1.000=0=0=0=StretchNoLoop====,\n99999=-nosongbg-=1.000=0=0=0=====;`;
function smOut(s, music = s.music, video = s.video, mains = null){   // the .sm as downloaded: the song's title and artist as last typed, its music file, the video as its background, `mains` as its named charts (null: as made)
  const t = s.sm.replace(/^#TITLE:[^;]*;/m, () => `#TITLE:${s.title};`).replace(/^#SUBTITLE:[^;]*;/m, () => `#SUBTITLE:${byWhom(s)};`).replace(/^#ARTIST:[^;]*;/m, () => `#ARTIST:${s.artist};`).replace(/^#MUSIC:[^;]*;/m, () => `#MUSIC:${music};`);
  const u = mains ? pickLevels(t, mains) : t;
  return video ? u.replace(/^#STOPS:[^;]*;/m, x => x + '\n' + bgChanges(`${folderOf(s)}.${video}`, beatAt(0, s.chart.beats.map(b => b[0])))) : u; }
// A .sm has five named charts (StepMania's Beginner, Easy, Medium, Hard, Challenge); a song here has up to 19 levels. As
// made, the middle level of each difficulty is named and the others are "Edit" charts called "Level N" (src/generate.py).
// A download lets the player choose the (up to) five named ones instead; every level stays in the file.
function namedOf(s, levels){   // {difficulty: its middle level}: the five named as made
  const out = {}; for (let k = 0; k < 5; k++){ const ls = s.levels.filter(l => l.slot == k && levels.includes(l.level)).map(l => l.level).sort((a, b) => a - b); if (ls.length) out[k] = ls[ls.length >> 1]; }
  return out; }
function pickLevels(sm, mains){   // the .sm with `mains` (up to five) as its named charts, lowest Beginner on up, and every other level an "Edit" chart
  const m = [...mains].sort((a, b) => a - b);
  return sm.replace(/\n#NOTES:\s*([^:]*):\s*([^:]*):\s*([^:]*):\s*(\d+):\s*([^:]*):([^;]*);\n/g, (all, type, desc, diff, meter, radar, notes) => {
    const lv = +meter, k = m.indexOf(lv);
    return `\n#NOTES:\n     ${type.trim()}:\n     ${k >= 0 ? 'Step Chart Maker' : 'Level ' + lv}:\n     ${k >= 0 ? SM[k] : 'Edit'}:\n     ${lv}:\n     ${radar.trim()}:${notes};\n`; }); }
function askLevels(s){   // the (up to) five named levels of a download, picked in a small window (null: cancelled); kept for next time
  const all = s.levels.map(l => l.level), five = () => Object.values(namedOf(s, all)), last = store.get('dlMains', null), d = $('dlg');
  const on = new Set(last ? all.filter(lv => last.includes(lv)) : five()); if (!on.size) five().forEach(lv => on.add(lv));
  const draw = (note = '') => { const m = [...on].sort((a, b) => a - b), box = $('dlgl'); box.replaceChildren();
    for (let k = 0; k < 5; k++){ const ls = s.levels.filter(l => l.slot == k); if (!ls.length) continue;
      const g = document.createElement('div'), n = document.createElement('span'), r = document.createElement('div'); g.className = 'grp'; r.className = 'row';
      n.textContent = SLOTS[k]; n.style.setProperty('--c', SLOTC[k]); g.append(n, r);
      for (const l of ls){ const b = document.createElement('button'), lv = l.level; b.type = 'button'; b.className = 'lvb' + (on.has(lv) ? '' : ' todo'); b.style.setProperty('--c', SLOTC[k]);
        b.innerHTML = `<b>${lv}</b><small>${on.has(lv) ? SM[m.indexOf(lv)] : 'extra'}</small>`;   // a main one: the name it gets in the file
        b.onclick = () => { if (on.has(lv)) on.delete(lv); else if (on.size < 5) on.add(lv); else return draw('Five at most: click a chosen one to free it.'); draw(); }; r.append(b); }
      box.append(g); }
    $('dlgn').textContent = note; $('dlggo').disabled = !on.size; };
  $('dlg-h').textContent = 'Download · ' + s.title;
  $('dlgfive').onclick = () => { on.clear(); five().forEach(lv => on.add(lv)); draw(); };
  draw(); d.returnValue = ''; d.showModal();
  return new Promise(ok => d.addEventListener('close', () => { const r = d.returnValue == 'ok' ? [...on].sort((a, b) => a - b) : null; if (r) store.set('dlMains', r); ok(r); }, {once: true})); }
async function exportZip(id, show = () => {}, mains = null){   // show(text, fraction or null): how far it got; mains: the five named levels (null: as made)
  const s = await getSong(id);
  if (!s.complete) await write(s, 'all', m => show(stepText(m), m.stage == 'arrows' && m.total ? m.done / m.total : null, m));
  const f = await audioOf(id), safe = folderOf(s); show('Audio', null);
  // Ogg is copied as is (ITGmania reads it exactly); anything else is encoded to Ogg Vorbis from this browser's decode, which
  // is the timeline the chart was written against (MP3 players disagree by tens of milliseconds about where an MP3 starts).
  // A tenth of the size of the WAV it used to be (that WAV is still the fallback if the encoder cannot load).
  let music = f, name = s.music;
  if (!s.music.endsWith('.ogg')){ const b = await soundOf(f, s.file, 44100);
    music = await oggOf(b, x => show('Audio', x)).catch(() => null);
    if (music) name = s.music.replace(/\.wav$/i, '.ogg'); else music = wav(b); }
  let vf = s.video ? f : null, vext = s.video;   // a cut's video: only the stretches it plays, made into a new file here
  if (s.vcut){ vf = await cutVideo(await videoOf(s), s.vcut.map, x => show('Video', x)).catch(() => null); vext = vf ? 'mp4' : ''; }
  const files = [[`${safe}/${safe}.sm`, smOut(s, name, vext, mains)], [`${safe}/${name}`, music]];
  if (vf) files.push([`${safe}/${safe}.${vext}`, vf]);
  return zip(files, x => show('Zip', x)); }

// ---------------------------------------------------------------- methods: several chart writers side by side
// models/methods.json (src/site_methods.py) lists them: {id, name, about, meta, set}. A song keeps the id of the method that
// made it (a song from before there were any: DEFM); the chart maker serves one method at a time (worker()). The same file
// made by two methods is two songs, set side by side by "Compare". Without methods.json METHODS stays empty: nothing of
// this shows and every song is made from models/meta.json, as before.
const DEFM = 'f10d';
let METHODS = [], method = DEFM;   // method: the one chosen in the picker
const mOf = s => METHODS.length ? s.method || DEFM : null;   // the method that made song s (null: this site has no methods)
const mName = id => (METHODS.find(p => p.id == id) || {name: id}).name;
const anyOf = a => a[Math.random() * a.length | 0];
const hideOn = () => METHODS.length > 1 && !!store.get('hide', false);   // "Hide the method until I rate": new songs get one at random,
const mLabel = s => s.hide && hideOn() ? '?' : mName(mOf(s));             // shown as "?" until rated (rate() lifts it)
const mtag = s => METHODS.length > 1 ? Object.assign(document.createElement('i'), {className: 'tag', textContent: mLabel(s)}) : '';
const myRatings = () => store.get('ratings', []);   // every star given in this browser: [{id (song), method, rating, title, level, when}], the latest per chart
// made from the same file: the same fingerprint when both have one (taken at a song's first rating), else the same name and size
const sameFile = (a, b) => a.sha && b.sha ? a.sha == b.sha : a.file == b.file && (a.size == null || b.size == null || a.size == b.size);
const versions = s => sorted().filter(x => sameFile(x, s));   // s and its other versions
const mload = fetch('models/methods.json', {cache: 'no-cache'}).then(r => r.ok ? r.json() : []).catch(() => []).then(ms => {   // never fails
  METHODS = Array.isArray(ms) ? ms : []; if (!METHODS.length) return;
  method = store.get('method', 'f16'); if (!METHODS.some(p => p.id == method)) method = METHODS[0].id;   // a new visitor starts on Smooth (Skye 12-08)
  $('method').replaceChildren(...METHODS.map(p => new Option(p.name, p.id))); $('mhide').checked = !!store.get('hide', false); showMethod(); });
function showMethod(){ const blind = hideOn();   // the picker as it stands, and the song list with it
  $('mbox').hidden = METHODS.length < 2; $('method').value = method; $('method').disabled = blind;
  $('mabout').textContent = blind ? 'Each new song gets a method picked at random. You see which one after you rate it.' : (METHODS.find(p => p.id == method) || {}).about || '';
  render(); }
function setMethod(id){ if (!METHODS.some(p => p.id == id)) throw new Error('No method ' + id); method = id; store.set('method', id); showMethod(); return id; }
$('method').onchange = () => setMethod($('method').value);
$('mhide').onchange = () => { store.set('hide', $('mhide').checked); showMethod(); };
// The method another version of s would be made by: the picker's - or, hiding, any it does not have yet. None: it has it already.
function nextMethod(s){ const made = versions(s).map(mOf).concat([making, ...queue].filter(x => x && x.o.of && sameFile(x.o.of, s)).map(x => x.o.method)), free = METHODS.map(p => p.id).filter(id => !made.includes(id));
  return hideOn() ? anyOf(free) : free.includes(method) ? method : null; }   // (versions queued or being made count as made: a second click must not make one twice)
async function another(id){   // "Make with ...": the same file as a new song by that method, queued like a chosen file, opened at the level picked here
  const s = await getSong(id), m = nextMethod(s), f = await audioOf(id), a = s.asked || s; if (!m) return;   // (the title it was first made under: the arrows' random draws start from it)
  // ponytail: the new song stores the file again under its own id (a 100 MB video made by 5 methods keeps 500 MB in this
  // browser). If that bites, keep one stored file per group of versions - del() must then count the songs still using it.
  const vcut = s.vcut && {...s.vcut, file: await videoOf(s).catch(() => null)};
  choose([new File([f], s.file, {type: f.type})], {title: a.title, artist: a.artist, method: m, hide: hideOn(), sha: s.sha, open: nearest(s.levels, store.get('level', 5)).level, of: s, vcut: vcut && vcut.file ? vcut : null}); render(); }
// A chart in numbers: steps (moments stepped on: a jump is one), steps a second from the first step to the last, the busiest
// 2 seconds (as steps a second), when the first step comes, the longest stretch with nothing to step on or hold (seconds).
function stats(ch){ const ns = [...ch.notes].sort((a, b) => a[0] - b[0]), T = [...new Set(ns.map(n => n[0]))], n = T.length; if (!n) return {};
  let most = 0, rest = 0, end = T[0];
  for (let i = 0, j = 0; i < n; i++){ while (T[i] - T[j] >= 2) j++; most = Math.max(most, i - j + 1); }
  for (const x of ns){ rest = Math.max(rest, x[0] - end); end = Math.max(end, x[0], x[3]); }
  return {steps: n, rate: n / Math.max(T[n - 1] - T[0], 1), peak: most / 2, first: T[0], rest}; }
function sideBySide(s, level){   // every version of s at one level: [{id, method (as shown: "?" while hidden), steps, rate, peak, first, rest, stars}], no numbers for one without that level
  return versions(s).map(x => { const ch = x.chart && x.chart.charts.find(c => c.meter == level), r = myRatings().find(r => r.id == x.id && r.level == level);
    return {id: x.id, method: mLabel(x), ...(ch ? stats(ch) : {}), stars: r ? r.rating : null}; }); }
function compare(s, level){   // the "Compare" table; a click on a row opens that version at this level (the nearest it has)
  const t = $('cmpt'), one = x => x.toFixed(1); t.replaceChildren(); $('cmp-h').textContent = `Compare · level ${level}`;
  t.insertRow().innerHTML = '<th>Method</th><th>Steps</th><th>Steps a second</th><th title="Steps a second in the 2 seconds with the most steps">Busiest 2 seconds</th><th>First step</th><th title="The longest stretch with nothing to step on or hold">Longest rest</th><th>Your stars</th>';
  for (const v of sideBySide(s, level)){ const r = t.insertRow(), b = Object.assign(document.createElement('button'), {type: 'button', textContent: v.method});
    r.className = v.id == s.id ? 'on' : ''; r.insertCell().append(b); if (!v.steps) r.title = `No level ${level} in this one: a click opens the nearest`;
    for (const x of v.steps ? [v.steps, one(v.rate) + '/s', one(v.peak) + '/s', one(v.first) + ' s', one(v.rest) + ' s'] : ['–', '–', '–', '–', '–']) r.insertCell().textContent = x;
    r.insertCell().textContent = v.stars ? v.stars + ' ★' : '–';
    r.onclick = () => { $('cmpd').close(); open(v.id, level); }; }
  pause(); $('cmpd').showModal(); }
function byMethod(){   // "Your ratings by method", most fun first
  const by = {}; for (const r of myRatings()) (by[r.method] = by[r.method] || []).push(r.rating);
  const rows = Object.entries(by).map(([m, rs]) => [mName(m), rs.length, rs.reduce((a, b) => a + b, 0) / rs.length]).sort((a, b) => b[2] - a[2]), t = $('bymt');
  $('bym').hidden = METHODS.length < 2 || !rows.length; t.replaceChildren(); t.insertRow().innerHTML = '<th>Method</th><th>Charts rated</th><th>Average stars</th>';
  for (const [name, n, avg] of rows){ const r = t.insertRow(); for (const x of [name, n, avg.toFixed(1) + ' ★']) r.insertCell().textContent = x; } }

// ---------------------------------------------------------------- the chart maker (worker.js): loaded as the page opens
// Requests (see worker.js): 'analyse' answers 'levels'; 'write' answers 'charts' holding every chart written so far for
// that song. One song at a time: the worker forgets a song when another is analysed or the page reloads, and then says
// 'no-analysis', so write() makes it listen again from the stored file. One method at a time too (worker.js?method=<id>): a
// request for a song made by another method starts the worker again with that one, which then holds no song.
const SM = ['Beginner', 'Easy', 'Medium', 'Hard', 'Challenge'];          // StepMania's names, kept in the .sm
const SLOTS = ['Beginner', 'Basic', 'Difficult', 'Expert', 'Challenge'];  // DDR's names for the same five, shown here
const SLOTC = ['#3fe0ff', '#ffd21f', '#ff3d6e', '#3dff7a', '#b45cff'];  // one colour per difficulty, everywhere (CSS reads it as --c)
let gen = null, genReady = null, readyAt = null, oneThread = false, genM = null;   // genM: the method the worker serves (null: models/meta.json as it is)
const waiting = [];   // requests not answered yet: {id, kind, levels, ok, no, show}
const mb = x => (x / 1e6).toFixed(0);
function worker(m = genM){   // the chart maker for method m: the one running, or a new one (in place of one serving another method)
  if (genReady && m !== genM){ const e = new Error('Method changed'); waiting.splice(0).forEach(w => w.no(e)); if (gen) gen.terminate(); gen = null; genReady = null; readyAt = null; }
  genM = m;
  return genReady || (genReady = new Promise((ok, no) => {
  const fail = msg => { const e = new Error(msg); waiting.splice(0).forEach(w => w.no(e)); no(e); if (gen) gen.terminate(); gen = null; genReady = null;
    wstat('Error: ' + msg, null, true); };
  const T = +new URLSearchParams(location.search).get('threads') || 0;   // ?threads=N in the address: the chart maker on N threads (to measure)
  const q = [oneThread ? 'threads=1' : T > 0 && 'threads=' + T, m && 'method=' + encodeURIComponent(m)].filter(Boolean).join('&');
  let me; try { me = gen = new Worker('worker.js' + (q && '?' + q)); } catch (e) { return fail(e.message); }
  // Loading talks every MB; 60 s of silence before 'ready' means the many-thread runtime hung: start over on one thread.
  const stuck = () => { if (gen !== me) return;   // (another method's worker has taken this one's place)
    if (oneThread) return fail('Stuck loading'); console.warn('chart maker: no answer for 60 s, starting again on one thread'); oneThread = true; gen.terminate(); gen = null; genReady = null; worker().then(ok, no); };
  let quiet = setTimeout(stuck, 60000);
  gen.onmessage = ({data: m}) => { clearTimeout(quiet); if (!readyAt && m.type != 'ready' && m.type != 'error') quiet = setTimeout(stuck, 60000);
    const mine = waiting.filter(w => w.id === m.id);
    if (m.type == 'ready'){ readyAt = performance.now(); wstat(''); ok(gen); }
    else if (m.type == 'progress' && m.stage == 'load'){ wstat(...stepOf(m));
      waiting.forEach(w => w.show && w.show(m)); }
    else if (m.type == 'progress'){ const w = mine.find(w => (w.kind == 'charts') == (m.stage == 'arrows')); if (w && w.show) w.show(m); }
    else if (m.type == 'levels' || m.type == 'charts' || m.type == 'tags'){   // a 'charts' answers every write it covers, in whatever order
      for (const w of mine) if (w.kind == m.type && (m.type != 'charts' || (w.levels == 'all' ? m.complete : w.levels.every(l => m.written.includes(l))))){
        waiting.splice(waiting.indexOf(w), 1); w.ok(m); } }
    else if (m.type == 'error'){ if (m.id == null) return fail(m.message);
      if (mine.length){ waiting.splice(waiting.indexOf(mine[0]), 1); mine[0].no(Object.assign(new Error(m.message), {code: m.code})); }
      if (/fatal error|out of memory|memory access out of bounds/i.test(m.message)){ const e = new Error(brief(m.message)); waiting.splice(0).forEach(w => w.no(e)); gen.terminate(); gen = null; genReady = null; } } };
  gen.onerror = e => { e.preventDefault(); fail(e.message || 'load failed'); }; })); }
function ask(msg, show, transfer, m){ return new Promise((ok, no) => {   // waits for 'ready': a file chosen while the worker loads just waits. m: the method to ask (worker())
  const g = worker(m), w = {id: msg.id, kind: {analyse: 'levels', write: 'charts', tags: 'tags'}[msg.type], levels: msg.levels, ok, no, show};
  waiting.push(w);
  g.then(g => g.postMessage(msg, transfer || []), e => { const i = waiting.indexOf(w); if (i >= 0) waiting.splice(i, 1); no(e); }); }); }
function wstat(text, f, err){ Object.assign($('wstat'), {textContent: text || '', title: text || '', className: err ? 'err' : ''}); $('wstat').style.setProperty('--p', f || 0); }
// [stage word, fraction done or null] for any progress message; the analysis stages weighted by the time each took in a browser
const STAGES = {decode: ['Decoding', 0, 0.03], resample: ['Decoding', 0.03, 0.03], spectrogram: ['Decoding', 0.06, 0.02],
  beats: ['Beats', 0.08, 0.14], placer: ['Timing', 0.22, 0.63], rhythm: ['Steps', 0.85, 0.15], steps: ['Steps', 0.22, 0.78]};   // steps: timing and rhythm level by level (bar network)
function stepOf(m){
  if (m.stage == 'load') return m.total && m.done >= m.total ? ['Starting', null] : [`Loading ${mb(m.done)}${m.total ? '/' + mb(m.total) : ''} MB`, m.total ? m.done / m.total : null];
  if (m.stage == 'arrows') return ['Arrows', m.total ? m.done / m.total : null];
  const [text, a, w] = STAGES[m.stage] || [m.text || m.stage || '', 0, 0];
  return [text, a + w * (m.total ? m.done / m.total : 0)]; }
const stepText = m => stepOf(m)[0];
function bar(el, f){ if (f == null) el.removeAttribute('value'); else el.value = f; }   // no fraction: the bar runs without one

const VIDEO = /\.(mp4|m4v|mov|webm|mkv|ogv)$/i;
const isVideoFile = (type, name) => /^video\//.test(type || '') || VIDEO.test(name);
function lengthOf(f){   // the file's own length in seconds, from its metadata (0 if the browser cannot tell)
  return new Promise(ok => { const v = document.createElement('video'), u = URL.createObjectURL(f), end = r => { clearTimeout(t); URL.revokeObjectURL(u); v.removeAttribute('src'); v.load(); ok(r); };
    const t = setTimeout(() => end(0), 15000); v.muted = true; v.preload = 'metadata'; v.onloadedmetadata = () => end(isFinite(v.duration) ? v.duration : 0); v.onerror = () => end(0); v.src = u; }); }
function hasPicture(f){   // a video file this browser can show (an audio-only .webm or .mp4 has no picture: videoWidth 0)
  if (!isVideoFile(f.type, f.name)) return Promise.resolve(false);
  return new Promise(ok => { const v = document.createElement('video'), u = URL.createObjectURL(f), end = r => { clearTimeout(t); URL.revokeObjectURL(u); v.removeAttribute('src'); v.load(); ok(r); };
    const t = setTimeout(() => end(false), 15000); v.muted = true; v.preload = 'metadata'; v.onloadedmetadata = () => end(v.videoWidth > 0); v.onerror = () => end(false); v.src = u; }); }
// A file's whole sound at `rate` Hz. Safari's own decoder stops partway into a big MP4 (80 of 203 s of an 84 MB one) and
// cannot read a MOV's sound at all; for those the AAC track is taken out of the file and decoded on its own.
async function soundOf(f, name, rate){
  let b = await decodeAt(await f.arrayBuffer(), rate).catch(() => null);
  const len = await lengthOf(f), short = x => !x || (len && x.duration < 0.9 * len);   // (a video's picture may run a little longer than its sound: only a big shortfall counts)
  if (short(b) && /^(ftyp|wide|moov|mdat|free)$/.test(new TextDecoder('latin1').decode(await f.slice(4, 8).arrayBuffer()))){
    const a = await aacOf(f).catch(() => null), c = a && await decodeAt(a.adts, rate).catch(() => null);
    // decoders drop a start-up delay of their own from raw frames (Chrome none, Firefox 1024 samples, Safari 2112): only
    // the rest of the edit list's skip is cut, and silence fills in for a decoder that dropped more than that
    if (c && !short(c)) b = cut(c, a.skip - (a.raw - c.duration), a.seconds); }
  if (!b) throw new Error(isVideoFile(f.type, name) ? "Can't read this video: try MP4" : "Can't read this file");
  if (short(b)) throw new Error(`Read ${Math.round(b.duration)} of ${Math.round(len)} s: try Chrome`);
  return b; }
async function aacOf(f){   // an MP4/MOV's AAC sound as ADTS frames, which every browser decodes: {adts, skip, seconds, raw} or null
  const {createFile, MP4BoxBuffer} = await import('./vendor/mp4box-2.5.0/mp4box.all.mjs'), ab = await f.arrayBuffer(), mp4 = createFile();
  mp4.appendBuffer(MP4BoxBuffer.fromArrayBuffer(ab, 0)); mp4.flush();
  const t = mp4.moov && mp4.moov.traks.find(t => t.mdia.hdlr.handler == 'soun'), e = t && t.mdia.minf.stbl.stsd.entries[0];
  const esds = e && (e.esds || ((e.boxes || []).find(b => b.type == 'wave') || {boxes: []}).boxes.find(b => b.type == 'esds'));   // a MOV keeps it in 'wave'
  if (!esds || !t.samples.length) return null;
  const c = esds.esd.findDescriptor(4).findDescriptor(5).data, aot = c[0] >> 3, sfi = (c[0] & 7) << 1 | c[1] >> 7, ch = c[1] >> 3 & 15;
  const p = aot == 5 || aot == 29 ? 1 : aot - 1;   // ADTS names LC (and HE-AAC's LC core), Main, SSR, LTP
  const out = new Uint8Array(t.samples.reduce((n, x) => n + 7 + x.size, 0)), src = new Uint8Array(ab);
  let o = 0;
  for (const x of t.samples){ const n = 7 + x.size;   // a 7-byte ADTS header, then the frame as stored
    out.set([0xFF, 0xF1, p << 6 | sfi << 2 | ch >> 2, (ch & 3) << 6 | n >> 11, n >> 3 & 255, (n & 7) << 5 | 31, 0xFC], o);
    out.set(src.subarray(x.offset, x.offset + x.size), o + 7); o += n; }
  const el = t.edts && t.edts.elst && t.edts.elst.entries[0];   // the edit list: the encoder's priming to drop, the length to keep
  return {adts: out.buffer, raw: t.samples.length * t.samples[0].duration / t.mdia.mdhd.timescale,   // raw: what the frames decode to before any
    // is dropped (all full length: a short last frame in the file's timing still decodes whole)
    skip: el && el.media_time > 0 ? el.media_time / t.mdia.mdhd.timescale : 0, seconds: el ? el.segment_duration / mp4.moov.mvhd.timescale : 0}; }
async function cutVideo(f, map, show = () => {}){   // the picture of video file f at the stretches `map` ([[from, to, at]] seconds), joined, as
  // a new MP4 (H.264, no sound: ITGmania plays the song's own music). Decoded and encoded again by this browser (WebCodecs);
  // null when it cannot (no WebCodecs, or a file MP4Box cannot read, such as WebM).
  if (!self.VideoDecoder || !self.VideoEncoder) return null;
  const {createFile, MP4BoxBuffer, DataStream, Endianness} = await import('./vendor/mp4box-2.5.0/mp4box.all.mjs'), ab = await f.arrayBuffer(), mp4 = createFile();
  mp4.appendBuffer(MP4BoxBuffer.fromArrayBuffer(ab, 0)); mp4.flush();
  const t = mp4.moov && mp4.moov.traks.find(t => t.mdia.hdlr.handler == 'vide'), info = mp4.getInfo().videoTracks[0];
  if (!t || !t.samples.length || !info) return null;
  const ts = t.mdia.mdhd.timescale, el = t.edts && t.edts.elst && t.edts.elst.entries[0], mt = el && el.media_time > 0 ? el.media_time : 0;
  const S = t.samples, pts = x => (x.cts - mt) / ts, src = new Uint8Array(ab), e = t.mdia.minf.stbl.stsd.entries[0], box = e.avcC || e.hvcC || e.vpcC || e.av1C;
  let desc; if (box){ const d = new DataStream(undefined, 0, Endianness.BIG_ENDIAN); box.write(d); desc = new Uint8Array(d.buffer, 8); }   // the box less its header
  const secs = S.reduce((n, x) => n + x.duration, 0) / ts, fps = S.length / secs, bitrate = Math.min(8e6, Math.max(5e5, t.samples_size * 8 / secs));
  const total = map.reduce((n, [a, b]) => n + (b - a), 0) * fps, out = createFile(); let done = 0, err = null, enc = null, track = null, part = 0, fresh = true;   // fresh: the next frame starts a stretch (a key frame)
  const dec = new VideoDecoder({error: x => err = x, output: fr => {
    const [a, b, o] = map[part], p = fr.timestamp / 1e6;
    if (p < a - 1e-3 || p >= b - 1e-3 || err){ fr.close(); return; }
    const g = new VideoFrame(fr, {timestamp: Math.round((p - a + o) * 1e6), duration: Math.round(1e6 / fps)}); fr.close();
    if (!enc){ enc = new VideoEncoder({error: x => err = x, output: (c, m) => {
      if (track == null) track = out.addTrack({timescale: 1e6, width: cfg.width, height: cfg.height, avcDecoderConfigRecord: new Uint8Array(ArrayBuffer.isView(m.decoderConfig.description) ? m.decoderConfig.description.buffer.slice(m.decoderConfig.description.byteOffset, m.decoderConfig.description.byteOffset + m.decoderConfig.description.byteLength) : m.decoderConfig.description).slice().buffer});   // (a fresh buffer: MP4Box reads it from offset 0)
      const d = new ArrayBuffer(c.byteLength); c.copyTo(d); out.addSample(track, d, {duration: c.duration || Math.round(1e6 / fps), dts: c.timestamp, cts: c.timestamp, is_sync: c.type == 'key'}); }});
      enc.configure(cfg); }
    enc.encode(g, {keyFrame: fresh || done % Math.round(2 * fps) == 0}); fresh = false; g.close(); show(Math.min(1, ++done / total)); }});
  dec.configure({codec: info.codec, description: desc});
  const w = (info.video && info.video.width || info.track_width) & ~1, h = (info.video && info.video.height || info.track_height) & ~1;
  let cfg = null; for (const codec of ['avc1.640033', 'avc1.640028', 'avc1.4d401f', 'avc1.42001f']){   // H.264, the highest profile this browser makes
    const c = {codec, width: w, height: h, bitrate, framerate: fps, avc: {format: 'avc'}}; if ((await VideoEncoder.isConfigSupported(c).catch(() => ({}))).supported){ cfg = c; break; } }
  if (!cfg){ dec.close(); return null; }
  const idle = async () => { while (!err && (dec.decodeQueueSize > 8 || (enc && enc.encodeQueueSize > 8))) await new Promise(r => setTimeout(r, 1)); };
  for (part = 0; part < map.length; part++){ const [a, b] = map[part]; fresh = true;
    let k = 0; for (let i = 0; i < S.length && S[i].dts / ts <= a + 1; i++) if (S[i].is_sync && pts(S[i]) <= a + 1e-3) k = i;   // the key frame at or before the stretch
    for (let i = k; i < S.length && (S[i].dts - mt) / ts < b + 0.5 && !err; i++){ await idle();
      dec.decode(new EncodedVideoChunk({type: S[i].is_sync ? 'key' : 'delta', timestamp: Math.round(pts(S[i]) * 1e6), duration: Math.round(S[i].duration / ts * 1e6), data: src.subarray(S[i].offset, S[i].offset + S[i].size)})); }
    await dec.flush(); }
  if (enc) await enc.flush(); dec.close(); if (enc) enc.close();
  if (err) throw err; if (track == null) return null;
  return new Blob([out.getBuffer().buffer], {type: 'video/mp4'}); }   // ponytail: MP4Box writes it fragmented (a small header per frame); ffmpeg, so ITGmania, reads that
function cut(b, skip, seconds){   // b from `skip` seconds in (negative: after that much silence), at most `seconds` long (0: no limit)
  const k = Math.round(skip * b.sampleRate), n = Math.min(b.length - k, seconds ? Math.round(seconds * b.sampleRate) : Infinity), from = Math.max(k, 0), pad = from - k;
  const c = new AudioBuffer({numberOfChannels: b.numberOfChannels, length: n, sampleRate: b.sampleRate});
  for (let i = 0; i < b.numberOfChannels; i++) c.copyToChannel(b.getChannelData(i).subarray(from, from + n - pad), i, pad);
  return c; }
async function decode(f, name){   // the sound, mono at 48 kHz
  // Decoded at 48 kHz, not at the 32 and 22.05 kHz the models read: the browser's resampler cuts the top of the band
  // (at 0.9 of the new Nyquist), so worker.js resamples with a copy of ffmpeg's, which made all the training audio.
  // 48 kHz files decode exactly; 44.1 kHz ones go up to 48 kHz through the browser's resampler, which keeps every band
  // the models hear but not every bit. Given the same samples the worker writes the native generator's .sm byte for
  // byte; the arrows are sensitive to the last bit of the sound, so a file whose decode differs from ffmpeg's (most
  // 44.1 kHz files, MP3s, AAC's last few ms) gets equally good but different arrows. A video's sound decodes the same way.
  return mono(await soundOf(f, name, 48000)); }
async function analyse(s, f, show, sound){   // decode in the page (or take the decode already started), then the worker finds the levels the song carries
  show({stage: 'decode', done: 0, total: 0});
  const w = await (sound || decode(f, s.file));
  const a = s.asked || s;   // listening again uses the title it first had, so the stored .sm stays the same
  return ask({type: 'analyse', id: s.id, wav: w, rate: 48000, title: a.title, artist: a.artist, music: s.music, beats: s.grid || null}, show, [w.buffer], mOf(s)); }   // grid: a cut's beats, from the song it came from
const again = new Map();   // id -> the analysis being redone, shared by every write that found it missing
let writing = Promise.resolve();   // one write at a time: another song's re-analysis must not land between this one's and its write
const serial = f => { const p = writing.then(f); writing = p.catch(() => {}); return p; };
const write = (...a) => serial(() => write1(...a));
async function write1(s, levels, show = () => {}){   // levels: [numbers] or 'all' -> s with those charts (and every one written before)
  // The worker answers with all it has written for this song; after a reload it has none, so the ones already stored are
  // asked for again: a chart depends only on its own steps and seed, so they come back exactly as stored.
  await mload;
  const msg = {type: 'write', id: s.id, levels: levels == 'all' ? 'all' : [...new Set([...writtenOf(s), ...levels])]};
  let r;
  try { r = await ask(msg, show, null, mOf(s)); }
  catch (e) { if (e.code != 'no-analysis') throw e;
    if (!again.has(s.id)) again.set(s.id, audioOf(s.id).then(f => analyse(s, f, show)).finally(() => again.delete(s.id)));
    // the same file gives the same levels, unless the site's models changed since: then the song is what they hear now
    s.levels = (await again.get(s.id)).levels; if (msg.levels != 'all') msg.levels = msg.levels.filter(l => s.levels.some(x => x.level == l));
    r = await ask(msg, show, null, mOf(s)); }
  if (r.written.length >= writtenOf(s).length){ Object.assign(s, {sm: r.sm, chart: r.chart, info: r.info, complete: !!r.complete}); await put(s); }
  if (TM.id == s.id){ TM.charts = TM.charts || performance.now(); if (s.complete) TM.complete = TM.complete || performance.now(); }
  return s; }
const writtenOf = s => s.chart ? s.chart.charts.map(c => c.meter) : [];
const nearest = (levels, want) => levels.reduce((a, b) => Math.abs(b.level - want) < Math.abs(a.level - want) ? b : a);

// ---------------------------------------------------------------- making a song: choose a file, listen, pick a level
function guess(name){   // title and artist from a file name, tidied like generate.tags' fallback
  let s = name.replace(/\.[^.]+$/, '').replace(/^YTDown\.com_YouTube_Media_[\w-]{11}_/, '').replace(/_\d{3}_\d+[pk]( \(\d+\))?$/, '')   // a downloader's prefix, video id, number and quality
    .replace(/[-_ ]+SnapYT\.App$/i, '').replace(/[-_ (]+official[-_ ]+(hd[-_ ]+)?(music[-_ ]+|lyric[-_ ]+)?(video|audio|visualizer)\)?$/i, '');
  if (!/[\s_]/.test(s)) s = s.replace(/\b([Ii])-m\b/g, "$1'm").replace(/-/g, ' ');   // words joined by hyphens only
  s = s.replace(/_/g, ' '); const stem = s;
  s = s.replace(/^\s*(\d{1,3}\s*[-._ ]\s*)+/, '').trim() || stem;
  s = s.replace(/\(ID[:\s]*\d+\)/g, '').split(' // ')[0].replace(/^[\s*|\-_~]+|[\s*|\-_~]+$/g, '') || stem;
  const m = s.match(/^(.+?)\s+-\s+(.+)$/);   // "Artist - Title"
  return m ? {artist: m[1].trim(), title: m[2].trim()} : {artist: '', title: s}; }
const safeName = t => { const n = [...t.replace(/[^\p{L}\p{N}_ .'()&!+-]/gu, '_')].slice(0, 100).join('').replace(/^[.\s]+|[.\s]+$/g, '') || 'song';   // a folder name: no '.'/'..', not too long,
  return /^(con|prn|aux|nul|com\d|lpt\d)$/i.test(n) ? n + '_' : n; };   // no comma (it separates #BGCHANGES entries), no Windows device name
const clean = t => t.replace(/[;:#\\]/g, ' ').replace(/\/(?=\/)/g, '/ ').trim();   // as generate.clean: characters with a meaning inside a .sm
const brief = m => String(m || '').trim().split('\n').pop().slice(0, 140);   // one short line, never a traceback
let busy = false, TM = {}, openRow = null;   // TM: when each step of the last makeFromFile ended (performance.now)
const LISTEN = 0.85;   // the share of a new song's bar before its arrows (analysis, then every level's arrows)
function listening(m){ const [t, f] = stepOf(m); $('ptext').textContent = t;
  bar($('bar'), f == null || m.stage == 'load' ? f : m.stage == 'arrows' ? LISTEN + (1 - LISTEN) * f : LISTEN * f); }
async function makeSong(f, o = {}){   // -> the saved song, its levels known and every one written. o: title, artist; method (else the picker's), hide, sha
  if (busy) throw new Error('Busy');
  busy = true; TM = {t0: performance.now()};
  const fn = guess(f.name);
  $('title').value = o.title || fn.title; $('artist').value = o.artist || fn.artist; $('work').hidden = false;
  $('fname').textContent = `${f.name} · ${(f.size / 1e6).toFixed(1)} MB`; $('ptext').className = ''; listening({stage: 'decode', done: 0, total: 0});
  const sound = decode(f, f.name); sound.catch(() => {});   // decodes while the worker reads the tags
  try {
    await mload;   // the method: the one asked for, else the picker's - or, hiding it, any of them at random
    const blind = METHODS.length > 0 && (o.hide ?? (!o.method && hideOn())), m = METHODS.length ? o.method || (blind ? anyOf(METHODS).id : method) : null;
    // the file's own title and artist beat the ones guessed from its name, but not ones typed meanwhile
    const tags = () => ask({type: 'tags', id: 'tags' + TM.t0, file: f}, listening, null, m);   // (listening: the worker may still be loading)
    const t = await (m ? serial(tags) : tags()).catch(() => ({}));   // (with methods, in its turn: starting another method's worker must not cut off a write)
    for (const k of ['title', 'artist']) if (t[k] && !o[k] && $(k).value == fn[k]) $(k).value = t[k];
    const video = await hasPicture(f) ? ((f.name.match(/\.(\w+)$/) || [, 'mp4'])[1].toLowerCase()).replace(/^m4v$/, 'mp4') : '';
    if (isVideoFile(f.type, f.name) && !video) $('fname').textContent += ' · no picture';
    const title = clean($('title').value) || 'Untitled', artist = clean($('artist').value) || 'Unknown artist', safe = safeName(title).replace(/\.app$/i, '');
    const s = {id: Date.now().toString(36) + Math.random().toString(36).slice(2, 8), title, artist, asked: {title, artist}, file: f.name, size: f.size, video,
               music: safe + (/\.og[ga]$/i.test(f.name) && !/OpusHead/.test(new TextDecoder('latin1').decode(await f.slice(0, 80).arrayBuffer())) ? '.ogg' : '.wav'), levels: null, sm: '', chart: null, info: {}, complete: false, created: Date.now()};
    TM.id = s.id; if (m) Object.assign(s, {method: m}, blind && {hide: true}); if (o.sha) s.sha = o.sha; if (o.grid) s.grid = o.grid; if (o.vcut) s.vcut = {ext: o.vcut.ext, map: o.vcut.map};
    const r = await serial(() => analyse(s, f, listening, sound));
    TM.levels = performance.now();
    if (!r.levels.length) throw new Error('No steps found');
    // a title typed while it listened is the song's title (the .sm is renamed on the way out)
    Object.assign(s, {levels: r.levels, info: r.info, title: clean($('title').value) || title, artist: clean($('artist').value) || artist});
    // every level's arrows now, so the song arrives complete (Skye: all levels, everything at once, as long as it is fast)
    await put(s, f); if (o.vcut){ blobs.set(vkey(s.id), o.vcut.file); if (saved.has(s.id)) await tx('readwrite', t => t.objectStore('audio').put(o.vcut.file, vkey(s.id))).catch(storageNote); }
    await write(s, 'all', listening); $('work').hidden = true; openRow = s.id; await refresh();
    const b = $('songs').querySelector(`li[data-id="${s.id}"] .lvb.on`); if (b && $('stage').hidden) b.focus();
    return s;
  } catch (e) { $('ptext').textContent = brief(e.message); $('ptext').className = 'err'; bar($('bar'), 0); throw e; }
  finally { busy = false; } }
async function playLevel(s, level, b){   // write the level if it is not written yet, then open the player on it
  store.set('level', level);
  if (!writtenOf(s).includes(level)){ const box = b && b.closest('.pick'), msg = box && box.querySelector('.msg');
    if (box){ box.querySelectorAll('button').forEach(x => { x.disabled = true; x.classList.toggle('on', x === b); }); b.classList.add('busy'); }
    try { await write(s, [level], m => { if (msg) msg.textContent = stepText(m); if (b) b.style.setProperty('--p', stepOf(m)[1] || 0); }); }
    catch (e) { if (msg){ msg.textContent = brief(e.message); msg.classList.add('err'); } if (box) box.querySelectorAll('button').forEach(x => x.disabled = false); if (b) b.classList.remove('busy'); throw e; } }
  return open(s.id, level); }
async function makeFromFile(f, o = {}){   // for automation: listen, write one level (o.level or the nearest carried), play. o.method: by that method
  const s = await makeSong(f, o);
  await playLevel(s, nearest(s.levels, o.level == null ? store.get('level', 5) : o.level).level);
  return s.id; }
// The queue: any number of files (or cuts) wait their turn; one song is made at a time, the next as soon as it is done.
const queue = [], failed = []; let making = null;   // making: the {f, o} taken from the queue and being made now   // queue: [{f, o}] not started; failed: [{name, why}], shown until removed
function showQueue(){
  const q = queue.map((x, i) => chip(x.o.title || x.f.name, () => { queue.splice(i, 1); showQueue(); })),
    bad = failed.map((x, i) => Object.assign(chip(`${x.name}: ${x.why}`, () => { failed.splice(i, 1); showQueue(); }), {className: 'chip err'}));
  $('queue').replaceChildren(...(q.length ? [Object.assign(document.createElement('span'), {className: 'dim small hv', textContent: 'Next'}), ...q] : []), ...bad);
  $('queue').hidden = !q.length && !bad.length; }
async function pump(){
  while (!busy && queue.length){ making = queue.shift(); const {f, o} = making; showQueue();
    try { const s = await makeSong(f, o); if (o.open != null && $('stage').hidden) await playLevel(s, nearest(s.levels, o.open).level); }   // (o.open: another())
    catch (e) { failed.push({name: o.title || f.name, why: brief(e.message)}); }
    finally { making = null; } }
  showQueue(); }
function choose(files, o = {}){ for (const f of files) queue.push({f, o}); showQueue(); pump(); }
$('file').onchange = e => { choose([...e.target.files]); e.target.value = ''; };
addEventListener('dragover', e => { e.preventDefault(); if ($('home').hidden) e.dataTransfer.dropEffect = 'none'; else $('drop').classList.add('over'); });
addEventListener('dragleave', () => $('drop').classList.remove('over'));
addEventListener('drop', e => { e.preventDefault(); $('drop').classList.remove('over'); if (!$('home').hidden) choose([...e.dataTransfer.files]); });

// ---------------------------------------------------------------- library: every song, and the level picker of the open one
function block(l, have){   // a level as a chunky block in its difficulty's colour; outlined until written
  const b = document.createElement('button'); b.className = 'lvb' + (have.includes(l.level) ? '' : ' todo'); b.dataset.lv = l.level; b.style.setProperty('--c', SLOTC[l.slot]);
  b.title = `${SLOTS[l.slot]} ${l.level} · ${l.steps} steps`; return b; }
function picker(s){   // the levels this song carries, grouped under DDR's names, with how busy each is
  const d = document.createElement('div'), best = nearest(s.levels, store.get('level', 5)), have = writtenOf(s);
  d.className = 'pick';
  for (let slot = 0; slot < 5; slot++){ const ls = s.levels.filter(l => l.slot == slot); if (!ls.length) continue;
    const g = document.createElement('div'), n = document.createElement('span'), r = document.createElement('div'); g.className = 'grp'; r.className = 'row';
    n.textContent = SLOTS[slot]; n.style.setProperty('--c', SLOTC[slot]); g.append(n, r);
    for (const l of ls){ const b = block(l, have); if (l === best) b.classList.add('on');
      b.innerHTML = `<b>${l.level}</b><small>${(+l.steps_per_second).toFixed(1)}/s</small>`; r.append(b); }
    d.append(g); }
  const p = document.createElement('p'); p.className = 'msg'; d.append(p); return d; }
const sorted = () => [...mem.values()].sort((a, b) => b.created - a.created);
async function refresh(){ await list(); render(); }
function render(){   // the song list as a music wheel: the lit row (openRow) holds the level picker and the downloads
  const rows = sorted(); if (!rows.some(s => s.id == openRow)) openRow = rows.length ? rows[0].id : null;
  $('songs').replaceChildren(...rows.map(s => { const li = document.createElement('li'); li.dataset.id = s.id; li.classList.toggle('on', s.id == openRow);
    li.innerHTML = '<button data-a="play" class="ttl"><b></b><span></span><span class="mt"></span></button>';
    const t = li.querySelector('.ttl'); t.querySelector('b').textContent = s.title; t.querySelector('span').textContent = s.artist;
    if (s.video || s.vcut) t.querySelector('span').insertAdjacentHTML('beforeend', '<i class="tag">Video</i>');
    t.querySelector('span').prepend(mtag(s));   // (first: the end of this line is cut short when the row is closed)
    t.querySelector('.mt').innerHTML = s.levels.map(l => `<i style="--c:${SLOTC[l.slot]}">${+l.level}</i>`).join('');
    if (s.id == openRow){ li.append(picker(s)); li.insertAdjacentHTML('beforeend', '<div class="row acts"><button data-a="zip" title="Unzip into ITGmania/Songs/&lt;pack&gt;/">Download</button>'
      + '<button data-a="sm">.sm</button><button data-a="cut" title="Keep only the parts you choose, as a new song">Cut</button><button data-a="del">Delete</button></div>');
      if (METHODS.length > 1){ const m = nextMethod(s), blind = hideOn();
        act(li, 'more', blind ? 'Make with another method' : 'Make with ' + mName(method), !m, m ? 'This song again, as a new song next to this one, made by ' + (blind ? 'a method it does not have yet' : 'the method chosen on the left')
          : blind ? 'This song is already made with every method' : 'This song is already made with that method: choose another on the left');
        if (versions(s).length > 1) act(li, 'cmp', 'Compare', false, 'This song by each method, side by side'); } }
    return li; }));
  $('wheel').hidden = !rows.length; $('home').classList.toggle('solo', !rows.length); byMethod(); }
function act(li, a, text, off, title){ const b = Object.assign(document.createElement('button'), {textContent: text, disabled: off, title}); b.dataset.a = a; li.querySelector('.acts').lastChild.before(b); }   // a button before Delete
function select(id){ openRow = id; render(); const b = $('songs').querySelector('li.on .lvb.on');
  if (b){ b.focus(); b.closest('li').scrollIntoView({block: 'nearest'}); } }
function wheel(code){   // keys on the song list: up/down picks a song, left/right a level, Enter plays it -> true when used
  const rows = [...$('songs').children], i = rows.findIndex(li => li.classList.contains('on'));
  if (i < 0 || !/^(ArrowUp|ArrowDown|ArrowLeft|ArrowRight|Enter)$/.test(code)) return false;
  const inside = rows[i].contains(document.activeElement), bs = [...rows[i].querySelectorAll('.lvb')], k = bs.indexOf(document.activeElement);
  if (code == 'Enter'){ const b = rows[i].querySelector('.lvb.on'); if (document.activeElement != document.body || !b) return false; b.click(); return true; }   // on a button, Enter is its own click
  if (!inside || (k < 0 && /Left|Right/.test(code))){ select(openRow); return true; }
  if (/Up|Down/.test(code)){ const j = i + (code == 'ArrowUp' ? -1 : 1); if (rows[j]) select(rows[j].dataset.id); return true; }
  bs[(k + (code == 'ArrowLeft' ? bs.length - 1 : 1)) % bs.length].focus(); return true; }
async function zipButton(b, id, smOnly){ const mains = await askLevels(await getSong(id)); if (!mains) return;
  const t = b.textContent; b.disabled = true; b.classList.add('busy');
  const show = (text, f) => { b.textContent = f == null ? text : `${text} ${Math.round(100 * f)}%`; b.style.setProperty('--p', f || 0); };
  try { const s = await getSong(id);
    if (smOnly){ if (!s.complete) await write(s, 'all', m => show(stepText(m), m.stage == 'arrows' && m.total ? m.done / m.total : null));
      download(new Blob([smOut(s, undefined, undefined, mains)], {type: 'text/plain'}), folderOf(s) + '.sm'); }
    else download(await exportZip(id, show, mains), folderOf(s) + '.zip'); }
  catch (e) { alert('Download failed: ' + brief(e.message)); }
  b.disabled = false; b.classList.remove('busy'); b.textContent = t; refresh(); if (song && song.id == id){ setChart(song.chart); diffButtons(); } }
$('songs').onclick = async e => { const b = e.target.closest('button'); if (!b) return; const id = b.closest('li').dataset.id, s = mem.get(id), a = b.dataset.a;
  if (b.dataset.lv) playLevel(s, +b.dataset.lv, b).catch(() => {});
  if (a == 'play') select(id);
  if (a == 'zip' || a == 'sm') zipButton(b, id, a == 'sm');
  if (a == 'cut') openTrim(id).catch(e => { $('trimm').textContent = brief(e.message); });
  if (a == 'more'){ b.disabled = true; another(id).catch(e => alert(brief(e.message))); }   // (disabled at once: a double click must not queue it twice)
  if (a == 'cmp') compare(s, nearest(s.levels, store.get('level', 5)).level);
  if (a == 'del' && confirm(`Delete “${s.title}”?`)){ await del(id); refresh(); } };
$('dl').onclick = () => song && zipButton($('dl'), song.id);
$('b-cmp').onclick = () => song && compare(song, cur ? cur.meter : store.get('level', 5));

// ---------------------------------------------------------------- cut: keep only the parts of a song you choose, as a new song
// Choose parts to keep by dragging across them, and change one by dragging its edge (Start part / End part buttons, to mark them while listening, went 12-08:
// Skye found them confusing, and a drag does the same). Their ends snap to the song's beats (from its chart; bar lines until 12-08: Skye wanted finer than 2-3 s), so the beat
// carries on across a join; finer than a beat would put the steps after a join off the music. A click plays from there; a
// drag plays each beat it reaches and shows that frame of a music video, which otherwise follows what is heard.
// "Make chart" joins the parts with a 30 ms crossfade and queues the result as a new song, "<title> (cut)", listened to
// and written from scratch: it gets its own levels and plays and downloads like any other. Only the sound is kept.
const XF = 0.03;   // seconds of crossfade at each join
const TR = {s: null, b: null, env: null, bars: [], beats: [], parts: [], drag: null, src: null, t0: 0, from: 0, map: null,
  at: 0, look: null, edge: null, blip: null, url: null};   // at: the playhead when stopped; look: the time under a hovering or dragging pointer
const mmss = t => `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, '0')}`;
function mergeParts(ps){   // sorted, with overlapping or touching parts made one
  const out = [];
  for (const [a, b] of [...ps].sort((x, y) => x[0] - y[0])){ const l = out[out.length - 1]; if (l && a <= l[1] + 1e-6) l[1] = Math.max(l[1], b); else out.push([a, b]); }
  return out; }
function joinParts(b, parts){   // the parts [[from, to] seconds] of AudioBuffer b one after another, each join a linear crossfade of XF centred on it
  const r = b.sampleRate, h = Math.round(XF * r / 2), lens = parts.map(([a, e]) => Math.round(e * r) - Math.round(a * r)), n = lens.reduce((s, x) => s + x, 0);
  const out = new AudioBuffer({numberOfChannels: b.numberOfChannels, length: Math.max(n, 1), sampleRate: r});
  for (let c = 0; c < b.numberOfChannels; c++){ const src = b.getChannelData(c), dst = out.getChannelData(c);
    for (let p = 0, o = 0; p < parts.length; o += lens[p++]){ const s0 = Math.round(parts[p][0] * r), len = lens[p];
      for (let i = -h; i < len + h; i++){ const k = s0 + i, d = o + i; if (k < 0 || k >= src.length || d < 0 || d >= n) continue;
        dst[d] += src[k] * Math.min(1, (i + h) / (2 * h), (len + h - i) / (2 * h)); } } }
  return out; }
function envelope(b, per = 5){   // loudness of every 1/per s in decibels, scaled so the song's quietest tenth sits at the bottom and its loudest at the top
  const r = b.sampleRate / per, n = Math.ceil(b.length / r), e = new Float32Array(n), cnt = new Float32Array(n);
  for (let c = 0; c < b.numberOfChannels; c++){ const x = b.getChannelData(c); for (let i = 0; i < x.length; i += 4){ const j = (i / r) | 0; e[j] += x[i] * x[i]; cnt[j]++; } }
  for (let j = 0; j < n; j++) e[j] = 10 * Math.log10(e[j] / (cnt[j] || 1) + 1e-10);
  const s = [...e].sort((p, q) => p - q), lo = s[Math.floor(0.1 * (n - 1))], hi = s[n - 1];
  return e.map(v => Math.max(0.03, Math.min(1, (v - lo) / (hi - lo || 1)))); }
function snap(t){   // the nearest beat (or the song's start or end)
  if (!TR.beats.length) return t;
  return [0, ...TR.beats.filter(x => x > 0 && x < TR.b.duration), TR.b.duration].reduce((a, x) => Math.abs(x - t) < Math.abs(a - t) ? x : a); }
function showParts(){ const D = TR.b ? TR.b.duration : 0, kept = TR.parts.reduce((s, [a, b]) => s + b - a, 0);
  $('trimp').replaceChildren(...TR.parts.map((p, i) => chip(`${mmss(p[0])}–${mmss(p[1])}`, () => { TR.parts.splice(i, 1); showParts(); })));
  $('trimp').querySelectorAll('.chip').forEach((c, i) => { c.title = 'Play this part'; c.onclick = e => { if (e.target == c) playTrim(TR.b, TR.parts[i][0]); }; });
  $('trimm').textContent = !TR.b ? 'Loading' : (TR.parts.length ? `Keeping ${mmss(kept)} of ${mmss(D)}` : `${mmss(D)} · nothing chosen yet`) + (TR.beats.length ? '' : ' · no beats known: parts do not snap');
  $('trimgo').disabled = $('trimplay').disabled = !TR.parts.length; $('trimpl').disabled = !TR.b; }
async function openTrim(id){
  const s = await getSong(id); stopTrim();
  Object.assign(TR, {s, b: null, env: null, parts: [], drag: null, at: 0, look: null, bars: s.chart ? s.chart.beats.filter(x => x[1]).map(x => x[0]) : [], beats: s.chart ? s.chart.beats.map(x => x[0]) : []});
  $('trim-h').textContent = 'Cut · ' + s.title; showParts(); $('trimd').showModal(); trimLoop();
  const f = await audioOf(id), vf = await videoOf(s).catch(() => null), v = $('trimv'); dropTrimVideo();
  if (vf && TR.s === s){ TR.url = URL.createObjectURL(vf); v.src = TR.url; v.hidden = false; v.play().catch(() => {}); }
  $('trimkv').hidden = !vf; $('trimkeep').checked = true;   // keep the video with the cut: on unless unticked (it is stored again, whole)
  if (vf) $('trimkv').querySelector('span').textContent = `Keep the video (${Math.max(1, Math.round(vf.size / 1e6))} MB more in this browser)`;   // phones load a video only once it plays (muted, it may); trimVideo pauses it
  const b = await soundOf(f, s.file, 48000);
  if (TR.s === s){ Object.assign(TR, {b, env: envelope(b)}); showParts(); } }
function dropTrimVideo(){ const v = $('trimv'); v.pause(); v.hidden = true; v.removeAttribute('src'); v.load(); if (TR.url) URL.revokeObjectURL(TR.url); TR.url = null; }
function stopTrim(){ hush(); const s = TR.src, t = s ? trimNow() : null; TR.src = null; if (s) try { s.stop(); } catch (e) {} if (t != null) TR.at = t; }   // the playhead stays where it stopped
function playTrim(buf, from, map = null){ stopTrim(); ac = ac || new AudioContext(); ac.resume(); if (!map) TR.at = from;
  const s = ac.createBufferSource(); s.buffer = buf; s.connect(ac.destination); s.start(0, from); s.onended = () => { if (TR.src === s) stopTrim(); };
  Object.assign(TR, {src: s, t0: ac.currentTime, from, map}); }
function trimNow(){   // where in the song the sound being heard comes from (null: past the end of a played cut)
  const u = Math.max(TR.from, TR.from + ac.currentTime - TR.t0 - (ac.outputLatency || 0)); if (!TR.map) return Math.min(u, TR.b.duration);
  return along(TR.map, u); }
const trimPos = () => TR.src ? trimNow() : TR.at;
const toggleTrim = () => { if (!TR.b) return; if (TR.src) stopTrim(); else playTrim(TR.b, TR.at >= TR.b.duration - 0.05 ? 0 : TR.at); };
function toBar(d){   // the playhead to the next (d = 1) or previous (-1) bar line; 2 seconds when there are none
  const t = trimPos(); if (t == null || !TR.b) return; const D = TR.b.duration, L = [0, ...TR.bars.filter(x => x > 0 && x < D), D];
  const to = !TR.bars.length ? Math.max(0, Math.min(D, t + 2 * d)) : d > 0 ? L.find(x => x > t + 0.05) ?? D : L.findLast(x => x < t - 0.05) ?? 0;
  if (TR.src) playTrim(TR.b, to); else TR.at = to; }
function blip(t){   // while a drag moves: the music from the beat under it (anywhere, without beats), on until the drag ends;
  TR.want = snap(t); if (TR.want === TR.edge) return;   // a new place blends in over 30 ms, and at most every 90 ms, so a fast sweep does not stutter
  clearTimeout(TR.later); const wait = TR.last + 90 - performance.now();
  if (wait > 0){ TR.later = setTimeout(() => { if (TR.drag) blip(t); }, wait); return; }   // the last place reached is always heard
  TR.last = performance.now(); TR.edge = TR.want; ac = ac || new AudioContext(); ac.resume();
  const c = ac.currentTime, s = ac.createBufferSource(), g = ac.createGain(); hush(c);
  g.gain.setValueAtTime(0, c); g.gain.linearRampToValueAtTime(1, c + 0.03);
  s.buffer = TR.b; s.connect(g); g.connect(ac.destination); s.start(c, Math.min(TR.edge, TR.b.duration - 0.01)); TR.blip = {s, g}; }
function hush(c = ac?.currentTime){ clearTimeout(TR.later); const b = TR.blip; TR.blip = null; if (!b) return;   // the drag's sound fades out (no click)
  try { b.g.gain.cancelScheduledValues(c); b.g.gain.setValueAtTime(b.g.gain.value, c); b.g.gain.linearRampToValueAtTime(0, c + 0.03); b.s.stop(c + 0.03); } catch (x) {} }
function trimVideo(){   // the music video shows what is heard, or the frame under the pointer when nothing plays
  const v = $('trimv'); if (v.hidden || v.readyState < 1 || v.seeking || !TR.b) return;
  const t = vtime(TR.s, TR.src ? trimNow() : TR.look ?? TR.at); if (t == null) return;
  if (TR.src){ if (v.paused){ v.currentTime = t; v.play().catch(() => {}); } else if (Math.abs(v.currentTime - t) > 0.2) v.currentTime = t; }   // a join of a played cut jumps
  else { if (!v.paused) v.pause(); if (Math.abs(v.currentTime - t) > 0.03) v.currentTime = t; } }
const trimAt = e => { const r = $('trimc').getBoundingClientRect(); return Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)) * TR.b.duration; };
function trimLoop(){ if (!$('trimd').open) return; drawTrim(); trimVideo();
  const p = $('trimpl'), t = $('trimt'), pl = TR.src ? 'Pause' : 'Play', tt = TR.b ? `${mmss(trimPos() ?? TR.at)} / ${mmss(TR.b.duration)}` : '';
  if (p.textContent != pl) p.textContent = pl; if (t.textContent != tt) t.textContent = tt; requestAnimationFrame(trimLoop); }
function drawTrim(){   // the song's loudness, bar lines, the kept parts lit, the part being dragged, where it plays
  const c = $('trimc'), w = c.clientWidth, h = c.clientHeight, k = devicePixelRatio || 1;
  if (c.width != Math.round(w * k) || c.height != Math.round(h * k)){ c.width = Math.round(w * k); c.height = Math.round(h * k); }
  const x = c.getContext('2d'); x.setTransform(k, 0, 0, k, 0, 0); x.clearRect(0, 0, w, h);
  if (!TR.b) return;
  const D = TR.b.duration, X = t => t / D * w, E = TR.env, d = TR.drag, sel = d && d.to != null ? [snap(Math.min(d.t, d.to)), snap(Math.max(d.t, d.to))] : null;
  for (const [a, b] of TR.parts){ x.fillStyle = 'rgba(255,255,255,.10)'; x.fillRect(X(a), 0, X(b) - X(a), h);
    x.fillStyle = 'rgba(255,255,255,.75)'; for (const e of [X(a), X(b) - 2]){ x.fillRect(e, 0, 2, h); x.fillRect(e - 2, h / 2 - 12, 6, 24); } }   // each edge a handle to drag
  if (sel){ x.fillStyle = 'rgba(255,255,255,.06)'; x.fillRect(X(sel[0]), 0, X(sel[1]) - X(sel[0]), h); }
  if (TR.beats.length > 1 && X(TR.beats[1]) - X(TR.beats[0]) >= 6){ x.fillStyle = 'rgba(255,255,255,.035)'; for (const t of TR.beats) x.fillRect(Math.round(X(t)), 0, 1, h); }   // beats, where far enough apart to see
  x.fillStyle = 'rgba(255,255,255,.07)'; for (const t of TR.bars) x.fillRect(Math.round(X(t)), 0, 1, h);
  for (let i = 0; i < w; i++){ const j0 = Math.floor(i / w * E.length), j1 = Math.max(j0 + 1, Math.floor((i + 1) / w * E.length)), t = (i + 0.5) / w * D;
    let m = 0; for (let j = j0; j < j1; j++) m = Math.max(m, E[j]);
    x.fillStyle = TR.parts.some(([a, b]) => t >= a && t < b) ? '#f2f2f2' : sel && t >= sel[0] && t < sel[1] ? '#bdbdbd' : '#5c5c5c';
    const y = Math.max(1, m * (h / 2 - 4)); x.fillRect(i, h / 2 - y, 1, 2 * y); }
  const now = trimPos();
  if (TR.look != null && !TR.drag){ x.fillStyle = 'rgba(255,255,255,.35)'; x.fillRect(Math.round(X(TR.look)), 0, 1, h); }
  if (now != null){ x.fillStyle = TR.src ? '#ff5470' : '#ffffff'; x.fillRect(X(now) - 1, 0, 2, h); } }
function edgeAt(e){   // the edge of a kept part within reach of the pointer, {i, side: 0 its start, 1 its end}, or null
  const r = $('trimc').getBoundingClientRect(), D = TR.b.duration; let best = null, near = e.pointerType == 'mouse' ? 6 : 14;
  TR.parts.forEach((p, i) => p.forEach((t, side) => { const dx = Math.abs(r.left + t / D * r.width - e.clientX); if (dx <= near){ near = dx; best = {i, side}; } }));
  return best; }
$('trimc').onpointerdown = e => { if (!TR.b) return; $('trimc').setPointerCapture(e.pointerId); const g = edgeAt(e);
  if (g){ stopTrim(); TR.edge = null; } TR.drag = g ? {edge: g} : {x: e.clientX, t: trimAt(e), to: null}; };
$('trimc').onpointermove = e => { if (!TR.b) return; const t = trimAt(e), d = TR.drag;
  if (d && d.edge){ const p = TR.parts[d.edge.i], v = snap(t);   // an edge dragged: to the bar line under the pointer, the part kept over half a second
    if (d.edge.side ? v - p[0] > 0.5 : p[1] - v > 0.5){ p[d.edge.side] = v; showParts(); } TR.look = p[d.edge.side]; blip(t); return; }
  if (!d) $('trimc').style.cursor = edgeAt(e) ? 'ew-resize' : '';   // the ↔ cursor over an edge
  if (d && (d.to != null || Math.abs(e.clientX - d.x) > 4)){ if (d.to == null){ stopTrim(); TR.edge = null; } d.to = t; TR.look = snap(t); blip(t); }   // a drag: hear and see where it ends
  else if (!d && e.pointerType == 'mouse') TR.look = t; };
$('trimc').onpointerleave = () => { if (!TR.drag){ TR.look = null; $('trimc').style.cursor = ''; } };
$('trimc').onpointerup = e => { const d = TR.drag; TR.drag = null; hush(); TR.look = e.pointerType == 'mouse' && TR.b ? trimAt(e) : null; if (!d) return;
  if (d.edge){ TR.parts = mergeParts(TR.parts); TR.at = TR.parts[Math.min(d.edge.i, TR.parts.length - 1)][0]; return showParts(); }   // (dragged over another part: the two become one)
  if (d.to == null) return playTrim(TR.b, trimAt(e));   // a click: listen from there
  d.to = trimAt(e); const a = snap(Math.min(d.t, d.to)), b = snap(Math.max(d.t, d.to));
  if (b - a > 0.5){ TR.parts = mergeParts([...TR.parts, [a, b]]); TR.at = a; showParts(); } };   // the playhead to the new part's start: Play hears it
$('trimc').onpointercancel = () => { TR.drag = null; TR.look = null; hush(); };
$('trimpl').onclick = toggleTrim;
$('trimv').onerror = () => { if (TR.url) $('trimv').hidden = true; };   // a picture this browser cannot show: the sound alone
$('trimplay').onclick = () => playTrim(joinParts(TR.b, TR.parts), 0, cutMap(TR.parts));
$('trimd').addEventListener('keydown', e => {   // Space plays or pauses, ← → a bar
  const k = {Space: toggleTrim, ArrowLeft: () => toBar(-1), ArrowRight: () => toBar(1)}[e.code];
  if (!k || e.repeat || e.metaKey || e.ctrlKey || e.target.matches('input, select, textarea')) return; e.preventDefault(); if (e.target.tagName == 'BUTTON') e.target.blur(); k(); });
$('trimd').addEventListener('close', () => { stopTrim(); dropTrimVideo(); });
$('trimgo').onclick = async () => { const s = TR.s, grid = [];
  // the song's own beats carried across the joins (parts start and end on its beats): a short cut, or one of a part where
  // the beat is hard to hear, is not heard again from scratch (a 27 s cut of Bonfire came out at 101 BPM, not 81, 12-03)
  if (TR.beats.length) for (let i = 0, o = 0; i < TR.parts.length; o += TR.parts[i][1] - TR.parts[i][0], i++)
    for (const [t, d] of s.chart.beats) if (t >= TR.parts[i][0] - 1e-3 && t < TR.parts[i][1] - 1e-3) grid.push([+(t - TR.parts[i][0] + o).toFixed(4), d ? 1 : 0]);
  const f = new File([wav(joinParts(TR.b, TR.parts))], `${safeName(s.title)} (cut).wav`, {type: 'audio/wav'});
  const vf = $('trimkeep').checked && await videoOf(s).catch(() => null), vcut = vf && {file: vf, ext: s.video || s.vcut.ext, map: cutMap(TR.parts, s.vcut && s.vcut.map)};
  $('trimd').close(); choose([f], {title: s.title + ' (cut)', artist: s.artist, grid: grid.length >= 8 ? grid : null, vcut}); };

// ---------------------------------------------------------------- the player
const cv = $('c'), g = cv.getContext('2d');
let W = 0, H = 0, dpr = 1;
function fit(){ dpr = Math.min(2, Math.max(1, devicePixelRatio || 1));   // at most 2 canvas pixels per screen point: a 3x phone screen has 2.25 times the pixels to fill for little visible gain
  W = innerWidth; H = innerHeight; cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr); }
addEventListener('resize', fit); fit();
cv.addEventListener('click', () => { if (dragged){ dragged = false; return; } if (performance.now() - tapAt < 600) return; if (cur && buf) src ? pause() : play(); });   // as Space (and the only way on a touch screen)
// Drag to seek (Options, off by default): press on the progress bar along the top (drawn thicker) and move: the song
// follows the pointer across the screen's width, paused while held and playing again on release if it was. A press
// elsewhere still plays or pauses.
const BAR = 16;   // px from the top that count as the bar
let drag = null, dragged = false;
const scrub = e => { pausedAt = Math.max(0, Math.min(buf.duration, e.clientX / W * buf.duration)); rewind(pausedAt); syncVideo(true); };
cv.addEventListener('pointerdown', e => { if (!opt.drag || !cur || !buf || e.clientY >= BAR) return;
  drag = {was: !!src}; dragged = true; cv.setPointerCapture(e.pointerId); pause(); reset(); scrub(e); });
cv.addEventListener('pointermove', e => { cv.style.cursor = opt.drag && (drag || e.clientY < BAR) ? 'ew-resize' : ''; if (drag) scrub(e); });
// Touch screens: while the song plays, the screen below its top fifth is four tap zones, a quarter of its width each
// (← ↓ ↑ → from left to right; a finger kept down holds a freeze). A tap in the top fifth is a click: it pauses.
cv.addEventListener('pointerdown', e => { if (e.pointerType != 'touch' || !src || e.clientY < H / 5) return;
  const c = Math.min(3, e.clientX / W * 4 | 0); taps.set(e.pointerId, c); tapAt = performance.now(); step(c, e.timeStamp); });   // every finger a step: two thumbs may drum one arrow
for (const t of ['pointerup', 'pointercancel']) cv.addEventListener(t, e => { if (taps.delete(e.pointerId)) tapAt = performance.now(); });
cv.addEventListener('contextmenu', e => e.preventDefault());   // a long press is a held freeze, not a menu
const letGo = () => { if (drag && drag.was) play(); drag = null; };
cv.addEventListener('pointerup', letGo); cv.addEventListener('pointercancel', () => { letGo(); dragged = false; });   // no click follows a cancel
// The field is drawn in StepMania's units: a 480-unit-high screen, 64-unit lanes, 64 units per beat at X1.
const COLS = [-96, -32, 32, 96], ROT = [Math.PI / 2, 0, Math.PI, -Math.PI / 2];   // Left, Down, Up, Right
// arrow colour by note value, as StepMania's and ITG's note skins colour them (light, dark); 192nds and anything finer grey
const QCOL = {4: ['#ff6b7a', '#d92743'], 8: ['#6aa5ff', '#2a62e0'], 12: ['#c58bff', '#8a3fe0'], 16: ['#ffe27a', '#e0a514'], 24: ['#ff8fd8', '#d63fa6'],
  32: ['#ffb36b', '#e0741f'], 48: ['#7ff0f0', '#1fb3b3'], 64: ['#6bea9c', '#1fa85a']};
const COLOR = q => QCOL[q] || ['#c8ccd6', '#7a8090'];
// timing windows in seconds, as in the arcade game: name, colour, points
const WINS = [[0.0225, 'MARVELOUS', '#8ff7ff', 3], [0.045, 'PERFECT', '#ffe680', 3], [0.09, 'GREAT', '#7dff9a', 2], [0.135, 'GOOD', '#8fb6ff', 1], [0.18, 'ALMOST', '#ffa8e4', 0]];
const TURNS = {none: [0, 1, 2, 3], mirror: [3, 2, 1, 0], left: [1, 3, 0, 2], right: [2, 0, 3, 1]};   // old column -> new column
let song = null, D = null, BT = [], maxBpm = 120, cur = null, N = [], st = [], p0 = 0, holds = [], rings = [], engaged = false, auto = false;
let combo = 0, maxCombo = 0, counts = {}, pts = 0, judged = 0, flash = null, errs = [], loadMsg = '', openTok = 0, wantLevel = null;
const pend = new Set();   // 'song id:level' being written for the player
let ac = null, buf = null, src = null, startCtx = 0, pausedAt = 0;
function songTime(p = performance.now()){   // the song position being HEARD at performance time p (output latency included)
  if (!src) return pausedAt;
  const o = ac.state == 'running' && ac.getOutputTimestamp ? ac.getOutputTimestamp() : null;
  const c = o && o.performanceTime > 0 ? o.contextTime + (p - o.performanceTime) / 1000 : ac.currentTime - (ac.outputLatency || 0);
  return c - startCtx; }
function beatAt(t, B = BT){   // beat number at time t from the chart's beat times, straight lines past either end
  const n = B.length; if (n < 2) return t * 2;
  if (t <= B[0]) return (t - B[0]) / (B[1] - B[0]);
  if (t >= B[n - 1]) return n - 1 + (t - B[n - 1]) / (B[n - 1] - B[n - 2]);
  let lo = 0, hi = n - 1; while (hi - lo > 1){ const m = (lo + hi) >> 1; if (B[m] <= t) lo = m; else hi = m; }
  return lo + (t - B[lo]) / (B[hi] - B[lo]); }
function reset(){ const t = songTime();
  let T = TURNS[opt.turn]; if (!T){ T = [0, 1, 2, 3]; for (let i = 3; i > 0; i--){ const j = Math.random() * (i + 1) | 0; [T[i], T[j]] = [T[j], T[i]]; } }   // shuffle: new for every play
  N = cur.notes.map(n => [n[0], T[n[1]], n[2], n[3], beatAt(n[0]), beatAt(n[3])]);
  rewind(t); rings = []; engaged = false; combo = 0; maxCombo = 0; counts = {MARVELOUS: 0, PERFECT: 0, GREAT: 0, GOOD: 0, ALMOST: 0, MISS: 0, OK: 0, NG: 0}; pts = 0; judged = 0; flash = null; errs = []; }
function rewind(t){ st = N.map(n => n[0] < t - 0.2 ? 3 : 0); p0 = N.findIndex(n => n[0] >= t - 0.2); if (p0 < 0) p0 = N.length; holds = []; }   // notes before t: gone by
function setChart(c){ D = c; BT = D ? D.beats.map(b => b[0]) : []; maxBpm = 0;
  for (let i = 1; i < BT.length; i++) if (BT[i] > BT[i - 1]) maxBpm = Math.max(maxBpm, 60 / (BT[i] - BT[i - 1]));
  maxBpm = maxBpm || 120; if (cur && D) cur = D.charts.find(c => c.meter == cur.meter) || cur; }
function diffButtons(){   // every level the song carries: a written one switches at once, another is written first (seconds)
  const have = writtenOf(song);
  $('diffs').replaceChildren(...song.levels.map(l => { const b = block(l, have); b.innerHTML = `<b>${l.level}</b>`;
    b.classList.toggle('busy', pend.has(song.id + ':' + l.level)); b.classList.toggle('on', !!cur && cur.meter == l.level); b.onclick = () => chooseLevel(l.level); return b; })); }
function pick(ch){ cur = ch; wantLevel = ch.meter; diffButtons(); store.set('level', ch.meter); reset(); rateBox();
  $('ssub').textContent = `${song.artist} · ${(D.bpm || '').replace(/ \(.*\)$/, '')}`; }   // (drops "(tempo follows the song)")
function chooseLevel(lv){ const s = song, ch = D && D.charts.find(c => c.meter == lv), k = s.id + ':' + lv; wantLevel = lv;
  if (ch) return pick(ch);
  if (pend.has(k)) return; pend.add(k); diffButtons(); $('lmsg').classList.remove('err');
  write(s, [lv], m => { if (song !== s) return; $('lmsg').textContent = stepText(m); const b = $('diffs').querySelector(`[data-lv="${lv}"]`); if (b) b.style.setProperty('--p', stepOf(m)[1] || 0); })
    .then(() => { if (song !== s) return; $('lmsg').textContent = ''; setChart(s.chart); const ch = D.charts.find(c => c.meter == lv); if (ch && wantLevel == lv) pick(ch); },
          e => { if (song === s){ $('lmsg').textContent = `${lv}: ${brief(e.message)}`; $('lmsg').classList.add('err'); } })
    .finally(() => { pend.delete(k); if (song === s) diffButtons(); }); }
function setAuto(on){ auto = !!on; if (cur) reset(); }   // for automated tests only (window.ddr.setAuto): no control on the page
function play(){ if (!buf || src) return; ac.resume();
  if (pausedAt >= buf.duration - 0.05){ pausedAt = 0; reset(); }
  const s = ac.createBufferSource(), when = ac.currentTime + 0.05; s.buffer = buf; s.connect(ac.destination); s.start(when, pausedAt);
  startCtx = when - pausedAt; src = s; $('stage').classList.add('run');
  s.onended = () => { if (src === s){ src = null; pausedAt = buf.duration; $('stage').classList.remove('run'); syncVideo(true); $('rate').scrollIntoView({block: 'nearest'}); } };   // (the rating box, on a short screen)
  syncVideo(true); }
function pause(){ if (!src) return; pausedAt = Math.max(0, Math.min(songTime(), buf.duration)); const s = src; src = null; s.stop(); $('stage').classList.remove('run'); syncVideo(true); }
function seek(t){ const was = !!src; pause(); pausedAt = Math.max(0, Math.min(+t || 0, buf ? buf.duration : 1e9)); if (cur) reset(); if (was) play(); else syncVideo(true); }
const restart = () => seek(0);
function back(){ pause(); $('stage').hidden = true; $('home').hidden = false; refresh(); }
$('back').onclick = back;
const showTitle = () => $('stitle').replaceChildren(song.title, mtag(song));   // with its method's tag
async function open(id, level){   // the player on this song, at `level` or the written level nearest to it
  const s = await getSong(id), tok = ++openTok; pause();
  song = s; cur = null; setChart(s.chart); buf = null; pausedAt = 0; loadMsg = 'Loading'; $('lmsg').textContent = '';
  $('home').hidden = true; $('stage').hidden = false; if (document.activeElement) document.activeElement.blur();
  showTitle(); $('b-cmp').hidden = METHODS.length < 2 || versions(s).length < 2;
  const want = level == null ? store.get('level', 5) : level;
  if (D && D.charts.length) pick(D.charts.reduce((a, b) => Math.abs(b.meter - want) < Math.abs(a.meter - want) ? b : a)); else { diffButtons(); loadMsg = ''; rateBox(); }
  showVideo(null);
  try { const f = await audioOf(id), vf = await videoOf(s).catch(() => null); if (tok != openTok) return id; if (vf) showVideo(vf);
    ac = ac || new AudioContext(); const b = await soundOf(f, s.file, ac.sampleRate); if (tok == openTok) buf = b; }
  catch (e) { if (tok == openTok) loadMsg = "Can't play audio"; }
  return id; }
function judge(name, color, points, keepsCombo, col){ counts[name]++; flash = {name, color, t: performance.now()};
  if (col !== undefined && name != 'MISS' && name != 'NG') rings.push({c: col, color, t: performance.now()});
  if (name == 'OK' || name == 'NG') return; judged++; pts += points;
  if (keepsCombo){ combo++; maxCombo = Math.max(maxCombo, combo); } else combo = 0; }
function hit(c, t){ let best = -1, bd = 1e9;
  for (let i = p0; i < N.length && N[i][0] < t + 0.2; i++) if (st[i] === 0 && N[i][1] === c){ const d = Math.abs(N[i][0] - t); if (d < bd){ bd = d; best = i; } }
  if (best < 0 || bd > 0.18) return;
  const w = WINS.find(x => bd <= x[0]); st[best] = 1; errs.push(t - N[best][0]); judge(w[1], w[2], w[3], w[3] >= 2, c);
  if (N[best][3] > N[best][0]) holds.push({i: best, c, end: N[best][3], let: null}); }
// Arrows, targets and words are each drawn once into a small picture at the screen's scale, then copied every frame: a
// phone is slow at gradients, outlines and glows (the judgment's glow alone held a phone near 10 frames a second, 12-04).
// sprite(key, make): make(scale) paints one and returns {c: canvas, w, h: its size in the current units, ox, oy: where
// the drawing's origin sits in it}; kept per key and scale (device pixels per unit, in half steps).
const SPR = new Map();
document.fonts && document.fonts.addEventListener('loadingdone', () => SPR.clear());   // words painted before the page's font arrived
function sprite(key, make){ const sc = Math.ceil(g.getTransform().a * 2) / 2, k = key + '@' + sc; let sp = SPR.get(k);
  if (!sp){ if (SPR.size > 400) SPR.clear(); SPR.set(k, sp = make(sc)); } return sp; }
function canvasOf(w, h, sc, ox, oy){ const c = document.createElement('canvas'); c.width = Math.ceil(w * sc); c.height = Math.ceil(h * sc);
  const x = c.getContext('2d'); x.scale(sc, sc); x.translate(ox, oy); return [c, x]; }
const blit = (sp, x, y) => g.drawImage(sp.c, x - sp.ox, y - sp.oy, sp.w, sp.h);
function shape(x){ x.beginPath(); x.moveTo(0, 28); x.lineTo(-26, 2); x.lineTo(-11, 2); x.lineTo(-11, -26); x.lineTo(11, -26); x.lineTo(11, 2); x.lineTo(26, 2); x.closePath(); }
function arrow(X, Y, rot, cols, alpha){ g.globalAlpha = alpha;
  blit(sprite(`a${cols}${rot}`, sc => { const [c, x] = canvasOf(64, 64, sc, 32, 32); x.rotate(rot); shape(x);
    const gr = x.createLinearGradient(0, -26, 0, 28); gr.addColorStop(0, cols[0]); gr.addColorStop(1, cols[1]); x.fillStyle = gr; x.fill();
    x.lineJoin = 'round'; x.lineWidth = 3.5; x.strokeStyle = '#0d0f14'; x.stroke(); x.lineWidth = 1.2; x.strokeStyle = 'rgba(255,255,255,.75)'; x.stroke();
    return {c, w: 64, h: 64, ox: 32, oy: 32}; }), X, Y); g.globalAlpha = 1; }
function receptor(c, y, lit){
  blit(sprite(`r${c}${lit}`, sc => { const [cn, x] = canvasOf(64, 64, sc, 32, 32); x.rotate(ROT[c]); const k = lit ? 0.93 : 1; x.scale(k, k); shape(x);
    x.fillStyle = lit ? 'rgba(255,255,255,.22)' : 'rgba(255,255,255,.06)'; x.fill(); x.lineJoin = 'round'; x.lineWidth = 2.5; x.strokeStyle = lit ? '#ffffff' : '#8a92a8'; x.stroke();
    return {c: cn, w: 64, h: 64, ox: 32, oy: 32}; }), COLS[c], y); }
// canvas text in the page's type (heavy capitals) with a dark edge, so it reads over any video; a glow set by the caller
// (shadowBlur, shadowColor) is painted into the word's picture
function text(s, y, size, color, alpha, x = 0, align = 'center'){ s = String(s);
  const blur = g.shadowBlur, glow = blur ? g.shadowColor : '', font = `700 ${size}px "Chakra Petch", system-ui`;
  const sp = sprite(`t${s}|${size}|${color}|${glow}|${blur}|${align}`, sc => {
    const m = size / 10 + 2 + (blur ? 1.5 * blur / sc : 0), probe = canvasOf(1, 1, 1, 0, 0)[1]; probe.font = font;
    const tw = probe.measureText(s).width, w = tw + 2 * m, h = 1.3 * size + 2 * m, [c, q] = canvasOf(w, h, sc, 0, 0);
    q.font = font; q.lineJoin = 'round'; q.lineWidth = size / 5; q.strokeStyle = 'rgba(0,0,0,.8)'; if (blur){ q.shadowColor = glow; q.shadowBlur = blur; }
    q.strokeText(s, m, size + m); q.fillStyle = color; q.fillText(s, m, size + m);
    return {c, w, h, ox: m + (align == 'left' ? 0 : align == 'right' ? tw : tw / 2), oy: size + m}; });
  const a0 = g.globalAlpha; g.globalAlpha = alpha == null ? 1 : alpha; g.shadowBlur = 0; blit(sp, x, y); g.globalAlpha = a0; g.shadowBlur = blur; }
function keycap(s, cx, y, size = 12){ g.save(); g.font = `700 ${size}px "Chakra Petch", system-ui`; const w = Math.max(2.2 * size, g.measureText(s).width + 1.2 * size), h = 1.9 * size;
  g.fillStyle = '#181a2b'; g.strokeStyle = '#3d4168'; g.lineWidth = 1.5; g.beginPath(); g.roundRect(cx - w / 2, y - 0.75 * h, w, h, 4); g.fill(); g.stroke();
  g.fillStyle = '#fff'; g.textAlign = 'center'; g.fillText(s, cx, y); g.restore(); }
const GRADEC = {AAA: '#3fe0ff', AA: '#ffd21f', A: '#3dff7a', B: '#6aa5ff', C: '#c0c0c0', D: '#ff5470'};
// How fast the player draws: ddr.perf() gives frames a second and the drawing's own milliseconds over the last 2 s;
// "?fps" in the address shows them in the corner (to check a phone).
const PERF = {at: [], ms: []}, SHOWFPS = new URLSearchParams(location.search).has('fps');
function perf(){ const n = PERF.at.length, s = [...PERF.ms].sort((a, b) => a - b);
  return n < 2 ? null : {fps: +((n - 1) / ((PERF.at[n - 1] - PERF.at[0]) / 1000)).toFixed(1), ms: +(s.reduce((a, b) => a + b, 0) / n).toFixed(2), p95: +s[Math.floor(0.95 * (n - 1))].toFixed(2), canvas: [cv.width, cv.height]}; }
function frame(){
  requestAnimationFrame(frame);
  const a = performance.now(); draw(); PERF.at.push(a); PERF.ms.push(performance.now() - a);
  while (a - PERF.at[0] > 2000){ PERF.at.shift(); PERF.ms.shift(); }
  if (SHOWFPS && !$('stage').hidden){ const p = perf(); if (p){ g.setTransform(dpr, 0, 0, dpr, 0, 0); g.font = '12px system-ui'; g.fillStyle = '#7dff9a'; g.textAlign = 'left'; g.fillText(`${p.fps} fps  ${p.ms} ms`, 6, 20); } } }
// ddr.bench(n): draw the current frame n times, each finished on the canvas (the one-pixel read forces the drawing to
// happen now, as a screen refresh would), and give the milliseconds per frame: drawing cost without the browser's frame pacing.
function bench(n = 200, judged = false){   // judged: as mid-song for a player, a judgment showing and a combo
  const keep = {engaged, combo, flash}, a = performance.now();
  for (let i = 0; i < n; i++){ if (judged){ engaged = true; combo = 120; flash = {name: 'PERFECT', color: '#ffe680', t: performance.now() - 60}; } draw(); g.getImageData(0, 0, 1, 1); }
  ({engaged, combo, flash} = keep); return +((performance.now() - a) / n).toFixed(3); }
function draw(){
  pollPads();
  if ($('stage').hidden) return;
  const now = performance.now(), raw = songTime(now), t = raw - opt.offset / 1000, B = D ? D.beats : [];
  g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, W, H);
  const k0 = Math.min(H / 480, W / 300), field = s => g.setTransform(dpr * s, 0, 0, dpr * s, dpr * W / 2, dpr * (H / 2 - 240 * s));
  if (!cur){ field(k0); text(loadMsg.toUpperCase(), 240, 20, '#ffffff'); return; }
  syncVideo(false);
  const ended = !src && buf && pausedAt >= buf.duration - 0.05;   // the music is over: its last notes cannot be hit any more
  // notes that went by: a miss when you are playing; taken silently when the page plays itself
  while (p0 < N.length && (ended || N[p0][0] < t - (auto ? 0 : 0.18))){
    if (auto && st[p0] === 0){ st[p0] = 1; rings.push({c: N[p0][1], color: '#ffffff', t: now}); if (N[p0][3] > N[p0][0]) holds.push({i: p0, c: N[p0][1], end: N[p0][3], let: null}); }
    else if (engaged && st[p0] === 0){ st[p0] = 2; judge('MISS', '#ff6464', 0, false); }
    p0++; }
  const down = [0, 1, 2, 3].map(isDown);
  for (let j = holds.length - 1; j >= 0; j--){ const h = holds[j];
    if (t >= h.end - 0.1){ if (!auto) judge('OK', '#7dff9a', 0, true, h.c); holds.splice(j, 1); }
    else if (!auto && !down[h.c]){ h.let = h.let == null ? t : h.let; if (t - h.let > 0.25){ st[h.i] = 2; judge('NG', '#ff6464'); holds.splice(j, 1); } } else h.let = null; }
  // the field: Mini zooms all of it (arrows and spacing) about the screen centre; Reverse puts the targets at the bottom
  const k = k0 * (1 - opt.mini / 200), rev = opt.reverse, Y0 = rev ? 385 : 115, sg = rev ? -1 : 1, yTop = 240 - H / 2 / k, yBot = 240 + H / 2 / k;
  const dMax = (rev ? Y0 - yTop : yBot - Y0) + 40, dMin = (rev ? Y0 - yBot : yTop - Y0) - 40, Y = d => Y0 + sg * d;
  const C = opt.mod == 'C', pps = opt.C / 60 * 64, ppb = 64 * (opt.mod == 'X' ? opt.X : opt.M / maxBpm), bt = C ? 0 : beatAt(t);
  const dist = (time, beat) => C ? (time - t) * pps : (beat - bt) * ppb;   // how far ahead of the targets, in field units
  field(k);
  g.fillStyle = `rgba(0,0,0,${opt.filter / 100})`; g.fillRect(-136, yTop, 272, yBot - yTop);
  for (let c = 0; c < 4; c++){ g.fillStyle = c % 2 ? 'rgba(255,255,255,.018)' : 'rgba(255,255,255,.035)'; g.fillRect(COLS[c] - 32, yTop, 64, yBot - yTop); }
  for (let j = 0; j < B.length; j++){ const d = dist(B[j][0], j); if (d > -40 && d < dMax){ g.fillStyle = B[j][1] ? 'rgba(255,255,255,.20)' : 'rgba(255,255,255,.07)'; g.fillRect(-128, Y(d) - 0.5, 256, B[j][1] ? 1.5 : 1); } }
  for (let c = 0; c < 4; c++) receptor(c, Y0, down[c] || holds.some(h => h.c === c && h.let === null && (auto || down[c])));
  // hold bodies, then arrows
  const live = engaged || auto, first = Math.max(0, p0 - 60);
  for (let pass = 0; pass < 2; pass++) for (let i = first; i < N.length; i++){ const n = N[i], d = dist(n[0], n[4]), de = dist(n[3], n[5]);
    if (d > dMax) break; if (de < dMin) continue;
    const isHold = n[3] > n[0], held = st[i] === 1 && holds.some(h => h.i === i), taken = st[i] === 1 && !held, missed = st[i] === 2;
    if (taken || st[i] === 3 || (!live && d < -2 && !(isHold && de > 0))) continue;
    if (pass == 0 && isHold){ const top = held ? 0 : Math.max(d, live ? dMin : 0); if (de > top){ const y1 = Y(top), y2 = Y(de);
        g.globalAlpha = missed ? 0.3 : 1; const gr = g.createLinearGradient(0, y1, 0, y2); gr.addColorStop(0, held ? '#9dffcb' : '#4fd08e'); gr.addColorStop(1, held ? '#4fd08e' : '#1f8a58');
        g.fillStyle = gr; g.beginPath(); g.roundRect(COLS[n[1]] - 15, Math.min(y1, y2), 30, Math.abs(y2 - y1), 9); g.fill(); g.globalAlpha = 1; } }
    if (pass == 1 && !held && (live || d >= -2)) arrow(COLS[n[1]], Y(d), ROT[n[1]], missed ? ['#4a5060', '#333846'] : COLOR(n[2]), missed ? 0.45 : 1); }
  // a short ring where a step was hit
  rings = rings.filter(r => now - r.t < 220);
  for (const r of rings){ const q = (now - r.t) / 220; g.save(); g.globalAlpha = 0.8 * (1 - q); g.lineWidth = 3; g.strokeStyle = r.color; g.beginPath(); g.arc(COLS[r.c], Y0, 30 + 16 * q, 0, 7); g.stroke(); g.restore(); }
  // the judgment pops in, holds, fades; the combo sits under it
  if (engaged && flash && now - flash.t < 500){ const q = (now - flash.t) / 500, quiet = flash.name == 'MISS' || flash.name == 'NG', z = 1 + 0.3 * Math.max(0, 1 - 5 * q);
    g.save(); g.translate(0, 250); g.scale(z, z); g.shadowColor = flash.color; g.shadowBlur = 14;
    text(flash.name, 0, quiet ? 22 : 32, flash.color, (quiet ? 0.75 : 1) * Math.min(1, (1 - q) / 0.35)); g.restore(); }
  if (engaged && combo >= 4){ text(combo, 288, 28, '#ffffff', 0.92); text('COMBO', 304, 11, '#8a8fb4', 0.92); }
  // song progress, score, pause and results screens: drawn without Mini
  g.setTransform(dpr, 0, 0, dpr, 0, 0);
  if (buf){ const bh = opt.drag ? 8 : 3; g.fillStyle = opt.drag ? 'rgba(255,255,255,.18)' : 'rgba(255,255,255,.08)'; g.fillRect(0, 0, W, bh); g.fillStyle = '#ffffff'; g.fillRect(0, 0, W * Math.max(0, Math.min(1, raw / buf.duration)), bh); }   // thicker when it can be dragged
  field(k0);
  if (engaged && judged && !ended) text((100 * pts / (3 * judged)).toFixed(1) + '%', 28, 20, '#ffffff', 0.9, -128, 'left');
  if (!src && !ended && !drag){ g.fillStyle = 'rgba(6,6,12,.8)'; g.fillRect(-200, 204, 400, 84);
    if (!buf || raw > 0.5) text(!buf ? loadMsg.toUpperCase() : 'PAUSED', 240, 26, '#ffffff'); else keycap('SPACE', 0, 246, 16);
    if (buf && raw > 0.5 && !auto){ keycap('SPACE', -112, 274); text('RESUME', 274, 12, '#8a8fb4', 1, -78, 'left'); keycap('BACKSPACE', 38, 274); text('QUIT', 274, 12, '#8a8fb4', 1, 92, 'left'); }
    else text(auto ? 'AUTO' : $('keyhint').textContent, 276, 13, '#8a8fb4'); }
  if (ended && !engaged){ keycap('R', -92, 260); text('RETRY', 260, 12, '#8a8fb4', 1, -74, 'left'); keycap('BACKSPACE', 24, 260); text('QUIT', 260, 12, '#8a8fb4', 1, 78, 'left'); }
  if (ended && engaged){ g.fillStyle = 'rgba(6,6,12,.94)'; g.fillRect(-160, 36, 320, 408); g.fillStyle = '#ffffff'; g.fillRect(-160, 36, 320, 4);
    const total = N.filter((n, i) => st[i] !== 3).length, pct = 100 * pts / (3 * Math.max(total, 1));
    const grade = pct >= 99 ? 'AAA' : pct >= 95 ? 'AA' : pct >= 89 ? 'A' : pct >= 80 ? 'B' : pct >= 65 ? 'C' : 'D';
    g.save(); g.shadowColor = GRADEC[grade]; g.shadowBlur = 24; text(grade, 112, 62, GRADEC[grade]); g.restore(); text(pct.toFixed(1) + '%', 150, 28, '#ffffff');
    const row = (k, v, y, c = '#8a8fb4') => { text(k, y, 14, c, 1, -130, 'left'); text(v, y, 15, '#ffffff', 1, 130, 'right'); };
    ['MARVELOUS', 'PERFECT', 'GREAT', 'GOOD', 'ALMOST', 'MISS'].forEach((x, j) => { const y = 190 + 24 * j, c = x == 'MISS' ? '#ff6464' : WINS.find(w => w[1] == x)[2];
      g.fillStyle = c; g.globalAlpha = 0.3; g.fillRect(-130, y + 5, 260 * counts[x] / Math.max(total, 1), 3); g.globalAlpha = 1; row(x, counts[x], y, c); });
    row('MAX COMBO', maxCombo, 344); if (counts.OK + counts.NG) row('HOLDS', counts.OK + '/' + (counts.OK + counts.NG), 366);
    if (errs.length > 20){ const m = 1000 * errs.reduce((a, b) => a + b, 0) / errs.length; row('TIMING', Math.abs(m) < 8 ? 'ON TIME' : `${Math.abs(m).toFixed(0)} MS ${m > 0 ? 'LATE' : 'EARLY'}`, 388); }
    keycap('R', -92, 426); text('RETRY', 426, 12, '#8a8fb4', 1, -74, 'left'); keycap('BACKSPACE', 24, 426); text('QUIT', 426, 12, '#8a8fb4', 1, 78, 'left'); } }

// ---------------------------------------------------------------- a music video behind the arrows: muted, slaved to the audio clock
// The sound is always the Web Audio decode of the same file; the picture follows it: on every start, pause and seek,
// and whenever it is more than 40 ms off, it jumps to where the music is. A video sent to a new place shows up late
// (measured in Chromium: 0.06-0.12 s behind), so a jump aims `lead` ahead, and `lead` is learned from how far off the
// picture is 0.3 s after each jump. (Steering by playbackRate was tried: every change of rate set the picture back
// another 20-45 ms in Chromium, more than it corrected.)
const vid = $('vid');
let lead = 0.08, learn = 0;
function showVideo(f){ if (vid.src) URL.revokeObjectURL(vid.src); vid.removeAttribute('src'); vid.hidden = !f; if (f) vid.src = URL.createObjectURL(f); else vid.load(); }
function syncVideo(force){
  if (vid.hidden || vid.readyState < 1 || $('stage').hidden) return;
  const t = songTime(), len = vid.duration || 1e9, at = vtime(song, t), want = Math.max(0, Math.min(at ?? len, len));   // (a cut: where its video is)
  const jump = () => { vid.currentTime = Math.min(want + lead, len); learn = performance.now() + 300; };
  if (!src || t < 0 || at == null || at >= len){ if (!vid.paused) vid.pause(); learn = 0; if (!vid.seeking && (force || Math.abs(vid.currentTime - want) > 0.05)) vid.currentTime = want; return; }
  if (vid.paused){ jump(); vid.play().catch(() => {}); return; }
  if (vid.seeking) return;
  const drift = vid.currentTime - want;   // > 0: the picture is ahead of the music
  if (learn){ if (performance.now() < learn) return; learn = 0; lead = Math.max(0, Math.min(0.5, lead - drift)); }
  if (force || Math.abs(drift) > 0.04) jump(); }

// ---------------------------------------------------------------- rating: what the visitor thought of this chart -> POST /rate (functions/rate.js)
// One to five stars (1 not for me, 3 OK, 5 fun), any tags and a note; the Submit button sends them. A chart rated in this
// browser shows its rating again when it is opened, and Update sends the changed one under the same name (id: the time
// of the first sending and 12 random letters), which the server keeps in place of the earlier one (functions/rate.js).
// Sent with the rating: the chart as played (its part of the .sm), the song's title, artist, length and tempo, how the play
// went, the player's options, which chart writer this page runs, a random name for this browser, and a fingerprint (SHA-256)
// of the audio file so the same song can be recognised. Never the audio. The stars are also kept in this browser (myRatings).
// Each sending carries a fresh token from Cloudflare's bot check (Turnstile), which functions/rate.js verifies, so a script
// cannot post ratings. Its code is fetched from Cloudflare only when a rating is sent. Widget mode "Managed", shown only if
// it needs a click (appearance "interaction-only"). On localhost: Cloudflare's always-pass test key.
const TS_KEY = /^(localhost|127\.0\.0\.1)$/.test(location.hostname) ? '1x00000000000000000000AA' : '0x4AAAAAAGkjPMbzNeiSvIsa';
let tsLoad = null;
function botToken(){
  tsLoad = tsLoad || new Promise((ok, no) => { const s = document.createElement('script'); s.src = 'https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit';
    s.onload = ok; s.onerror = () => { tsLoad = null; s.remove(); no(new Error('bot check did not load')); }; document.head.append(s); });
  return tsLoad.then(() => new Promise((ok, no) => { const box = document.createElement('div'); $('ts').replaceChildren(box);
    turnstile.render(box, {sitekey: TS_KEY, appearance: 'interaction-only', action: 'rate',
      callback: t => { ok(t); setTimeout(() => box.remove()); }, 'error-callback': () => { no(new Error('bot check failed')); return true; }}); })); }
const TAGS = ['too sparse', 'too dense', 'off the beat', 'awkward arrows', 'repetitive', 'too many jumps', 'too many holds', 'great patterns'];
const RNOTE = 'Choose stars, then Submit. Your rating goes with this chart and the song\u2019s title and artist.';
let stars = 0, sentAs = null;   // the stars chosen; this chart's rating as last sent from this browser (myRatings), or null
const tagEls = () => [...$('tags').children], starEls = () => [...$('stars').children];
const chosen = () => [stars, tagEls().filter(b => b.classList.contains('on')).map(b => b.textContent), $('note').value.trim()];
function showStars(n){ stars = n; starEls().forEach((b, i) => { b.classList.toggle('on', i < n); b.setAttribute('aria-pressed', i < n); }); }
function rateState(msg){   // Submit: off until a star is chosen; once sent, "Saved" and off until something is changed, then "Update"
  const same = !!sentAs && JSON.stringify(chosen()) == JSON.stringify([sentAs.rating, sentAs.tags || [], sentAs.note || '']);
  $('rsend').textContent = !sentAs ? 'Submit rating' : same ? 'Saved' : 'Update rating'; $('rsend').disabled = !stars || same;
  if (msg == null && sentAs) msg = same ? `You gave this chart ${sentAs.rating} of 5.` : `Press Update to replace your earlier ${sentAs.rating} of 5.`;
  if (msg != null) $('rmsg').textContent = msg; }
function rateBox(){   // the box for the chart on screen: empty, or showing what this browser sent for it
  sentAs = song && cur && myRatings().find(r => r.id == song.id && r.level == cur.meter) || null;
  showStars(sentAs ? sentAs.rating : 0); const on = new Set(sentAs && sentAs.tags || []);
  tagEls().forEach(b => b.classList.toggle('on', on.has(b.textContent))); $('note').value = sentAs && sentAs.note || '';
  rateState(sentAs ? `You gave this chart ${sentAs.rating} of 5. Change anything and press Update to replace it.` : RNOTE); }
$('tags').append(...TAGS.map(t => { const b = document.createElement('button'); b.textContent = t; b.onclick = () => { b.classList.toggle('on'); rateState(); }; return b; }));
starEls().forEach(b => b.onclick = () => { showStars(+b.dataset.r); rateState(); });
$('note').oninput = () => rateState();
$('rsend').onclick = () => { if (song && cur && stars) rate(stars); };
rateBox();
const smOf = (sm, meter) => { const [head, ...charts] = sm.split('#NOTES:'), c = charts.find(x => +x.split(':')[3] == meter); return c ? head + '#NOTES:' + c : ''; };   // the .sm with one level's chart
const hex = async blob => [...new Uint8Array(await crypto.subtle.digest('SHA-256', await blob.arrayBuffer()))].map(x => x.toString(16).padStart(2, '0')).join('');
const writers = {}, getj = u => fetch(u, {cache: 'no-cache'}).then(r => r.json());
// Which chart writer made song s (kept per method): the commit this page's Python is from, the plain settings and the
// networks of the song's own method (its settings file with its "set" laid over), and the method's id, name and "set".
function writerOf(s){ const id = mOf(s), p = METHODS.find(p => p.id == id);
  return writers[id || ''] || (writers[id || ''] = (async () => {
    const m = await getj('py/manifest.json'), meta = id && !p ? {} : {...await getj('models/' + (p ? p.meta : 'meta.json')), ...(p && p.set)};   // (a method no longer on the site: its id alone)
    return {commit: m.commit, ...Object.fromEntries(Object.entries(meta).filter(([, v]) => typeof v != 'object')), ...(id && {method: id}), ...(p && {method_name: p.name, set: p.set || {}}),
      sources: Object.fromEntries(Object.entries(meta.sources || {}).map(([k, v]) => [k, (v.sha256 || '').slice(0, 12)]))}; })().catch(() => null)); }
function ratingOf(r){   // everything about the chart on screen and how its play went (the fingerprint and the writer are added by rate())
  const total = N.filter((n, i) => st[i] !== 3).length, mean = errs.length ? errs.reduce((a, b) => a + b, 0) / errs.length : null;
  return {rating: r, scale: 5, tags: [...$('tags').children].filter(b => b.classList.contains('on')).map(b => b.textContent), note: $('note').value.trim(),
    title: song.title, artist: song.artist, seconds: buf ? +buf.duration.toFixed(1) : null, bpm: D.bpm, carried: song.levels.map(l => l.level), video: !!(song.video || song.vcut),
    level: cur.meter, difficulty: cur.name, steps: cur.notes.length, sm: smOf(song.sm, cur.meter), info: song.info,
    played: engaged ? {percent: judged ? +(100 * pts / (3 * judged)).toFixed(1) : null, judged, of: total, counts, max_combo: maxCombo, heard_s: Math.round(Math.max(0, songTime())),
                       late_ms: mean == null ? null : Math.round(1000 * mean)} : null,
    options: {...opt}, rater: store.get('rater') || (r => (store.set('rater', r), r))(Math.random().toString(36).slice(2, 10)), page: location.host}; }
const rid = () => new Date().toISOString() + '/' + [...crypto.getRandomValues(new Uint8Array(12))].map(x => 'abcdefghijklmnopqrstuvwxyz0123456789'[x % 36]).join('');
async function rate(r){
  const s = song, body = ratingOf(r), old = myRatings().find(x => x.id == s.id && x.level == body.level), here = () => song === s && cur && cur.meter == body.level;
  body.id = old && old.rid || rid();   // the same name as this chart's earlier rating: the server replaces it
  const say = t => { if (here()) rateState(t); };
  // kept here too, whether or not it can be sent (the latest for a chart counts); a hidden method shows from now on
  const kept = {id: s.id, method: mOf(s) || DEFM, rating: r, title: s.title, level: body.level, when: new Date().toISOString(), rid: body.id, tags: body.tags, note: body.note};
  store.set('ratings', [...myRatings().filter(x => x.id != s.id || x.level != body.level), kept]);
  if (here()) sentAs = kept;
  store.set('unsent', store.get('unsent', []).filter(b => b.id != body.id));   // an older version of this rating still waiting: this one replaces it
  if (s.hide){ delete s.hide; put(s).catch(() => {}); if (song === s) showTitle(); }
  say('Sending');
  try {
    if (!s.sha){ s.sha = await audioOf(s.id).then(hex).catch(() => ''); if (s.sha) put(s).catch(() => {}); }   // once per song (the file is read whole)
    Object.assign(body, {sha256: s.sha || null, writer: await writerOf(s)});
    await post(body);
    say(`Saved: ${r} of 5, thank you. Change anything and press Update to replace it.`);
  } catch (e) { if (e.again === false){   // refused for good: this browser goes back to what was last saved for the chart
      store.set('ratings', [...myRatings().filter(x => x.id != s.id || x.level != body.level), ...(old ? [old] : [])]);
      if (here()) sentAs = old || null;
      return say(old ? `Not saved: the server refused it. Your earlier ${old.rating} of 5 stands.` : 'Not saved: the server refused it.'); }
    store.set('unsent', [...store.get('unsent', []), body]); setTimeout(resend, 60000);
    say('Not sent yet: it will go by itself ' + (navigator.onLine === false ? 'when you are back online' : 'in a minute')); } }
// A rating that could not be sent (offline, the server busy, over the limit of about 10 a minute from one address: limit/)
// waits in this browser and goes again a minute later, when the browser is back online and on the next visit.
// Only a refusal that sending again cannot change (a bad rating, too big) drops it.
async function post(b){
  const token = await botToken().catch(e => { throw Object.assign(e, {again: true}); });
  const res = await fetch('rate', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({...b, token})}).catch(e => { throw Object.assign(e, {again: true}); });
  if (!res.ok) throw Object.assign(new Error(res.status), {again: res.status == 429 || res.status >= 500}); }
let resending = false;
async function resend(){ if (resending) return; resending = true;   // oldest first; stops at the first that still cannot go
  try { for (let q; (q = store.get('unsent', [])).length; store.set('unsent', store.get('unsent', []).slice(1)))
    try { await post(q[0]); if (sentAs && q[0].id && q[0].id == sentAs.rid) rateState(`Sent now: ${q[0].rating} of 5.`); }
    catch (e) { if (e.again !== false){ setTimeout(resend, 60000); break; } } }
  finally { resending = false; } }
addEventListener('online', resend); resend();

// ---------------------------------------------------------------- for automation and testing
function state(){ const on = !vid.hidden && !!vid.src;
  return {screen: $('stage').hidden ? 'home' : 'play', song: song && song.id, title: song && song.title, playing: !!src, t: +songTime().toFixed(3),
  duration: buf && buf.duration, loaded: !!buf, audio: ac ? ac.state : 'none', level: cur && cur.meter, levels: song ? song.levels.map(l => l.level) : [],
  written: song ? writtenOf(song) : [], complete: song ? !!song.complete : null, writing: [...pend], method: song && mOf(song), maker: genM,
  notes: N.length, passed: p0, auto, engaged, combo, judged, counts, maxBpm, options: Object.assign({}, opt), pads: PAD, held: [...held],
  video: {on, lead, time: on ? vid.currentTime : null, drift: on && src && !vid.seeking ? +(vid.currentTime - songTime()).toFixed(4) : null,
          paused: vid.paused, seeking: vid.seeking, ready: vid.readyState, width: vid.videoWidth, duration: vid.duration || null}}; }
const ms = t => t == null ? null : Math.round(t - TM.t0);
const timing = () => ({ready: readyAt == null ? null : Math.max(0, ms(readyAt)), levels: ms(TM.levels), charts: ms(TM.charts), complete: ms(TM.complete)});   // ms after makeFromFile began
const current = () => song || mem.get(TM.id);
async function check(){   // self-check of the pure helpers: ddr.check() -> 'ok' or throws
  const eq = (a, b, m) => { if (JSON.stringify(a) !== JSON.stringify(b)) throw new Error(`${m}: got ${JSON.stringify(a)}, want ${JSON.stringify(b)}`); };
  eq(guess('03 - Some Artist - A Song (ID: 12).mp3'), {artist: 'Some Artist', title: 'A Song'}, 'guess'); eq(guess('Dance_Music.ogg'), {artist: '', title: 'Dance Music'}, 'guess2');
  eq([guess('YTDown.com_YouTube_Media_gNi_6U5Pm_o_Olivia-Rodrigo-good-4-u-Official-Video_003_480p.mp4').title, guess('YTDown.com_YouTube_Media__jZuz3NEr18_I-m-In-It_009_128k.mp3').title,
      guess('Jay-Z-Kanye-SnapYT.App.mp4').title, guess('Olivia Rodrigo - good 4 u (Official Video).mp4').title], ['Olivia Rodrigo good 4 u', "I'm In It", 'Jay Z Kanye', 'good 4 u'], 'guess: downloaded videos');
  eq(safeName('AC/DC: Thunder?'), 'AC_DC_ Thunder_', 'safe'); eq([safeName('..'), safeName('Hello, Goodbye'), safeName('con'), safeName(' a. ')], ['song', 'Hello_ Goodbye', 'con_', 'a'], 'safe2'); eq(clean(' a;b:c#d\\e '), 'a b c d e', 'clean');
  eq([beatAt(0.5, [1, 1.5, 2]), beatAt(1.25, [1, 1.5, 2]), beatAt(2.5, [1, 1.5, 2])], [-1, 0.5, 3], 'beatAt');
  eq(crc32(new TextEncoder().encode('123456789')), 0xCBF43926, 'crc32');
  eq([smOf('#TITLE:x;\n#NOTES:\n dance-single:\n :\n Easy:\n 5:\n 0:\n1000\n;\n#NOTES:\n dance-single:\n :\n Hard:\n 12:\n 0:\n0001\n;\n', 12), smOf('#TITLE:x;\n', 3)],
     ['#TITLE:x;\n#NOTES:\n dance-single:\n :\n Hard:\n 12:\n 0:\n0001\n;\n', ''], 'smOf');
  eq(await hex(new Blob(['abc'])), 'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad', 'hex');
  const big = new Uint8Array(9e6).map((_, i) => i * 7 + (i >> 9));   // more than one 8 MB piece
  const z = readZip(new Uint8Array(await (await zip([['é/a.sm', '#TITLE:x;'], ['é/b.bin', new Blob([new Uint8Array([1, 2, 3])])], ['é/c.bin', new Blob([big])]])).arrayBuffer()));
  eq(z.slice(0, 2).map(f => [f.name, [...f.data]]), [['é/a.sm', [...new TextEncoder().encode('#TITLE:x;')]], ['é/b.bin', [1, 2, 3]]], 'zip');
  eq([z[2].name, z[2].data.length, crc32(z[2].data) == crc32(big)], ['é/c.bin', 9e6, true], 'zip in pieces');
  const sm = '#TITLE:Old;\n#SUBTITLE:;\n#ARTIST:A;\n#MUSIC:My Song.wav;\n#OFFSET:0.5;\n#BPMS:0.000=120.000;\n#STOPS:;\n\n#NOTES:\n', who = byWhom({method: 'f13'});   // (no writer named on a site without methods)
  eq(smOut({sm, title: 'New $& title', artist: 'B', music: 'My Song.wav', video: 'mp4', method: 'f13', chart: {beats: [[-0.5, 1], [0, 0], [0.5, 0]]}}),
     `#TITLE:New $& title;\n#SUBTITLE:${who};\n#ARTIST:B;\n#MUSIC:My Song.wav;\n#OFFSET:0.5;\n#BPMS:0.000=120.000;\n#STOPS:;\n#BGCHANGES:1.000=My Song${who ? ` (${who})` : ''}.mp4=1.000=0=0=0=StretchNoLoop====,\n99999=-nosongbg-=1.000=0=0=0=====;\n\n#NOTES:\n`, 'smOut');
  eq(smOut({sm, title: 'Old', artist: 'A', music: 'My Song.wav', video: '', method: 'f13'}), sm.replace('#SUBTITLE:;', `#SUBTITLE:${who};`), 'smOut audio');
  const ch = (d, nm, lv) => `\n#NOTES:\n     dance-single:\n     ${d}:\n     ${nm}:\n     ${lv}:\n     0,0,0,0,0:\n0000\n;\n`, ps = {levels: [1, 2, 3, 4, 5, 6].map(level => ({level, slot: level < 5 ? 0 : 1}))};
  const five = '#TITLE:x;\n' + [1, 2, 3, 4, 5, 6].map(lv => lv == 3 ? ch('Step Chart Maker', 'Beginner', 3) : lv == 6 ? ch('Step Chart Maker', 'Easy', 6) : ch('Level ' + lv, 'Edit', lv)).join('');
  eq(pickLevels(five, [5, 1, 2]), '#TITLE:x;\n' + ch('Step Chart Maker', 'Beginner', 1) + ch('Step Chart Maker', 'Easy', 2) + ch('Level 3', 'Edit', 3) + ch('Level 4', 'Edit', 4) + ch('Step Chart Maker', 'Medium', 5) + ch('Level 6', 'Edit', 6), 'pickLevels: the chosen named lowest first, every other level an extra');
  eq(Object.values(namedOf(ps, [1, 2, 3, 4, 5, 6])), [3, 6], 'namedOf: the middle of each difficulty');
  const b = new AudioBuffer({length: 10, numberOfChannels: 2, sampleRate: 8000}); b.getChannelData(0).fill(0.5); b.getChannelData(1).fill(-0.25);
  eq(Math.round(mono(b)[3] * 1e6), Math.round(0.25 / Math.SQRT2 * 1e6), 'mono');
  const w = new DataView(await wav(b).arrayBuffer()); eq([w.getUint32(24, true), w.getUint16(22, true), w.byteLength, w.getInt16(44, true), w.getInt16(46, true)], [8000, 2, 84, 16384, -8192], 'wav');
  eq(mergeParts([[4, 6], [0, 2], [2, 3], [5, 8]]), [[0, 3], [4, 8]], 'mergeParts');
  eq(stats({notes: [[4.5, 0, 4, 4.5], [1, 0, 4, 1], [1, 1, 4, 1], [1.5, 2, 8, 3], [4, 0, 4, 4]]}), {steps: 4, rate: 4 / 3.5, peak: 1, first: 1, rest: 1}, 'stats: a jump is one step, a freeze is no rest');
  eq([sameFile({sha: 'a', file: 'x'}, {sha: 'a', file: 'y'}), sameFile({file: 'x', size: 1}, {file: 'x'}), sameFile({file: 'x', size: 1}, {file: 'x', size: 2}), sameFile({sha: 'a', file: 'x', size: 1}, {file: 'x', size: 1})],
     [true, true, false, true], 'sameFile');
  const r4 = x => Math.round(x * 1e4) / 1e4, ramp = new AudioBuffer({length: 4000, numberOfChannels: 1, sampleRate: 4000}), flat = new AudioBuffer({length: 4000, numberOfChannels: 1, sampleRate: 4000});
  ramp.getChannelData(0).forEach((_, i, a) => a[i] = i / 4000); flat.getChannelData(0).fill(1);   // 30 ms crossfade = 60 samples either side of a join
  const jr = joinParts(ramp, [[0.1, 0.3], [0.6, 0.8]]).getChannelData(0), jf = joinParts(flat, [[0.1, 0.3], [0.6, 0.8]]).getChannelData(0);
  eq([jr.length, r4(jr[400]), r4(jr[800]), r4(jr[1200])], [1600, 0.2, 0.45, 0.7], 'joinParts: where each part comes from, half of each at the join');
  eq([jf[0], jf[60], r4(jf[760]), r4(jf[800]), r4(jf[840])], [0.5, 1, 1, 1, 1], 'joinParts: the crossfade adds up to one');
  const cm = cutMap([[2, 5], [10, 12]]), cc = cutMap([[1, 4]], cm);
  eq([cm, cc, along(cc, 2.5), along(cc, 3)], [[[2, 5, 0], [10, 12, 3]], [[3, 5, 0], [10, 11, 2]], 10.5, null], 'cutMap and along: a cut, and a cut of it across its join');
  return 'ok'; }
window.ddr = {makeFromFile, list, open, exportZip, setAuto, state, seek, check, readZip, timing, ratingOf, perf, bench, del, levels: () => (current() || {}).levels,
  methods: async () => (await mload, METHODS), setMethod: async id => (await mload, setMethod(id)), another, compare: async (id, level) => sideBySide(await getSong(id), level),
  write: async lv => { const s = await write(current(), lv); if (song === s){ setChart(s.chart); diffButtons(); } return writtenOf(s); }};

showOpts(); refresh(); frame();
if (new URLSearchParams(location.search).has('bench')) import('./bench.js');   // ?bench: time the player on this device (web/bench.js)
mload.then(() => { if (!PHONE) worker(METHODS.length ? method : null).catch(() => {}); });   // loads while the visitor chooses a file; a phone, only once a file is chosen
