"""What kind of music is a song? For the packs fetched on 11-16 for variety (fetch_more.py), and rap wherever it sits.
kind(s) -> "rap" | "kpop" | "rock" | "other new" | "old"   (s: a record of data/index.pkl)
rap = a pack that is rap throughout, or an artist on the rap list of artist_packs.py (whole words; names that are also
ordinary words are left out)."""
import re, sys
sys.path[:0] = ["src", "research/scratch"]
import fetch_more as F
from artist_packs import KINDS

RAP_PACKS = {4999, 7679, 2748, 1253, 3037, 4418}        # zib's hip hop, MONSTERS and RAPPERS, Soulja Boy, Death Grips, Posty, Bag of Peas
_skip = {"Future", "Logic", "Common", "Nas", "T.I.", "Notorious", "Gorillaz", "Will Smith", "Timbaland", "Lizzo", "The Roots"}
_RAP = re.compile("|".join(r"(?<!\w)" + re.escape(a) + r"(?!\w)" for a in KINDS["rap"].split("|") if a not in _skip) + r"|(?<!\w)Nas(?!\w)(?! ?-)|Notorious B\.?I\.?G", re.I)
_OF = {p: "kpop" for p in F.KPOP + [7061, 6989, 6990, 6991, 6992, 1960, 9819]}; _OF.update({p: "rock" for p in F.ROCK + [9145, 8829, 6533, 3613]})
NEW = set(F.ALL) | set(F.OFFICIAL)

def kind(s):
    if s["pack"] in RAP_PACKS or _RAP.search(s.get("artist") or ""): return "rap"
    return _OF.get(s["pack"], "other new" if s["pack"] in NEW else "old")

if __name__ == "__main__":
    assert kind({"pack": 1, "artist": "Kendrick Lamar feat. SZA"}) == "rap" and kind({"pack": 1, "artist": "Nasty Boys"}) == "old" and kind({"pack": 8130, "artist": "BTS"}) == "kpop"
    assert kind({"pack": 9145, "artist": "Green Day"}) == "rock" and kind({"pack": 417, "artist": "ABBA"}) == "other new" and kind({"pack": 417, "artist": "Eminem"}) == "rap"
    import pickle, collections
    S = pickle.load(open("data/index.pkl", "rb")); c = collections.Counter((kind(s), s["split"]) for s in S)
    for k in ("rap", "kpop", "rock", "other new", "old"): print(f"{k:10s} train {c[(k, 'train')]:5d}  val {c[(k, 'val')]:4d}  test {c[(k, 'test')]:4d}")
