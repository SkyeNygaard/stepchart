# ddr-chart-gen — from a song to a playable DDR chart

Give it an audio file; it writes a StepMania song folder with five difficulties (Beginner to Challenge) of 4-panel
dance steps, plus a `preview.html` you can open in a browser to watch and hear the chart against the song.

```bash
.venv/bin/python src/generate.py "path/to/song.mp3" --title "Song name" --artist "Artist"
open "songs/Song name/preview.html"
```

The folder `songs/Song name/` can be dropped into StepMania / ITGmania / Project OutFox under `Songs/<any pack>/`.
Generating needs only `runs/` (the trained models) — not the training data.

Status and numbers below are from the night of 2026-11-12/13. **RESULTS_PENDING**

## How it works

Three stages. Each was measured separately on songs the models never saw.

1. **Tempo grid** (`src/chart.py: tempo_map`). A pretrained beat tracker ("Beat This!", CPJKU 2024) marks beats and
   bar starts. We fit one steady tempo to those marks in a way that tolerates missed beats and off-beat slips, prefer
   a round BPM when it fits equally well, then slide the grid by up to 40 ms to where the audio's own onsets sit on
   its lines best (the tracker only reports in 20 ms steps). If under 60% of tracked beats agree with any steady grid,
   the song is treated as having a wandering tempo and the grid is pinned to the tracked beat at each bar.
2. **Timing model** (`src/place.py`). For every 10 ms of the song: how likely is a step here? Inputs: the spectrogram,
   the beat tracker's output, how far we are from the song's start and end, and what is wanted (difficulty, chart
   family, steps per second). About 6 million parameters: a small convolutional front end for exact timing joined to
   a transformer for long-range rhythm.
3. **Arrow model** (`src/arrows.py`). Given the step times snapped to the grid, writes the arrows one step at a time
   (which panels, taps or holds and how long), seeing everything it wrote so far, the rhythm coming next, and what
   each step sounds like. About 5 million parameters. Two hard rules are enforced while writing: never step on a panel
   that is still being held, and never require more than two feet.

`src/generate.py` chains them and writes the `.sm` file (`src/chart.py`), Ogg audio made from the exact decode that was
analysed, and the preview page (`src/preview.py`).

## Data

Source: [StepMania Online](https://stepmaniaonline.net) pack archive (catalogue of 9,595 dance packs, 2.5 TB; we took
62 packs, 24 GB). Pack list: `src/packs.py`.

| chart family | what | songs used |
|---|---|---|
| `ddr_ac` | official arcade DDR, 1st mix through WORLD | 1,355 |
| `ddr_cs` | official home-console DDR (Ultramix, Universe, Wii, Grand Prix) | 552 |
| `itg` | official In The Groove 1, 2, 3, Rebirth | 382 |
| `community` | Fraxtil, Tsunamix, Easy As Pie, Mute Sims, Cirque du …, Notice Me Benpai, ITL Online 2024/25 | 1,225 |

3,514 songs, 12,193 charts, 117 hours of audio, 3.9 million steps.

- **Split by song, not by chart**: 3,173 songs train, 169 validation, 172 test. A song's charts all stay together, and
  the same song appearing in two packs counts once.
- **Sync check** (`chart.sync_check`): each chart is slid against its audio's onset curve. 92% line up within 10 ms as
  downloaded. One old MP3 pack sits a consistent 50–60 ms early; every song's labels are shifted by its own measured
  amount. 92 songs whose chart does not clearly line up with its audio at any shift were left out.
- **A bug worth remembering**: the first duplicate check stripped non-English characters before comparing titles,
  so 140 different songs with Japanese titles looked like copies of each other and were dropped. Found while measuring
  human-vs-human agreement (the "agreement" came out absurdly low). Fixed; the split rule was kept so no song changed
  group. Timing model v1 and arrow model a1 were trained before the fix (without those 140 songs).

