// Micro-benchmark: the "one new step" arrow network in this browser, fed its own kept work back, against the exported
// whole-window network at 96 steps in view (what the site runs today).
importScripts('vendor/onnxruntime-web-1.31.1/ort.wasm.min.js');
ort.env.wasm.wasmPaths = new URL('vendor/onnxruntime-web-1.31.1/', self.location.href).href;
onmessage = async ({ data }) => {
  try {
    ort.env.wasm.numThreads = self.crossOriginIsolated ? data.threads : 1;
    const load = async (u) => ort.InferenceSession.create(new Uint8Array(await (await fetch(u)).arrayBuffer()), { executionProviders: ['wasm'] });
    const step = await load(data.step), full = await load(data.full), B = data.charts, NL = 6, H = 4, DH = 64, NF = 14, NAUD = 30;
    const f32 = (n) => { const a = new Float32Array(n); for (let i = 0; i < n; i++) a[i] = Math.random() - 0.5; return a; };
    const i64 = (n, hi) => { const a = new BigInt64Array(n); for (let i = 0; i < n; i++) a[i] = BigInt(Math.floor(Math.random() * hi)); return a; };
    const feeds = (L) => ({ f: new ort.Tensor('float32', f32(B * L * NF), [B, L, NF]), sub: new ort.Tensor('int64', i64(B * L, 48), [B, L]), bar: new ort.Tensor('int64', i64(B * L, 4), [B, L]),
      prev: new ort.Tensor('int64', i64(B * L, 81), [B, L]), slot: new ort.Tensor('int64', i64(B, 5), [B]), style: new ort.Tensor('int64', i64(B, 4), [B]), lognps: new ort.Tensor('float32', f32(B), [B]),
      aud: new ort.Tensor('float32', f32(B * L * NAUD), [B, L, NAUD]), pack: new ort.Tensor('int64', i64(B, 5), [B]), meter: new ort.Tensor('int64', i64(B, 19), [B]), sty: new ort.Tensor('float32', f32(B * 3), [B, 3]),
      ref: new ort.Tensor('int64', i64(B * L, 81), [B, L]), refsim: new ort.Tensor('float32', f32(B * L * 2), [B, L, 2]) });
    const med = (a) => { const b = [...a].sort((x, y) => x - y); return b[b.length >> 1]; };
    let kv = new ort.Tensor('float32', new Float32Array(0), [NL, 2, B, H, 0, DH]); const t = [];
    for (let i = 0; i < 288; i++) {
      if (kv.dims[4] >= 192) kv = new ort.Tensor('float32', new Float32Array(0), [NL, 2, B, H, 0, DH]);   // (timing only: a restart reads the newer 96 afresh, once per 96 steps)
      const x = feeds(1), only = {}; for (const k of step.inputNames) only[k] = k === 'kv' ? kv : x[k];
      const t0 = performance.now(); const out = await step.run(only); t.push(performance.now() - t0); kv = out.kv_out;
    }
    const tf = [], x96 = feeds(96), o96 = {}; for (const k of full.inputNames) o96[k] = x96[k];
    for (let i = 0; i < 20; i++) { const t0 = performance.now(); await full.run(o96); tf.push(performance.now() - t0); }
    const x97 = feeds(97), o97 = {}; for (const k of step.inputNames) o97[k] = k === 'kv' ? new ort.Tensor('float32', new Float32Array(0), [NL, 2, B, H, 0, DH]) : x97[k];
    const tr = []; for (let i = 0; i < 5; i++) { const t0 = performance.now(); await step.run(o97); tr.push(performance.now() - t0); }
    postMessage({ charts: B, threads: ort.env.wasm.numThreads, step_ms_typical: med(t), step_ms_few_kept: med(t.slice(0, 30)), step_ms_many_kept: med(t.slice(150, 190)), whole_window_96_ms: med(tf), restart_97_steps_ms: med(tr) });
  } catch (e) { postMessage({ error: String(e && e.stack || e) }); }
};
