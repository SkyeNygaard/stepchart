"""Where do the long streams in full-song charts come from, and why are the levels a song offers odd? (Skye, 11-16: "a 13
varies from impossible to not that hard"; "weirdness in which difficulties are available".)
Full songs through the analysis as the site runs it (no separated parts), one condition per run:
  now     the settings in use
  nodial  the density dial off ("bars_dial": "none" - the rhythm network's own idea of the level, one draft)
  nopush  the song's intensity not added to the timing model's opinion ("dynamics" 0)
  both    dial off and push off
  nobudget  the stamina limit off (no ceiling on fast runs and on steps per 8 s)
  plain   dial, push and stamina limit off, every rhythm of the stock allowed at every difficulty, style code as trained
          (the rhythm network nearly as it was trained; "honest" - steps only where something sounds - stays)
Also, per level band: how often a half bar's rhythm is exactly that of its twin (the earlier half bar the network is told
sounds most alike) in the draft that was kept - twin_check.py gives the human rate and the network's alone.
Per song: which of the dial's drafts was kept for each level asked (the level that draft was ASKED at), and the levels the song
ends up offering. Then two tables against human arcade test cuts of the level - steps a second (first to last step), most steps
in any 8 s, longest run of steps under 0.17 s apart: (1) the charts as WRITTEN for each level asked, before any relabelling;
(2) the charts as OFFERED, under the number they carry.
  python research/scratch/dial_check.py <device> <condition> <rhythm model> <audio> [<audio> ...]"""
import sys, json, pickle, numpy as np, torch
sys.path.insert(0, "src")
from prep import decode, logmel
from nets import drive
from place import usable
import generate, bars

dev, cond, model, songs = torch.device(sys.argv[1]), sys.argv[2], sys.argv[3], sys.argv[4:]
meta = dict(json.load(open("runs/meta.json")), bars=model, vocal_led=False)
meta.update({"now": {}, "nodial": {"bars_dial": "none"}, "nopush": {"dynamics": 0.0}, "both": {"bars_dial": "none", "dynamics": 0.0}, "nobudget": {"stamina": None},
             "plain": {"bars_dial": "none", "dynamics": 0.0, "stamina": None, "bars_own": 0, "bars_guide": 1.0}}[cond])
LAST, KEPT, WROTE, TWIN, twins = [None, None, None], {}, [], {}, []
_rs, _bf, _br = bars.rhythm_steps, bars.below_feats, generate.bar_rhythms
def rhythm_steps(charts, *a, **k):                               # remember what each draft was asked for
    pats = yield from _rs(charts, *a, **k)
    LAST[:] = [[c["meter"] for c in charts], pats, [float((p[c["twin"] >= 0] == p[np.maximum(c["twin"], 0)][c["twin"] >= 0]).mean()) if (c["twin"] >= 0).any() else np.nan for c, p in zip(charts, pats)]]
    return pats
def below_feats(above, u0, level, *a, **k):                      # called with the kept draft, once per level (the next level is shown it)
    i = next((j for j, p in enumerate(LAST[1] or []) if p is above), None)
    KEPT[level] = None if i is None else LAST[0][i]; TWIN[level] = np.nan if i is None else LAST[2][i]
    return _bf(above, u0, level, *a, **k)
def bar_rhythms(*a, **k):                                        # every level's steps as written, before the relabelling in timing_steps
    out, code = yield from _br(*a, **k); WROTE[:] = [(lv, tk) for _, lv, tk, _ in out]; return out, code
bars.rhythm_steps, bars.below_feats, generate.bar_rhythms = rhythm_steps, below_feats, bar_rhythms

def stats(t):
    t = np.unique(np.round(np.asarray(t, float), 3)); g = np.diff(t); run = best = 0
    for f in g < 0.17: run = run + 1 if f else 0; best = max(best, run)
    return len(t) / max(t[-1] - t[0], 1.0), int((np.searchsorted(t, t + 8.0) - np.arange(len(t))).max()), best + 1

def sound_twins(mel, grid, lo, hi):
    """play_measures.py's twin on our own bar lines: for bars lo..hi, the earlier bar (two or more back) that SOUNDS most alike
    (80 bands x 16 slices, similarity 0.8 or more), as an index from lo, or -1."""
    T = len(mel); fr = np.clip(np.round(grid.time_at(4.0 * np.arange(lo, hi + 2)) * 100).astype(int), 0, T - 1); nb = hi - lo + 1
    d = np.array([mel[np.linspace(fr[i], max(fr[i + 1], fr[i] + 16) - 1, 16).astype(int).clip(0, T - 1)].ravel() for i in range(nb)], np.float32)
    d = d - d.mean(0); d /= np.linalg.norm(d, axis=1, keepdims=True) + 1e-9; sim = d @ d.T; twin = np.full(nb, -1)
    for i in range(2, nb):
        j = int(sim[i, :i - 1].argmax()); twin[i] = j if sim[i, j] >= 0.8 else -1
    return twin

