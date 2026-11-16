"""Our charts (any folder of song folders): four-bar forms and whether jumps/freezes come back with a repeated rhythm. python ours_forms.py <folder> [suffix filter]"""
import sys, json, pathlib, collections
import numpy as np
sys.path.insert(0, "src")
from preview import chart_json
import flow
root = pathlib.Path(sys.argv[1]); meta = json.load(open("runs/meta.json"))
def run(want_steps):
    F = {False: collections.Counter(), True: collections.Counter()}; nxt = {False: [0, 0], True: [0, 0]}; rep = {False: [0, 0], True: [0, 0]}; n = 0
    for d in sorted(root.iterdir()):
        sm = next(d.glob("*.sm"), None) if d.is_dir() else None
        if sm is None or d.name.endswith(("(drums)", "(vocals)")) or d.name.endswith("(step by step)") != want_steps: continue
        cj = chart_json(sm); n += 1
        for c in cj["charts"]:
            hard = int(meta["level_slots"][str(c["meter"])]) >= 3; ts, beat, state = flow.from_notes(cj, c)
            tick = np.round(beat * 48).astype(int); npan = (state > 0).sum(1); kind = np.where(npan >= 2, 2, np.where((state == 2).any(1), 3, 1))
            b0 = tick.min() // 192; nb = tick.max() // 192 - b0 + 1; bars = [dict() for _ in range(nb)]
            for tk, k in zip(tick, kind): bars[tk // 192 - b0][tk % 192] = int(k)
            pat = [tuple(sorted(b)) for b in bars]; full = [tuple(sorted(b.items())) for b in bars]
            groups = [tuple(pat[i:i + 4]) for i in range((-b0) % 4, nb - 3, 4)]
            for g in groups:
                if min(len(x) for x in g) < 2: continue
                m = {}; F[hard]["".join(m.setdefault(x, "ABCD"[len(m)]) for x in g)] += 1
            for a, b in zip(groups[:-1], groups[1:]):
                if min(len(x) for x in a + b) >= 2: nxt[hard][0] += a == b; nxt[hard][1] += 1
            for i in range(nb):
                if len(pat[i]) >= 3 and any(k != 1 for _, k in full[i]):
                    for dd in (1, 2, 4, 8):
                        if i >= dd and pat[i - dd] == pat[i]: rep[hard][0] += full[i - dd] == full[i]; rep[hard][1] += 1; break
    for hard in (False, True):
        t = sum(F[hard].values())
        if t: print(f"   {'Hard-Challenge ' if hard else 'Beginner-Medium'} ({t} four-bar groups): " + "  ".join(f"{k} {F[hard][k] / t:.1%}" for k in ("AAAA", "ABAB", "ABCD", "AAAB", "ABBB")) + f" | next group identical {nxt[hard][0] / max(nxt[hard][1], 1):.1%} | jumps and freezes back in the same places when a rhythm repeats {rep[hard][0] / max(rep[hard][1], 1):.0%} ({rep[hard][1]} cases)")
    return n
print("human charts, validation (measured before): Beginner-Medium AAAA 20.0%  ABAB 12.2%  ABCD 13.1%  AAAB 7.2%  ABBB 9.0% | next group identical 15.9% | same places 55%")
print("                                            Hard-Challenge  AAAA  9.5%  ABAB  6.5%  ABCD 33.3%  AAAB ~5%   ABBB 6.0% | next group identical  6.3% | same places 68%")
for name, ws in (("our bar-model charts", False), ("our step-by-step charts", True)):
    print(name + ":"); run(ws)
