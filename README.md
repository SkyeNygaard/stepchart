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

Status and numbers below are from 2026-11-12/13. The generator uses timing model **v3**, the rhythm chooser
(`runs/rhythm.pkl`) and arrow model **a4** (`runs/meta.json`). Where a table shows an older model, it says so.
`REDDIT_POST.md` is a short plain-language account of the whole project.

## How it works

Four stages, each measured on songs it never saw; the whole chain is measured in Results 4.

1. **Tempo grid** (`src/chart.py: tempo_map`). A pretrained beat tracker ("Beat This!", CPJKU 2024) marks beats and
   bar starts. We fit one steady tempo to those marks in a way that tolerates missed beats and off-beat slips, prefer
   a round BPM when it fits equally well, then slide the grid by up to 40 ms to where the audio's own onsets sit on
   its lines best (the tracker only reports in 20 ms steps). If under 60% of tracked beats agree with any steady grid,
   the song is treated as having a wandering tempo and the grid is pinned to the tracked beat at each bar.
2. **Timing model** (`src/place3.py`). For every 10 ms of the song: how likely is a step here? Inputs: the spectrogram,
   the beat tracker's output, how far we are from the song's start and end, and what is wanted — a level number
   (1-19) "in the style of" one game release. About 6 million parameters: a small convolutional front end for exact
   timing joined to a transformer for long-range rhythm. It scores every moment on its own.
3. **Rhythm chooser** (`src/rhythm.py`, used by `src/generate.py: with_memory`). Walks through the timing model's
   candidate steps in time order and decides each one knowing its own earlier decisions: did I step ½, 1, 2, 4, 8,
   16 beats ago, how long since my last step, how busy have I been. Boosted trees, fitted on the validation songs
   (first with the human's history, then twice more with charts it wrote itself, so it learns how far to trust its
   own history). One dial makes a chart busier or sparser. Per song:
   - the hardest level is chosen first; every easier level chooses among the steps of the level above it and starts on
     the same first step, as in human chart sets;
   - the dial moves until the chart has the density typical of its level — but **a step the chooser is not confident
     about is only added where something audibly starts**, a busier chart may not start earlier or end later than
     the chooser's own unforced version, and no chart may have more steps on silence than human charts do (7-19%
     depending on difficulty). A chart is then labelled with the level its density really reaches, so a sparse song
     simply has fewer levels instead of padded ones;
   - each step is written at the coarsest note value within 18 ms of where it sounds (`chart.snap`): plain 16ths
     if possible, otherwise triplets, 32nds and finer. Charts that only use quarter and 8th notes drop a step that
     does not fit.
4. **Arrow model** (`src/arrows.py`). Given the step positions, writes the arrows one step at a time (which panels,
   taps or holds and how long). It sees everything it wrote so far, the rhythm coming next, what each step sounds
   like, the intended share of jumps and holds, and — new in a4 — **the arrows it wrote the last time the music
   sounded like this** (the matching step in the most alike-sounding earlier bar with the same rhythm, at least two
   bars back). About 5 million parameters. Hard rules while writing: never step on a panel that is still being held,
   never require more than two feet, no more steps inside a hold than official charts have. Two small dials set on
   validation charts: a penalty on hitting the same panel twice in quick succession, a nudge towards jumps. And one
   decision taken per bar instead of per step (`arrows.echo_plan`): a bar that repeats a recent bar's rhythm is, with
   a 5% chance, written as that bar's left-right mirror image; a bar where the music returns gets the earlier bar's
   arrows back with a 7% chance (mirrored with 5%). Human charts do this; a model choosing step by step does it
   half as often.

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
2026-11-13. The fan-made DDR mixes are in the arrow model a4's training data but not in the timing model's (they still need
beat tracking), and they are left out of the benchmark, which was fixed before they arrived.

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
- **For the timing model the weighting turned out not to matter** (2026-11-13). v3 was trained without it; `v3q`
  continued v3 for 4,000 rounds with the weighting, the unified level numbers and the bad packs removed. Official
  charts 0.775 → 0.778, benchmark 0.781 → 0.784, pop 0.776 → 0.776; with the per-chart cut-off rule 0.780 → 0.781,
  0.786 → 0.786, 0.781 → 0.780. That is inside the noise and below the half-point bar set before the run, so the
  generator stays on v3. The arrow model a3 was trained with the weighting from the start.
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

**Current scoreboard** (`src/bench.py`, run 2026-11-13; one cut-off per difficulty, tuned on validation songs).
Three groups of test songs: *official* = the official charts among the benchmark songs (506 charts, the best-made
data); *benchmark* = the 172 frozen test songs (610 charts); *pop* = 65 test songs from the pop packs (241 charts).

