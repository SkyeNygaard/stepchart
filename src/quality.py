"""Data quality: how much each song should count in training, which test songs form the "gold" evaluation group, and
one consistent level number per chart. Adds three fields to data/index.pkl and prints what it did.

  python src/quality.py

s["q"]       how often the song is drawn in training, relative to 1.0. Set per pack from who made the charts and from
             objective checks measured on the data (see the table printed by this script and the README):
               3.0  official arcade DDR on the modern scale (X to WORLD), and official console DDR built on licensed pop
               2.5  official arcade DDR, SuperNOVA era
               2.0  other official console DDR; official In The Groove
               1.5  official arcade DDR 1st-EXTREME (iconic, but dated conventions, almost no holds, audio 50 ms off);
                    fan packs by respected authors or with review (Fraxtil, Tsunamix, Easy As Pie, Mute Sims,
                    Notice Me Benpai, ITL Online)
               1.0  fan-made pop packs that pass the checks
               0.5  fan packs with weak sync (Cirque du ..., and pop packs whose sync sharpness is under 4.0)
               auto fan-made "DDR mixes" (added later, nobody vouches for them): 1.5 / 1.0 / 0.5 / 0 from the same three
                    measured signals alone - see auto_weight()
               0    Dance Praise packs: in three of them only 27-29% of an easier chart's steps reappear in the harder
                    chart of the same song (every other pack: 81-100%), and 12-17% of songs do not line up with their audio
             A song whose chart needed a shift more than 30 ms away from its pack's usual one, or lines up only weakly, counts half.
s["gold"]    True for official charts (arcade or console DDR, In The Groove): professionally made and consistently
             synced. Evaluations report this group first.
c["level"]   the level number to tell the model. For arcade DDR songs: the modern official level (1-19) from the
             3icecream song table, which re-rates the 1998-2006 songs that our packs still carry on the old 1-10 scale.
             For arcade songs missing from that table in an old-scale pack: 0 (unknown). Everything else: the pack's own number.
             (3icecream's fractional "tier" within a level was tested and not used: within a level it does not track how
             many steps a chart has - correlation -0.1 to -0.2 - it reflects speed changes and footwork instead.)
"""
import json, pathlib, pickle, re, sys, unicodedata
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import numpy as np
from packs import POP_PACKS, STYLE_OF, FANMIX, VARIETY_PACKS
AUTO = set(FANMIX) | VARIETY_PACKS          # graded from the data alone

MODERN_AC = {6335, 9611, 901, 9777, 9778, 1112, 1185, 9609, 9604, 5208}
SUPERNOVA_AC = {9319, 9764}
OLD_SCALE_AC = {796, 9319, 9764}
CURATED = {1855, 1856, 6807, 1857, 1718, 1719, 4020, 4021, 5113, 1483, 1484, 1485, 1486, 1487, 1488,
           4517, 2714, 2715, 2716, 2717, 2718, 2719, 2720, 7481, 2811, 2810, 9983, 5631, 5209}
WEAK_SYNC = {627, 628, 630, 631, 632}
REJECTED = {1182, 1176, 1177, 1178, 1181}


def nested(s):
    """Share of an easier chart's steps that reappear (within 20 ms) in the next harder chart of the same song."""
    cs = sorted((c for c in s["charts"] if c["slot"] < 5), key=lambda c: c["slot"])
    out = []
    for a, b in zip(cs, cs[1:]):
        ta, tb = a["t"][a["is_step"]], b["t"][b["is_step"]]
        if len(ta) and len(tb):
            out.append(np.mean(np.abs(tb[np.clip(np.searchsorted(tb, ta), 0, len(tb) - 1)] - ta) < 0.02) if len(tb) else 0)
    return float(np.mean(out)) if out else float("nan")


def auto_weight(sharpness, nesting, unsynced):
    """Weight for a pack nobody vouches for, from the three measured signals alone (see the README table)."""
    if nesting < 0.6 or unsynced > 0.15:
        return 0.0                    # not written as a set, or a sixth of it does not line up: leave it out
    if sharpness >= 4.3 and nesting >= 0.88 and unsynced <= 0.02:
        return 1.5                    # indistinguishable from the reviewed fan packs on every signal
    return 1.0 if sharpness >= 4.0 else 0.5


def pack_weight(pid, median_sharpness, nesting=1.0, unsynced=0.0):
    style = STYLE_OF[pid]
    if pid in AUTO:
        return auto_weight(median_sharpness, nesting, unsynced)
    if pid in REJECTED:
        return 0.0
    if style == "ddr_ac":
        return 3.0 if pid in MODERN_AC else 2.5 if pid in SUPERNOVA_AC else 1.5
    if style == "ddr_cs":
        return 3.0 if pid in POP_PACKS else 2.0
    if style == "itg":
        return 2.0
    if pid in CURATED:
        return 1.5
    if pid in WEAK_SYNC or median_sharpness < 4.0:
        return 0.5
    return 1.0


