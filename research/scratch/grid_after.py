"""After the 11-19 deletions (centring, 12-beat tail in chart.tempo_map; bar-mark snapping in beats.track_steps; round
tempo was deleted, then restored at Skye's word): (1) the edited tempo_map == grid_rules.tm with those two off, every
song; (2) the three deletions together against today's grid (rule 2 from the stored logits, as in grid_rules), on the same measures and rule."""
import sys, numpy as np
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, "research/scratch")
import grid_rules as G
OFF = {"centre", "tail"}             # (round tempo restored at Skye's word, 11-19)


def one(s):
    z = np.load(f"data/beats_small0/{s['id']}.npz"); on = G.onset_strength(np.load(f"data/feat/{s['id']}.npy", mmap_mode="r"))
    g1, i1 = G.chart.tempo_map(z["beats"], z["downbeats"], onset=on); g2, i2 = G.tm(z["beats"], z["downbeats"], onset=on, off=OFF)
    same = bool(np.array_equal(g1.b, g2.b) and np.array_equal(g1.t, g2.t) and i1 == i2)
    L = z["logits"]; bt, dn = G.peaks(L[:, 0]), G.peaks(L[:, 1])
    before, _ = G.tm(bt, G.snap(bt, dn), onset=on); after, _ = G.chart.tempo_map(bt, dn, onset=on)
    return s["id"], same, G.measures(before, s), G.measures(after, s), not G.same_grid(before, after, s["seconds"])


if __name__ == "__main__":
    with ProcessPoolExecutor(4) as ex:
        R = list(ex.map(one, G.SONGS, chunksize=4))
    print("edited tempo_map == tm(off=centre, tail) on", sum(r[1] for r in R), "of", len(R), "songs")
    G.ARMS = {"the three deletions together": None}
    G.table({r[0]: {"the three deletions together": (r[2], r[3], r[4])} for r in R}, [r[0] for r in R], "All 542 confident-sync validation songs")