| method, and what it is told besides the audio | official | benchmark | pop |
|---|---|---|---|
| step wherever the music gets louder (no learning); difficulty | – | 0.52 | 0.48 |
| Dance Dance Convolution, 2017, published weights; difficulty | – | 0.59 | 0.54 |
| ours, v2; difficulty (it assumes a typical density) | 0.757 | 0.759 | 0.758 |
| ours, v3; difficulty only | 0.768 | 0.771 | 0.766 |
| **ours, v3; level number and game style (what the generator does)** | **0.775** | **0.781** | **0.776** |
| same, with a per-chart cut-off chosen from the model's own confidence | 0.780 | 0.786 | 0.781 |
| ours, v3; also the human chart's own steps per second | 0.775 | 0.781 | 0.777 |
| *a second human chart of the same song and difficulty* | | *0.70* | |

v3 by difficulty on the benchmark (level mode): Beginner 0.729, Easy 0.786, Medium 0.786, Hard 0.784, Challenge
0.825. Loosening the tolerance from 20 to 50 ms adds 0.003-0.007, so the misses are choices, not sloppy timing.

- Knowing the level number is worth a point (0.771 → 0.781). Knowing the exact density on top of that is worth
  nothing: the level already says how busy the chart is.
- v2 was trained before the pop packs existed, so its pop column is on music it never saw the like of. The two
  baselines were scored on 602 of the 610 benchmark charts.
- The per-chart cut-off rule (keep the k strongest candidates, k chosen to maximise the expected score given how
  often candidates of each strength turn out to be real steps) is a scoring device; the generator uses the
  per-level density rule described under "How it works".

**First-generation comparison, by difficulty** (run 2026-11-12, before the pop packs; 602 charts from 170 songs that
every method could score; each method told the difficulty):

| method | all | Beginner | Easy | Medium | Hard | Challenge |
|---|---|---|---|---|---|---|
| step wherever the music gets louder (no learning) | 0.52 | 0.26 | 0.44 | 0.58 | 0.65 | 0.69 |
| Dance Dance Convolution, 2017, published weights | 0.59 | 0.35 | 0.54 | 0.63 | 0.69 | 0.75 |
| ours, v1 | 0.75 | 0.70 | 0.76 | 0.74 | 0.75 | 0.79 |
| ours, v2 | 0.76 | 0.72 | 0.77 | 0.75 | 0.77 | 0.80 |
| *a second human chart of the same song and difficulty* | *0.70* | *0.58* | *0.69* | *0.71* | *0.74* | *0.78* |

- v2 beats the published model on 95% of test songs; averaged per song the gap is +0.15, and it stays between +0.13
  and +0.16 if the test songs are redrawn at random (bootstrap over songs).
- The last row is the yardstick: 97 pairs of *different* human charts for the same audio and difficulty, found in two
  packs (best alignment allowed, so if anything generous to the humans; all splits, since no model is involved).
  Humans agree with each other at about 0.70. **The timing model is past that level, so this score has stopped being
  informative** — further gains would mean copying one author's taste.
- The published model was trained on Fraxtil and In The Groove packs, which are in our test set too; that can only
  flatter it.
- v1 vs v2: v2 knows how far it is from the song's start and end, saw 140 more songs, and its best checkpoint was
  chosen with a steadier rule. The three changes were not separated. v2 vs v3: v3 is told the level number and the
  pack, saw the pop packs, and keeps a running average of its weights; again not separated.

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

The model is asked, step by step, how likely the human's actual arrow choice was (human step times given).
"Choices" is the number of equally likely options that uncertainty amounts to. Today's test set: 1,088 charts,
319,718 steps.

| | choices per step | exact match |
|---|---|---|
| guess by overall frequency | 6.8 | — |
| guess from the previous step only | 5.9 | — |
| a2 (hears each step; never saw pop charts) | 3.3 | 55.4% |
| a3 (also told the pack, the level and the intended share of jumps and holds) | 3.0 | 58.1% |
| **a4** (also sees the arrows it wrote the last time the music sounded like this; also trained on the fan-made mixes) | **2.8** | **60.2%** |

What a4's new input buys shows in the chart critic (Results 8): at Hard and Challenge, arrows come back for a
repeated bar in 16% of cases (human 17%, a3 6%). With that input blanked, the same model manages 2%, so the gain is
the input and not the extra training data.

On the original 610 test charts (196,496 steps): a1 (rhythm only) 3.0 choices, 57.7% exact; a2 3.0 choices, 57.6%.
a1 and a2 inferred a chart's character from their own first arrows and sometimes ran away into wall-to-wall jumps
or holds (see "What did not work").

