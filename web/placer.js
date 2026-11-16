// The timing network's second half (placer_back: the part that depends on the level) on a thread pool of its own, so it
// runs beside the bar-rhythm network instead of before it. worker.js starts this, hands it each batch of windows once
// ("front") and asks for one level after another; answers come back as they are ready, most urgent first.
// worker.js -> here  {type: "init", ortjs, ort, threads, model: Uint8Array}                   -> {type: "ready"}
//                    {type: "front", song, chunk, data: Float32Array, dims}                    (kept until the next song)
//                    {type: "level", song, chunk, meter, order, feeds: {name: [type, data, dims]}}
// here -> worker.js  {type: "prob", song, chunk, meter, dims, data: Float32Array}  or  {type: "error", song, chunk, meter, message}
let session = null, song = null, busy = false;
const fronts = new Map(), todo = [];
async function next() {
  if (busy || !session) return;
  busy = true;
  try {
    for (;;) {
      let k = -1;
      for (let i = 0; i < todo.length; i++) if (todo[i].song !== song) todo.splice(i--, 1);            // a song that is no longer asked about
      for (let i = 0; i < todo.length; i++) if (fronts.has(todo[i].chunk) && (k < 0 || todo[i].order < todo[k].order || (todo[i].order === todo[k].order && todo[i].chunk < todo[k].chunk))) k = i;
      if (k < 0) break;
      const m = todo.splice(k, 1)[0];
      try {
        const feeds = { front: fronts.get(m.chunk) };
        for (const n of session.inputNames) if (n !== "front") feeds[n] = new ort.Tensor(...m.feeds[n]);
        const out = await session.run(feeds), p = out[session.outputNames[0]];
        postMessage({ type: "prob", song: m.song, chunk: m.chunk, meter: m.meter, dims: p.dims, data: p.data }, [p.data.buffer]);
      } catch (e) { postMessage({ type: "error", song: m.song, chunk: m.chunk, meter: m.meter, message: String(e?.message ?? e) }); }
    }
  } finally { busy = false; }
}
onmessage = async ({ data: m }) => {
  if (m.type === "init") {
    try {
      importScripts(m.ortjs);
      ort.env.wasm.wasmPaths = m.ort; ort.env.wasm.numThreads = m.threads;
      session = await ort.InferenceSession.create(m.model, { executionProviders: ["wasm"] });
      postMessage({ type: "ready" });
    } catch (e) { postMessage({ type: "error", message: String(e?.message ?? e) }); }
  } else if (m.type === "front") {
    if (m.song !== song) { song = m.song; fronts.clear(); }
    fronts.set(m.chunk, new ort.Tensor("float32", m.data, m.dims));
  } else if (m.type === "level") todo.push(m);
  next();
};
