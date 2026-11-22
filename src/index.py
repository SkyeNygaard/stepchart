"""Build data/index.pkl: one compact record per song with every chart as arrays, a train/val/test split, and a sync check.
- Duplicates (same title+artist in several packs) are collapsed to one copy, so a test song is never also a training song.
- Split is decided by a hash of the title+artist reduced to plain letters and digits: 90% train, 5% validation, 5% test.
  (Duplicates are matched on the full title+artist in any script. An earlier version matched on the reduced form too,
  which wrongly merged 140 songs with Japanese titles; the split rule was left as it was so no song changed group.)
- Sync check: slide the chart's step times against the audio's "something just happened" curve and record the shift
  (in 10 ms frames) at which they line up best, plus how sharply they line up (z-score of that best shift)."""
import hashlib, json, pathlib, pickle, re
from multiprocessing import Pool
import numpy as np
import sys; sys.path.insert(0, str(pathlib.Path(__file__).parent))
from chart import sync_check

ROOT = pathlib.Path("data")


NOT_TRAINING = {4874, 2470, 10579}   # long versions of DDR songs, fetched only to study how cuts are made (README, Results 9):
                                     # retitled copies of test songs that the duplicate check cannot see


def load(path):
    d = json.loads(path.read_text())
    if d["pack"] in NOT_TRAINING or not (ROOT / "feat" / f"{d['id']}.npy").exists():   # 11-22: songs left out of the list had their audio and spectrograms removed
        return None
    mel = np.load(ROOT / "feat" / f"{d['id']}.npy", mmap_mode="r")
    charts = []
    for c in d["charts"]:
        t = np.array([r[0] for r in c["rows"]], dtype=np.float32)
        beat = np.array([r[1] for r in c["rows"]], dtype=np.float32)
        code = np.array([int(r[2], 4) for r in c["rows"]], dtype=np.uint8)          # 4 panels, base 4
        is_step = np.array([("1" in r[2]) or ("2" in r[2]) for r in c["rows"]])
        on = t[is_step]
        if len(on) < 30 or on[-1] > d["seconds"] + 1 or on[0] < -0.5:
            continue
        span = max(float(on[-1] - on[0]), 1.0)
        charts.append({"slot": c["slot"], "meter": c["meter"], "t": t, "beat": beat, "code": code, "is_step": is_step,
                       "nps": len(on) / span, "bpm_min": c["bpm_min"], "bpm_max": c["bpm_max"],
                       "n_bpm_changes": c["n_bpm_changes"], "n_stops": c["n_stops"]})
    if not charts:
        return None
    hardest = max(charts, key=lambda c: c["is_step"].sum())
    lag, z, peak = sync_check(mel, hardest["t"][hardest["is_step"]])
    h = int(hashlib.md5(d["key"].encode()).hexdigest(), 16) % 100     # split: by the coarse key (letters and digits only)
    un = lambda x: re.sub(r"[\W_]+", "", (x or "").lower())            # duplicates: by the full title and artist, any script
    return {"id": d["id"], "pack": d["pack"], "style": d["style"], "key": d["key"] + "|" + un(d["title"]) + "|" + un(d["artist"]), "title": d["title"], "artist": d["artist"],
            "audio": d["audio"], "ext": d["audio_ext"], "seconds": d["seconds"], "frames": int(mel.shape[0]),
            "split": "test" if h < 5 else "val" if h < 10 else "train", "lag": lag, "lag_z": z, "lag_peak": peak, "charts": charts}


if __name__ == "__main__":
    with Pool(8) as pool:
        songs = [s for s in pool.imap(load, sorted((ROOT / "charts").glob("*.json")), chunksize=16) if s]
    # collapse duplicates: a copy that was already in the previous index stays (so the frozen benchmark never changes
    # when packs are added); otherwise keep the copy with the most charts
    prev = {s["id"] for s in pickle.load(open(ROOT / "index.pkl", "rb"))} if (ROOT / "index.pkl").exists() else set()
    rank = lambda s: (s["id"] in prev, len(s["charts"]))
    best = {}
    for s in songs:
        if s["key"] not in best or rank(s) > rank(best[s["key"]]):
            best[s["key"]] = s
    kept = sorted(best.values(), key=lambda s: s["id"])
    # A song from the packs added for variety (11-16) that carries a held-out song's title - the same title, or one that
    # contains it (8+ letters) - is put in a group of its own, "copy", which nothing trains or tests on: a retitled copy
    # ("Smooooch" / "smooooch・∀・", an artist spelled another way) is not seen by the duplicate check, and the new packs
    # brought 34 such look-alikes of held-out official songs (research/scratch/leak_check.py). Earlier packs: as they were.
    from packs import VARIETY_PACKS
    un = lambda x: re.sub(r"[\W_]+", "", (x or "").lower()); held = {un(s["title"]) for s in kept if s["split"] != "train"} - {""}
    long_ = [h for h in held if len(h) >= 8]; copies = 0
    for s in kept:
        t = un(s["title"])
        if s["split"] == "train" and s["pack"] in VARIETY_PACKS | {9751, 9765, 9757} and (t in held or any(h in t for h in long_)):
            s["split"] = "copy"; copies += 1
    print(f"{copies} songs of the variety packs set aside as possible copies of held-out songs")
    pickle.dump(kept, open(ROOT / "index.pkl", "wb"))
    print(f"{len(songs)} songs parsed, {len(kept)} after removing duplicates, {sum(len(s['charts']) for s in kept)} charts, "
          f"{sum(s['seconds'] for s in kept) / 3600:.1f} hours of audio")
