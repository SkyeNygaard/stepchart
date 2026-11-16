"""Blind play test: the human chart and ours for the same song and level on one play page, as "1" and "2" in random order.
Nobody in this field has an automatic measure of chart quality that can be trusted (research/lit_chart_generation.md), and
ours rated random arrows as more human than real charts (NOTEBOOK.md). People playing is the measure.

  python src/blindtest.py make [songs=6] [levels=6,10]   -> songs/Blind NN/ (open songs/index.html or the app), songs/blind_key.json
  python src/blindtest.py report                         the ratings given on those pages (songs/ratings.jsonl), unblinded

Songs are held-out official dance-game songs with one steady tempo. Our chart is written as in the benchmark (asked for
exactly the human's level, opening left empty like the human's), so the two differ in the charting only. Rate each of the
two on its play page; do not open blind_key.json until you are done.
"""
import json, pathlib, pickle, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import numpy as np

KEY = pathlib.Path("songs/blind_key.json")


def human_rows(c, lag, beat_at):
    """A human chart from the index (rows of time + one base-4 number: per panel 0 nothing, 1 tap, 2 freeze start, 3 freeze
    end) as {position in 48ths of a beat on OUR tempo grid: "0120"}, each note within half a 48th of where the human put it."""
    rows = {}
    for t, code in zip(c["t"], c["code"]):
        d = [(int(code) // 4 ** k) % 4 for k in (3, 2, 1, 0)]
        if any(d):
            tk = int(round(float(beat_at(float(t) + lag / 100)) * 48)); old = rows.get(tk, "0000")
            rows[tk] = "".join(str(x) if x else o for x, o in zip(d, old))
    return rows


def make_tests(n, levels):
    import torch, simfile
    from simfile.timing import TimingData
    from simfile.timing.engine import TimingEngine
    from place import usable
    from chart import notes_block
    from generate import make, load_placer
    from arrows import load_model as load_arrows
    import preview, library
    meta = dict(json.load(open("runs/meta.json")), ddr_intro=True); dev = torch.device("mps" if torch.backends.mps.is_available() else "cpu")
    models = (load_placer(meta["placer"], dev)[0], load_arrows(meta["arrows"], dev)); rng = np.random.default_rng(2026)
    songs = [s for s in pickle.load(open("data/index.pkl", "rb")) if s["split"] == "test" and usable(s) and s["style"] == "ddr_ac"
             and all(c["n_bpm_changes"] == 0 and c["n_stops"] == 0 for c in s["charts"])]
    picks = []
    for k in range(n):                                            # alternate the levels asked for; a song is used once
        lv = levels[k % len(levels)]; have = [s for s in songs if s["id"] not in {p[0]["id"] for p in picks} and any(c["meter"] == lv and c["slot"] < 5 for c in s["charts"])]
        if have:
            picks.append((have[int(rng.integers(len(have)))], lv))
    key = json.load(open(KEY)) if KEY.exists() else {}
    for k, (s, lv) in enumerate(picks, len(key) + 1):
        title = f"Blind {k:02d}"; c = next(c for c in s["charts"] if c["meter"] == lv and c["slot"] < 5)
        info = make(s["audio"], title=title, artist="which chart is more fun?", out="songs", style=s["style"], meta=meta, models=models, dev=dev, levels=[lv], honest=False)
        folder = pathlib.Path(info["folder"]); sm_path = next(folder.glob("*.sm")); sf = simfile.open(str(sm_path))
        if not sf.charts:
            print(title, "skipped: no chart written at level", lv); continue
        ours = str(sf.charts[0].notes).strip(); eng = TimingEngine(TimingData(sf))
        human = notes_block(human_rows(c, s["lag"], eng.beat_at))
        first = "human" if rng.random() < 0.5 else "ours"; order = [(human, "human"), (ours, "ours")] if first == "human" else [(ours, "ours"), (human, "human")]
        head = sm_path.read_text().split("#NOTES:")[0]
        body = "".join(f"\n#NOTES:\n     dance-single:\n     chart {i}:\n     Edit:\n     {i}:\n     0,0,0,0,0:\n{notes}\n;\n" for i, (notes, _) in enumerate(order, 1))
        sm_path.write_text(head + body)
        info["charts"] = [{"difficulty": "Edit", "level": i} for i in (1, 2)]           # nothing on the page says which is which
        info.pop("style_code", None); (folder / "info.json").write_text(json.dumps(info, indent=1)); preview.write(folder)
        key[title] = {"1": order[0][1], "2": order[1][1], "song": s["id"], "level": lv, "models": info.get("models")}
        KEY.write_text(json.dumps(key, indent=1)); print(title, "written (level asked:", lv, ")", flush=True)
    library.write_index()
    print(f"{len(key)} blind pairs. Play both charts of each (buttons 1 and 2) and rate each; then: python src/blindtest.py report")


def report():
    key = json.load(open(KEY)); got = {}
    for line in open("songs/ratings.jsonl") if pathlib.Path("songs/ratings.jsonl").exists() else []:
        r = json.loads(line)
        if r.get("song") in key and str(r.get("level")) in ("1", "2"):
            got.setdefault(r["song"], {})[key[r["song"]][str(r["level"])]] = r          # the latest rating of each chart counts
    wins = {"human": 0, "ours": 0, "tie": 0}; stars = {"human": [], "ours": []}
    for song in sorted(got):
        g = got[song]; line = f"{song} (level {key[song]['level']}, {key[song]['song']}): " + "; ".join(f"{who}: {g[who].get('rating')}" + (f" [{', '.join(g[who].get('tags') or [])}]" if g[who].get("tags") else "") for who in ("human", "ours") if who in g)
        if len(g) == 2:
            a, b = g["human"].get("rating", 0), g["ours"].get("rating", 0); wins["human" if a > b else "ours" if b > a else "tie"] += 1      # stars, 1 to 5
            stars["human"].append(a); stars["ours"].append(b)
        print(line)
    print(f"{len(got)} of {len(key)} pairs rated. Preferred: human {wins['human']}, ours {wins['ours']}, rated the same {wins['tie']}"
          + (f"; average stars: human {np.mean(stars['human']):.1f}, ours {np.mean(stars['ours']):.1f}" if stars["human"] else ""))


def demo():
    c = {"t": np.array([1.0, 1.5, 2.0, 2.5]), "code": np.array([64, 1 + 2 * 16, 3 * 16, 0])}       # Left tap; Right tap with a Down freeze; the freeze ends
    assert human_rows(c, 0, lambda t: 2 * t) == {96: "1000", 144: "0201", 192: "0300"}              # at 120 beats a minute
    assert human_rows(c, 50, lambda t: 2 * t)[144] == "1000"                                        # half a second of sync shift moves every note a beat
    print("blindtest.py self-check passed")


if __name__ == "__main__":
    a = dict(x.split("=", 1) for x in sys.argv[2:])
    demo() if len(sys.argv) < 2 else report() if sys.argv[1] == "report" else make_tests(int(a.get("songs", 6)), [int(x) for x in a.get("levels", "6,10").split(",")])
