"""Do the packs added on 11-16 bring copies of held-out songs into training under another name? The index puts a song in
train / val / test by its title+artist, so an exact copy lands in the same group; a retitled one ("X (full ver.)", another
spelling of the artist) would not. Here: every TRAINING song from a new pack whose title, reduced to letters and digits,
equals a held-out song's title or contains it (8+ characters) - listed with both artists, to be read by eye.
  python research/scratch/leak_check.py"""
import pickle, re, sys
sys.path[:0] = ["src", "research/scratch"]
from kinds import NEW
un = lambda x: re.sub(r"[\W_]+", "", (x or "").lower())
S = pickle.load(open("data/index.pkl", "rb")); held = {}
for s in S:
    if s["split"] != "train" and un(s["title"]): held.setdefault(un(s["title"]), []).append(s)
same, inside = [], []
for s in S:
    if s["split"] != "train" or s["pack"] not in NEW: continue
    t = un(s["title"])
    if t in held: same.append((s, held[t][0]))
    else:
        for h in held:
            if len(h) >= 8 and h in t: inside.append((s, held[h][0])); break
gold = lambda h: "official" if h.get("gold") else "fan"
print(f"new training songs: {sum(s['split'] == 'train' and s['pack'] in NEW for s in S)}; same title as a held-out song: {len(same)}; a held-out title inside theirs: {len(inside)}")
for name, L in (("SAME TITLE", same), ("TITLE INSIDE", inside)):
    print(name)
    for s, h in L: print(f"  {s['id']} pack {s['pack']} | {s['title'][:40]} | {(s['artist'] or '')[:30]}  <->  {h['split']} {gold(h)} pack {h['pack']} | {h['title'][:40]} | {(h['artist'] or '')[:30]} | {s['seconds']:.0f} s vs {h['seconds']:.0f} s")