## Results

RESULTS_TABLES

## What did not work, and what was changed because of it

- **Tempo grid, first version**: a straight-line fit through numbered beats gave a fully usable grid for only 57% of
  steady-tempo songs — one missed beat shifts every later beat number. Replaced by the circular fit.
- **One threshold for all steps**: the timing model is surest about on-beat steps, so a single cut-off produced
  Medium charts that were almost all quarter notes. Now three cut-offs per difficulty (on-beat, off-beat, finer),
  set on validation songs so the mix matches human charts.
- **No sense of place**: v1 of the timing model started stepping two seconds into a song; human charts wait about
  eight seconds (five bars). v2 is told how far it is from the start and the end.
- **Arrows chosen blind**: a1 never heard the music, and when run on generated step times it wrote too few jumps
  (3% of steps vs 7% in human charts). a2 gets a 30-number description of what each step sounds like.
- **Decoding every song ahead of time** in the beat-tracking script used 29 GB of memory, pushed the machine into
  swap and briefly filled the disk. Now 24 songs at a time (1.6 GB).

## Known limits

- About one song in nine still gets a flawed grid: usually double or half the tempo a human would pick (the chart
  still plays in time; the arrow colours differ), occasionally a song with a genuinely wandering tempo.
- Scoring "does it match the human chart" has a ceiling: two human charts of the same song and difficulty agree with
  each other at only about 0.70 on the same score. The timing model is at that level, so that score cannot say much
  more about quality. What would: people playing the charts.
- Steps are chosen one position at a time from independent probabilities. A model that decides each step knowing its
  own earlier choices (the way the arrow model already does for arrows) would give more deliberate rhythm patterns.
  This is the most promising next step.
- No mines, rolls, stops or tempo gimmicks are generated. Holds are generated.
- Nothing here has been play-tested on a pad.

## Reproduce

```bash
uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python torch torchaudio numpy scipy librosa soundfile \
    simfile tqdm matplotlib "setuptools<81" beat-this mir_eval resampy "git+https://github.com/chrisdonahue/ddc_onset"
python3 src/catalog.py            # pack catalogue (names and sizes)
python3 src/fetch.py              # download the 62 packs, keep charts + audio (11 GB)
.venv/bin/python src/prep.py      # spectrograms + chart JSON
.venv/bin/python src/index.py     # dedupe, split, sync check -> data/index.pkl
.venv/bin/python src/beats.py     # beat tracker over every song (25 min on the M4 Pro GPU)
.venv/bin/python src/gridcheck.py # tempo-grid quality report
.venv/bin/python src/baselines.py flux && .venv/bin/python src/baselines.py ddc
.venv/bin/python src/place.py train --name v2      # ~1 h
.venv/bin/python src/arrows.py train --name a2     # ~1 h
.venv/bin/python src/calibrate.py v2 a2            # thresholds -> runs/meta.json
.venv/bin/python src/place.py eval --name v2 --typical && .venv/bin/python src/arrows.py eval --name a2
.venv/bin/python src/endtoend.py                   # whole pipeline on the test songs
.venv/bin/python src/chart.py                      # self-check of the grid fit and the .sm writer
```

One GPU job at a time on this machine. `data/`, `runs/`, `songs/` and `.venv/` are not in git.

## Credits

- Charts and audio: the step authors and artists of the packs listed in `src/packs.py`, via StepMania Online. Used
  for training only; nothing from them is redistributed here.
- Beat tracker: Foscarin, Schlüter, Widmer, "Beat This! Accurate beat tracking without DBN postprocessing" (2024).
- Baseline: Donahue, Lipton, McAuley, "Dance Dance Convolution" (2017), weights from `chrisdonahue/ddc_onset`.
- Chart parsing: the `simfile` library. Scoring: `mir_eval`.
- Demo songs: Kevin MacLeod (incompetech.com), Creative Commons Attribution 4.0.
