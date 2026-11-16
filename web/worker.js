// The chart generator, run entirely in the visitor's browser: the Python generator (src/webgen.py) under Pyodide, its
// networks under ONNX Runtime Web on the CPU (WebAssembly; never WebGPU). Every file comes from this site, none from
// another host: py/manifest.json says where (src/vendor_web.py writes it), models/meta.json lists the networks
// (src/export_onnx.py).
//
// worker -> page while loading: {type: "progress", stage: "load", done: bytes, total: bytes, text}, then {type: "ready"}
// page -> worker  {type: "analyse", id, wav: Float32Array (mono at 48 kHz, (L+R)/sqrt 2), rate: 48000, title, artist,
//                  music (the audio file name the .sm points to)}   (transfer wav)
// worker -> page  {type: "progress", id, stage, done, total, text}   stages resample, spectrogram, beats, placer
//                  (done/total = levels), rhythm; total 0 = not known
//                 {type: "levels", id, levels: [{level, slot, difficulty, steps, steps_per_second}], info}: the levels this
//                  song carries. The worker keeps the song (one at a time: a new "analyse" replaces it) and its charts.
// page -> worker  {type: "write", id, levels: [level numbers] | "all"}
// worker -> page  {type: "progress", id, stage: "arrows", done, total, text}   (steps written / to write), then
//                 {type: "charts", id, sm, chart, written: [levels], complete, info}: sm and chart (preview.chart_json)
//                  hold EVERY chart written so far for this song; levels already written come back at once
//                 {type: "error", id, code: "no-analysis", message}: that song is not held here (re-send "analyse")
//                 {type: "error", id, message}: anything else (Python errors carry their traceback)
// Messages are handled one at a time, in the order sent; one sent before "ready" waits for it.
const here = (p) => new URL(p, self.location.href).href;
const get = async (p, init) => {
  const r = await fetch(here(p), init);
  if (!r.ok) throw new Error(`${p}: ${r.status} ${r.statusText}`);
  return r;
};
// files whose names do not change with their contents: always ask the server, so that files of two versions never mix
// (a 304 costs little). Names under models/ and vendor/ change with their contents: the browser may keep those.
const fresh = (p) => get(p, { cache: "no-cache" });

// The loading bar counts every byte fetched. Pyodide and ONNX Runtime fetch their own files, so fetch itself is wrapped.
// Files under models/ and vendor/ are also kept in Cache Storage: the HTTP cache may drop files this big between visits
// (one browser fetched 130 MB again after a reload). Their names change with their contents, so a kept file is never stale;
// files of older versions are deleted once loading is done.
let got = 0, total = 0, shown = 0;
const fetchRaw = self.fetch.bind(self), used = new Set();
const store = self.caches ? caches.open("ddr-chart-gen").catch(() => null) : Promise.resolve(null);   // none on plain http or in some private windows: plain fetches
self.fetch = async (input, init) => {
  const url = new URL(input instanceof Request ? input.url : String(input), self.location.href).href;
  const c = /\/(models|vendor)\//.test(url) && !url.endsWith("/meta.json") && (await store);
  const hit = c && (await c.match(url));
  if (c) used.add(url);
  const r = hit || (await fetchRaw(input, init));   // a kept file counts on the loading bar too
  if (c && !hit && r.ok) c.put(url, r.clone()).catch(() => {});
  if (!r.body) return r;
  const body = r.body.pipeThrough(new TransformStream({ transform(c, out) {
    got += c.byteLength;
    if (total && got - shown > 1 << 20) postMessage({ type: "progress", stage: "load", done: (shown = got), total, text: "downloading" });
    out.enqueue(c);
  } }));
  return new Response(body, { status: r.status, statusText: r.statusText, headers: r.headers });
};

const sessions = {};
async function loadNetworks(meta, beside) {   // each network in parts (Cloudflare Pages takes files up to 25 MiB), fetched at once
  await Promise.all(Object.entries(meta.files).map(async ([name, f]) => {
    const parts = await Promise.all(f.parts.map(async (p) => new Uint8Array(await (await get(`models/${p}`)).arrayBuffer())));
    if (parts.reduce((n, p) => n + p.length, 0) !== f.bytes) throw new Error(`models: ${name} arrived incomplete`);
    const bytes = new Uint8Array(f.bytes);
    parts.reduce((at, p) => (bytes.set(p, at), at + p.length), 0);
    if (name === "placer_back" && beside && (helper = await startHelper(bytes, beside))) return;   // it runs in placer.js, not here
    sessions[name] = await ort.InferenceSession.create(bytes, { executionProviders: ["wasm"] });
  }));
}

