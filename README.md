# ddr-chart-gen — from a song to a playable DDR chart

Give it an audio file; it writes a StepMania song folder of 4-panel dance charts — one for every level from 1 up to
the hardest level the song can honestly carry (at most 19; a sparse song stops earlier) — plus a `play.html` you can
play in a browser with the arrow keys or W A S D.

**The app (drag and drop, play, check sync):**

```bash
.venv/bin/python src/app.py
```

Then open http://localhost:8811. Drop a song on the page; a minute or two later it opens as a game. Arrow keys or
W A S D to play, Space to start/pause, R to restart; pick a level with the numbered buttons. Under "check sync" a tick
can be played on every beat line (is the tempo grid on the music?) or on every step. After a song you can rate the
chart ("not for me / ok / fun", a few tags, a note); ratings are appended to `songs/ratings.jsonl`. Add `--device mps`
to make chart writing faster when no training job is using the GPU.

**Without the app:**

```bash
.venv/bin/python src/generate.py "path/to/song.mp3"                 # one song -> songs/<title>/
.venv/bin/python src/generate.py "path/to/song.mp3" --follow vocals # prefer steps on the singer's syllables (or: drums)
.venv/bin/python src/library.py some/folder                          # every audio file under a folder
open songs/index.html                                                # list of everything generated; click to play
```

Each `songs/<title>/` folder (chart `.sm`, Ogg audio, `play.html`) can also be dropped into StepMania / ITGmania /
Project OutFox under `Songs/<any pack>/`. Generating needs only `runs/` (the trained models), not the training data.

Status and numbers below are from 2026-11-12/13. The generator uses timing model **v3** and arrow model **a3**
(`runs/meta.json`). Where a table still shows an older model, it says so.

## How it works

Four stages. The first, second and fourth were measured separately on songs the models never saw.

1. **Tempo grid** (`src/chart.py: tempo_map`). A pretrained beat tracker ("Beat This!", CPJKU 2024) marks beats and
   bar starts. We fit one steady tempo to those marks in a way that tolerates missed beats and off-beat slips, prefer
   a round BPM when it fits equally well, then slide the grid by up to 40 ms to where the audio's own onsets sit on
   its lines best (the tracker only reports in 20 ms steps). If under 60% of tracked beats agree with any steady grid,
   the song is treated as having a wandering tempo and the grid is pinned to the tracked beat at each bar.
2. **Timing model** (`src/place3.py`). For every 10 ms of the song: how likely is a step here? Inputs: the spectrogram,
   the beat tracker's output, how far we are from the song's start and end, and what is wanted — a level number
   (1-19) "in the style of" one game release, and how many steps per second that level typically has. About 6 million
   parameters: a small convolutional front end for exact timing joined to a transformer for long-range rhythm.
3. **Choosing the steps** (`src/generate.py`). The model's peaks are candidates. Per level:
   - three separate bars for on-beat, off-beat and finer positions, so the mix of rhythms matches human charts;
   - the bars move together until the chart has the density typical of the level asked for;
   - **a step the model is not confident about is only added where something audibly starts**, judged at the spot
     the step will actually be written, and no chart may have more steps on silence than human charts do
     (7-19% depending on difficulty). A chart is then labelled with the level its density really reaches, so a
     sparse song simply has fewer levels instead of padded ones;
   - each step is written at the coarsest note value within 18 ms of where it sounds (`chart.snap`): plain 16ths
     if possible, otherwise triplets, 32nds and finer. Swung or laid-back playing is therefore written where it is
     played, not pulled onto straight 16ths. Charts that only use quarter and 8th notes drop a step that does not fit;
   - one song, one ladder: every level's steps are taken from the level above it, as in human chart sets.
4. **Arrow model** (`src/arrows.py`). Given the step positions, writes the arrows one step at a time (which panels,
   taps or holds and how long), seeing everything it wrote so far, the rhythm coming next, what each step sounds
   like, and the intended share of jumps and holds. About 5 million parameters. Hard rules while writing: never step
   on a panel that is still being held, never require more than two feet, and no more steps inside a hold than
   official charts have.

`src/generate.py` chains them and writes the `.sm` file (`src/chart.py`), Ogg audio made from the exact decode that was
analysed, and the preview page (`src/preview.py`).

## Data

Source: [StepMania Online](https://stepmaniaonline.net) pack archive (catalogue of 9,595 dance packs, 2.5 TB; we took
152 packs). Pack list: `src/packs.py`.

