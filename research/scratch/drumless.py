"""How much does the timing model depend on the drums? The drums are turned down inside the spectrogram, using the song's
separation into parts (the share of each band's energy that is not drums), and the model's steps are compared with the
human chart again. Told the level; as many steps taken as the human chart has.
  python drumless.py check                 the stand-in against real drum removal, on King Kunta
  python drumless.py bench <model> [split] [max songs]"""
import sys, json, pickle, pathlib, hashlib, numpy as np, torch
sys.path.insert(0, "src")
from place import index, usable, song_inputs, onset_frames, peaks, prf, STYLES, FPS
from place3 import load_model, predict3, condition

def keep_share(st, T, part=0):
    """[T, 80]: how much of each band's loudness is left when one part (0 drums, 3 vocals) is taken out."""
    B = np.stack([3 * st[:, k * 22:k * 22 + 20].astype(np.float32) - 4 for k in range(4)]); pw = np.exp(2 * B)
    share = np.sqrt(np.delete(pw, part, 0).sum(0) / (pw.sum(0) + 1e-9)); share = np.repeat(share, 4, 1)
    return np.concatenate([share, np.repeat(share[-1:], max(T - len(share), 0), 0)])[:T]

def without(mel, st, part=0, amount=1.0):
    g = 1 - amount * (1 - keep_share(st, len(mel), part))
    return np.log(np.maximum(np.exp(np.asarray(mel, np.float32)) - 1e-4, 0) * g + 1e-4).astype(np.float32)

def stems_of(s):
    f = pathlib.Path(f"data/hear/stems/{s['id']}.npy")
    if f.exists(): return np.load(f)
    p = pathlib.Path(s["audio"]); st_ = p.stat(); f = pathlib.Path("data/hear/own") / (hashlib.sha1(f"{p.resolve()}|{st_.st_size}|{st_.st_mtime_ns}".encode()).hexdigest()[:16] + ".npy")
    return np.load(f) if f.exists() else None

if __name__ == "__main__":
    dev = torch.device("mps")
    if sys.argv[1] == "check":
        from prep import decode, logmel
        from beats import track_steps
        from nets import drive, torch_runner
        from place import beat_features, NBEAT
        from place3 import predict_steps, PACK_INDEX
        from arrows import load_model as load_arrows
        meta = json.load(open("runs/meta.json")); path = "Music/Kendrick Lamar -To Pimp a Butterfly (2015) [WEB]/03. King Kunta.mp3"; p = pathlib.Path(path); st_ = p.stat()
        st = np.load(pathlib.Path("data/hear/own") / (hashlib.sha1(f"{p.resolve()}|{st_.st_size}|{st_.st_mtime_ns}".encode()).hexdigest()[:16] + ".npy"))
        mel = logmel(decode(path)); true = np.load("/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad/kunta_parts.npz")
        which = (sys.argv[2] if len(sys.argv) > 2 else meta["placer"]).split(":"); placer = load_model(which[0], dev, *which[1:])[0]
        def gen():
            logits, beats, downs = yield from track_steps(decode(path, 22050)); bf = beat_features(logits, beats, len(mel)); bf[:, NBEAT:] = 1.0
            a = yield from predict_steps(mel, bf, 2, STYLES["ddr_ac"], pack=PACK_INDEX.get(meta.get("pack"), 0), meter=12)
            return a, (yield from predict_steps(without(mel, st), bf, 2, STYLES["ddr_ac"], pack=PACK_INDEX.get(meta.get("pack"), 0), meter=12))
        full, q = drive(gen(), torch_runner(dev, placer, load_arrows(meta["arrows"], dev))); true = dict(true, mix_12=full) if len(sys.argv) > 2 else true
        sure = lambda x, s: int(((x[s * 100 + 1:(s + 5) * 100 - 1] >= 0.5) & (x[s * 100 + 1:(s + 5) * 100 - 1] >= x[s * 100:(s + 5) * 100 - 2]) & (x[s * 100 + 1:(s + 5) * 100 - 1] > x[s * 100 + 2:(s + 5) * 100])).sum())
        print("King Kunta, level 12, moments the timing model is sure of per 5 s: whole song | drums really removed (separated audio) | drums turned down inside the spectrogram")
        for s in range(100, 160, 5): print(f"  {s}-{s + 5}: {sure(true['mix_12'], s):3d} | {sure(true['nodrums_12'], s):3d} | {sure(q, s):3d}")
        print("  the two drumless curves agree (-1..1):", round(float(np.corrcoef(true["nodrums_12"][:len(q)], q[:len(true["nodrums_12"])])[0, 1]), 3))
    else:
        model, ck = load_model(sys.argv[2].split(":")[0], dev, *sys.argv[2].split(":")[1:]); key = ck.get("level_key", "meter"); split = sys.argv[3] if len(sys.argv) > 3 else "test"; cap = int(sys.argv[4]) if len(sys.argv) > 4 else 70
        songs = [s for s in index() if s["split"] == split and usable(s) and s["style"] == "ddr_ac"]; songs = [s for s in songs if stems_of(s) is not None][:cap]
        R = {"whole song": [], "drums turned down by half": [], "drums removed": [], "vocals removed": []}
        for s in songs:
            mel, beat = song_inputs(s); st = stems_of(s); mel = np.asarray(mel, np.float32)
            V = {"whole song": mel, "drums turned down by half": without(mel, st, 0, 0.5), "drums removed": without(mel, st, 0), "vocals removed": without(mel, st, 3)}
            for c in s["charts"]:
                if c["slot"] > 4 or c["is_step"].sum() < 30: continue
                pack, meter, _ = condition(s, c, "level", key); ref = onset_frames(s, c)
                for name, m in V.items():
                    prob = predict3(model, m, beat, c["slot"], STYLES[s["style"]], dev, pack, meter); R[name].append((c["slot"], prf(ref, peaks(prob, count=len(ref))[0])[2], float(prob.sum()) / len(ref) / 1.5))
        print(f"model {sys.argv[2]}: {len(songs)} {split} songs, {len(R['whole song'])} charts. Overlap of its steps with the human chart (same number of steps as the human):")
        for name, v in R.items():
            v = np.array(v); print(f"  {name:28s} all {v[:, 1].mean():.3f} | Beginner-Easy {v[v[:, 0] < 2, 1].mean():.3f} | Medium {v[v[:, 0] == 2, 1].mean():.3f} | Hard-Challenge {v[v[:, 0] > 2, 1].mean():.3f} | steps it expects per human step {np.median(v[:, 2]):.2f}")
