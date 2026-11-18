// Micro-benchmark (NOTEBOOK 11-17, "Plan: is copying the kept work what an arrow call costs in the browser?"): the site's
// "one new step" arrow network, one new step per call, its kept work growing from 0 to 191 steps, for B charts at once.
// Copy into web/_speedtest/ for the test only, run as new Worker('_speedtest/bench_kv.js') with {model: [parts], B, threads}.
importScripts('../vendor/onnxruntime-web-1.31.1/ort.wasm.min.js');
ort.env.wasm.wasmPaths = new URL('../vendor/onnxruntime-web-1.31.1/', self.location.href).href;
onmessage = async ({ data }) => {
  try {
    ort.env.wasm.numThreads = self.crossOriginIsolated ? data.threads : 1;
    const parts = await Promise.all(data.model.map(async (p) => new Uint8Array(await (await fetch('../models/' + p)).arrayBuffer())));
    const bytes = new Uint8Array(parts.reduce((n, p) => n + p.length, 0)); parts.reduce((at, p) => (bytes.set(p, at), at + p.length), 0);
    const s = await ort.InferenceSession.create(bytes, { executionProviders: ['wasm'] }), B = data.B, NL = 6, H = 4, DH = 64, NF = 14, NAUD = 30;
    const f32 = (n) => { const a = new Float32Array(n); for (let i = 0; i < n; i++) a[i] = Math.random() - 0.5; return a; };
    const i64 = (n, hi) => { const a = new BigInt64Array(n); for (let i = 0; i < n; i++) a[i] = BigInt(Math.floor(Math.random() * hi)); return a; };
    const x = { f: new ort.Tensor('float32', f32(B * NF), [B, 1, NF]), sub: new ort.Tensor('int64', i64(B, 48), [B, 1]), bar: new ort.Tensor('int64', i64(B, 4), [B, 1]),
      prev: new ort.Tensor('int64', i64(B, 81), [B, 1]), slot: new ort.Tensor('int64', i64(B, 5), [B]), style: new ort.Tensor('int64', i64(B, 4), [B]), lognps: new ort.Tensor('float32', f32(B), [B]),
      aud: new ort.Tensor('float32', f32(B * NAUD), [B, 1, NAUD]), pack: new ort.Tensor('int64', i64(B, 5), [B]), meter: new ort.Tensor('int64', i64(B, 19), [B]), sty: new ort.Tensor('float32', f32(B * 3), [B, 3]),
      ref: new ort.Tensor('int64', i64(B, 81), [B, 1]), refsim: new ort.Tensor('float32', f32(B * 2), [B, 1, 2]) };
    let kv = new ort.Tensor('float32', new Float32Array(0), [NL, 2, B, H, 0, DH]); const t = [];
    for (let i = 0; i < 192 + 20; i++) {
      if (kv.dims[4] >= 192) kv = new ort.Tensor('float32', new Float32Array(0), [NL, 2, B, H, 0, DH]);
      const feeds = {}; for (const k of s.inputNames) feeds[k] = k === 'kv' ? kv : x[k];
      const t0 = performance.now(); const out = await s.run(feeds); t.push([kv.dims[4], performance.now() - t0]); kv = out.kv_out;
    }
    const med = (lo, hi) => { const b = t.filter(([n]) => n >= lo && n < hi).map(([, v]) => v).sort((p, q) => p - q); return +b[b.length >> 1].toFixed(2); };
    postMessage({ B, threads: ort.env.wasm.numThreads, ms_kept_0_20: med(0, 20), ms_kept_90_110: med(90, 110), ms_kept_170_191: med(170, 192) });
  } catch (e) { postMessage({ error: String(e && e.stack || e) }); }
};