// The timing network beside the bar network. Its second half, the part that depends on the level, takes 0.4-1 s a level
// and there are 19; run before the rhythm it was a third of the wait. It now runs in a second worker (placer.js) with
// threads of its own: the generator asks for a level's timing just before that level's rhythm, and as soon as a batch
// of windows is known every level of it is asked of the helper, in the order the generator will ask, so the answer is
// usually waiting. Needs threads (a cross-origin-isolated page) and at least four cores; otherwise all of it runs here.
let helper = null, songNo = 0, order = [], slotOf = {};        // order: the levels as the generator asks for them
function startHelper(model, cfg) {
  return new Promise((ok) => {
    let w;
    try { w = new Worker(here("placer.js")); } catch (e) { return ok(null); }
    const waiting = new Map();                                 // "song:batch:level" -> the promise's two ends
    w.onerror = () => ok(null);
    w.onmessage = ({ data: m }) => {
      if (m.type === "ready") return ok({
        send: (msg) => w.postMessage(msg),
        ask: (song, chunk, meter, at, feeds) => new Promise((ok, no) => { waiting.set(`${song}:${chunk}:${meter}`, { ok, no }); w.postMessage({ type: "level", song, chunk, meter, order: at, feeds }); }) });
      if (m.song === undefined) return ok(null);               // it could not start: everything here, as without it
      const k = `${m.song}:${m.chunk}:${m.meter}`, p = waiting.get(k);
      if (!p) return;
      waiting.delete(k);
      if (m.type === "prob") p.ok([m.dims, m.data]); else p.no(new Error(m.message));
    };
    w.postMessage({ type: "init", ortjs: cfg.ortjs, ort: cfg.ort, threads: cfg.threads, model });   // (copied, not handed over: needed here if it fails)
  });
}

async function loadPython(files, meta) {
  const py = await loadPyodide({ indexURL: here(files.pyodide) });
  await py.loadPackage([...files.packages, ...files.wheels.map(here)]);   // numpy, six; simfile and what it needs
  py.FS.mkdirTree("/home/pyodide/models");
  await Promise.all([
    ...files.python.map(async (f) => py.FS.writeFile(`/home/pyodide/${f}`, await (await fresh(`py/${f}`)).text())),
    (async () => py.FS.writeFile(`/home/pyodide/${meta.rhythm}`, new Uint8Array(await (await get(meta.rhythm)).arrayBuffer())))(),
    ...Object.entries(meta.data || {}).map(async ([at, url]) => {   // other files generate.py opens, at the path it opens them
      py.FS.mkdirTree(`/home/pyodide/${at.replace(/\/[^/]*$/, '')}`);
      py.FS.writeFile(`/home/pyodide/${at}`, new Uint8Array(await (await get(url)).arrayBuffer())); }),
  ]);
  py.FS.writeFile("/home/pyodide/models/meta.json", JSON.stringify(meta));
  py.runPython("import os, sys; os.chdir('/home/pyodide'); sys.path.insert(0, '/home/pyodide'); import torch_stub");
  const webgen = py.pyimport("webgen");
  webgen.js_trees(treeWalker);
  return webgen;
}

