"""Library songs: where clear sound starts fall within the beat, and where each chart starts and ends."""
import sys, json, pathlib
import numpy as np
sys.path.insert(0, "src")
from preview import chart_json
from prep import logmel, decode
from chart import onset_strength
print(f"{'song':30s} {'tempo':>6s} | sound starts on: beat  8th  straight-16th  triplet  sixth  other | steps written on triplet positions | length  music from  first step (easiest/hardest)  last step (easiest/hardest)  music until")
tot = np.zeros(6); rows = []
for d in sorted(pathlib.Path("songs").iterdir()):
    if not (d / "info.json").exists() or "(" in d.name and d.name.endswith(("(drums)", "(vocals)")): continue
    info = json.load(open(d / "info.json")); cj = chart_json(next(d.glob("*.sm")))
    mel = logmel(decode(str(next(d.glob("*.ogg"))))); on = onset_strength(np.asarray(mel, np.float32)); z = (on - on.mean()) / (on.std() + 1e-6)
    pk = np.where((z[1:-1] > 1.0) & (z[1:-1] >= z[:-2]) & (z[1:-1] > z[2:]))[0] + 1; t = pk / 100
    bt = np.array([b[0] for b in cj["beats"]]); i = np.clip(np.searchsorted(bt, t, side="right") - 1, 0, len(bt) - 2)
    ok = (t >= bt[0]) & (t < bt[-1]); pos = np.round((t - bt[i]) / (bt[i + 1] - bt[i]) * 12).astype(int) % 12; pos = pos[ok]
    grp = np.array([np.isin(pos, g).mean() for g in ([0], [6], [3, 9], [4, 8], [2, 10], [1, 5, 7, 11])]); tot += grp
    hard = cj["charts"][-1]; trip = np.mean([n[2] == 12 for n in hard["notes"]])
    first = [min(n[0] for n in c["notes"]) for c in (cj["charts"][0], hard)]; last = [max(n[3] for n in c["notes"]) for c in (cj["charts"][0], hard)]
    L = len(z) / 100; rows.append((first[1] - t[min(4, len(t) - 1)], t[max(len(t) - 5, 0)] - last[1], L))
    print(f"{d.name[:30]:30s} {info['bpm']:6.1f} | " + "  ".join(f"{g:4.0%}" for g in grp) + f" | {trip:4.0%} | {L:5.0f} s  {t[min(4, len(t) - 1)]:5.1f}  {first[0]:5.1f} / {first[1]:5.1f}   {last[0]:5.1f} / {last[1]:5.1f}   {t[max(len(t) - 5, 0)]:5.1f}")
r = np.array(rows); print(f"\nall songs: sound starts on beat {tot[0] / len(r):.0%}, 8th {tot[1] / len(r):.0%}, straight 16th {tot[2] / len(r):.0%}, triplet {tot[3] / len(r):.0%}, sixth {tot[4] / len(r):.0%}, other {tot[5] / len(r):.0%}  (if sounds fell at random: 8%, 8%, 17%, 17%, 17%, 33%)")
print(f"hardest chart starts this long after the music: middle song {np.median(r[:, 0]):.1f} s, worst {r[:, 0].max():.1f} s; over 10 s late on {np.mean(r[:, 0] > 10):.0%} of songs")
print(f"hardest chart ends this long before the music: middle song {np.median(r[:, 1]):.1f} s, worst {r[:, 1].max():.1f} s; over 10 s early on {np.mean(r[:, 1] > 10):.0%} of songs")
