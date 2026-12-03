// The chart generator, run entirely in the visitor's browser: the Python generator (src/webgen.py) under Pyodide, its
// networks under ONNX Runtime Web on the CPU (WebAssembly; never WebGPU). Every file comes from this site, none from
// another host: py/manifest.json says where (src/vendor_web.py writes it), models/meta.json lists the networks
// (src/export_onnx.py).
// worker.js?method=<id> runs another chart-writing method instead: models/methods.json (src/site_methods.py) names its
// settings file (a meta.<id>.json beside meta.json) and the settings laid over it. One method per worker: the page starts
// a new worker for another. No ?method, or no methods.json: models/meta.json as it is.
//
// worker -> page while loading: {type: "progress", stage: "load", done: bytes, total: bytes, text}, then {type: "ready"}
// page -> worker  {type: "analyse", id, wav: Float32Array (mono at 48 kHz, (L+R)/sqrt 2), rate: 48000, title, artist,
//                  music (the audio file name the .sm points to)}   (transfer wav)
// worker -> page  {type: "progress", id, stage, done, total, text}   stages resample, spectrogram, beats, then steps
//                  (done/total = levels); total 0 = not known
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
// files of older versions are deleted once loading is done. (The settings files, models/*.json, keep their names: never kept.)
let got = 0, total = 0, shown = 0;
const fetchRaw = self.fetch.bind(self), used = new Set();
const store = self.caches ? caches.open("ddr-chart-gen").catch(() => null) : Promise.resolve(null);   // none on plain http or in some private windows: plain fetches
self.fetch = async (input, init) => {
  const url = new URL(input instanceof Request ? input.url : String(input), self.location.href).href;
  const c = /\/(models|vendor)\//.test(url) && !/\/models\/[^/]*\.json$/.test(url) && (await store);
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
async function loadNetworks(meta) {   // each network in parts (Cloudflare Pages takes files up to 25 MiB), fetched at once
  await Promise.all(Object.entries(meta.files).map(async ([name, f]) => {
    const parts = await Promise.all(f.parts.map(async (p) => new Uint8Array(await (await get(`models/${p}`)).arrayBuffer())));
    if (parts.reduce((n, p) => n + p.length, 0) !== f.bytes) throw new Error(`models: ${name} arrived incomplete`);
    const bytes = new Uint8Array(f.bytes);
    parts.reduce((at, p) => (bytes.set(p, at), at + p.length), 0);
    sessions[name] = await ort.InferenceSession.create(bytes, { executionProviders: ["wasm"] });
  }));
}

async function loadPython(files, meta) {
  const py = await loadPyodide({ indexURL: here(files.pyodide) });
  await py.loadPackage([...files.packages, ...files.wheels.map(here)]);   // numpy, six; simfile and what it needs
  py.FS.mkdirTree("/home/pyodide/models");
  await Promise.all([
    ...files.python.map(async (f) => py.FS.writeFile(`/home/pyodide/${f}`, await (await fresh(`py/${f}`)).text())),
    ...Object.entries(meta.data || {}).map(async ([at, url]) => {   // other files generate.py opens, at the path it opens them
      py.FS.mkdirTree(`/home/pyodide/${at.replace(/\/[^/]*$/, '')}`);
      py.FS.writeFile(`/home/pyodide/${at}`, new Uint8Array(await (await get(url)).arrayBuffer())); }),
  ]);
  py.FS.writeFile("/home/pyodide/models/meta.json", JSON.stringify(meta));
  py.runPython("import os, sys; os.chdir('/home/pyodide'); sys.path.insert(0, '/home/pyodide'); import torch_stub");
  return py.pyimport("webgen");
}

const kept = {}, KV = {};                                      // per network: its kept work [layers, 2, rows, heads, items, width]; KV[name] = meta[name + "_kv"] = [layers, heads, width]

// Answers one network request from webgen: x = {input name: [type, data, dims]}; only the inputs a file declares are fed.
// A declared input the generator did not send means the Python (py/) and the networks (models/) come from different builds.
const tensor = (name, x, k) => {
  if (!x[k]) throw new Error(`${name}: the generator sent no "${k}" - this site's Python and networks are from different builds (rebuild both: src/export_onnx.py, src/vendor_web.py)`);
  return x[k] instanceof ort.Tensor ? x[k] : new ort.Tensor(...x[k]);
};
async function run(name, x) {
  const s = sessions[name], feeds = {};
  if (x.keep) {       // "one new item" (the arrow network and the rhythm writer's fill_step): what each layer made of the earlier items, kept here, goes in and comes back grown
    const keep = Number(x.keep[1][0]), B = x.prev[2][0], d = KV[name];
    if (!d) throw new Error(`${name}: the generator asks it to keep its work but models/meta.json has no ${name}_kv - this site's Python and networks are from different builds (rebuild both: src/export_onnx.py, src/vendor_web.py)`);
    if (!keep) kept[name] = new ort.Tensor("float32", new Float32Array(0), [d[0], 2, B, d[1], 0, d[2]]);
    const k0 = kept[name];
    if (!k0 || k0.dims[4] !== keep || k0.dims[2] !== B) throw new Error(`${name}: asked to build on ${keep} kept items of ${B} rows, holding ${k0 ? k0.dims[4] + " of " + k0.dims[2] : "none"}`);
    for (const k of s.inputNames) feeds[k] = k === "kv" ? k0 : tensor(name, x, k);
    const out = await s.run(feeds);
    kept[name] = out.kv_out;
    return s.outputNames.filter((k) => k !== "kv_out").map((k) => [out[k].dims, out[k].data]);
  }
  for (const k of s.inputNames) feeds[k] = tensor(name, x, k);
  const out = await s.run(feeds);
  return s.outputNames.map((k) => [out[k].dims, out[k].data]);
}

const methods = fetchRaw(here("models/methods.json"), { cache: "no-cache" }).then((r) => (r.ok ? r.json() : [])).catch(() => []);   // none: []
const ready = (async () => {
  const id = new URL(self.location.href).searchParams.get("method"), all = id ? await methods : [];
  const preset = all.find((p) => p.id === id);
  if (all.length && !preset) throw new Error(`The method "${id}" is not on this site any more`);
  const [files, own] = await Promise.all([fresh("py/manifest.json").then((r) => r.json()), fresh(`models/${preset ? preset.meta : "meta.json"}`).then((r) => r.json())]);
  const meta = preset ? { ...own, ...preset.set } : own;       // the method's own settings laid over its file: what the Python reads
  total = files.bytes;
  postMessage({ type: "progress", stage: "load", done: got, total, text: "downloading" });
  importScripts(here(files.pyodide + "pyodide.js"), here(files.ort + "ort.wasm.min.js"));
  ort.env.wasm.wasmPaths = here(files.ort);
  // Threads need a cross-origin-isolated page (COOP/COEP headers, web/_headers); without them one thread.
  // worker.js?threads=N overrides the count (to measure others).
  const threads = +new URL(self.location.href).searchParams.get("threads") || Math.min(navigator.hardwareConcurrency || 1, 8);
  ort.env.wasm.numThreads = self.crossOriginIsolated ? threads : 1;
  for (const k in meta) if (k.endsWith("_kv")) KV[k.slice(0, -3)] = meta[k];
  const [webgen] = await Promise.all([loadPython(files, meta), loadNetworks(meta)]);
  postMessage({ type: "progress", stage: "load", done: got, total: Math.max(got, total), text: "ready" });
  return webgen;
})();
ready.then(() => postMessage({ type: "ready" }), (e) => postMessage({ type: "error", message: String(e?.message ?? e) }));
ready.then(async () => {   // kept files no longer listed are deleted: every method's files stay, so a change of method downloads nothing twice
  const c = await store; if (!c) return;
  const keep = new Set(used);
  for (const f of new Set((await methods).map((p) => p.meta))) {   // (a settings file that cannot be read: nothing is deleted)
    const m = await (await fetchRaw(here(`models/${f}`), { cache: "no-cache" })).json();
    for (const x of Object.values(m.files)) for (const p of x.parts) keep.add(here(`models/${p}`));
    for (const u of Object.values(m.data || {})) keep.add(here(u));
  }
  for (const r of await c.keys()) if (!keep.has(r.url)) c.delete(r);
}).catch(() => {});

let queue = Promise.resolve();
onmessage = ({ data: m }) => {
  if (!["analyse", "write", "tags"].includes(m?.type)) return;
  queue = queue.then(async () => {
    const webgen = await ready;
    const progress = (stage, done, total, text) => postMessage({ type: "progress", id: m.id, stage, done, total, text });
    if (m.type === "analyse") {
      const out = JSON.parse(await webgen.analyse(m.id, m.wav, m.rate, m.title ?? "", m.artist ?? "", m.music, run, progress, m.beats ? JSON.stringify(m.beats) : null));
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