// The rhythm chooser's boosted trees (src/rhythm.py tree_arrays), walked here instead of in numpy: the chooser asks about
// a few rows ~13,000 times per song, and numpy's per-call overhead under Pyodide made that 13 s per song. The numbers
// must be numpy's to the last bit (a decision is score + bias >= 0), so the sum over trees is numpy's pairwise sum.
// webgen.js_trees checks this against numpy when it loads and keeps numpy's walk if they differ.
function treeWalker(t) {
  const { feat, thr, nan_left, left, right, value, root, depth, base, width } = t, n = root.length, leaf = new Float64Array(n);
  const sum = (lo, m) => {          // numpy/_core/src/umath/loops_utils.h.src pairwise_sum, for m values from leaf[lo]
    if (m < 8) { let s = 0; for (let i = lo; i < lo + m; i++) s += leaf[i]; return s; }
    if (m <= 128) {
      const r = leaf.slice(lo, lo + 8);
      let i = 8;
      for (; i < m - (m % 8); i += 8) for (let j = 0; j < 8; j++) r[j] += leaf[lo + i + j];
      let s = ((r[0] + r[1]) + (r[2] + r[3])) + ((r[4] + r[5]) + (r[6] + r[7]));
      for (; i < m; i++) s += leaf[lo + i];
      return s;
    }
    const half = (m >> 1) - ((m >> 1) % 8);
    return sum(lo, half) + sum(lo + half, m - half);
  };
  return (rows, scores) => {        // numpy arrays float32 [B, width] -> float64 [B], written in place
    const xb = rows.getBuffer("f32"), ob = scores.getBuffer("f64");
    try {
      const x = xb.data, out = ob.data;
      for (let r = 0; r < ob.shape[0]; r++) {
        const o = xb.offset + r * width;
        for (let k = 0; k < n; k++) {
          let node = root[k];
          for (let d = 0; d < depth; d++) {                     // a leaf is its own child: finished trees stay put
            const v = x[o + feat[node]];
            node = v <= thr[node] || (v !== v && nan_left[node]) ? left[node] : right[node];   // missing: the side training chose
          }
          leaf[k] = value[node];
        }
        out[ob.offset + r] = 0 + sum(0, n) + base;             // numpy's sum starts from 0
      }
    } finally { xb.release(); ob.release(); }
  };
}

// The timing network's first half does not depend on the level (src/export_onnx.py placer_front), so it runs once per
// batch of windows of the song and its output is reused for every level; only placer_back runs per level.
let fronts = [];                                               // [{mel, beat, front}] of the song being analysed
let kept = null, KV = null;                                    // the bar network's kept work [layers, 2, rows, heads, bars, width]; KV = meta.bars_kv [layers, heads, width]
const same = (a, b) => {                                       // exactly the same numbers (bit for bit)
  if (a.byteLength !== b.byteLength) return false;
  const x = new Int32Array(a.buffer, a.byteOffset, a.byteLength >> 2), y = new Int32Array(b.buffer, b.byteOffset, b.byteLength >> 2);
  for (let i = 0; i < x.length; i++) if (x[i] !== y[i]) return false;
  return true;
};

// Answers one network request from webgen: x = {input name: [type, data, dims]}; only the inputs a file declares are fed.
async function run(name, x) {
  if (name === "placer") {
    const mel = x.mel[1], beat = x.beat[1];
    let c = fronts.findIndex((f) => same(f.mel, mel) && same(f.beat, beat)), f = fronts[c];
    if (!f) {
      const out = await sessions.placer_front.run({ mel: new ort.Tensor(...x.mel), beat: new ort.Tensor(...x.beat) });
      c = fronts.push((f = { mel, beat, front: out.front, probs: new Map() })) - 1;
      if (helper) {                                            // every level of this batch, asked now
        helper.send({ type: "front", song: songNo, chunk: c, data: out.front.data, dims: out.front.dims });
        const B = x.mel[2][0], all = (v) => ["int64", new BigInt64Array(B).fill(BigInt(v)), [B]];
        order.forEach((lv, at) => { const p = helper.ask(songNo, c, lv, at, { slot: all(slotOf[lv]), style: x.style, pack: x.pack, meter: all(lv), lognps: x.lognps, told: x.told });
          p.catch(() => {}); f.probs.set(lv, p); });           // (a failure is reported when the generator asks for that level)
      }
    }
    if (helper) {
      const lv = Number(x.meter[1][0]), p = f.probs.get(lv);
      if (p && Number(x.slot[1][0]) === slotOf[lv]) return [await p];
      return [await helper.ask(songNo, c, "as asked " + lv + " " + x.slot[1][0], -1, { slot: x.slot, style: x.style, pack: x.pack, meter: x.meter, lognps: x.lognps, told: x.told })];
    }
    x = { ...x, front: f.front };
    name = "placer_back";
  }
  const s = sessions[name], feeds = {};
  if (name === "bars" && x.keep) {       // one new bar: what each layer made of the earlier ones (kept here) goes in, and comes back grown
    const keep = Number(x.keep[1][0]), B = x.prev[2][0];
    if (!keep) kept = new ort.Tensor("float32", new Float32Array(0), [KV[0], 2, B, KV[1], 0, KV[2]]);
    if (!kept || kept.dims[4] !== keep || kept.dims[2] !== B) throw new Error(`bars: asked to build on ${keep} kept bars of ${B} rows, holding ${kept ? kept.dims[4] + " of " + kept.dims[2] : "none"}`);
    for (const k of s.inputNames) feeds[k] = k === "kv" ? kept : new ort.Tensor(...x[k]);
    const out = await s.run(feeds);
    kept = out.kv_out;
    return [[out.scores.dims, out.scores.data]];
  }
  for (const k of s.inputNames) feeds[k] = x[k] instanceof ort.Tensor ? x[k] : new ort.Tensor(...x[k]);
  const out = await s.run(feeds);
  return s.outputNames.map((k) => [out[k].dims, out[k].data]);
}

