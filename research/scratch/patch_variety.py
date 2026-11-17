"""Register the packs fetched by fetch_more.py (NOTEBOOK 11-16, 8:45 pm) in src/packs.py and have src/quality.py grade them
from the data, as it grades the fan-made DDR mixes (nobody vouches for them). Apply only when nothing that is running reads
data/index.pkl or imports packs. Old models are untouched: ORDER and FANMIX stay as they are.
  python research/scratch/patch_variety.py      (apply once; refuses if an anchor is not found exactly once)"""
import pathlib, sys
sys.path.insert(0, "research/scratch")
import fetch_more as F

def sub(path, pairs):
    p = pathlib.Path(path); s = p.read_text()
    for a, b in pairs:
        assert s.count(a) == 1, (path, s.count(a), a[:60])
        s = s.replace(a, b)
    p.write_text(s); print("patched", path)

sub("src/packs.py", [("""STYLE_OF = {pid: style for style, ids in PACKS.items() for pid in ids}""", f'''# Added 2026-11-16 (evening) at Skye's request ("I want to get broad coverage of training data. Kpop packs are also relevant.
# Want to have more variation than just edm"): fan packs picked by the kind of music, plus three official console releases.
# Nobody vouches for the fan packs: quality.py grades each from the data (auto_weight). Not in ORDER (pack 0, "not specified").
VARIETY = {{"hiphop": {F.HIPHOP},
           "kpop": {F.KPOP},
           "rock": {F.ROCK},
           "other": {F.OTHER + F.LATER + F.RAP2 + F.BROAD + F.BIG}}}      # (mixed packs: rap songs are found by artist, research/scratch/kinds.py)
VARIETY_PACKS = {{pid for ids in VARIETY.values() for pid in ids}}
PACKS["community"] = PACKS["community"] + sorted(VARIETY_PACKS)
PACKS["ddr_cs"] = PACKS["ddr_cs"] + {F.OFFICIAL}     # Disney Channel Edition (PS2), Winx Club (Wii), Hottest Party 3 (Wii)
STYLE_OF = {{pid: style for style, ids in PACKS.items() for pid in ids}}''')])

sub("src/quality.py", [("from packs import POP_PACKS, STYLE_OF, FANMIX\n", "from packs import POP_PACKS, STYLE_OF, FANMIX, VARIETY_PACKS\nAUTO = set(FANMIX) | VARIETY_PACKS          # graded from the data alone\n"),
                       ("    if pid in FANMIX:\n        return auto_weight(", "    if pid in AUTO:\n        return auto_weight("),
                       ("        if s[\"pack\"] in FANMIX:\n            nest.setdefault(", "        if s[\"pack\"] in AUTO:\n            nest.setdefault("),
                       ("""("fan-made DDR mixes (graded automatically)", lambda s: s["pack"] in FANMIX)]""",
                        """("fan-made DDR mixes (graded automatically)", lambda s: s["pack"] in FANMIX),
              ("fan packs by kind of music (graded automatically)", lambda s: s["pack"] in VARIETY_PACKS)]""")])