**What the audio input did and did not do.** It was added in a2 so jumps would land on musical accents. Checked on
80 test charts: in human charts the attack at jump steps is only slightly louder than at other steps (+0.07 in
log-loudness, and in just 56% of charts); a1, which hears nothing, already gets +0.06 through rhythm alone; a2 gets
+0.055. So the premise was weak. Results 6c repeats the check with separated instruments and finds the same.

### 4. The whole pipeline: audio file in, chart file out

`src/endtoend.py` generates charts for held-out official arcade DDR songs from the audio alone — tempo grid, timing
model, rhythm chooser, snapping, arrows, file writing — reads the written file back with the standard `simfile`
library and compares it with the human chart of the same level number. Nothing from the human chart is used except
which levels exist. The "only where something sounds" rules are switched off here so that exactly the levels asked
for come out. 62 songs, 233 charts, run 2026-11-13 with the final generator (human → generated):

| | charts | score (20 ms) | steps written vs human | first step at | quarter / 8th / 16th positions | jumps | holds |
|---|---|---|---|---|---|---|---|
| Beginner | 53 | 0.736 | ×0.93 | 8.0 s → 7.6 s | 99/1/0% → 99/1/0% | 6% → 5% | 4% → 5% |
| Easy | 54 | 0.764 | ×0.97 | 8.1 s → 7.4 s | 94/5/0% → 93/6/1% | 7% → 6% | 6% → 7% |
| Medium | 54 | 0.768 | ×0.99 | 8.0 s → 7.4 s | 68/27/4% → 74/21/3% | 8% → 7% | 7% → 6% |
| Hard | 54 | 0.796 | ×1.02 | 8.0 s → 7.3 s | 52/34/13% → 54/35/7% | 8% → 7% | 5% → 5% |
| Challenge | 18 | 0.803 | ×0.99 | 8.2 s → 7.2 s | 47/32/15% → 50/33/14% | 10% → 7% | 4% → 4% |
| all | 233 | **0.769** | | | | | |

0.777 on the 174 charts whose human version has one steady tempo, 0.747 on the 59 with tempo changes or stops (which
the generator never writes).

**How it got there**, same songs each time:

| generator | all | Beginner | Easy | Medium | Hard | Challenge |
|---|---|---|---|---|---|---|
| morning of 2026-11-13: cut-offs per rhythm kind, old snapping, a3 | 0.735 | 0.693 | 0.718 | 0.745 | 0.772 | 0.762 |
| + steps written where they sound (new snapping) | 0.737 | 0.690 | 0.717 | 0.747 | 0.781 | 0.774 |
| + rhythm chooser instead of cut-offs | 0.769 | 0.737 | 0.764 | 0.768 | 0.796 | 0.802 |
| + arrow model a4, dials, start rule (final) | 0.769 | 0.736 | 0.764 | 0.768 | 0.796 | 0.803 |

The chooser's gain is much larger here (+0.032) than in the timing-only test (+0.004, Results 7) because it also
replaced a crude rule: easier levels used to rank the harder level's steps by "confidence divided by that rhythm
kind's cut-off", which favoured off-beat steps. Easy charts came out with 13% 8th notes against 5% in human charts
and started 1.3 s late; now 6% and 0.7 s early.

Still off: charts start about 0.7 s (one or two beats) before human ones; Hard has too few 16th notes (7% against
13%); jumps are a little rare from Hard up; and at Hard/Challenge 25% of jumps are squeezed between fast neighbours
against 15% in human charts.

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

### 7. Letting the model see its own earlier steps (tested, then built, 2026-11-13)

The timing model decides every 10 ms on its own. **The test first** (validation songs only): at 475,370 candidate
positions in 894 human charts (243 songs), predict whether the human stepped, with a boosted-tree predictor fitted on
four fifths of the songs and scored on the other fifth, five times.

| the predictor is told, besides v3's confidence | error vs. v3 alone | F1 |
|---|---|---|
| nothing | — | 0.785 |
| what v3 itself thought ½-16 beats earlier, and how busy v3 expects the passage to be | 0.0% | 0.785 |
| how many steps the human chart had in the last 2 and 8 seconds | −8.1% | 0.801 |
| whether the human stepped 4, 8, 16 beats ago | −8.1% | 0.806 |
| whether the human stepped ½, 1, 2 beats ago | −11.8% | 0.806 |
| all of the above plus the gap since the human's last step | −20.4% | 0.828 |

The best hearing description managed −0.8%. But the predictor here is given the human's *true* earlier steps, which
a generator does not have.

**Then the build** (`src/rhythm.py`), scored the honest way: fitted on validation songs, then run on its own
decisions on the test songs, one dial per difficulty set on validation songs.