| chart family | what | songs |
|---|---|---|
| `ddr_ac` | official arcade DDR, 1st mix through WORLD | 1,389 |
| `ddr_cs` | official home-console DDR (Ultramix, Universe, Wii, PS2/PS3, European "Dancing Stage"; much of it licensed pop) | 826 |
| `itg` | official In The Groove 1, 2, 3, Rebirth | 384 |
| `community` | fan packs: Fraxtil, Tsunamix, Easy As Pie, Mute Sims, Cirque du …, Notice Me Benpai, ITL Online; 38 pop packs (Andrei's Pop-Packs, Billboard, Pop Hits, K-pop, …; 1,646 songs); 33 fan-made "DDR mixes" (1,793 songs) | 4,446 |

7,045 songs, 25,323 charts, 231 hours of audio, from 152 packs. The pop packs and the fan-made DDR mixes were added on
2026-11-13. **The fan-made DDR mixes are downloaded, checked and graded but not yet in any trained model** (they still
need beat tracking), and they are left out of the benchmark, which was fixed before they arrived.

- **Split by song, not by chart**: 90% train, 5% validation, 5% test, decided by a hash of title+artist. A song's
  charts all stay together and the same song in two packs counts once. The first 172 test songs are frozen as "the
  benchmark" (`data/benchmark_test_ids.json`); 71 pop test songs were added later and are reported separately.
- **Sync check** (`chart.sync_check`): each chart is slid against its audio's onset curve; every song's labels are
  shifted by its own measured amount, and songs that do not clearly line up at any shift are left out.
- **A bug worth remembering**: the first duplicate check stripped non-English characters before comparing titles,
  so 140 different songs with Japanese titles looked like copies of each other and were dropped. Found while measuring
  human-vs-human agreement (the "agreement" came out absurdly low). Fixed; the split rule was kept so no song changed
  group. Timing models v1/v2 and arrow models a1/a2 were trained before the pop packs; v1 and a1 also before this fix.

### Not all charts are equally good (`src/quality.py`)

Every pack was graded on three things measured from the data itself:

| signal | what it catches | official modern DDR | worst packs |
|---|---|---|---|
| sync sharpness: how sharply the steps sit on the audio's onsets | charts timed by ear or by a bad auto-tool | 4.5–4.8 | 2.8–2.9 |
| share of songs in sync within 10 ms as downloaded | sloppy or shifted audio | 99–100% | 0–40% |
| share of an easier chart's steps that reappear in the next harder chart | charts that were not written as a set (machine-made or mismatched) | 91–94% | 27–29% |

What follows from it:

- **Training draws songs in proportion to a quality weight**: 3.0 for official modern arcade DDR and official console
  DDR on licensed pop; 2.0–2.5 for other official charts; 1.5 for reviewed fan packs and for the 1998–2002 arcade
  charts (iconic, but dated: almost no holds, audio 50 ms off); 1.0 for fan pop packs that pass the checks; 0.5 for fan
  packs with weak sync. Official modern arcade DDR is 20% of the songs but 34% of what the model sees; fan-made pop
  drops from 22% to 11%.
- **Five "Dance Praise" packs are excluded** (148 training songs): in three of them only 27–29% of an easier chart's
  steps reappear in the harder chart, and 12–17% of their songs do not line up with their audio.
- **A "gold" evaluation group** — the official charts among the benchmark songs — is reported first in every table.
- **One level scale.** Our oldest arcade packs still carry the 1998 scale (1–10); none of their level numbers equals
  the modern one. The [3icecream](https://3icecream.com) song table (1,534 arcade songs) gives the modern official
  level for each; 637 charts were re-levelled, and the modern number tracks chart density better (correlation 0.951
  against 0.922 for the packs' own numbers). That table also carries a fractional community "tier" inside each level.
  It was tested and **not used**: within a level it does not track how many steps a chart has (correlation −0.1 to
  −0.2); it reflects speed changes and footwork, which this generator does not write.
- **Tempo convention differs for pop**: fan pop charters keep slow songs at their real tempo; DDR's own charters
  usually double them. The "chart at double tempo below N BPM" rule was moved from 100 to 80, which costs DDR-style
  agreement 0.6 points and gains pop 4.8.

## Results

Every number below is on the **172 test songs** (never used for training or for choosing any setting) unless it
says otherwise. "Score" always means the same thing: match each predicted step to at most one human step within
20 ms; the score (F1) is high only if few predicted steps are unmatched *and* few human steps are missed. 1.0 is a
perfect copy of the human chart.

### 1. Timing: does it step where a human chart steps?

What each method saw: the audio, and which difficulty slot was wanted. Thresholds were tuned on validation songs.
602 charts from 170 songs that every method could score.

| method | all | Beginner | Easy | Medium | Hard | Challenge |
|---|---|---|---|---|---|---|
| step wherever the music gets louder (no learning) | 0.52 | 0.26 | 0.44 | 0.58 | 0.65 | 0.69 |
| Dance Dance Convolution, 2017, published weights | 0.59 | 0.35 | 0.54 | 0.63 | 0.69 | 0.75 |
| ours, v1 | 0.75 | 0.70 | 0.76 | 0.74 | 0.75 | 0.79 |
| **ours, v2** | **0.76** | 0.72 | 0.77 | 0.75 | 0.77 | 0.80 |
| ours, v2, also told the human chart's steps-per-second | 0.79 | 0.74 | 0.80 | 0.79 | 0.79 | 0.83 |
| *a second human chart of the same song and difficulty* | *0.70* | *0.58* | *0.69* | *0.71* | *0.74* | *0.78* |

- v2 beats the published model on 95% of test songs; averaged per song the gap is +0.15, and it stays between +0.13
  and +0.16 if the test songs are redrawn at random (bootstrap over songs).
- The last row is the yardstick: 97 pairs of *different* human charts for the same audio and difficulty, found in two
  packs (best alignment allowed, so if anything generous to the humans; all splits, since no model is involved).
  Humans agree with each other at about 0.70. **The timing model is at that level, so this score has stopped being
  informative** — further gains would mean copying one author's taste.
- The published model was trained on Fraxtil and In The Groove packs, which are in our test set too; that can only
  flatter it. Loosening the tolerance to 50 ms changes every row by less than 0.01, so the misses are choices, not
  sloppy timing.
- v1 vs v2: v2 knows how far it is from the song's start and end, saw 140 more songs, and its best checkpoint was
  chosen with a steadier rule. The three changes were not separated.

### 2. Tempo grid: can a chart be laid on it?

117 test songs whose human chart has one steady tempo (`src/gridcheck.py`).

| | share of songs |
|---|---|
| same tempo as the human chart (within 2%) | 91% |
| double or half the human tempo (playable, arrows coloured differently) | 7% |
| of same-tempo songs: beat lines within 10 ms of the human grid | 95% (75% before sliding the grid onto the audio) |
| of same-tempo songs: bars start where the human's do | 97% |
| fully usable as-is (same tempo, within 20 ms, never drifts a quarter beat) | 87% |

On 53 pop test songs: same tempo 85%, beat lines within 10 ms 100%, bars right 91%, fully usable 83%. (The first
table was 93% / 5% / 89% before the "double the tempo below N BPM" rule was moved from 100 to 80 for pop's sake.)

The human grids were shifted by each song's sync correction, which uses the same onset curve the grid is slid onto;
restricted to the 97 songs that needed no correction the "within 10 ms" figure is unchanged (96%).

### 3. Arrows: which panels?

610 test charts, 196,496 steps. The model is asked, step by step, how likely the human's actual arrow choice was
(human step times given). "Choices" is the number of equally likely options that uncertainty amounts to.

| | choices per step | exact match |
|---|---|---|
| guess by overall frequency | 6.8 | — |
| guess from the previous step only | 5.8 | — |
| a1 (rhythm only) | 3.0 | 57.7% |
| **a2 (also hears each step)** | 3.0 | 57.6% |

Habits when a2 writes its own arrows on the human step times of 150 test charts (human / a2): jumps 7.4% / 6.4% of
steps, holds 6.2% / 6.1%, same panel twice running 14% / 17%, each of the four panels 25% / 25%. Hold lengths:
2.9 choices for a2 against 3.7 for a1.

**What a2's audio input did and did not do.** It was added so jumps would land on musical accents. Checked on 80
test charts: in human charts the attack at jump steps is only slightly louder than at other steps (+0.07 in
log-loudness, and in just 56% of charts); a1, which hears nothing, already gets +0.06 through rhythm alone; a2 gets
+0.055. So the premise was weak and the input changes nothing visible there. a2 is kept for its better hold lengths.

### 4. The whole pipeline: audio file in, chart file out

`src/endtoend.py` generates charts for held-out official arcade DDR songs from the audio alone, reads the written
file back with the standard `simfile` library and compares it with the human chart of the same level. The run for
the current models (v3 + a3, with today's snapping) is in `runs/endtoend_v3a3.log`.

### 5. New songs: how many levels does a song honestly carry?

37 songs never seen in any form (27 from Skye's own collection, mostly hip-hop and indie; 10 Creative Commons tracks
by Kevin MacLeod), generated 2026-11-13 with the rules in "How it works" step 3. The hardest level written:

| hardest level | songs |
|---|---|
| 7-11 (sparse: slow hip-hop, ballads) | 6 |
| 12-14 | 17 |
| 15-16 | 7 |
| 18-19 (busy electronic tracks) | 7 |

Before the "only step where something sounds" rules, every song got all 19 levels and the upper ones were padding:
on "No Role Modelz" (100 BPM hip-hop) 88% of level-1 steps sat on an audible event but only 49% at level 13 and
above. Human charts keep 91-99% of their steps on an audible event up to level 12, however sparse the song
(measured on 900 well-made songs; "audible event" = the loudness-rise curve is half a standard deviation above its
average within 20 ms). The same song now gets levels 1-7 with 92-100% of steps on an audible event.
None of this says whether the charts are *fun* — play them and use the rating buttons.

### 6. Can the model hear more than loudness? (investigated 2026-11-13)

The timing model's only view of the music is a spectrogram: loudness in 80 pitch bands, 100 times a second. Would a
richer description let it step more like a human? Four tests, all on songs it never trained on. **Short answer: no —
it already steps on the same sounds humans do. What it lacks is memory of its own earlier steps (section 7).**

**a. Add-on tests** (`src/hear.py`, `src/probe.py`). Five richer descriptions were computed for the validation and
test songs: the sound split into percussive and tonal parts; the beat tracker's internal state; what a speech
recogniser (Whisper-base) makes of the audio; the song separated into drums / bass / vocals / other (Demucs); and a
pitch-aware spectrogram. A small network that sees v3's output plus one description, trained on two thirds of the
validation songs and scored on the rest, scored *worse* with every description than with none (validation F1 0.784
with none, 0.772-0.780 with one) — it over-fits on 325 songs, so on its own this is inconclusive. A heavily
restrained version (one weighted sum per description, at v3's candidate positions) cut the prediction error by 0.8%
(speech model), 0.6% (beat tracker state), 0.1% (pitch) and 0.0% (percussive/tonal); F1 did not move, on DDR or pop.
The separated instruments were looked at directly instead:

**b. Which instrument do steps sit on?** (`src/stems_study.py`; 325 validation songs separated with Demucs; a part
"starts a sound" at a step if its loudness-rise curve is one standard deviation above its own average within 20 ms.)
Official DDR / In The Groove charts, Beginner to Medium (322 charts):

| | drums | bass | other | vocals | voice, no drum | nothing starts |
|---|---|---|---|---|---|---|
| human steps | 89% | 57% | 47% | 60% | 4% | 3% |
| v3's steps | 89% | 57% | 47% | 59% | 5% | 3% |
| human steps v3 missed | 72% | 55% | 46% | 52% | 10% | 9% |
| v3 steps no human wrote | 82% | 59% | 47% | 53% | 7% | 4% |
| every beat and half-beat, for scale | 70% | 53% | 44% | 46% | 8% | 13% |

Fan-made pop looks the same (human 87 / 65 / 54 / 55, v3 88 / 66 / 53 / 56). At Hard and Challenge the human steps
v3 misses are often on *nothing*: 29-41% have no part starting a sound (fill-in notes inside fast runs). Over all
259,000 human steps in these songs, v3 misses 12.5% (Beginner-Medium) and 10.2% (Hard-Challenge); the misses that
sit on a voice without a drum are 1.4% and 1.6% of all steps. That is the most a model with perfect ears for vocals
could gain. Two thirds of the easier-level misses have a drum hit right there: v3 heard it and chose not to step.

**c. Arrows.** Do human jumps sit on stronger hits, and holds on sustained notes? Within each human chart, at Hard
and Challenge the drum attack at jumps is 0.58 standard deviations stronger than at single steps (81% of 419 charts)
— but among on-the-beat steps only it is 0.16 (61% of charts): jumps are mostly just on the beat, which the arrow
model already knows. At Beginner to Medium there is no difference (+0.04, 51%). Holds start where the drums thin
out (drum loudness over the next 0.4 s is a quarter of a standard deviation lower than after taps, in 70-75% of
charts). Small effects; not pursued.

**d. What hearing was good for.** Not accuracy, but catching bad output: the "is anything audible here" check is
what exposed the padded upper levels (section 5). And taste: `--follow vocals` / `--follow drums` weights candidate
steps by whether that separated part starts a sound there. On "No Role Modelz" at its top levels, steps on a voice
sound go from 47% to 59-64% following vocals, and steps on a drum hit from 68% to 86-87% following drums. Whether
either is more fun is for the player to say; human charts follow the drums.

### 7. What would help instead: letting the model see its own earlier steps

Today every 10 ms is decided on its own. Test (2026-11-13, validation songs only): at 475,370 candidate positions in
894 human charts (243 songs), predict whether the human stepped, with a standard boosted-tree predictor fitted on
four fifths of the songs and scored on the other fifth, five times.

| the predictor is told, besides v3's confidence | error vs. v3 alone | F1 |
|---|---|---|
| nothing | — | 0.785 |
| what v3 itself thought ½-16 beats earlier, and how busy v3 expects the passage to be | 0.0% | 0.785 |
| how many steps the human chart had in the last 2 and 8 seconds | −8.1% | 0.801 |
| whether the human stepped 4, 8, 16 beats ago | −8.1% | 0.806 |
| whether the human stepped ½, 1, 2 beats ago | −11.8% | 0.806 |
| all of the above plus the gap since the human's last step | −20.4% | 0.828 |

The best hearing description managed −0.8%. **Caveat:** the predictor is given the human's *true* earlier steps,
which a generator does not have; this measures how much structure a chart has, not the score a new model would get.
What it supports is building a timing model that decides each position knowing the positions it already chose (the
way the arrow model already works). Not built yet.


## What did not work, and what was changed because of it

- **Tempo grid, first version**: a straight-line fit through numbered beats gave a fully usable grid for only 57% of
  steady-tempo songs — one missed beat shifts every later beat number. Replaced by the circular fit.
- **One threshold for all steps**: the timing model is surest about on-beat steps, so a single cut-off produced
  Medium charts that were almost all quarter notes. Now three cut-offs per difficulty (on-beat, off-beat, finer),
  set on validation songs so the mix matches human charts.
- **No sense of place**: v1 of the timing model started stepping two seconds into a song; human charts wait about
  eight seconds (five bars). v2 is told how far it is from the start and the end.
- **Arrows chosen blind**: a1 never heard the music. a2 gets a 30-number description of what each step sounds like,
  meant to put jumps on accents. It did not (see Results 3) — the idea was wrong, not the implementation.
- **Too few jumps** when the arrow model writes on generated step times (5% of steps vs 7% in human charts): it
  drifts away from jumps when fed its own output. Fixed with one number (+0.2 on two-panel choices), checked end to
  end on validation songs, plus a guard that rewrites any chart that comes out more than 20% jumps.
- **Cleverer decisions on the same predictions** (tried on cached v2 outputs, validation first): averaging v1 and v2
  (0.760 → 0.754–0.759, worse: v1 is simply the weaker model); choosing each chart's number of steps from the model's
  own confidence (+0.003); letting similar-sounding bars of a song vote on each other (+0.000: the model already treats
  alike bars alike); listening to 41 or 82 seconds at a time instead of 20 (0.807 either way on validation). The
  same test showed where the points are: told each chart's density, v2 scores 0.78–0.80. So the lever is information,
  not decoding — hence v3, which is told the level number and the pack.
- **Holds that never ended** (a real bug, found by reading the chart files back strictly): when a hold's end fell on
  the same tick as a new arrow on the same panel, the arrow overwrote the end marker. The writer now ends a hold a
  16th before the next note on its panel, and the sampler treats a panel being released as busy.
- **Holds through dense passages**: the sampler sometimes started an 8–11 beat hold in the middle of a stream, leaving
  a one-footed tap stream around it. In 46,563 holds from official charts, 79% have no other step inside and 99% have
  at most 0/2/3/4/4 (Beginner…Challenge); that is now a hard cap.
- **A jump "nudge" that backfired**: +0.2 on jump scores matched the average jump rate, but most two-panel choices
  include a hold, so it fed holds too, and some charts ran away to 40% jumps or 30% holds (17 of 185 charts in the
  first batch for Skye's songs). Root cause: the arrow model infers a chart's character from its own first arrows.
  a3 is told the intended share of jumps and holds instead; a guard rewrites any chart that still comes out extreme.
- **Richer hearing** (2026-11-13): five richer descriptions of the sound, as add-ons to v3, moved the score by
  nothing (Results 6). The idea "it is deaf to vocals" was wrong: v3's steps sit on the same instruments as human
  steps, to the percentage point.
- **Snapping every step to straight 16ths** moved steps by up to 40 ms on swung songs: on one hip-hop track, at level 12,
  93% of the chosen steps were on an audible event before snapping and 71% after. Steps are now written at the coarsest
  note value within 18 ms.
- **Padded upper levels**: asking for level 13 on a sparse song filled the chart with steps where nothing sounds.
  Now a chart is labelled by the density it reaches with audible steps only (Results 5).
- **Counting separated instruments as "something audible"** made the check toothless: 87% of *all* beat and half-beat
  positions have some part starting a sound by that definition. The check uses the mixed sound only.
- **Generated songs were in git** until commit `fcb8250`, including re-encoded copies of commercial music. `songs/`
  is now ignored; the old commits still contain the audio and must be purged before this folder is pushed anywhere.
- **Decoding every song ahead of time** in the beat-tracking script used 29 GB of memory, pushed the machine into
  swap and briefly filled the disk. Now 24 songs at a time (1.6 GB).

## Known limits

- About one song in nine still gets a flawed grid: usually double or half the tempo a human would pick (the chart
  still plays in time; the arrow colours differ), occasionally a song with a genuinely wandering tempo.
- Scoring "does it match the human chart" has a ceiling: two human charts of the same song and difficulty agree with
  each other at only about 0.70 on the same score. The timing model is at that level, so that score cannot say much
  more about quality. What would: people playing the charts.
- Steps are chosen one position at a time from independent probabilities. A model that decides each step knowing its
  own earlier choices (the way the arrow model already does for arrows) is the most promising next step; Results 7
  measures how much there is to gain.
- A sparse song gets few levels. That is honest, but it means slow hip-hop tops out around level 7-11.
- No mines, rolls, stops or tempo gimmicks are generated. Holds are generated.
- Nothing here has been play-tested on a pad.

## Reproduce

```bash
uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python torch torchaudio numpy scipy librosa soundfile \
    simfile tqdm matplotlib "setuptools<81" beat-this mir_eval resampy scikit-learn demucs transformers \
    "git+https://github.com/chrisdonahue/ddc_onset"
python3 src/catalog.py            # pack catalogue (names and sizes)
python3 src/fetch.py              # download the packs, keep charts + audio
.venv/bin/python src/prep.py      # spectrograms + chart JSON
.venv/bin/python src/index.py     # dedupe, split, sync check -> data/index.pkl
.venv/bin/python src/beats.py     # beat tracker over every song (25 min on the M4 Pro GPU)
.venv/bin/python src/gridcheck.py # tempo-grid quality report
.venv/bin/python src/baselines.py flux && .venv/bin/python src/baselines.py ddc
.venv/bin/python src/quality.py   # quality weights, "gold" flags, unified level numbers (re-run after index.py)
.venv/bin/python src/place3.py train --name v3     # timing model, ~70 min
.venv/bin/python src/arrows.py train --name a3     # arrow model, ~1 h
.venv/bin/python src/calibrate.py v3 a3            # thresholds, level table -> runs/meta.json
.venv/bin/python src/bench.py v3 level && .venv/bin/python src/arrows.py eval --name a3
.venv/bin/python src/endtoend.py                   # whole pipeline on held-out arcade DDR songs
.venv/bin/python src/hear.py stems mps val && .venv/bin/python src/stems_study.py   # instrument study (Results 6b)
.venv/bin/python src/chart.py && .venv/bin/python src/generate.py   # self-checks: grid fit, .sm writer, step selection
```

One GPU job at a time on this machine. `data/`, `runs/`, `songs/`, `Music/` and `.venv/` are not in git.

## Credits

- Charts and audio: the step authors and artists of the packs listed in `src/packs.py`, via StepMania Online. Used
  for training only; nothing from them is redistributed here.
- Beat tracker: Foscarin, Schlüter, Widmer, "Beat This! Accurate beat tracking without DBN postprocessing" (2024).
- Baseline: Donahue, Lipton, McAuley, "Dance Dance Convolution" (2017), weights from `chrisdonahue/ddc_onset`.
- Chart parsing: the `simfile` library. Scoring: `mir_eval`.
- Instrument separation: Demucs (`htdemucs`, Défossez et al.). Speech features: OpenAI Whisper (base).
- Modern level numbers for arcade DDR: the 3icecream song table.
- Demo songs: Kevin MacLeod (incompetech.com), Creative Commons Attribution 4.0.
