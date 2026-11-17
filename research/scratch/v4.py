"""Timing model v4: v3e told the level at the END instead of at the start, so that all 19 levels of a song share the
costly part. v3e adds "which level" to its input, so the two shrinking layers, the six transformer layers and the two
growing layers all run again for every level (19 times a window). Here the style and release are still told at the start,
that long part runs ONCE per window, and the level (difficulty, level number, density if told) only steers a small top:
one shared layer, then per level a scale-and-shift, one small layer, another scale-and-shift, and the output.
  python v4.py train [steps]     continue from v3e's weights (the top is new), same examples as v3e (half with drums down)
  python v4.py score <name>      benchmark F1 as bench "level" mode on the 54 test songs' charts, next to v3e
  python v4.py cost              multiply-adds per window: v3e for 19 levels against v4"""
import sys, argparse, pathlib, math, json, numpy as np, torch, torch.nn as nn
sys.path.insert(0, "src")
import place3
from place import MEL_MEAN, MEL_STD, NBEAT

class Placer4(place3.Placer3):
    W = 160                                                   # width of the top
    def __init__(self, **kw):
        super().__init__(**kw); d = self.proj.out_features
        del self.cond, self.head
        self.early = nn.Sequential(nn.Linear(32 + 64, d), nn.GELU(), nn.Linear(d, d))           # style and release: told before the long part
        self.late = nn.Sequential(nn.Linear(64 + 64 + 2, 128), nn.GELU(), nn.Linear(128, 128))  # difficulty, level, density: told to the top
        self.shared = nn.Conv1d(2 * d, self.W, 5, padding=2)
        self.film1, self.film2 = nn.Linear(128, 2 * self.W), nn.Linear(128, 2 * self.W)
        self.mix, self.out = nn.Conv1d(self.W, self.W, 3, padding=1), nn.Conv1d(self.W, 2, 1)
        for f in (self.film1, self.film2): nn.init.zeros_(f.weight); nn.init.zeros_(f.bias)     # starts as "no steering"
    def trunk(self, mel, beat, style, pack):
        """Once per window, whatever the level: [B, W, T]."""
        x = self.proj(self.stem(((mel - MEL_MEAN) / MEL_STD).unsqueeze(1)).permute(0, 2, 1, 3).flatten(2))
        if self.use_beats: x = x + self.beat(beat[..., :NBEAT])
        x = x + self.posf(beat[..., NBEAT:]) + self.early(torch.cat([self.e_style(style), self.e_pack(pack)], -1)).unsqueeze(1)
        fine = x.transpose(1, 2); h = self.down(fine); h = self.up(self.tf((h + self.pos(h)).transpose(1, 2)).transpose(1, 2))
        return nn.functional.gelu(self.shared(torch.cat([fine, h], 1)))
    def top(self, z, slot, meter, lognps, told):
        """Per level: logits [B, 2, T]."""
        c = self.late(torch.cat([self.e_slot(slot), self.e_meter(meter), (lognps * told).unsqueeze(-1), told.unsqueeze(-1)], -1))
        g, b = self.film1(c).unsqueeze(-1).chunk(2, 1); z = z * (1 + g) + b
        z = nn.functional.gelu(self.mix(z)); g, b = self.film2(c).unsqueeze(-1).chunk(2, 1)
        return self.out(z * (1 + g) + b)
    def forward(self, mel, beat, slot, style, pack, meter, lognps, told):
        return self.top(self.trunk(mel, beat, style, pack), slot, meter, lognps, told)
    def load_state_dict(self, sd, strict=True):               # from v3e: everything but its two level-dependent parts
        if any(k.startswith("cond.") for k in sd): return super().load_state_dict({k: v for k, v in sd.items() if not k.startswith(("cond.", "head."))}, strict=False)
        return super().load_state_dict(sd, strict)

def load(name, dev):
    ck = torch.load(f"runs/{name}/best.pt", map_location="cpu"); late = any(k.startswith("shared.") for k in ck["model"])
    m = (Placer4 if late else place3.Placer3)(n_packs=ck.get("n_packs", len(place3.PACK_INDEX)), use_beats=ck.get("use_beats", True)); m.load_state_dict(ck["model"]); return m.to(dev).eval(), ck

if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "cost":
        d, T, W = 256, 2048, Placer4.W; tf = 6 * (T // 4) * 12 * d * d; down = (T // 2) * d * d * 4 + (T // 4) * d * d * 4; up = down; pos = (T // 4) * d * (d // 16) * 31
        v3 = tf + down + up + pos + T * 2 * d * 128 * 5; v4_once = tf + down + up + pos + T * 2 * d * W * 5; v4_level = T * W * W * 3 + T * W * 2
        print(f"multiply-adds per window (thousand millions): v3e per level {v3 / 1e9:.2f}, 19 levels {19 * v3 / 1e9:.1f} | v4 once {v4_once / 1e9:.2f} + per level {v4_level / 1e9:.3f}, 19 levels {(v4_once + 19 * v4_level) / 1e9:.1f} ({19 * v3 / (v4_once + 19 * v4_level):.1f} times less)")
    elif cmd == "train":
        import drumdrop
        place3.Placer3, place3.Windows3 = Placer4, drumdrop.Mixed
        score = place3.score_songs
        place3.score_songs = lambda model, songs, dev, **kw: score(model, [x for x in songs if pathlib.Path(f"data/beats/{x['id']}.npz").exists()], dev, **kw)
        steps = int(sys.argv[2]) if len(sys.argv) > 2 else 8000
        place3.train(argparse.Namespace(name=sys.argv[3] if len(sys.argv) > 3 else "v4", init="v3e", steps=steps, batch=16, lr=2e-4, eval_every=1000, quality=False, no_beats=False, no_fanmix=False))
    elif cmd == "check":                                       # shapes, and that the top's steering starts neutral
        m = Placer4().eval(); B, T = 2, 2048; mel = torch.randn(B, T, 80); beat = torch.randn(B, T, place3.NBEAT + place3.NPOS); i = lambda hi: torch.randint(0, hi, (B,))
        z = m.trunk(mel, beat, i(4), i(5)); a = m.top(z, i(5), i(20), torch.zeros(B), torch.zeros(B)); b = m.top(z, i(5), i(20), torch.ones(B), torch.ones(B))
        assert z.shape == (B, Placer4.W, T) and a.shape == (B, 2, T) and torch.allclose(a, b), (z.shape, a.shape)
        sd = torch.load("runs/v3e/best.pt", map_location="cpu")["model"]; r = m.load_state_dict(sd)
        print("v4 self-check passed;", sum(p.numel() for p in m.parameters()) / 1e6, "M weights; new (not in v3e):", sorted({k.split(".")[0] for k in r.missing_keys}))