if __name__ == "__main__":
    norm = lambda x: re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", x or "").lower())
    txt = open("data/ratings/3icecream_songdata.js", encoding="utf8").read()
    table = {}
    for d in json.JSONDecoder().raw_decode(txt[txt.index("["):])[0]:
        table.setdefault(norm(d["song_name"]), d)
    S = pickle.load(open("data/index.pkl", "rb"))
    sharp = {}
    for s in S:
        sharp.setdefault(s["pack"], []).append(s["lag_z"])
    unsynced = {p: float(np.mean(np.array(v) < 2.5)) for p, v in sharp.items()}
    sharp = {p: float(np.median(v)) for p, v in sharp.items()}
    nest = {}
    for s in S:
        if s["pack"] in AUTO:
            nest.setdefault(s["pack"], []).append(nested(s))
    nest = {p: float(np.nanmean(v)) if np.isfinite(v).any() else 1.0 for p, v in nest.items()}
    pack_lag = {}
    for s in S:
        pack_lag.setdefault(s["pack"], []).append(s["lag"])
    pack_lag = {p: float(np.median(v)) for p, v in pack_lag.items()}
    relevelled = unknown = 0
    for s in S:      # "needed a shift" is judged against the pack's usual shift: a pack-wide audio offset is not the song's fault
        s["q"] = pack_weight(s["pack"], sharp[s["pack"]], nest.get(s["pack"], 1.0), unsynced[s["pack"]]) * (0.5 if abs(s["lag"] - pack_lag[s["pack"]]) > 3 or s["lag_z"] < 3 else 1.0)
        s["gold"] = STYLE_OF[s["pack"]] in ("ddr_ac", "ddr_cs", "itg")
        row = table.get(norm(s["title"])) if s["style"] == "ddr_ac" else None
        for c in s["charts"]:
            c["level"] = c["meter"]
            if row and c["slot"] < 5 and row["ratings"][c["slot"]] > 0:
                relevelled += c["level"] != row["ratings"][c["slot"]]
                c["level"] = row["ratings"][c["slot"]]
            elif s["pack"] in OLD_SCALE_AC:
                c["level"] = 0; unknown += 1
    pickle.dump(S, open("data/index.pkl", "wb"))
    use = [s for s in S if s["lag_z"] >= 2.5 and abs(s["lag"]) <= 7]
    tr = [s for s in use if s["split"] == "train"]
    tot = sum(s["q"] for s in tr)
    print(f"{len(S)} songs. Level numbers replaced by the modern official one: {relevelled} charts; set to unknown: {unknown} charts.")
    print("training draws by group (share of songs -> share of draws):")
    groups = [("official arcade DDR, modern", lambda s: s["pack"] in MODERN_AC), ("official arcade DDR, SuperNOVA era", lambda s: s["pack"] in SUPERNOVA_AC),
              ("official arcade DDR, 1st-EXTREME", lambda s: s["pack"] == 796), ("official console DDR, pop", lambda s: s["style"] == "ddr_cs" and s["pack"] in POP_PACKS),
              ("official console DDR, other", lambda s: s["style"] == "ddr_cs" and s["pack"] not in POP_PACKS), ("official In The Groove", lambda s: s["style"] == "itg"),
              ("fan packs, curated", lambda s: s["pack"] in CURATED), ("fan pop packs", lambda s: s["style"] == "community" and s["pack"] in POP_PACKS and s["pack"] not in REJECTED),
              ("fan packs, weak sync (Cirque)", lambda s: s["pack"] in WEAK_SYNC), ("rejected (Dance Praise)", lambda s: s["pack"] in REJECTED),
              ("fan-made DDR mixes (graded automatically)", lambda s: s["pack"] in FANMIX),
              ("fan packs by kind of music (graded automatically)", lambda s: s["pack"] in VARIETY_PACKS)]
    if nest:
        print("fan-made DDR mixes, graded from the data (sync sharpness, easier-in-harder share, share unsynced -> weight):")
        for p_ in sorted(nest, key=lambda p_: -sharp[p_]):
            print(f"  pack {p_:6d}: {sharp[p_]:.2f}  {nest[p_]:.2f}  {unsynced[p_]:.2f}  -> {auto_weight(sharp[p_], nest[p_], unsynced[p_])}   ({sum(1 for s in S if s['pack'] == p_)} songs)")
    for name, f in groups:
        g = [s for s in tr if f(s)]
        print(f"  {name:36s} {len(g):5d} songs  {len(g) / len(tr):6.1%} -> {sum(s['q'] for s in g) / tot:6.1%}")
    te = [s for s in use if s["split"] == "test"]
    print(f"test songs: {len(te)}; gold (official charts): {sum(s['gold'] for s in te)}; pop: {sum(s['pack'] in POP_PACKS for s in te)} "
          f"(official {sum(s['pack'] in POP_PACKS and s['gold'] for s in te)}, fan-made {sum(s['pack'] in POP_PACKS and not s['gold'] for s in te)})")
