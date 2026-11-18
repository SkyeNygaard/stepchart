"""runs/<network>/writer.npz: what src/writer.py needs besides the network's weights, so that the generator (and the
website) never opens the training data (NOTEBOOK 11-17, "f6 into the generator"):
  vocab   the rhythm stock: half-bar rhythm per token (fill.vocab)
  share   how common each of the 8 styles is (fill.st["share"]): a song's style when nothing else says
  fam3    style counts of the TRAINING charts per (family, difficulty, level) [4, 6, 26, 8]; slot2 the same per (difficulty,
          level) [6, 26, 8] - fill.level_styles' table, drawn from as it draws (20 charts or more, else the next)
  python research/scratch/writer_data.py f6"""
import sys
sys.path[:0] = ["src", "research/scratch"]
NAME = sys.argv[1]; sys.argv = sys.argv[:1]
import pickle, numpy as np
import fill, bars

tr = pickle.load(open(f"{fill.DATA}/train.pkl", "rb")); fam3 = np.zeros((4, 6, 26, bars.NSTYLE), np.int64); slot2 = np.zeros((6, 26, bars.NSTYLE), np.int64)
for r in tr:
    c = bars.style_code(r.get("pat24", r["pat"]), r["slot"], fill.st, 24) - 1
    fam3[int(r["style"]), int(r["slot"]), int(r["meter"]), c] += 1; slot2[int(r["slot"]), int(r["meter"]), c] += 1
np.savez(f"runs/{NAME}/writer.npz", P=fill.P, vocab=np.asarray(fill.vocab, np.int64), share=np.asarray(fill.st["share"], np.float64), fam3=fam3, slot2=slot2)
draw = fill.level_styles(); g1, g2 = np.random.default_rng(5), np.random.default_rng(5)       # check: the table draws what fill.level_styles draws
for fam, slot, meter in [(0, 0, 1), (0, 2, 9), (0, 4, 18), (3, 3, 14), (2, 1, 6), (1, 4, 19), (0, 3, 25)]:
    cnt = next((t for t in (fam3[fam, slot, meter], slot2[slot, meter]) if t.sum() >= 20), None)
    mine = int(g2.choice(bars.NSTYLE, p=fill.st["share"] if cnt is None else cnt / cnt.sum())) + 1
    assert draw(fam, slot, meter, g1) == mine, (fam, slot, meter)
print(f"runs/{NAME}/writer.npz: {len(fill.vocab)} rhythms, {len(tr)} training charts counted; draws equal to fill.level_styles'")