const ready = (async () => {
  const [files, meta] = await Promise.all([fresh("py/manifest.json").then((r) => r.json()), fresh("models/meta.json").then((r) => r.json())]);
  total = files.bytes;
  postMessage({ type: "progress", stage: "load", done: got, total, text: "downloading" });
  importScripts(here(files.pyodide + "pyodide.js"), here(files.ort + "ort.wasm.min.js"));
  ort.env.wasm.wasmPaths = here(files.ort);
  // Threads need a cross-origin-isolated page (COOP/COEP headers, web/_headers); without them one thread.
  // worker.js?threads=N overrides the count (to measure others).
  const threads = +new URL(self.location.href).searchParams.get("threads") || Math.min(navigator.hardwareConcurrency || 1, 8);
  ort.env.wasm.numThreads = self.crossOriginIsolated ? threads : 1;
  KV = meta.bars_kv || null;
  const top = Math.max(...meta.levels);                        // generate.timing_steps asks for the hardest level first, then from the easiest up
  order = [top, ...meta.levels.filter((l) => l !== top)]; slotOf = meta.level_slots;
  // Off unless asked for (worker.js?beside=1, hthreads=N its threads): on the processor the helper's threads crowd out the
  // bar network's - a 2-minute song took 17.5-25 s with it against 19.8 s without, on 12 cores. It is here for a helper
  // that runs on the graphics chip instead.
  const beside = self.crossOriginIsolated && threads >= 4 && new URL(self.location.href).searchParams.get("beside") === "1"
    ? { ortjs: here(files.ort + "ort.wasm.min.js"), ort: here(files.ort), threads: +new URL(self.location.href).searchParams.get("hthreads") || threads } : null;
  const [webgen] = await Promise.all([loadPython(files, meta), loadNetworks(meta, beside)]);
  postMessage({ type: "progress", stage: "load", done: got, total: Math.max(got, total), text: "ready" });
  return webgen;
})();
ready.then(() => postMessage({ type: "ready" }), (e) => postMessage({ type: "error", message: String(e?.message ?? e) }));
ready.then(async () => { const c = await store; if (c) for (const r of await c.keys()) if (!used.has(r.url)) c.delete(r); }).catch(() => {});

let queue = Promise.resolve();
onmessage = ({ data: m }) => {
  if (!["analyse", "write", "tags"].includes(m?.type)) return;
  queue = queue.then(async () => {
    const webgen = await ready;
    const progress = (stage, done, total, text) => postMessage({ type: "progress", id: m.id, stage, done, total, text });
    if (m.type === "analyse") {
      fronts = []; songNo++;
      const out = JSON.parse(await webgen.analyse(m.id, m.wav, m.rate, m.title ?? "", m.artist ?? "", m.music, run, progress));
      fronts = [];                                             // only the analysis uses it
      postMessage({ type: "levels", id: m.id, ...out });
    } else if (m.type === "tags") {
      postMessage({ type: "tags", id: m.id, ...JSON.parse(webgen.tags(m.file)) });
    } else {
      const out = JSON.parse(await webgen.write(m.id, m.levels, run, progress));
      postMessage(out.error ? { type: "error", id: m.id, code: out.error, message: "this song is no longer analysed here; analyse it again" }
                            : { type: "charts", id: m.id, ...out });
    }
  }).catch((err) => postMessage({ type: "error", id: m.id, message: String(err?.message ?? err) }));
};