| | official | benchmark | pop |
|---|---|---|---|
| timing model alone, one cut-off per difficulty | 0.775 | 0.780 | 0.776 |
| chooser fitted only on the human's history (first attempt, small neural network) | 0.755 | 0.763 | 0.754 |
| **chooser, boosted trees, also fitted on charts it wrote itself (in use)** | **0.778** | **0.784** | **0.780** |

The first attempt was *worse* than no memory: its own small mistakes fed back into its history and compounded. Two
changes fixed it. Boosted trees instead of the network (error on left-out songs 0.326 against 0.334-0.343; the
network also got worse when given features that carry nothing). And two more fitting rounds in which the charts it
had written itself, for songs it was not fitted on, were added as further histories with the human's steps still
the answer: validation score 0.766 → 0.783 → 0.783.

Rhythm reuse — when a bar sounds like an earlier bar, the share that gets the same rhythm again (test charts,
measured on the tracked beats): Beginner-Medium human 15.0%, timing model alone 14.0%, chooser 17.3%;
Hard-Challenge human 10.5%, timing model alone 7.2%, chooser 9.2%. The real pay-off is in the whole pipeline
(Results 4).

### 8. What chart writers say makes a chart good, and how ours measure up (2026-11-13)

Read: "The Beginners Guide to stepping in Stepmania" (Galamoth), "The Cromulent Guide to Crossovers" (sorae), a
fundamentals guide on motifs and pacing from the same circle (all public Google Docs linked from StepMania charting
communities), and the "Advanced Simfile Creation Bible" (overthefraildream.net). What they agree on, and where the
generator stands:

| what the guides say | status here |
|---|---|
| steps sit on sounds; in sync | enforced (Results 5) and measured (Results 2) |
| easier charts use only simple note values and leave space | enforced by difficulty; mix matches human charts (Results 4) |
| feet alternate; no forced same-foot-twice; crossed legs only on purpose, never left twisted backwards | learned from data, matches official charts (below) |
| few steps during a hold; jumps not in the middle of fast runs | hold rule enforced; jumps in runs match on human rhythms, too many in whole charts |
| repeated sounds get repeated movements; repeated sections get the same steps, sometimes mirrored | rhythm: matches human charts. Arrows: a4 matches on human rhythms, **half as often in whole charts** (below) |
| follow one instrument per section; add layers for harder charts | already learned by the timing model (below) |
| build with the song: opening not the hardest part, climax hardest, ease off at the end | at the level two human charters agree with each other (below) |
| stronger sounds get stronger movements (jumps on loud hits) | weak even in official charts (Results 6c); not modelled |
| low sounds to the left, high sounds to the right | not a convention in pad charts: 50.0-50.4% (below) |

**The chart critic** (`src/flow.py`). Feet are not written in a chart, so the critic finds the least awkward way to
assign a foot to every step and counts the awkwardness that remains. 120 held-out official charts; "ours" is the
arrow model writing arrows for the *same* step positions, so only arrow choice differs.

| | Easy-Medium: human / a3 / a4 | Hard-Challenge: human / a3 / a4 |
|---|---|---|
| forced same-foot-twice in fast passages, per 100 steps | 0.0 / 0.0 / 0.0 | 0.5 / 0.4 / 0.4 |
| crossed-leg steps per 100 | 0.8 / 0.8 / 0.9 | 4.0 / 3.3 / 3.2 |
| twisted-backwards steps per 100 | 0 / 0 / 0 | 0 / 0 / 0 |
| same panel twice in quick succession, per 100 | 0.7 / 2.0 / 1.3 | 3.0 / 4.3 / 2.9 |
| jumps squeezed between fast neighbours, % of jumps | 0.5 / 1.5 / 1.5 | 12.9 / 12.8 / 13.3 |
| jumps, % of steps | 7.5 / 6.8 / 7.0 | 8.5 / 7.5 / 8.0 |

(a4 with its two dials, set on validation charts; without them it gives 1.7 / 4.7 quick same-panel repeats.)

**Do the arrows come back when the music does?** For each bar with at least 3 steps, find the earlier bar (at least
two bars back, same rhythm) that sounds most like it, and ask whether the arrows are identical or the left-right
mirror image.

| the bar sounds like an earlier bar | Easy-Medium: human / a3 / a4 | Hard-Challenge: human / a3 / a4 |
|---|---|---|
| arrows identical | 9.3% / 12.3% / 10.1% | 6.3% / 2.1% / 7.2% |
| arrows mirrored | 11.5% / 6.7% / 10.9% | 10.4% / 3.7% / 9.0% |

