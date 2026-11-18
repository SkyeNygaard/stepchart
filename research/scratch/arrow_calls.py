"""Where the arrow stage's time goes (NOTEBOOK 11-17, "Plan: where the arrow stage's time goes"). One song's charts as
the shipped settings write them; every "arrows" request answered by the site's network files (web/models) through
ONNX Runtime on this processor, each call sorted by what nets.unread does with it: carry on, or start afresh because
the window moved / because the batch of charts changed (a chart finished). Per kind: calls, chart-steps read, seconds.
  python research/scratch/arrow_calls.py <audio> ..."""
import sys, json, time, collections, numpy as np, torch
sys.path.insert(0, "src")
import generate
from prep import decode, logmel
from nets import drive, ort_runner, unread, ARROWS_SEQ

meta, cpu = json.load(open("runs/meta.json")), torch.device("cpu")
torch_run = generate.fast_runner(meta, cpu, generate.load_placer(meta["placer"], cpu)[0], generate.load_arrows(meta["arrows"], cpu))
for path in sys.argv[1:]:
    mel = logmel(decode(path))
    song = drive(generate.timing_steps(mel, decode(path, 22050), "T", "A", "t.ogg", meta), torch_run)
    ort = ort_runner("web/models"); st, last = {}, None; K = collections.defaultdict(lambda: [0, 0, 0.0])

    def run(name, x):
        global last
        if name != "arrows":
            t0 = time.perf_counter(); out = ort(name, x); K[name][0] += 1; K[name][2] += time.perf_counter() - t0; return out
        B, L = x["prev"].shape; lo, n = unread(st, x, ARROWS_SEQ, False)
        kind = "carry on" if n else "afresh: first call" if last is None else "afresh: a chart finished" if B != last[0] else "afresh: the window moved"
        last = (B, L); t0 = time.perf_counter(); out = ort(name, x); dt = time.perf_counter() - t0
        k = K[kind]; k[0] += 1; k[1] += B * (L - lo); k[2] += dt
        return out
    written = drive(generate.arrow_charts(song, range(len(song["todo"]))), run)
    tot = sum(v[2] for v in K.values())
    print(f"{path}: {len(song['todo'])} charts, {sum(len(c['t']) for c in song['todo'])} steps; arrow-stage network time {tot:.2f} s (processor, ONNX Runtime)")
    for k, (c, items, s) in sorted(K.items(), key=lambda kv: -kv[1][2]):
        print(f"  {k:26s} {c:5d} calls, {items:7d} chart-steps read, {s:6.2f} s ({100 * s / tot:4.1f}%)")
