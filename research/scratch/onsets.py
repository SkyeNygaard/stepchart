"""How do steps relate to where sounds start - ours against the human chart of the same song and level (each on its
own grid)? python onsets.py <split>:<kept folder> [...]"""
import sys, numpy as np
sys.path.insert(0, "src"); sys.path.insert(0, sys.argv[0].rsplit("/", 1)[0])
import pipe_critic as pc
P = pc.load(sys.argv[1:]); slot = np.array([p[0][4] for p in P])
def m(pic):
    g, f = pic[0], pic[1].astype(np.float32); step = np.isin(g, (1, 2)).any(-1).reshape(-1); z = f[..., 1].reshape(-1); on = f[..., 2].reshape(-1) > 0.5
    pos = np.arange(len(step)) % 48; q4, q8, q16 = pos % 12 == 0, pos % 12 == 6, np.isin(pos % 12, (3, 9)); strong = z >= 2.0
    r = lambda a, b: float(a[b].mean()) if b.any() else np.nan
    return (r(on, step), r(step, on), r(step, strong), r(step, on & q4), r(step, ~on & q4), r(step, on & q8), r(step, ~on & q8), r(step, on & q16), r(z, step), r(step, strong & q4), float(strong.mean()))
names = ("steps that sit where a sound starts", "sound starts that get a step", "STRONG sound starts that get a step", "quarter-note positions with a sound: stepped", "quarter-note positions without: stepped",
         "eighth positions with a sound: stepped", "eighth positions without: stepped", "sixteenth positions with a sound: stepped", "how strong the sound is under a step (typical 0-6)", "strong sound on a quarter note: stepped", "(positions with a strong sound start)")
H, O = np.array([m(p[0]) for p in P]), np.array([m(p[1]) for p in P])
print(f"{len(P)} charts ({' '.join(sys.argv[1:])}); human | ours | how often ours is higher than the human chart of the same song and level")
for nm, sel in (("Beginner-Easy", slot <= 1), ("Medium", slot == 2), ("Hard-Challenge", slot >= 3)):
    print(" ", nm, int(sel.sum()))
    for j, n in enumerate(names):
        ok = sel & ~np.isnan(H[:, j]) & ~np.isnan(O[:, j]); print(f"     {n:52s} {H[ok, j].mean():.3f} | {O[ok, j].mean():.3f} | {np.mean(O[ok, j] > H[ok, j]):.2f}")
