// Micro-benchmark: the "one new half bar" rhythm network in this browser (ONNX Runtime Web, WebAssembly), fed its own
// kept work back call after call, as the generator would. Posts the milliseconds per call.
importScripts('vendor/onnxruntime-web-1.31.1/ort.wasm.min.js');
ort.env.wasm.wasmPaths = new URL('vendor/onnxruntime-web-1.31.1/', self.location.href).href;
onmessage = async ({ data }) => {
  try {
    ort.env.wasm.numThreads = self.crossOriginIsolated ? data.threads : 1;
    const bytes = new Uint8Array(await (await fetch(data.model)).arrayBuffer());
    const s = await ort.InferenceSession.create(bytes, { executionProviders: ['wasm'] });
    const B = data.rows, F = data.feat, NL = 6, H = 4, DH = 64, steps = data.steps || 200;
    const f32 = (n) => { const a = new Float32Array(n); for (let i = 0; i < n; i++) a[i] = Math.random() - 0.5; return a; };
    const i64 = (n, hi) => { const a = new BigInt64Array(n); for (let i = 0; i < n; i++) a[i] = BigInt(Math.floor(Math.random() * hi)); return a; };
    const fixed = { slot: new ort.Tensor('int64', i64(B, 5), [B]), meter: new ort.Tensor('int64', i64(B, 19), [B]), pack: new ort.Tensor('int64', i64(B, 5), [B]),
                    fam: new ort.Tensor('int64', i64(B, 4), [B]), code: new ort.Tensor('int64', i64(B, 4), [B]) };
    let kv = new ort.Tensor('float32', new Float32Array(0), [NL, 2, B, H, 0, DH]);
    const runMs = [], allMs = [];
    for (let i = 0; i < steps; i++) {
      const t0 = performance.now();
      let n = kv.dims[4];
      if (n >= 128) {                                   // the window is full: go on from its newer half (as bars.cached)
        const keep = 64, src = kv.data, dst = new Float32Array(NL * 2 * B * H * keep * DH), row = n * DH;
        for (let r = 0; r < NL * 2 * B * H; r++) dst.set(src.subarray(r * row + (n - keep) * DH, (r + 1) * row), r * keep * DH);
        kv = new ort.Tensor('float32', dst, [NL, 2, B, H, keep, DH]); n = keep;
      }
      const feeds = { ...fixed, feat: new ort.Tensor('float32', f32(B * F), [B, 1, F]), prev: new ort.Tensor('int64', i64(B, 700), [B, 1]), ref: new ort.Tensor('int64', i64(B, 700), [B, 1]),
                      refsim: new ort.Tensor('float32', f32(B * 2), [B, 1, 2]), pos: new ort.Tensor('int64', new BigInt64Array(B).fill(BigInt(Math.min(i, 255))), [B, 1]),
                      phase: new ort.Tensor('int64', new BigInt64Array(B).fill(BigInt(i % 8)), [B, 1]), kv };
      const t1 = performance.now();
      const out = await s.run(feeds);
      const t2 = performance.now();
      kv = out.kv_out; runMs.push(t2 - t1); allMs.push(t2 - t0);
    }
    const med = (a) => { const b = [...a].sort((x, y) => x - y); return b[b.length >> 1]; };
    postMessage({ rows: B, threads: ort.env.wasm.numThreads, isolated: self.crossOriginIsolated, first20_ms: med(runMs.slice(0, 20)), late_ms: med(runMs.slice(130)), typical_run_ms: med(runMs),
                  typical_with_bookkeeping_ms: med(allMs), total_ms: allMs.reduce((a, b) => a + b, 0), steps });
  } catch (e) { postMessage({ error: String(e && e.stack || e) }); }
};