Human charters bring arrows back for repeated music three to seven times more often than for unrelated bars — but
only in about a fifth of such bars, and more often mirrored than copied. a3 could not do it at Hard and above because
it only sees its last 96 steps, about 20 seconds there. a4 matches the human rate and the human preference for
mirroring.

**In whole generated charts** (Results 4's 62 songs, human → generated; here the rhythm is ours too). Bars that reuse
the exact rhythm of a bar 1, 2, 4 or 8 bars earlier: 23.9 → 21.5 per chart at Beginner-Medium, 29.2 → 28.6 at
Hard-Challenge. A chart's four favourite bar rhythms fill 81% → 82% of its bars (47% → 56% at Hard-Challenge). So
rhythm repeats as it does in human charts. Arrows come back for an alike-sounding bar less often than in human
charts: 13% against 29% at Beginner-Medium, 10% against 19% at Hard-Challenge (3% with a3). Why whole charts fall
short of what a4 does on human rhythms is not yet known. Foot flow in whole charts: quick same-panel repeats 0.8 /
4.2 per 100 steps (human 0.9 / 3.0), crossed legs 1.1 / 6.7 (1.0 / 5.0), forced same-foot-twice 0.1 / 0.7 (0.0 / 0.7).

> **A measuring error that stood for most of a day.** Until the evening of 2026-11-13 this section said whole
> generated charts reuse a bar's rhythm half as often as human charts (12 against 24-29). That was the critic, not the
> charts: beat positions read back from a written file are off by a hair, and a step exactly on a bar line was
> sometimes counted in the bar before. Human charts never went through a file, so only our side was undercounted. It
> was caught because a second measure of the same thing (favourite bar rhythms) disagreed. Three fixes were built
> against the false gap (below, "What did not work"); `flow.from_notes` now snaps positions and has a check for it.

**One instrument per section.** In each 10-second stretch of 891 validation charts, which separated instrument do
most steps land on? Human: drums 83%, bass 7%, other 6%, vocals 4% at Beginner-Medium (61 / 14 / 14 / 11% at
Hard-Challenge). Timing model: 84 / 7 / 5 / 4% (63 / 15 / 13 / 9%). It follows the same instrument as the human chart
in 89% of stretches (82% at Hard-Challenge), and puts the same share of its steps on that instrument (92% and 81%).
Nothing to add.

**Song shape.** Each chart's steps were spread over 12 equal parts of the chart. Our spread agrees with the human
chart's at 0.35 (Beginner-Medium) and 0.45 (Hard-Challenge), where 1 is the identical shape. Two *different human
charts of the same song and difficulty* (596 pairs) agree at 0.38 and 0.48. So there is almost nothing left to
match. One real difference: ours are flatter (spread of the 12 parts 0.16 against 0.20).

**Low left, high right?** On 844 test charts, when the pitch band of the new sound at a step moves clearly up or
down from the previous step, the arrow moves the matching way 50.3% of the time in official charts and 50.0% in
fan-made ones (average wobble ±0.7%). Not a thing in pad charts, at least by this crude measure of pitch.


### 9. Which part of a full song is charted (2026-11-13)

Every song the models learned from is a cut (official arcade DDR: median 1:47; fan-made pop packs: 1:59, 3% over
3:00), so the generator charted a 5-minute song in full. To learn how cuts are made, `src/cuts.py`:

1. **finds pairs**: a charted song and a clearly longer recording with the same title — another pack's copy, or one of
   three packs of long versions of DDR songs (ids 4874, 2470, 10579, downloaded for this only; not training data).
   104 candidates;
2. **matches the audio**: every 5-second piece of the cut is slid along the long version (20 descriptions a second of
   40 pitch bands); the sequence of best positions is chosen as a whole, so repeated music does not confuse it. Where
   the position jumps, the editor spliced. 37 candidates turned out to be other recordings (covers, remixes); **67 are
   real cuts**, 50 of them with a clean edit list of four pieces or fewer.

What the 50 human cuts do (median full song 3:31, median cut 1:47):

| | |
|---|---|
| start within the song's first 5 s / 15 s / 30 s | 56% / 78% / 92% |
| run to the song's last 10 s | 70% |
| one piece / two / three / four | 12% / 44% / 30% / 14% |
| pieces in the song's own order | 98% |
| typical two-piece cut | first piece 62 s, then 80 s of the middle skipped, then the ending |
| share of each tenth of the song that is kept | 65, 85, 78, 60, 45, 33, 26, 37, 47, 52% |

Examples: "TiK ToK" 0:00-1:38 + 3:02-3:19; "ONLY GIRL" 0:09-1:27 + 3:15-3:54; "Dynamite Rave" (long version)
0:13-0:51 + 1:30-2:09 + 2:34-2:50; "Koko Soko" 0:00-0:54 + 1:49-2:21.

**Can a model predict what editors keep?** Share of the human cut's material that a recipe of the same length also
keeps:

| recipe | mean |
|---|---|
| the last part of the song only | 38% |
| the middle only | 46% |
| the first part only | 64% |
| opening 80% + ending 20% | 66% (65-67% when the split is chosen on half the songs and tested on the other half) |
| the same on bar lines, joined where the music matches | 66% |
| **a predictor of "did the editor keep this bar"** (position, loudness, how often the bar's music returns, section starts), fitted without the song being tested | **67%** |
| *a second human cut of the same recording (5 pairs, probably not independent)* | *92%* |

With 50 examples the model learns nothing beyond the recipe, so **the cropper is the recipe** (`cuts.crop`, on by
default for songs more than 30 s longer than 1:47; `--crop 0` charts the whole song): the opening, then the ending,
both in whole bars; the join goes where the bar before the cut sounds most like the bar before the music resumes, the
second piece is slid by up to 50 ms until the two sides line up, and a 20 ms cross-fade hides the seam. On three
full-length songs the cut came out at a steady tempo with the chart exactly in sync, and charting takes 11-13 s
instead of two minutes. Nobody has yet listened to the joins.


### 10. Do real charts differ from ours in ways a player would notice? (audit, 2026-11-13)

Same 62 held-out songs as Results 4; each generated chart against the human chart of the same level
(`src/flow.py: texture`, printed by `src/endtoend.py`). Human → ours.

**What already matches**

| | Beginner-Medium | Hard-Challenge |
|---|---|---|
| steps on quarter / 8th / 16th notes | 87/11/1.5% → 88/10/1.3% | 51/34/13% → 51/36/9% |
| steps on triplet or swung positions | 0.3% → 1.0% | 2.7% → 3.7% |
| bars that reuse an earlier bar's rhythm, per chart | 23.9 → 21.5 | 29.2 → 28.6 |
| bars filled by the chart's four favourite bar rhythms | 81% → 82% | 47% → 56% |
| busiest bar against the average bar | 1.7 → 1.6 | 1.7 → 1.6 |
| jumps that land on the first beat of a bar | 53% → 48% | 24% → 24% |
| last step is a jump or a freeze | 72% → 79% | 78% → 74% |
| freezes, share of steps | 5.3% → 5.4% | 4.9% → 4.0% |
| rests of two beats or more, per 100 beats | 19.5 → 19.5 | (differs, below) |
| where the busy parts of the song are | at the level two human charters agree (Results 8) | |

**What differs**

| | Beginner-Medium | Hard-Challenge |
|---|---|---|
| longest unbroken run of 8th notes or faster, steps | 6.9 → 11.3 | 62 → 116 |
| rests of two beats or more, per 100 beats | – | 3.2 → 2.0 |
| 16th notes: share of steps / share of steps inside runs of 5+ | – | 13% / 9% → 9% / 11% |
| jumps squeezed between fast neighbours, share of jumps | 0.7% → 0.5% | 15% → 33% |
| arrows come back for an alike-sounding bar | 29% → 13% | 19% → 10% |
| chart-to-chart spread in the share of jumps / freezes (points) | 6.1 / 5.1 → 3.3 / 2.8 | 4.9 / 5.0 → 3.8 / 2.0 |

In words: at the hard levels human charters give the player breathers, use 16th notes as short bursts, and keep jumps
out of fast runs; ours writes long even streams. And human charts differ from one another more: the arrow model is
told the average share of jumps and freezes for the difficulty, and the song itself predicts only 7-10% of how
jump- or freeze-heavy its human chart is (1,200 official songs, boosted trees, songs not seen in fitting) - the rest
is the charter's style.

Two fixes for the runs and rests were tried and removed ("What did not work"). None of these differences has been
tied to how much fun a chart is: no chart has been rated yet (`songs/ratings.jsonl` is empty).


### 11. A judge for "does this look human", and a round of structure experiments (2026-11-14)

**The judge** (`python src/flow.py judge runs/endtoend_<split>.json`). Boosted trees are trained to tell our whole
charts from the human charts of the same songs and levels, from every measure in the critic, and scored on songs they
were not fitted on. 0.5 = cannot tell them apart, 1.0 = always can. It is the nearest thing here to one number for
chart quality until charts are rated by a player; it wobbles by about 0.015 depending on how the songs are split.
On the validation songs (243 charts) it scores **0.886**: with only the 16 rhythm measures 0.854, with only the 18
arrow and foot measures 0.759. Rhythm is what gives our charts away.

Scrambling one measure at a time shows what it leans on: *how much the number of steps changes from one bar to the
next* costs it 0.179; the share of freezes 0.062; the number of different bar rhythms 0.056; nothing else more than
0.03. Human → ours on those songs:

| | human | ours |
|---|---|---|
| change in steps from one bar to the next (mean) | 1.12 | 0.88 |
| how alike a bar's step count is to the next bar's (-1..1) | 0.23 | 0.45 |
| ... to the bar two on | 0.25 | 0.36 |
| bars with exactly as many steps as the bar before | 39% | 50% |
| bars that reuse an earlier bar's exact rhythm, per chart | 26.5 | 21.3 |
| different bar rhythms per 100 bars | 23.6 | 28.8 |

A human charter switches often between a small set of clearly different bar rhythms. Ours writes stretches of
near-identical bars that differ by a step here and there.

**Experiments**, whole pipeline on validation songs. Judge = mean over six splits; agreement = score against the
human chart as in Results 4.

| generator | judge | agreement |
|---|---|---|
| as at the end of Results 10 | 0.886 | 0.779 |
| + mirror rule, 5% | 0.877 | 0.779 |
| **+ mirror rule 5% and returning-section echo 7% (adopted)** | **0.881** | **0.779** |
| + each song leans jump-heavy or freeze-heavy (drawn once per song) | 0.881 | 0.779 |
| + tidy pass: alike-sounding bars share a rhythm if within 2 steps | 0.872 | 0.765 |
| + tidy pass, within 4 steps and looser likeness | 0.866 | 0.753 |
| + neighbouring bars lean opposite ways | 0.916 | 0.770 |
| + section moods (each 8 bars a little busier or sparser), gentle / strong | 0.923 / 0.943 | 0.767 / 0.734 |
| + rhythm chosen by weighted chance per step | 0.928 | 0.751 |
| + ... as a habit per position in the bar, song-wide | 0.935 | 0.712 |
| + ... habits and moods per 8-bar section | 0.970 | 0.721 |

- **Adopted: the echo rules** (How it works, step 4). They do not move the judge beyond its wobble, but they fix the
  arrow measures they aim at. Test songs, human / before / after: repeated-rhythm bars mirrored 21% / 9% / 16% at
  Beginner-Medium and 11% / 4% / 9% at Hard-Challenge; a returning section's arrows identical 13% / 6% / 10% and
  7% / 2% / 7%, mirrored 16% / 7% / 15% and 13% / 8% / 14%. Cost: crossed-leg steps at Hard-Challenge 6.7 → 7.6 per
  100 (human 5.0). On the test songs the judge scores 0.910 without the
  echo rules and 0.905 with them (inside its wobble); agreement with the human chart is 0.769 either way.
- **The idea behind the chance experiments** was that our charts are the *consensus* chart: they agree with a human
  chart at 0.77-0.78 while two human charts agree at 0.70. Timing only, on the benchmark, choosing by weighted chance
  did behave as predicted - agreement fell towards 0.70 (0.80 → 0.73 at Hard-Challenge at full chance) and the
  over-long runs shrank to human length (135 → 60 steps; human 90). But in whole charts every version was *easier*
  to tell from human charts: chance makes every bar different (bars that repeat a rhythm 21 → 13) and pulls the
  easier levels off the beat. Human variety is not noise.
- **The tidy pass** is the only variant the judge prefers, by about its wobble, and it costs 1.4-2.6 points of
  agreement while making Hard charts lean on a few rhythms more than human ones do (61% of bars in the four
  favourites against 48%). Not adopted.
- **What this points to.** Rules bolted onto step-by-step choices cannot produce "few bar rhythms, switched often".
  A rhythm model that chooses a whole bar's rhythm at a time from a learned stock could (in official charts the 32
  most common bar rhythms cover 98% of Easy bars, 76% of Medium, 52% of Hard). Not built.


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
- **Rhythm chooser, first attempt** (2026-11-13): fitted only on the human's history it scored 0.763 on the benchmark
  against 0.780 without it — it trusted a history it does not have when running alone. Fixed by also fitting it on
  charts it wrote itself (Results 7).
- **A small neural network for that chooser** over-fitted: without any history features it was worse than using the
  timing model's confidence alone (0.487-0.500 against 0.453). Boosted trees were not (0.453).
- **Adding chance or contrast to the rhythm by rule** (2026-11-14, Results 11): per step, as habits, per section, as
  section moods, as alternating bars. All five made the charts easier to tell from human ones.
- **Three fixes for a gap that was not there.** The critic undercounted repeated rhythms in generated charts
  (Results 8), so "our rhythms repeat half as often" was false. Built against it and removed: a rhythm look-back at
  "the same spot in the most alike-sounding earlier bar" (timing-only score down 0.002); a tidy-up pass that made
  alike-sounding bars share a rhythm (whole-pipeline score 0.772 → 0.758); and the idea of a bar-by-bar rhythm model,
  dropped when the corrected count came in.
- **Telling the rhythm chooser how long its current unbroken run has lasted**, so it could learn when human charts
  take a breath: whole-pipeline score 0.769 → 0.772, but the runs stayed twice as long as human ones (112 steps
  against 62) and rests as rare. Removed.
- **Ranking an easier level's steps by "confidence divided by its rhythm kind's cut-off"** favoured off-beat steps:
  Easy charts had 13% 8th notes against 5% in human charts. The rhythm chooser replaced the whole scheme.
- **Training the timing model more on better-made charts** (v3q, 2026-11-13): +0.003, inside the noise (see Data).
  The timing model is not limited by which charts it sees most.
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
- The rhythm chooser is a second stage on top of the timing model's candidates and was fitted on 243 validation
  songs only. A timing model that itself decides step by step, trained on everything, might do better.
- **Cuts of full-length songs are made by a recipe**, not learned (Results 9): 50 example cuts were not enough for a
  model to beat it, and the joins have not been listened to.
- Writing a song's 19 levels takes about two minutes on the GPU; the rhythm chooser's step-by-step pass is about a
  quarter of that.
- **Hard charts do not breathe like human ones** (Results 10): unbroken runs twice as long, fewer rests, 16th notes
  in long runs rather than short bursts, a third of jumps inside fast runs. Two attempts to fix this failed.
- **Neighbouring bars are too alike** (Results 11): the judge tells our charts from human ones 88% of the time, mostly
  from how little the step count changes from bar to bar. No rule tried so far fixes it.
- Every chart gets about the average share of jumps and freezes for its difficulty; human charts vary twice as much.
- Charts start about 0.7 s before human ones; Hard has too few 16th notes; from Hard up jumps are a little rare and
  too many of them sit inside fast runs (Results 4).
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
.venv/bin/python src/bench.py v3 level             # scoreboard; also caches the timing model's output for the next line
.venv/bin/python src/rhythm.py                     # rhythm chooser -> runs/rhythm.pkl (10 min, no GPU)
.venv/bin/python src/arrows.py train --name a4     # arrow model, ~40 min
.venv/bin/python src/arrows.py eval --name a4
.venv/bin/python src/calibrate.py v3 a4            # level table and settings -> runs/meta.json (no model runs)
.venv/bin/python src/endtoend.py                   # whole pipeline on held-out arcade DDR songs, with the chart critic
.venv/bin/python src/flow.py judge runs/endtoend_test.json   # how well a judge tells our charts from human ones
.venv/bin/python src/hear.py stems mps val && .venv/bin/python src/stems_study.py   # instrument study (Results 6b)
.venv/bin/python src/flow.py 120 cpu                # chart critic: foot flow and repetition, human vs ours (Results 8)
.venv/bin/python src/chart.py && .venv/bin/python src/generate.py   # self-checks: grid fit, .sm writer, step selection
# (src/flow.py and src/rhythm.py run their own self-checks every time they start)
```

One GPU job at a time on this machine. `data/`, `runs/`, `songs/`, `Music/` and `.venv/` are not in git.

Backup of what git leaves out: every trained model (`runs/`) and the small or costly parts of `data/` (index, splits,
quality weights, pack list, picks, beat-tracker output, parsed charts) are in the private Hugging Face dataset
`skyenyg/stepchart-backup`; `sh src/backup.sh` refreshes it (only changes upload), and
`.venv/bin/hf download skyenyg/stepchart-backup --repo-type dataset --local-dir .` restores them into a clone. The packs
themselves (`data/raw`) are fetched again with `src/fetch.py`; the spectrograms are rebuilt from them.

## Credits

- Charts and audio: the step authors and artists of the packs listed in `src/packs.py`, via StepMania Online. Used
  for training only; nothing from them is redistributed here.
- Beat tracker: Foscarin, Schlüter, Widmer, "Beat This! Accurate beat tracking without DBN postprocessing" (2024).
- Baseline: Donahue, Lipton, McAuley, "Dance Dance Convolution" (2017), weights from `chrisdonahue/ddc_onset`.
- Chart parsing: the `simfile` library. Scoring: `mir_eval`.
- Instrument separation: Demucs (`htdemucs`, Défossez et al.). Speech features: OpenAI Whisper (base).
- Modern level numbers for arcade DDR: the 3icecream song table.
- Demo songs: Kevin MacLeod (incompetech.com), Creative Commons Attribution 4.0.