def sound_rate(tk, twin, lo):
    """Share of bars with a sound-alike twin whose rhythm is exactly the twin's (bars both empty not counted)."""
    pat = {}
    for b, q in zip(np.asarray(tk) // 192 - lo, np.asarray(tk) % 192): pat.setdefault(int(b), set()).add(int(q))
    ok = [(pat.get(i, set()) == pat.get(int(j), set())) for i, j in enumerate(twin) if j >= 0 and (pat.get(i) or pat.get(int(j)))]
    return float(np.mean(ok)) if ok else np.nan

human = {}
for s in pickle.load(open("data/index.pkl", "rb")):
    if s["split"] == "test" and usable(s) and s["style"] == "ddr_ac":
        for c in s["charts"]:
            if c["slot"] <= 4 and c["is_step"].sum() >= 16: human.setdefault(c.get("level", c["meter"]), []).append(stats(np.asarray(c["t"])[c["is_step"]]))
placer = generate.load_placer(meta["placer"], dev)[0]; arrow = generate.load_arrows(meta["arrows"], dev)
run = generate.fast_runner(meta, dev, placer, arrow)
asked, offered, sets, sound, twinned = [], [], [], [], []
for audio in songs:
    mel, wav22 = logmel(decode(audio)), decode(audio, 22050); KEPT.clear(); TWIN.clear()
    song = drive(generate.timing_steps(mel, wav22, audio.split("/")[-1][:24], "", "x.ogg", meta), run)
    asked += [(lv,) + stats(song["grid"].time_at(tk / generate.TICKS)) for lv, tk in WROTE if len(tk) >= 16]
    lo, hi = min(int(tk.min()) // 192 for _, tk in WROTE), max(int(tk.max()) // 192 for _, tk in WROTE); stw = sound_twins(mel, song["grid"], lo, hi)
    sound += [(lv, sound_rate(tk, stw, lo)) for lv, tk in WROTE if len(tk) >= 16]; twinned.append(float((stw >= 0).mean()))
    twins += list(TWIN.items()); offered += [(c["level"],) + stats(c["t"]) for c in song["todo"]]; sets.append(sorted(c["level"] for c in song["todo"]))
    print(f"{audio.split('/')[-1][:30]} ({len(mel) / 6000:.1f} min), {cond}: offers {' '.join(map(str, sets[-1]))}"
          + (" | draft kept, asked->as: " + " ".join(f"{lv}->{a}" for lv, a in sorted(KEPT.items()) if a != lv) if cond in ("now", "nopush") else ""), flush=True)
cell = lambda a: f"{np.median(a):5.1f} ({np.percentile(a, 10):5.1f}-{np.percentile(a, 90):5.1f})"
for name, rows in (("as WRITTEN for the level asked", np.array(asked, float)), ("as OFFERED, by the number they carry", np.array(offered, float))):
    print(f"\n{cond}, rhythm {model}, {len(songs)} songs, charts {name}: level (charts): steps/s ; most in 8 s ; longest fast run - typical (10-90%), ours | human test cuts")
    for lv in range(1, 20):
        k = rows[:, 0] == lv; h = np.array(human.get(lv, []))
        if k.sum() >= 2:
            print(f"  {lv:2d} ({k.sum():2d}): " + " ; ".join(f"{cell(rows[k, j])} | {cell(h[:, j - 1]) if len(h) > 2 else '-':>19}" for j in (1, 2, 3)))
n = np.array([len(s) for s in sets]); gaps = [max(np.diff(s)) if len(s) > 1 else 0 for s in sets]
print(f"\nlevels offered per song: typically {np.median(n):.0f} ({n.min()}-{n.max()}); hardest offered typically {np.median([s[-1] for s in sets]):.0f} "
      f"({min(s[-1] for s in sets)}-{max(s[-1] for s in sets)}); largest jump between neighbouring levels typically {np.median(gaps):.0f} (up to {max(gaps)})")
tw = np.array(twins, float)
print("half bars whose rhythm is exactly their twin's, by level asked: " + ", ".join(f"{a}-{b}: {100 * np.nanmean(tw[(tw[:, 0] >= a) & (tw[:, 0] <= b), 1]):.0f}%" for a, b in ((1, 5), (6, 9), (10, 13), (14, 19))))
sd = np.array(sound, float)
print(f"bars whose rhythm is exactly that of the earlier bar that SOUNDS most alike (play_measures.py; {100 * np.mean(twinned):.0f}% of bars have one; human test cuts 70 / 73 / 63 / 57%), by level asked: "
      + ", ".join(f"{a}-{b}: {100 * np.nanmean(sd[(sd[:, 0] >= a) & (sd[:, 0] <= b), 1]):.0f}%" for a, b in ((1, 5), (6, 9), (10, 13), (14, 19))))
