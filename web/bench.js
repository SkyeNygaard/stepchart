// ?bench in the address: time the player's drawing on this device, for speed work and for checking a phone.
// Makes a 70-second drum loop in the page, writes its charts, opens levels 12 and 17 twenty seconds in, and draws the
// frame again and again, as mid-song for a player (a judgment showing, a combo), each frame finished on the canvas.
// Shows milliseconds per frame (60 frames a second needs under 16.7) and deletes the test song after. Nothing is sent.
const d = window.ddr, box = document.createElement('pre'), wait = ms => new Promise(r => setTimeout(r, ms));
box.style.cssText = 'position:fixed;left:8px;right:8px;top:8px;z-index:99;margin:0;padding:10px;background:#000c;color:#7dff9a;font:14px/1.4 ui-monospace,monospace;white-space:pre-wrap;pointer-events:none';
document.body.append(box);
const say = t => { box.textContent = t; console.log(t); };
function drumLoop(){   // 70 s at 140 BPM: kick, snare, sixteenth hats and a bass line; a 16-bit mono WAV
  const sr = 22050, n = sr * 70, x = new Float32Array(n), beat = 60 / 140; let seed = 1;
  const rnd = () => (seed = (seed * 1103515245 + 12345) % 2147483648) / 2147483648 - 0.5;
  const add = (t, len, f) => { const s = Math.floor(t * sr); for (let i = 0; i < len * sr && s + i < n; i++) x[s + i] += f(i / sr); };
  for (let b = 0; b * beat < 70; b++){ const t0 = b * beat, f = [55, 65.4, 73.4, 49][(b >> 2) % 4];
    add(t0, 0.15, t => Math.sin(2 * Math.PI * (50 + 100 * Math.exp(-t * 30)) * t) * Math.exp(-t * 18) * 0.9);
    if (b % 2) add(t0, 0.15, t => rnd() * Math.exp(-t * 25) * 0.6);
    for (let q = 0; q < 4; q++) add(t0 + q * beat / 4, 0.04, t => rnd() * Math.exp(-t * 90) * 0.35);
    add(t0, beat, t => Math.sin(4 * Math.PI * f * t) * 0.25 * Math.exp(-t * 3)); }
  const v = new DataView(new ArrayBuffer(44 + 2 * n)), w = (o, s) => [...s].forEach((c, i) => v.setUint8(o + i, c.charCodeAt(0)));
  w(0, 'RIFF'); v.setUint32(4, 36 + 2 * n, true); w(8, 'WAVEfmt '); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true);
  v.setUint32(24, sr, true); v.setUint32(28, sr * 2, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true); w(36, 'data'); v.setUint32(40, 2 * n, true);
  for (let i = 0; i < n; i++) v.setInt16(44 + 2 * i, Math.max(-1, Math.min(1, x[i])) * 30000, true);
  return new File([v.buffer], 'Speed test - Drum loop.wav', {type: 'audio/wav'}); }
say('Speed test: writing a 70-second test song...');
const t0 = performance.now(), id = await d.makeFromFile(drumLoop()), made = (performance.now() - t0) / 1000, out = [];
for (const lv of [12, 17]){
  await d.open(id, lv); await wait(1500); d.seek(20); await wait(300);
  d.bench(20, true); out.push(`level ${lv}: ${Math.min(...[d.bench(60, true), d.bench(60, true), d.bench(60, true)])} ms a frame (${d.state().notes} steps)`); }
await d.del(id);
const c = document.querySelector('#c');
const tm = d.timing(), sec = x => x == null ? '?' : (x / 1000).toFixed(1);
say(['Speed test', ...out, `writing the song: ${made.toFixed(1)} s (chart maker ready ${sec(tm.ready)} s, levels ${sec(tm.levels)} s, all charts ${sec(tm.complete)} s)`,
  `${navigator.hardwareConcurrency} cores, ${self.crossOriginIsolated ? 'threads ' + (new URLSearchParams(location.search).get('threads') || 'all (up to 8)') : 'one thread'}`, `screen ${innerWidth}x${innerHeight}, ${devicePixelRatio}x, canvas ${c.width}x${c.height}`,
  '60 frames a second needs under 16.7 ms a frame.', '(the test song was deleted)'].join('\n'));
