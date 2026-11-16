"""Write a few songs under given settings and summarise: python try_gen.py "bars=b2 bars_sure=0.2" "bars=b1" -- song1 song2 ..."""
import sys, json, time, glob, pathlib, torch, numpy as np
sys.path.insert(0, "src")
import generate as G, bars
from preview import chart_json
from prep import logmel, decode
args = sys.argv[1:]; cut = args.index("--"); settings, songs = args[:cut], args[cut + 1:]
base = json.load(open("runs/meta.json")); dev = torch.device("mps")
models = (G.load_placer(base["placer"], dev)[0], G.load_arrows(base["arrows"], dev))
for pat in songs:
    path = (glob.glob(pat, recursive=True) or [pat])[0]
    for st in settings:
        meta = dict(base); kw = {}
        for kv in st.split():
            k, v = kv.split("=")
            try: v = json.loads(v)
            except ValueError: pass
            (kw if k in ("rhythm", "crop", "honest") else meta)[k] = v
        t0 = time.time(); info = G.make(path, out=f"songs_eval/try_{abs(hash(st)) % 10000}", meta=meta, models=models, dev=dev, **kw)
        d = pathlib.Path(info["folder"]); cj = chart_json(next(d.glob("*.sm"))); z = bars.onset_z(logmel(decode(str(next(d.glob("*.ogg"))))), 10 ** 9)
        ev = np.maximum.reduce([np.roll(z, k) for k in (-2, -1, 0, 1, 2)]) > 0.5
        def row(c):
            t = np.array(sorted({n[0] for n in c["notes"]})); q = np.array([n[2] for n in c["notes"]])
            return f"L{c['meter']}: {len(t)} steps, {ev[np.clip(np.round(t * 100).astype(int), 0, len(ev) - 1)].mean():.0%} on a sound, {np.mean(q == 12):.0%} triplet/swung, {t[0]:.1f}-{t[-1]:.1f} s"
        ch = cj["charts"]; lv = [c["meter"] for c in ch]
        print(f"{info['title'][:22]:22s} [{st}] {info['seconds']:.0f} s song, {time.time() - t0:.0f} s to write, style {info.get('style_code')}, levels {min(lv)}-{max(lv)} ({len(lv)} charts)\n      " + "\n      ".join(row(c) for c in (ch[0], ch[len(ch) // 2], ch[-1])), flush=True)
