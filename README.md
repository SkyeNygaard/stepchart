# ddr-chart-gen — from a song to a playable DDR chart

Give it an audio file; it writes a StepMania song folder of 4-panel dance charts — one for every level from 1 up to
the hardest level the song can honestly carry (at most 19; a sparse song stops earlier) — plus a `play.html` you can
play in a browser with the arrow keys or W A S D.

**Try it without installing anything: https://stepchart.pages.dev** (it runs in your browser; your audio stays on your
device). The code is under the MIT licence (`LICENSE`); the trained models are at
https://huggingface.co/skyenyg/stepchart.

**The app (drag and drop, play, check sync):**

```bash
.venv/bin/python src/app.py
```

Then open http://localhost:8811. Drop a song on the page; a minute or two later it opens as a game (about half a minute with `--device mps`). Arrow keys or
W A S D to play, Space to start/pause, R to restart; pick a level with the numbered buttons. Under "check sync" a tick
can be played on every beat line (is the tempo grid on the music?) or on every step. After a song you can rate the
chart (one to five stars - 1 not for me, 3 ok, 5 fun - a few tags, a note); ratings are appended to `songs/ratings.jsonl`. (The website's player
has the same box; its ratings go to Cloudflare and come back with `sh src/ratings_pull.sh` - see WEBSITE.md.) Add `--device mps`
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
The trained models are on Hugging Face (https://huggingface.co/skyenyg/stepchart, MIT licence); from the repository's
folder, `pip install huggingface_hub` and then
`hf download skyenyg/stepchart --include "runs/*" --include "web/*" --local-dir .` puts them in `runs/` and
`web/models/` (about 290 MB).

**Status, 2026-11-20.** The generator now uses the small Beat This! beat tracker (**small0**), the rhythm writer
network **f10d** (`src/writer.py`: hears the song and writes each level's steps itself, told the level's typical steps
a second; a chart more than 5% off that is written once more, `fill_refit`; it replaced f9t on 11-20 at Skye's word,
and f9t's settings are in `runs/meta_f9t_before_f10d.json`), arrow model **a6s** and freeze-length model **h1**
(`runs/meta.json`). The website runs the same: a 2-minute song in about 8.5 s, a 5-minute song in about 18 s, all 19 levels.
"How it works" and the Results below describe the 11-12 to 11-16 versions (v3e, b5, a4) and are kept as the record;
`NOTEBOOK.md` has everything since, and `HAND_WRITTEN_RULES.md` the rules still in force.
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
   (1-19) "in the style of" one game release. (For a new song it is told "mid-song" throughout: it had learned to
   leave DDR's empty intro, and charts began 10-30 s late on songs whose music starts at once. Results 13.) About 6 million parameters: a small convolutional front end for exact
   timing joined to a transformer for long-range rhythm. It scores every moment on its own. The one in use (v3e) was
   trained on with the drums turned down in half the examples, because the first one had become a drum follower:
   without drums it finds the human's steps at 0.761 where the first managed 0.732 (0.790 for both with drums;
   Results 15 and 16).
3. **Rhythm, half a bar at a time, in a style** (`src/bars.py` and `src/halfbar.py`, used by `src/generate.py:
   bar_rhythms`). For every half bar the model (b5) takes one decision: which rhythm, out of a stock of 719 half-bar
   rhythms human charts use. A bar has 48 positions: the sixteen sixteenth notes plus the triplet and swung
   positions between them. (b2 and b3 chose one of 6,048 whole-bar rhythms per bar - `"bars": "b3"` in
   `runs/meta.json` brings that back, three times faster; b1, the first version, had sixteenths only. Results 16.)
   It sees what the timing model thinks of each of the bar's positions (and the next bar's), the rhythms already
   chosen, the rhythm chosen in the earlier bar that looks most alike, the level, and a **style code**. It is trained
   to predict the human's choice and then *draws* from its prediction, so a chart is one charter's string of choices
   rather than the average of all charters.
   - **Style codes.** Every human chart is described by how it is put together (how often a bar repeats, how much
     the step count jumps from bar to bar, how many different rhythms, how many empty bars, how busy, how much on
     sixteenths and off-beats, each against its own difficulty's average), and the charts are grouped into eight
     styles. The model is told each training chart's style. A song draws one style, the same every time for the
     same title, and keeps it for all its levels (`--style-code 1..8` picks it by hand): 1 changeable, 2 steady and
     sparse, 3 lots of rests, 4 steady and busy, 5 sixteenth-heavy, 6 many rhythms and off-beats, 7 middle of the
     road, 8 rare outliers.
   - The easiest level is written first; each harder level is shown, bar by bar, the level written just before it.
     The model (b3 first, b5 the same way) learned from human chart sets how a harder chart builds on an easier one: 91% of an easier
     level's steps reappear in the next one (human chart sets: 92%). Rewarding kept steps by hand, as b1 and b2 did,
     made hard charts either run on in sixteenths or come out square (Results 15).
   - Density: the model is asked for the level and for a few easier and harder ones, and the version whose step
     count is closest to what is typical of the level is kept.
   - **A step is only allowed where something audibly starts or the timing model gives it at least a 5% chance**
     (`bars_sure`; set low on purpose, to allow more difficulty), no level steps before or after the first and last
     moment the timing model is confident at the hardest level, and a chart is labelled with the level its density
     really reaches, counted over the seconds of the song that have music to step on. The play page shows each
     level's share of steps that sit on a sound and marks the levels under 75% as a stretch.
   - **A stamina budget** (Results 16): the model may not write a longer run of fast steps (under 0.17 s apart), or
     more steps in any 8 s, than 95% of official human charts of the level have.
   - **The song's own intensity shapes the chart** (Results 15; strength doubled in Results 17). The timing model follows the drums, and a drum
     loop is the same in a bare intro and a full chorus. So an intensity curve - how loud the mix, the vocal, the
     bass and the other instruments are, two seconds at a time, against the song's own average - is added to the
     timing model's opinion at every level (`dynamics`): intense sections get denser, mellow ones sparser. And where
     the drums drop out while the vocal carries on (`generate.vocal_led`), the vocal's syllables stand in for the
     drum hits, moved to the nearest 16th line, and a held note becomes a freeze. Both need the song separated into
     instruments (the local app does that; without it only the mix's loudness is used). The step-by-step chooser
     gets the vocal-following but not the intensity curve: it made that model's charts less like human ones.
   - **Both rhythm models are kept.** `--rhythm steps` (or the choice on the local page) uses the step-by-step
     chooser (`src/rhythm.py`) instead: it steps wherever a sound actually is, at any note value, so it finds more
     to step on in loosely timed music; the bar model writes cleaner, more varied rhythms on its grid. The
     step-by-step version of a song gets "(step by step)" in its title.
4. **Arrow model** (`src/arrows.py`). Given the step positions, writes the arrows one step at a time (which panels,
   taps or holds and how long). It sees everything it wrote so far, the rhythm coming next, what each step sounds
   like, the intended share of jumps and holds, and — new in a4 — **the arrows it wrote the last time the music
   sounded like this** (the matching step in the most alike-sounding earlier bar with the same rhythm, at least two
   bars back). About 5 million parameters. Hard rules while writing: never step on a panel that is still being held,
   never require more than two feet, no more steps inside a hold than official charts have. How long a freeze
   lasts comes from a small network of its own (`src/holdlen.py`, 0.13 million weights, trained on human freezes
   only): it knows how far away the coming steps are and how long the chart's previous freezes were, because a
   human author reuses a length. The arrow model's own length guess, and two patches on it, were each recognised by
   a critic network nearly nine times in ten (Results 16-18). Each chart is asked for its own share of jumps and
   freezes, drawn from the range human charts of its difficulty span, with part of the draw shared by all levels of
   the song - so songs differ in character as human ones do (`generate.style_shares`, Results 18). One small dial
   set on validation charts: a nudge towards jumps. (A second, a penalty on hitting the same panel twice in quick
   succession, was a patch for over-long freezes and is off since Results 18.) And one
   decision taken per bar instead of per step (`arrows.echo_plan`): a bar that repeats a recent bar's rhythm is, with
   a 5% chance, written as that bar's left-right mirror image. Human charts do this; a model choosing step by step
   does it half as often. (Until Results 14 a bar where the music returns also got the earlier bar's arrows back
   exactly, 7% of the time; that is off now, `echo_copy` 0.)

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

**Switched off by default on 2026-11-14.** Skye listened: jumping from the first minute to the ending does not sound
good, and the kept ending is often a spoken or fading outro with nothing to step on (on the cut versions 16% of songs
had their last step more than 10 s before the audio ended). A song is now charted exactly as given; `--crop 107`
still makes the cut. **To do:** a way to shorten a song to about two minutes that keeps it sounding like one piece -
for example one unbroken stretch, or a cut only between two repeats of the same section.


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


### 12. Rhythm one bar at a time, with style codes (2026-11-14)

Results 11 ended with: human charters switch often between a few clearly different bar rhythms, and no rule added
to step-by-step choices reproduces that. So the unit of decision was moved up from the step to the bar, and - an
idea of Skye's - every chart got a number saying which of several ways of charting it follows (How it works, step 3).

**The model alone** (`python src/bars.py eval`; 739 validation charts, rhythm only, each chart on its own bar lines):

| | agreement with the human chart | rhythm judge | step-count change bar to bar | next bar's count alike | spread between charts |
|---|---|---|---|---|---|
| human charts | - | - | 1.04 | 0.19 | 0.58 |
| the timing model's consensus (every sixteenth above a bar) | 0.776 | 0.861 | 0.81 | 0.34 | 0.54 |
| bar model, style drawn per song | 0.712 | 0.714 | 1.10 | 0.17 | 0.68 |
| bar model, told the human chart's own style | 0.720 | 0.693 | 1.07 | 0.17 | 0.68 |

The style number steers: the same 80 charts written in each style differ in how often a bar repeats the one before
(26% in style 1 to 52% in style 2), in step-count change between bars (0.74 to 1.24) and in the number of different
rhythms (22 to 37 per 100 bars). Training over-fits quickly (best after 2,000 of 8,000 rounds: 53% of bars exactly
the human's rhythm, 8.8 equally likely choices per bar); the best round is the one kept.

**In the whole pipeline**, three things had to be got right, each found by a validation run:

| on validation songs | judge | rhythm judge | what was wrong |
|---|---|---|---|
| current generator (Results 11) | 0.884 | 0.858 | |
| bar model, every harder level must contain all of the easier level's steps | 0.888 | 0.828 | Hard and Challenge collapse onto a few rhythms (20-26 different per 100 bars; human 39-41) |
| ... density by a flat bonus per step / by asking for other levels / none | 0.888 / 0.900 / 0.887 | 0.83 | the dial was not the cause |
| levels written independently | 0.860 | 0.713 | only 86% of an easier chart's steps reappear in the next harder one (human 92%) |
| **reward 0.5 per kept step (adopted)** | **0.852** | **0.749** | 91% reappear |

**Test songs, final settings** (62 songs, 233 charts; old = the generator of Results 11):

| | human | old | new |
|---|---|---|---|
| judge, all measures / rhythm measures only | | 0.905 / 0.869 | **0.844 / 0.738** |
| change in steps from one bar to the next | 1.18 | 0.83 | 1.08 |
| next bar's step count alike (-1..1) | 0.25 | 0.51 | 0.28 |
| bars with exactly as many steps as the bar before | 39% | 53% | 43% |
| different bar rhythms per 100 bars | 24.7 | 26.9 | 25.2 |
| bars that reuse an earlier bar's rhythm, per chart | 25.5 | 23.7 | 25.0 |
| longest unbroken run of 8ths or faster, steps | 24 | 44 | 37 |
| jumps squeezed between fast neighbours | 5.2% | 9.3% | 6.8% |
| crossed-leg steps per 100 | 2.2 | 3.0 | 3.2 |
| easier chart's steps that reappear in the next harder chart | 92.2% | 99.8% | 90.8% |
| first step at | 8.0 s | 7.4 s | 7.7 s |
| agreement with the human chart (two human charts: 0.70) | | 0.769 | 0.711 |

By difficulty the agreement is 0.677 / 0.722 / 0.714 / 0.720 / 0.746 (Beginner to Challenge). It is lower than
before on purpose: the old generator wrote the chart every charter would half agree with; this one writes one
charter's chart, and lands where two human charters land with each other. The judge still tells our charts from
human ones 84% of the time, so this is progress, not arrival.

**New songs: how strict "only where something sounds" should be.** For a new song the bar model may only put a step
where something audibly starts, or where the timing model is at least this sure (meta `bars_sure`). The first
library build used 50% and songs topped out about three levels lower than before the bar model. Three songs, each
written at four settings (hardest chart's share of steps that sit on a sound; human charts: 91-99% up to level 12,
about 80% at the top):

| sure from | Voxel Revolution (busy) | No Role Modelz (sparse) | HUMBLE. (sparse) |
|---|---|---|---|
| 50% | levels 1-14, 97% | 1-4, 96% | 1-6, 99% |
| 30% | 1-15, 93% | 1-5, 86% | 1-7, 94% |
| **20% (adopted)** | 1-16, 89% | 1-5, 85% | 1-7, 95% |
| 10% | 1-17, 84% | 1-7, 74% | 1-8, 88% |

Three songs, one run each, chosen after looking: a setting picked by eye, not a measurement. The test-song table
above is not affected (those charts are written with this rule switched off).

The whole library rebuilt at 20% (45 song folders, 421 charts): the hardest level per song runs from 5 to 17,
typically 11 (50%: 4 to 16; before the bar model: 7 to 19). Steps on a sound, averaged over charts: 96% at levels
1-6, 95% at 7-12, 93% at 13 and up. Nine charts fall under 80%: the top one or two levels of three busy songs
(70-77%), three charts of the sparsest song's "follow" versions (76-80%), and the two easiest charts of one Latin
track (53% and 69%: steps on the beat where the music is off the beat).


### 13. Triplets and swing, whole songs, both rhythm models (2026-11-14)

Asked for by Skye after playing: triplets and swing in the bar model; lean towards allowing more difficulty; keep
both rhythm models; stop cutting songs; and "many songs don't start until quite far in and end early".

**Do triplets matter?** Human bars by the finest grid they need (902,000 bars, train + validation), and where clear
sound starts fall within the beat in the 37 library songs:

| | Beginner | Easy | Medium | Hard | Challenge |
|---|---|---|---|---|---|
| sixteenths only | 100% | 99.8% | 98.3% | 96.0% | 91.0% |
| needs triplet / swung positions (48 per bar) | 0% | 0.2% | 1.6% | 3.5% | 6.8% |
| finer still (32nds, 64ths) | 0% | 0% | 0.1% | 0.5% | 2.2% |

Library songs: 33% of clear sound starts on the beat, 24% on the off-beat 8th, 14% on the other sixteenths, 6% on
triplet positions, 24% elsewhere. One song is plainly swung (Hyperfun: 26% on triplet positions, 0% on straight
8ths) and got no off-beat steps at all from b1.

**Model b2** (`src/bars.py`, `--grid 48`): a bar is 48 positions; what the timing model and the loudness curve say
about a position is read within 20 ms of it but never further than halfway to the next position (`bars.near`), so
a sound on a sixteenth does not light up the triplet position 25-50 ms away. Stock: the 6,048 bar rhythms seen 3+
times; it holds 96.1% of validation bars but only 47% of the bars that use triplets (they are varied). Styles are
b1's, so the codes keep their meaning. Best after 2,000 training rounds again (10.4 equally likely choices per bar).

788 validation charts, rhythm only, everything compared on the 48 grid (`python src/bars.py eval --name b2 --temp T`;
"draw setting" below 1 keeps the model closer to the rhythms it finds most likely):

| | overlap with human | judge | different rhythms / 100 bars | step-count change bar to bar | steps between the sixteenths | of those, where a human has one | straight charts that get a stray one |
|---|---|---|---|---|---|---|---|
| human charts | - | - | 24.2 | 1.12 | 1.33% | | |
| b1, draw 1.0 (as used until now) | 0.706 | 0.767 | 29.2 | 1.14 | 0% | | |
| **b2, draw 1.0 (adopted - see the whole-pipeline test below)** | 0.705 | 0.753 | 31.8 | 1.19 | 0.88% | 36% | 12% |
| b2, draw 0.9 (best here, worse in the whole generator) | 0.714 | **0.711** | 24.3 | 1.04 | 0.76% | 40% | 6% |
| b2, draw 0.8 | 0.725 | 0.800 | 18.0 | 0.91 | 0.76% | 44% | 4% |
| b2, draw 0.6 | 0.734 | 0.927 | 10.9 | 0.71 | 0.73% | 39% | 1% |

On the 41 charts where the human uses triplets in 5%+ of steps, overlap is the same as b1's (0.650 against 0.654;
41 charts): b2 writes triplets, about two for every three a human writes, and a third of them land where the human
put one.

**Whole pipeline, test songs** (62 songs, 233 charts). The draw setting that was best on the model alone is the
worse one here: the generator's own machinery (the density dial, the reward for keeping the easier level's steps)
already pulls towards the common rhythms, and 0.9 on top of that made charts samey. Plain 1.0 - draw from what the
model learned - is adopted, chosen before this run as the untuned default and confirmed by it.

| | human | step by step | b1 | b2, draw 0.9 | **b2, draw 1.0** |
|---|---|---|---|---|---|
| judge, all measures / rhythm measures only | | 0.905 / 0.869 | 0.844 / 0.738 | 0.830 / 0.751 | **0.775 / 0.698** |
| overlap with the human chart | | 0.769 | 0.711 | 0.714 | 0.705 |
| steps on triplet or swung positions | 1.08% | 0% | 0% | 0.51% | 0.6% |
| bars filled by the chart's 4 favourite rhythms | 70.5% | | 77.3% | 82.9% | 76.9% |
| different bar rhythms per 100 bars | 24.7 | 26.9 | 25.2 | 22.0 | 26.2 |
| change in steps from one bar to the next | 1.18 | 0.83 | 1.08 | 1.02 | 1.13 |
| bars with exactly as many steps as the bar before | 38.6% | 52.7% | 42.5% | 44.2% | 40.5% |
| longest unbroken run of 8ths or faster, steps | 24 | 44 | 37 | 39 | 33 |
| crossed-leg steps per 100 | 2.2 | 3.0 | 3.2 | 3.5 | 3.0 |

**Late starts.** In the cut library the hardest chart began a typical 8.1 s after the music, more than 10 s late
on 35% of songs. The timing model is told how far each moment is from the song's start and end and had learned
DDR's empty intro. Test on four uncut songs, hardest level, first moment it is 50% sure of a step:

| | as trained | told "mid-song" throughout | |
|---|---|---|---|
| These Walls | 11.5 s | 0.0 s | habit |
| A Tale of 2 Citiez | 20.3 s | 10.3 s | habit |
| Alright | 17.5 s | 15.3 s | the beat enters about there |
| i | 25.0 s | 25.0 s | crowd noise until then |

So new songs are written with "mid-song" throughout, plus a 2 s gap before the first arrow (`generate.READY`);
`ddr_intro` in the settings restores the old behaviour, and the comparison with human DDR charts uses it. In the
rebuilt library the first step comes a typical 1.8 s after the music starts; still more than 10 s on 14% of songs
with the bar model (5% step by step), where the beat itself enters late. Letting bar-model charts begin once the
timing model is 20% sure (instead of 50%) only added one to four lonely steps per 10 s to such intros: not adopted.

**Level labels on whole songs.** A chart's level comes from its steps per second. Counted from its first to its
last step, a spoken outro with a few stray steps made a chart look sparser, and a chart that stopped early look
denser: two charts with nearly the same steps were labelled 6 and 11. Now counted over the seconds of the song
within 2 s of a moment the timing model is sure of a step at the hardest level - the same for every level.

**More difficulty** (`bars_sure`: how sure the timing model must be for a step where no sound starts). Four uncut
songs with b2; levels reached, and the hardest chart's share of steps on a sound (before the label change):

| sure from | No Role Modelz | These Walls | HUMBLE. | Voxel Revolution |
|---|---|---|---|---|
| 20% | 1-7, 65% | 1-5, 86% | 1-12, 95% | 1-14, 89% |
| 10% | 1-8, 60% | 1-7, 72% | 1-13, 88% | 1-15, 86% |
| **5% (adopted)** | 1-11, 48% | 1-11, 66% | 1-13, 90% | 1-16, 83% |
| 2% | 1-12, 44% | 1-10, 57% | 1-14, 83% | 1-18, 74% |

Chosen by eye, on Skye's instruction to lean towards more difficulty. Each chart's share is saved (`on_sound` in
info.json) and shown on the play page; levels under 75% get a dashed button as "a stretch for this song".

**Both models, whole library** (37 songs, uncut, each written twice; `--rhythm steps` or the choice on the page):

| | bar model (b2) | step by step |
|---|---|---|
| hardest level per song: lowest / typical / highest | 8 / 13 / 19 | 9 / 14 / 19 |
| charts per song | 11.0 | 13.0 |
| hardest chart's steps on a sound: typical / lowest | 81% / 48% | 93% / 86% |
| songs with a "stretch" level | 32% | 0% |
| songs whose hardest chart has 5%+ steps off the sixteenths | 8% (triplet positions) | 68% (any fine note value) |

They differ as Skye suspected. The step-by-step chooser steps wherever a sound is, at whatever note value is
nearest, so it finds more in loosely timed music (These Walls: 1,036 steps at 92% on a sound, against 663 at 65%)
and hides a tempo grid that does not fit (Megaman 3 Remix: levels 1-18 with 41% of steps on odd positions; the bar
model, which only steps on its grid, stops at level 8). The bar model writes cleaner, more varied rhythms and real
swing (Hyperfun: half of the hardest chart on swung positions) - but only in the harder charts: its level 8 there
stays on the beat, because triplets are rare in the mid-level charts it learned from.


### 14. Where it still differs from human charts, and a round of creative fixes (2026-11-14, evening)

Skye: "keep iterating ... where is it still lacking vs humans ... cheap tests are better than expensive", then: try
choosing rhythm and arrows together, different instruments, search, stronger styles, more structure.

**Method.** Rank every critic measure by how well it alone tells ours from human; then compare like for like on kept
charts (our chart and the human chart of the same song and difficulty). Each idea got the cheapest test that could
kill it before anything was built.

**Tempo: steady songs read as wandering** (`chart.steady_from_audio`). The tempo stage called a song "wandering"
when under 60% of tracked beats fit one grid - but the tracker slipping to the off-beat or to half speed for a
stretch looks the same. Now, for such a song, a steady grid is searched in the audio itself (typical tempo of 24 s
sections, then tempo and phase tuned to the onsets) and taken if the song's clear sound starts sit on its 16th
lines at least as often as on the pinned grid. Checked against human charts, all 5,096 songs with tracked beats:

| the 317 songs the old rule calls wandering | made steady | human steps on our 16th lines | worse by 5+ points |
|---|---|---|---|
| human chart has one steady tempo (103) | 63 | 61% -> 95% | none |
| human chart has tempo changes or stops (214) | 56 | 62% -> 84% | 2% |

Three library songs change (Megaman 3 Remix 197.8 wandering -> 200.0 steady, and the bar model then writes 17
charts for it instead of 7; Fast Fight; Deja Vu); the acoustic ones correctly stay. The same search does not help
songs already called steady (955 checked: 10.6% have a grid the human's steps miss, the search fixes 8% of those -
they are half/double-tempo cases and triplet charts).

**What the comparisons found** (30 validation songs, like for like, unless noted):

| question | human | ours | so |
|---|---|---|---|
| four-bar phrases, easy-medium: ABAB / next group identical (library charts) | 12.2% / 15.9% | 12.6% / 16.9% | a phrase planner is not needed |
| same, Hard-Challenge: AAAA / ABAB | 5.3% / 4.2% | 16.9% / 0.5% | hard charts over-repeat |
| longest run of 16ths, Hard-Challenge (bar model alone: 6.0 vs 5.4) | 8.5 | 38.6 | the generator around the model causes it |
| a repeated rhythm brings its jumps and freezes back on the same steps | 61% / 53% | 47% / 45% | gap at every level |
| on-beat step on a sung note with no drum hit: freeze / jump | 16.3% / 7.6% | 3.1% / 13.2% | arrows ignore the instrument |
| on-beat step on a drum hit: freeze / jump | 4.4% / 13.9% | 4.9% / 13.2% | fine |
| a chart's most vs least vocal 8-bar section | 18 points apart | 15 | section-wise instrument following is not a gap |
| four single steps in a row as a figure, overlap of the two distributions | - | 0.87-0.88 | the arrow vocabulary is not a gap |
| songs with 8 s+ of sound but no steps over 10% of their length (library) | 9% | 22% bar model, 0% step by step | open |

**What was built** (all in `runs/meta.json`, each one line):

- `bars_keep_fair`: the reward for keeping the easier level's steps counted a bar full of sixteenths as keeping
  everything, which pushed harder charts into solid runs. It now credits only what is kept beyond chance for a bar
  with that many steps.
- `bars_own`: a difficulty only gets bar rhythms that human charts of that difficulty or an easier one use (65 /
  324 / 1,073 / 3,744 / all 6,048).
- `bars_guide` 1.5: the style code counts 1.5 times (two passes of the bar model, with and without the code). Model
  alone, spread between the seven styles' averages of "bar repeats the one before": 0.117 at 1.5, 0.155 at 2,
  0.214 at 3; human charts grouped by style: 0.149. `--style-strength` on the command line.
- `echo_shape`: a bar that repeats a recent bar's rhythm takes over that bar's shape - a jump where it has a jump,
  a freeze where it has a freeze, panels free - with chance 0.12 (up to Medium) or 0.5 (Hard, Challenge).
- `inst_bias`: the song is separated into drums, bass, other and vocals (Demucs, as `--follow` already did); a
  freeze is made likelier and a jump less likely where no drum hits, a freeze likelier still on a sung note, and a
  jump a little likelier on a drum hit.
- `down_jump`: jumps on the first beat of a bar, Hard and Challenge. `echo_copy` 0: no more exact copies of a
  returning bar's arrows (we made them twice as often as human charts).

**Does it help?** By the judge of the whole chart, no clear answer; by the measures each change was aimed at, yes.

| same code, identical measures | judge, 100 validation songs | judge, 62 test songs |
|---|---|---|
| before | 0.836 | 0.788 |
| rhythm changes only | 0.821 | |
| + arrow changes | 0.811 | |
| + no exact copies (adopted) | 0.808 | 0.811 |

(wobble 0.01-0.015). Test songs, before -> after (human): longest run of 16ths, Hard-Challenge 25.7 -> 12.1 (13.9),
up to Medium 3.8 -> 1.7 (1.4); jumps squeezed into fast runs 19.8% -> 15.5% (15.2%); jumps and freezes back on the
same steps, Hard-Challenge 44% -> 61% (71%); bars opening with a jump 10.8% -> 15.2% (15.0%); freezes 3.8% -> 4.6%
of steps (4.9%); crossed-leg steps up to Medium 1.36 -> 0.91 (0.98); exact copies on a returning bar 8.2% -> 3.7%
(6.6%). Costs on the same songs: hard charts 5% short of steps (1.02 -> 0.95 per human step), their overlap with
the human chart 0.728 -> 0.719, bars from the four favourite rhythms 57.6% -> 59.5% (46.5%), triplet steps 1.13%
-> 0.98% (2.72%). Adopted as the default as a judgement call, against the letter of the rule set beforehand
("only if no worse on the test songs"): Skye asked to try these, and each is one line to switch off.

The library rebuilt with these defaults (37 songs, uncut): bar model, hardest level per song 7 / 12 / 18 (lowest /
typical / highest; 8 / 13 / 19 before - the price of sparser hard charts), 10.1 charts per song, the hardest
chart's steps on a sound typically 86% (81%), 22% of songs with a "stretch" level (32%), 16% of songs with long
stretches of sound but no steps (22%).

**Rejected in this round.** Writing two or three arrow drafts and keeping the least awkward (judge worse both
times, and three drafts pushed crossed legs below the human rate); the fair reward at strength 1.0 (runs fixed, but
more samey: judge 0.784 -> 0.808 on 30 songs); switching off the draft-picking dial (charts 12% short of steps);
letting bar-model charts start at 20% confidence (Results 13); a phrase planner and per-section instrument
following (no gap to close).

**A measuring mistake worth keeping.** The first bundle was tuned on 30 validation songs, where the judge fell from
0.784 to 0.702 - and then came out worse on the test songs. Thirty songs (about 120 charts, wobble 0.03) were too
few, and the first before/after comparison was not like for like: the newer results carried a measure the older
ones lacked, and a judge given one more measure can only score higher.


### 15. First play feedback: intensity, a deaf timing model, and a learned link between levels (2026-11-15)

Skye, after playing: "Around 2:10 in King Kunta Kendrick pops off and the notes get really quiet, it doesn't seem to
know he's going hard. At the end of that it should be a hold. ... I want to feel like there are intense parts and less
intense parts and it matches the song."

**What was wrong, measured.** From 2:05 to 2:25 the drums drop to half their loudness while the vocal is at its
loudest and fastest in the song (25-29 new vocal sounds per 5 s against about 20). The timing model's sure moments
(50%+) fell from 15 per 5 s to 3-6, and the top chart from about 20 steps per 5 s to 4-12; level 3 had none.
Two tests said why:

| the timing model hears (same beats), sure moments per 5 s at level 12 | ordinary passage | 2:05-2:25 |
|---|---|---|
| the whole song | 10-15 | 3-6 |
| the drums alone | 8-12 | 0-1 |
| the vocal alone | 0-1 | 1-5 |
| everything but the drums | 0-2 | 3-5 |

It learned from dance-game charts, which follow the drums, and became a drum follower: it is all but deaf to a bare
vocal. (Results 6 found its steps sit on the same instruments as human steps *on dance-game songs*; that is true and
is the same fact.) Rendering each vocal syllable as a percussive tick in the audio did not fool it either (0.8 ->
1.4 sure moments a second with ticks four times the song's loudness; the rest of the song has 2.4).

And over the whole song the top chart stayed between 3.0 and 4.9 steps a second, 10 s at a time, whatever the
song did: the bare intro got as many steps as the full sections, and density went *down* as the vocal got busier
(link -0.62 with vocal sound starts). A drum loop is the same in an intro and a chorus.

**What human charts do** (770 validation charts, sections of 4 bars): density follows how loud the mix is with a link
of +0.26 to +0.36, the timing model's own expectation follows it at +0.46 to +0.53, and with both known loudness
still carries weight (+0.13 to +0.17 against +0.18 to +0.40 for the model). Human charts differ 20-40% more from
section to section than the model expects (std / mean 0.19-0.25 against 0.16-0.20). Jumps do not follow loudness
(links within 0.05 of zero, except Easy +0.14); freezes are about twice as common in mellow sections as in intense
ones (Medium 17% against 7%, Hard 10% against 4%) - and ours already do that from level 6 up (16% against 7%, 13%
against 3%), so nothing was built for it. Human charts end a busy phrase with a freeze 27-37% of the time (4-5% of
all steps are freezes); ours do so 42-54% of the time when the rhythm leaves a rest - the missing hold was a symptom
of the missing steps.

**What was built.**

- **Following the vocal where it carries the song** (`generate.vocal_led`; needs the song separated into
  instruments, so the local app only). A stretch counts as carried when the drums are 13 dB or more under their usual
  level for 4 s or longer while the vocal is at its usual level - and is a voice at all: on instrumental tracks the
  separated "vocals" part is faint leakage of the lead instrument (loudness 0.65-1.05 on the separation's scale,
  against 2.0-2.6 for a singer or rapper), and before a gate at 1.8 the rule fired on ten instrumental library
  tracks, whose drumless breakdowns the timing model knows from dance-game music. There the vocal stands in for the drums the way a
  charter would write it: each syllable is moved to the nearest 16th line (within 40 ms of where this vocal sits
  relative to the lines - in King Kunta a steady 30 ms behind them; left where they sound, the bar rhythms and the
  easy levels could not use them: only 23% were nearest to a 16th line), lines with a strong syllable and lines on
  the beat come first, and each level gets one and a half times as many per second as the timing model expects in
  an ordinary passage of the song, up to half as many again if the vocal is busier than usual. (The "one and a half"
  was an accident that happened to work: the rate is read off as the sum of the model's curve, and the curve puts a
  quarter on each neighbour of a step, so the sum counts every step 1.5 times. The sums - 1.0 / 3.1 / 4.4 a second
  at levels 3 / 8 / 12 - looked calibrated against the 1.0 / 2.5 / 3.8 typical of those levels; the model's real
  expectation is 0.7 / 2.1 / 3.0. With this rate the passage comes out about as dense as the rest of the song.) Easy levels
  keep the pulse on the beat where no syllable falls. A vocal note that rings on for 0.6 s or more with no new
  syllable asks for a freeze of that length (`arrows.arrow_steps`, "freeze"). Steps on carried lines no longer get
  the pull towards freezes written for sung notes over a quiet beat (it gave nine freezes in five seconds).
- **Dynamics** (`generate.intensity`, setting `dynamics`): an intensity curve for the song - how loud the mix is and,
  if separated, how loud the vocal, the bass and the other instruments each are, two seconds at a time, in standard
  deviations from the song's own average - is added to the timing model's log-odds at every level. Inside a carried
  stretch the vocal alone decides (its loudness and how fast its syllables come). Intense sections get denser and
  mellow ones sparser; the total is unchanged. Two guards, both added after the first rebuilt library showed the
  damage: the curve never goes below -1 (sparser, not empty), and where a chart starts, ends and has music to step
  on is settled from the timing model's own confidence *before* dynamics is applied. Applied before, it lowered
  that confidence in quiet intros and outros and charts began later and ended earlier - on one song the last 94 s
  lost every step, and songs with long stretches of sound but no steps went from 16% of the library to 30%.
  The step-by-step chooser gets the curve as a nudge on its own score for each step instead (its start and end
  decided without it, for the same reason), and no extra push inside a vocal-carried stretch: it follows a vocal
  by itself at the upper levels, and with both pushes a level-14 chart reached 9 steps a second there.
- **A bar model that learned how levels build on each other** (b3: `python src/bars.py train --name b3 --grid 48
  --styles-from b1 --link`). See below.

**King Kunta, before -> after** (bar model, as adopted): steps per 5 s through the passage, level 3: 2, 0, 0, 0 ->
8, 6, 8, 6 (ordinary: 6-7); top level: 4, 12, 5, 4 -> 15, 24, 28, 16 (ordinary 20-27), and 2:10-2:20 is now the
busiest ten seconds of the song (5.2 steps a second). Ten of its twelve levels end the passage with a freeze on the
last held note (2:25.3, 0.7 s). Link between density and intensity, 10 s at a time: about zero -> +0.46 / +0.50 /
+0.59 / +0.59 at levels 1 / 6 / 10 / 13. At the top level the intro has 3.2 steps a second, the breakdown at 2:40
has 2.4 and the loud ending 4.8, where before everything sat between 3.0 and 4.9 without pattern.

**The library rebuilt with these defaults** (37 full-length songs, bar model): hardest level per song 10 / 13 / 18
(lowest / typical / highest; 7 / 12 / 18 the day before), 11.1 charts per song (10.1), the hardest chart's steps on
a sound typically 80% (86%), 30% of songs with a "stretch" level (22%) - more and harder charts, at the price of
more steps where nothing audibly starts. Step-by-step model: 9 / 14 / 19, 13.1 charts, 93% on a sound, no song with
long stretches of sound but no steps. Thirteen songs have a stretch the vocal
carries (10 to 68 s each); none of the instrumental tracks does. The top chart's density follows the song's
intensity with a typical link of +0.70. Songs with long stretches of sound but no steps: 22% (16% the day before;
30% before dynamics was moved behind the decision where a chart starts and ends) - quiet passages are still where
the bar model writes nothing.

**The hand-made link between levels was the cause of square, samey hard charts.** Checked first: the bar model
alone, on the human chart's own bar lines, already writes like the human charts - Hard: 9.2% sixteenth notes (human
9.3%), 51% of bars from the four favourite rhythms (52%); Challenge 21.0% (21.3%), 46% (48%). Inside the generator
the same model gave hard charts 59% favourites, and Results 14's fix for long runs had cut a typical hard chart to
4% sixteenth notes where a human one has 13.5%.

*Part of that "long runs" problem was a measuring mistake.* On 4 of the 54 test songs we chart at half the human's
tempo (92.5 against 185). The steps land at the same moments, but the human's eighth notes count as our sixteenths,
and those charts showed runs of 100-300. Without them the longest run was 14.8 against the human 12.5 before the
fix and 9.8 after: the fix overshot, on a problem two thirds the size it looked.

b3 is b2 plus one more input per bar: what the song's next easier chart does in that bar (its steps, its level).
Trained on human chart sets it learns what a harder chart adds; nothing rewards it for keeping steps. It narrows a
bar down to 9.1 candidate rhythms where b2 needed 10.4. Shown the human's easier chart it keeps 85-92% of that
chart's steps (human sets: 89-95%; not shown it: 77-85%).

**Inside the generator, 62 held-out test songs** (233 charts; same code for every row; the judge's run-to-run wobble
is 0.01-0.015; the first row reproduces Results 14's adopted settings chart for chart):

| | judge | overlap | Hard-Challenge: 16th notes | bars from 4 favourites | steps per human step | easier steps kept |
|---|---|---|---|---|---|---|
| human charts | | | 13.1% (typical chart 12.3%) | 46.5% | | 92.2% |
| b2, fair reward (Results 14) | 0.811 | 0.710 | 9.1% (5.1%) | 59.5% | 0.95 | 89.6% |
| **b3** | 0.802 | 0.705 | 12.7% (10.5%) | 52.6% | 1.01 | 90.6% |
| b3 without the density dial | 0.821 | 0.692 | 11.3% (7.9%) | 53.1% | 0.92 | 89.1% |
| b3 + following the vocal + dynamics 0.5, before the two guards | 0.799 | 0.697 | | | | |
| b3 + following the vocal + dynamics 1.0, before the two guards | 0.801 | 0.698 | 14.9% (13.9%) | 50.2% | 1.00 | |
| **b3 + following the vocal + dynamics 1.0, as adopted** | 0.804 | 0.704 | 14.0% (12.3%) | 52.4% | 1.00 | 90.4% |

Medium charts: quarter notes 74.0% -> 67.6% (human 68.2%), bars from four favourites 70.8% -> 65.5% (58.3%), overlap
0.708 -> 0.693. Rules fixed before the run: keep b3 if hard charts' sixteenth share is closer to human, the judge no
worse than its wobble and overlap down by at most 0.01 (met: -0.005); drop the dial under the same limits (not met:
-0.013, so it stays); keep dynamics unless overlap falls by more than 0.02 or the judge gets clearly worse (met at
both strengths; the adopted version, with the real-voice gate and the two guards, was run again afterwards). What
did get worse with b3, the dial and dynamics together: a typical hard chart's longest run of fast notes is 10 steps
against the human 5 (5 with the old reward).

**The step-by-step model takes following the vocal but not dynamics.** Same 62 songs, step-by-step chooser:

| | judge | overlap |
|---|---|---|
| without today's additions | 0.906 | 0.770 |
| + following the vocal | 0.905 | 0.766 |
| + dynamics 0.5 | 0.917 | 0.766 |
| + dynamics 1.0 | 0.927 | 0.764 |

The stronger the nudge, the easier its charts are to tell from human ones (wobble 0.005-0.010), so for this model it
is off by default (`dynamics_steps` in `runs/meta.json` turns it on; King Kunta at 1.0: link with intensity +0.35
to +0.85 by level). Its charts therefore still follow the drums through a song much as before.

**The density dial picks almost by chance with b3.** Asked for eight neighbouring levels, b3 writes nearly the same
number of steps each time (one Easy chart: 159, 154, 165, 140, 159, 166, 161, 161): it takes its density from the
timing model's curve and from the level below, not from the level number. So the dial chooses among eight draws of
one chart; it still brings step counts closer to typical (1.01 against 0.92 steps per human step at Hard) and overlap
with it. It costs eight times the bar-model work. A direct dial - shifting the timing model's log-odds until the
count fits - would do the same with fewer passes; not built.

**A scare that was not a fault.** On 30 validation songs b3's Medium charts had 65% quarter notes against the human
74%. Alone on human bar lines, building on its own easier charts, with or without the stronger style code, the same
model writes 77% (human 76%). The inputs it is shown are the same in both settings. Two things explained the rest:
the generator writes every song in the style of one recent release, whose human Medium charts really are less
square (63% quarter notes against 75% in all other releases; Hard 44% against 55%), and thirty songs are few - on
the 62 test songs b3 is at the human figure (67.6% against 68.2%) where b2 with its reward was too square (74.0%).

**Open: reading slow songs at twice the tracked tempo** (setting `double_below`, 80 by default). Official dance-game
charters do it - of 54 official songs the tracker puts between 80 and 110 beats a minute, the human chart is at
twice that for 36 - and pop-pack charters do not (15 of 195). With `double_below` at 105, agreement with the human's
tempo goes from 91.8% to 94.1% on official songs and from 81.9% to 74.1% on pop packs. Tried on seven of Skye's
slow songs (87-100 beats a minute) with the settings above:

| | charts, tracked -> doubled | top level | top chart's steps on a sound |
|---|---|---|---|
| Wet Dreamz | 8 -> 12 | 11 -> 16 | 75% -> 61% |
| A Tale of 2 Citiez | 6 -> 11 | 10 -> 12 | 80% -> 75% |
| Deja Vu | 9 -> 12 | 13 -> 14 | 80% -> 79% |
| Change | 13 -> 14 | 15 -> 16 | 86% -> 91% |
| ELEMENT. | 7 -> 10 | 11 -> 12 | 83% -> 86% |
| Numb (cover) | 10 -> 12 | 12 -> 13 | 61% -> 62% |
| No Role Modelz | 11 -> 9 | 11 -> 9 | 49% -> 57% |

More and harder charts on six of seven, not because finer notes get used (the fastest steps are the same 150-170
ms apart in six of seven) but because the bar model writes a "190" song more densely than a "95" one. Left off: it
is a matter of taste how a slow song should read, and it has not been played.


### 16. Checks that hear the song, a timing model that hears more than drums, and freezes of human length (2026-11-15, evening)

Everything here is on the 54 held-out test songs (233 charts) unless it says otherwise, each of our charts against the
human chart of the same song and level. The full log, including what was tried and dropped, is in `NOTEBOOK.md`.

**The old yardstick is a fingerprint detector.** The "judge" (boosted trees telling our charts from human ones) was
handed deliberately damaged human charts. It rated random arrows as *more* human than untouched human charts (0.03
against 0.34 on its "looks generated" scale; ours 0.68), a four-bar loop 0.18, shuffled bars 0.42. It tells whose
chart it is, not whether it is good. Two things were added: a second judge trained on intact human charts against
damaged ones (it catches every kind of damage 96-100% of the time; our charts look as intact as human ones, 0.14-0.25
against 0.18), and three measures that listen to the song (`flow.music_fit`):

| | human | ours | ours without dynamics |
|---|---|---|---|
| steps on an audible sound start | 94.2% | 92.9% | 93.0% |
| steps per 10 s follow the song's intensity (-1..1) | +0.77 | +0.72 | +0.69 |
| spread of steps per 10 s (std / mean) | 0.36 | 0.36 | 0.36 |

So on dance-game music the timing model already follows the song's intensity most of the way - there the drums *are*
the intensity - and the dynamics rule of Results 15 adds a little at no cost (overlap 0.704 with, 0.706 without). Its
large effect (King Kunta: about zero to +0.5) is on music where drums and intensity part ways.

**A timing model that hears more than the drums (v3e, adopted).** Results 15 found v3 all but deaf without drums. v3e
is v3 trained on for 4,000 rounds on 742 training songs separated into instruments, with the drums turned down in
half the examples and the human chart unchanged as the answer (`src/drumdrop.py`).

| overlap with the human chart, model alone, as many steps as the human | v3 | v3e |
|---|---|---|
| the song as it is | 0.790 | 0.790 |
| the separated parts added back together (checks the route) | 0.790 | 0.789 |
| **drums really removed from the audio** | 0.732 | **0.761** |
| ... steps it expects per human step | 0.77 | 0.94 |
| drums turned down inside the spectrogram (the training trick) | 0.750 | 0.781 |

King Kunta with the drums really removed, ordinary passages: 7-9 sure moments per 5 s (v3: 0-2; with drums 10-14).
In the whole pipeline nothing moves on dance-game songs (overlap 0.703 against 0.704, judge 0.804 against 0.793 with
a wobble of 0.012). Two cautions. The bar set beforehand - 0.770 without drums - was written for the spectrogram
trick, where v3e scores 0.781; on real removal it is 0.761, half the way from v3 to "with drums". And a passage where
the *vocal* carries the rhythm (King Kunta, 2:05-2:25) is unchanged: `vocal_led` still does that.

**Freezes were too long, and the arrow model was the cause.** A craft review (`research/craft_what_makes_a_good_chart.md`)
suggested checks; on the same songs and levels three held up and one did not.

| levels 1-5 / 6-9 / 10-13 / 14+ | human | before | `hold_temp` 0.5 (adopted) |
|---|---|---|---|
| freezes with another step inside | 0 / 21 / 21 / 27% | 6 / 34 / 44 / 49% | 3 / 13 / 24 / 31% |
| typical freeze, seconds | 0.83 / 0.84 / 0.47 / 0.38 | 1.20 / 0.89 / 0.63 / 0.45 | 1.00 / 0.71 / 0.44 / 0.39 |
| levels 1-5: a step within 0.15 s of the freeze's end | 4% | 33% | 19% |
| first step after a rest is a jump | 5 / 13 / 16 / 14% | 7 / 16 / 17 / 19% | 7 / 16 / 17 / 23% |

Run alone on the human charts' own step times (160 validation charts), the arrow model starts freezes where humans do
- the next step is typically 2 / 1.5 / 1 beats away at Easy / Medium / Hard, as in the human charts - and then draws
a length that runs past that step 32 / 43 / 49% of the time (human 14 / 18 / 22%). One cause is known: its length
head was trained with a tenth of every label spread evenly over all 40 lengths, so a plain draw gives one freeze in
ten a near-random length. Drawing closer to the likeliest length (`hold_temp` 0.5; `arrows.arrow_steps`) gives 14 /
22 / 29% alone and the table above in the pipeline; the judge and the overlap do not move (0.797 against 0.804, 0.703
both). Left: an easy chart still ends one freeze in five right on the next step where a human leaves a beat of air.

The same check cleared the arrow model of an old charge: jumps squeezed into fast runs are 18.5% of jumps in human
hard charts and 18.1% from the arrow model alone on those charts' step times (13.0% and 14.1% on 640 charts). In the
whole pipeline it is 15% against 23% because our rhythms have more fast runs for jumps to land in. And it found a
small new one: a human hard chart ends on a jump or a freeze 82% of the time, the arrow model alone 74%, with the
generator's arrow settings 67% (640 validation charts, 224 of them hard; one standard error is 3 points). Not fixed.

**A stamina budget (adopted).** Measured in seconds, so a chart on a half-tempo grid is not misread: the longest run of
steps under 0.17 s apart, and the most steps in any 8 s. The bar model may not exceed what 95% of official human
charts of the level stay within (`stamina` in `runs/meta.json`; a chart that does is labelled a level up).

| longest run of steps under 0.17 s apart, mean | human | without | with the budget |
|---|---|---|---|
| Medium | 7.6 | 12.5 | 9.0 |
| Hard and Challenge | 32.1 | 50.5 | 44.8 |
| ... typical chart | 12 | 23 | 20 |
| hard charts whose longest fast run is over twice the human's | | 28% | 25% |

It trims extremes and brings Medium near human. It does not make a typical hard chart's runs human, and it costs a
little variety (hard charts' four favourite rhythms fill 54.4% of bars against 52.4%; human 46.5%). Judge 0.810
against 0.794 (wobble 0.012), overlap 0.706 against 0.704.

**Rhythm in half bars (b5, adopted).** b3 takes one decision per bar out of 6,049 whole-bar rhythms, and that stock
holds only 47% of the bars with triplets or swing that humans write. A stock of *half*-bar rhythms needs 719 entries
to hold 99.8% of all human bars and 93% of the triplet ones. b5 is b3's network taking two decisions per bar from
that stock (`src/halfbar.py`). Alone on human bar lines (387 validation charts) it is as hard to tell from human
rhythm as b3 (0.684 against 0.685) and writes more triplet and swung steps (2.05% of steps against 1.27%; human
2.69%). In the whole pipeline, against b3 with everything else equal:

| | human | b3 | b5 |
|---|---|---|---|
| overlap with the human chart | | 0.704 | 0.707 |
| judge (wobble 0.012); rhythm measures only | | 0.794; 0.697 | 0.783; 0.630 |
| hard charts: bars filled by the four favourite rhythms | 46.5% | 52.4% | 46.9% |
| hard charts: longest run of steps under 0.17 s apart, mean | 32.1 | 50.5 | 37.3 |
| hard charts: jumps squeezed into fast runs | 15.2% | 22.7% | 17.8% |
| hard charts: on 16th notes | 13.1% | 14.0% | 16.0% |
| hard charts: on triplet or swung positions | 2.7% | 1.7% | 1.8% |
| Beginner: steps written per human step | | 0.91 | 0.99 |

It is the better rhythm model, and not for the reason it was built: the triplet gain did not carry into the pipeline
(why is open). It costs three times the time to write a song (two decisions per bar, twice the look-back).

**Tried and dropped tonight** (details in the notebook): drawing bar rhythms cooler or hotter, and arrows likewise
(both worse than a plain draw in the whole pipeline); never drawing the unlikeliest bar rhythms ("top-p"; worse);
a learned plan of where a chart should be busy (explains a fifth of what charters do, the rest is their choice); the
idea that listening in clock time is what costs us triplets (the timing model finds triplets nearly as well as
sixteenths; the limit is the stock of bar rhythms); an "all-at-once" rhythm model that fills in every bar of a chart
together (first version clearly easier to tell from human than b3: 0.79-0.90 against 0.72).

**Two measuring mistakes, both caught by a control.** The check of v3e on King Kunta printed "drums really removed"
from numbers saved for v3, so v3e at first looked as if it had only learned the training trick. And the spectrogram
stand-in for drum removal, which agreed with real removal for v3 (0.93), flatters a model trained on it. Both are in
the notebook's list with the lesson: recompute every column for the model under test, and once a stand-in is used in
training, test on the real thing.

### 17. A critic network, what it recognised our charts by, and intensity turned up (2026-11-16, overnight)

Skye asked for an evaluator in the spirit of generative adversarial networks: a second network that tries to tell our
charts from human ones, used to make ours more human. Everything is on held-out songs; the overnight log with every
decision rule written before its result is in `NOTEBOOK.md`.

**The critic** (`src/critic.py`, 2 million weights). It reads a chart 16 bars at a time: for each of a bar's 48
positions the four panels (tap, freeze start, still held) and what the song does there (how sharply the loudness
rises, whether something audibly starts, how intense the song is), plus the level. It is not shown the timing
model's opinion. Fakes are of three kinds: our models alone on the human chart's own bar lines (so nothing but the
charting differs), human charts damaged on purpose in eight ways, and a human chart laid over another song's audio.
Each critic was trained with something withheld. How often it ranks the human chart above the fake, 788 validation
charts (0.5 = cannot tell; *italics* = a kind it never saw):

| critic trained on | our charts (b5 + a4) | our older model (b3) | random arrows | a sixteenth late | four-bar loop | jumps added | another song's audio |
|---|---|---|---|---|---|---|---|
| our charts only (the plain adversarial setup) | 0.88 | *0.86* | *0.52* | *0.19* | *0.44* | *0.45* | *0.52* |
| damage and wrong audio only | *0.60* | *0.59* | 0.82 | 1.00 | 0.79 | 0.92 | 0.88 |
| our charts, damage (not the loop, not the jumps), wrong audio | 0.77 | *0.72* | 0.68 | 1.00 | *0.56* | *0.58* | 0.82 |

Three things follow. A critic trained on our charts alone is a fingerprint detector, exactly as the old judge was
and as the literature warns (`research/adversarial_and_speed.md`): it cannot see random arrows and prefers a chart
shifted a sixteenth late to the human one. A critic that never saw one of our charts is the honest referee: it
ranks the human chart above ours of the same test song and level 57% of the time for the whole pipeline. And no
critic catches a kind of damage it was not shown: these are detectors of known faults, not judges of quality.

**What the fingerprint was.** The critic trained on our charts was rescored on the same 400 human and generated
charts with one thing removed from both sides:

| removed from both | human ranked above ours |
|---|---|
| nothing | 0.871 |
| freezes turned into taps | 0.538 |
| freeze starts kept, lengths hidden | 0.544 |
| jumps cut to one panel | 0.872 |
| the audio silenced | 0.871 |

All of it was the *length* of the freezes. Results 16 had fixed "freezes run past the next step" by drawing the
likeliest length, and that made them samey: 47% exactly one beat (human 38%), 0.7% a quarter beat (5.5%). The
repair (`hold_fit` in `arrows.arrow_steps`) is a plain draw in which the length that ends exactly on the next step
counts twice and those that run past it 0.45 times; at levels 1-5, where human charts leave a beat of air after a
freeze, 0.3 and 0.15 instead (`hold_fit_easy`).

| | human | drawn plainly | likeliest length (Results 16) | re-weighted (adopted) |
|---|---|---|---|---|
| model alone, 200 validation charts: ends before / on / past the next step | 31 / 51 / 19% | 33 / 25 / 42% | 38 / 38 / 24% | 35 / 48 / 18% |
| ... exactly one beat; a quarter beat | 37%; 5.3% | 28%; 2.1% | 46%; 0.8% | 35%; 2.6% |
| ... mean length, beats | 1.74 | 2.15 | 1.58 | 1.74 |
| whole pipeline, 54 test songs: freezes with a step inside, levels 6-9 / 10-13 / 14+ | 21 / 21 / 27% | 34 / 44 / 49% | 15 / 20 / 29% | 16 / 22 / 29% |
| ... levels 1-5: a step within 0.15 s of the freeze's end | 4% | 33% | 28% | 18% |
| ... the fingerprint critic on the pipeline's charts | | | 0.85 | 0.79 |

Overlap with the human chart and the old judge did not move (0.714; 0.739 against 0.743). The fingerprint critic was
trained against the old freezes, so 0.79 flatters the repair; the fair number is a critic retrained against the
repaired generator (see the notebook for that second round).

**Using the critic inside the generator: tried, not adopted.** With the rhythm model alone (387 validation charts),
keeping the critic's favourite of eight drafts raised agreement with the human rhythm from 0.709 to 0.73 and brought
repetition to human values (hard charts: 48-51% of bars from four favourite rhythms; human 50%; first draft 43%),
and its least-liked drafts were worse on every count, so the critic's direction is real. Steering - comparing the
eight drafts every four bars, dropping the weak and copying the strong - added nothing over that and pushed the
critics' scores far past human charts: referee critics then preferred our drafts to human ones four times in five,
"more typical than human", with fewer triplets. In the whole pipeline the gentle version (the critic's favourite of
the four drafts closest to the typical step count) was a wash: overlap 0.718 against 0.714, the old judge 0.772
against 0.759, hard charts' favourites a little further from human. Part of what the critic liked alone was simply
more steps, which the density dial already supplies. Training the generator against a critic was not attempted: on
discrete sequences it has lost to ordinary training in every careful comparison (Caccia and others, 2020).

**Intensity turned up (adopted).** `DYNAMICS` 2.0 instead of 1.0:

| 54 test songs | without | 1.0 | 1.5 | 2.0 | human |
|---|---|---|---|---|---|
| steps per 10 s follow the song's intensity (-1..1) | +0.69 | +0.70 | +0.72 | +0.73 | +0.77 |
| ... Beginner and Easy | +0.64 | +0.65 | +0.67 | +0.69 | +0.75 |
| overlap with the human chart | 0.706 | 0.714 | 0.718 | 0.715 | |
| old judge (wobble 0.012) | | 0.759 | 0.747 | 0.743 | |
| spread of steps per 10 s (std / mean) | 0.36 | 0.37 | 0.37 | 0.38 | 0.36 |

("Without" is from the settings before v3e and b5.) On four of Skye's own songs, charted under one title so the style
is the same, the link at a middle and at the top chart goes from +0.70 and +0.78 to +0.82 and +0.86.

**A new pair of measures, nearly saturated.** The share of our charts that fall inside the range of human charts,
and the share of the human range ours cover (Kynkaanniemi and others, 2019), on the critic's hand measures: human
charts of other songs 0.98 and 0.95; ours 0.96 and 0.94; the step-by-step chooser 0.93 and 0.78. On summary measures
the bar-model charts sit inside the human range and span it; what still differs is finer than those measures.

**Speed: one draft per level instead of eight - not adopted.** It halves the time for a song (the eight drafts are
about half of all the time) and costs overlap (0.709 against 0.714), 3-5% of the steps at the easy levels, and one
to two wobbles on the old judge. Shifting the timing model's opinion until it expects the right number of steps did
worse (the model does not set its density that way) and was removed.

**A measuring mistake.** After the first rebuild the library's charts looked flatter (steps per 10 s varying 0.29
of their mean against 0.37) and I reported it as a loss of the contrast Skye had asked for. Charted like for like -
same songs, same title so the same style, each change removed in turn - tonight's settings had *more* contrast than
the afternoon's (0.29 against 0.21). Stretches with no steps at all inflate the measure, and removing them lowers
it; the "top chart" compared was two levels harder than before; and one song's figure swings with the style drawn
(King Kunta's middle chart: +0.33 under one style, +0.64 under another, same settings).

### 18. The critic's second round: freezes get their own model, songs get a character, and a dial turns out to be a patch (2026-11-16, early morning)

Results 17 ended with a repair: freeze lengths re-weighted until three rates matched human charts. The honest test
of a repair made against a critic is to train the critic again. Same set-up as Results 17 (our rhythm and arrow
models alone on the human charts' own bar lines, 788 validation charts, a fresh 2-million-weight critic,
`keyed.py`: rescore both sides with one thing removed).

**Round 2: still recognised, still by freeze lengths.** The fresh critic ranks the human chart above ours 0.887
of the time (round 1: 0.871; 0.5 = cannot tell). With every freeze turned into a tap on both sides: 0.520. With
only the lengths hidden: 0.527. Jumps removed: 0.880. Audio silenced: 0.893. Matching three coarse rates had not
removed what a network sees. What it sees, on 400 validation charts:

| | human | ours (re-weighted, Results 17) |
|---|---|---|
| different freeze lengths in a chart with 6+ freezes | 4.0 | 6.3 |
| share of a chart's freezes that have its commonest length | 63% | 45% |
| next step two beats away: the freeze lasts exactly until it | 25% | 40% |
| next step four beats away: the same | 7% | 18% |
| next step a sixteenth away: the same | 75% | 53% |
| nine freezes in ten are no longer than | 3 beats | 4 beats |

A human author picks a length and reuses it; ours drew every freeze afresh.

**Why the arrow model's own lengths are weak** (`src/arrows.py`). Its length guess is a side branch trained from a
frozen copy of the model's state, under heavy dropout, with a tenth of every training target spread evenly over all
40 possible lengths (eight of which are 9 to 16 beats). Drawn plainly it ends a freeze exactly on the next step 25%
of the time; human charts do 51%. `hold_temp` (Results 16) and `hold_fit` (Results 17) were patches on that branch.

**A freeze-length model of its own** (`src/holdlen.py`, model h1): a two-layer network of 0.13 million weights,
trained in 40 seconds on the 416,685 freezes of the human training charts and nothing else. It sees how far away the
next four steps are, where in the beat and bar the freeze starts, the tempo, difficulty, level and chart family,
whether another panel is hit at the same moment, and the lengths of the chart's two previous freezes. It does not
hear the audio. On 22,375 held-out freezes its surprise per freeze is 0.853 (2.229 knowing only how common each
length is; lower is better). Trained again with one group of inputs blanked:

| inputs | held-out surprise per freeze |
|---|---|
| everything | 0.862 |
| without the chart's previous freezes | 1.245 |
| without any distance to coming steps | 1.178 |
| only the next step's distance, not the three after | 0.907 |
| without place in the beat and bar | 0.892 |
| without tempo, difficulty, level, chart family | 0.884 |

The chart's own earlier freezes matter most - the one thing a draw made one freeze at a time cannot use.

*Capacity check, before anything else:* take human charts, redraw **only** the freeze lengths with h1 (walking each
chart in order so it sees its own earlier draws), and train a critic to tell those from the untouched charts (2,729
training charts, 788 validation). It ranks the untouched chart higher 0.553 of the time. In human surroundings h1's
lengths are close to indistinguishable. (Not the same test as the 0.887, where the critic saw whole charts of ours;
but that number fell to 0.52 with freezes removed, so lengths were all of it.)

**In the whole pipeline** (54 held-out test songs, 233 charts, asked for the human chart's level; each column adds
to the one before):

| | re-weighted lengths (Results 17) | h1 | + a character per song | + two dials reset (adopted) | human |
|---|---|---|---|---|---|
| overlap with the human chart | 0.714 | 0.714 | 0.714 | 0.714 | |
| old judge, all hand measures (0.5 = cannot tell; wobble 0.011-0.015) | 0.739 | 0.756 | 0.707 | **0.697** | |
| ... arrow measures only | 0.697 | 0.741 | 0.643 | 0.644 | |
| round-2 fingerprint critic on these charts | 0.866 | 0.637 | 0.641 | 0.652 | |
| referee critic that never saw a chart of ours | 0.568 | 0.542 | 0.605 | 0.604 | |
| share of steps that are jumps: average, and spread across charts | 0.073, 0.032 | 0.076, 0.032 | 0.075, 0.050 | 0.077, 0.051 | 0.076, 0.058 |
| share that start a freeze: average, spread | 0.060, 0.028 | 0.059, 0.027 | 0.059, 0.043 | 0.059, 0.042 | 0.052, 0.051 |
| fast same-panel repeats per 100 steps, Hard and Challenge | 3.49 | 1.88 | 2.36 | 3.49 | 3.03 |
| ... Beginner to Medium | 1.02 | 0.62 | 0.74 | 0.92 | 0.85 |
| levels 1-5: a step within 0.15 s of a freeze's end | 18% | 17% | | 20% | 4% |

(The fingerprint critic's fall from 0.866 flatters h1: that critic was trained against the old lengths. The fair
figure is a third critic trained against the new charts - next.)

**Round 3: a fresh critic against the new charts is right 57% of the time.** Same recipe as rounds 1 and 2 (our
rhythm and arrow models alone on the human charts' own bar lines - now with h1, a character per chart and the
same-panel dial off; 2,729 training charts, 788 validation charts, 2 million weights, 5,000 training steps):

| critic trained against | ranks the human chart above ours (0.5 = cannot tell) | with freezes turned into taps on both sides |
|---|---|---|
| round 1: plain freeze draw | 0.871 | 0.538 |
| round 2: freeze lengths re-weighted to three human rates | 0.887 | 0.520 |
| round 3: freeze-length model h1, a character per chart | **0.573** | 0.522 |

It stood at 0.546 after 1,000 training steps and 0.575 after 4,000, so longer training was not adding. What is left
is still mostly freeze length (lengths hidden: 0.524) and is about the size of h1's own shortfall in human
surroundings (0.553): two-beat freezes are 15% of ours and 10% of human ones, one-beat freezes 33% against 38%.
Jumps removed: 0.559. Audio silenced: 0.575 - like the two before it, this critic does not use the audio.

*What this does and does not close.* For this critic design, this many training charts, and this setting - our two
models writing on human bar lines - there is little left to find. It says nothing about what our tempo grid, timing
model, density dial and stamina budget add in a whole chart: there are only 233 whole-pipeline test charts, too few
to train a critic on, and both yardsticks that look at those still tell ours from human (old judge 0.697, referee
critic 0.60). A critic for whole charts needs whole charts of several hundred training songs, which the speed-up of
Results 19 made cheap; that critic is in Results 19.

**The dial that was a patch.** With h1 alone the old judge got *worse* (0.739 to 0.756), against the rule set
beforehand. The measure that moved: fast repeats of one panel fell to 1.88 per 100 steps at the hard levels, where
human charts have 3.03. A dial (`jack_bias`) had been suppressing those since 2026-11-13 - set while 42% of freezes
ran past the next step, which leaves one foot holding and the other hammering one panel. The repeats it was
suppressing were a symptom of the freeze lengths. With freezes of human length the dial is off (zero) and the rate
is 3.49 / 0.92 against a human 3.03 / 0.85. The push for a jump on the first beat of a bar went from 0.4 to 0.3 at
the same time; that change shows no effect of its own (bars opening with a jump at the hard levels: 15.2% before,
16.1% after, human 15.0%, all within the wobble).

**Every chart was being asked for the average.** Human charts differ in character: at Medium the share of steps that
are jumps runs from 3% (a chart in ten has fewer) to 15% (a chart in ten has more), freezes from 2% to 13%. The
generator asked the arrow model for the difficulty's average every time, and our charts had half the human variety
(table: spread 0.032 against 0.058). The arrow model was never the obstacle: on 200 validation charts, asked for
each human chart's own shares, it writes them (0.95 jumps written per jump asked for, 0.89 for freezes; link
between asked and written +0.84 and +0.87). In human songs, two difficulties of one song share part of the character
(link +0.34 to +0.44 for jumps, +0.27 to +0.64 for freezes, 976 songs), and how jumpy a chart is says nothing about
how many freezes it has (+0.02 to +0.10). Now each chart's two shares are drawn from the human spread for its
difficulty (5th to 95th percentile), with a part shared by all levels of the song (`generate.style_shares`; the
shared part is drawn from the song's title, so a song keeps its character when written again). Spread across test
charts: 0.050 for jumps and 0.043 for freezes (human 0.058, 0.051), averages unchanged, and the old judge at its
lowest so far.

**One yardstick disagrees, and it is not explained.** The referee critic - the one trained only on deliberately
damaged human charts - likes the per-song-character charts less (0.542 to 0.605). It also scores *human* charts
lower when they are jumpy (third with fewest / middle / most jumps: +0.81 / +1.09 / +0.72), so part of this is that
our charts now include jumpy ones at all; but at the same jump share ours score lower than human (+0.79 / +0.58 /
+0.44). Our jumps sit where human jumps do by every count tried (on a beat 85-91% against 83-88%; on a bar's first
beat; two in a row; the same two panels as the last jump; left+right against up+down; on louder moments). Two
differences found: a jump that also starts a freeze is 7% of our jumps and 14-16% of human ones, and 1-2% of our
jumps sit a sixteenth from a neighbouring step (human arcade charts: 0.1% below Hard, 1.8% from Hard up).

**Easy charts and the next step: a difference between game releases, not a fault.** At levels 1-5, 15-20% of our
freezes end exactly on the next step; on the 54 test songs' human charts 6% do. Across the human training charts it
is 10%, and for the commonest case (next step two beats away) the releases range from 5% to 62%: 16% in the test
songs, 31% over all training charts, 40% in the newest arcade release - the one our generator writes in the style
of by default. Told which release a chart belongs to, a second length model follows each (surprise 0.827 against
0.853) and, asked for the default release, writes what ours do. So this row of the table compares our default style
with the test songs' releases. (The freeze-length model in use is not told the release; that is the obvious next
step, and would put this habit under the same style setting as everything else.)

**Also tested overnight, not adopted or not yet decided.**

- *A rhythm model that hears each instrument* (four curves: how sharply drums, bass, other and vocals start a
  sound). Only 1,689 of 13,738 training charts have separated audio, so the clean test is two models trained on
  those alone. Best validation score (choices per bar, lower is better): 4.40 with the curves, 4.33 without; both
  memorise the small set after 500 rounds. No gain, so the other seven eighths of the songs were not separated.
  This closes the idea at this data size only.
- *A rhythm model shown its own easier chart in training* (b7; half the time, for 3,000 charts). First, what the
  mismatch costs the current model (b5): written on top of the human easier chart instead of its own, agreement
  with the human rhythm is 0.732 against 0.711 and nothing else moves - a small cost, where the literature led me to
  expect a large one. b7, chained on its own charts, 373 validation charts: rhythm judge 0.629 (b5 0.653),
  agreement 0.708 (0.711), favourite rhythms at hard levels 46.6% (44.3%; human 50.7%), sixteenths 16.0% (15.7%;
  17.6%), triplets 1.75% (1.65%; 2.01%). A little more human on five counts, level on the sixth, none beyond two
  wobbles. In the whole pipeline (54 test songs, against the adopted settings): overlap 0.714 (0.714), old judge
  0.688 (0.697; the rule set beforehand asked for 0.010 better, and both are inside the wobble of 0.016); at the
  hard levels sixteenths moved toward the human rate (14.1% from 15.3%; human 13.1%) while favourites (49.0% from
  47.8%; 46.5%) and triplets (2.10% from 2.43%; 2.72%) moved away, which fails the rule's other clause. Rhythm
  measures alone 0.616 (0.638) and steps following intensity 0.74 / 0.80 (0.70 / 0.77; human 0.76 / 0.78) lean its
  way. No worse, not shown better, and a swap costs a library rebuild: not adopted.
- *The library after doubling intensity-following* (Results 17's setting, 37 songs): steps follow the song's
  intensity +0.81 at the top chart (+0.73 before, +0.70 the afternoon before). The price: the longest fast run in a
  typical level-12 chart is 19 steps (6 before), level 14: 49 (33), level 16: 107 (88) - under the cap, which is
  what the hardest 5% of human charts of the level reach. On the test songs, like for like, the mean longest fast
  run at the hard levels went from 38 to 43 steps (human 32). `DYNAMICS` 1.5 is the dial between.

### 19. Speed: the rhythm model stops re-reading the song; and a critic for whole charts (2026-11-16, morning)

**Where a song's time went.** One 3:54 song (King Kunta), all levels, idle machine, instruments already separated
(8.6 s, once per song). Seconds, with the number of network calls:

| setting | total | rhythm model | arrows | timing model | beat tracker | everything else |
|---|---|---|---|---|---|---|
| as adopted in Results 18 (half bars, 8 drafts a level) | 61.8 | 45.3 (7,676 calls) | 7.4 (1,124) | 2.7 (38) | 0.9 | 5.5 |
| 4 drafts a level | 51.2 | 35.9 (7,676) | 7.8 | 2.7 | 0.8 | 4.0 |
| 1 draft, no density dial | 42.3 | 28.4 (7,676) | 7.2 | 2.7 | 0.8 | 3.1 |
| whole-bar model b3, 8 drafts | 38.7 | 18.5 (3,838) | 11.9 | 2.7 | 0.8 | 4.9 |
| step-by-step chooser | 21.7 | - | 8.1 | 2.7 | 0.8 | 10.2 |
| **now: half bars, 8 drafts, earlier work kept** | **24.4** | 8.4 (3,838) | 7.2 | 2.7 | 0.8 | 5.3 |

Three quarters of the time was the rhythm model, and the number of drafts hardly mattered: drafts ride along in one
call, and a call cost 3.7 ms with one draft and 5.9 ms with eight. The cost was the calls themselves. Two causes:

1. Every half-bar was asked for twice - with the chart's style code and without, so that the code can be turned up
   (`bars_guide`). Now both are rows of one call. The scores are unchanged.
2. Every call re-read the whole window of up to 128 half-bars to score one new one. The model only looks backwards,
   so what each layer made of the earlier half-bars never changes; `bars.cached` keeps it (per layer, the keys and
   values the newest half-bar looks back at) and puts only the newest half-bar through the network. That is small
   enough to run on the processor: 2.2 ms a call, against 5.9 ms on the GPU and 21 ms on the processor for the full
   pass.

*Is it the same model?* While the window is still growing - the first 64 bars of a song - yes: the largest
difference in any score is 5 millionths (`python src/bars.py check` holds a small version of the comparison). After
that the full pass slides its window one half-bar at a time; the kept version starts again from the window's newer
half every 32 bars, so a bar looks back 32 to 64 bars instead of always 64. That is a real difference, so it had a
rule and a whole-pipeline test (54 test songs, 233 charts):

| | full pass | earlier work kept |
|---|---|---|
| time for the 62 songs asked for | 512 s | 298 s |
| overlap with the human chart | 0.714 | 0.713 |
| old judge (0.5 = cannot tell; wobble 0.015-0.020) | 0.697 | 0.697 |
| steps written per human step, Beginner-Easy / Medium / Hard-Challenge | 0.996 / 1.016 / 1.009 | 0.983 / 1.016 / 1.009 |
| Hard-Challenge: favourite rhythms / sixteenths / bars that repeat | 47.8% / 15.3% / 23.6 | 47.6% / 15.3% / 23.5 |

Kept. Individual charts differ from before (after bar 64 a draw can fall the other way).

**Four drafts a level instead of eight: nothing lost, nothing worth having.** Overlap 0.715, steps per human step
within 1%, old judge 0.712 (one wobble worse). It would have saved 9 of 62 seconds; with the change above drafts are
nearly free, so the density dial keeps its eight.

**What still separates whole charts from human ones is rhythm, bar against bar.** For each hand measure, how often
ours is higher than a human chart of the same difficulty group on the 54 test songs (0.50 = no difference); the
largest:

| measure (Hard and Challenge unless said) | human | ours | ours higher |
|---|---|---|---|
| bars that repeat an earlier bar's rhythm | 29.2 | 23.6 | 0.35 |
| bars with exactly as many steps as the bar before | 32.8% | 27.7% | 0.38 |
| different bar rhythms per 100 bars | 40.3 | 47.4 | 0.61 |
| steps per bar: how alike a bar is to the next (-1..1) | 0.33 | 0.43 | 0.61 |
| ... Beginner to Medium | 0.21 | 0.31 | 0.60 |
| left foot's share of steps, Beginner to Medium | 52.3% | 50.9% | 0.37 |
| bars with a repeated rhythm that also repeat the arrows, Beginner to Medium | 3.8% | 7.0% | 0.62 |

Read off the kept runs, like for like: the half-bar model moved the first three (b3 to b5, everything else equal:
same step count as the bar before 31.1% to 27.3% - a whole bar repeats only if both its halves do - while fixing
"favourite rhythms", 52.4% to 46.9%, human 46.5%); doubling intensity-following moved the fourth (0.37 to 0.43 at
the hard levels, 0.26 to 0.32 below). With intensity-following off and the whole-bar model (2026-11-15 afternoon)
the hard-level rows sat on the human values while steps still followed the song's intensity at +0.75 (human +0.78);
below Hard that link was +0.66 (human +0.76). So the push earns its keep at the easier levels and costs the hard
ones bar-to-bar texture and longer fast runs. A push by difficulty is the setting to try; it waits for a play test,
because the one play comment so far asked for more contrast and these test songs are dance music.

**A critic for whole charts.** Rounds 1 to 3 pitted a critic against our rhythm and arrow models writing on the
human chart's own bar lines. That critic, shown whole pipeline charts, is useless (it ranks the human one higher
0.47 of the time). So: the pipeline wrote charts from audio alone for 278 training songs (36 minutes at the new
speed), a fresh 2-million-weight critic learned to tell them from the human charts of the same songs and levels,
the training round was chosen on 53 validation songs, and the figure is quoted on the 54 test songs. Each chart is
shown on its own tempo grid; both sides carry the same level and difficulty name, and bars are counted from the
chart's own first bar (`research/scratch/pipe_critic.py`).

| 179 pairs from the 54 test songs | human ranked above ours (0.5 = cannot tell) |
|---|---|
| whole-chart critic | **0.764** (Beginner-Easy 0.697, Medium 0.838, Hard-Challenge 0.782) |
| control: the human chart against the same human chart moved onto OUR tempo grid | 0.512 |
| the human chart on our grid against ours | 0.745 |
| freezes turned into taps on both sides | 0.736 |
| jumps cut to one panel | 0.757 |
| bars put in a random order | 0.748 |
| arrows scrambled, rhythm kept | 0.556 |
| audio silenced | 0.615 |
| same charts, old judge / referee critic / round-3 critic | 0.697 / 0.619 / 0.471 |

It is not reading our tempo grid, not freezes, not jumps, not the order of bars. It needs the arrows, and - unlike
the three critics before it - it uses the audio. (On the 83 test and validation songs where our tempo is the
human's, the human chart's on-beat steps sit a typical 1 ms from our beat lines and our bar line is the human bar
line in every song; the rest we read at half the human tempo, the open question under "Slow songs" below.)

**What it had found: every chart was drawn from the same random sequence.** The generator handed every chart the
song's seed, which is 0 unless asked for, so the arrows of every chart of every song came from one and the same
sequence of random numbers (and every level-9 chart's rhythm from another single sequence, and so on per level).
The models-alone tests and all three earlier critic rounds seed each chart separately; only the shipped pipeline
had this, since the day it was written.

| 179 test charts | human | ours, one shared sequence | ours, a sequence per chart |
|---|---|---|---|
| different three-step openings; share of charts with the commonest one | 79; 7% | 24; 37% ("Right Down Left") | 67; 7% |
| different five-step openings; commonest | 148; 3% | 52; 24% | 141; 2% |
| first step on Right, up to Medium / Hard up | 35% / 36% | 91% / 80% | 53% / 40% |
| Left-Right pairs among pairs of steps in a row | 0.172 / 0.164 | 0.216 / 0.193 | 0.194 / 0.177 |
| single steps on Down | 24.6% / 26.1% | 22.2% / 24.0% | 24.0% / 25.7% |
| whole-chart critic trained against the middle column | | 0.764 | 0.665 |
| old judge (run-to-run noise about 0.03) | | 0.697 | 0.663 |

A frozen sequence freezes its accidents: this one happened to be heavy on Left-Right back-and-forth and light on
Down, in every chart. Each chart's draws now come from `[seed, hash of the title, level]`, so a song still gets the
same charts every time. (53% first steps on Right is the default release's own habit: its human charts 53% / 48%.)
The critic's fall to 0.665 flatters the fix - it learned the shared sequence - so a second whole-chart critic was
trained against the new charts: **0.714** on the same 179 test pairs (Beginner-Easy 0.632, Medium 0.776,
Hard-Challenge 0.755). Shuffling which panel is which now costs it 0.08 (it cost the first critic 0.19). What it
leans on instead is the audio: silenced, 0.546; with only "where sounds start" hidden, 0.553; with only the song's
intensity hidden, 0.689.

**Steps on beats where nothing starts - and a wrong turn.** At the same step count our test charts step on
quarter-note positions where no sound starts more often than the human charts of the same songs (Medium / Hard:
0.42 / 0.43 against 0.34 / 0.36), and catch slightly fewer of the strong sounds (0.61 / 0.76 against 0.62 / 0.78).
The newest arcade release, whose style the generator writes in by default, does this 0.41 / 0.43 of the time in
its human charts, and I first wrote this down as a third case of "default release against the test songs'
releases" (after freezes that end on the next step at the easy levels, and the first step on Right). Checked, it is
not: with every test song written in the style of its own release (`pack=own`) the rate is 0.44 / 0.45. The match
was a coincidence. Like for like on arcade validation charts, our two models alone step on silent beats 0.40 / 0.39
against a human 0.35 / 0.38, so about half the Medium gap is the rhythm model's (across the four chart families it
follows a family's habit only part of the way) and nearly all of the Hard gap arrives in the pipeline. One thing
was left to check before calling it a fault: the benchmark writes test charts with the "only where something
audibly starts" rule off, and new songs get it on. With the rule on, on the 180 charts both versions write, the
rate is 0.44 / 0.42 (human 0.34 / 0.35): unchanged, so players get this gap too. The rule is worth a little
overlap (0.726 against 0.719) and nothing on the old judge or the whole-chart critic. (Writing each song in its own
release's style is worth 0.005 of overlap, 0.711 against 0.706; the old judge and the second whole-chart critic do
not move.)

**The same critic with the release held equal** (every song written in its own release's style; a third round of
whole charts and a fresh critic): 0.669 on the test pairs, against about 0.68 for the default-release critic over three
seeds. With the release matched, scrambling the arrows (0.665), shuffling which panel is which (0.668) and removing
freezes and jumps (0.670) change nothing; hiding where sounds start takes it to 0.545, hiding the song's intensity
to 0.608, moving the audio one bar to 0.602; rhythm with no audio at all still gives 0.591. For this network, on
these songs, the arrows are done. What is left is where steps sit relative to what is heard, and, less, the
rhythm's own structure.

**Rhythm repeats: two rewirings that did nothing, and a capacity check that says where to look.** The count
furthest from human is whole bars repeating. With our two models alone on human bar lines (373 validation charts),
the share of busy bars that carry the rhythm of the bar 1, 2, 4 or 8 back is 0.64 / 0.50 in human charts (up to
Medium / Hard up), 0.60 / 0.44 for the whole-bar model b3 and 0.60 / 0.37 for the half-bar model in use.

- *Judge "this bar sounds like that earlier bar" before the intensity push rather than after* (whole pipeline):
  repeats 23.1 against 23.5. Flat; removed.
- *Point a bar's two halves at the same earlier bar.* Each half-bar is told which earlier half-bar it sounds most
  like; in only 24% of bars with two such pointers do they lead into one earlier bar. Three ways of making them
  agree (model alone): repeats at the hard levels 0.363, 0.376, 0.362 against 0.370. Flat.
- *Capacity check.* Shown the human chart so far, as in its training, the model gives the "same as its twin"
  rhythm a chance of 0.631 / 0.471 where human charts write it 0.639 / 0.490 of the time: close overall. It is
  short in two places, at the hard levels: where the twin sounds most alike (0.61 against 0.70) and for the second
  half of a bar whose first half has just repeated (0.60 against 0.67) - the two draws that must both succeed for
  a whole bar to repeat. And the gap does not build up along a chart (first quarter 0.35 against 0.47, last 0.39
  against 0.54), so it is not a matter of losing the thread on its own output. The next experiment is to give the
  model those two facts as inputs and retrain; not a setting.

**How much two runs of the same settings differ** - not known until the shared sequence was gone, because every run
of one setting used to produce the same charts. The adopted settings, three seeds, 54 test songs:

| | seed 0 | seed 1 | seed 2 |
|---|---|---|---|
| overlap with the human chart | 0.706 | 0.706 | 0.707 |
| old judge | 0.663 | 0.652 | 0.629 |
| whole-chart critic (second round) | 0.714 | 0.653 | 0.667 |
| Hard-Challenge: bars that repeat an earlier bar's rhythm (human 29.2) | 20.4 | 22.6 | 24.1 |
| Hard-Challenge: on sixteenth notes (human 13.1%) | 16.0% | 15.9% | 16.1% |
| Hard-Challenge: how alike a bar is to the next (human 0.33) | 0.43 | 0.42 | 0.43 |

So: overlap is steady to three places and its level is 0.706 (the 0.713-0.714 of every earlier run was one lucky
shared sequence); the old judge is 0.65 give or take 0.02 (0.697 with the shared sequence), and a difference under
about 0.04 between two single runs is not evidence; the whole-chart critic's figure is about 0.68, not 0.714. The
"wobble" quoted beside the judge in earlier sections came from re-fitting it on the same charts and understated all
this; several rules above were written against "one wobble" and were stricter than the tool allows. Gaps to human
that are several times the spread, and therefore real: neighbouring bars too alike in step count, too few repeating
bars and too many different rhythms at the hard levels, longer fast runs. (This list first included "three points too
many sixteenths at the hard levels", 16.0% against 13.1%. Three of the 54 test songs are read at half the human
chart's tempo, where a human's eighth notes count as our sixteenths; on the 50 songs read at the human's tempo it is
14.2% against 13.0%, and up to Medium we write slightly fewer than the human charts, 1.0% against 1.3%. Steps inside
fast runs: 12.2% against 8.8%, not 15.8% against 9.2%. The other gaps do not depend on tempo and stand.)

**Six attempts at those gaps, none adopted (11-16, midday).** Each had its pass rule written before the run;
each was compared with the three baseline seeds; NOTEBOOK.md has the tables. (Three more baseline seeds, run
afterwards, came out at 0.700, 0.718 and 0.677 on the old judge: the first three were a low draw. Over six the old
judge is **0.67** (0.63-0.72), the whole-chart critic 0.69 (0.65-0.71), overlap 0.708 (0.706-0.714). So where a
bullet below says the judge rose, read "no different"; each rejection rests on the other things named.)

- *Make the model repeat a recent bar* (a small bonus, while drawing, for the rhythm the bar had 1, 2, 4 or 8 bars
  back). It works on the count: at the hard levels bars that repeat go from 22.3 to 28.5 a chart (human 29.2),
  different rhythms from 50 to 42 per 100 bars (human 40), and overlap with the human chart rises on every seed
  (0.706 to 0.711). And it fails: the old judge tells our charts apart more often (0.648 to 0.687; three seeds each),
  the whole-chart critic is unmoved (0.678, 0.684), a chart's four favourite rhythms fill 54% of its bars (human
  46.5%, before 46%), neighbouring bars get more alike and more steps land where nothing sounds. Hitting the repeat
  count is not the same as repeating where the song repeats. A retrained model given two facts about repeating (b8)
  had already repeated no more often and scored worse; the repeat count is closed as a target.
- *Keep a level's own rhythm draft when its step count is close*, instead of always the closest of eight: sixteenths
  and fast runs at the hard levels did not move.
- *The intensity push at half strength from Hard up*: neighbouring bars 0.43 to 0.41 alike (human 0.33); nothing else.
  *Off from Hard up* (three seeds, same-tempo songs): bars alike 0.42 to 0.40 (human 0.31), so the push is not the
  cause of that gap; but steps inside fast runs fall from 12.2% to 9.5% (human 8.8%), sixteenths to 13.2% (13.0%), and
  the charts follow the song's intensity exactly as closely as human charts (0.78) instead of more closely (0.80).
  Neither detector notices. The push was asked for as a matter of feel, so it stays until the player says otherwise.
- *Tell the rhythm model the step count* (b9: one more input, the average steps per half bar the chart should
  have), so that one draft could replace the eight the step-count dial chooses among. A better predictor (2.74
  against 2.82 equally likely rhythms per half bar; overlap 0.710 against 0.706), but it treats the count as a hint:
  alone it lands within 15% of the count asked for on 64% of charts (the untold model: 53%), and in the pipeline 40%
  of its charts are more than 15% off the human chart's step count against 32% with the dial (one draft of the
  present model: 48%). The dial stays.
- *Stop discouraging freezes on drum hits*, to get more jumps that start a freeze (8-10% of ours, 14-16% of human
  ones): 10-11%, inside one seed's noise, and freezes overall rose past the human share.

**Where the finishing line is.** The old judge is right about our charts 67% of the time (0.63-0.72 over six
seeds); 50% would be "cannot tell". But 50% is not what a human scores. 283 songs in the collection exist in two
packs with *different* human charts at the same difficulty. Put one of those human charts in the place of "ours" and
run exactly the same detector, on samples the size of the benchmark: an official arcade chart against a fan's chart
of the same song is told apart 56% of the time, 61% if near-copies are left out (single samples range from 53% to
69%); arcade against the official home-console version 56%; one fan's chart against another's 54%. So on this
yardstick the distance to "as close as another human" is about 6 to 12 points, not much more than its own spread
between samples - which fits with nothing above moving it. (The whole-chart critic, the stronger detector, has no such
finishing line yet.)

A correction to the same morning's work: the fix for a song whose beat jumps mid-way (Results 19 does not describe
it; `chart.jump`) was first built from one song and checked only for false alarms. Run on all 5,096 stored songs
with the human chart as the reference it fired on 48 and made the grid fit worse on average, because it always moved
the part after the jump. It now moves each side onto its own sounds and refuses jumps that sit near a sixteenth
note: 20 songs, human steps on our grid lines 65% to 85%, 16 better, 3 slightly worse.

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
- **A hand-made reward for keeping the easier level's steps** (b1, b2; Results 12 and 14). Counted per kept step it
  favoured bars that contain everything, and hard charts ran on in sixteenths; counted beyond chance it favoured
  sparse bars that match exactly, and a typical hard chart fell to 4% sixteenth notes (human 13.5%). b3 learns the
  link from human chart sets instead (Results 15). And two thirds of the "long runs" it was built against were four
  test songs charted at half the human's tempo, where the human's eighth notes count as our sixteenths.
- **Making the timing model hear the vocal** (2026-11-15, Results 15): handing it the vocal alone (0-5 sure moments
  per 5 s) or the song with a percussive tick on every syllable (0.8 -> 1.4 a second; the rest of the song has 2.4).
  It follows drums. The vocal's syllables are now put on the grid by rule where the drums drop out.
- **Bar model wiring** (2026-11-14, Results 12): forcing every harder level to contain all of the easier level's steps
  collapsed the hard levels onto a few rhythms; a flat bonus per step as density dial did nothing useful; letting
  the model fill the whole first bar made charts start 1.6 s early.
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

- **One random sequence for every chart** (from the first version until 2026-11-16): the generator seeded every
  chart's arrow draws with the song's seed, 0 by default, so 87% of charts began on Right and a third with the same
  three arrows. Nothing that tested the models alone could see it, because those tests seed each chart separately;
  a critic trained on whole pipeline output found it in its first round. Now seeded by title and level (Results 19).
  The cheap check that would have caught it on day one: the first few arrows of fifty charts, side by side.
- **Fewer drafts as the way to go faster** (tried twice, Results 17 and 19): one draft per level cost steps at the
  easy levels, four saved 9 seconds of 62. Timing each stage showed the time was the number of calls to the rhythm
  model, not their size; keeping the model's earlier work took a song from 62 to 24 seconds with all eight drafts.
- **Rewiring to get whole bars to repeat** (Results 19): judging "sounds like an earlier bar" before the intensity
  push, and pointing a bar's two halves at one earlier bar. Both flat; what is missing is in the model.

## Known limits

- About one song in ten still gets a flawed grid: usually double or half the tempo a human would pick (the chart
  still plays in time; the arrow colours differ), or a human chart in triplets. Steady songs that the beat tracker
  made look wandering are now caught from the audio (Results 14).
- Scoring "does it match the human chart" has a ceiling: two human charts of the same song and difficulty agree with
  each other at only about 0.70 on the same score. The timing model is at that level, so that score cannot say much
  more about quality. What would: people playing the charts.
- **Long songs are charted at full length.** Cutting the middle out the way DDR cuts are made (Results 9) is off by
  default because the joins do not sound good enough. To do: shorten to about two minutes without an audible jump.
- Writing all levels of a 4-minute song takes about 25 seconds on this computer's GPU, plus 9 seconds the first
  time to separate the instruments (Results 19; 62 seconds until 2026-11-16). The arrow model still re-reads its
  whole window for every step, which is the next 5 seconds.
- **Hard charts' fast runs are longer than human ones** (Results 16): a typical hard chart's longest run of fast
  steps is 20 against a human 12, and 21% of its jumps sit inside fast runs against 15%. Rests are at the human rate
  now (3.2 per 100 beats both). The stamina budget trims the extremes only; the arrow model is not the cause.
- **A judge still tells our charts from human ones about two times in three** (0.663, Results 19; 0.697 in Results
  18; about 80% in Results 13 and 14; 91% before the bar model; two runs of the same settings differ by up to about
  0.03). A network trained on whole charts is right about three times in four (Results 19). No single count gives
  us away any more (the best is right about 6 times in 10). But that judge rates
  random arrows as *more* human than real charts (Results 16): it says whose chart it is, not how good it is. No
  automatic measure of chart quality here or in the literature can be trusted; a blind play test
  (`src/blindtest.py`) is built and not yet played.
- **Whole bars repeat less than in human charts**, most at the hard levels (Results 19): with the models alone, a
  busy bar carries the rhythm of the bar 1, 2, 4 or 8 back 37% of the time against a human 50%. Shown a human
  chart so far the model is close overall and short exactly where a whole bar gets repeated. Needs a model change.
  (Favourite rhythms, the older worry here, are at the human share since the half-bar model: 48% against 47%.)
- **Easy charts: one freeze in five ends right on the next step** (15-20%; 6% in the test songs' human charts, 10%
  over all human training charts). Mostly a difference between game releases rather than a fault (Results 18): the
  newest arcade release, our default style, does it about as often as ours. The freeze-length model is not yet told
  the release. And a hard chart now ends on a jump or freeze 68% of the time against a human 78% (it was 76% before
  charts were given their own share of jumps and freezes: a chart asked for few ends on a plain step).
- **The critic networks are detectors of faults they were shown, not judges of quality** (Results 17): a kind of
  damage left out of training goes unnoticed (0.56-0.58), and steering the generator by a critic made charts "more
  typical than human". The one that never saw our charts still ranks the human chart above ours about 60% of the
  time; what it sees there is not pinned down. They are also weak across bars: none of them noticed that whole bars
  repeat less in ours, and bars put in a random order barely move their scores. And a critic only finds faults in
  what it is shown: three rounds on the models alone missed a fault that only the whole pipeline had (Results 19).
- **Dynamics and following the vocal are taste, not benchmark** (Results 15): asked for after the first play test,
  built from one song's evidence, and neutral on the judge. The intensity curve is loudness of the parts; it knows
  nothing of tension, lyrics or what a listener feels. Following the vocal only starts when the drums drop 13 dB for
  4 s; a vocal going hard *over* a full beat changes nothing but the dynamics nudge. Neither has been played on
  more than one song.
- **The timing model still leans on the drums.** v3e halves the loss when they are gone (0.761 against 0.790 with
  drums; v3 0.732), but handed a bare vocal it finds almost nothing. On dance-game music that is what human charts
  do; on music where the vocal or a melody carries the rhythm it is a limit. It was taught with drums turned down
  inside the spectrogram, not on real drum-free audio.
- **Instrument-aware freezes and jumps need the song separated into instruments**, which takes a GPU or a minute or
  two of CPU; the website cannot do it.
- **The bar model leaves stretches of 8 s or more with sound but no steps** on about a fifth of full-length songs
  (human charts: a tenth; the step-by-step model: under a tenth), mostly quiet intros, outros and interludes.
  Following the vocal fills the ones where a voice carries on over dropped drums; dynamics makes quiet ones a
  little likelier. Not yet addressed: combining the two rhythm models.
- **The bar model writes triplets and swing only partly** (Results 13): about half as many such steps as human charts
  on test songs, none finer than a 48th of a bar, mostly in the harder levels, and its stock holds only 47% of the
  triplet bars humans write. A song whose tempo grid does not fit gets few levels from it; the step-by-step model
  copes better there.
- **Lonely steps.** In a stretch with no beat (a spoken intro or outro) both models leave one to five isolated
  steps per 30 s instead of either charting the passage or leaving it empty.
- **Whole songs are longer than anything the models learned from**: 99% of training charts are under 125 bars. A
  194-bar song came out fine; longer or faster ones are untested, and levels were calibrated on 1:45 cuts, so five
  minutes at level 12 is harder on the legs than the number says.
- **Nobody has played charts in the eight styles yet**; whether the styles feel different in a way a player likes is
  open. `--follow` is weaker with the bar model (a reward per step on the followed part's sounds).
- Every chart gets about the average share of jumps and freezes for its difficulty; human charts vary twice as much.
- A sparse song now gets its upper levels by stepping on the beat where no sound starts (Results 13): on the
  sparsest songs only half of the top chart's steps sit on a sound. Those levels are marked on the play page.
- **Overlap with the human chart went down with the bar model** (0.769 to 0.711; down on 83% of test charts). Read
  as "one charter's chart instead of everyone's average", but the score cannot tell that from "worse", and whether
  the steps we now disagree on sit on real sounds has not been checked.
- **Fun has barely been measured.** Every number here is "resembles a human chart". One person has played some
  charts and said what felt wrong (Results 15); no blind play test has been run.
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
.venv/bin/python src/hear.py stems mps train && .venv/bin/python src/drumdrop.py   # v3e: v3 trained on with the drums turned down in half the examples (separating ~1.5 h, training 20 min; Results 16)
.venv/bin/python src/rhythm.py                     # step-by-step chooser -> runs/rhythm.pkl (10 min, no GPU; the fallback)
.venv/bin/python src/bars.py prep && .venv/bin/python src/bars.py train --name b1 --grid 16 && .venv/bin/python src/bars.py eval --name b1   # bar-rhythm model with style codes, sixteenths only (25 + 10 min)
.venv/bin/python src/bars.py train --name b2 --grid 48 --styles-from b1 && .venv/bin/python src/bars.py eval --name b2                     # ... with triplet and swung positions
.venv/bin/python src/bars.py train --name b3 --grid 48 --styles-from b1 --link                                                            # ... and shown the next easier chart (best at step 2,500 of 8,000, kept automatically)
.venv/bin/python src/halfbar.py prep && .venv/bin/python src/halfbar.py train && .venv/bin/python src/halfbar.py eval                    # b5: the same in half bars (the one in use; 13 min)
.venv/bin/python src/arrows.py train --name a4     # arrow model, ~40 min
.venv/bin/python src/arrows.py eval --name a4
.venv/bin/python src/calibrate.py v3e a4           # level table and settings -> runs/meta.json (no model runs)
.venv/bin/python src/endtoend.py                   # whole pipeline on held-out arcade DDR songs, with the chart critic
.venv/bin/python src/flow.py judge runs/endtoend_test.json   # how well a judge tells our charts from human ones
.venv/bin/python src/holdlen.py train name=h1                    # freeze-length model (Results 18): 40 s on the processor -> runs/h1.npz
.venv/bin/python src/critic.py grids && .venv/bin/python src/critic.py fakes val && .venv/bin/python src/critic.py fakes train 3000   # critic networks (Results 17): human charts as pictures, our models' charts for the same songs (20 min)
.venv/bin/python src/critic.py train --name c_dmg --kinds arrows:0.5,shuffle:0.5,loop:0.5,shift:0.5,roll:0.5,thin:0.5,thick:0.5,jumps:0.5,other:1   # the referee: never shown our charts (5 min)
.venv/bin/python src/critic.py train --name c_gen --kinds b5 && .venv/bin/python src/critic.py eval --name c_gen   # the fingerprint detector: our charts only
.venv/bin/python src/endtoend.py 62 test keep=true && .venv/bin/python src/critic.py pipeline c_dmg songs_eval   # a critic's view of the whole pipeline
.venv/bin/python src/hear.py stems mps val && .venv/bin/python src/stems_study.py   # instrument study (Results 6b)
.venv/bin/python src/flow.py 120 cpu                # chart critic: foot flow and repetition, human vs ours (Results 8)
.venv/bin/python src/chart.py && .venv/bin/python src/generate.py   # self-checks: grid fit, .sm writer, step selection
# (src/flow.py and src/rhythm.py run their own self-checks every time they start)
```

One GPU job at a time on this machine. `data/`, `runs/`, `songs/`, `Music/` and `.venv/` are not in git.

Backup of what git leaves out: everything except audio is in the private Hugging Face dataset `skyenyg/stepchart-backup`
(12-04: about 37 GB of the 100 GB a free account may keep private) - every trained model and log (`runs/`), the song
index with its splits and quality weights, the pack list, picks, ratings, parsed charts, both beat finders' output, the
writers' training data (`data/bars48w`, `bars48hf`, `bars48`), the critic's data, the packs' own chart files, every
song's spectrogram (`data/feat`), Skye's ratings from the local tool with the charts it made (`songs/`, no audio), every
`data/` log, and `data/audio_files.tsv`, the list of every audio file kept only on this disk (6.7 GB on 12-04). Checked
12-04 by content, not just size: every backed-up file is identical to this disk's. `sh src/backup.sh` refreshes it (only changes upload; it refuses to start under 32 GB
free). Restore into a clone:
`.venv/bin/hf download skyenyg/stepchart-backup --repo-type dataset --local-dir .`, then
`for t in data/packed/*.tar; do tar -xf $t; done` (folders of many small files go up as one archive each) and
`for d in data/feat/?/; do mv $d*.npy data/feat/ && rmdir $d; done` (the spectrograms go up in ten folders). Song audio
is never uploaded: the packs (`data/raw`, commercial music) are fetched again with `src/fetch.py`. Since 11-22 this disk
keeps only the validation, test and copy songs' audio; the training songs' sound survives only as their spectrograms,
so a new spectrogram recipe needs the packs again.

## Credits

- Charts and audio: the step authors and artists of the packs listed in `src/packs.py`, via StepMania Online. Used
  for training only; nothing from them is redistributed here.
- Beat tracker: Foscarin, Schlüter, Widmer, "Beat This! Accurate beat tracking without DBN postprocessing" (2024).
- Baseline: Donahue, Lipton, McAuley, "Dance Dance Convolution" (2017), weights from `chrisdonahue/ddc_onset`.
- Chart parsing: the `simfile` library. Scoring: `mir_eval`.
- Instrument separation: Demucs (`htdemucs`, Défossez et al.). Speech features: OpenAI Whisper (base).
- Modern level numbers for arcade DDR: the 3icecream song table.
- Demo songs: Kevin MacLeod (incompetech.com), Creative Commons Attribution 4.0.
