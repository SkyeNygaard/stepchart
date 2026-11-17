"""Is the arrow network with kept work (arrows.cached) the same arrow writer as the whole-window pass? One song analysed
once on the CPU, then the arrows of all its levels written twice - whole-window PyTorch, and arrows.cached - from the same
requests onward: every step of every chart must be identical. Also times both."""
import sys, json, time, numpy as np, torch
sys.path.insert(0, "src")
import generate, prep, nets
meta = json.load(open("runs/meta.json")); cpu = torch.device("cpu"); path = sys.argv[1] if len(sys.argv) > 1 else "songs/Dance Music/Dance Music.ogg"
w22 = prep.decode(path, 22050); mel = np.asarray(prep.logmel(prep.decode(path)), np.float32)
placer = generate.load_placer(meta["placer"], cpu)[0]; arrow = generate.load_arrows(meta["arrows"], cpu)
fast = generate.fast_runner(meta, cpu, placer, arrow); full = nets.torch_runner(cpu, placer, arrow, beats=meta.get("beats", "final0"))
t0 = time.time(); song = nets.drive(generate.timing_steps(mel, w22, "T", "A", "t.ogg", meta), fast)
print(f"analysis: levels {[c['level'] for c in song['todo']]} steps {[len(c['t']) for c in song['todo']]} in {time.time() - t0:.1f} s (this machine, CPU)")
out = {}; calls = {}
for label, run in (("whole window", lambda n, x: full(n, x) if n == "arrows" else fast(n, x)), ("kept work", fast)):
    cnt = [0, 0.0]
    def r(n, x, run=run, cnt=cnt):
        t = time.perf_counter(); o = run(n, x)
        if n == "arrows": cnt[0] += 1; cnt[1] += time.perf_counter() - t
        return o
    t0 = time.time(); out[label] = nets.drive(generate.arrow_charts(song, range(len(song["todo"]))), r); print(f"  {label:13s} arrows for all {len(song['todo'])} levels: {time.time() - t0:.1f} s, {cnt[0]} network calls taking {cnt[1]:.1f} s", flush=True)
a, b = out["whole window"], out["kept work"]
same = all(len(a[i]) == len(b[i]) and all(x == y for x, y in zip(a[i], b[i])) for i in a)
diff = sum(sum(x != y for x, y in zip(a[i], b[i])) + abs(len(a[i]) - len(b[i])) for i in a); print(f"identical arrows on every chart: {same} ({diff} of {sum(len(v) for v in a.values())} steps differ)")
