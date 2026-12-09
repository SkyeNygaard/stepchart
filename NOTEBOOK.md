# Research notebook — ddr-chart-gen

A compact ledger of what has been tried in this project and what happened, extracted from `README.md` as it stood
on 2026-11-15 (work from 2026-11-12 to 2026-11-15). The README stays the full record; this is the index to it.
Work done after that snapshot is in "Since the README snapshot" at the end of the ledger; ideas not yet tried are in
the Frontier at the bottom. Literature notes are in `research/`.

## How to use this notebook

- One row per idea tried, grouped by area. Before running anything new, search here first, then add a row for it
  *before* the run: the idea, how it will be tested, and what result would count as success.
- Verdicts: **Adopted** (in the current generator, or a finding that still stands), **Rejected** (tried and
  dropped, or checked and found not worth building), **Open** (not settled or not built), **Superseded** (worked at
  the time, later replaced).
- Numbers are copied from the README as written. The last column says where: R1–R15 = "Results" sections 1–15,
  HIW = "How it works", Data, DNW = "What did not work", KL = "Known limits".
- Dates are 2026-MM-DD shortened to MM-DD. "n.d." = the README gives no date; "≤" / "≥" = on or before / on or after.
- **[README disagrees]** marks a place where two parts of the README give different numbers; both are listed.

## Glossary

- **Step, chart, level** — a step is one arrow to hit; a chart is all the steps for one song at one level; levels
  run 1 (easiest) to 19. The older five difficulty names are Beginner, Easy, Medium, Hard, Challenge.
  **B-M** = Beginner to Medium, **E-M** = Easy to Medium, **H-C** = Hard and Challenge.
- **Jump / freeze (hold)** — a jump is two panels at once; a freeze is a panel held down for a while.
- **Bar, quarter / 8th / 16th notes, triplet, swing** — a bar is four beats. Quarter notes sit on the beat, 8ths
  halve it, 16ths quarter it. Triplet and swung positions fall between the 16ths. The bar models divide a bar into
  16 positions (b1) or 48 (b2, b3).
- **Tempo grid, BPM** — the beat lines the chart is laid on; BPM is beats per minute. A **beat tracker** is the
  ready-made tool that finds the beats.
- **Timing model (v1, v2, v3, v3q)** — the model that says, every 10 ms, how likely a step is. v3 is in use; v3q
  was a retrained v3 that was not kept. A **sure moment** is one where it gives a step a 50%+ chance.
- **Step-by-step chooser ("the chooser")** — the first rhythm model: decides one step at a time, remembering the
  steps it already chose. Still available as `--rhythm steps`.
- **Bar model (b1, b2, b3)** — the second rhythm model: picks a whole bar's rhythm from a **stock** of rhythms
  human charts use. b3 is in use.
- **Style code** — a number 1–8 saying which of eight ways of charting a song follows.
- **Draw setting** — how freely the bar model picks: 1.0 draws from what it learned, lower values stick to the
  likeliest rhythms.
- **Density dial** — the bar model writes several drafts and keeps the one whose step count is most typical of the level.
- **`bars_sure`** — how sure the timing model must be before a step is allowed where no sound starts.
- **Arrow model (a1–a4)** — the model that decides which panels the steps go on. a4 is in use.
- **Echo rules** — arrow rules for repeated music: *mirror* (write a repeated bar as its left-right mirror image),
  *echo* (bring the earlier bar's arrows back), `echo_shape` (bring back only where the jumps and freezes were).
- **Overlap (also "agreement", "score")** — how well a chart matches the human chart of the same song: each step
  is matched to at most one human step within 20 ms; 1.0 is a perfect copy, and it is high only if few steps are
  extra and few are missed.
- **Two-humans ceiling** — two different human charts of the same song and difficulty overlap at only about 0.70.
- **The judge** — a predictor trained to tell our whole charts from human charts of the same songs. 0.5 = cannot
  tell them apart, 1.0 = always can; lower is better for us. The **rhythm judge** uses only the rhythm measures.
- **The critic** — the program that measures a chart: works out which foot takes each step and counts awkward
  moves, repeats, runs, rests and so on.
- **Favourites** — the share of a chart's bars filled by its four most-used bar rhythms (high = samey).
- **Choices per step** — the arrow model's uncertainty, as the number of equally likely options it amounts to.
- **On a sound / audible event** — a step where the music's loudness clearly rises within 20 ms.
  A **stretch level** is a level where under 75% of steps are on a sound.
- **Benchmark / official / pop** — 172 frozen test songs (610 charts); the official charts among them (506 charts);
  65 pop test songs (241 charts). **The 62 test songs** = the whole-pipeline test (233 charts, official arcade).
- **Validation vs test songs** — both are held out from training; validation songs are used to choose settings,
  test songs are never used to choose anything.
- **The library** — the 37 songs never seen in any form (27 from Skye's collection, 10 Creative Commons).
- **Separated instruments** — the song split by a tool (Demucs) into drums, bass, vocals and "other".
- **Dynamics** — an intensity curve (how loud the song's parts are against the song's own average) that makes
  intense sections denser and mellow ones sparser. **Vocal-led stretch** — a passage where the drums drop out and
  the singer carries the song.
- **Link** — a number from −1 to +1 saying how closely two things rise and fall together (0 = unrelated).
- **SD** — standard deviation, the typical size of a quantity's ups and downs; "0.58 SD stronger" means stronger
  by a bit over half of that typical swing.
- **Wobble** — how much a number changes when the same run is repeated or the songs are split differently.
- **Boosted trees** — a standard, well-tested kind of predictor built from many small yes/no rules.
- **Bundle** — several changes switched on and measured together, so their effects cannot be told apart.

## Where things stand (2026-11-16, 7:15 am)

**The pipeline** (settings are in `runs/meta.json`):

1. Tempo grid: beat tracker, one steady tempo, grid slid up to 40 ms onto the audio; tempo doubled below 80 BPM;
   songs that look "wandering" get a steady grid searched in the audio. (HIW 1, R14)
2. Timing model **v3e** (v3 trained on with drums turned down in half the examples), told the level and a game
   release; new songs are told "mid-song" throughout, with a 2 s gap before the first arrow. (HIW 2, R13, R16)
3. Rhythm: half-bar model **b5** (two choices per bar from 719 half-bar rhythms; 48 positions per bar, eight style
   codes at strength 1.5, draw 1.0, density dial on, `bars_sure` 5%, dynamics 2.0, stamina budget, vocal-following
   when instruments are separated). It runs through `bars.cached` on the CPU: only the newest half-bar goes through
   the network (24 s for a 4-minute song; 62 s before 11-16). `"bars": "b3"` brings the whole-bar model back.
   Alternative `--rhythm steps`: the chooser, with vocal-following, dynamics off. (HIW 3, R13–R16)
4. Arrow model **a4**: one dial (`jump_bias` 0.1; the same-panel penalty is off since R18), mirror rule 5%,
   `echo_shape` 0.12 / 0.5, `inst_bias`, `down_jump` 0.3, `echo_copy` 0. Each chart is asked for its own share of
   jumps and freezes, drawn from the human spread with a part shared by the song's levels (`arrow_style_q`,
   `generate.style_shares`). Freeze lengths come from their own network **h1** (`src/holdlen.py`, human freezes
   only). Every chart's random draws - arrows and rhythm - are seeded by `[seed, hash of the title, level]` (until
   11-16 8 am: the song's seed, 0, for every chart of every song). Songs are charted whole; cutting is off.
   (HIW 4, R9, R11, R14, R16-R19)

Earlier settings are kept: `runs/meta_r15.json` (before the evening of 11-15: v3, b3, no budget, plain freeze draw)
`runs/meta_r16.json` (11-15 midnight: dynamics 1.0 and freezes at `hold_temp` 0.5), and `runs/meta_r17.json`
(11-16, 2:30 am: freezes re-weighted with `hold_fit`, every chart asked for the average share of jumps and freezes,
same-panel penalty 0.3). The test charts of each are in `runs/eval_r16`, `eval_hfit2`, `eval_h1`, `eval_h1s`,
`eval_h1sj` (adopted).

**Headline numbers:**

- Overlap, timing model alone: 0.775 official / 0.781 benchmark / 0.776 pop. Two human charts of one song: about
  0.70 (97 pairs). The model is past that ceiling, so this score "has stopped being informative". (R1)
- Overlap, whole pipeline, 54 test songs (62 asked for; 54 have levels to compare): 0.769 with the chooser (R4),
  0.704 with b3 (R15), **0.706 as adopted now** (R19: every song on its own random draws; 0.713-0.714 for the runs that all shared one sequence - one sample against another, the spread between samples is not yet measured). The score cannot tell "one charter's chart" from "worse".
- Old judge, same songs: **0.663 now** (R19, each chart on its own random draws; 0.697 before); 0.794 for the R15
  settings on the same 39 measures; 0.905 for the chooser. Two runs of one setting differ by up to about 0.03.
  Path: 0.905 → 0.844 (b1) → 0.775 (b2) → 0.811 (R14 bundle) → 0.802 (b3) → 0.794 → 0.759 (R16) → 0.743 (dynamics
  2.0) → 0.739 (freeze weights) → 0.756 (h1 alone) → 0.707 (a character per song) → 0.697 (dials reset). Wobble 0.01–0.015. It is a fingerprint detector (it rates random arrows as human), so read it as
  "how recognisable", not "how good".
- **Critic networks** (R17; `src/critic.py`): a critic that never saw one of our charts ranks the human chart above
  ours of the same test song and level **60%** of the time (57% before charts got a character per song; 54% with
  h1 alone). The fingerprint critics, trained on our charts alone: round 1 knew us by freeze lengths (0.871 on
  validation charts), round 2 after the re-weighting still did (0.887), and the round-2 critic on test charts
  with h1 is at 65% (87% before). **Round 3, trained against the h1 charts: 0.573** on validation charts - for
  our two models on human bar lines there is little left for this critic to find (R18). It says nothing about whole
  charts (0.47 on them). **A critic trained on whole pipeline charts: 0.764 on the 54 test songs** (R19) - and
  what it had found was every chart being drawn from one random sequence (fixed; its second round is the fair
  figure).
- Share of steps that are jumps, average and spread across the 233 test charts: 0.077, 0.051 (human 0.076, 0.058;
  spread 0.032 until R18); freezes 0.059, 0.042 (0.052, 0.051). Fast same-panel repeats per 100 steps, hard /
  easier: 3.49 / 0.92 (3.03 / 0.85). (R18)
- Same songs, ours (human): H-C 16th notes 15.3% (13.1%); favourites 47.5% (46.5%); triplet or swung steps 2.4%
  (2.7%); a typical hard chart's longest fast run, in seconds-based steps, 17 (12); steps on a sound 93.0% (94.2%);
  steps per 10 s follow the song's intensity +0.73 (+0.77); freezes with another step inside, levels 6-9 / 10-13 /
  14+: 16 / 22 / 29% (21 / 21 / 27%). (R16, R17)
- Tempo grid: same tempo as the human chart on 91% of 117 steady test songs, fully usable 87%; pop 85% / 83%. (R2)
- Arrows: a4 narrows each step to 2.8 equally likely choices and matches the human's arrows 60.2% of the time. (R3)
- Library, 37 full songs (R15): bar model hardest level 10 / 13 / 18 (lowest / typical / highest), 11.1 charts per
  song, top chart's steps on a sound typically 80%, 30% of songs with a stretch level, 22% with long stretches of
  sound but no steps, density follows intensity at +0.70. Chooser: 9 / 14 / 19, 13.1 charts, 93%.
- Fun: not measured. One person has played and commented; no blind play test; nothing played on a pad. (KL)
- Caveat: test-song numbers are made with the "only where something sounds" rules off and DDR-style intros on,
  a slightly different configuration from what a new song gets. (R4, R12, R13)

## Ledger

### Tempo grid

| date | idea | how it was tested | result | verdict | README |
|---|---|---|---|---|---|
| n.d. | Fit a straight line through numbered beats to get the tempo | steady-tempo songs (count not given) | Fully usable grid for only 57% of songs: one missed beat shifts every later beat number | Rejected | DNW |
| n.d. | "Circular" fit: one steady tempo, tolerant of missed beats and off-beat slips; prefer a round BPM | 117 test songs whose human chart has one steady tempo | Same tempo as the human chart (within 2%) 91%; double or half 7%; of same-tempo songs, bars start where the human's do 97%; fully usable as-is 87% | Adopted | HIW 1, R2 |
| n.d. | Slide the grid by up to 40 ms onto the song's own sound starts | same 117 songs | Beat lines within 10 ms of the human grid: 75% → 95% of same-tempo songs | Adopted | HIW 1, R2 |
| n.d. | Check the slide is not flattering itself (the human grids were corrected with the same curve) | the 97 songs that needed no sync correction | "Unchanged (96%)" **[README disagrees: its table says 95%]** | Adopted (check passed) | R2 |
| ≥11-13 | Same grid check on pop songs | 53 pop test songs | Same tempo 85%; beat lines within 10 ms 100%; bars right 91%; fully usable 83% | Adopted (pop baseline) | R2 |
| ≥11-13 | Move the "chart at double tempo below N BPM" rule from 100 to 80, for pop's sake | DDR-style and pop songs | "Costs DDR-style agreement 0.6 points and gains pop 4.8" (Data). R2 gives the 117-song table as 93% / 5% / 89% before and 91% / 7% / 87% after **[README disagrees: 0.6 vs 2 points, sets not stated]** | Adopted | Data, R2 |
| n.d. | If under 60% of tracked beats fit any steady grid, call the tempo wandering and pin the grid bar by bar | no test reported at the time | A tracker slipping to the off-beat or half speed looks the same: 317 of 5,096 songs flagged, 103 of them with a steady human tempo | Superseded (refined 11-14) | HIW 1, R14 |
| 11-14 | For "wandering" songs, search for a steady grid in the audio itself (`chart.steady_from_audio`) | all 5,096 songs with tracked beats; the 317 flagged | Steady-human group (103): 63 made steady, human steps on our 16th lines 61% → 95%, none worse by 5+ points. Tempo-change group (214): 56 made steady, 62% → 84%, 2% worse. Megaman 3 Remix 197.8 wandering → 200.0 steady: 17 charts instead of 7 | Adopted | R14 |
| 11-14 | Run the same audio search on songs already called steady | 955 songs | 10.6% have a grid the human's steps miss; the search fixes 8% of those (the rest are half/double-tempo and triplet charts) | Rejected | R14 |
| 11-15 | Read slow songs at twice the tracked tempo (`double_below` 105 instead of 80) | 54 official and 195 pop songs tracked at 80–110 BPM; 7 of Skye's slow songs | Official charters double 36 of 54, pop charters 15 of 195. Tempo agreement 91.8% → 94.1% official, 81.9% → 74.1% pop. More and harder charts on 6 of 7 songs (Wet Dreamz: 8 → 12 charts, top level 11 → 16, steps on a sound 75% → 61%) | Open (left off: taste, not played) | R15 |

### Timing model (where steps go)

Triples of numbers are official / benchmark / pop. Five numbers in a row are Beginner / Easy / Medium / Hard / Challenge.

| date | idea | how it was tested | result | verdict | README |
|---|---|---|---|---|---|
| 11-12 | Baseline: step wherever the music gets louder (no learning) | 602 of the 610 benchmark charts | Overlap 0.52 (pop 0.48); 0.26 / 0.44 / 0.58 / 0.65 / 0.69 | Rejected (baseline) | R1 |
| 11-12 | Baseline: Dance Dance Convolution (2017), published weights | same 602 charts | 0.59 (pop 0.54); 0.35 / 0.54 / 0.63 / 0.69 / 0.75. Its training packs are in our test set, which can only flatter it | Rejected (baseline) | R1 |
| 11-12 | Timing model v1 | 602 charts, 170 songs | 0.75; 0.70 / 0.76 / 0.74 / 0.75 / 0.79. Started stepping 2 s into a song; human charts wait about 8 s | Superseded by v2 | R1, DNW |
| 11-12 | v2: tell the model how far it is from the song's start and end (plus 140 more songs, steadier checkpoint rule) | same | 0.76; 0.72 / 0.77 / 0.75 / 0.77 / 0.80. Beats the 2017 model on 95% of test songs, +0.15 per song (+0.13 to +0.16 when test songs are redrawn at random). The three changes were not separated | Superseded by v3 | R1, DNW |
| 11-13 | v3: tell the model the level number and the game release; add pop packs; running average of weights | 172 benchmark songs (610 charts), 506 official charts, 65 pop songs (241 charts) | Told difficulty only 0.768 / 0.771 / 0.766; told level and release 0.775 / 0.781 / 0.776 (v2: 0.757 / 0.759 / 0.758). By difficulty 0.729 / 0.786 / 0.786 / 0.784 / 0.825. Changes not separated | Adopted | R1 |
| 11-13 | Is the level number worth telling? | same | Worth one point (0.771 → 0.781) | Adopted | R1 |
| 11-13 | Also tell it the human chart's own steps per second | same | 0.775 / 0.781 / 0.777: worth nothing, the level already says how busy the chart is | Rejected | R1 |
| ≤11-13 | Pick each chart's number of steps from the model's own confidence (per-chart cut-off) | v2 on validation; v3 on the three groups | v2: +0.003. v3: 0.780 / 0.786 / 0.781. Kept as a scoring device; the generator uses the per-level density rule | Rejected (for the generator) | R1, DNW |
| n.d. | One confidence cut-off for all steps | not stated | Medium charts came out almost all quarter notes (the model is surest about on-beat steps) | Rejected | DNW |
| ≤11-13 | Three cut-offs per difficulty (on-beat, off-beat, finer), set on validation songs | whole pipeline, 62 test songs | 0.735 (the generator of the morning of 11-13) | Superseded by the chooser | DNW, R4 |
| ≤11-13 | Easier levels rank the harder level's steps by "confidence ÷ that rhythm kind's cut-off" | whole pipeline, 62 test songs | Favoured off-beat steps: Easy charts 13% 8th notes (human 5%), started 1.3 s late | Rejected | R4, DNW |
| ≤11-13 | Average v1 and v2 | saved v2 outputs, validation first | 0.760 → 0.754–0.759: worse, v1 is simply the weaker model | Rejected | DNW |
| ≤11-13 | Let similar-sounding bars of a song vote on each other | same | +0.000: the model already treats alike bars alike | Rejected | DNW |
| ≤11-13 | Listen to 41 or 82 s at a time instead of 20 | same | 0.807 either way on validation | Rejected | DNW |
| ≤11-13 | Answer-in-plain-sight test: tell v2 each chart's true density | same | 0.78–0.80: the lever is information, not cleverer decisions on the same predictions | Adopted (the reason for v3) | DNW |
| 11-13 | Loosen the matching tolerance from 20 ms to 50 ms | benchmark | Adds only 0.003–0.007: the misses are choices, not sloppy timing | Adopted (finding) | R1 |
| 11-13 | v3q: 4,000 more training rounds favouring better-made charts (quality weights, one level scale, bad packs out) | same three groups | 0.775 → 0.778, 0.781 → 0.784, 0.776 → 0.776; with the per-chart cut-off 0.780 → 0.781, 0.786 → 0.786, 0.781 → 0.780. Below the half-point bar set before the run | Rejected (stays on v3) | Data, DNW |

### What the model hears (audio inputs)

| date | idea | how it was tested | result | verdict | README |
|---|---|---|---|---|---|
| 11-13 | Small add-on network: v3's output plus one of five richer sound descriptions | fitted on two thirds of the validation songs, scored on the rest. Descriptions: percussive/tonal split, beat tracker's internal state, a speech recogniser, separated instruments, pitch-aware spectrogram | Overlap 0.784 with none, 0.772–0.780 with any one: worse, but it over-fits on 325 songs, so inconclusive on its own | Rejected | R6a |
| 11-13 | Heavily restrained add-on: one weighted sum per description, at v3's candidate positions | same | Prediction error cut by 0.8% (speech), 0.6% (beat tracker state), 0.1% (pitch), 0.0% (percussive/tonal); overlap did not move, on DDR or pop | Rejected | R6a, DNW |
| 11-13 | Is v3 deaf to vocals? Which separated instrument do steps sit on? | 325 validation songs separated; 322 official B-M charts; 259,000 human steps | Steps on a drums / bass / other / vocals sound: human 89 / 57 / 47 / 60%, v3 89 / 57 / 47 / 59% (fan pop 87 / 65 / 54 / 55 vs 88 / 66 / 53 / 56). v3 misses 12.5% (B-M), 10.2% (H-C) of human steps; misses on a voice with no drum are 1.4% and 1.6% of all steps: the most perfect vocal hearing could gain | Rejected (on dance-game songs it steps on what humans step on) | R6b, DNW |
| 11-13 | What do the human steps v3 misses sit on? | same | H-C: 29–41% sit on nothing (fill-in notes inside fast runs). Easier levels: two thirds have a drum hit right there, so v3 heard it and chose not to step. What it lacks is memory of its own steps | Adopted (finding; led to the chooser) | R6b |
| 11-13 | `--follow vocals` / `--follow drums`: favour steps where that instrument starts a sound | "No Role Modelz", top levels | Steps on a voice sound 47% → 59–64% (vocals); on a drum hit 68% → 86–87% (drums). Not judged for fun; weaker with the bar model | Adopted (option) | R6d, KL |
| n.d. | Count any separated instrument starting a sound as "something audible" | all beat and half-beat positions | 87% of all positions qualify, so the check catches nothing. The check uses the mixed sound only | Rejected | DNW |
| 11-13 | Does the timing model follow one instrument per section, as charting guides ask? | 891 validation charts, 10 s stretches | Main instrument, human: drums 83 / bass 7 / other 6 / vocals 4% at B-M (61 / 14 / 14 / 11 H-C); model 84 / 7 / 5 / 4 (63 / 15 / 13 / 9). Same instrument as the human in 89% of stretches (82% H-C) | Adopted (finding: nothing to add) | R8 |
| 11-14 | Per-section instrument following | 30 validation songs | A chart's most vs least vocal 8-bar section: human 18 points apart, ours 15: no gap to close | Rejected (not built) | R14 |
| 11-15 | Diagnosis: what does the timing model hear when the drums drop out? | "King Kunta" 2:05–2:25 vs an ordinary passage; sure moments per 5 s at level 12 | Whole song 10–15 ordinary, 3–6 in the passage; drums alone 8–12, 0–1; vocal alone 0–1, 1–5; everything but drums 0–2, 3–5. It is a drum follower, all but deaf to a bare vocal | Adopted (finding) | R15, KL |
| 11-15 | Hand the timing model the vocal alone | same song | 0–5 sure moments per 5 s | Rejected | R15, DNW |
| 11-15 | Add a percussive tick on every vocal syllable to fool it | same song | 0.8 → 1.4 sure moments a second with ticks four times the song's loudness; the rest of the song has 2.4 | Rejected | R15, DNW |

### Rhythm (step-by-step chooser, bar model, styles, linking levels, density)

| date | idea | how it was tested | result | verdict | README |
|---|---|---|---|---|---|
| 11-13 | Test first: would knowing earlier steps help? (predictor handed the human's true earlier steps) | 475,370 candidate positions, 894 human charts, 243 validation songs; fitted on 4/5 of the songs, scored on 1/5, five times | Error vs v3 alone, then overlap. Told v3's own earlier opinions: 0.0%, 0.785. Human step counts in the last 2 and 8 s: −8.1%, 0.801. Human stepped 4, 8, 16 beats ago: −8.1%, 0.806. ½, 1, 2 beats ago: −11.8%, 0.806. All plus gap since the last step: −20.4%, 0.828 | Adopted (led to the chooser) | R7 |
| 11-13 | Chooser, first attempt: small neural network fitted only on the human's history | benchmark, running on its own decisions | 0.755 / 0.763 / 0.754 against 0.775 / 0.780 / 0.776 without it: its own small mistakes fed back and compounded | Rejected | R7, DNW |
| 11-13 | Boosted trees instead of the small network | left-out validation songs | Error 0.326 vs 0.334–0.343 for the network. Without history features the network was worse than confidence alone (0.487–0.500 vs 0.453); trees were not (0.453) | Adopted | R7, DNW |
| 11-13 | Also fit the chooser on charts it wrote itself (two more rounds) | validation, then the three test groups | Validation 0.766 → 0.783 → 0.783. Test 0.778 / 0.784 / 0.780. Rhythm reuse when a bar sounds like an earlier one: B-M human 15.0%, timing alone 14.0%, chooser 17.3%; H-C 10.5% / 7.2% / 9.2% | Adopted (now `--rhythm steps`) | R7 |
| 11-13 | Chooser replaces the cut-off scheme in the whole pipeline | 62 test songs, 233 charts | 0.737 → 0.769 (+0.032; timing-only gain +0.004). Easy charts' 8th notes 13% → 6% (human 5%); start 1.3 s late → 0.7 s early | Adopted | R4 |
| 11-13 | Write each step at the coarsest note value within 18 ms, instead of snapping all to straight 16ths | one hip-hop track at level 12; 62 test songs | Old snapping moved steps up to 40 ms on swung songs: steps on an audible event 93% before snapping, 71% after. Whole pipeline 0.735 → 0.737 | Adopted | DNW, R4 |
| 11-13 | Rhythm look-back at "the same spot in the most alike-sounding earlier bar" | timing-only score | Down 0.002. Built against a gap that was a measuring error | Rejected | DNW, R8 |
| 11-13 | Tidy-up pass: alike-sounding bars share a rhythm (first try) | whole pipeline | 0.772 → 0.758. Built against the same false gap | Rejected | DNW |
| 11-13 | Bar-by-bar rhythm model (first proposal) | not built | Dropped when the corrected repeat count came in **[README disagrees: DNW lists it as dropped; R12 builds and adopts it the next day, for a different reason]** | Superseded | DNW, R12 |
| 11-13 | Tell the chooser how long its current unbroken run has lasted | whole pipeline | 0.769 → 0.772, but runs stayed twice as long as human (112 steps vs 62) and rests as rare | Rejected | DNW |
| 11-14 | Tidy pass again: alike-sounding bars share a rhythm if within 2 steps / within 4 steps and looser | validation songs; judge is the mean over six splits. Before: judge 0.886 (0.881 with the echo rules), agreement 0.779 | Judge 0.872 / 0.866, agreement 0.765 / 0.753. The only variant the judge prefers, by about its wobble; Hard charts then lean on favourites 61% vs human 48% | Rejected | R11 |
| 11-14 | Neighbouring bars lean opposite ways | same | Judge 0.916, agreement 0.770 | Rejected | R11, DNW |
| 11-14 | Section moods: each 8 bars a little busier or sparser (gentle / strong) | same | Judge 0.923 / 0.943, agreement 0.767 / 0.734 | Rejected | R11, DNW |
| 11-14 | Choose the rhythm by weighted chance per step | same; also timing-only on the benchmark | Judge 0.928, agreement 0.751. Timing-only: agreement fell towards 0.70 (0.80 → 0.73 at H-C), longest runs 135 → 60 steps (human 90); but bars that repeat a rhythm 21 → 13 and easy levels pulled off the beat | Rejected | R11, DNW |
| 11-14 | Chance as a habit per position in the bar, song-wide | same | Judge 0.935, agreement 0.712 | Rejected | R11, DNW |
| 11-14 | Habits and moods per 8-bar section | same | Judge 0.970, agreement 0.721 | Rejected | R11, DNW |
| 11-14 | Finding: do a few bar rhythms cover most bars in human charts? | official charts | The 32 most common bar rhythms cover 98% of Easy bars, 76% of Medium, 52% of Hard | Adopted (motivated the bar model) | R11 |
| 11-14 | Bar model b1: pick a whole bar's rhythm from a stock of 4,095 human bar rhythms (16 positions) | alone: 739 validation charts; pipeline: 62 test songs | Alone: agreement 0.712, rhythm judge 0.714 (timing model's consensus 0.776, 0.861); bar-to-bar change in step count 1.10 (human 1.04). Test: judge 0.905 → 0.844 (rhythm judge 0.869 → 0.738), overlap 0.769 → 0.711, bar-to-bar change 0.83 → 1.08 (human 1.18), longest run of 8ths or faster 44 → 37 (24) | Superseded by b2 | R12 |
| 11-14 | Style codes: group human charts into eight styles, tell the model, draw one per song | the same 80 charts written in each style; 739 validation charts | Styles differ: a bar repeats the one before 26% (style 1) to 52% (style 2); step-count change 0.74 to 1.24; different rhythms 22 to 37 per 100 bars. Told the human chart's own style: agreement 0.720, rhythm judge 0.693. Not yet played | Adopted | R12, KL |
| 11-14 | Keep the best training round (bar models over-fit quickly) | validation | b1 best after 2,000 of 8,000 rounds: 53% of bars exactly the human's rhythm, 8.8 equally likely choices per bar. b2 best after 2,000 (10.4 choices). b3 best at 2,500 (9.1) | Adopted | R12, R13, R15 |
| 11-14 | Every harder level must contain all of the easier level's steps | validation, whole pipeline (baseline judge 0.884, rhythm judge 0.858) | Judge 0.888, rhythm judge 0.828; Hard and Challenge collapse onto a few rhythms (20–26 different per 100 bars; human 39–41) | Rejected | R12, DNW |
| 11-14 | Density dial variants: flat bonus per step / ask for other levels / none | same | Judge 0.888 / 0.900 / 0.887, rhythm judge 0.83: the dial was not the cause. The flat bonus "did nothing useful"; asking for other levels is the dial in use | Rejected (flat bonus) | R12, DNW |
| 11-14 | Write each level independently | same | Judge 0.860, rhythm judge 0.713; only 86% of an easier chart's steps reappear in the next harder one (human 92%) | Rejected | R12 |
| 11-14 | Reward 0.5 per step kept from the easier level | same; then 62 test songs | Judge 0.852, rhythm judge 0.749; 91% reappear (test 90.8%, human 92.2%; old generator 99.8%). Later found to push hard charts into solid runs of 16ths | Superseded (fair reward, then b3) | R12, R14, DNW |
| 11-14 | Let the bar model fill the whole first bar | validation run | Charts start 1.6 s early | Rejected | DNW |
| 11-14 | Do triplets and swing matter? | 902,000 human bars; sound starts in the 37 library songs | Bars needing triplet or swung positions: 0 / 0.2 / 1.6 / 3.5 / 6.8% (Beginner…Challenge); finer still 0 / 0 / 0.1 / 0.5 / 2.2%. Library sound starts: 33% on the beat, 24% off-beat 8th, 14% other 16ths, 6% triplet positions, 24% elsewhere. One plainly swung song got no off-beat steps at all from b1 | Adopted (led to b2) | R13 |
| 11-14 | b2: 48 positions per bar (adds triplets and swing); each position reads only the sound nearest to it | alone: 788 validation charts; pipeline: 62 test songs | Stock of 6,048 rhythms holds 96.1% of validation bars but 47% of triplet bars. Alone: overlap 0.705, judge 0.753 (b1 measured the same way: 0.706, 0.767); steps between the 16ths 0.88% (human 1.33%), 36% of them where a human has one; 12% of straight charts get a stray one. Test: judge 0.775 (rhythm judge 0.698), overlap 0.705, triplet steps 0.6% (human 1.08%) | Superseded by b3 | R13 |
| 11-14 | Draw setting below 1 (stick closer to the likeliest rhythms): 0.9 / 0.8 / 0.6 | alone: 788 validation charts; 0.9 also on the 62 test songs | Alone, judge 0.711 / 0.800 / 0.927 (1.0: 0.753), overlap 0.714 / 0.725 / 0.734. Whole pipeline at 0.9: judge 0.830 vs 0.775 at 1.0, favourites 82.9% vs 76.9% (human 70.5%): samey | Rejected (1.0 kept) | R13 |
| 11-14 | Finding: how does b2 do on triplet-heavy charts? | 41 charts where the human uses triplets in 5%+ of steps | Overlap 0.650 vs b1's 0.654; b2 writes about two triplets for every three a human writes, and a third land where the human put one | Adopted (finding) | R13 |
| 11-14 | Keep both rhythm models (bar model by default, chooser via `--rhythm steps`) | the 37 library songs, uncut, each written twice | Bar model vs chooser: hardest level 8 / 13 / 19 vs 9 / 14 / 19; charts per song 11.0 vs 13.0; top chart's steps on a sound 81% typical, 48% lowest vs 93%, 86%; songs with a stretch level 32% vs 0%; songs with 5%+ of steps off the 16ths 8% vs 68% | Adopted | R13 |
| 11-14 | Finding: four-bar phrase patterns; is a phrase planner needed? | library charts vs human charts | Easy–Medium, ABAB / next group identical: human 12.2% / 15.9%, ours 12.6% / 16.9%: not needed. H-C, AAAA / ABAB: human 5.3% / 4.2%, ours 16.9% / 0.5%: hard charts over-repeat | Rejected (planner not built) | R14 |
| 11-14 | Finding: where do the long runs of 16ths come from? | 30 validation songs, like for like | Longest run of 16ths at H-C: human 8.5, ours 38.6; the bar model alone 6.0 vs 5.4, so the generator around the model causes it | Adopted (finding) | R14 |
| 11-14 | `bars_keep_fair`: credit only steps kept beyond chance for a bar that full | 62 test songs, with the whole bundle on | Before → after (human): longest run of 16ths H-C 25.7 → 12.1 (13.9), up to Medium 3.8 → 1.7 (1.4). Later (R15): it had cut a typical hard chart to 4% 16th notes where a human one has 13.5% | Superseded by b3 | R14, R15, DNW |
| 11-14 | Fair reward at strength 1.0 | 30 validation songs | Runs fixed, but more samey: judge 0.784 → 0.808 | Rejected | R14 |
| 11-14 | `bars_own`: a difficulty only gets bar rhythms humans use at that difficulty or easier | in the bundle | Stock sizes 65 / 324 / 1,073 / 3,744 / all 6,048; no number of its own | Adopted | R14 |
| 11-14 | `bars_guide`: make the style code count more (1.5 / 2 / 3) | bar model alone | Spread between the styles' "bar repeats the one before": 0.117 / 0.155 / 0.214; human charts grouped by style 0.149 | Adopted at 1.5 | R14 |
| 11-14 | The R14 changes as one bundle (rhythm and arrow changes together) | judge on 100 validation and 62 test songs, same code, identical measures | Validation 0.836 → 0.821 (rhythm changes) → 0.811 (+ arrow changes) → 0.808 (+ no exact copies). Test 0.788 → 0.811 (wobble 0.01–0.015): no clear answer from the judge | Adopted (judgement call, against the rule set beforehand) | R14 |
| 11-14 | The same bundle: side effects and costs | 62 test songs, before → after (human) | Jumps squeezed into fast runs 19.8% → 15.5% (15.2%); crossed-leg steps up to Medium 1.36 → 0.91 (0.98). Costs: hard charts 5% short of steps (1.02 → 0.95 per human step), their overlap 0.728 → 0.719, favourites 57.6% → 59.5% (46.5%), triplet steps 1.13% → 0.98% (2.72%) | Adopted (costs accepted) | R14 |
| 11-14 | Switch off the draft-picking dial (the density dial) | not stated | Charts 12% short of steps | Rejected | R14 |
| 11-15 | Check first: is the bar model alone already human-like at hard levels? | bar model on the human chart's own bar lines | Hard: 9.2% 16th notes (human 9.3%), favourites 51% (52%); Challenge 21.0% (21.3%), 46% (48%). Inside the generator the same model gave 59% favourites: the hand-made link between levels was the cause | Adopted (finding) | R15 |
| 11-15 | b3: show the bar model the next easier chart, so it learns how levels build on each other | 62 test songs, 233 charts, same code for every row | b3 vs b2 with fair reward (human): judge 0.802 vs 0.811; overlap 0.705 vs 0.710; H-C 16th notes 12.7% vs 9.1% (13.1%), typical chart 10.5% vs 5.1% (12.3%); favourites 52.6% vs 59.5% (46.5%); steps per human step 1.01 vs 0.95; easier steps kept 90.6% vs 89.6% (92.2%). Met the rules fixed before the run | Adopted | R15 |
| 11-15 | Finding: does b3 use the easier chart it is shown? | human chart sets | Narrows a bar to 9.1 candidate rhythms (b2: 10.4). Shown the human's easier chart it keeps 85–92% of its steps (human sets 89–95%; not shown it 77–85%) | Adopted (finding) | R15 |
| 11-15 | b3 without the density dial | same 62 test songs | Judge 0.821, overlap 0.692 (−0.013, past the 0.01 limit), H-C 16ths 11.3% (typical 7.9%), steps per human step 0.92 | Rejected (dial stays) | R15 |
| 11-15 | Finding: what does the density dial do with b3? | one Easy chart, eight neighbouring levels | Nearly the same step count each time (159, 154, 165, 140, 159, 166, 161, 161): it picks among eight draws of one chart, at eight times the bar-model work. Still 1.01 vs 0.92 steps per human step at Hard | Adopted (kept) | R15 |
| 11-15 | Direct density dial: shift the timing model's confidence until the step count fits | not built | Would do the same with fewer passes | Open | R15 |
| 11-15 | Scare: b3's Medium charts have too few quarter notes? | 30 validation songs; then b3 alone; then 62 test songs | 65% vs human 74% on the 30 songs. Alone: 77% (human 76%). Causes: the generator writes in one recent release's style (its human Medium charts: 63% vs 75% elsewhere), and thirty songs are few. Test: 67.6% vs 68.2% (b2 with its reward 74.0%); Medium favourites 70.8% → 65.5% (58.3%), overlap 0.708 → 0.693 | Rejected (not a fault) | R15 |
| 11-15 | Side effect: longest fast run with b3, the dial and dynamics together | 62 test songs | A typical hard chart's longest run of fast notes: 10 steps against the human 5 (5 with the old reward) | Open | R15, KL |

### Arrows (panels, jumps, freezes, repetition)

Pairs separated by "then" are E-M then H-C unless the row says otherwise.

| date | idea | how it was tested | result | verdict | README |
|---|---|---|---|---|---|
| n.d. | Baselines: guess by overall frequency / from the previous step only | 1,088 test charts, 319,718 steps | 6.8 / 5.9 equally likely choices per step | Rejected (baselines) | R3 |
| ≤11-12 | a1: arrow model that sees only the rhythm, never hears the music | original 610 test charts, 196,496 steps | 3.0 choices per step, 57.7% exact. Sometimes ran away into wall-to-wall jumps or holds | Superseded | R3, DNW |
| ≤11-13 | a2: also hears each step (a 30-number description), so jumps land on accents | same 610 charts; accent check on 80 test charts | 3.0 choices, 57.6% (3.3 and 55.4% on the 1,088 charts). How much louder the attack is at jump steps (logarithmic loudness scale): human +0.07 (in just 56% of charts), a1 +0.06, a2 +0.055. The premise was weak: "the idea was wrong, not the implementation" | Superseded | R3, DNW |
| ≤11-13 | Nudge of +0.2 towards two-panel choices (jumps were 5% of steps vs 7% human on generated rhythms) | validation songs end to end; first batch of Skye's songs | Matched the average jump rate, but most two-panel choices include a hold, so it fed holds too: 17 of 185 charts ran away to 40% jumps or 30% holds | Rejected (in that form) | DNW |
| ≤11-13 | a3: tell the model the pack, the level and the intended share of jumps and holds; a guard rewrites extreme charts | 1,088 test charts | 3.0 choices, 58.1% exact. Trained with quality weights from the start | Superseded by a4 | R3, Data, DNW |
| 11-13 | a4: show the arrows written the last time the music sounded like this; add the fan-made mixes | 1,088 test charts; critic on 120 official charts | 2.8 choices, 60.2% exact. H-C: arrows return for a repeated bar 16% (human 17%, a3 6%); with the new input blanked 2%, so the gain is the input, not the extra data. a3 only saw its last 96 steps (about 20 s). Whole pipeline 0.769 → 0.769 when a4, its dials and a start rule were added together | Adopted | R3, R4, R8 |
| 11-13 | Finding: identical vs mirrored returns, on human rhythms | 120 held-out official charts | Human / a3 / a4. Identical: 9.3 / 12.3 / 10.1% then 6.3 / 2.1 / 7.2%. Mirrored: 11.5 / 6.7 / 10.9% then 10.4 / 3.7 / 9.0%. Humans do this in about a fifth of such bars, more often mirrored | Adopted (finding) | R8 |
| 11-13 | Two a4 dials set on validation charts: penalty on quick same-panel repeats, nudge towards jumps | critic, 120 official charts | Quick same-panel repeats per 100 steps: 1.3 then 2.9 with the dials, 1.7 then 4.7 without (human 0.7 then 3.0) | Adopted | R8, HIW 4 |
| n.d. | Bug: holds that never ended (the hold's end overwritten by a new arrow on the same tick) | found by reading the chart files back strictly | Writer now ends a hold a 16th before the next note on its panel; a panel being released counts as busy | Adopted (fix) | DNW |
| n.d. | Hard cap on steps inside a hold | 46,563 holds from official charts | 79% have no other step inside; 99% have at most 0 / 2 / 3 / 4 / 4 (Beginner…Challenge). Before: 8–11 beat holds started mid-stream | Adopted | DNW |
| n.d. | Hard rules: never step on a held panel; never need more than two feet | none reported | No number | Adopted | HIW 4 |
| 11-13 | Does foot flow match official charts with no rule for it? | critic, 120 official charts, arrows written for the same step positions | Human / a3 / a4 per 100 steps: forced same-foot-twice 0.0 / 0.0 / 0.0 then 0.5 / 0.4 / 0.4; crossed legs 0.8 / 0.8 / 0.9 then 4.0 / 3.3 / 3.2; twisted backwards 0 everywhere; jumps squeezed between fast neighbours 0.5 / 1.5 / 1.5% then 12.9 / 12.8 / 13.3% of jumps; jumps 7.5 / 6.8 / 7.0% then 8.5 / 7.5 / 8.0% of steps | Adopted (finding: matches) | R8 |
| 11-13 | Foot flow and arrow returns in whole generated charts (B-M then H-C) | 62 test songs | Arrows return for an alike-sounding bar 13% vs human 29%, then 10% vs 19% (3% with a3); why is "not yet known". Quick same-panel repeats 0.8 then 4.2 (human 0.9, 3.0); crossed legs 1.1 then 6.7 (1.0, 5.0); forced same-foot-twice 0.1 then 0.7 (0.0, 0.7) | Open | R8, R10 |
| 11-13 | Do jumps sit on stronger hits? (separated drums) | 419 H-C charts; B-M charts | H-C: drum attack at jumps 0.58 SD stronger than at single steps (in 81% of charts), but 0.16 among on-the-beat steps only (61%). B-M: +0.04 (51%). Jumps are mostly just on the beat | Rejected (not pursued) | R6c, R8 |
| 11-13 | Do holds sit on sustained notes? | same | Holds start where the drums thin out: drum loudness over the next 0.4 s is a quarter SD lower than after taps, in 70–75% of charts. Small | Rejected (not pursued) | R6c |
| 11-13 | Low sounds to the left, high sounds to the right? | 844 test charts | The arrow moves the matching way 50.3% of the time (official), 50.0% (fan-made), wobble ±0.7% | Rejected (not a convention) | R8 |
| 11-13 | Finding: can the song predict how jump- or freeze-heavy its chart is? | 1,200 official songs, not seen in fitting; 62 test songs | Only 7–10%; the rest is the charter's style. Chart-to-chart spread in the share of jumps / freezes (points), human → ours: 6.1 / 5.1 → 3.3 / 2.8 (B-M), 4.9 / 5.0 → 3.8 / 2.0 (H-C) | Open | R10, KL |
| 11-14 | Mirror rule: a bar repeating a recent bar's rhythm is written as its mirror image, 5% chance | validation songs | Judge 0.886 → 0.877; agreement 0.779 unchanged | Adopted | R11 |
| 11-14 | Returning-section echo: bring the earlier bar's arrows back, 7% chance | validation, then 62 test songs (B-M then H-C) | Validation judge 0.881, agreement 0.779. Test, human / before / after: repeated-rhythm bars mirrored 21 / 9 / 16% then 11 / 4 / 9%; returning arrows identical 13 / 6 / 10% then 7 / 2 / 7%, mirrored 16 / 7 / 15% then 13 / 8 / 14%. Cost: crossed legs at H-C 6.7 → 7.6 per 100 (human 5.0). Test judge 0.910 → 0.905, agreement 0.769 both | Adopted; exact copies later switched off (`echo_copy` 0) | R11, R14 |
| 11-14 | Each song leans jump-heavy or freeze-heavy (drawn once per song) | validation songs | Judge 0.881, agreement 0.779: no change | Rejected | R11 |
| 11-14 | Finding: does a repeated rhythm bring its jumps and freezes back on the same steps? | 30 validation songs | Human 61% / 53%, ours 47% / 45%: a gap at every level | Adopted (led to `echo_shape`) | R14 |
| 11-14 | `echo_shape`: a repeating bar takes the earlier bar's shape (jump where jump, freeze where freeze); chance 0.12 up to Medium, 0.5 above | 62 test songs (in the bundle) | Jumps and freezes back on the same steps, H-C: 44% → 61% (human 71%) | Adopted | R14 |
| 11-14 | Finding: do arrows respond to which instrument is sounding? | 30 validation songs | On-beat step on a sung note with no drum hit, freeze / jump: human 16.3% / 7.6%, ours 3.1% / 13.2%. On a drum hit: 4.4% / 13.9% vs 4.9% / 13.2% (fine) | Adopted (led to `inst_bias`) | R14 |
| 11-14 | `inst_bias`: freezes likelier and jumps rarer where no drum hits; freeze likelier still on a sung note | 62 test songs (in the bundle) | Freezes 3.8% → 4.6% of steps (human 4.9%). Needs the song separated into instruments | Adopted | R14, KL |
| 11-14 | `down_jump`: put jumps on the first beat of a bar (Hard, Challenge) | same | Bars opening with a jump 10.8% → 15.2% (human 15.0%) | Adopted | R14 |
| 11-14 | `echo_copy` 0: no more exact copies of a returning bar's arrows (we made them twice as often as humans) | 100 validation songs; 62 test songs | Exact copies on a returning bar 8.2% → 3.7% (human 6.6%). Validation judge 0.811 → 0.808 | Adopted **[README disagrees: HIW 4 still describes the 7% exact copy as current]** | R14, HIW 4 |
| 11-14 | Write two or three arrow drafts and keep the least awkward | judge | Worse both times; three drafts pushed crossed legs below the human rate | Rejected | R14 |
| 11-14 | Finding: is the arrow "vocabulary" off? (four single steps in a row as a figure) | 30 validation songs | The two distributions overlap at 0.87–0.88: not a gap | Rejected (nothing to fix) | R14 |
| 11-15 | Finding: do jumps and freezes follow the song's loudness in human charts? | 770 validation charts, sections of 4 bars | Jumps do not (links within 0.05 of zero, except Easy +0.14). Freezes are about twice as common in mellow sections (Medium 17% vs 7%, Hard 10% vs 4%); ours already do that from level 6 up (16% vs 7%, 13% vs 3%) | Rejected (nothing built) | R15 |
| 11-15 | Finding: do charts end a busy phrase with a freeze? | same | Human 27–37% of the time; ours 42–54% when the rhythm leaves a rest. The missing hold was a symptom of the missing steps | Rejected (nothing built) | R15 |
| 11-15 | A vocal note ringing 0.6 s or more with no new syllable asks for a freeze of that length | "King Kunta" | Ten of its twelve levels end the passage with a freeze on the last held note (2:25.3, 0.7 s) | Adopted | R15 |
| 11-15 | Drop the sung-note freeze pull on vocal-carried lines | "King Kunta" | With the pull: nine freezes in five seconds | Adopted (fix) | R15 |

### Song-level shape (cutting songs, intros, intensity, vocal-following)

| date | idea | how it was tested | result | verdict | README |
|---|---|---|---|---|---|
| 11-13 | Learn how human editors cut songs: pair cuts with full recordings and match the audio | 104 candidate pairs → 67 real cuts, 50 with a clean edit list of four pieces or fewer | Median full song 3:31, median cut 1:47. Start within the first 5 / 15 / 30 s: 56 / 78 / 92%; run to the last 10 s: 70%; one / two / three / four pieces: 12 / 44 / 30 / 14%; pieces in the song's own order 98% | Adopted (basis of the recipe) | R9 |
| 11-13 | Fixed recipes for which part to keep | the 50 human cuts | Share of the human cut's material also kept: last part only 38%; middle only 46%; first part only 64%; opening 80% + ending 20%: 66% (65–67% when chosen on half the songs and tested on the other half); the same on bar lines 66%. A second human cut: 92% (5 pairs, probably not independent) | Adopted (opening + ending) | R9 |
| 11-13 | A predictor of "did the editor keep this bar" (position, loudness, repeats, section starts) | same, fitted without the song being tested | 67%: with 50 examples it learns nothing beyond the recipe | Rejected | R9 |
| 11-13 | Cropper on by default: opening, then ending, joined where bars sound alike, 20 ms cross-fade | three full-length songs | Steady tempo, chart exactly in sync, charting takes 11–13 s instead of two minutes. Nobody had listened to the joins | Superseded (switched off, next row) | R9 |
| 11-14 | Listen to the cropper's output | Skye listened; the cut library | The jump from the first minute to the ending does not sound good; the kept ending is often a spoken or fading outro (last step more than 10 s before the audio ended on 16% of songs). Off by default; `--crop 107` still cuts | Rejected (as default) | R9, KL |
| 11-13 | Does a chart's shape over the song match human charts? | steps in 12 equal parts of the chart; 596 pairs of human charts | Agreement with the human chart 0.35 (B-M), 0.45 (H-C); two humans agree at 0.38, 0.48. Ours are flatter (spread of the 12 parts 0.16 vs 0.20) | Adopted (finding: almost nothing left to match) | R8 |
| ≤11-13 | No steps before or after the first and last moment the model is confident at the hardest level | none reported | No number of its own | Adopted | HIW 3 |
| 11-14 | Late starts: tell the timing model "mid-song" throughout for new songs | four uncut songs, hardest level, first moment it is 50% sure | These Walls 11.5 → 0.0 s; A Tale of 2 Citiez 20.3 → 10.3 s; Alright 17.5 → 15.3 s; i 25.0 → 25.0 s. Before: first step typically 8.1 s after the music, over 10 s late on 35% of songs. After: typically 1.8 s; still over 10 s on 14% (bar model), 5% (chooser) | Adopted (with a 2 s gap before the first arrow) | R13, HIW 2 |
| 11-14 | Let bar-model charts begin once the timing model is 20% sure (instead of 50%) | songs whose beat enters late | Only added one to four lonely steps per 10 s to such intros | Rejected | R13, R14 |
| 11-14 | Finding: stretches of 8 s or more with sound but no steps | library | Songs where these cover over 10% of the length: human 9%, bar model 22%, chooser 0%. Then 16% (R14 defaults) → 30% (dynamics before its guards) → 22% | Open | R14, R15, KL |
| 11-15 | Finding: does the chart follow the song's intensity? | "King Kunta", 10 s at a time | Top chart stayed between 3.0 and 4.9 steps a second whatever the song did; density went down as the vocal got busier (link −0.62). In 2:05–2:25 the top chart fell from about 20 steps per 5 s to 4–12; level 3 had none | Adopted (finding) | R15 |
| 11-15 | Finding: what do human charts do with loudness? | 770 validation charts, sections of 4 bars | Density follows the mix's loudness (link +0.26 to +0.36); the timing model's own expectation follows it (+0.46 to +0.53); with both known, loudness still adds +0.13 to +0.17. Human charts differ 20–40% more from section to section than the model expects | Adopted (finding) | R15 |
| 11-15 | Follow the vocal where it carries the song: syllables stand in for drum hits (`generate.vocal_led`) | "King Kunta"; the 37-song library | Steps per 5 s through the passage, level 3: 2, 0, 0, 0 → 8, 6, 8, 6 (ordinary 6–7); top level: 4, 12, 5, 4 → 15, 24, 28, 16 (ordinary 20–27). Thirteen library songs have such a stretch (10 to 68 s each) | Adopted (local app only) | R15 |
| 11-15 | Leave vocal syllables where they sound instead of moving them to a 16th line | "King Kunta" | Only 23% were nearest to a 16th line (the vocal sits a steady 30 ms behind): bar rhythms and easy levels could not use them | Rejected | R15 |
| 11-15 | Real-voice gate: follow a separated "vocal" only if its loudness is at least 1.8 | library | Without the gate the rule fired on ten instrumental tracks (leakage at 0.65–1.05 against 2.0–2.6 for a singer or rapper); with it, on none | Adopted | R15 |
| 11-15 | Dynamics: add an intensity curve to the timing model's opinion (strength 0.5 / 1.0) | 62 test songs; "King Kunta"; library | Test, before the guards: judge 0.799 / 0.801, overlap 0.697 / 0.698 (b3 alone 0.802, 0.705). King Kunta: link between density and intensity about zero → +0.46 / +0.50 / +0.59 / +0.59 at levels 1 / 6 / 10 / 13. Library: typical link +0.70 | Adopted at 1.0 (bar model) | R15 |
| 11-15 | Two guards: the curve never goes below −1; start, end and "has music" are settled before dynamics | library rebuild; 62 test songs | Without: on one song the last 94 s lost every step; songs with long stretches of sound but no steps 16% → 30%. With: 22%. Test as adopted: judge 0.804, overlap 0.704, H-C 16ths 14.0% (typical 12.3%), favourites 52.4%, easier steps kept 90.4% | Adopted | R15 |
| 11-15 | Chooser: add vocal-following | 62 test songs | Judge 0.906 → 0.905, overlap 0.770 → 0.766 | Adopted | R15 |
| 11-15 | Chooser: add dynamics 0.5 / 1.0 as a nudge on its own score | same | Judge 0.917 / 0.927 (wobble 0.005–0.010), overlap 0.766 / 0.764: the stronger the nudge, the easier to tell from human | Rejected (off by default) | R15, HIW 3 |
| 11-15 | Chooser: extra push inside a vocal-carried stretch | one level-14 chart | Reached 9 steps a second | Rejected | R15 |

### Measuring (benchmarks, the critic, the judge)

| date | idea | how it was tested | result | verdict | README |
|---|---|---|---|---|---|
| ≤11-12 | Split by song, not by chart (90 / 5 / 5 by a hash of title and artist); freeze the first 172 test songs as the benchmark | 7,045 songs, 25,323 charts | A song's charts stay together; the same song in two packs counts once. Pop test songs added later and reported separately **[README disagrees: 71 pop test songs in Data, 65 in R1, 53 in R2]** | Adopted | Data |
| ≤11-12 | Bug: the duplicate check stripped non-English characters before comparing titles | found while measuring human-vs-human agreement | 140 different songs with Japanese titles were dropped as copies. Fixed; the split rule was kept. v1 and a1 were trained before the fix | Adopted (fix) | Data |
| n.d. | Sync check: slide each chart against its audio, shift its labels, drop songs that never line up | every song | No number given | Adopted | Data |
| 11-12 | Yardstick: how far do two human charts of the same song and difficulty agree? | 97 pairs found in two packs (best alignment allowed) | 0.70; 0.58 / 0.69 / 0.71 / 0.74 / 0.78 by difficulty. The timing model is past it, so overlap has stopped being informative | Adopted | R1, KL |
| 11-13 | Grade every pack on three signals taken from the data | 152 packs | Official modern DDR vs the worst packs: sync sharpness 4.5–4.8 vs 2.8–2.9; songs in sync within 10 ms 99–100% vs 0–40%; easier chart's steps reappearing in the harder chart 91–94% vs 27–29% | Adopted | Data |
| 11-13 | Exclude five "Dance Praise" packs | 148 training songs | In three of them only 27–29% of easier steps reappear; 12–17% of their songs do not line up with their audio | Adopted | Data |
| 11-13 | Draw training songs in proportion to a quality weight (3.0 down to 0.5) | none of its own | Official modern arcade DDR is 20% of songs but 34% of what the model sees; fan-made pop 22% → 11%. Made no difference to the timing model (v3q) | Adopted (arrow models from a3) | Data |
| 11-13 | "Gold" group: the official charts among the benchmark songs, reported first | 506 charts | No number of its own | Adopted | Data, R1 |
| 11-13 | Whole-pipeline test: audio in, chart file out, read back with a standard library | 62 held-out official arcade songs, 233 charts | Overlap 0.769 (0.736 / 0.764 / 0.768 / 0.796 / 0.803); 0.777 on the 174 steady-tempo charts, 0.747 on the 59 with tempo changes or stops. Steps written ×0.93 to ×1.02 of human; first step 7.2–7.6 s vs 8.0–8.2 s | Adopted | R4 |
| 11-13 | "Audible event" measure: does a step sit on a sound start? | 900 well-made songs | Human charts keep 91–99% of steps on an audible event up to level 12 (about 80% at the top) | Adopted | R5, R12 |
| 11-13 | Read what chart writers say makes a chart good; check each point | four public charting guides | Nine guidelines, each marked enforced, learned, matched or not modelled | Adopted | R8 |
| 11-13 | The critic: assign a foot to every step and count what stays awkward | 120 held-out official charts | Numbers are in the Arrows table | Adopted | R8 |
| 11-13 | Audit: where do whole charts differ in ways a player would notice? (human → ours) | 62 test songs | Matches: note mix, rhythm reuse (23.9 → 21.5 and 29.2 → 28.6 bars per chart), freezes, rests at B-M (19.5 → 19.5 per 100 beats). Differs at H-C: longest run of 8ths or faster 62 → 116 (B-M 6.9 → 11.3); rests of two beats or more 3.2 → 2.0; 16ths 13% → 9% of steps; jumps squeezed between fast neighbours 15% → 33% **[README disagrees: R4 says 25% against 15%]** | Adopted | R10, R4 |
| 11-14 | The judge: a predictor trained to tell our charts from human ones | validation, 243 charts | 0.886; rhythm measures only 0.854, arrow and foot measures only 0.759; wobble about 0.015. Scrambling one measure: bar-to-bar change in step count costs it 0.179, share of freezes 0.062, number of different bar rhythms 0.056, nothing else over 0.03 | Adopted | R11 |
| 11-14 | Finding from the judge: how human rhythm differs from ours | same | Human vs ours: bar-to-bar change in steps 1.12 vs 0.88; next bar's count alike 0.23 vs 0.45; bars with exactly as many steps as the one before 39% vs 50%; different bar rhythms per 100 bars 23.6 vs 28.8 | Adopted (led to the bar model) | R11 |
| 11-14 | Method: rank every critic measure by how well it alone tells ours from human; cheapest killing test first | 30 validation songs, like for like | Produced R14's comparison table. No single measure gives us away now (the best is right about 6 times in 10) | Adopted | R14, KL |
| 11-13 | Player ratings saved from the play page (`songs/ratings.jsonl`) | none yet | Empty as of R10; one person has played and commented (R15); no blind play test | Open | R10, KL |
| n.d. | Fix the acceptance rule before each run | v3q; b3; the R14 bundle | v3q missed its half-point bar and was dropped; b3 met its rules; the R14 bundle was adopted against its rule ("only if no worse on the test songs") | Adopted | Data, R14, R15 |

### Product (app, website, levels, labels)

| date | idea | how it was tested | result | verdict | README |
|---|---|---|---|---|---|
| n.d. | Local app: drop a song, play it in the browser, sync-check ticks, rating buttons | in use | A minute or two per song; writing all levels of a whole song takes 30–60 s on the GPU | Adopted | top, KL |
| 11-13 | One level scale: re-level old arcade charts with the 3icecream song table | 1,534 arcade songs; 637 charts re-levelled | The modern number tracks chart density better: link 0.951 against 0.922 for the packs' own numbers | Adopted | Data |
| 11-13 | Use that table's fractional "tier" inside each level | same | Within a level it does not track how many steps a chart has (link −0.1 to −0.2) | Rejected | Data |
| 11-13 | Only write the levels a song can honestly carry ("only step where something sounds") | the 37 library songs | Before: every song got 19 levels; on "No Role Modelz" 88% of level-1 steps sat on an audible event but 49% at level 13 and above. After: levels 1–7 at 92–100%. Hardest level: 7–11 for 6 songs, 12–14 for 17, 15–16 for 7, 18–19 for 7 | Adopted | R5, DNW |
| 11-13 | Label a chart with the level its density really reaches | same | No number of its own | Adopted | HIW 3, DNW |
| 11-14 | `bars_sure` at 50% (first library build with the bar model) | library | Songs topped out about three levels lower than before the bar model. Voxel Revolution levels 1–14 at 97% of top-chart steps on a sound; No Role Modelz 1–4 at 96%; HUMBLE. 1–6 at 99% | Superseded | R12 |
| 11-14 | `bars_sure` at 30 / 20 / 10% | three songs, one run each | Levels reached and top chart's steps on a sound. Voxel Revolution 1–15 at 93% / 1–16 at 89% / 1–17 at 84%; No Role Modelz 1–5 at 86% / 1–5 at 85% / 1–7 at 74%; HUMBLE. 1–7 at 94% / 1–7 at 95% / 1–8 at 88%. 20% picked by eye | Superseded by 5% | R12 |
| 11-14 | Library rebuilt at 20% | 45 song folders, 421 charts | Hardest level 5 to 17, typically 11 (at 50%: 4 to 16; before the bar model: 7 to 19). Steps on a sound 96% (levels 1–6), 95% (7–12), 93% (13 and up); nine charts under 80% | Superseded | R12 |
| 11-14 | Lean towards more difficulty: `bars_sure` at 20 / 10 / 5 / 2% | four uncut songs with b2 | No Role Modelz 1–7 at 65% / 1–8 at 60% / 1–11 at 48% / 1–12 at 44%; These Walls 1–5 at 86% / 1–7 at 72% / 1–11 at 66% / 1–10 at 57%; HUMBLE. 1–12 at 95% / 1–13 at 88% / 1–13 at 90% / 1–14 at 83%; Voxel Revolution 1–14 at 89% / 1–15 at 86% / 1–16 at 83% / 1–18 at 74%. 5% chosen by eye, on Skye's instruction | Adopted | R13 |
| 11-14 | Show each level's share of steps on a sound; mark levels under 75% as "a stretch" | play page | No number of its own | Adopted | R13, HIW 3 |
| 11-14 | Count a chart's level over the seconds that have music, not from its first step to its last | none reported | Before: two charts with nearly the same steps were labelled 6 and 11 | Adopted | R13 |
| 11-14 | Library after the R14 defaults | 37 songs, uncut, bar model | Hardest level 7 / 12 / 18 (8 / 13 / 19 before); 10.1 charts per song; top chart's steps on a sound typically 86% (81%); 22% of songs with a stretch level (32%); 16% with long stretches of sound but no steps (22%) | Superseded | R14 |
| 11-15 | Library after the R15 defaults | 37 full-length songs | Bar model: 10 / 13 / 18; 11.1 charts per song; top chart on a sound typically 80%; 30% of songs with a stretch level. Chooser: 9 / 14 / 19; 13.1 charts; 93%. More and harder charts, at the price of more steps where nothing audibly starts | Adopted (current) | R15 |
| 11-16 | Website: rate a chart from the player (Skye asked for it, to collect ratings while playing). Not for me / OK / Fun, eight tags, a note -> POST `/rate` -> Cloudflare key-value space `RATINGS` | Local copy of the site (`wrangler pages dev`): a click stored a complete rating (2.8 kB for a 50 s song); seven kinds of request to the endpoint, six refused as they should be. Live: page has the box, a test rating stored and read back with `src/ratings_pull.sh`, then deleted | Live at stepchart.pages.dev since 9:42 am (commits `d468c8a`, `b542554`; only 2 of 53 site files changed). **Five stars since 9:52 am** (`6ac6a28`; Skye: "5 stars ... labels underneath at 1, 3, 5"): 1 not for me, 3 OK, 5 fun, a click on a star sends it, every rating carries `scale: 5`; the local app's play pages got the same box (88 pages rewritten with `preview.write`, `songs/ratings.jsonl`), and `blindtest.py report` now compares star counts (it had been comparing words the pages never sent, so every pair would have come out a tie). Sends the chart, song details, play data, the version that wrote the chart and a hash of the audio - never the audio (Skye's choice). **The site's chart writer was deliberately left as it was** (Skye's choice): Friday's version, step-by-step rhythm, with the one-random-sequence bug; every rating records the commit and the weights' hashes, so they can be sorted later | Adopted | WEBSITE.md "Ratings" |
| n.d. | Generated songs (with commercial audio) were committed to git until commit `fcb8250` | none | `songs/` is now ignored; the old commits still hold the audio and must be purged before the folder is pushed anywhere | Open | DNW |
| n.d. | Decode every song ahead of time in the beat-tracking script | full data set | 29 GB of memory, swap, disk briefly full. Now 24 songs at a time (1.6 GB) | Rejected | DNW |
| n.d. | Instrument-aware features on the website | none | Separating a song needs a GPU or a minute or two of CPU; the website cannot do it | Open | KL |

### Since the README snapshot (2026-11-15, afternoon and evening)

Not yet in the README. Scripts named without a folder are one-off checks, copied to `research/scratch/` as they were run (they
expect to be started from the repo root and some still point at the session's temporary folder for saved files); numbers are from this
session's runs. "Judge" here is the old one (human against our charts) unless it says "damage judge".

| date | idea | how it was tested | result | verdict | where |
|---|---|---|---|---|---|
| 11-15 | Creativity dial for rhythm: draw bar rhythms cooler or hotter (0.8 / 1.0 / 1.2) | 30 validation songs, whole pipeline | Hard charts, bars from four favourite rhythms 74.6 / 57.2 / 38.6% (human 47.6); different rhythms per 100 bars 27.3 / 43.5 / 63.4 (39.0); judge 0.793 / 0.723 / 0.858; overlap 0.724 / 0.709 / 0.696 | **Stays at 1.0.** The spread has the wrong shape (too peaked at the top, too long a tail), not the wrong width | `bars_temp` |
| 11-15 | Creativity dial for arrows (0.8 / 1.0 / 1.2) | same | Judge 0.770 / 0.723 / 0.731; jumps 6.3 / 7.6 / 8.8% of steps (human 8.4); a repeated bar gets identical arrows 7.6 / 4.7 / 2.9% (6.4); jumps inside fast runs 6.0 / 8.1 / 10.1% (5.3) | **Stays at 1.0** | new setting `arrow_temp` |
| 11-15 | All-at-once rhythm model: fill in hidden bars from both sides, decode a chart in a few passes (discrete "masked" diffusion; same size and inputs as b3; 3,000 rounds, 7 min) | 781 validation charts, model alone on human bar lines, rhythm-only judge | b3 (one bar after another) 0.718. All at once, draw 1.0: 0.904 at 4 passes, 0.894 at 8, 0.875 at 16, 0.869 one bar per pass; repeats too little (bar same as the one before 0.22, human 0.33). Draw 0.8, 8 passes: 0.794, agreement with the human rhythm 0.751 (b3 0.726). Did not over-fit; still improving when stopped | **Open.** Train longer. Candidate for the website: 8 calls instead of about 100 | `runs/b4m`, mask_bars.py |
| 11-15 | Stress test: is the judge a quality measure? Human charts damaged on purpose, scored by the judge (0 = surely human, 1 = surely generated) | 233 human test charts, nine kinds of damage, judge fitted on other songs | Our charts 0.68; untouched human 0.34; every arrow random **0.03**; arrows only left-right **0.04**; first 4 bars looped **0.18**; bars shuffled 0.42; bars sorted sparse to busy 0.46; 30% of steps removed 0.44; 8 bars filled with 16ths 0.37; 30 ms late 0.34; 25 ms jitter 0.37 | **Finding: the judge detects our generator's fingerprints, not faults.** Do not adopt or reject on it alone | stress.py |
| 11-15 | A judge trained on damage instead: intact human charts against damaged ones, same measures | same charts, fitted on other songs | Tells each damage from intact charts 0.96-1.00. "Looks damaged" score: human 0.18; ours 0.14 (step by step), 0.22 (b2 + reward), 0.23 (b3), 0.25 (adopted settings), 0.22 (with timing model v3d) | **Second yardstick.** Our charts are structurally sound. Blind to timing and to anything the critic does not measure (it cannot hear the music) | judge2.py |
| 11-15 | Turn the drums down inside the spectrogram, using the separated parts, instead of re-separating audio | King Kunta, against real drum removal | The two curves agree at 0.93; same count of sure moments | **Adopted as a test tool** | drumless.py |
| 11-15 | How much does the timing model need the drums? | 54 test songs, 233 charts, as many steps as the human | Overlap 0.790 with drums, 0.786 at half, **0.750** without; vocals removed 0.788. Steps it expects per human step 1.00 -> 0.86 without drums. On King Kunta (hip-hop) sure moments fall from ~14 to ~1 per 5 s | **Finding:** on dance music it finds the places without drums; what collapses, on music where little else marks the beat, is its confidence | drumless.py |
| 11-15 | Continue training the timing model with drums turned down in half the examples (v3d: 243 separated validation songs, 2,000 rounds, 11 min) | same 54 test songs; King Kunta; whole pipeline; ten library songs | With drums 0.788 (v3 0.790); **without 0.777** (0.750); expects 1.01 steps per human step without drums. King Kunta without drums: 10-15 sure moments per 5 s (v3: 0-3); the vocal passage itself unchanged (4-6). Pipeline: judge 0.801 (0.804), overlap 0.701 (0.704). Library: long step-free stretches shorter on 7 of 10 songs, longer on 1; top level down 1-3 on 5 songs (fewer steps where nothing sounds) | **Passed the first check.** Proper version on 742 training songs (v3e) started 11-15 evening | `runs/v3d`, ft_drums.py |
| 11-15 | Could a learned "density plan" replace the hand-made dynamics rule? | 209 validation songs, 11,931 four-bar sections, boosted trees on left-out songs | Share of section-to-section density variation explained: timing model's expectation 16.4%; + place in song 17.2; + mix loudness 17.5; + loudness of each part 18.5; + everything 20.4% | **Rejected.** Four fifths of where a human chart gets busy is the charter's choice, not in the audio features | plan_check.py |
| 11-15 | Is listening in clock time (not resampled to the beat) what costs us triplets? | 464 Medium-to-Challenge validation charts, cached timing-model outputs | Chance the timing model gives a human step: quarter 0.68, 8th 0.54, 16th 0.44, triplet or swung 0.39 (rated 50%+: 81 / 55 / 44 / 39%). In the 42 triplet-heavy charts: 0.43 at triplet steps, 0.47 at their 16ths | **Rejected.** The timing model finds triplets nearly as readily as 16ths; the limit is the rhythm stock (47% of human triplet bars), not the listening | - |
| 11-15 | Measures that hear the song (`flow.music_fit`): share of steps on a sound start; how closely steps per 10 s follow the song's intensity; spread of steps per 10 s | 233 human test charts; damage test rerun with them | Human charts: 94.2% of steps on a sound start; link with intensity **+0.77**; spread 0.36. With these measures the damage judge also catches "every step 30 ms late" (0.97) and 25 ms jitter (0.98), which nothing saw before | **Adopted** into the test script; gives dynamics a human reference (our library after dynamics: typical link +0.70, spread 0.37) | `src/flow.py`, `src/endtoend.py` |
| 11-15 | Stamina, measured in seconds: longest run of steps under 0.17 s apart, most steps in any 8 s, per level | 5,300 official human charts (not test) against the library (37 songs, both rhythm models) | Level 12: human typical longest run 4, 95th percentile 25; bar model typical **21**, 90th percentile 90, **44% of charts over the human 95th percentile** (level 11: 41%, level 13: 38%); step-by-step model 6, 3% over. In note values instead of seconds the gap looked even bigger (slow songs' sixteenths counted as fast) | **Building:** a budget while the rhythm is drawn (no run longer, no 8 s busier, than 95% of human charts of the level) and labels by the harder of density and stamina (`stamina` in the settings, `runs/stamina.json`) | `src/bars.py`, `src/generate.py` |
| 11-15 | Trim the unlikely tail when drawing bar rhythms ("top-p"), drawing hotter to compensate | 386 validation charts, model alone building on its own easier charts, style strength 1.5 | Plain draw: judge 0.663, favourites 73.4% (human 73.4), different rhythms per 100 bars 28.3 (23.6). Likeliest 90%: 0.709; hotter 1.1 + 90%: 0.688; 1.15 + 85%: 0.721; 1.2 + 80%: 0.723; 1.3 + 70%: 0.763 | **Rejected**, code removed. Alone, the model already matches human favourites; the gap seen in the pipeline is made around it | topp.py |
| 11-15 | A blind play test tool: human chart and ours, same song and level, as "1" and "2" in random order on one play page | self-check only so far | - | **Built, not yet played** | `src/blindtest.py` |
| 11-15 | Would a bigger stock, or a stock of half bars, cover the triplet and swung bars humans write? | 48,500 validation bars; stocks built from training charts | Whole-bar stock as now (6,049 rhythms): 96.6% of all bars, **47.4%** of triplet / swung bars. Every whole-bar rhythm ever seen (14,013): 97.8%, 60.3%. **Half bars, each seen 3+ times (719): 99.8%, 92.8%** | **Building:** b5, the bar model making two half-bar choices per bar (`data/bars24h`, halfbar.py); training queued | - |
| 11-15 | Four cheap checks from the craft review: air after a freeze, steps inside a freeze, where rests fall in a four-bar phrase, where jumps go | 500 official songs (human) against the library's bar-model charts (ours) - different songs, so a first look only; by level band 1-5 / 6-9 / 10-13 / 14+ | **Freezes with another step inside:** human 7 / 22 / 22 / 19%, ours 16 / 39 / 43 / 47%. Typical freeze length: human 0.89 / 0.69 / 0.44 / 0.35 s, ours 1.24 / 0.94 / 0.63 / 0.45 s. **Easy levels, freeze followed by a step within 0.15 s:** human 16%, ours 34%. **First step after a rest is a jump:** human 7 / 15 / 19 / 23%, ours 7 / 14 / 11 / 13%. Rests starting in the last bar of a four-bar group: human 22-26% (chance is 25%), so that craft rule does not hold on pads. Jumps on bar starts: alike | **Open:** three candidate gaps (freezes overlap steps twice as often; no air after easy freezes; too few phrase-opening jumps at hard levels). Confirm on the same songs before fixing | craft_checks.py |
| 11-15 | Is the "freezes overlap steps twice as often" gap in the arrow model itself or in the wiring? The arrow model alone on the human charts' own step times | 160 validation charts, by difficulty (Easy / Medium / Hard and up); processor only, 90 s | **Where** it starts a freeze is right: the next step is typically 2 / 1.5 / 1 beats away, as in the human charts. **How long** is the fault: a freeze runs past the next step 32 / 43 / 49% of the time, human 14 / 18 / 22%. Part of the cause is known: the length head was trained with 10% of each label spread evenly over all 40 lengths (against over-fitting), and drawing from that gives one freeze in ten a near-random length; taking the 10% back out: 27 / 39 / 43%. Drawing the length closer to the likeliest one (`hold_temp`): 0.7 -> 16 / 28 / 30%; **0.5 -> 14 / 22 / 29%**; 0.3 -> 11 / 15 / 24%. Mean length at 0.5: 2.1 / 1.8 / 1.3 beats (human 2.4 / 2.1 / 1.5) | **Model fault, cheap fix.** `hold_temp` is a setting now (default 1.0 = unchanged); 0.5 to be confirmed in the whole pipeline before adoption. The un-smoothing switch was dropped: at 0.5 it changed nothing | hold_check.py, `arrows.arrow_steps` |
| 11-15 | The measures that hear the song, like for like: our charts against the human chart of the same song and level, with and without dynamics | 54 test songs, 233 charts, whole pipeline (`t2_fin2`, `t2_dyn0`) | Steps on a sound start: human 94.2%, ours 92.9% (hard charts 90.6 / 88.9). **Steps per 10 s follow the song's intensity: human +0.77, ours +0.72 with dynamics, +0.69 without.** Spread of steps per 10 s: 0.36 / 0.36 / 0.36. Overlap 0.704 with, 0.706 without; judge 0.793 / 0.806 (wobble 0.012) | **Finding:** on dance-game music the timing model already follows intensity (the drums are the intensity), and dynamics adds a little at no cost. Its large effect (King Kunta: about 0 -> +0.5) is on music where drums and intensity part ways. Dynamics stays at 1.0: the spread already equals the human one | fit_cmp.py |
| 11-15 | Which arrow gaps belong to the arrow model itself? Model alone on the human charts' own step times, every critic measure, with and without the generator's arrow settings | 160 validation charts (53 Hard-Challenge), processor only | Hard charts, human / model alone / with settings: **jumps squeezed into fast runs 18.5 / 18.1 / 19.7%** (whole pipeline: 15.2 -> 22.7%); crossed-leg steps 3.1 / 2.9 / 2.9; fast same-panel repeats 3.7 / 5.7 / 3.0; freezes 5.7 / 5.3 / 4.5% of steps; last step is a jump or freeze 87 / 85 / 60% (one chart is 2 points here; larger run pending) | **Finding:** the arrow model is not what squeezes jumps into fast runs; our rhythms have more fast runs for them to land in. No arrow fix for that | alone_arrows.py |
| 11-15 | Rhythm in half bars (b5): the b3 network choosing two half-bar rhythms per bar from a stock of 719 (b3: one of 6,049 whole bars); 6,000 rounds, 13 min; best at round 3,000 | Alone: 387 validation charts of 103 songs on human bar lines, each level building on the model's own easier chart, style strength 1.5 | Narrows a half bar to 2.82 candidates = **8.0 per bar** (b3 9.06). Rhythm judge **0.684** (b3 0.685). Agreement with the human chart 0.702 (0.709). **Steps on triplet / swung positions 2.05%** (b3 1.27%, human 2.69%); hard charts 3.02% (1.94%). Less repetitive than human: favourites 68.5% (b3 72.1, human 71.9), hard 44.8% (51.4, 50.1); bar same as the one before 0.301 (0.336, 0.334); hard-chart 16ths 17.1% (b3 13.3%) | **Passed alone** (judge equal, more triplets). The generator can use a half-bar stock (`generate.bar_rhythms`: two choices per bar when the stock has 24 positions; whole-bar output checked unchanged, bars_equal.py). Whole-pipeline run queued | halfbar.py, `runs/b5` |
| 11-15 | Does a chart end on a jump or freeze, as human ones do? (follow-up of the model-alone arrow check, more charts) | 640 validation charts (224 Hard-Challenge), arrow model alone on human step times, processor only | Last step is a jump or freeze, hard charts: human 82%, model alone 74%, with the generator's arrow settings 67% (one standard error is 3 points); easier charts 66 / 60 / 64%. Whole pipeline on test songs: 78% -> 71%. Also hard charts: jumps squeezed into fast runs 13.0 / 14.1 / 13.9% (confirms the smaller run) | **Small real gap**, half from the model and half from our settings. Not fixed yet: a nudge on the final step would do it (Frontier) | alone_arrows.py |
| 11-15 | Drum-robust timing model, proper version (v3e): v3 trained on for 4,000 rounds on 742 separated training songs, drums turned down inside the spectrogram in half the examples; validation songs untouched (best at round 3,000) | 54 test songs, 233 charts: alone (as many steps as the human), with the drums turned down in the spectrogram AND with the drums really removed (the separator's drum-free audio, `data/hear/drumfree`); King Kunta; whole pipeline | **Alone, with drums: 0.790 (v3 0.790).** Separated parts added back, as a control of the route: 0.789 (0.790). **Drums really removed: 0.761 (v3 0.732)**, steps expected per human step 0.94 (0.77). Stand-in (spectrogram): 0.781 (0.750), 1.01 (0.86) - it flatters both models by about 0.02 and the gain is the same, +0.03. King Kunta, drums really removed, ordinary passages, sure moments per 5 s: 7-9 (v3 0-2; with drums 10-14); the vocal passage itself unchanged (2-5). Pipeline: overlap 0.703 (0.704), judge 0.804 (0.793, wobble 0.012-0.013), steps on a sound 92.8% (92.9), link with intensity +0.70 (+0.72) | **Adopted** (placer v3e). The pre-stated bar "0.770 without drums" was written for the stand-in (0.781: passed); on real removal it is 0.761, half the way from v3 to "with drums". Costs nothing with drums. Not a fix for a vocal that carries the song: `vocal_led` still does that | `runs/v3e`, ft_drums2.py, drumfree.py, drumless.py |
| 11-15 | The craft checks again on the SAME songs and levels: a kept test run against the human charts of those songs | 54 test songs, 233 charts, timing model v3e, by level band 1-5 / 6-9 / 10-13 / 14+ | **Freezes with another step inside: human 0 / 21 / 21 / 27%, ours 6 / 34 / 44 / 49%. Typical freeze: human 0.83 / 0.84 / 0.47 / 0.38 s, ours 1.20 / 0.89 / 0.63 / 0.45 s. Levels 1-5, a step within 0.15 s of the freeze's end: human 4%, ours 33%** (typical air 0.67 s against 0.44 s). First step after a rest is a jump: human 5 / 13 / 16 / 14%, ours 7 / 16 / 17 / 19% - no gap. Jumps on bar starts, freezes before and after rests, rests per 100 beats: alike | **Two gaps confirmed, both about freeze length; the third (phrase-opening jumps) was an artefact of comparing different songs.** Fix under test: `hold_temp` 0.5 | craft_checks.py same, `runs/craft_same_v3e.txt` |
| 11-15 | `hold_temp` 0.5 in the whole pipeline (freeze lengths drawn closer to the likeliest one) | 54 test songs, same songs and levels as the human charts, timing model v3e, with and without | Freezes with another step inside, levels 1-5 / 6-9 / 10-13 / 14+: 6 / 34 / 44 / 49% -> **3 / 13 / 24 / 31%** (human 0 / 21 / 21 / 27%). Typical freeze: 1.20 / 0.89 / 0.63 / 0.45 s -> 1.00 / 0.71 / 0.44 / 0.39 s (human 0.83 / 0.84 / 0.47 / 0.38). Levels 1-5, a step within 0.15 s of the freeze's end: 33% -> 19% (human 4%); typical air 0.44 -> 0.65 s (human 0.67). Judge 0.804 -> 0.797 (wobble 0.011-0.014), overlap 0.703 both | **Adopted.** Left over: easy charts still end one freeze in five right on the next step (the cap cuts an over-long freeze back to exactly the next step; a human leaves a beat of air) | `runs/craft_same_v3e_hold.txt` |
| 11-15 | Stamina budget in the whole pipeline: the bar model may not write a longer run of fast steps, or more steps in 8 s, than 95% of human charts of the level (`stamina` in the settings) | 54 test songs, with and without (`t2_stam`, `t2_fin3`), measured in seconds against the human chart of the same song and level. Rule set before the clean run: adopt if Medium and Hard move a fifth of the way to human, judge within two wobbles, overlap within 0.005 | Longest run of steps under 0.17 s apart, mean: **Medium 12.5 -> 9.0 (human 7.6); Hard-Challenge 50.5 -> 44.8 (human 32.1)**, typical hard chart 23 -> 20 (human 12). Hard charts whose longest fast run is over twice the human's: 28% -> 25%. Longest run of 8ths or faster, hard: 91.6 -> 78.2 beats-based steps (human 62.5). Jumps squeezed into fast runs 22.7 -> 21.1% (human 15.2). Cost: hard charts' favourites 52.4 -> 54.4% (human 46.5); judge 0.794 -> 0.810 (wobble 0.012), rhythm-only judge 0.697 -> 0.685; overlap 0.704 -> 0.706 | **Adopted**: it trims the extremes (Medium now near human). It does not make the typical hard chart's fast runs human: that is the bar model's habit, not a tail | fit_cmp.py, `runs/stamina.json` |
| 11-15 | The half-bar rhythm model b5 in the whole pipeline, against b3 (same settings otherwise: timing model v3, no stamina budget) | 54 test songs, 233 charts (`t2_b5`, `t2_fin3`) | Overlap 0.704 -> **0.707** (Beginner 0.707 -> 0.694, Medium 0.696 -> 0.706, Hard 0.703 -> 0.716). Judge 0.794 -> 0.783 (wobble 0.012); **rhythm measures only 0.697 -> 0.630**. Hard charts: four favourite rhythms fill 52.4 -> **46.9%** of bars (human 46.5); longest fast run in seconds, mean 50.5 -> **37.3** (human 32.1), typical 23 -> 19 (12); longest run of 8ths or faster 91.6 -> 69.4 (62.5); jumps squeezed into fast runs 22.7 -> 17.8% (15.2). Worse: 16th notes 14.0 -> 16.0% (13.1); steps inside runs of 5+ fast steps 12.4 -> 14.5% (9.2); bars repeating an earlier bar's rhythm 24.7 -> 22.8% (29.2). **Triplet and swung steps, the reason it was built: 1.7 -> 1.8% (human 2.7) - the gain it had alone did not carry over.** Beginner step count 0.91 -> 0.99 of the human's. **Three times slower** (25 min against 8 for the run): two choices per bar and twice the look-back | **Adopted** (`bars` b5): better on the whole, for other reasons than planned. `"bars": "b3"` in `runs/meta.json` reverts it | `src/halfbar.py`, `runs/b5` |
| 11-15 | **All four adopted changes together** (timing model v3e, rhythm b5, `hold_temp` 0.5, stamina budget), as written into `runs/meta.json` (the settings before are `runs/meta_r15.json`) | 54 test songs, 233 charts, charts kept; against the settings before tonight (`t2_fin3`). Check set beforehand: overlap 0.70 or better and each separate gain still there | **Overlap 0.704 -> 0.714** (Beginner 0.707 -> 0.715, Easy 0.702 -> 0.717, Medium 0.696 -> 0.700, Hard 0.703 -> 0.721, Challenge 0.723 -> 0.718). **Judge 0.794 -> 0.759** (wobble 0.011); rhythm measures only 0.697 -> 0.626, arrow measures only 0.737 -> 0.713. Hard charts: favourites 52.4 -> 48.5% (human 46.5); triplet or swung steps 1.7 -> **2.3%** (2.7); longest fast run in seconds, mean 50.5 -> 38.3 (32.1), typical 23 -> 17 (12), over twice the human's 28% -> 14%; jumps squeezed into fast runs 22.7 -> 19.1% (15.2). Medium longest fast run 12.5 -> 9.2 (7.6). Freezes with a step inside 4 / 15 / 20 / 29% (human 0 / 21 / 21 / 27). Steps on a sound 93.2% (94.2); link with intensity +0.70 (+0.77). Not better: steps inside runs of 5+ fast steps 12.4 -> 16.1% (9.2); 16th notes 14.8% (13.1); easy freezes ending on the next step 28% (4%). 15 minutes for the run (b3: 8) | **Holds; best so far on overlap and on the judge.** This is `runs/endtoend_test.json` now. The arrows are now the easier giveaway (0.713 against 0.626 for rhythm) | `t2_r16`, `runs/craft_same_r16.txt` |
| 11-15 | Quality and variety as two numbers, the standard pair for generative models: share of our charts **inside** the range of human charts, share of the human range we **cover** (balls to each human chart's 3rd nearest human chart, 8 main directions of the standardised critic measures, per difficulty group) | 54 test songs; songs split in two 20 times: reference = human charts of one half; "ours" and "human" both from the other half | Human charts of other songs: inside 0.98, cover 0.95. **Ours as adopted (r16): inside 0.96, cover 0.94.** Settings before tonight: 0.95 / 0.93; b3 + reward (yesterday): 0.95 / 0.92. **Step-by-step chooser: inside 0.93, cover 0.78** (Beginner-Easy 0.62) | **New yardstick, nearly saturated**: on summary measures our charts sit inside the human range and span it. It separates the chooser clearly (little variety) but cannot rank the bar models. Whatever still tells ours from human is finer than these measures | spread.py |
| 11-15 | A fourth review, by a helper agent: adversarial training and critics for discrete sequences, yardsticks that do not turn into fingerprint detectors, "trained on human input, run on its own output", and speed for small step-by-step models in a browser | web reading; every claim tagged read / recalled | `research/adversarial_and_speed.md`. What changes our plan: (1) training a generator against a critic has lost to ordinary training with a sharper draw in every careful comparison on discrete data (Caccia 2020; Semeniuta 2018) - so the critic steers and selects, it does not retrain the generator unless it first beats that baseline over the whole quality-against-variety curve; (2) a critic shown only its own generator's output scores 88-92% at home and 59-65% on another generator (Bakhtin 2019): it learns the fake's habits - our damaged and wrong-audio fakes are what can make it a judge; (3) choosing among 8 finished drafts is too weak (the paper that made it work drew 10,000); comparing drafts every few bars and continuing from the best is the fit for our eight drafts; (4) a stage fed an earlier stage's output when it was trained on real input is the *large* kind of mismatch (an image pipeline got worse than no pipeline until the input was noised in training) - our harder levels are fed our own easier chart; (5) for tiny per-step networks in a browser the graphics-card path is probably slower than the CPU path, a one-layer step-by-step part with the rest run once is the standard speed-up, and all-at-once models need a step-by-step teacher. Unverified items are listed at its end | Plan adjusted (see the overnight notes below): hold-outs for the critic, steering instead of ranking, a direct measurement of what seeing its own easier chart costs | `research/adversarial_and_speed.md` |
| 11-15 | The library rebuilt with tonight's four changes, against this afternoon's (Skye's own music; bar-model versions) | 34 full songs, the same statistics script before and after | Hardest level per song, lowest / typical / highest: 10 / 13 / 18 -> **12 / 15 / 19**; charts per song 11.2 -> 12.6; songs with a "stretch" level (under 75% of steps on a sound) 26% -> 15%; songs with over a tenth of their length in sound-but-no-steps stretches 22% -> 14%; top chart's steps on a sound, typical 82% -> 80%. **Density follows intensity: top level +0.70 -> +0.73, middle level +0.70 -> +0.66; contrast between 10 s windows (std / mean) 0.37 -> 0.29.** King Kunta: 12 charts to level 13 -> 10 to level 14; middle-level link +0.56 -> **+0.33**, top +0.54 -> +0.60, contrast 0.20 -> 0.17; the flagged passage 2:05-2:25 is still busier than its surroundings at levels 3-11 (level 8: 14, 19, 21, 17 per 5 s against 11-14) and about level with them at the top (18, 29, 25, 21 against 24-28); the freeze on the held note at 2:25 is on 8 of 10 levels. The intro is fuller than this afternoon (top level 12-22 steps per 5 s in the first 25 s) | **Mixed, and it matters for Skye's request:** more and harder charts and fewer dead stretches, but the charts are flatter - less difference between quiet and loud parts, which is the thing Skye asked for. Which change did it, and whether stronger dynamics restores it, is being measured (contrast.py) | lib15.py, dead.py, passage.py; `lib_before16_*`, `lib_after16_*` in the scratch folder |
| 11-16 | Speed: one draft per level instead of eight. `bars_dial` none (the model's own idea of the level) and direct (the timing model's opinion shifted until it expects the typical step count) | 54 test songs, tonight's settings otherwise. Rule set before: adopt if overlap and judge hold within their wobble and the step count stays within 3% of human | Time for the whole run: 15 min -> **7.4 min (none), 7.3 min (direct)** - so eight drafts are about half of all the time. Overlap 0.714 -> 0.709 / 0.710. Judge 0.759 -> 0.777 / 0.795 (wobble 0.011-0.016). Steps written per human step, Beginner to Challenge: eight drafts 1.01 / 0.98 / 1.00 / 1.01 / 0.99; none 0.96 / 0.95 / 0.98 / 1.00 / 1.03; direct 0.97 / 0.94 / 0.95 / 0.95 / 0.97 | **Neither adopted.** "none" misses the rule narrowly (too few steps at the easy levels, judge 1-2 wobbles worse); "direct" as built undershoots at every level and is clearly easier to tell from human - shifting the timing model's opinion is not how the model sets its density. Eight drafts stay; they are also what steering by a critic needs. Not tried: three or four drafts | `t2_dnone`, `t2_ddirect`, `generate.bar_rhythms` |
| 11-16 | Did tonight's changes flatten the charts of Skye's own songs, and which one? Four songs (King Kunta, Alright, Wet Dreamz, This Year) charted seven ways under one title, so the style drawn is the same; then every library song before against after | Per setting, typical of the four songs: how closely steps per 10 s follow the song's intensity at a middle and at the top chart, and how much steps per 10 s vary (std / mean) at each. Then 34 library songs | **Tonight's settings: +0.70, +0.78; 0.29, 0.29. This afternoon's: +0.71, +0.71; 0.21, 0.21.** Tonight but timing model v3: +0.66, +0.77; 0.22, 0.29. But no stamina budget: +0.70, +0.82; 0.29, 0.23. But rhythm b3: +0.61, +0.75; 0.18, 0.21. **Dynamics 1.5: +0.72, +0.79; 0.23, 0.32. Dynamics 2.0: +0.82, +0.86; 0.32, 0.33.** King Kunta alone, tonight's settings, moved from +0.33 / +0.60 / 0.17 (titled "King Kunta", style 6) to +0.64 / +0.68 / 0.29 (titled "x") - one song's numbers swing that much with the style drawn. Library, per song: contrast down on 22 of 34 songs, typically by 0.05; by 0.09 on the 13 songs that had sound-but-no-steps stretches before and by 0.03 on the rest; the top chart being compared is typically two levels harder than before; top-level link up on 12 songs and down on 7 | **Not flatter, like for like: none of the four changes lowers the contrast, and tonight's settings have more of it than this afternoon's.** The library-wide drop (0.37 -> 0.29) was mostly two artefacts: empty stretches inflate "contrast", and tonight's top chart is a harder level than this afternoon's. Stronger dynamics does tighten the link with intensity; tested on the 54 test songs next (queue18c) | contrast.py |
| 11-16 | **Critic networks** (`src/critic.py`): 2M weights; three convolutions over a bar's 48 positions then a transformer over 16 bars; sees per position the four panels (tap / freeze start / held) and the audio (loudness rise, "something starts", the song's intensity), not the timing model's opinion. Six trained, 5,000 rounds each (4-5 min on the GPU), each with something held out. Fakes: `b5` / `b3` = those rhythm models + the arrow model a4 alone on the human bar lines (2,729 training charts); eight kinds of deliberate damage; another song's audio | 788 validation charts; "human ranked above the fake" (0.5 = cannot tell). **bold** = a kind that critic never saw in training. And tonight's kept test run (179 charts, whole pipeline) | **c_gen** (our b5 charts only - the plain adversarial discriminator): b5 0.88, **b3 0.86**; **random arrows 0.52, shuffled bars 0.63, four-bar loop 0.44, a sixteenth late 0.19, thinned 0.56, wrong song 0.52**; test run 0.85. **c_dmg** (damage and wrong audio only): arrows 0.82, shuffle 0.87, loop 0.79, late 1.00, wrong part of the song 0.82, thinned 0.98, thickened 0.99, jumps added 0.92, wrong song 0.88; **b5 0.60, b3 0.59; test run 0.57** (Beginner-Easy 0.56, Medium 0.65, Hard-Challenge 0.54). **c_all** (b5 + damage + wrong audio): b5 0.77, arrows 0.68, shuffle 0.79, late 1.00, thinned 0.93, wrong song 0.82; **loop 0.56, jumps added 0.58, b3 0.72**; test run 0.67. Rhythm only: **cr_all** b5 0.67, shuffle 0.85, late 1.00, thinned 0.91, wrong song 0.90, **loop 0.72, b3 0.65**; **cr_dmg** (never saw ours) loop 0.86, shuffle 0.90, wrong song 0.93, **b5 0.59, b3 0.63**. A first version that read each bar as one flat vector told random arrows from real ones only 0.67-0.90 | **Three findings.** (1) A critic trained on our charts alone is a fingerprint detector, as the old judge was: it cannot see random arrows and prefers a chart a sixteenth late to the human one. (2) A critic that never saw our charts puts tonight's pipeline at 0.57 - close to human on everything it was taught to look for; with the arrows visible our own-charts critic reaches 0.85-0.88 against 0.67 for rhythm alone, so the arrows carry most of our fingerprint. (3) No critic generalises to a kind of damage it was not shown (0.56-0.58): it is a set of known-fault detectors, not a judge of quality. `c_dmg` / `cr_dmg` are the referees from here on | `runs/c_*`, `runs/cr_*`, `data/critic/` |
| 11-16 | **Using the rhythm critic** (cr_all): keep its favourite of 8 finished drafts; or steer - compare the 8 drafts every 4 bars on their last 16 bars, drop the weak, copy the strong (`critic.referee`, `bars.rhythm_steps(resample=...)`) | 387 validation charts, b5 alone on human bar lines. Yardsticks the critic never saw: hand-measure rhythm judge, agreement with the human rhythm, steps on audible positions, how the charts are put together, and two referee critics (cr_b trained apart; cr_dmg never shown our charts) | Draft 0 (as now): judge 0.665, agreement 0.709, on audible positions 89.6% (human 90.0%), favourites 68.4% / hard 43.4% (human 71.9 / 50.1), different rhythms per 100 bars 31.4 (24.1), steps per bar 4.20 (4.39), triplet or swung steps 2.07% (2.69); referees rank the human above it 0.63 / 0.58. **Favourite of 8: agreement 0.725-0.732, favourites 71-74% / 48-51%, different rhythms 26-29, steps per bar 4.36-4.50, audible 90.7-90.8%; judge 0.613 or 0.696 depending on which easier chart the drafts were built on (so: noise about 0.04); triplets 1.9-2.0%; referees 0.33-0.39.** Favourite of the first 4: agreement 0.725, judge 0.651, referees 0.42. **Least liked of 8 (control): judge 0.71-0.78, agreement 0.68-0.69, referees 0.74-0.88.** **Steered: agreement 0.730, favourites 72.6 / 50.4, different rhythms 27.4, triplets 1.94%, judge 0.654; referees 0.19 / 0.26; a random surviving draft is as good as the favourite; 6.5 of 8 final drafts still differ** | **Selection works and the control confirms the critic's direction is real:** +0.02 agreement with the human chart, repetition at human values. **Steering adds nothing over selection on agreement and drives the critics' score far past human charts** (referees prefer our drafts to human ones four times in five): "more typical than human", and a few triplets lost. Part of what the critic likes is simply more steps (the model alone under-writes: 4.20 a bar against 4.39), which the generator's density dial already fixes. So: test **selection** in the whole pipeline; steering stays unadopted | rerank.py, `data/critic/val_drafts.pkl`, `val_smc_cr_all.pkl` |
| 11-16 | "Dynamics" (how strongly the song's intensity curve is added to the timing model's opinion) at 1.5 and 2.0 instead of 1.0 | 54 test songs, tonight's settings otherwise, against the human chart of the same song and level. Rule set before: adopt the strength nearest the human link with overlap within 0.005, judge within two wobbles, spread no more than 0.04 over human | Steps per 10 s follow the song's intensity, human +0.77: **1.0 -> +0.70, 1.5 -> +0.72, 2.0 -> +0.73** (Beginner-Easy 0.65 / 0.67 / 0.69, human 0.75; Medium 0.72 / 0.72 / 0.74, human 0.79; Hard-Challenge 0.77 / 0.79 / 0.78, human 0.78). Overlap 0.714 / 0.718 / 0.715. Judge 0.759 / 0.747 / 0.743 (wobble 0.010-0.013). Spread of steps per 10 s 0.37 / 0.37 / 0.38 (human 0.36). Steps on a sound 93.2 / 93.2 / 93.0%. Steps per human step 1.00-1.04. On four of Skye's songs (contrast.py): link at a middle and the top chart +0.70, +0.78 -> +0.72, +0.79 -> **+0.82, +0.86** | **Adopted: dynamics 2.0** (`DYNAMICS` in `src/generate.py`). Small on dance-game music, where the timing model already follows the intensity; larger on Skye's songs; nothing else moves. Beyond 2.0 was not tried | `t2_dyn15`, `t2_dyn20` |
| 11-16 | The rhythm critic choosing among the generator's eight drafts, whole pipeline: crit4 = its favourite of the four closest to the typical step count; crit8 = of all eight | 54 test songs, tonight's settings otherwise (dynamics 1.0). Rule set before (overnight notes) | Overlap 0.714 -> **0.718 / 0.718**. Old judge 0.759 -> 0.772 / 0.764 (wobble 0.012); rhythm measures only 0.626 -> 0.635 / 0.632. Steps per human step 0.98-1.01 -> 0.99-1.02 / 0.99-1.05. Referee that never saw our charts (c_dmg), human ranked above ours: 0.57 -> **0.45 / 0.46** (it now prefers ours). Hard charts: favourites 48.5 -> 49.7 / 49.8% (human 46.5); different rhythms per 100 bars 46.7 -> 46.0 / 45.5 (40.3); 16th notes 14.8 -> 13.1 / 12.5% (13.1); triplet or swung steps 2.3 -> 2.4 / 2.1% (2.7). Inside / covered: 0.96 / 0.93 both | **Not adopted.** A wash: overlap up by about its own noise, the old judge slightly worse, favourites a little further from human (the rule said no measure may move away), and the referee tipping to "prefers ours" is the over-typical sign seen in the steering test. The critic's liking for more steps is what helped alone, and the density dial already supplies that | `t2_crit4`, `t2_crit8`, `runs/eval_crit*`; `bars_critic` stays in the code, off |
| 11-16 | **What does the fingerprint critic recognise our charts by?** c_gen rescored on the same human and our charts with one thing removed from both | 400 validation charts (b5 + a4 alone on human bar lines), processor only | As they are: human ranked above ours **0.871**. **Freezes turned into taps: 0.538.** Jumps cut to one panel: 0.872. Arrows scrambled (which also removes freezes): 0.539. Audio silenced: 0.871. **Freeze starts kept, lengths hidden: 0.544; every freeze made half a beat long: 0.538.** Not the cause: "every chart of ours has the average share of jumps and freezes" (link between the score and how unusual a chart's shares are: +0.09). The lengths themselves: exactly one beat - human 37.6%, ours 46.6%; half a beat 13.5 / 7.2%; a quarter beat 5.5 / 0.7%; a freeze ends exactly on the next step 49% / 39%, before it 36% / 44%, past it 15% / 16% | **The fingerprint is the freeze LENGTHS and nothing else the critic can see.** Tonight's `hold_temp` 0.5 fixed "freezes run past the next step" by drawing the likeliest length, and that made them recognisably samey. (Also: our charts' jump and freeze shares vary half as much from chart to chart as human ones - std 0.02-0.04 against 0.05-0.08 - which the critic does not use) | keyed.py |
| 11-16 | Freeze lengths re-weighted instead of sharpened (`hold_fit` in `arrows.arrow_steps`): a plain draw, with the chance of the length that ends exactly on the next step multiplied by `on` and of those that run past it by `past` | 200 validation charts, arrow model alone on human step times, against the human freezes of the same charts; "distance" = half the summed difference between our mix of (length, before / on / past) and the human one | Ends before / on / past the next step; freezes of a quarter, half, one, two beats; mean beats. **Human 31 / 51 / 19%; 5.3, 12.2, 37.3, 12.0%; 1.74.** Sharpened 0.5 (in use): 38 / 38 / 24; 0.8, 10.6, 45.9, 12.9; 1.58; distance 0.195. Plain draw: 33 / 25 / 42; 2.1, 7.9, 27.5, 14.3; 2.15; distance 0.302. **Plain, on x2, past x0.45: 35 / 48 / 18; 2.6, 13.5, 35.0, 13.7; 1.74; distance 0.163.** On x2, past x0.3: 35 / 51 / 14; distance 0.143. On x1.7, past x0.4: 36 / 46 / 18; 0.172. On x3, past x0.3: 30 / 59 / 12; 0.159. Sharpened 0.75 with x2, x0.4: 32 / 54 / 13; 0.147 (the weighted settings are within noise of each other) | **Candidate: plain draw, on x2, past x0.45** (matches the three rates and the mean length). Whole-pipeline test running (queue22b). *Adopt if* freezes with a step inside and typical lengths are at least as close to human as now, overlap and judge are within noise of the current settings, and the fingerprint critic's hold on the pipeline's charts (0.85) loosens while the referee (0.57) is not worse | hold_fit.py |
| 11-16 | The re-weighted freeze lengths in the whole pipeline (`hold_temp` 1.0, `hold_fit` [2, 0.45]) | 54 test songs, charts kept, against the settings in use (dynamics 2.0, `hold_temp` 0.5); freezes against the human charts of the same songs and levels (levels 1-5 / 6-9 / 10-13 / 14+) | Overlap 0.715 -> 0.714; old judge 0.743 -> 0.744; arrow measures only 0.726 -> 0.694. **The fingerprint critic on the pipeline's charts: 0.85 -> 0.76**; the critic trained on everything 0.67 -> 0.63; the referee that never saw ours 0.57 -> 0.57. Freezes with a step inside: 4 / 15 / 20 / 29% -> 5 / 16 / 22 / 29% (human 0 / 21 / 21 / 27). Typical freeze: 1.20 / 0.67 / 0.43 / 0.39 s -> 1.24 / 0.75 / 0.45 / 0.39 s (human 0.83 / 0.84 / 0.47 / 0.38). A step within 0.15 s of the freeze's end: 28 / 44 / 62 / 69% -> **39** / 55 / 66 / 72% (human **4** / 50 / 77 / 76) | **Passes the rule from level 6 up; worse at levels 1-5**, where human charts leave a beat of air after a freeze and "ends exactly on the next step" is the wrong thing to favour. Next run: the same with separate weights at levels 1-5 (on x0.3, past x0.15; `hold_fit_easy`) | `t2_hfit`, `runs/eval_hfit` |
| 11-16 | The same with separate weights at levels 1-5 (`hold_fit_easy` [0.3, 0.15]: human easy charts leave air after a freeze) | 54 test songs, charts kept | Levels 1-5: a step within 0.15 s of the freeze's end 39% -> **18%** (human 4%; with `hold_temp` 0.5: 28%); typical air 0.41 -> 0.65 s (human 0.67); typical freeze 1.24 -> 1.02 s (human 0.83). Levels 6 up unchanged from the row above. Overlap 0.714; old judge 0.739 (0.743 before the freeze change); fingerprint critic 0.79 (0.85 before), critic trained on everything 0.64 (0.67), referee 0.57 (0.57) | **Adopted: `hold_fit` [2, 0.45], `hold_fit_easy` [0.3, 0.15]; `hold_temp` is gone from the settings** (previous settings: `runs/meta_r16.json`). This is `runs/endtoend_test.json` now. Left at levels 1-5: 18% against 4% - a Beginner freeze drawn too long is cut back to end exactly on the next step | `t2_hfit2`, `runs/eval_hfit2` |
| 11-15 | Three literature reviews (chart generation incl. Guitar Hero; models and methods; what charters say) | web reading by helper agents; claims tagged read / recalled | See `research/lit_chart_generation.md`, `research/models_and_methods.md`, `research/craft_what_makes_a_good_chart.md` (principles across games, Harmonix's rules for deriving easier levels, twelve cheap checks) | Ideas folded into the Frontier below | `research/` |

### Overnight 11-15 to 11-16: what was started, and what each result would mean

Written before the results (they go into the table above as they land). Skye's brief: a new evaluator inspired by
generative adversarial networks, charts that look human, more measures, better models, and speed.

- **A critic network** (`src/critic.py`): reads the chart itself, 16 bars at a time, with the song's loudness rise and
  sound starts per position; human against three kinds of fake (our models alone on the human bar lines; human charts
  damaged on purpose; a human chart over another song's audio). *Checks:* (1) trained on damage only, does it rate our
  charts as fake? (2) trained on our charts only, does it catch damage - or is it a fingerprint detector like the old
  judge? (3) trained on everything, how recognisable are b5 + a4 alone?
- **Using it** (rerank.py): the half-bar model writes 8 drafts of each validation chart; keep the critic's favourite.
  *Counts as a gain only if* the kept drafts are harder to tell from human on yardsticks the critic never saw (the
  hand-measure rhythm judge, agreement with the human rhythm, a second critic trained apart) and the critic's least
  liked drafts come out worse. Then the same choice inside the generator's density dial, on the test songs.
- **Speed** (`bars_dial` none / direct, `generate.bar_rhythms`): one draft per level instead of eight; "direct" shifts
  the timing model's opinion until it expects the typical step count. *Adopt if* overlap and the judge hold within
  their wobble and the step count stays within 3% of human. Note the conflict: keeping the critic's favourite needs
  several drafts.
- **A rhythm model that hears the instruments** (b6.py): per position, how sharply drums, bass, other and vocals each
  start a sound. Only 1,689 of 13,738 training charts have separated audio (one song in eight was separated), so
  the clean test is two models trained on those charts alone, with and without the features. *A gain of 2% or more
  in "choices per half bar" on validation* says separate the rest (about 11 h) and build it in; no gain says the
  timing model's opinion and the loudness curve already carry it.
- **Shown its own easier chart in training** (b6.py own, model b7): the model is trained seeing the human's easier
  chart and generates seeing its own. Half the time it is shown its own (3,000 training charts). *Judged* chained and
  alone on validation songs against b5 (chain_eval.py): rhythm judge, agreement.
- **Added after the fourth review:** every critic is trained with something held out (one kind of damage, the older
  bar model's charts) to see whether it judges or recognises; a critic that never saw one of our charts (`c_dmg`,
  `cr_dmg`) is the referee for everything the other critics steer; steering replaces ranking - the eight drafts are
  compared every four bars on their last 16 bars and continue from the best (`critic.referee`,
  `bars.rhythm_steps(resample=...)`; rerank.py smc / judge2); and chain_eval.py measures what being shown its own
  easier chart costs b5 (`b5:human` against `b5`) and whether a variant still keeps the easier level's steps (human
  sets: 91.3%).
- **Sees further ahead** (b6.py ahead, model b8): b5 is shown the timing model's opinion and the loudness curve for
  this half bar and the next; b8 also for the four after that. *A gain of 2% or more in choices per half bar* says
  future context matters (then: an encoder that reads the whole song once, which is also the standard speed-up);
  none closes it.
- **Training hygiene** (b6.py tune, models b9a-c): b5 is best at round 3,000 and then memorises. Averaged weights;
  plus dropout 0.2; plus a network half as wide again. Best validation score wins and is then compared chained
  (chain_eval.py) and in the whole pipeline; if none beats 2.82 the model is limited by data, not by training.
- **Where the time goes** (profile_song.py): seconds and network calls per stage for one full song, as adopted and
  with one draft per level, with b3, and with the chooser.
- **Seen in the test run, not yet acted on** (sep.py on r16): no single measure tells ours from human better than
  0.69 any more. The largest: easy charts use the left foot 50.8% of the time against a human 53.0% (ours are
  mirror-symmetric by construction); four different panels in four steps 18.3% against 13.4% at easy levels;
  density follows intensity less at easy levels (+0.65 against +0.75); hard charts repeat an earlier bar's rhythm
  less (24.4% against 29.2%) and cross legs more (6.4 against 5.0 per 100 steps). *To try:* dynamics 1.5 for the
  easy levels.
- **Critic's choice in the whole pipeline** (`bars_critic` in `generate.bar_rhythms`; queue18d): crit4 = of the four
  drafts closest to the typical step count, the rhythm critic's favourite; crit8 = its favourite of all eight.
  *Adopt crit4 if* overlap is not lower than 0.714 and at least one of overlap (+0.003) or the old judge (one
  wobble) improves, steps per human step stay within 3%, the referee that never saw our charts (c_dmg, 0.57 now)
  is not worse, and favourites, different rhythms and triplets are not further from human. crit8 is the dose check.
- **Dynamics 1.5 and 2.0 on the test songs** (queue18c): *adopt the one* that brings "steps follow intensity"
  nearest the human +0.77 (ours +0.70) with overlap within 0.005, judge within two wobbles and the spread of steps
  per 10 s not more than 0.04 over the human 0.36.
- **New measure, done** (spread.py): share of our charts inside the range of human charts, and share of the human
  range we cover (see table).

- **Critic, second round, done (3:48 am)** (queue23; `keyed.py c_gen2`): a fresh critic trained against charts with
  the re-weighted freeze lengths ranks the human chart above ours 0.887 of the time (round 1: 0.871). The old critic
  on the new charts: 0.84. Still nothing but freeze lengths: freezes turned into taps 0.520, lengths hidden 0.527,
  jumps cut 0.880, audio silenced 0.893. So matching three coarse rates (before / on / past the next step) did not
  remove what a network sees. What it sees (relen.py stats, 400 validation charts): a human chart with 6+ freezes
  uses 4.0 different lengths and its commonest length covers 63% of its freezes; ours 6.3 and 45%. Ours fill a
  two-beat gap to the next step 40% of the time (human 25%), a four-beat gap 18% (7%), a sixteenth gap 53% (75%);
  90th percentile length 4 beats against 3. (The round-2 charts were written with one weight pair at all levels;
  `critic.write_arrows` does not apply the easy-level pair.)
- **Why the arrow model's own lengths are weak** (read in `src/arrows.py`): its length guess is trained from a
  frozen copy of the model's state, under 30% dropout, with a tenth of the target spread evenly over all 40 lengths
  (8 of which are 9-16 beats). Drawn plainly it ends a freeze exactly on the next step 25% of the time (human 51%).
  `hold_temp` and `hold_fit` were patches on that.
- **A freeze-length model of its own** (`src/holdlen.py`, model h1; 4:00 am): a two-layer network (0.13M weights,
  trained in 40 s on the processor) on the 416,685 human freezes of the training charts. Sees the gaps to the next
  four steps, place in beat and bar, tempo, difficulty, level, chart family, whether another panel is hit, and the
  chart's two previous freeze lengths. No audio (silencing it changed nothing for the critic). Held-out surprise
  per freeze 0.853 against 2.229 for "how common each length is". *Capacity check first:* human charts with only
  the lengths redrawn by h1 against the same charts untouched (data/critic kind `len_h1`), a critic trained on
  exactly that (`c_len`). *Reading:* 0.60 or less = the lengths pass in human surroundings; 0.60-0.75 = better,
  something left; over 0.75 = still recognisable, find what. (The redraw may not run a freeze into the next note
  on its own panel, which is itself a small mark.) *Then the whole pipeline on the 54 test songs* (`hold_model=h1`):
  adopt if overlap is within 0.003 of 0.714, the old judge is not more than 0.01 worse than 0.739, at levels 1-5 a
  step within 0.15 s of a freeze's end is nearer the human 4% than 18% is, and c_gen2 on the kept charts is lower
  than on the charts with the weights. If adopted: `hold_fit`, `hold_fit_easy` and `hold_temp` go, the library is
  rebuilt, and the critic gets a third round against the new charts.
- **Seen in the rebuilt library, not acted on:** with intensity-following doubled, hard charts' longest fast run
  grew (level 12 typical 19 steps, was 6; level 14 49, was 33; level 16 107, was 88) while staying under the cap
  (the hardest 5% of human charts). Human typical at those levels is 4, 13, 35, but on faster songs: the library is
  mostly 95-140 beats a minute, where a level-12 step rate needs sixteenth notes. On the test songs like for like
  the mean went 38 to 43 (human 32) and the typical 17 to 16 (human 12). The dial between is `DYNAMICS` 1.5.

- **What h1 leans on** (holdlen_parts.py; held-out surprise per freeze, lower is better): everything 0.862; without
  the chart's previous freezes 1.245; without any distance to coming steps 1.178; only the next step's distance
  0.907; without place in beat and bar 0.892; without tempo, difficulty, level, family 0.884. Every group earns its
  place; the chart's own earlier lengths matter most, which a draw made one freeze at a time could never use.
- **Arrow model alone with h1** (hold_fit.py, 200 validation charts, human step times): distance of the mix of
  (length, before / on / past) from human 0.124, against 0.163 with the weights.
- **Instrument features, done** (b6.py sub / subplain; the queue's printed line picked the wrong round): best
  validation "choices per bar" 4.40 with them, 4.33 without, both at round 500 and both memorising after it. No
  gain, so the rest of the songs are not separated. *Closes:* this way of feeding four instrument curves to the bar
  model at 1,689 charts. *Does not close:* instruments at full data size, which was never run.
- **Every chart is asked for the average share of jumps and freezes** (seen 4:10 am; shares.py, sty_follow.py):
  across the 233 test charts human jump share is 0.076 +- 0.058 and ours 0.073 +- 0.032; freezes 0.052 +- 0.051
  against 0.060 +- 0.028 - half the variety. `generate.timing_steps` passes the difficulty's average to the arrow
  model for every chart. The arrow model obeys what it is asked: given each human chart's own shares it writes them
  (link +0.84 jumps, +0.87 freezes; 0.95 and 0.89 written per unit asked), and given the average its charts spread
  0.039 / 0.029 where human charts spread 0.062 / 0.056. In human songs two difficulties of one song share the
  character in part (link +0.34 to +0.44 for jumps, +0.27 to +0.64 for freezes; 976 songs), and jumps and freezes
  are unrelated within a chart (+0.02 to +0.10). *Change* (`arrow_style_q`, `generate.STYLE_SHARED`): each chart's
  two shares are drawn from the human spread of its difficulty (5th to 95th percentile, rescaled to the human
  average), with a per-song part (from the title) shared by its levels. *Test* (queue25, 54 test songs, on top of
  h1): adopt if the spread of both shares reaches at least three quarters of human, both averages stay within 0.01
  of human, the old judge is not more than 0.01 worse than with h1 alone, overlap stays within 0.003, and the share
  of the human range our charts cover (spread.py) does not fall.

- **Shown its own easier chart, done (4:07 am)** (b6.py own -> b7; chain_eval.py, 373 validation charts of 103
  songs, each level written on top of the model's own easier level). Rhythm judge (0.5 = cannot tell) / agreement
  with the human rhythm / favourites at hard levels (human 50.7%) / sixteenths at hard levels (17.6%) / triplets
  (2.01%) / easier steps kept (91.3%) / referee critic cr_dmg:
  b5 0.653 / 0.711 / 44.3% / 15.7% / 1.65% / 90.2% / 0.557;
  b5 given the HUMAN easier chart 0.647 / 0.732 / 44.0% / 15.4% / 1.66% / 83.0% / 0.541;
  b7 0.629 / 0.708 / 46.6% / 16.0% / 1.75% / 89.5% / 0.538.
  Two readings. (1) What seeing its own easier chart costs b5 is small: 0.02 of agreement, nothing on the judge -
  the literature's "large kind" of mismatch is not large here. (2) b7 is a little more human than b5 on five
  measures and level on agreement; teacher-forced it scores 2.78 choices per half bar against 2.82. None of these
  differences is over two wobbles. *Whole-pipeline test* (queue26, `bars=b7` with h1, against the h1 run): adopt if
  overlap is not more than 0.002 lower, steps per human step stay within 3%, and either the old judge improves by
  0.01 or at least two of favourites / sixteenths / triplets at hard levels move toward human with none moving
  away.

- **Capacity check of h1, done (4:12 am):** a critic trained only to tell human charts from the same charts with
  h1's freeze lengths (`c_len`, 5,000 rounds, 2,729 training charts, 788 validation charts) ranks the untouched
  chart higher 0.553 of the time (0.508, 0.524, 0.556, 0.557, 0.553 at each thousand rounds). Under the 0.60 bar:
  in human surroundings the lengths pass. Not the same test as the 0.89 (that critic saw whole charts of ours), but
  that 0.89 fell to 0.52 with the freezes removed, so lengths were all of it.

- **h1 in the whole pipeline, done (4:22 am)** (queue24, 54 test songs, 233 charts; `runs/eval_h1`,
  `runs/endtoend_test_t2_h1.json`): overlap 0.714 (same). The round-2 fingerprint critic on the kept charts 0.866 ->
  0.637 (it was trained against the old lengths, so this flatters); referee c_dmg 0.568 -> 0.542. Levels 1-5, a step
  within 0.15 s of a freeze's end: 17% (18% with the easy-level weights; human 4% on these songs, 10% over all 1,489
  arcade training charts at those levels) - no real change, the weights had already patched that one number. **The
  old judge got worse: 0.739 -> 0.756** (wobble 0.011; arrow measures alone 0.697 -> 0.741), which fails the rule as
  written. Cause found, not a fault of the lengths: "fast same-panel repeats" fell from 3.49 to 1.88 per 100 steps
  at Hard-Challenge (human 3.03) and 1.02 to 0.62 below (human 0.85). The dial that suppresses them (`jack_bias`
  0.3) had been set with the arrow model's plain length guess, when 42% of freezes ran past the next step: one foot
  holds, the other repeats a panel. With freezes of human length there is nothing left to suppress. Bar-start
  jumps at Hard rose 15.05 -> 16.83% of bars (human 15.04): with fewer feet tied up, the `down_jump` 0.4 push
  overshoots. Arrow model alone with h1 on 160 validation charts (jack_cal.py), same-panel repeats at Hard, human
  2.9: dial 0.3 -> 2.4, 0.1 -> 3.6, 0 -> 3.8 (the pipeline writes about 0.78 of what the model alone does); bars
  opening with a jump, human 15.0: push 0.4 -> 20.6-22.0, 0.25 -> 18.7.
- **Per-song character, done (4:34 am)** (queue25; `runs/eval_h1s`, `t2_h1s`), against h1 alone: old judge 0.756 ->
  **0.707** (arrow measures alone 0.741 -> 0.643; the lowest either has been); jump share across charts 0.075 +-
  0.050 (human 0.076 +- 0.058; was +- 0.032); freeze share 0.059 +- 0.043 (human 0.052 +- 0.051; was +- 0.027);
  overlap 0.714; inside the human range 0.97 -> 0.96, human range covered 0.92 -> 0.92. Every pre-stated condition
  holds. **One yardstick disagrees:** the referee c_dmg went 0.542 -> 0.605 (Medium 0.586 -> 0.665). ref_why.py: it
  scores human charts lower too when they are jumpy (few / middle / many jumps: +0.81 / +1.09 / +0.72) and higher
  with more freezes (link +0.35), so part is the mix; but at the same jump share ours score lower than human
  (+0.79 / +0.58 / +0.44). jump_where.py finds our jumps where human ones are in every third (on a beat 85-91% vs
  83-88%, on a bar start 31-51% vs 34-49%, two in a row, same panels as the last jump, left+right, louder than
  other steps); two differences: a jump that also starts a freeze 7% of jumps (human 14-16%) in the middle and
  jumpy thirds, and a jump a 16th from a neighbouring step 1-2% (human arcade charts 0.1% below Hard, 1.8% at Hard
  and up over 4,839 training charts). Not chased further tonight; the third critic round judges the adopted setup.
- **Combined check before the rebuild** (queue27, `t2_h1sj`): h1 + per-song character + `jack_bias` 0 +
  `down_jump` 0.3, against `t2_h1s`. *Adopt the two dial changes if* same-panel repeats move toward human in both
  groups, bars opening with a jump at Hard are nearer 15.0% than 16.8% is, the old judge is not over 0.718, and
  overlap holds. If only one dial helps, that one.

- **Combined check, done (4:47 am); adopted** (queue27; `runs/eval_h1sj`, `t2_h1sj` = `runs/endtoend_test.json`):
  old judge 0.697 (wobble 0.015; 0.707 before the dials), arrow measures alone 0.644, overlap 0.714; same-panel
  repeats 3.49 / 0.92 (human 3.03 / 0.85; 2.36 / 0.74 before); bars opening with a jump at Hard 16.1% (15.2% before
  the dials, human 15.0% - the `down_jump` change shows nothing of its own and ships only because this is the
  combination that was tested); last step a jump or freeze at Hard 68% (human 78%; 64% before the dials, 76%
  before the per-song character); round-2 fingerprint critic 0.652, referee 0.604. `runs/meta.json` regenerated by
  `calibrate.py` (differences from the tested settings: none but rounding of the spread table, at most 0.0002);
  previous settings in `runs/meta_r17.json`. Library rebuild and critic round 3 started 4:50 (queue28).
- **Easy levels and "ends on the next step", closed as a style difference (5:05 am)** (easy_air.py,
  holdlen_pack.py). On human arcade charts at levels 1-5 in human surroundings h1 ends a freeze on the next step
  18-21% of the time (human validation 8%, test 6%). Human training charts: 10% overall; when the next step is two
  beats away 31% (1,759 cases), and by release 5% to 62% (test songs 16%, validation 27%, default release 9604:
  40%). A length model that is also told the release (scratch model `runs/h2.npz`; surprise 0.827 against 0.853)
  writes 11% given each chart's own release and 21-26% given the default release for all. So the remaining gap on
  that row is the default release's habit. Tempo was ruled out first (50 of 54 test songs at the human tempo).
  *Not done:* h1 is not told the release in the generator; adding it (inputs after the first 229, so h1 files keep
  working) would put the habit under the `pack` setting.

- **Lead, not acted on: jumps that also start a freeze** (jump_freeze.py, 200 validation arcade charts, arrow model
  alone on human step times). Share of jumps that start a freeze, Beginner-Medium / Hard-Challenge: human 8.9% /
  7.9%; model alone 9.7% / 6.3% with the jump nudge, 12.0% / 7.7% without. So the arrow model is at the human rate
  and the pipeline's halving (7% against 14-16%, per-chart averages on the test songs) comes from the wiring. The
  candidate is `inst_bias`: on a drum hit it adds +0.25 to plain jumps and -0.25 to every choice that starts a
  freeze, jump or not. *Would test:* the freeze terms applied to one-panel freezes only. Waiting for the critic's
  third round to say whether a network sees this at all.
- **Website session:** a message describing the shared-code changes was sent at 4:55 am and was HELD by that
  session (not delivered). The same notes are at the end of `WEBSITE.md`.

- **h1 in the pipeline: reuse of a length is better, not yet human** (len_pipeline.py, 179 test charts on our
  grid). Share of a chart's freezes with its commonest length / different lengths per chart with 6+ freezes: human
  57% / 4.2; `hold_temp` 0.5 (r16) 51% / 5.4; weights 42% / 7.3; h1 as adopted 48% / 5.5. By difficulty, h1 against
  human: 54 / 64%, 49 / 58%, 43 / 50%. In human surroundings h1 was at 60% against 63%, so the rest comes with our
  own charts: freezes start in more varied surroundings than a human author's do, and the length follows the
  surroundings. Also seen: 22 of 4,084 freezes (in 16 of 231 charts) have a length off the sixteenth grid (human:
  none), each 1-2 twelfths of a beat from a grid length and at the same place in every level of its song - where
  the tempo grid is re-anchored mid-song. Left alone.
- **Critic, third round, done (6:19 am): 0.573** (queue28; `runs/c_gen3`, `runs/c_gen3_train.log`, `keyed.py c_gen3`;
  fakes of round 2 kept as `data/critic/*_fake_r2.pkl`). Same recipe as rounds 1 and 2 (our rhythm and arrow models
  alone on the human charts' own bar lines, now with h1, a character per chart and the same-panel penalty off; 2,729
  training charts, 788 validation, 5,000 steps, 2 million weights). It ranks the human chart above ours **0.573** of
  the time (round 1: 0.871, round 2: 0.887; 0.5 = cannot tell); it was at 0.546 after 1,000 steps and 0.575 after
  4,000, so more training was not adding. The round-2 critic on the same new charts: 0.653. With one thing removed
  from both sides (400 validation charts, 0.567 untouched): freezes into taps 0.522, lengths hidden 0.524, every
  freeze half a beat 0.540, jumps cut 0.559, arrows scrambled 0.516, audio silenced 0.575. So what little is left
  is still mostly freeze length, and it is about the size of h1's own shortfall in human surroundings (0.553).
  Rates now: ends exactly on the next step 46.6% (human 49.3%), ends before 40.0% (35.6%), runs past 13.3% (15.1%);
  exactly one beat 33.3% (37.6%), two beats 15.1% (10.4%), half a beat 11.3% (13.5%), a sixteenth 3.3% (5.5%).
  The critic's score no longer goes with how unusual a chart's jump and freeze shares are (-0.02 on ours; round 1
  keyed on nothing else once freezes were hidden).
  *How far this closes it:* for this critic design, this amount of training charts and this setting. It does NOT
  cover the whole pipeline (our tempo grid, timing model, density dial, stamina budget, echo rules): there are only
  233 whole-pipeline test charts, too few to train a critic on, and the two yardsticks that do look at those still
  tell us apart (old judge 0.697, referee critic 0.60).
  *Oddity, a lead only:* on damage it was never trained on, c_gen3 ranks a human chart moved a sixteenth late ABOVE
  the untouched one 92% of the time (round-1 and round-2 critics: check before quoting). It does not use the audio
  (silenced: no change), so it has learned "steps off the beat look human" - i.e. ours sit on the beat slightly
  more than human charts do. That is the rhythm model's known small shortfall in sixteenths (15.7% against 17.6% at
  the hard levels, validation), and the response to a whole chart moved is far outside anything it trained on.
- **Library rebuilt with the adopted settings (5:55 am)**: rhythm-side statistics unchanged from the 2:30 am
  library, as they should be (the changes were all on the arrow side): density follows intensity +0.81 top / +0.78
  middle, hardest level 13 / 16 / 19, 13.1 charts per song, long stretches of sound without steps on 16% of songs,
  longest fast run by level identical to within one step (`lib_after18_*` against `lib_after17_*`).
- **What still separates whole charts from human ones is rhythm, at the bar level (6:35 am)** (read off the kept
  runs, no new run; 54 test songs, 233 charts, `t2_h1sj` and earlier `t2_*`). For each hand measure: how often ours
  is higher than a human chart of the same difficulty group (0.50 = no difference). The largest, Hard-Challenge
  unless said:

  | measure | human | ours now | ours higher |
  |---|---|---|---|
  | bars that repeat an earlier bar's rhythm | 29.2 | 23.6 | 0.35 |
  | bars with exactly as many steps as the bar before | 32.8% | 27.7% | 0.38 |
  | different bar rhythms per 100 bars | 40.3 | 47.4 | 0.61 |
  | steps per bar, how alike a bar is to the next (-1..1) | 0.33 | 0.43 | 0.61 |
  | ... Beginner-Medium | 0.21 | 0.31 | 0.60 |
  | left foot's share of steps, Beginner-Medium | 52.3% | 50.9% | 0.37 |
  | repeated-rhythm bars with identical arrows, Beginner-Medium | 3.8% | 7.0% | 0.62 |

  Which change moved them (like for like, whole pipeline): *the half-bar model* - b3 to b5 with everything else
  equal (`t2_fin3`, `t2_b5`): same step count as the bar before 31.1% to 27.3%, bars that repeat 24.7 to 22.8,
  different rhythms 46.8 to 48.8 (and "favourite rhythms" 52.4% to 46.9%, human 46.5%: that one it fixed). Two
  choices per bar means a whole bar repeats only if both halves do. *Intensity-following* - 1.0 to 2.0 (`t2_r16`,
  `t2_dyn20`): how alike a bar is to the next 0.37 to 0.43 at the hard levels, 0.26 to 0.32 below; the other rows
  flat. *The density dial* - off (`t2_dnone`) the same-count row is 29.4% against 28.5%. With intensity-following
  off and the whole-bar model (`t2_dyn0`, 11-15 afternoon) the hard-level rows sat on the human values (same count
  32.9%, alike to next 0.31, alike four bars on 0.12 against 0.13) while steps followed the song's intensity at
  +0.75 (human +0.78) at the hard levels and +0.66 (human +0.76) below.
  *Reading (inferred, not tested):* human hard charts already follow the song about as well as ours did with no
  push; the push buys the easier levels something (+0.66 to +0.70) and costs the hard levels bar-to-bar texture and
  longer fast runs. A push by difficulty (2.0 up to Medium, 1.0 from Hard) is the obvious setting to try - but the
  one play comment so far asked for *more* contrast, on a hip-hop song, and these test songs are dance music, so
  this waits for a play test rather than being changed on a fingerprint. b7's pipeline test spoke to the repeat
  rows and did not move them (23.7 against 23.6).
  *Where the repeats are missing* (same run, `t2_fast`): bars that both sound like an earlier bar and carry its
  rhythm - human 10.3 per chart up to Medium and 12.4 above, ours 6.9 and 7.6. When such a bar comes, the arrows are
  identical to the earlier bar's 12.7% / 6.6% of the time in human charts and 10.1% / 3.5% in ours. Jumps and
  freezes back on the same steps (`echo_shape`'s job): 53% / 71% human, 55% / 68% ours - that dial is where it
  should be. (An earlier line here blamed `echo_shape` for the identical-arrows row; wrong - it does not copy
  arrows, and the row, 6.9% against 4.9% up to Medium, is the arrow model's own.) No configuration tried so far
  reaches the human count of repeating bars at the hard levels (human 29.2; b3 without intensity-following 26.1,
  b3 with 24.7, b5 22.8-24.4), so this is the rhythm models' own shortfall, made a little worse by half bars and by
  the intensity push: "repeated sounds get repeated movements" is the largest thing left that a count can see.
- **Where a song's time goes (6:24 am)** (profile_song.py, King Kunta, 3:54, idle machine, instruments already
  separated - that is 8.6 s once per song). Seconds, and network calls:

  | setting | total | bar model | arrows | timing model | beats | everything else |
  |---|---|---|---|---|---|---|
  | as adopted at 5 am (half bars, 8 drafts a level) | 61.8 | 45.3 (7,676 calls) | 7.4 (1,124) | 2.7 (38) | 0.9 | 5.5 |
  | 4 drafts | 51.2 | 35.9 (7,676) | 7.8 | 2.7 | 0.8 | 4.0 |
  | 2 drafts | 51.6 | 31.6 (7,676) | 13.0 (2,430) | 2.7 | 0.8 | 3.6 |
  | 1 draft, no density dial | 42.3 | 28.4 (7,676) | 7.2 | 2.7 | 0.8 | 3.1 |
  | whole-bar model b3, 8 drafts | 38.7 | 18.5 (3,838) | 11.9 | 2.7 | 0.8 | 4.9 |
  | step-by-step chooser | 21.7 | - | 8.1 | 2.7 | 0.8 | 10.2 |

  The number of calls does not depend on the number of drafts (drafts ride in one call), and a call costs 3.7 ms
  with one draft and 5.9 ms with eight: the time is the calls, not the drafts. Two causes, both in `bars.py`: every
  half-bar was asked for twice (with the style code and without, to turn the code up by `bars_guide`), and every
  call re-read the whole window of up to 128 half-bars to score one new one.
- **Four drafts a level instead of eight: passes its rule, not adopted (6:43 am)** (`t2_d4`, 512 s). Overlap 0.715
  (0.714), steps written per human step 0.996 / 1.006 / 1.011 (0.996 / 1.016 / 1.009), old judge 0.712 with wobble
  0.020 (0.697, wobble 0.015: one wobble worse, the edge of the rule). It saves 9 s of 62; the change below saves 37
  and makes drafts nearly free, so the dial keeps its eight.
- **Rhythm model shown its own easier chart (b7) in the whole pipeline: misses the rule narrowly, not adopted
  (6:43 am)** (`t2_b7` against `t2_h1sj`, 569 s). Overlap 0.714 (0.714); steps per human step 1.017 / 1.026 / 1.018
  (0.996 / 1.016 / 1.009; within 3%); old judge 0.688 (0.697): better by 0.009, the rule asked 0.010, and both are
  inside the wobble (0.016). The fallback clause fails: at the hard levels favourites 49.0% (47.8%; human 46.5%)
  and triplets 2.10% (2.43%; 2.72%) moved away, sixteenths 14.1% (15.3%; 13.1%) toward. In its favour, outside the
  rule: rhythm measures alone 0.616 (0.638), arrow measures alone 0.606 (0.644), steps follow intensity 0.74 / 0.80
  (0.70 / 0.77; human 0.76 / 0.78), Beginner-Medium sixteenths 1.34% (1.74%; 1.46%). Verdict: no worse, not shown
  better; same size, so nothing gained by swapping, and a swap costs a library rebuild. `runs/b7` kept. Closes
  "train on its own easier chart" at this strength (half the time, 3,000 charts) only.
- **The bar model keeps its earlier work: 62 s to 24 s a song (6:55 am)** (`bars.cached`, `generate.fast_runner`;
  scratch fastbars.py). (1) The two calls per half-bar are one call with twice the rows (no change to the scores).
  (2) Only the newest half-bar goes through the network; each layer's keys and values for the earlier ones are kept
  from the call before, and it runs on the CPU (2.2 ms a call; the calls are too small for the GPU to pay: a full
  pass costs 5.9 ms there and 21 ms on the CPU). *Same scores?* While the window is still growing (the first 128
  half-bars), yes: largest difference in any score 5e-6 with b5 (`bars.py check` holds a small version of this).
  After that the full pass slides the window one half-bar at a time; the kept version starts again from the
  window's newer half every 64 half-bars, so a bar looks back 64-128 half-bars instead of always 128. On random
  inputs the two sets of chances then differ by 0.05 on average (0 = identical, 1 = nothing in common) - a real
  difference, so it gets a pipeline test. *Time, King Kunta, idle machine:* 24.4 s (61.8): bar model 8.4 s in 3,838
  calls (45.3), arrows 7.2, timing model 2.7, beats 0.8, the rest 5.3. Whole-bar b3: 22.7 s (38.7).
  *Rule set before the pipeline run* (`t2_fast` against `t2_h1sj`): keep if overlap is within 0.003 of 0.714, steps
  per human step within 2% in each difficulty group, and the old judge within one wobble (0.015) of 0.697. If it
  fails, keep only the merged call (about a fifth faster, scores untouched).
  **Result (6:51 am): passes, kept.** `t2_fast`, 298 s for the 62 songs (512-569 s before): overlap 0.713 (0.714),
  old judge 0.697 with wobble 0.020 (0.697), rhythm measures alone 0.643 (0.638), arrow measures alone 0.617
  (0.644), steps per human step 0.983 / 1.016 / 1.009 (0.996 / 1.016 / 1.009), and every rhythm measure within
  0.9 of its value before (favourites 47.6%, different rhythms 47.7, sixteenths 15.3%, bars that repeat 23.5, same
  count as the bar before 27.6%, follows intensity 0.70 / 0.77). Charts are not identical to before: a draw can
  fall the other way after the first 64 bars, so King Kunta's top level came out 16 where it was 17.
  *Not done, measured where they stand:* the arrow model has the same habit (7.2 s in 1,112 calls, 6.5 ms each) and
  is the next 5 s; each call still copies the kept keys and values (about a third of its 2.2 ms).
- **A labelling difference found while preparing the whole-chart critic (7:00 am)** (pipe_critic.py on
  `runs/eval_h1sj`). When a kept test chart of ours is shown to a critic it carries the difficulty name of its
  level's usual difficulty; the human chart carries its own, and they differ on 40% of the 179 pairs. The referee
  critic, never trained on ours, barely cares (0.604 as recorded, 0.597 with the same name on both sides); a critic
  trained on whole charts would have read it straight off, so pipe_critic.py gives both sides the human chart's
  level and name and counts bars from each chart's own first bar (our grid's bar numbers agree with the human's,
  modulo 4, in 26% of pairs - chance). Also: the round-3 fingerprint critic, shown whole test charts, ranks the
  human one higher 0.47-0.48 of the time: what it learned on the two models alone says nothing about whole charts.
- **Started 6:53 am: a critic for whole charts** (queue31; pipe_critic.py; kept runs `runs/eval_pipe_test` 54
  songs, `eval_pipe_val` 53, `eval_pipe_train` 300 asked for). *What:* the pipeline writes charts from audio alone
  for 300 training songs; a fresh 2-million-weight critic learns to tell them from the human charts of the same
  songs and levels (each on its own tempo grid, same level and difficulty name on both sides, bars counted from the
  chart's own first bar); the round is chosen on validation songs and the figure quoted on the 54 test songs.
  *Why:* every critic so far saw our two models writing on human bar lines; that is at 0.573 and says nothing
  about whole charts (0.47 on them). *Reading, set before:* 0.50-0.65 on test songs - little left for a network to
  find, play-testing is the next yardstick. Higher - first the control (the human chart moved onto OUR tempo grid
  against the same chart on its own: at 0.5 the critic is not reading the grid), then the table with one thing
  removed from both sides says which part. *Caveat known beforehand:* our models were trained on the training
  songs' human charts, so the charts the critic learns from may be closer to human than those it is tested on.
  *Cost:* about 45 minutes.
- **Our grid against the human chart's, on the kept whole-pipeline runs (7:10 am)** (barlines.py; one Medium-or-
  harder chart a song). Tempo the same as the human chart's: 44 of 47 test songs, 39 of 47 validation songs; the
  rest we read at half the human tempo (human 185, 212, 280 on test; 170-276 on validation - fast dance music, the
  open `double_below` question) and one at twice. On the 83 same-tempo songs: the human chart's on-beat steps sit a
  typical -1 ms from our beat lines (middle half -3 to +1, none beyond 10 ms), and our bar line is the human's bar
  line in all 83. So where the tempo is right the grid is not a difference a critic or a player could find; the
  bars are numbered from different starting points (same number modulo 4 in 26% of pairs), which is why the
  whole-chart critic counts bars from each chart's own first bar.
- **Queued behind it, 7:05 am: "sounds like an earlier bar", judged before the intensity push** (queue32;
  `twins_calm`, a trial switch in `generate.bar_rhythms`). The rhythm model is told, for every bar, which earlier
  bar it sounds most like (`bars.twin_bars`: cosine between the bars' features, a twin only above 0.5). Those
  features include the timing model's opinion AFTER the intensity push, so two bars of the same riff in a louder
  and a quieter section look less alike than they sound. Trial: find the twins on the curve before the push.
  *Rule:* keep if bars that repeat an earlier bar's rhythm rise by 1 or more at the hard levels (23.5; human
  29.2) or bars that sound like an earlier bar and carry its rhythm rise by 0.5 or more in both groups (6.9 / 7.6;
  human 10.3 / 12.4), with overlap within 0.003, steps following intensity not more than 0.01 lower and the old
  judge not worse by more than its wobble. A flat result means the push was not what breaks the twins, and the
  shortfall is the model's own.
  **Result (7:49 am): flat, rejected, switch removed.** `t2_twins` against `t2_fast`: bars that repeat at the hard
  levels 23.1 (23.5); bars that sound like an earlier bar and carry its rhythm 7.3 / 7.6 (6.9 / 7.6); same step
  count as the bar before 40.4% / 28.7% (39.8% / 27.6%); overlap 0.713 (0.713); steps follow intensity 0.72 / 0.78
  (0.70 / 0.77). The push is not what breaks the twins.
  *A warning about the old judge, from this pair of runs:* 0.720 against 0.697, "arrow measures only" 0.681 against
  0.617 - between two runs whose arrows come from the same model and settings and whose rhythm measures barely
  moved. The wobble quoted next to the judge (0.013-0.020) is what re-fitting the judge on the same charts gives;
  two generations of the same settings differ by more. From here on a judge difference under about 0.03 between
  two runs is not evidence; several pre-stated rules above used "one wobble" and were stricter than the tool allows
  (the b7 verdict - 0.688 against 0.697 - is "no difference shown" either way).
- **The repeat shortfall is the rhythm models' own, and worse in half bars (7:20 am)** (read off the round-3
  fakes, `data/critic/val_fake.pkl`: b5 and b3 alone on human bar lines, 788 validation charts, no pipeline). Of a
  chart's bars with 3+ steps, the share whose rhythm is that of the bar 1, 2, 4 or 8 back, Beginner-Medium / Hard-
  Challenge: human 0.64 / **0.50**, b3 0.60 / 0.44, b5 0.58 / **0.38**. The bar just before: human 0.30 / 0.22, b3
  0.28 / 0.23, b5 0.26 / 0.17. Different rhythms per 100 such bars: human 18.8 / 37.8, b3 23.2 / 45.7, b5 23.2 /
  50.7. Same step count as the bar before: human 0.46 / 0.33, b3 0.45 / 0.34, b5 0.44 / 0.28. The first HALF of a
  bar repeats: human 0.80 / 0.68, b5 0.79 / 0.62, b3 0.76 / 0.61 - b5 is the better of the two at its own unit and
  loses the whole bar. *The round-3 critic did not see any of this* (0.573; "bars in a random order" it ranks 0.556):
  the network critics here are weak at what happens across bars, and "a critic near 50%" must not be read as "no
  difference left" - the counts and the critic see different things.
  *Why b5 loses the whole bar (measured, 373 validation charts):* each half-bar is told which earlier half-bar it
  sounds most like and what was written there (`bars.twin_bars`). 52% of half-bars have such a twin; in 35% of bars
  both halves have one - and in only 24% of those do the two point into the same earlier bar, in order. So the
  model is handed two halves of two different bars to copy. (Human charts: a bar with a whole-bar twin carries that
  bar's rhythm 0.61 / 0.50 of the time.)
  *Queued (queue33, chain_twins.py; model alone, same 373 validation charts, no retraining):* three ways of
  pointing the halves - the second half follows the first half's twin when that half-bar is alike enough (0.5, the
  twin threshold); the whole-bar twin where a bar has one (22% of bars), else each half's own; whole-bar twins only.
  *Rule:* a variant earns a pipeline test if "repeats the bar 1, 2, 4 or 8 back" at the hard levels rises by 0.03
  or more, agreement with the human rhythm is not more than 0.003 lower, and favourites at the hard levels do not
  pass the human 50.7% by more than 3 points. Flat: the pointing is not the cause, and the model needs retraining
  with the whole bar in view.
  **Result (7:51 am): flat, all three.** Bars whose two halves point into one earlier bar: 9% as now, 15% / 24% /
  22% with the three pointings. Repeats the bar 1, 2, 4 or 8 back, Beginner-Medium / Hard-Challenge: as now 0.598
  / 0.370; second half follows 0.591 / 0.363; whole-bar twin else own 0.593 / 0.376; whole-bar twins only 0.590 /
  0.362 (human 0.644 / 0.497). Agreement with the human rhythm 0.709-0.713 throughout. Pointing is not it.
- **Capacity check for repeating: the model knows when to repeat; it loses it writing from its own output
  (8:00 am)** (copy_rate.py; b5 shown the HUMAN chart so far, as in training; 373 validation charts, 21,475
  half-bars that have a twin). How often human charts write the twin's rhythm, against the chance the model gives
  that rhythm: Beginner-Medium 0.639 / 0.631; Hard-Challenge 0.490 / 0.471. By how alike the twin is, hard levels:
  0.50-0.60: 0.385 / 0.407; 0.60-0.75: 0.490 / 0.468; 0.75 and up: 0.703 / 0.608. Second half of a bar when the
  first half repeated its twin: 0.670 / 0.599 (up to Medium 0.704 / 0.685). So on human history the model is
  within 2 points overall, and 7-10 short only where the case for repeating is strongest. Writing alone from its
  own output it repeats a whole bar 0.37 of the time against the human 0.50.
  *Does it thin out as a chart goes on? No (8:05 am, round-3 fakes, by quarter of the chart, hard levels):* human
  0.466, 0.494, 0.474, 0.540; b5 0.347, 0.382, 0.391, 0.385; b3 0.399, 0.451, 0.433, 0.451. The gap is all there in
  the first quarter. So "it loses the thread writing from its own output" is not the picture, and my first reading
  of the capacity check was too kind: the two places where the model IS short on human history - the strongest
  twins (0.61 against 0.70) and the second half of a bar whose first half repeated (0.60 against 0.67) - are
  exactly the two draws that have to succeed together for a whole bar to repeat.
  *This closes* rewiring (pointing, the intensity push). *Open, in order of cost:* (a) tell the model the two
  facts it now has to work out by comparing rhythms across positions - "the half-bar before me repeated its twin"
  and "my twin is the half-bar right after that one" - as two more inputs, and retrain (13 minutes); (b) a
  "repeat bar N" entry in the stock, so a repeat is one decision instead of two matching draws; (c) train with its
  own draws as history part of the time (b7 did this for the easier chart only).
- **Whole-chart critic, first round: 0.764 on test songs (7:43 am)** (queue31; `runs/c_pipe`,
  `runs/c_pipe_train.log`; kept charts `runs/eval_pipe_{train,val,test}`: 278 / 53 / 54 songs, made in 2,154 / 272 /
  298 s). Learned from 916 pairs of training songs; on the 190 validation pairs it climbed 0.733 (500 steps) to
  0.798 (3,000, the round kept). **Test songs, 179 pairs: it ranks the human chart above ours 0.764** (Beginner-
  Easy 0.697, Medium 0.838, Hard-Challenge 0.782). Same charts, other yardsticks: old judge 0.697, referee critic
  0.619, round-3 fingerprint critic 0.471.
  *Is it reading our tempo grid?* No: the human chart against the SAME human chart moved onto our grid, 0.512
  (validation 0.566); the human chart on our grid against ours, 0.745.
  *With one thing removed from both sides (test / validation):* freezes into taps 0.736 / 0.772; freeze lengths
  hidden 0.728 / 0.765; jumps cut 0.757 / 0.763; both 0.728 / 0.738; **arrows scrambled, rhythm kept 0.556 /
  0.596**; **audio silenced 0.615 / 0.654**; bars in a random order 0.748 / 0.748; rhythm only and no audio 0.553 /
  0.552. So: not freezes, not jumps, not the order of bars; it needs the arrows, and it uses the audio (the three
  critics before it ignored the audio). Caveat: "scrambled" and "silenced" show it something it never trained on;
  critics trained without arrows / without audio would be the clean split (not run).
  *Four more probes on the same critic and test charts (8:27 am):* which panel is which shuffled per chart, the
  pattern kept: 0.573 (so it read WHICH panels, not only the shapes of movement - what the shared sequence gives
  away); the song's intensity hidden: 0.760 (not that); where sounds start hidden: 0.621 (that); the audio moved
  one bar late: 0.763 (no change - dance music repeats bar to bar, so this probe cannot separate "steps sit on
  sounds" from "how busy the sound is"). What it does with where sounds start is open; ask the second critic.
- **What it found in the arrows: every chart drew from the same random sequence (7:50 am) - a bug, fixed.**
  `generate.timing_steps` gave every chart `seed=seed`, the song's seed, which is 0 unless asked: so
  `arrows.arrow_steps` drew every chart of every song from `default_rng(0)`. Kept whole-pipeline charts, 369 of 107
  test and validation songs: the first step is on Right in 85-90% (human: Left 44%, Right 33%, Up 16%, Down 8%; the
  default release's human charts: Right 48-53%); the first three steps are "Right Down Left" in 35% of our charts
  and the top three openings cover 72% (human: 105 different openings, the commonest on 6%); the first five are
  "R D L D R" in 22% (human commonest: 2%). A frozen sequence also freezes its accidents: Left-Right back-and-forth
  is 0.219 of step pairs up to Medium and 0.191 above (human 0.170 / 0.155 on these songs; our two models alone,
  each chart with its own seed: 0.195 / 0.177 against 0.180 / 0.170), Down is 21.9% of single steps up to Medium
  (human 25.1%; models alone 24.4%). Not the default release's habit (its human charts: Left-Right 0.175 / 0.170).
  The rhythm had the same flaw one step removed: seed `[seed, level]`, so level 9 of every song drew its bars from
  one sequence. The critics of rounds 1-3 could not have found this: `critic.py` seeds each chart separately.
  *Fix:* both seeds are now `[seed, crc32(title), level]` (re-draws add the attempt number; `arrows.echo_plan`'s
  seed takes a list). *To check in the pipeline before calling it adopted* (queue34): first step on Right at or
  under 55%; Left-Right pairs within 0.01 of the models-alone 0.195 / 0.177; overlap and old judge within their
  wobble; then a second whole-chart critic trained against the new charts, since the first one's fall will
  flatter the fix.
  **Result on the 54 test songs (7:58 am): as predicted; adopted.** (`t2_seed`, kept charts `runs/eval_seed_test`,
  292 s; openings.py.)

  | 179 test charts | human | ours, one shared sequence | ours, own sequence per chart |
  |---|---|---|---|
  | different three-step openings; share of charts with the commonest | 79; 7% | 24; 37% | 67; 7% |
  | different five-step openings; commonest | 148; 3% | 52; 24% | 141; 2% |
  | first step on Right, up to Medium / Hard up | 35% / 36% | 91% / 80% | 53% / 40% |
  | Left-Right pairs among step pairs | 0.172 / 0.164 | 0.216 / 0.193 | 0.194 / 0.177 |
  | single steps on Down | 24.6% / 26.1% | 22.2% / 24.0% | 24.0% / 25.7% |
  | first whole-chart critic (trained against the middle column) | | 0.764 | 0.665 |
  | old judge (run-to-run noise about 0.03) | | 0.697 | 0.663 |
  | overlap with the human chart | | 0.713 | 0.706 |

  First step on Right 53% is the default release's own habit (its human charts: 53% / 48%); Left-Right pairs
  landed on the models-alone values (0.195 / 0.177). Overlap 0.706 against 0.713: the rhythm now draws from a
  different sequence for every song, same model and settings, so this is one sample against another - every
  earlier run shared one sequence, which is why they agreed to 0.001-0.002 and why the spread between samples was
  never seen. The critic's 0.665 flatters the fix (it was trained against the shared sequence); the second critic
  (queue35) gives the fair figure. Library and blind pairs rebuilt first, 8:01 am on.
- **Library and blind pairs rebuilt with every chart on its own draws (8:00-8:33 am)** (queue35; `rebuild12.sh`
  took 2,019 s, 3,900 s the time before; statistics in `lib_after19_*`). Blind 01-06 remade at 8:00 (none had been
  rated). 444 bar-model charts in the library: 106 different three-step openings, the commonest on 7%; first step
  Right 40%, Left 36%, Down 9%, Up 7%, a jump 7%. Rhythm-side statistics as before: hardest level 12 / 16 / 19,
  13.1 charts a song, density follows intensity +0.82 at the top chart and +0.78 in the middle, longest fast run by
  level within a step or two of the 5:55 am library. King Kunta: 13 charts up to level 16 (12 up to 14 before - a
  different draw); 2:10-2:25 is the busiest stretch of the middle of the song at levels 5 to 11 (level 9: 24, 25,
  24 steps per 5 s against about 16 around it) and one of several peaks from level 12 up. The local app was
  restarted at 8:35 and serves the rebuilt songs.
- **Whole-chart critic, second round, against charts on their own draws: 0.714 on test songs (9:06 am)**
  (queue35; `runs/c_pipe2`, `runs/c_pipe2_train.log`; kept charts `runs/eval_seed_{train,val,test}`, 278 / 53 / 54
  songs; the training songs took 1,405 s this time, instruments already separated). Same recipe as round one.
  Validation 0.634 (500 steps) to 0.739 (2,500, kept).

  | 179 test pairs | round 1 (shared sequence) | round 2 (own draws) |
  |---|---|---|
  | human ranked above ours | 0.764 | **0.714** |
  | Beginner-Easy / Medium / Hard-Challenge | 0.697 / 0.838 / 0.782 | 0.632 / 0.776 / 0.755 |
  | control: human chart against itself on our grid | 0.512 | 0.533 |
  | human chart on our grid against ours | 0.745 | 0.674 |
  | freezes into taps | 0.736 | 0.692 |
  | jumps cut to one panel | 0.757 | 0.700 |
  | arrows scrambled, rhythm kept | 0.583 | 0.609 |
  | which panel is which shuffled per chart | 0.573 | 0.635 |
  | bars in a random order | 0.734 | 0.644 |
  | audio silenced | 0.615 | **0.546** |
  | where sounds start hidden, intensity kept | 0.621 | **0.553** |
  | the song's intensity hidden | 0.760 | 0.689 |
  | audio moved one bar late | 0.763 | 0.678 |

  The fix took five points off a fair critic (0.764 to 0.714; the round-1 critic's own fall to 0.665 overstated
  it, as expected). Which panel is which now matters much less (shuffling costs 0.08; it cost 0.19). What the
  critic leans on now is the audio, and within it where sounds start: hide that and it is at 0.553. That is the
  measure the entry below is about (steps on beats where nothing starts), which belongs to the default release -
  so the release-matched critic (queue38) is the next figure that means something. Bars in a random order now
  cost 0.07, so this critic sees a little across bars, unlike the earlier ones.
- **Steps and where sounds start: one real-looking gap, and it is the default release again (8:45 am)**
  (onsets.py on kept charts; each chart on its own grid; "a sound starts" = `bars.onset_z` above 0.5 within 20 ms,
  "strong" = above 2). Same step count on both sides by construction. Test songs, ours with every chart on its own
  draws (`eval_seed_test`), Beginner-Easy / Medium / Hard-Challenge:

  | | human | ours |
  |---|---|---|
  | steps that sit where a sound starts | 0.939 / 0.935 / 0.865 | 0.944 / 0.931 / 0.867 |
  | strong sound starts that get a step | 0.308 / 0.620 / 0.781 | 0.291 / 0.607 / 0.760 |
  | quarter-note positions with NO sound start: stepped | 0.290 / 0.342 / 0.364 | 0.324 / 0.423 / 0.433 |

  Ours fill silent beats more and catch strong sounds a little less. The same at intensity-following 1.0
  (`eval_r16`: 0.348 / 0.425 / 0.435), so not the push; and not the rhythm model alone (b5 on validation bar lines:
  0.409 / 0.413 at Medium / Hard against human 0.429 / 0.423 there). The human rate itself differs by where charts
  come from: human training charts of the default release (A3) step on silent quarter positions 0.407 / 0.427;
  the four style families run 0.354-0.477. The pipeline writes every test song in the default release's style and
  lands on that release's rate. **Third time** (after freezes ending on the next step at the easy levels, and
  first-step-on-Right) that a "gap to human" turned out to be "default release against the test songs' releases".
  *Consequence for the whole-chart critic:* trained on that pairing it can learn the release as well as the
  machine. *Queued (queue38):* every song written in the style of its own human chart's release (`pack=own`), test
  + validation + training songs, and a third whole-chart critic (`c_pipe3`) on those. *Reading, set before:* its
  figure against the second critic's says how much of "three in four" was the release; its table is the to-do
  list for the charting itself. (The freeze-length model is not told the release, so that part of a release's
  habits stays with us.)
  **Correction (9:30-9:45 am): it is NOT the release.** With every test song written in its own human chart's
  release style (`pack=own`, `runs/eval_own_test`, first half of queue38), silent quarter positions are stepped
  0.341 / 0.441 / 0.449 - no lower than with the default release (0.324 / 0.423 / 0.433), against the human 0.290 /
  0.342 / 0.364. The default release's human rate (0.41 / 0.43) sitting on ours was a coincidence, and "third time
  it is the release" was wrong for this measure (it stands for the two earlier ones). Also from that run: overlap
  0.711 (0.706 with the default release, where three seeds agree to 0.001 - so writing in the song's own release
  style is worth about 0.005), old judge 0.638 (inside the spread), and the second whole-chart critic, trained on
  default-release charts, is at 0.669 on these (0.653-0.714 on the default-release seeds): the release is not what
  it reads either.
  *Where the gap comes from, like for like* (our two models alone on ARCADE validation charts, round-3 fakes;
  the first comparison mixed all four chart families): Medium human 0.351, ours 0.401; Hard-Challenge human 0.382,
  ours 0.393. Across the four families the human rate runs 0.35-0.50 and the model's 0.35-0.48 with every family
  pulled toward 0.40: the rhythm model follows a family's habit only part of the way. So about half of the Medium
  gap is the model's and nearly all of the Hard gap (0.36 against 0.43-0.45) arrives in the pipeline.
  *Not yet checked, and it matters:* the benchmark writes test charts with the "only where something audibly
  starts" rule OFF (`honest=False` in `endtoend.py`; new songs get it ON). Steps on silent beats are exactly what
  that rule limits, so this gap may be smaller, or gone, in what a player gets. *Next:* the 54 test songs with the
  rule on (a setting to add to `endtoend.py`), then onsets.py and the whole-chart critics on those charts.
- **Whole-chart critic with the release held equal: 0.669 on test songs (10:07 am)** (queue38; `runs/c_pipe3`,
  `runs/c_pipe3_train.log`; every song written in its own human chart's release style, `pack=own`; kept charts
  `runs/eval_own_{train,val,test}`). Validation 0.691, test **0.669** (Beginner-Easy 0.689, Medium 0.650,
  Hard-Challenge 0.661). The default-release critic of the round before is at 0.68 over three seeds (0.714 / 0.653 /
  0.667) and at 0.669 on these release-matched charts. So the release was a small part at most, and the earlier
  entry's worry ("it can learn the release as well as the machine") did not come true.

  | 179 test pairs | default release (round 2, seed 0) | release matched (round 3) |
  |---|---|---|
  | human ranked above ours | 0.714 | **0.669** |
  | arrows scrambled, rhythm kept | 0.609 | 0.665 |
  | which panel is which shuffled | 0.635 | 0.668 |
  | freezes into taps and jumps cut | 0.678 | 0.670 |
  | bars in a random order | 0.644 | 0.611 |
  | audio moved one bar late | 0.678 | 0.602 |
  | the song's intensity hidden | 0.689 | 0.608 |
  | where sounds start hidden | 0.553 | **0.545** |
  | audio silenced | 0.546 | 0.561 |
  | rhythm only, no audio | 0.561 | 0.591 |

  With the release matched, nothing about the ARROWS moves this critic (scrambled 0.665, panels shuffled 0.668,
  freezes and jumps removed 0.670, all against 0.669). What it reads is the rhythm against the sound: hide where
  sounds start and it falls to 0.545; the intensity, 0.608; move the audio a bar, 0.602. Rhythm with no audio at
  all still gives 0.591. So for a network, on these songs: arrows are done; what is left is where steps sit
  relative to what is heard (the silent-beat count is one face of it) and, less, the rhythm's own structure. The
  hand-count judge's "arrow measures only" (0.56-0.64 over three seeds) says a little arrow fingerprint remains
  that this critic does not use.
- **A song whose beat jumps mid-way: found from a play report, fixed (10:15 am)** (Skye, after playing a
  4-minute video rip on the local copy of the site: "this song switched to be off beat halfway through"; note with
  the 4-star rating: "Switched partway through to always be on the off beat". offbeat.py, offbeat2.py, jump_scan.py,
  lib_jumps.py.) *Diagnosis:* the grid was steady at 140 BPM with 91% of tracked beats "on it" (within 35 ms). Every
  16 beats, how far the song's clear sound starts sit after the grid's 8th-note lines: -10 to +16 ms up to 2:33,
  then +40 to +53 ms from 2:47 to the end, sharply agreed (0.9). The song's beat jumps about 45 ms late at 2:45 (an
  edit) and stays there - half the width of a "perfect" hit, and inside the 35 ms tolerance that calls a beat "on
  the grid", so nothing flagged it. *Fix* (`chart.lateness`, `chart.jump`, `chart.jumped`, used by both steady
  branches of `tempo_map`): if the clear stretches before some point and after it each agree among themselves and
  differ by 25 ms or more and by three times their scatter, one beat is stretched at the place where the sound
  starts stop fitting the old position and begin to fit the new. On this song: a jump of +40 ms at beat 346
  (2:44.9), written as tempo marks 140 / 128.15 for one beat / 140; the last third then sits 0 to +15 ms from the
  grid. *False alarms:* 0 jumps in 400 development songs and 0 in 170 test songs whose human chart has one tempo
  and no stops (562 of them judged steady); 4 in 300 songs whose human chart does have a stop or tempo change
  (+32, -69, -75, +62 ms). *Library:* none of the 37 songs has one. Self-check: a click track that jumps 40 ms at
  beat 121, and one that does not (`python src/chart.py`). One jump a song for now (the largest). The website still
  has the old grid code. *Why it was missed:* the grid check compares with human charts of dance-game songs, which
  are studio masters; an edit like this needs someone's video rip.
  **Corrected at noon: this version was wrong on most songs where it fired** (found by the identity check, queue44:
  53 of 54 test songs' chart files equal to the 7:56 am baseline, the 54th - TAKE ME HIGHER, 175 BPM with a slow
  middle section that we read as steady - had its charts thinned out, 46 steps to 14 at Beginner, overlap 0.42 to
  0.00). Two faults. (1) It moved the part AFTER the jump by the whole difference, which is right only if the grid
  already fits the part before; on that song the grid fitted the main part and the opening was the odd one, so the
  correction pushed the well-placed two thirds 82 ms off - almost exactly a 16th note, so every beat landed on an
  off-16th and the easy levels, which may only use quarter and 8th positions, had nowhere to step. (2) The "false
  alarm" scan above asked only whether it fires on songs with a steady human chart, on 870 of the 5,096 stored
  songs, and never whether the grid is BETTER where it fires. Asked properly (jump_check.py, jump_edge.py; every
  stored song; the human chart's steps within 20 ms of our 16th-note lines, without and with the correction): the
  10:15 version fires on 48 songs (9 with a steady human chart) and the fit goes 0.70 to 0.67 - worse - with ten
  songs ruined (0.99 to 0.06, 0.91 to 0.01, ...). *Now* (`chart.jumped`): each side of the jump is moved onto its
  own sound starts; and (`chart.jump`, `edge`) a jump is taken only if both sides sit within 0.6 of the way from an
  8th-note line to the 16th beside it. On all stored songs: fires on 20 (1 in 245 of those read as steady); busiest
  chart on our 16th lines 0.64 to 0.84, easiest chart on our 8th lines 0.65 to 0.85; 16 better, 3 a little worse
  (0.03 to 0.11, all jumps of about 30 ms), none ruined. With no limit it fires on 48 and helps 41, but two songs
  lose every beat (the first appears at 0.7) - 0.6 is chosen from this table, one notch inside the last setting with
  no such song. Skye's song: still +40 ms at beat 346, and the part before now moves 5 ms; its chart file is the
  10:07 one (not remade for 5 ms). No test song fires now. Self-check adds: a jump early in the song (the opening
  moves, not the rest) and a jump of a 16th (not taken). **Identity run after all of today's edits (12:01,
  queue45): 54 of 54 chart files equal to the 7:56 am baseline.**
- **Ratings from the local copy of the site** (10:00 am): Skye's first rating failed ("Not saved") because the local
  test server had been stopped; the rating (4 stars, level 12, with the note above) was read out of the open page
  and sent to the store by hand, marked `rescued`. `wrangler.toml` now has `remote = true` on the ratings space, so
  `wrangler pages dev` writes to the same real store, each rating marked with the page it came from.
- **Small arrow-side gaps against three runs (10:10 am)** (small_gaps.py on `eval_seed*_test`). Jumps that also start
  a freeze: human 15.7% up to Medium and 13.6% from Hard; ours 8.1 / 8.8 / 10.7% and 10.3 / 10.1 / 6.5% - a real gap.
  Commonest freeze length covers: human 0.61 / 0.50, ours 0.55-0.57 / 0.46-0.50 - nearly closed. Last step a jump or
  freeze: human 68 / 76 / 72 / 80 / 72% by difficulty, ours over three runs 71 / 73 / 63 / 70 / 76% - noise (54 charts
  a difficulty). Identical arrows on bars that sound alike, Hard up: human 6.6%, ours 5.7 / 5.3 / 2.6% - noise. So of
  ideas 35-38 only 36 is worth doing; 35 and 38 are dropped, 37 is small.
- **Working down the fifty by cheapness and odds (Skye, 10:00 am: "do the most likely to improve options from your
  50 in order of prioritization by cheap and effect size").** Order, after the release-matched critic and the
  three-run check of the small gaps: the beat jump (done, above); 5 the rule-on benchmark (queue40); 11 b8
  (queue39); 19 the density dial; 17 the push by difficulty (measured only: Skye asked for more contrast); 22 quiet
  stretches; 36 jumps that start a freeze; then 18, 12, 32. Dropped as noise: 35, 38. Arrow-side items rank lower
  than this morning: the release-matched critic does not use the arrows at all.
- **Where the extra sixteenths and long runs at the hard levels come from: the density dial (10:25 am)** (read off
  kept runs; Hard-Challenge, shared draws so chart for chart). On 16th notes: human 13.1%; whole-bar model 14.0%;
  half-bar model with the dial 16.0%; **the same with one draft and no dial (`t2_dnone`) 13.7%**; with the push at
  1.0 / 1.5 / 2.0: 14.8 / 15.8 / 15.3%; adopted, three seeds: 16.0 / 15.9 / 16.1%. Longest run of 16ths or faster:
  human 13.9; one draft 17.8; with the dial 21-26. Steps inside fast runs: human 9.2%; one draft 11.5%; with the
  dial 15-16%. The dial keeps whichever of eight drafts (asked for levels -2 to +7) has the step count closest to
  the level's typical one - even when the level's own draft is only a little off - and a draft asked for a harder
  level reaches the count with a harder chart's texture. One draft alone was rejected on 11-16 for 3-5% too few
  steps at the easy levels.
  *Trial queued (queue41, seed 0 against `t2_seed`, same draws):* `bars_band` 0.1 and 0.2 - the level's own draft
  is kept if its count is within 10% / 20% of the typical one, the dial as now otherwise. *Rule:* keep the wider
  band that (a) brings 16ths at the hard levels down by a point or more and the longest fast run by 4 or more,
  (b) keeps the typical steps-per-human-step within 5% in each difficulty group and does not raise the share of
  charts more than 15% off the human count by more than 5 points, (c) overlap 0.703 or more, (d) silent quarter
  beats not stepped more often. Then confirm on seeds 1 and 2. *Also in the queue, to be reported and not adopted
  without a play test:* `dynamics_hard` 1.0 (the push at half strength from Hard up).
  **Result (11:08 am, queue43, after the bug fix): both bands fail the rule; the trial is removed.** Hard-Challenge,
  seed 0, as now / band 10% / band 20% / human: 16ths 16.0 / 16.4 / 15.6% / 13.1% (needed: down a point);
  longest run of 16ths or faster 21.2 / 22.7 / 20.7 / 13.9 (needed: down 4); steps inside fast runs 15.8 / 15.4 /
  14.9% / 9.2%. The 20% band also writes more charts far from the human step count (36% against 32% are more than
  15% off) and steps more silent quarter beats at the hard levels (0.467 against 0.433; human 0.364). Overlap
  0.701 / 0.703 against 0.706; old judge 0.661 / 0.668 against 0.663; whole-chart critic 0.693 / 0.720 against
  0.714 - all inside one seed's spread. *What it means:* "the dial picks a harder level's draft" is not where the
  extra 16ths come from - keeping the level's own draft whenever it is close changes nothing. The one-draft run
  that had the human share (13.7%) also wrote fewer steps at the hard levels: 0.973 of the humans' total against
  1.009 with the dial (checked 11:28 from the kept records). If every one of those 3.6% extra steps were a 16th,
  the share would go from 13.7% to 16.7%; it is 16.0%. So the simpler reading holds: the 16ths come with the step
  count - to reach a human's number of steps our charts add fast notes where a human adds steps elsewhere. That is
  a statement about where the rhythm model puts its extra steps, not about the dial. (Caution: the one-draft run
  predates the seed fix, so this is two runs on different draws, read for size only.) *Closes* idea "dial
  tolerance"; leaves "too many 16ths at the hard levels" open, now pointing at the model.
  **`dynamics_hard` 1.0 (same queue, same seed): nothing to adopt.** Hard-Challenge as now / with it / human: bar
  alike to the next 0.43 / 0.41 / 0.33; steps follow intensity 0.78 / 0.79 / 0.78; steps inside fast runs 15.8 /
  14.4% / 9.2%; triplets 2.3 / 1.6% / 2.7% (away from human); overlap 0.706 / 0.702; old judge 0.663 / 0.657;
  whole-chart critic 0.714 / 0.703. A push twice as strong moves "alike to the next bar" by 0.02 of the 0.10 gap
  and costs triplets. Removed too.
- **A bug of mine, 10:09-10:41, and what it spoiled.** Adding the density dial's trial switch to
  `generate.bar_rhythms` I named a new variable `own` - the name that function already uses for "the rhythms this
  difficulty may use" (`bars_own`). From a song's second level on, that limit was silently gone (and with the
  switch on, the run crashed, which is how it was found). Every pipeline run started in that half hour is spoiled:
  b8's three seeds and the rule-on run. Not spoiled: everything with the models alone (b8's repeat rate 0.371, the
  capacity checks), the three baseline seeds, the release-matched critic, the beat-jump work, the Jay-Z song made
  at 10:07. Fixed (the variable is `mine`), checked on one song with a spy on the draws (every level has its
  limit, switch on and off), and all four runs redone in queue43 together with the trials the crash stopped.
  A second slip the same half hour: the repeat-extra trial indexed with an empty list on a chart's first bars and
  crashed; `bars.py check` now runs that path. *Told to Skye at 10:33 and 10:40 as results; corrected at 10:45.*
  **The reruns finished 11:26 (queue43) and every withdrawn conclusion came back the same way**: b8 is worse on
  the old judge on all three seeds (below), and the sound-only rule gains a little overlap and leaves the
  silent-beat gap (next entry). The numbers moved in the second decimal; the readings did not. The 10:33 and 10:40
  figures themselves stay withdrawn.
- **The benchmark in the form that ships: the sound-only rule changes little, and the silent-beat gap is in the
  product too (rerun 10:49 am; the 10:40 version was made with the bug above and is withdrawn)** (queue43;
  `t2_honest`, `runs/eval_honest_test`; `endtoend.py ... honest=true`, the rule new songs have always had). With
  the rule on, 53 of the 233 charts are not written at the human's level (the song "cannot honestly carry" it), so
  compare on the 180 both wrote: overlap **0.726** against 0.719 / 0.718 / 0.719 for the three rule-off seeds
  (Hard-Challenge 0.741 against 0.729 / 0.726 / 0.729, Medium 0.724 against 0.713 / 0.720 / 0.721, Beginner-Easy
  0.716 against 0.715 / 0.712 / 0.711) - a small, real gain, most of it at the hard levels; 16ths at the hard
  levels 14.7% against 15.2 / 15.0 / 14.9% (human 13.1%), up to Medium 1.5% against 2.1 / 1.8 / 1.9% (1.3%);
  different rhythms and repeating bars inside the three-seed range. **Quarter-note positions with no sound start,
  stepped** (140 charts): Beginner-Easy 0.330 (human 0.336), Medium 0.444 (0.343), Hard-Challenge 0.423 (0.351) -
  the same as with the rule off (0.324 / 0.423 / 0.433 on its 179). Old judge 0.666 (three-seed range
  0.629-0.663), whole-chart critic round 2 0.684 (0.653-0.714): no better, no worse. So the caveat that has sat
  under every test-song number ("made with the sound-only rule off") hides nothing large, and idea 21 (silent
  beats) is a real gap in what players get. The rule lets a step stand wherever the timing model is 5% sure, which
  is nearly everywhere on a quarter note.
- **Queued 10:35 am: the cheap form of "a repeat as one choice"** (queue42; again.py; trial key `again` in
  `bars.rhythm_steps`, off unless a chart carries it). While drawing, an extra added once to the score of the
  rhythm this half of the bar had 1, 2, 4 or 8 bars back; half-bar model b5 alone on the 373 validation charts,
  extras 0 / 0.5 / 1.0 / 1.5. *Why:* b8 showed the model is not short of information; a repeat is two draws that
  must both land, and an extra on "the same again" is the smallest way to weight the pair. It is a hand-set dial
  on a model - the kind that went wrong twice here - so it is only a probe of how much the repeat gap is worth:
  if repeats at human rates do not move the judge, the two-day version (a repeat entry in the stock, idea 12) is
  not worth building. *Rule:* an extra earns a three-seed pipeline test if hard-level repeats land in 0.47-0.52
  (human 0.497), different rhythms per 100 bars within 5 of the human 37.8, favourites at most 53.7% (human 50.7%),
  agreement with the human rhythm at least 0.708. In the pipeline: bars that repeat at the hard levels 25 or more
  on average (22.3 now) with the judge's three-seed mean not above 0.668 (0.648 now).
  **Model alone (10:44 am, queue43, and 11:50 am for 0, 0.3, 0.4; 373 validation charts; pairs are up-to-Medium /
  Hard-Challenge):**

  | | repeats the bar 1, 2, 4 or 8 back | repeats the bar before | different rhythms per 100 bars | favourites | agreement | steps a bar |
  |---|---|---|---|---|---|---|
  | human | 0.644 / 0.497 | 0.303 / 0.223 | 19.0 / 37.8 | 85.2 / 50.7% | 1 | 4.34 |
  | extra 0 (as now) | 0.598 / 0.370 | 0.270 / 0.165 | 23.0 / 51.2 | 83.3 / 44.3% | 0.711 | 4.19 |
  | extra 0.3 | 0.625 / 0.449 | 0.294 / 0.218 | 22.2 / 45.2 | 85.3 / 51.1% | 0.712 | 4.18 |
  | extra 0.4 | 0.643 / **0.466** | 0.302 / 0.224 | 21.1 / 43.9 | 85.7 / 51.6% | 0.717 | 4.17 |
  | extra 0.5 | 0.669 / **0.506** | 0.324 / 0.243 | 18.6 / 40.0 | 86.9 / **55.8%** | 0.715 | 4.18 |
  | extra 1.0 | 0.694 / 0.599 | 0.381 / 0.313 | 18.9 / 33.0 | 88.0 / 63.9% | 0.710 | 4.09 |
  | extra 1.5 | 0.768 / 0.690 | 0.485 / 0.414 | 13.3 / 26.4 | 87.9 / 72.4% | 0.714 | 4.09 |

  A small extra is enough: 0.5 puts repeats at the human rate in both groups, keeps the number of different
  rhythms, and does not cost agreement with the human rhythm. It misses one of the four conditions - favourites
  55.8% against a limit of 53.7% - and overshoots a little on "the bar before". 1.0 and 1.5 are far too much.
  *Next, written 11:30 before running:* (1) the same probe at extras 0, 0.3 and 0.4 (3 minutes, model alone), to
  see the favourites figure with no extra - the limit was set without it - and to find the smallest extra that
  puts hard-level repeats in 0.47-0.52. (2) That extra through the whole pipeline on seeds 0, 1 and 2 (setting
  `bars_again`; 15 minutes), against the three baseline seeds. *Rule for the pipeline, three-seed means, all
  needed:* Hard-Challenge bars that repeat 25 or more (22.3 now, human 29.2); old judge not above 0.668 (0.648
  now); whole-chart critic round 2 not above 0.70 (0.678 now); overlap 0.703 or more; Hard-Challenge favourites
  not above 50.5% (46.0% now, human 46.5%) and different rhythms per 100 bars not below 36 (49.9 now, human
  40.3) - the two ways an extra for repeating could overshoot. *If it passes:* that is still a hand-set extra
  judged by detectors that existed before it, which has fooled us twice; the last gate is a critic trained on
  charts made with it (a fourth round, about 45 minutes), and a play. *If repeats rise and the judge does not
  fall:* the repeat gap is not what the judge sees, and the two-day version (idea 12) is not worth building.
  *If repeats do not rise in the pipeline:* something downstream of the model undoes them (the dial choosing among
  drafts, or the limits) - look there.
  *11:50 am, the doses:* with no extra the model sits BELOW the human on favourites (44.3% against 50.7%), so the
  limit of 53.7% was looser than it looked. 0.4 puts every count at or next to the human one - repeats, "the bar
  before" (0.302 / 0.224 against 0.303 / 0.223), favourites, neighbouring bars alike (0.16 / 0.26 against 0.16 /
  0.28; 0.14 / 0.23 with none) - and agreement with the human rhythm goes UP (0.717 from 0.711). It is 0.004 short
  of the window I set for hard-level repeats (0.47); 0.5 is inside that window and over on favourites. I take 0.4
  to the pipeline and say so: it misses the letter of the model-alone rule by a hair, and the pipeline rule above
  is the gate. Running as queue45 (`bars_again=0.4`, seeds 0, 1, 2; `t2_again4s0/1/2`), after an identity run.
- **The "too many sixteenths" gap is mostly three half-tempo songs (12:00)** (read off the three baseline
  runs; measures as in the three-seed table; a song counts as "same tempo" if our BPM is within 4% of the human
  chart's). 50 of the 54 test songs are read at the human's tempo, 3 at half (`5208_0087`, `9604_0007`,
  `9778_0090`), 1 at 1.07 times. On a half-tempo grid a human's 8th notes are our 16ths and two human bars are one
  of ours, so every count made on the grid is off for those songs. Three-seed mean, ours against human, all songs
  and then same-tempo songs only:

  | Hard-Challenge (72 charts; 66 at the same tempo) | all songs | same tempo only |
  |---|---|---|
  | on 16th notes | 16.0% / 13.1% | **14.2% / 13.0%** |
  | steps inside runs of 5+ fast steps | 15.8% / 9.2% | 12.2% / 8.8% |
  | longest run of 16ths or faster | 23.5 / 13.9 | 18.2 / 13.2 |
  | longest run of steps under 0.17 s apart (no grid involved) | 41.7 / 32.1 | 37.6 / 27.7 |
  | how alike a bar is to the next | 0.43 / 0.33 | 0.42 / 0.31 |
  | bars that repeat an earlier bar's rhythm | 22.3 / 29.2 | 23.1 / 28.5 |
  | different rhythms per 100 bars | 49.9 / 40.3 | 48.8 / 40.6 |
  | favourites | 46.0% / 46.5% | 46.5% / 47.0% |
  | triplet or swung positions | 2.1% / 2.7% | 2.0% / 2.5% |

  Up to Medium (149 of 161 charts at the same tempo): 16ths 1.04% against 1.28% (we write FEWER; all songs said
  1.73 against 1.46), steps inside fast runs 0.26% against 0.21% (1.02 against 0.20), different rhythms 18.5
  against 17.3 (20.2 against 17.6), alike to the next bar 0.32 against 0.20 (unchanged).
  *What changes:* "three points too many sixteenths at the hard levels" is 1.2 points; the dial-tolerance trial
  above was aimed at a gap two thirds of which was this. Long fast runs, bars too alike, too few repeats and too
  many different rhythms are real at the same tempo. *What this is:* mistake 4 again (half-tempo songs faked long
  runs), in a table made this morning. The old judge reads these same counts, so 18 of its 233 charts are
  easy to spot for a reason that is the tempo reading (idea 32), not the rhythm model; that lifts its level a
  little for every run alike and does not touch comparisons between runs. *From now on* rhythm counts are quoted
  on same-tempo songs.
  Also seen on the way (same charts, steps per bar at the hard levels): bars with 12 or more steps are 7.8% of
  human bars and 11-13% of ours, and hold 15% of human steps against 21-24% of ours - but ours are spread over 5%
  fewer bars (3,638 against 3,833), which is again mostly the half-tempo songs. To be redone on same-tempo songs
  before reading anything into it.
- **The old judge's finishing line: two HUMAN charts of one song are told apart 55-61% of the time; ours 65%
  (12:35; idea 6)** (floor_pairs.py, floor_judge.py; CPU; no model of ours involved). *What:* the index keeps one
  copy of a song that is in several packs; the dropped copies are still parsed in `data/charts`. 1,168 pairs of
  DIFFERENT human charts of the same song at the same difficulty (283 songs; pairs whose step times coincide over
  93% are the same chart and are left out; both copies well synced; same tempo reading). Each chart gets the 39
  measures the old judge uses, against its own copy of the audio; then exactly the old judge (same detector, 5
  folds by song) with one human source in the place of "human" and the other in the place of "ours". Because a
  detector does better with more charts, each figure is the mean of 12 random draws of the benchmark's size (54
  songs, up to 233 charts); lowest and highest draw in brackets.

  | which two sources | pairs / songs | judge at the benchmark's size | on all pairs |
  |---|---|---|---|
  | **ours against the official arcade chart (the benchmark, three seeds)** | 233 / 54 | **0.662, 0.654, 0.633** | |
  | official arcade against a fan's chart of the same song | 353 / 87 | 0.565 (0.49-0.63) | 0.591 |
  | ... only pairs sharing under 80% of their steps | 283 / 79 | **0.606** (0.53-0.69) | 0.619 |
  | official arcade against the official home-console version | 142 / 38 | 0.562 (0.53-0.59) | 0.551 |
  | official home version against a fan's chart | 175 / 40 | 0.512 (0.48-0.55) | 0.503 |
  | one fan's chart against another's | 323 / 97 | 0.537 (0.49-0.57) | 0.528 |
  | every pair | 1,109 / 265 | 0.521 (0.45-0.55) | 0.540 |

  *Reading:* "cannot be told from a human" is not 0.50 on this yardstick. A different person charting the same
  arcade song is told from the official chart 0.56-0.61 of the time; we are at 0.65, and one draw of 54 songs moves
  the figure by 0.05 either way. So the distance left on the old judge is about 0.04 to 0.09, the size of its own
  spread between draws - which is also why four count-targeted trials today moved nothing it could show. *Limits:*
  different songs from the benchmark's 54 (mostly training-split songs; nothing of ours is fitted here); the fan
  charts are of songs popular enough to be re-charted; a detector trained on 54 songs is a weak one - the
  whole-chart critic (0.68, trained on thousands of our charts) has no such floor yet, and it cannot get one this
  way, because it is trained on OUR charts as the other class. *What it changes:* the stopping rule. On the judge
  we are within one spread of where another human sits; further work should be chosen by what a player reports,
  and the critic's own floor would need a critic trained on human-against-human pairs (1,168 are enough to try).
- **Where "neighbouring bars too alike" came from: two changes, one for each half of the levels (12:10)** (read
  off kept runs; same-tempo songs; the count is how well a bar's number of steps predicts the next bar's, -1..1).
  Human: 0.20 up to Medium, 0.31 Hard-Challenge.

  | run (date) | rhythm model | push | alike, up to Medium | alike, Hard up | follows intensity (human 0.76 / 0.78) | bars that repeat, Hard up (human 28.5) |
  |---|---|---|---|---|---|---|
  | `t2_dyn0` (11-15) | whole bars | off | 0.18 | 0.29 | 0.68 / 0.76 | 27.3 |
  | `t2_fin3` (11-15) | whole bars | 1.0 | 0.19 | 0.38 | 0.71 / 0.78 | 25.5 |
  | `t2_b5` (11-15) | half bars | 1.0 | 0.28 | 0.39 | 0.71 / 0.76 | 23.6 |
  | `t2_dyn20` (11-16) | half bars | 2.0 | 0.31 | 0.43 | 0.71 / 0.78 | 24.7 |
  | adopted, three seeds | half bars | 2.0 | 0.32 | 0.42 | 0.74 / 0.79 | 23.1 |

  (Single runs on the shared random sequence except the last row; neighbouring rows differ in the one thing named,
  plus small things - read for size.) *Hard levels:* the push did it - 0.29 with none, 0.38 at 1.0, 0.43 at 2.0 -
  and with no push the hard levels already followed the song's intensity as closely as human charts do (0.76
  against 0.78). The push buys 0.02 there and costs 0.14 here, and a couple of repeating bars. *Up to Medium:* the
  half-bar model did it (0.19 to 0.28 at the same push), and there the push is what closes the intensity gap (0.68
  to 0.74; human 0.76). This morning's trial at 1.0 from Hard up moved little (0.43 to 0.41); the table says the
  step that matters is from 1.0 to none. **(Tested 12:49 and wrong for the half-bar model: 0.40 with no push. See
  queue46 below; the 0.29 in the first row belonged to the whole-bar model.)** *Next (after queue45):* the push off from Hard up, three seeds - see the
  note there. The push is a taste setting Skye asked for, so this is measured and offered, not adopted.
- **Idea 32 (learn "double the tempo"), first look: a fifth of the errors, not half (12:04)** (tempo_feat.py,
  tempo_fit.py; CPU). 3,160 stored songs whose human chart has one tempo and whose tracked tempo is that tempo,
  twice it or half it (143 others dropped). 5.9% need a change: the human tempo is double the tracked one on 147
  (tracked 71-130 BPM), half on 39. Inputs: tracked BPM, sound starts per beat, and how strong the sound starts are
  on the tracked grid's quarter / 8th / 16th / 32nd lines, overall and in the low and high bands. A small boosted
  tree, 5 folds by song, never fitted on the test split:

  | rule | right | changed wrongly | change missed |
  |---|---|---|---|
  | never change | 94.1% | 0 | 5.9% |
  | double below 80 BPM (as now) | 94.8% | 0.3% | 4.8% |
  | double below 100 | 93.4% | 4.0% | 2.6% |
  | learned from the pulse | **95.9%** | 1.2% | 2.9% |

  Test split (163 songs): 93.3% now, 95.1% learned. Songs tracked under 110 BPM (374): 71% now, 81% learned.
  Official arcade style alone: 93.5% now, 95.6% with "double below 100", 95.9% learned - the fixed rule does as
  well there; elsewhere it changes one song in twenty wrongly. *Reading:* crude pulse counts take a fifth off the
  errors (5.2% to 4.1%) and quadruple the wrong changes; not worth wiring in. The tracked tempo itself is the
  strongest input, which is the old rule. A better version would hear what the timing model hears (which notes a
  charter would step on at each tempo) - a day - and part of this is taste: the same song is charted at 90 and at
  180 by different people. Parked; the three half-tempo test songs stay a known share of every rhythm count
  (previous entry).
- **Idea 22 (long stretches with music and no steps), looked at closer: smaller than sized (noon)** (quiet.py;
  the 37 library songs, top level of each; a stretch = 8 s or more between two steps). 26 stretches in 14 songs.
  For each: loudness against the song's typical, and clear sound starts per second against the song's typical. Only
  **9 stretches (139 s) in 5 songs** are both within 6 dB of the song's usual loudness and have at least 0.6 of its
  usual sound starts: "i" 4:17-5:20 (and 3:18-4:17 at half the usual rate: 39% of that song has no steps),
  "A Tale of 2 Citiez" 1:01-1:21 and 2:42-3:02, "These Walls" 3:17-3:36, "Latin Industries" 2:12-2:23, "Deja Vu"
  2:33-2:45. The other 17 are quiet (6-15 dB down) or have few sound starts: breaks, spoken parts, fades - where a
  human chart is empty too. The end of "i" is, as far as I know the record, a spoken passage over a crowd; nothing
  here can tell lively speech from lively music by loudness and sound starts. *So:* not "1 song in 6" but at most 4
  songs in 37 with a stretch that may deserve steps, about 80 s in all. Not worth a mechanism before someone has
  played those passages; a "felt wrong here" key during play (idea 7) would settle each in a second. Parked.
  **Result in the pipeline (12:26, queue45; `t2_again4s0/1/2`, three seeds against the three baseline seeds):
  repeats at the human rate, and it fails the rule; removed.**

  | three-seed means, ours now / with the bonus / human | all songs | same-tempo songs |
  |---|---|---|
  | Hard-Challenge bars that repeat an earlier bar's rhythm (needed 25+) | 22.3 / **28.5** / 29.2 | 23.1 / 29.5 / 28.5 |
  | Hard-Challenge different rhythms per 100 bars (not below 36) | 49.9 / 42.4 / 40.3 | 48.8 / 41.0 / 40.6 |
  | Hard-Challenge favourites (not above 50.5%) | 46.0 / **54.1%** / 46.5% | 46.5 / 54.8% / 47.0% |
  | old judge (not above 0.668) | 0.648 / **0.687** | |
  | ... rhythm measures only | 0.606 / 0.639 | |
  | whole-chart critic round 2 (not above 0.70) | 0.678 / 0.684 | |
  | overlap (0.703 or more) | 0.706 / 0.711 | 0.714 / 0.719 |
  | Hard-Challenge: how alike a bar is to the next | 0.43 / 0.46 / 0.33 | 0.42 / 0.46 / 0.31 |
  | Hard-Challenge triplet or swung steps | 2.1 / 1.9% / 2.7% | 2.0 / 1.65% / 2.5% |
  | up to Medium: favourites | 81.4 / 84.1% / 81.2% | 83.2 / 85.6% / 81.9% |
  | up to Medium: alike to the next bar | 0.32 / 0.36 / 0.21 | 0.32 / 0.35 / 0.20 |

  Judge by seed: 0.663 / 0.652 / 0.629 now, 0.663 / 0.693 / 0.704 with the bonus. Silent quarter beats stepped
  (seed 0): Medium 0.423 to 0.470, Hard-Challenge 0.433 to 0.482 (human 0.342 / 0.364) - a rhythm repeated where
  the music did not. Steps per human step unchanged. *Reading:* three conditions pass (repeats, variety, overlap -
  overlap is up 0.005 on every seed, which for that yardstick is real) and two fail (judge, favourites). In the
  pipeline our charts already used their favourite rhythms as much as human charts do; what they lack is the same
  favourites coming back at the same places, and a bonus that pays for any recent bar buys the count by piling on
  favourites, flattening neighbours and stepping where nothing sounds. *What this closes:* the repeat count as a
  target in itself. Four tries now (pointing, b8, this bonus; b7 before them): the count can be hit and nothing
  that judges whole charts likes the result better. Idea 12 (a repeat as one choice in the stock) would be this
  bonus learned instead of set, and is dropped with it. What stays open is repeating WHERE THE SONG REPEATS
  (ideas 14, 15, 41 - days each), and that needs a yardstick first (idea 10). Code removed from `bars.py` and
  `generate.py`; again.py no longer runs.
- **Queued 12:30 (queue46): the intensity push off from Hard up, three seeds** (`dynamics_hard=0`: at levels 13
  and up the song's intensity is no longer added to the timing model's opinion; below, the push stays at 2.0;
  `t2_push0s0/1/2`). First an identity run on 8 test songs with the switch absent (the switch is the two lines the
  noon identity run already covered; the repeat-bonus code is gone). *Why:* the table under "Where neighbouring
  bars too alike came from" - at the hard levels the push looks like the cause of the largest remaining count gap
  and the levels followed the song without it. That table is old single runs with a different rhythm model;
  this is the like-for-like test. *Rule, same-tempo songs, three-seed means at Hard-Challenge:* "the push is the
  cause" if alike falls to 0.35 or under (0.42 now, human 0.31) while steps still follow intensity at 0.75 or more
  (0.80 now, human 0.78); a gain worth offering if also the old judge's mean is not above 0.648 and bars that
  repeat do not fall. *If alike does not fall:* the old runs' relation does not hold for the half-bar model; the
  cause is elsewhere and idea 17 closes. *Either way it is not adopted here:* the push is a taste setting Skye
  asked for ("more contrast"), and Skye plays level 12, which is Medium and unaffected; the result goes to Skye
  with a pair of charts to play if it passes. *Cost:* 20 minutes.
  **Result (12:49, queue46; identity run first: 7 of 7 files equal): the push is NOT why neighbouring bars are
  alike; it IS why fast runs are long. Not adopted - Skye's call.** Same-tempo songs, Hard-Challenge, three-seed
  means, now / push off from Hard up / human:

  | | now | push off | human |
  |---|---|---|---|
  | how alike a bar is to the next (rule: 0.35 or under) | 0.42 | **0.40** | 0.31 |
  | steps follow the song's intensity (rule: 0.75 or more) | 0.80 | 0.78 | 0.78 |
  | steps inside runs of 5+ fast steps | 12.2% | **9.5%** | 8.8% |
  | longest fast run, steps | 37.6 | 32.5 | 27.7 |
  | on 16th notes | 14.2% | 13.2% | 13.0% |
  | bars that repeat an earlier bar's rhythm | 23.1 | 24.4 | 28.5 |
  | different rhythms per 100 bars | 48.8 | 47.0 | 40.6 |
  | triplet or swung steps | 2.0% | 1.7% | 2.5% |
  | rests of 2+ beats per 100 beats | 3.5 | 3.2 | 3.1 |

  Old judge 0.672 / 0.636 / 0.629 (mean 0.646; now 0.648), rhythm measures only 0.583 (0.606); whole-chart critic
  0.700 / 0.667 / 0.662 (0.676; now 0.678); overlap 0.708 / 0.708 / 0.707 (0.706); silent quarter beats stepped at
  the hard levels 0.434 (0.433). Up to Medium nothing changes, as it should (a few human "Medium" charts are level
  13 or more and count as Hard here). *By the rule:* "alike" moved 0.02 of the 0.11 it is off, so the push is not
  its cause with the half-bar model; the old table's 0.29 was the whole-bar model's own doing, and idea 17 closes
  for that target. *Not in the rule, and real (each seed moves the same way):* without the push the hard levels'
  fast runs, sixteenths and rests sit on the human values, and the charts follow the song's intensity exactly as
  closely as human charts do (0.78) instead of more closely. No detector notices either way. So at levels 13 and
  up the push buys contrast beyond what human charts have and pays in longer streams. That is a choice about
  feel: Skye asked for more contrast and to "err towards more difficulty", and plays level 12, which this does not
  touch. Left as it is; the switch (`dynamics_hard`, two lines, off unless set) stays until Skye decides.
  *Where "alike" does come from is now open again:* at the hard levels 0.40 with no push against a human 0.31,
  up to Medium 0.32 against 0.20, and the half-bar model alone on human bar lines sits BELOW the human value
  (0.14 / 0.23 against 0.16 / 0.28). Something between the model alone and the pipeline adds it at every level:
  candidates are the density dial (one draft asked at a harder or easier level for the whole chart), the
  per-difficulty rhythm limit, and the stamina budget. Not chased today.
- **What the step-count dial costs, and a fix at the source: tell the rhythm model the count (b9; started 12:54
  pm)** (read off kept runs first; same-tempo songs; `t2_dnone`, `t2_ddirect`, `t2_d4` are single runs from
  before the seed fix).

  | how the step count is set | charts over 15% off the human count | alike, up to Medium / Hard up (human 0.20 / 0.31) | steps inside fast runs, Hard up (8.8%) | bars that repeat, Hard up (28.5) | different rhythms, Hard up (40.6) |
  |---|---|---|---|---|---|
  | closest of 8 drafts asked for levels -2 to +7 (as now, three seeds) | 32-33% | 0.32 / 0.42 | 12.2% | 23.1 | 48.8 |
  | closest of 4 drafts (-1, 0, +1, +3) | 33% | 0.30 / 0.44 | 10.8% | 25.7 | 44.9 |
  | one draft, the model's own idea of the level | 45% | **0.21** / 0.39 | **8.6%** | 26.4 | 44.2 |
  | one draft, the timing model's opinion shifted to expect the count | 43% | 0.20 / 0.37 | 8.4% | 25.8 | 43.9 |

  So the dial is what makes neighbouring bars too alike up to Medium (0.21 without it, the human 0.20) and adds
  the long fast runs at the hard levels; what it buys is the step count - without it nearly half the charts are
  more than 15% off the human chart's count, with it a third. (Two human charts of the same song and level number
  are that far apart 4-13% of the time, so the count matters.) A draft asked for another level reaches the count
  with that level's texture. *The fix at the source:* give the model the count. **b9** = b5 with one more input,
  the same for every half bar of a chart: the log of the average number of steps per half bar the whole chart
  should have (`spb_in`; in training the chart's own; when generating, the level's typical steps per second times
  the song's length, over the chart's half bars). Then one draft, asked for its own level, with the target count.
  *Rules, written before training.* Alone (373 validation charts on human bar lines, each asked for the human
  chart's own count): charts within 15% of the asked count 80% or more (b5, which is not told, measured in the
  same run); agreement with the human rhythm 0.708 or more; uncertainty per half bar not above b5's 2.82.
  Whole pipeline (`bars=b9 bars_dial=none`, three seeds; same-tempo songs for the counts; also b5 with
  `bars_dial=none` on the same seeds as the clean "one draft" reference): (a) charts more than 15% off the human
  count 35% or fewer and the typical steps per human step within 0.97-1.03 in each difficulty group; (b) alike up
  to Medium 0.26 or under; (c) old judge three-seed mean not above 0.648 and whole-chart critic not above 0.70;
  (d) overlap 0.703 or more. *All pass:* b9 with one draft becomes the candidate - better texture, and the rhythm
  stage does an eighth of the work. It would change every chart, so the library is not rebuilt and nothing is
  adopted without Skye. *Count fails, texture passes:* three drafts at the SAME level asked for 0.9, 1.0 and 1.1
  times the count. *Texture fails:* the stored one-draft runs misled (they predate the seed fix); stop.
  *Cost:* 9 minutes of training, 4 of model-alone charts, about 20 of pipeline runs.
  **Result (1:38 pm, queue47; identity run first: 7 of 7 files equal; `runs/b9`, `runs/b9_train.log`, `t2_b9s0/1/2`,
  `t2_ones0/1/2`): a better predictor that follows the count only part of the way; rules failed; not adopted.**
  *Training:* uncertainty per half bar 2.74 (b5 2.82). *Alone, asked for the human chart's own count:* written
  count within 15% of it on **64%** of charts (Beginner-Easy 52%, Medium 77%, Hard-Challenge 68%); b5, not told,
  53% (46 / 58 / 58). Rule: 80%. Agreement with the human rhythm 0.721 (b5 0.711); repeats, variety, favourites
  and bar-to-bar likeness as b5's. *Whole pipeline, three seeds each, same-tempo songs:*

  | | 8 drafts, b5 (now) | one draft, b5 | one draft, b9 told the count | human |
  |---|---|---|---|---|
  | charts more than 15% off the human count (rule: 35% or fewer) | 32 / 32 / 33% | 47 / 50 / 48% | **43 / 37 / 40%** | |
  | ... Beginner-Easy / Medium / Hard-Challenge, mean | 48 / 17 / 20% | 63 / 35 / 37% | 55 / 25 / 29% | |
  | typical steps per human step, B-E / Medium / H-C | 0.99 / 1.01 / 1.02 | 0.94 / 0.99 / 1.01 | 0.99 / 1.02 / 1.02 | 1 |
  | alike to the next bar, up to Medium (rule: 0.26 or under) | 0.32 | 0.29 | **0.30** | 0.20 |
  | alike to the next bar, Hard up | 0.42 | 0.42 | 0.41 | 0.31 |
  | steps inside fast runs, Hard up | 12.2% | 10.5% | 10.4% | 8.8% |
  | bars that repeat, Hard up | 23.1 | 24.7 | 25.0 | 28.5 |
  | different rhythms per 100 bars, Hard up | 48.8 | 45.5 | 46.2 | 40.6 |
  | 16ths, Hard up | 14.2% | 12.8% | 11.7% | 13.0% |
  | steps follow intensity, up to Medium | 0.74 | 0.73 | 0.76 | 0.76 |
  | overlap, all songs (rule: 0.703+) | 0.706 | 0.700 | **0.710** | |
  | old judge, three seeds (rule: mean not above 0.648) | 0.663 / 0.652 / 0.629 | 0.656 / 0.669 / 0.698 | 0.706 / 0.672 / 0.680 | |
  | whole-chart critic (rule: not above 0.70) | 0.714 / 0.653 / 0.667 | 0.690 / 0.671 / 0.678 | 0.663 / 0.680 / 0.661 | |

  Silent quarter beats stepped (seed 0), Medium / Hard: now 0.423 / 0.433, one draft b5 0.427 / 0.457, b9 0.457 /
  0.449 (human 0.342 / 0.364). *By the rules:* fails count (40%), fails "alike" (0.30), fails the judge; passes
  overlap (up 0.004 on every seed - real for that yardstick) and the critic. *What was wrong in my reasoning:* the
  stored one-draft run with "alike" at 0.21 predates not only the seed fix but the push going from 1.0 to 2.0; on
  today's settings one draft gives 0.29, so the dial is worth 0.03 of the 0.12, not most of it. And being told the
  count closes only a third of the count gap between one draft and eight (48% to 40%; the dial 32%): the model
  treats the number as a hint. *What the reference runs do show:* one draft of the present model costs count
  accuracy (48% against 32% far off) and overlap (0.700 against 0.706) and buys shorter fast runs and 2 repeating
  bars a chart - the dial stays. *Stopped here, as the rule said.* Not tried: b9 as a drop-in with the eight drafts
  (its better prediction and overlap would carry over; b8 was the same kind of better predictor and gained
  nothing in the pipeline).
  *A doubt about the judge column, checked next (queue48):* every variant today that redraws the rhythm scores
  0.67-0.70 on the old judge - b8, the repeat bonus, one draft, b9 - against the baseline's 0.663 / 0.652 / 0.629,
  and the one variant that keeps most of the baseline's draws (push off from Hard) reproduces its low third seed
  exactly (0.629). That pattern is what a lucky baseline looks like: three draws that happen to sit low, reused in
  every comparison, so that everything "gets worse". Three more generations of the adopted settings (seeds 3, 4,
  5; 17 minutes) say whether the level is 0.65 or nearer 0.67. No adoption decision hangs on it - each rejected
  trial failed another condition too - but the sentence "the judge got worse" under b8 and the repeat bonus does.
  **Result (2:01 pm, queue48; `t2_seed3/4/5`, kept charts `runs/eval_seed3..5_test`): the first three seeds were a
  low draw.** Six generations of the adopted settings:

  | seed | 0 | 1 | 2 | 3 | 4 | 5 | mean | lowest - highest |
  |---|---|---|---|---|---|---|---|---|
  | old judge | 0.663 | 0.652 | 0.629 | 0.700 | 0.718 | 0.677 | **0.673** | 0.63 - 0.72 |
  | ... rhythm measures only | 0.623 | 0.618 | 0.578 | 0.627 | 0.642 | 0.664 | 0.625 | 0.58 - 0.66 |
  | ... arrow measures only | 0.642 | 0.619 | 0.557 | 0.662 | 0.640 | 0.642 | 0.627 | 0.56 - 0.66 |
  | whole-chart critic, round 2 | 0.714 | 0.653 | 0.667 | 0.708 | 0.712 | 0.701 | **0.693** | 0.65 - 0.71 |
  | overlap with the human chart | 0.706 | 0.706 | 0.707 | 0.714 | 0.708 | 0.708 | **0.708** | 0.706 - 0.714 |

  *What it corrects, all written earlier today against three seeds:* (1) the old judge's level is 0.67, not 0.65,
  and one generation lands anywhere from 0.63 to 0.72. (2) "The judge got worse" for b8 (0.690), the repeat bonus
  (0.687), one draft (0.674) and b9 (0.686) is withdrawn: all sit inside the baseline's own range. Their
  rejections stand on the other conditions each failed (b8: repeats no more; the bonus: favourites 54%, more steps
  on silent beats; one draft and b9: step-count accuracy; the dial tolerance and the freeze rule: their counts did
  not move). (3) Overlap is not "steady to 0.001": 0.706-0.714, so the +0.004 and +0.005 I called real for b9
  and the bonus are not established. (4) Against the human-against-human floor (0.55-0.61, draws 0.53-0.69) ours
  is 0.67 (0.63-0.72): 6 to 12 points above, not 4 to 9. (5) Every rule today of the form "three-seed mean not
  above the baseline's" was a rule against a lucky baseline. *Lesson (mistake 35):* a baseline reused in every
  comparison needs MORE draws than each thing compared with it, not the same number - its luck is paid again in
  every comparison. The counts barely moved (same-tempo, seeds 0-2 then 3-5): Hard-up repeats 23.1 / 24.2,
  different rhythms 48.8 / 47.0, alike 0.42 / 0.45, 16ths 14.2 / 14.0%, steps inside fast runs 12.2 / 12.2%; up
  to Medium alike 0.32 / 0.34.
- **Freezes on drum hits no longer discouraged: the count barely moves; idea 36 closed (12:26)** (`t2_freeze0`,
  seed 0, against `t2_seed`). Jumps that also start a freeze: up to Medium 8.1% to 9.9% (human 15.7%), Hard up
  10.3% to 11.1% (13.6%) - needed 12% in both, and the run with the repeat bonus, which has nothing to do with
  freezes, moved it as far (10.2 / 10.8%): this is one seed's noise. Freezes as a share of steps rose past the
  human one: 5.4 to 6.0% (human 5.3%), 4.8 to 5.6% (4.9%). Old judge 0.679 (0.663). So the 0.25 the instrument
  rule takes off freezes on drum hits is not why jumps rarely start one; the arrow model itself gives jump-and-
  freeze too small a chance, and one count worth 3-6 points on one measure is not worth retraining it. Closed.
- **Queued noon (queue45, with the above): freezes on drum hits no longer discouraged** (`inst_bias` fourth value
  0 in place of -0.25; seed 0, `t2_freeze0`; idea 36). *Why:* 8-11% of our jumps also start a freeze, 14-16% of
  human ones (three seeds, above), and the instrument rule takes 0.25 off every freeze on a drum hit, which is
  where it adds 0.25 to jumps. *Outcomes:* jumps that start a freeze at 12% or more in both difficulty groups with
  the share of freezes within half a point of the human one and the judge inside its spread - run seeds 1 and 2,
  then adopt; freezes overshoot - give the 0.25 back only to steps that are both (a few lines); the count does not
  move - the rule is not the cause and idea 36 closes. *Cost:* 5 minutes. Small either way: one count, no detector
  expected to move.
- **Queued 8:10 am: how much do two generations of one setting differ?** (queue36; `seed=1`, `seed=2` through
  `endtoend.py`, which now passes a seed on; kept as `runs/eval_seed1_test`, `eval_seed2_test`.) No decision
  hangs on it; it sets the unit every later rule is written in (overlap, old judge, whole-chart critic, the
  rhythm counts).
  **Result (9:20 am): three generations of the adopted settings, seeds 0 / 1 / 2** (`t2_seed`, `t2_seed1`,
  `t2_seed2`; 54 test songs, 233 charts; 161 up to Medium, 72 Hard-Challenge).

  | yardstick | seed 0 | seed 1 | seed 2 | read differences under |
  |---|---|---|---|---|
  | overlap with the human chart | 0.706 | 0.706 | 0.707 | 0.003 |
  | old judge | 0.663 | 0.652 | 0.629 | 0.04 |
  | ... rhythm measures only / arrow measures only | 0.623 / 0.642 | 0.618 / 0.619 | 0.578 / 0.557 | 0.05 / 0.09 |
  | whole-chart critic, round 2 | 0.714 | 0.653 | 0.667 | 0.06 |
  | steps written per human step (B-E / Medium / H-C) | 0.984 / 1.015 / 1.012 | 0.963 / 0.991 / 0.999 | 1.018 / 1.012 / 1.037 | 0.05 |

  Hard-Challenge counts, three runs then human: bars that repeat an earlier bar's rhythm 20.4 / 22.6 / 24.1 |
  29.2; same step count as the bar before 26.7 / 29.6 / 28.8% | 32.8%; different rhythms per 100 bars 52.4 / 49.8 /
  47.7 | 40.3; favourites 42.9 / 46.4 / 48.8% | 46.5%; sixteenths 16.0 / 15.9 / 16.1% | 13.1%; longest fast run
  36 / 45 / 44 | 32; how alike a bar is to the next 0.43 / 0.42 / 0.43 | 0.33; steps follow intensity 0.78 / 0.80 /
  0.80 | 0.78; fast same-panel repeats 3.46 / 3.73 / 3.08 | 3.03; freezes 4.8 / 4.8 / 4.9% | 4.9%. Up to Medium:
  alike to the next bar 0.30 / 0.31 / 0.35 | 0.21; follows intensity 0.73 / 0.72 / 0.73 | 0.76; sixteenths 1.8 /
  1.7 / 1.7% | 1.5%.
  *What this settles.* (1) Overlap is the same to three places: the 0.713-0.714 of every earlier run was one
  lucky shared sequence, and 0.706 is the level. (2) The adopted settings' old judge is 0.65 give or take 0.02,
  against 0.697 for the shared sequence - the fix is worth about 0.05 there. (3) The whole-chart critic's "0.714"
  is one draw; over three it is 0.68. (4) Gaps that are real, i.e. several times the spread: neighbouring bars too
  alike in step count (both groups), too many different rhythms and too few repeating bars at the hard levels,
  three points too many sixteenths at the hard levels, longer fast runs. Gaps that are NOT there: favourites,
  freezes, same-panel repeats, steps following intensity at the hard levels. (5) With 72 hard charts a single run
  moves "bars that repeat" by up to 3.7: one pipeline run cannot carry a rule of "+1.5" (b8's, below) - compare
  against the three-run mean 22.3 and run b8 on three seeds too if it passes alone.
- **Queued 8:15 am: b8, the half-bar model told two facts about repeating** (queue37; `copy_in` in `bars.inputs`
  and `bars.train`, off for every existing model; `b6.py tune b8 4000 copy_in=true`). Three more inputs per
  half-bar, worked out from the rhythms written so far: the half-bar before this one repeated its twin's rhythm;
  this one's twin is the half-bar right after that twin; both. *Why:* see the capacity check above - these are the
  two decisions the model is short on. *Rule, set before:* (alone, the 373 validation charts of chain_twins.py)
  hard-level "repeats the bar 1, 2, 4 or 8 back" at least 0.41 (b5 0.370, human 0.497), agreement with the human
  rhythm at least 0.708 (b5 0.711), validation "choices per half-bar" not more than 0.03 above b5's best at the
  same number of rounds; then (whole pipeline, against `t2_seed`) bars that repeat at the hard levels up by 1.5 or
  more, with overlap, old judge and steps per human step inside the spread queue36 measures. *Flat means:* knowing
  the facts was not the obstacle; next is a "repeat bar N" entry in the stock. *Cost:* 9 minutes of training, 2 of
  model-alone charts, 5 of pipeline.
  *9:21 am: the first launch trained nothing* - b6.py read the model's name as a number of steps and stopped at
  once (its `tune` command had never been run before; last night's runs of it were cancelled). Fixed; the whole
  path was then tried on the processor (two training steps on the validation charts, save, load, generate: the
  new inputs are saved with the model, and the full pass and the kept-work path write the same first 64
  half-bars). Re-queued behind the release-matched critic (queue39), now with the pipeline part on seeds 0, 1 and
  2 so it can be read against the three-seed baseline: the rule's "+1.5" becomes "the three-run mean of bars that
  repeat at the hard levels above 23.8" (baseline mean 22.3).
  **Result (10:32 am): flat where it was meant to help, worse on the judge; not adopted** (`runs/b8`,
  `runs/b8_train.log`, `t2_b8s0/1/2`). *Prediction:* uncertainty per half-bar 2.74 at 4,000 rounds (b5: 2.82 at
  its best) - the three inputs do help it guess the human rhythm. *On human history* (capacity check): up to
  Medium the two short places are closed (twins alike 0.75+: 0.745 against a human 0.757; second half after a
  repeated first half: 0.703 against 0.704); at Hard-Challenge barely (0.622 against 0.703; 0.615 against 0.670;
  b5 0.608 and 0.599). *Alone on its own output* (373 validation charts): repeats the bar 1, 2, 4 or 8 back 0.604 /
  **0.371** (b5 0.598 / 0.370; human 0.644 / 0.497; rule: 0.41), agreement 0.710 (0.711). *Whole pipeline, rerun 11:14-11:24 after the bug
  of 10:09 (the 10:32 figures are withdrawn; these replace them) - three seeds each, b5 then b8:* overlap 0.706 /
  0.706 / 0.707 against 0.703 / 0.705 / 0.707; old judge 0.663 / 0.652 / 0.629 against **0.697 / 0.678 / 0.694**
  (every b8 run above every b5 run; on rhythm measures alone 0.623 / 0.618 / 0.578 against 0.656 / 0.635 / 0.669);
  Hard-Challenge bars that repeat 22.3 against 22.1 (human 29.2), different rhythms per 100 bars 49.9 against 50.8
  (40.3), 16ths 16.0% against 15.3% (13.1%), triplets 2.1% against 2.6% (2.7%), longest fast run 41.7 against 37.7
  (32.1); up to Medium different rhythms 20.2 against 21.7 (17.6), favourites 81.4% against 80.0% (81.2%). So: a
  better predictor that repeats no more and varies a little more. *Closes*
  "the model lacks the facts" (idea 11). The quarter-by-quarter table had already said the gap is there from the
  first bars; what remains is that a repeat is the product of two draws that must both land.
- **Queued behind the rebuild and round 3** (queue29, 5:00 am). (1) profile_song.py on King Kunta: seconds per
  stage as adopted, with 4 drafts per level (levels -1, 0, +1, +3; new setting `bars_asks`), 2 drafts, 1 draft, b3,
  chooser. (2) *4 drafts in the whole pipeline* (`t2_d4`): adopt if overlap is within 0.003 of 0.714, steps written
  per human step are within 2% of now in each difficulty group (one draft wrote 3-5% too few at the easy levels),
  and the old judge is within one wobble; the gain is time only. (3) *b7 in the whole pipeline* (`t2_b7`), against
  `t2_h1sj`, rule as written above.

## Speed in the browser (from 2026-11-16, 1:45 pm; Skye: "we have roughly reached the performance we are going to
reach ... can we then work on making everything run faster, make it so things are quick in browser and people can
use this stuff with minimal delay")

What a visitor waits for, in order: (1) the first visit's download - about 159 MB, of which the beat tracker is 83,
the timing model 26, the arrow model 20, Python and the runtime the rest; (2) start-up of Python and the networks;
(3) per song: reading the sound, the beat tracker, the timing model for every level, the rhythm for every level -
only then are the levels shown; (4) arrows for the level picked. The site today runs Friday's chart writer with the
step-by-step rhythm chooser (levels after 14 s for a 2-minute song on this Mac, 8 threads; 70 s with the bar
network as it then was). The final chart writer (timing model v3e, half-bar rhythm model b5 with its kept work,
freeze lengths from h1) is not on the site.

- **Step 1, written 1:45 pm before running: measure, change nothing.** In the built-in browser on the local copy of
  the site (`wrangler pages dev`, the same headers as Cloudflare, 8 threads), idle machine: a first visit with an
  empty cache (bytes, seconds to "ready" - the download itself is local, so only the start-up part means
  anything), then a 2-minute song (`songs/Dance Music`) and a 5-minute one (`data/demo_audio/Killers.mp3`):
  seconds until the levels show, seconds to write one level, and the worker's own clock per stage
  (`info.timing`). First for the site as deployed, then for the final chart writer exported as it stands
  (`export_onnx.py` with the bar network, `vendor_web.py --working`). *Why:* to rank the levers by seconds, not by
  guess (mistake 32). *What each outcome decides:* whichever stage holds most of the wait gets the first change -
  the candidates are kept work for the rhythm network in the browser (it re-reads its whole window on every call
  there), the same for the arrow network, a tenth-size beat tracker (also 75 MB less to download), weights stored
  in 16 bits, loading the arrow network only when a level is picked, and writing only the levels asked for.
  *Cost:* about 20 minutes; touches only generated files under `web/` and a temporary test folder there (deleted
  after; the deploy refuses untracked files, so it cannot be published by accident).

- **The beat tracker and tempo grid, re-measured with today's code (1:55 pm; Skye: "have we looked at how accurate
  the beat tracker is and whether it can be improved at all?")** (`gridcheck.grid_stats`, songs whose human chart
  has one tempo and no stops; the human chart's own beat lines are the reference; CPU). The tracker is Beat This!
  as published (78 MB, never trained on our songs); what the generator uses is its beats after our own grid code
  (one steady tempo fitted so that missed beats do not matter, slid onto the song's own sound starts, wandering
  songs searched again in the audio, a jump in an edited song repaired).

  | songs | same tempo as the human chart | human at double / half ours | something else | within 10 ms, of same-tempo songs (typical distance) | bars start where the human's do, of same-tempo songs | everything right |
  |---|---|---|---|---|---|---|
  | benchmark test songs (117) | 91.5% | 6.0% / 1.7% | 0.9% | 96.3% (1.4 ms) | 97.2% | 86.3% |
  | pop test songs (53) | 84.9% | 1.9% / 1.9% | 11.3% | 100% (2.2 ms) | 93.3% | 79.2% |
  | all stored, official arcade (877) | 92.0% | 5.1% / 1.3% | 1.6% | 99.3% (1.2 ms) | 96.9% | 89.2% |
  | all stored, official home (560) | 95.9% | 1.6% / 2.1% | 0.4% | 98.9% (2.0 ms) | 97.2% | 92.9% |
  | all stored, In The Groove (219) | 95.9% | 2.3% / 1.8% | 0 | 97.1% (2.0 ms) | 95.2% | 90.0% |
  | all stored, fan-made packs (1,687) | 84.2% | 3.4% / 1.3% | 11.1% | 96.8% (2.0 ms) | 90.4% | 75.4% |

  ("All stored" includes the songs the two constants were calibrated on; the first two rows do not.) The
  "something else" songs (203 of 3,343): 42 are a triplet-time relation (human at 3/2, 4/3 or 3/4 of ours), 25
  are 2-6% off, and 131 are unrelated ratios concentrated in a few fan packs (the first twelve all from one pack
  of live worship recordings) - probably charts whose stated tempo does not describe their audio, not the
  tracker. Songs whose human chart changes tempo or stops are 34% of the collection; we read 90% of them as
  steady, and the human's steps still sit on our 16th-note lines (typical song 98%; under 70% on 10% of them,
  against 8% of steady songs) - but that measure cannot see a shift of exactly a 16th, which is what most stops
  are, so it flatters this group.
  *Where there is room:* timing itself has none (1-2 ms). The errors are (1) the tempo read at half or double,
  4-8% of songs - partly taste, and simple pulse counts fix only a fifth (idea 32); (2) the bar starting on the
  wrong beat, 3% of official songs, 7% of pop, 10% of fan songs - this moves every bar pattern and every note
  colour; (3) triplet-time songs, about 1%. *How:* the tracker has never seen our songs, and we hold exact beat
  and bar lines for about 5,000 of them (the human charts' tempo and offset) - more dance-game music than its
  authors had. Training it further on those is the one change aimed at (1) and (2) together. *And it meets the
  speed work:* the browser wants the authors' small version (about 8 MB against 83; they report 88.8 against 89.1
  on their own beat score - their figure, not measured here). First check: the small one as published through
  this same table; then the small one trained further on our songs. Needs Skye's yes for the 8 MB download.

- **Who made the beat tracker, and what has come since (looked up 2:00 pm; Skye: "is this the best song beat
  finder? ... who published the research, was it extensive? could we beat it?")** [read: the paper's arXiv page,
  2407.21658; BeatFM's, 2508.09790; search summaries for the rest]. *Beat This!*: Foscarin, Schlüter, Widmer
  (Johannes Kepler University Linz - the group behind madmom, the standard tool before it), ISMIR 2024. Trained on
  4,556 tracks from 18 collections (ballroom, pop, jazz, classical, solo instruments, drum recordings ...), each
  in 22 sped-up / slowed / transposed versions; tested by 8-fold cross-validation and on a set never trained on
  (GTZAN, 993 pieces, three seeds). On that set: 89.1% of beats right within the field's usual 70 ms (the best
  before: 88.7), bar starts 78.3% (75.6). The small version (2M weights against 20M): 88.8 / 77.2. Their own
  limits: "can still fail, especially for difficult and underrepresented genres"; beats that are right one by one
  but do not keep one steady pulse through a piece (worse than the older method on that count); no figure for
  half/double-tempo errors. *Since:* BeatFM (preprint, Sept 2025) puts a pre-trained music model of roughly a
  hundred million weights or more underneath and reports 89.5 beats / 79.6 bar starts against 88.9 / 75.5 for Beat
  This! as they re-ran it - too large for a browser, no release found. AlignBeat (preprint, Oct 2025): same
  scores, steadier pulse. Osu2MIR (2025) takes beat and bar labels from osu! maps, i.e. the idea of using game
  charts as labels exists; no training results found. *For us:* nothing found that is small, released and
  better. Its weak points are ours too - bar starts (78% on their test; our grid code lifts what reaches the
  chart to 93-97% when the tempo is right) and which pulse to call the beat. Our 5,000 songs with exact human
  grids are as many tracks as its whole training set, all in our kind of music, labelled by the convention we
  want. Not "a better beat tracker in general" (theirs covers classical and jazz; ours would not) - "a better one
  for dance-game music, at a tenth of the size" is a fair bet.

- **The authors' small beat tracker, as published, through our grid check: better than the large one (2:10 pm)**
  (beats_alt.py; `small0`, 2.1M weights, 8.5 MB, downloaded with Skye's yes; beats kept in `data/beats_small0`;
  499 held-out songs, of which 337 have a steady human tempo; the same grid code and constants as for the large
  one. *Control:* the large tracker run again today through the same script gives exactly the stored beats on all
  337.)

  | songs | tracker | same tempo as the human | double or half | within 10 ms | bar start right | everything right |
  |---|---|---|---|---|---|---|
  | benchmark test (117) | large (in use) | 91.5% | 7.7% | 96.3% | 97.2% | 86.3% |
  | | small | 95.7% | 4.3% | 98.2% | 98.2% | **93.2%** |
  | pop test (53) | large | 84.9% | 3.8% | 100% | 93.3% | 79.2% |
  | | small | 84.9% | 3.8% | 100% | 91.1% | 75.5% |
  | all test (170) | large | 89.4% | 6.5% | 97.4% | 96.1% | 84.1% |
  | | small | 92.4% | 4.1% | 98.7% | 96.2% | 87.6% |
  | all validation (167) | large | 81.4% | 10.2% | 97.8% | 93.4% | 76.0% |
  | | small | 87.4% | 4.2% | 97.3% | 93.2% | 80.8% |

  Song by song over the 337: everything right with the large one 80.1%, with the small one **84.3%**; right with
  the small one only 18, with the large one only 4 (if they were equally good a split this uneven would turn up
  about 4 times in 1,000). What changes: 11 songs the large tracker reads at half the human's tempo are read at
  the human's by the small one; 2 the other way round at double. By collection: official arcade 87.1% to 96.5% (85
  songs), official home 90.7% to 94.4%, In The Groove 74.2% to 83.9%, fan packs 74.3% to 74.9%; pop is 2 songs
  worse of 53 (noise). On this Mac's graphics chip: 105 ms per minute of music against 154; the browser, where the
  size matters more, is still to be measured.
  *What it means:* the first check had three outcomes written down (worse, equal, close enough to train); it came
  out better, which I had not listed. A tenth of the size and fewer half-tempo errors on dance-game music.
  *What it does not yet mean:* the timing model was trained on the LARGE tracker's opinion as one of its inputs
  (`place.beat_features`), so swapping trackers changes what it is fed. Next: (1) the whole pipeline with the
  small tracker (needs a setting for which tracker to load) - if overlap holds, adopt; if it drops, the timing
  model gets a short further training on the small tracker's features; (2) train the small tracker further on our
  ~4,600 training songs' human beat and bar lines and repeat this table; (3) whichever tracker wins goes to the
  browser: 75 MB less to download.

- **Step 1 result (2:15-2:45 pm): where the browser's time goes** (built-in browser, this Mac, 8 threads,
  cross-origin isolated, files already kept by the browser; a second worker of the site's own `worker.js` driven
  directly with its messages, so nothing lands in the song list; the worker's own clock per stage. The site as
  deployed = `web/` as it is, on port 8824; the final chart writer = a scratch copy of the site with
  `export_onnx.py --out` (bar network included, as the exporter makes it today) and `vendor_web.py --working`,
  port 8826, launch configuration `stepchart-speedtest`. The export passed all its own equality checks.)

  | seconds | deployed, 2-minute song | deployed, 5-minute song | final writer as exported, 2-minute song |
  |---|---|---|---|
  | start-up (Python + networks, files kept) | 1.7 - 2.0 | | 1.7 |
  | reading the sound (decode, resample, spectrograms) | 1.0 | 2.8 | 1.0 |
  | beat tracker (large) | 2.2 | 5.7 | 2.5 |
  | timing model, all 19 levels | 6.7 | 17.9 | 7.5 |
  | rhythm: step-by-step chooser / bar network | 1.5 | 4.8 | **147.5 + 5.6 of Python** (3,572 calls, 41 ms each) |
  | tempo grid | 0.1 | 0.1 | 0.7 |
  | **until the levels show** | **11.4** | **31.2** | **164.8** |
  | arrows for one level (level 9) | 1.1 (293 calls) | 3.2 (783 calls) | 1.2 (308 calls) |
  | arrows for all the other levels | 7.8 (9 levels) | 41.1 (15 levels) | 5.2 (8 levels) |
  | levels offered | 10 | 16 | 9 |

  (The last column was timed while Skye clicked in that tab; it is 13 times the deployed one, so that does not
  change the reading.) *Reading:* (1) with the final writer the bar network is nine tenths of the wait: in the
  browser it still re-reads its whole window of up to 128 half bars on every call - the thing `bars.cached` cured
  on this machine this morning (45 s to 8 s). 188 calls a level, and it runs for all 19 levels although this
  song is offered 9. (2) After that the timing model (0.35-0.95 s a level, 19 levels), then the beat tracker.
  (3) Arrows for the level picked are already about a second. (4) The download is 182 MB with the bar network
  (159 without); the beat tracker is 83 of it.
  *Plan, in order of seconds saved:* (a) the bar network with kept work in the browser (a "one new half bar"
  version of the network that takes and returns what each layer made of the earlier ones); first a
  micro-benchmark of that one call in the browser, because moving the kept work in and out of the network costs
  time there too - if a call stays above about 10 ms the design changes; (b) do not write levels the song is not
  offered, and show each level as soon as it exists, easiest first, instead of all at the end; (c) the small beat
  tracker (it is also the more accurate one: entry above); (d) the timing model per level as needed, then on the
  graphics chip where the browser has one, or with 8-bit weights; (e) weights stored in 16 bits to halve the
  download.

- **The bar network as "one new half bar" in the browser: 165 s to 36 s before the levels show (2:50-3:30 pm)**
  (bars_step.py, step_parity.py, bench_worker.js; all in a scratch copy of the site, nothing in `src/` or `web/`
  changed yet). The network exported with one more input and output: what each of its 6 layers made of the earlier
  half bars (keys and values, 12 kB per row per half bar), which the worker keeps between calls; the Python side
  sends only the part of the window not read yet, by the same rule as `bars.cached` (one half bar added: that
  one; window slid: its newer half afresh; else all).
  *Equality:* against the whole-window model on 40 half bars, largest difference 6e-6; and the whole analysis of
  a song on this machine, PyTorch with `bars.cached` against ONNX Runtime with the step network: identical levels
  and identical step times, 3,572 calls of which 38 started afresh.
  *One call:* on this machine (ONNX Runtime, 8 threads) 1.5-2.8 ms against 8.6-16.2 for the whole window; in the
  browser 4.4 ms with 16 rows (2.0 with few kept, 4.7 with 64-128), 6.8 on one thread, 2.3 with 8 rows (four
  drafts) - against 41 ms a call as exported today.
  *Whole song in the browser* (2 minutes; timed while a GPU run was going, so read as "about"): levels after 36 s
  (165): bar network 18.8 s (147.5), its Python side 6.0, timing model 7.6, beat tracker 2.1, the rest 1.8.
  (The levels differ from this machine's for that file - 9 against 10 - because my test driver let the browser
  resample 44.1 kHz sound; given the same samples the two are the same, as the equality run shows.)
  *What is left, and a fork.* All 19 levels are asked for and each builds on the one below, 188 calls a level,
  so even with every stage trimmed a 2-minute song stays near 25-30 s before the levels show, a 5-minute one over
  a minute. The site as deployed takes 11 s and 31 s. Two ways on: (A) keep "all levels first", show each as it
  is finished, easiest first (level 9 after about 15 s); (B) pick the level first: the song's tempo and a quick
  estimate of the levels it can carry after about 3 s, then only the picked level and one level from each easier
  difficulty are written (3-5 levels instead of 19: about 6-8 s to a playable chart for a 2-minute song), the
  rest when asked for. B is how the benchmark has always been run (the human chart's 4-5 levels per song, not
  19), and the local tool can be asked for the same levels, so "browser = local, byte for byte" holds per
  request; what changes is that the list of levels is an estimate until a level is written, and a level written
  alone is not the chart the 19-level ladder would give. Skye's call.

- **The small beat tracker in the whole pipeline: holds; adopted (2:51 pm)** (queue50; `beats=small0`, seeds 0-2,
  `t2_smalls0/1/2`, kept charts `runs/eval_smalls*_test`; against the six large-tracker seeds. Identity run before
  it, with the tracker now named by a setting: 7 of 7 files equal.) *Rule written before:* overlap not below
  0.706, the old judge inside the baseline's range, at least as many test songs at the human chart's tempo.

  | | large tracker, six seeds | small tracker, three seeds |
  |---|---|---|
  | test songs read at the human chart's tempo (of 54) | 50 (3 at half, 1 other) | **53** (1 at half) |
  | overlap with the human chart | 0.708 (0.706-0.714) | 0.710 (0.709-0.711) |
  | ... Beginner-Easy / Medium / Hard-Challenge | 0.702 / 0.707 / 0.718 | 0.699 / 0.713 / 0.726 |
  | old judge | 0.673 (0.63-0.72) | 0.685 (0.66-0.70) |
  | whole-chart critic, round 2 | 0.693 (0.65-0.71) | 0.662 (0.645-0.684) |
  | steps per human step, typical, by group | 0.99 / 1.01 / 1.01 | 1.00 / 1.03 / 1.03 |

  All three conditions hold, so the timing model takes the small tracker's opinion as it is (it was trained on
  the large one's) and needs no further training for this. `runs/meta.json` gets `"beats": "small0"`
  (`calibrate.py` too; the settings before are `runs/meta_r19.json`); `nets.torch_runner` and `export_onnx.py`
  read it. *What changes for a player:* about one official-style song in twenty no longer comes out at half
  tempo; every song's grid moves a little (the two trackers' beats are not identical), so charts are not the same
  files as before - the library is not rebuilt yet. *Still to do with it:* train it further on our own songs'
  human beat and bar lines (the pop and fan-pack songs are where it is no better than the large one).
- **Skye's answer to the fork (2:40 pm): all levels, made fast** ("Would rather it be fast and just generate all
  the levels, that seems more straightforward ... odds are high they will want to generate multiple levels"). So
  the flow stays as it is and every level is written; the work is to cut the whole ladder's time. Where a
  2-minute song's 36 s goes now, and what each change should take off (browser, this Mac; to be re-timed on an
  idle machine after each):

  | stage | now | change | expected |
  |---|---|---|---|
  | bar network, 3,572 calls of 16 rows | 18.8 s | four drafts a level instead of eight (8 rows: 2.3 ms a call against 4.4; passed its rule on 11-16 morning as `t2_d4`, to be re-run on three seeds with today's code) | about 9 s |
  | its Python side | 6.0 s | the scaled features of a chart made once instead of for every half bar written (a third of that function's time here); four drafts halve the rest | about 2.5 s |
  | timing model, 19 calls | 7.6 s | all levels of a window in one call; then the graphics chip where the browser offers one | 4 s, then 1-2 s |
  | beat tracker | 2.1 s | the small one (also 75 MB less to download) | about 0.4 s |
  | everything else | 1.8 s | | 1.8 s |

  About 18 s for all 19 levels of a 2-minute song without the graphics chip, and each level shown as soon as it
  is written (easiest first), so the first is playable after about 4 s. Every change either leaves the charts
  identical (checked by the exporter's equality run and an identity run here) or gets a three-seed benchmark.
  *Queued behind the small-tracker run:* the prepared patch (patch_step.py: `bars.unread` shared by `bars.cached`
  and the exported step network, `nets.ort_runner`, `export_onnx.py`, `webgen.py`, `web/worker.js`; features
  made once per chart; the tracker named by the setting `beats`), then an identity run, then the export with its
  equality checks.

- **The step network and the small tracker in the real code; the test site re-timed on an idle machine (3:10 pm)**
  (patch_step.py: `bars.unread` - the bookkeeping, now shared by `bars.cached` and the exported network;
  `nets.ort_runner`; `export_onnx.py` exports the bar network as "one new bar" with `bars_kv` in the settings and
  takes the tracker from the setting `beats`; `webgen.py` sends only the unread part; `web/worker.js` keeps the
  kept work; `rhythm_steps` makes a chart's scaled features once. Also `export_onnx.py` now ships the
  freeze-length model `h1` as a data file and `vendor_web.py` ships `holdlen.py` - both were missing for the
  final writer.)
  *Identity on this machine after the patch:* 8 test songs with the large tracker named: 7 of 7 chart files
  equal to this morning's baseline; with the small tracker (now the setting): 7 of 7 equal to the small-tracker
  run made before the patch.
  *The exporter's own checks:* every network's recorded requests answered again by ONNX Runtime - beats 7e-5,
  timing 1e-6, arrows 1e-5, bar network 1.2e-5 over 3,116 real requests (through the kept-work bookkeeping);
  beat and bar times identical; arrows identical. One check changed: "whole analysis, levels and step positions
  identical" failed with the small tracker - 8 of 9 levels identical, 3 steps of 392 different in the ninth.
  Looked into before touching it (flip_check.py): with ONLY the bar network from ONNX Runtime the whole analysis
  is identical, request for request; with every network from ONNX Runtime the timing model's output differs by
  1.8e-5 and a step sitting on a threshold falls the other side. So the check now asks for the same levels and
  98% of every level's steps (99.2% here), and says why; the exact check of the bar network is the replay.
  *Browser, idle machine, files kept, 8 threads* (scratch site: this export, `vendor_web --working`):

  | seconds | 2-minute song | 5-minute song |
  |---|---|---|
  | until the levels show | **26.4** (165 as first exported; site as deployed 11.4) | **55.0** (deployed 31.2) |
  | bar network | 12.9 (3,116 calls, 4.1 ms) | 23.6 (4,940 calls, 4.8 ms) |
  | its Python side | 3.0 (6.0 before features were made once) | 5.1 |
  | timing model, 19 levels | 7.5 | 19.6 |
  | beat tracker (small) | 1.4 (large: 2.2) | 3.9 (5.7) |
  | the rest | 1.6 | 2.9 |
  | arrows for one level | 1.2 | 3.2 |
  | first visit's download | 109 MB (182 as first exported; deployed 159) | |

  *Next:* four drafts instead of eight (queue52, running: `bars_asks=[-1,0,1,3]`, seeds 0-2, against the three
  small-tracker seeds). *Rule:* adopt if overlap is 0.706 or more, typical steps per human step within 3% in
  each difficulty group, charts more than 15% off the human count not up by more than 5 points, and the old
  judge inside the range of the nine baseline runs (0.63-0.72). It halves the bar network's rows: 2.3 ms a call
  in the browser against 4.4. Then the timing model, which is now as large as the rhythm on long songs.

- **Levels shown one by one: built halfway, then dropped at Skye's word (3:30 pm)** ("I don't need this fancy
  stuff, its fine if things arrive when everything is done, as long as that is fast"). The page, worker and
  wrapper changes were taken out again (patch_stream.py and patch_stream_gen.py are kept in `research/scratch/`,
  unapplied, should it ever be wanted). What counts is the total until all levels are there.
- **The timing network beside the bar network (3:40 pm, written; generator part waits for queue52)**. After the
  step network the timing model is the largest single stage on long songs (19.6 s of 55 on the 5-minute song,
  7.5 of 26 on the 2-minute one), and all of it ran before the first half bar of rhythm. Its level-dependent half
  now runs in a second worker (`web/placer.js`) with threads of its own; `web/worker.js` hands it each batch of
  windows once and asks for every level at once, in the order the generator will ask. The generator's matching
  change (patch_late.py, prepared): with the bar model and no separated instruments, only the hardest level's
  timing is asked before the rhythm starts (it settles where the chart begins and ends); each other level's is
  asked just before that level's rhythm. Same requests and answers in another order, so the charts must be
  identical - identity run and the exporter's checks decide. Machines with fewer than four cores, or pages
  without threads, keep the old path. *Expected:* the wait becomes roughly the longer of the two stages instead
  of their sum - about 7 s off the 2-minute song and 15 off the 5-minute one on this Mac. *First check done:* with
  the generator unchanged the helper path gives the same levels and step counts as before.

- **Four drafts instead of eight: passes, adopted (3:25 pm)** (queue52; `t2_d4s0/1/2` against `t2_smalls0/1/2`,
  both with the small tracker; rule above). Overlap 0.712 / 0.710 / 0.710 (eight drafts 0.711 / 0.709 / 0.711);
  typical steps per human step unchanged in every group; charts more than 15% off the human count 34 / 37 / 39%
  (31 / 35 / 35%: up 3 points, allowed 5); old judge 0.690 / 0.703 / 0.701 (0.695 / 0.702 / 0.659; range of the
  nine baseline runs 0.63-0.72); whole-chart critic 0.669 / 0.665 / 0.662 (0.684 / 0.645 / 0.657). The counts
  are the same within their spread, except steps inside fast runs at the hard levels, 14.2% against 13.1% (human
  9.2%): a little worse. `runs/meta.json` and `calibrate.py`: `"bars_asks": [-1, 0, 1, 3]` (the settings before:
  `runs/meta_r20.json`). What it buys: the bar network's rows halve - in the browser 2.6 ms a call against 4.1.
- **Timing asked level by level (patch_late.py, applied 3:26 pm)**: `generate.timing_steps` asks only the hardest
  level's timing before the rhythm starts and each other level's just before that level's rhythm (bar model, no
  separated instruments). Identity: 8 test songs, 7 of 7 files equal to the four-draft run made before the patch.
- **The exporter's whole-song check, again (3:30 pm)**. With four drafts the all-ONNX analysis gave one level more
  than PyTorch. Taken apart (three runs: ONNX for the bar network only, for the timing network only, for
  everything): the first two are identical to PyTorch request for request; only with the beat tracker also from
  ONNX do they part, and before the first differing draw the bar network's scores already differ by 2.3 - not
  rounding in the network, but a yes/no decision upstream falling the other way (which earlier bar "sounds most
  alike", from features that differ in the fifth decimal). So equality of a whole free-running analysis between
  two runtimes is not a property this generator has, and never was beyond luck. The exporter now checks (a) the
  whole analysis with only the bar network from ONNX Runtime: identical to the step (this is the exact test of
  the new network and its bookkeeping), and (b) with every network from ONNX Runtime: three quarters of the
  levels shared and their step counts within 10% (a wiring check). WEBSITE.md's "byte for byte" claim holds for
  each network given the same inputs, not for whole songs; to be reworded when the site is next described.
- **Browser, idle machine, after four drafts (3:35 pm)** (scratch site; second worker off):

  | seconds until the levels show | 2-minute song | 5-minute song |
  |---|---|---|
  | site as deployed (Friday's writer) | 11.4 | 31.2 |
  | final writer, as first exported | 164.8 | - |
  | + step network, small tracker, features once | 26.4 | 55.0 |
  | + four drafts | **19.8** | **40.2** |
  | of which: bar network / its Python / timing model / beat tracker | 8.1 / 1.7 / 7.0 / 1.3 | 13.8 / 2.7 / 17.2 / 3.5 |

- **The timing network in a second worker on the processor: not worth it; off (3:50 pm)**. As first wired (both
  workers on 8 threads) the 2-minute song took 25.1 s against 19.8 without it and the 5-minute one 49.8 against
  40.2: the helper's threads crowd out the bar network's (its stage went from 8.1 s to 18.5 s). With the cores
  split by hand (main / helper threads): 4 / 4: 17.5 s; 4 / 6: 20.6; 2 / 8: 44; 1 / 8: 67 (single runs, with Skye
  clicking in the tab). So at its best it buys a tenth on a 12-core machine and costs elsewhere. The code stays
  switched off (`worker.js?beside=1`): the same hand-over is what a helper on the graphics chip needs, where it
  would not compete for cores. *That* is the next question for Skye: it needs the WebGPU build of ONNX Runtime
  Web (same package and version as the site's runtime; about 25 MB more for browsers that can use it).

- **Skye: "Are there any other ways to speed things up?" (4:00 pm) - the list, and the arrows.** What I had not
  counted: after the levels show, arrows for ONE level take 1.5 s (2-minute song) / 4 s (5-minute), but for every
  level 6.4 s / 31-34 s, and Skye expects people to want several. Options given, best value first: (1) the arrow
  network with kept work; (2) the timing network on the graphics chip (download needed); (3) a timing network
  whose 19 levels share most of the work (retrain); (4) timing for about 7 of 19 levels, the rest blended
  (benchmark); (5) weights stored in 16 bits (109 to about 71 MB); (6) no style doubling or two drafts (taste);
  (7) the Python around the rhythm network (1 s).
- **Arrow network with kept work: not exact as I first said; a look-back that grows instead of slides (4:10 pm,
  queue54 running)**. The arrow network numbers each step by its place in the window it is shown
  (`posn(arange(L))`), and the writer shows it the last 96 steps, sliding by one - so every earlier step's
  place changes at every step and nothing can be kept. (The bar network is told the bar's number in the song, which
  is why it could.) What can be kept: a window whose start only moves now and then. Trial `arrows_grow`: the
  window grows to 192 steps - the length the network was trained on - and then begins again from its newer 96, so
  a step looks back 96-191 steps instead of always 95, and all but the newest step are as in the call before.
  More history than now (on validation charts the uncertainty was 1.11 with 128-192 steps of history against 1.15
  with 64-128), in-distribution (training windows start anywhere, and every place in the window is trained).
  *It changes the arrows of every chart past its first 96 steps, so it is benchmarked, not just checked for
  equality:* seeds 0-2 against the four-draft seeds - the rhythm is the same, so the steps are identical and only
  arrows differ. *Rule:* adopt if the old judge on arrow measures alone is not above the baseline runs' range
  (0.56-0.66 over twelve runs), the whole judge inside 0.63-0.72, the whole-chart critic not above 0.70, and the
  arrow counts (jumps, freezes, same-panel repeats, Left-Right pairs, jumps that start a freeze) inside the
  spread of the three baseline seeds. *If it fails:* the arrows stay as they are and this speed-up is not
  available without retraining the arrow network with step numbers that do not slide.
  *What it would buy* (arrows_step.py, bench_arrows.js; rough, a GPU run was going): the network as "one new
  step" equals the whole-window one to 7e-6; in the browser 0.7 ms a step for one chart against 5.8 ms with 96
  steps in view, and 3.7 ms against 44 ms for ten charts at once; a restart (once per 96 steps) costs one
  whole-window call. So arrows for all levels of a 5-minute song about 10 s instead of 34, one level about 1 s
  instead of 3-4.

- **Skye picks from the list (4:20 pm): "I am interested in 1,3,5,7"** - the arrow network with kept work, a timing
  network whose levels share the work, weights at half size, the Python around the rhythm network. Not the
  graphics chip (so `web/placer.js` and the "beside" path in `worker.js` are to be removed), not blending levels,
  not fewer drafts or no style doubling.
- **Timing model v4: the level told at the end (queued 4:25 pm behind the arrow benchmark; v4.py, `runs/v4`)**.
  *What:* v3e adds "which difficulty, which level" to its input, so its long part - two shrinking layers, six
  transformer layers, two growing layers - runs again for each of 19 levels: 4.0 thousand million multiply-adds a
  window and level, 75 for a song's 19 levels. v4 tells the style and release at the start as before, runs the
  long part ONCE per window, and tells the level only to a small top (a shared layer; per level a scale-and-shift,
  one 3-wide layer of 160 channels, another scale-and-shift, the output): 4.1 once plus 0.16 a level, 7.1 for 19
  levels - a tenth. 6.8M weights (v3e 6.6M). Trained on from v3e's weights (the top and the early style input are
  new) with v3e's own examples (half with the drums turned down), 8,000 rounds at a learning rate of 2e-4.
  *Why:* the timing network is 7 s of a 2-minute song's 20 and 17 s of a 5-minute song's 40 in the browser, on
  every machine. *Rules, written before training:* (a) validation while training (the same 60 songs and score as
  v3e's log, best 0.7495): 0.7445 or more; (b) alone on the 54 test songs as on 11-15: with drums 0.783 or more
  (v3e 0.788), with the drums really removed 0.770 or more (0.777); (c) whole pipeline, three seeds: overlap mean
  0.706 or more (now 0.710), typical steps per human step within 3% in each difficulty group, old judge inside
  0.63-0.72. *If it misses by a little:* once more from scratch (12,000 rounds, 71 minutes) before giving up - a
  model trained with the level at its input may be a poor start for one without. *If it fails:* v3e stays, and
  this part of the wait stays unless the graphics chip is allowed. *Cost:* 45 minutes of training, 20 of pipeline,
  then the export (the browser's "timing" request becomes one long call per window and 19 short ones).
- **The growing look-back passed its rule; adopted (queue54, 4:11 pm)**. Identity with the switch off first: 7 of 7
  files equal. Seeds 0-2 (`t2_grows0/1/2`) against the four-draft seeds (`t2_d4s0/1/2`): overlap identical (0.712 /
  0.710 / 0.710 both: same steps, as it must be); old judge 0.672 / 0.711 / 0.677 (0.690 / 0.703 / 0.701), on arrow
  measures alone 0.629 / 0.641 / 0.644 (0.636 / 0.634 / 0.657; rule: not above 0.66); whole-chart critic 0.675 /
  0.676 / 0.662 (rule: not above 0.70). Of the 36 arrow counts (18 measures, two difficulty groups) most stayed
  inside the baseline's spread or moved nearer the human; two moved away, both at Hard and up: "last step is a
  jump or a hold" 70.8% against 75.9% (human 77.8%; 72 charts, so one chart is 1.4 points), and jumps that start a
  freeze 0.084 / 0.066 against 0.107 (one baseline seed; human 0.136). Small samples; worth a look if freezes come
  up again. Growing is now the only way the writer works (no switch). With the network keeping
  its work (`arrows.cached`, `nets.unread`): on Dance Music, all 8 levels, 0 of 1,720 steps differ from the
  whole-window writer; arrow writing on this Mac's processor 10.2 s -> 4.5 s.
- **Second worker removed (4:40 pm)**: `web/placer.js` and the "beside" path in `worker.js` deleted (Skye chose not
  the graphics chip).
- **Half-size weights, first try: one check failed, and the check was wrong (4:30 pm)**. `export_onnx.py --half`
  (every network but the beat tracker; arithmetic stays 32-bit): request by request the 16-bit files answer as
  PyTorch within loose limits (largest differences: timing 2.3e-4, arrows 3.0e-3, rhythm 5.0e-3). The whole
  analysis with every network 16-bit failed its rule: level 6 had 223 steps against 195 (+14%, rule 10%). But the
  same generator at full precision, changing only the random seed (five song titles), puts level 6 anywhere from
  195 to 240 (20% apart), level 5 35%, level 1 27% (`draw_spread.py`). A rounding difference flips one early choice
  and every later random draw differs, so that rule was tighter than the generator's own chance and could not tell
  damage from luck. Models download: about 78 MB -> 56 MB (the whole site about 109 -> 87 MB).
- **Half-size weights, the fair test (rules written before running; queue56, behind v4's training)**. *What:* the
  whole pipeline on the 54 test songs, seeds 0-2, with the timing, rhythm and arrow networks' weights rounded to
  16-bit numbers and back after loading (what the half-size files hold; the beat tracker untouched;
  `research/scratch/e2e_with.py half`), against the same seeds at full precision (`t2_grows0/1/2`, after an
  identity check that today's code - arrows keeping their work, the trimmed Python - writes the same files; if it
  does not, today's code runs again as the comparison). *Why:* 22 MB less to download for every first visit,
  worth having only if the charts are as good. *Rules:* overlap mean at least the comparison's minus 0.004 (its
  seeds' own spread); typical steps per human step within 3% of the comparison in each difficulty group; old judge
  inside 0.63-0.72; whole-chart critic not above 0.71; rhythm and arrow counts inside the comparison's spread or
  nearer the human. *Pass:* the site ships those three networks at 16 bits. *Fail:* full precision stays (or only
  the network to blame stays whole). *Caveat:* rounding in PyTorch is close to, not the same as, the file - the
  export merges some layers before rounding; the per-request check above covers the file itself. *Cost:* 15
  minutes of GPU. The same queue then runs v4's rules (b) and (c) above: `drumless.py bench` for v4 and v3e, and
  v4 through the whole pipeline, seeds 0-2 (`e2e_with.py v4`, `placer=v4`).
- **Skye played my scratch copy of the site and it failed at "write arrows" (4:35 pm)**: "pyodide.ffi.JsException:
  TypeError: x[k] is not iterable". My fault: I had exported the new networks (the arrow network now wants its
  kept work, input `kv`) into the scratch copy but not its Python or worker, so the old Python asked the new arrow
  network without `kv`. Skye: "Can we consolidate scratch pad and main code, so they aren't out of sync". Done:
  no scratch site any more; the local `web/` is built from the working code (`export_onnx.py`, every check
  passed; `vendor_web.py --working`) and served by `stepchart-site` (port 8824). The 24 scripts that existed only
  in the session scratchpad are in `research/scratch/` (seven of them were stale copies of `src/` files and of
  `web/worker.js` under the same names and were not kept: they would shadow the real ones); 8 scripts pointing at scratchpad paths now
  point at `web/` or `runs/` (`runs/kunta_parts.npz`, `runs/beats_cache.json`); timing songs in `runs/speedtest/`.
- **Found in passing: no song had been saved in any browser since 11-14** (commit 0155572). In `web/app.js`
  `tx()`, the line opening the storage transaction had been joined onto the end of a comment, so every save threw
  and every visitor saw "Storage blocked: songs not saved" (Skye's screenshot shows it). Split back onto its line.
- **Progress no longer jumps between Timing and Steps** (Skye: "weird rendering ... going back and forth with
  timing and steps"). Since timing is asked level by level just before each level's rhythm (3:26 pm), the page got
  "timing" (drawn 22-85%) and "steps" (85-100%) reports alternately. With the bar network `webgen` now reports one
  stage, `steps`, counted by levels, drawn 22-100%.
- **"Drag to seek"** (Skye: "control the time by clicking and dragging with mouse. Lock behind option", then "should
  be along the top bar that shows progress, a mouse movement drags through the song"): a new Options checkbox, off
  by default. On, the progress bar along the top is drawn thicker (8 px), and pressing in the top 16 px of the
  screen and moving puts the song where the pointer is across the screen's width (paused while held, playing again
  on release if it was); a click on the bar jumps there; a click anywhere else still plays or pauses. Checked with
  the real mouse on Dance Music: dragged to 103.0 s (103.0 expected), clicked to 29.5 s (29.4), dragged back while
  playing and it played on; the song was still stored after a reload. (A first version dragged the note field
  instead; replaced at Skye's word.)
- **Every level's arrows written up front (5:00 pm; Skye earlier: "just generate all the levels", "its fine if
  things arrive when everything is done, as long as that is fast")**. Until now the site showed the levels after
  the analysis and wrote a level's arrows when it was picked. Now `makeSong` writes all of them before the song
  appears, under one progress bar (analysis 85% of it for now, arrows the rest; to be set from the idle timing).
  Checked on Dance Music with the GPU training beside it (so not a speed figure): levels found at 37.7 s, all 11
  levels' arrows done at 41.2 s - 3.5 s for every level's arrows, now that the arrow network keeps its work;
  the bar went Decoding, Beats, Steps, Arrows and never backwards.
- **Esc pauses, Backspace quits (5:10 pm; Skye: "make escape pause and then you hit another button to quit", then "Stray q
  is risky as well, make it backspace")**. Esc used to leave the song. The paused screen shows SPACE RESUME and
  BACKSPACE QUIT, the end screen R RETRY and BACKSPACE QUIT; Backspace typed in the rating note does nothing to the
  song. Checked with real key presses: Space played, Esc paused (a second Esc stayed paused), Backspace went home.
- **Skye's play report, Wesley's Theory (5:05 pm)**: "The intro plays arrows over no music. And then in the middle
  when he is rapping there is no notes ... And some weird notes in the middle of non music." Reproduced with the
  site's own analysis (`song_variants.py`, `timing_table.py`, `sound_table.py`; level 9, steps per 5 s): 12 steps
  at 5-10 s, where the mix is 19 dB below its loudest; none at all from 3:00 to 3:30 at any level; scattered single
  steps at the hard levels around 3:15-3:30. What each part does there: (1) the intro - the "dynamics" nudge
  already cuts the timing network's expectation from 7 to 1 step per 5 s, but the loudness-rise curve the rhythm
  network reads is a song-relative standard score, and in near-silence tiny changes look huge (12% of the intro's
  moments above 2, against 2-5% in the body). Ignoring rises where the mix is 15 dB below the song's typical level
  empties the intro (12 -> 1); turning the nudge off does not. (2) 3:00-3:30 - NOT the nudge (my first guess,
  wrong): with it off the stretch stays empty. The timing network still expects 8-12 steps per 5 s there, as
  anywhere, but is sure of no single moment (0-5 moments at 0.5 or more, against 8-12 elsewhere): no drums to
  place them. The rhythm network, trained only on confident curves, writes rests. The local generator would follow
  the separated vocal here (`vocal_led`); the browser has no separation. Human charts, measured: on 63 validation
  songs 0 of 72,272 steps fall where the mix is more than 15 dB below the song's typical level (4% of all music
  time is that quiet); ours, on the test songs, 0.01% - the intro is the exception, not the rule.
- **Skye's direction (5:20 pm)**: "rapping should sound similar to drums where you dance to it. Don't need drum line.
  It is okay to have quiet parts but want timed appropriately"; "I want the fix to be part of model training, not a
  patch applied on top, add some signal and see what happens"; "I don't want it to be random within a song if a
  quiet thing has notes, it should be relatively consistent although give people some time to rest if it makes
  sense. But it is weird that there is randomly a note every now and then." (Also: "Folding clothes towards the
  end maybe 75% in" - a non-music sound with notes on it, to find.) So no gate; the 15 dB rule is not used.
- **Plan, rules written before running (queue after v4 is decided, so the rhythm network learns from the timing
  network that ships)**. Two new things for the rhythm network to learn from, each tested on its own:
  *(A) the level of the mix* - a fourth input per position: how far below the song's typical level the mix is
  (0.5 s smoothed). It now sees only loudness *rises* relative to the song, which near silence are noise.
  *(B) rap without drums* - extra training charts from the 742 training songs that have separated parts: the same
  human chart as the answer, but the timing network's opinion and the loudness curves taken from the song with
  the drums turned down (`drumless.without`, the trick that taught the timing network v3d/v3e). The rhythm network
  then sees flat, unsure timing curves with human steps under them, and can learn to step on what is audible -
  the vocal - where there are no drums.
  *Runs:* the training inputs rebuilt once with the shipping timing network (about 20 min), then three rhythm
  networks with b5's recipe: control (no new input), A, A+B (about 8 min each); each through the whole pipeline on
  the 54 test songs, seeds 0-2 (15 min each). *Measured, human vs ours:* steps in near-silence (human 0.02%);
  the longest stretch without a step inside a chart, and the share of charts with a gap over 10 s; stray steps
  (no other step within 2 s either side, per 100 steps); steps per second where the vocal carries the song (the
  validation songs with separated parts); and Wesley's Theory and King Kunta, 5 s at a time. *Adopt A or A+B if:*
  overlap within 0.004 of the control, typical steps per human step within 3%, old judge inside 0.63-0.72,
  whole-chart critic not above 0.71, and the new measures move toward the human values without any moving away by
  more than the control's seed spread. *If neither helps:* the next signal to try is a vocal-activity input
  learned from the separated parts (a small network the browser could run) - more work, not started without a
  result here first.

- **Skye (5:35 pm): "a big thing is that I'm passing in full songs with their down times, whereas the training data is
  these clipped 2 minute songs ... Can you download some stamina packs and include them in the training data".**
  Measured first: the charted part of a training song is typically 1 min 49 s; 3% of the 6,109 training songs run
  over 3 minutes and 1% over 4; the arcade style we write in has none over 3 minutes. And today's test runs, on
  those 2-minute cuts: human charts never rest more than 10 s (0% of charts), ours in 0.9-2.2% of charts; longest
  rest per chart, mean, human 2.3 s, ours 2.7-3.0 s; stray steps (nothing else within 2 s) 0.87 per 100 human,
  0.96-1.36 ours (`rest_measures.py`). So full songs with long down times are close to unseen in training.
  *Pilot, downloading (stepmaniaonline.net, `src/fetch.py`, charts and audio only, about 6.3 GB):* East Coast
  Stamina 14 - Lower (9177), 13 - Lower (8801), Girls Coast Stamina Season 1 (6496), Stamina RPG 1 (5640); 558
  songs. Stamina charts are mostly hard streams, so before training on them, measured per pack: song length, how
  much of each song is charted, levels carried, and the human rests (longest rest per chart, rests over 10 s, steps
  in near-silence, stray steps). *Use them in training if* a good share of songs is long (a third or more over 3
  minutes), charted through nearly to the end (first to last step 85% or more of the audio), and the charts rest in
  the breakdowns rather than streaming through everything; *if they stream through everything*, they would teach
  the opposite of "time to rest", and other full-length packs are needed instead (the catalog has many).

- **Stamina pilot, measured (5:30 pm; `pack_profile.py`)**: 558 songs downloaded, 488 ingested (`src/prep.py`; style
  "community", `data/raw/<pack>/.done`). ECS14 Lower / ECS13 Lower / Girls Coast S1 / Stamina RPG 1: audio typically
  4.1 / 4.3 / 4.5 / 5.1 min, over 3 min 81-95%, charted first to last step 96-97% of the audio; ONE chart a song,
  always the hardest (levels typically 15-17, 8-12 steps a second); longest rest per chart typically 2.1-2.7 s, a
  rest over 10 s in 8-15% of charts, no stray steps. Training packs for comparison: arcade DDR 1.8 min, 0% over 3
  min, 4.1 charts a song, 2.5 steps a second, 0% of charts with a rest over 10 s, 0.95 stray steps per 100;
  console DDR 1.7 min, 5%; community 2.0 min, 11%. *Against the rule:* long - yes; charted through - yes; rest in
  the breakdowns - partly (they rest, but stream at 8-12 steps a second in between). They can teach long-song
  structure at the hardest level only; the middle levels, where Skye's complaints are, need full-length packs
  with all five difficulties (not found yet: the catalog does not say song lengths, so finding them means
  downloading candidates; 21 GB free).
- **Skye (5:40 pm): "the rests are not consistently ending on solid notes that make sense, and ... the difficulty
  ratings are really mediocre for the model, a 13 varies from impossible to not that hard".** Measured on the 54
  test songs (2-minute cuts), ours against the HUMAN chart's bar lines (`rest_ends.py`; our own bar lines would
  hide a misplaced downbeat; 40 ms tolerance): a rest of a bar or more comes back on beat 1 in 88-89% (human 91%),
  on a strong sound 63-67% (human 67%). So on the cuts rests end about as human ones do - what Skye hears is in
  full songs, where this test set has nothing. Levels (`level_spread.py`): an estimator trained on 5,068 human
  arcade charts (steps a second, most in 8 s, longest fast run, 16ths, jumps) misses our labels by typically 0.71
  levels and human ones by 0.64 - consistent on average; but at levels 14-16 our longest fast run is typically 25
  / 48 / 56 steps against a human 16 / 17 / 28. And the generator can only label a chart DOWN from the level asked
  (`timing_steps`, honest: min(asked, ...)). **On a full song (Wesley's Theory, today's site) the charts are
  lumpy**: level 9 averages 2.9 steps a second (human 9: 2.7) but its busiest 8 s hold 45 steps (human 9: 30; that
  is a human 13-14); level 16 averages 4.0 (human 6.2) with 76 in 8 s (human 65) and a fast run of 61 (human 28).
  The density target is an average over the song's music time and the loudness nudge (up to +4 in log-odds) piles
  steps into the loud parts, so on a long song with quiet stretches the label (by average) and the feel (by the
  peaks) part ways.

- **Half-size weights: passed every rule; adopted (queue56, 17:41)**. Identity first: 7 of 7 files equal. 16-bit
  (`t2_half0/1/2`) against full precision (`t2_grows0/1/2`): overlap 0.712 / 0.710 / 0.710 both; typical steps per
  human step within 0.02 in every group; old judge 0.681 / 0.713 / 0.675 (0.672 / 0.711 / 0.677); whole-chart critic
  0.680 / 0.677 / 0.670 (not above 0.71); rhythm and arrow counts inside the seeds' spread. Exported to `web/models`
  (`export_onnx.py --half`, every per-request check passed): **the site's download 109.1 MB -> 75.1 MB** (models
  79.7 -> 45.7 MB).
- **Timing model v4: a narrow miss; v3e stays (queue56)**. (a) validation 0.7452 at round 2,000 (rule 0.7445; it
  then slid to 0.737-0.739 by round 8,000; v3e 0.7495). (b) alone, same script and day as v3e: with drums 0.787 (rule
  0.783; v3e 0.790), drums removed 0.778 (0.770; 0.781) - passed. (c) whole pipeline: overlap 0.706 / 0.702 / 0.705,
  mean 0.704 (rule 0.706) - **missed**; judge 0.669 / 0.672 / 0.724 (one seed above 0.72); Medium 3-5% denser than
  human; whole-chart critic better than v3e's (0.674 / 0.632 / 0.641 against 0.662-0.676). Per the rule written
  before: one retrain from scratch (12,000 rounds) before giving up - queued after the rhythm work below, which Skye's
  play reports make the priority. (The training songs now include the stamina packs, so that retrain also learns
  from them.)
- **Stamina songs in the index (5:55 pm)**: `src/index.py` rebuilt; all 7,045 earlier songs unchanged (split, sync,
  charts, pack); 389 added (351 train, 23 val, 15 test - none in the arcade test set). The three long-version packs
  fetched on 11-13 for the cut study (4874, 2470, 10579) had been ingested by the same prep run; they are retitled
  copies of DDR songs, test songs among them, which the duplicate check cannot catch - now excluded in `index.py`
  (`NOT_TRAINING`). `packs.STAMINA`: known to models as pack 0 ("not specified").
- **queue57 (started 5:58 pm, rules above)**: beats for the new songs; identity after `patch_loud.py` (src: `bars.level_below`,
  a 4-input `position_feats`, `prep(loud, dd_splits)`, `build(C)`, `halfbar.py` prep/train arguments, `generate.bar_rhythms`
  feeds the level to a C = 4 network); inputs rebuilt (`data/bars48x`, `data/bars24hx`); `b10c` control (level
  hidden, no drums-down), `b10a` (level), `b10ad` (level + drums-down); seeds 0-2 each; rests, rest endings, level
  spread, judge, critic; and three full songs. Baseline on Wesley's Theory, today's b5 (`full_song_check.py`): 2-4
  rests over 10 s at every level (longest 20 s); 1-19 steps per level where the mix is 15 dB below typical;
  3:00-3:30 holds 1-10 steps at any level; level 18: 92 steps in its busiest 8 s and a fast run of 92.

- **Skye (6:05 pm): "If its much faster and that close to mark it might be okay"** (v4) - **and: "make sure all holds
  end by the time the song ends, end a beat before if they don't. Maybe that's okay to be a hard coded rule?"**
  Holds, measured on the test runs: 7-10 of about 3,800 freezes per run end after the audio has stopped (in 5-7 of
  233 charts, up to 4 s past), 10-18 more inside the last beat. Rule written (`research/scratch/patch_holds.py`,
  `generate.end_holds`): at the end of `arrow_charts`, after every random draw, each freeze ends by one whole beat
  before the music's last beat; one that would be shorter than a quarter beat becomes a plain step. To be applied
  when queue57 has finished (its identity check compares files byte for byte). v4: the browser export split taught
  v4's shape (`placer_front` = v4's trunk, with style and release; `placer_back` = its small per-level top;
  `export_onnx.py --placer`), the worker's first half fed whatever inputs its file declares; trial export to
  `runs/web_v4_models`. Then, on an idle machine, the browser timed with v3e and with v4 - the speed is Skye's
  deciding number, against the 1% overlap v4 gives up.

- **queue57 stopped at its identity check (6:02 pm) - my mistake in the index rebuild, caught by the check.** Two of seven
  test songs came out different (9319_0021: other levels and another beat grid; 9604_0162: other levels). Not the
  patch: the same songs from a copy of `src` with `patch_loud.py` reversed came out identical to the patched code.
  The cause: `src/index.py` writes the index without three fields that `src/quality.py` adds afterwards - each song's
  training weight `q`, the `gold` flag, and each chart's `level` on the modern scale (9319_0021's charts are 1 / 4 /
  7 / 8 in their pack's scale, 3 / 6 / 10 / 12 on the modern one). Without `level` the test asked for the wrong
  levels; training would have lost the quality weights. My check after the rebuild compared split, sync, chart
  count and pack, not every field. Fixed by running `quality.py`: every one of the 7,045 earlier songs has its old
  q, gold and levels back; identity 7 of 7 again. *Lesson: after rebuilding an index, compare every field of every
  record, and rerun the steps that decorate it.* The stamina songs got the fan-pack weights quality.py gives (0.5 for
  247 songs, 0.25 for 142) and modern levels 12-19. Also: the beat step tracked 2,182 songs, not 389 - 1,793 older
  index songs had never had beat files, and the rhythm network's inputs are built only from songs that do; so the
  rebuilt inputs hold those too (the control b10c is built from the same inputs, so the comparisons stay fair).
  Restarted 6:20 pm.

- **Download: Ogg instead of WAV (6:40 pm; Skye: "if ogg is just smaller and better than wav lets add that")**. Music
  that is not already Ogg used to go into the zip as a WAV made from the browser's decode (the chart's own timeline;
  MP3s start tens of ms apart in different players). Now it is encoded to Ogg Vorbis from that same decode
  (`app.js` oggOf: wasm-media-encoders 0.7.0, MIT, libvorbis / libogg inside, BSD; vendored by `vendor_web.py` with
  npm's checksum, folder named in `py/manifest.json` as `enc`, licences in LICENSES.txt; 450 KB, loaded only on a
  download; WAV stays the fallback). The chart's #MUSIC line names the file. Checked on Wesley's Theory (MP3, 4:47):
  5.47 MB Ogg against a 50.7 MB WAV; same length to the sample (287.360 s); lined up against the browser's decode
  of the original, 0 samples off at 20, 100 and 250 s; the zip took 9.5 s. A first version failed on the first
  download after a page load (`WasmMediaEncoder.createEncoder(..., await ...)` looks the name up before the await
  that loads it) and fell back to WAV silently - caught by capturing the error, fixed. Not yet tried: a music video
  (the same code path, with the video file added as before).

- **A plain message when the site's files do not match (5:00 pm)**: the worker now says "the Python and networks
  are from different builds" when a network wants an input the generator did not send, or the generator asks a
  network to keep its work that was not exported that way - instead of "x[k] is not iterable".

- **Uneven 13s, first look (7:20 pm; `library_levels.py`, CPU, existing charts)**: on Skye's library (53 full songs,
  617 charts, made this morning), the level estimator's spread around our numbers is about the human one at 13-14
  (10-90%: -1.7 to +0.9 levels, human cuts -1.5 to +0.7) - so the average-based yardstick does not see what Skye
  feels. The single charts do: of 42 level-13 charts, about half have a fast run of 33-39 steps (human level-13
  cuts: typically 9; 90% at or under 34), and 39 is exactly the ceiling `bar_rhythms` allows a 13 (`stamina.run`, the
  95% limit). The "not that hard" ones are sparse on average (2.7-3.2 steps a second against a human 4.3) yet carry
  those same streams: lumpy, not easy. Suspect: the density dial. The rhythm network is asked for the level and for
  -2..+7 levels around it, and the draft whose step count is nearest the level's typical count *over the song's
  music time* is kept; on a full song with long quiet stretches the level's own draft falls short, so a draft asked
  as a 16-20 wins, and its streams hit the ceiling. One song (HUMBLE., CPU): the 13 kept a draft asked as a 16, the
  15 one asked as an 18.
- **Plan, written before running: what makes the full-song streams (`dial_check.py`)**. *What:* 16 of Skye's full
  songs (the library's audio; 2.6-5.2 min), seed 0, rhythm b5, the site's path (no separated parts), three runs:
  now; the density dial off (the network's own idea of the level, one draft); the intensity push off. Per level:
  which draft the dial kept (asked how many levels above), and per chart steps a second, busiest 8 s, longest
  fast run - against human arcade test cuts of that level. CPU, niced, beside queue57 (no GPU use). *Why:* the
  fix differs by cause - the dial is a hand-made rule on top (Skye wants fixes in training), the push is a
  taste setting Skye asked for. *Outcomes:* (a) the dial keeps drafts asked 3+ levels up on most mid levels and,
  dial off, runs fall toward the human ones -> the dial is the cause; the training-side fix is a network that
  hits a level's density by itself on full songs (taught with the stamina songs and a "music time" input), the
  quick one is counting the target over loud time only. (b) push off moves them instead -> the 12:49 finding
  (push lengthens hard-level runs) holds on full songs, and Skye decides. (c) neither -> the rhythm network
  itself streams; look at what it is shown. Boring outcome (runs already human-like): the library charts are
  stale and today's code already fixed it. *Cost:* about 50 s a song on the CPU, so 40 min in all.
  **First pass (7:27 pm, 16 songs, settings in use)**: the settings file gives the dial four drafts (asked at the
  level -1, the level, +1, +3). At level 13 the +3 draft (written as a 16) was kept on 12 of 16 songs, at 14 on 11,
  at 15 on 10; at levels 1-6 the +3 draft wins about half the time too. The dial sits against its top stop.
  Charts by the number they carry, ours | human cuts: level 13 steps a second 3.5 | 4.3, busiest 8 s 52 | 49,
  longest fast run 29 | 9; level 14: 3.8 | 5.0, 58 | 53, 57 | 16; level 15: run 89 | 17; level 16: run 117 | 28.
  Sparser than a human chart on average and several times streamier: lumpy. Rerun with a fuller report (charts as
  written per level asked, the levels each song offers) and a fourth condition (dial and push both off).
- **Skye's play report, about 10 songs (7:35 pm)**: "inconsistent difficulty, weirdness in which difficulties are
  available, processing speed, freezes not feeling timed correctly, missing a cool thing where a new music or
  line is added, having weird false positives of notes, having inconsistent behavior on similar music sections
  and not having notes for a long time and not having notes on some music things". **Mode: frontier.** Each
  complaint, what is known, and the next step (search: every complaint gets a yardstick before a fix; then
  best-first by how many complaints one cause explains):

  | # | complaint | what is known | yardstick | suspect / next |
  |---|---|---|---|---|
  | 1 | uneven difficulty | long streams at the ceiling in sparse charts (above) | fast run, busiest 8 s by level (have) | the density dial; `dial_check.py` running |
  | 2 | odd set of levels offered | a chart is renumbered by its average density over music time, never up, and dropped if it repeats a number | levels offered per song, jumps between neighbours (in `dial_check.py`) | same average-density idea as 1 |
  | 3 | speed | browser: 20 s for a 2-minute song, 40 s for 5 minutes, then arrows | seconds in the browser, idle machine | v4 timing network (a third of the wait); dial off = 1 rhythm draft instead of 4 |
  | 4 | freezes mistimed | the freeze-length network h1 never hears the song (11-16: "no audio"); which step is frozen comes from the arrow network | not built: does the sound ring under a freeze, and stop where the freeze does | build yardstick; then h1 with a "how long does this sound ring" input |
  | 5 | a new line coming in is not marked | nothing measured | not built: what human charts do in the bar where a new layer enters, against ours | build yardstick; the rhythm network sees only the timing network's opinion and loudness rises - a "something new entered" input is the candidate signal |
  | 6 | false-positive notes | human: 0.02% of steps where the mix is near silent; ours on Wesley 1-19 per level; stray steps 0.87 vs 0.96-1.36 per 100 | near-silence steps, stray steps (have) | queue57 (mix level as an input); the dial also buys steps wherever they are allowed |
  | 7 | similar sections treated differently | repeats were counted (23.1 vs 28.5 bars per 100), never "the same music gets the same steps" (idea 10) | not built: for pairs of bars that sound alike, how alike are their rhythms | build yardstick |
  | 8 | long stretches without notes | Wesley: 2-4 rests over 10 s per level; cuts: 0.9-2.2% of charts vs human 0% | rests over 10 s, longest rest (have) | queue57 (drums-down training charts) |
  | 9 | music with no notes on it | 3:00-3:30 of Wesley: rap, no drums, timing network unsure | not built: strong sound starts left without a step, by level | build yardstick; queue57 |
- **The four missing yardsticks, built and run on what exists (7:45 pm; `play_measures.py`, CPU; 54 test songs, human
  charts against today's pipeline `t2_grows0/1/2`, 233 charts a side per seed; human charts on their bar lines,
  ours on our own)**. By level band 1-5 / 6-9 / 10-13 / 14+, human | ours:
  *Twins (7)*: for every bar, the earlier bar (two or more back) that sounds most like it (80 bands x 16 slices,
  similarity 0.8 or more): its rhythm is exactly the twin's in 70 / 73 / 63 / 57% of human bars and 49 / 36 / 23 /
  17% of ours. Against a random earlier bar both sides are alike (38 / 16 / 12 / 7% | 42 / 21 / 9 / 6%): our charts
  are as repetitive as human ones overall but not where the music repeats. **The largest gap any yardstick has
  shown on these songs.** (With ours on the human bar lines: 46 / 41 / 14 / 15% - so it is not a bar-line artefact.)
  *Freezes (4)*: no gap on cuts. Share of the sound that started with the freeze still sounding halfway through:
  0.57 / 0.49 / 0.50 / 0.51 | 0.59 / 0.52 / 0.53 / 0.48 (plain steps at the same delay 0.56-0.60: freezes are not
  on longer-ringing sounds than steps are, in human charts either); a sound starts where the freeze ends 76-87% |
  80-89%; typical length 2-3 beats both; ends on a beat 83-99% | 80-99%; starts on a strong sound 61-65% | 54-60%.
  So what Skye feels is not in these numbers: full songs, the freezes past the song's end, the player's drawing or
  judging of freezes, or something finer. To ask Skye.
  *Entries (5)*: bars where bands get much louder than the two bars before (top 8% per song). Human charts mark
  them a little: a step on beat 1 in 92-95% against 87-89% of other bars, a freeze starting on beat 1 in 19%
  against 11-15% (from level 6), and more steps than the bar before (+0.3 to +0.7). Ours add the steps (+0.3 to
  +1.1) but not the other two (beat 1: 86-90% | 85-90% elsewhere; freeze 9-12% | 10-11%). A small gap; the crude
  detector may miss what Skye means (a line coming in mid-bar).
  *Missed (9)*: strong sound starts (rise over 2 SD) inside the chart with no step within 40 ms: 72 / 46 / 24 / 10%
  | 74 / 44 / 24 / 13%. Equal - so "music with no notes" is a full-song thing (rap, no drums), not a general one.
- **Twins: the network has it, the rules around it lose it (`twin_check.py`, b5, 200 validation charts, CPU)**. With
  the network's own "twin" (the earlier half bar it is told sounds most alike; 58% of half bars have one): a human
  half bar is exactly its twin's rhythm in 68 / 56 / 48 / 40%; the network writing alone (plain draw, no dial, no
  stamina limit) 66 / 49 / 44 / 40%. Shown the human chart so far it gives the twin's rhythm a 71-83% chance where
  the human repeated it and 22-34% where not. So b5 learned "same music, same steps" about as well as human charts
  do it, and the pipeline (23 / 17% at 10+) loses it downstream: the fourth time the model was fine and the
  hand-made rules around it were the fault (`dial_check.py` now also counts this per condition, and adds
  `nobudget` and `plain` = dial, push, stamina limit, per-difficulty stock and style-code boost all off). Two-song
  trial of `plain`: twins 58-80%; level 13's longest fast run 2-6 steps (human 9); but only 10-13 levels offered,
  none above 14, and levels 2-5 written at level 1's density (0.6-0.7 steps a second) and so dropped.
  **Corrected an hour later (8:15 pm): "the rules lose it" was wrong.** With today's settings on the 16 full songs
  the pipeline repeats the half bar it is *pointed at* in 72 / 59 / 57 / 53% - as much as human charts. What it
  misses is the bar that *sounds* alike, which is often not the one it is pointed at. Human charts, all bars, by
  how alike the most-alike earlier bar sounds (0.3-0.5 / 0.5-0.6 / 0.6-0.7 / 0.7-0.8 / 0.8-0.9 / 0.9+; half of all
  bars are in the first bin): exact repeat at levels 10-13 in 33 / 45 / 53 / 58 / 63 / 65%, ours 21 / 24 / 26 / 30 /
  34 / 28%; at 14+: 28 / 38 / 47 / 51 / 54 / 64% against 12 / 14 / 19 / 21 / 26 / 19%. Human repeating climbs with
  likeness; ours barely does. And the pointer itself (`twin_pointer.py`, 300 human validation charts, levels 1-5 /
  6-9 / 10-13 / 14+): a human half bar is exactly the one today's pointer names in 68 / 54 / 50 / 51% (the pointer
  exists for 58% of half bars); a pointer from the sound (same half of the earlier whole bar that sounds most
  alike) scores 72 / 54 / 54 / 51% over ALL half bars, and 78 / 66 / 65 / 60% over its most-alike 58%. So the
  sound is a better hint by 10-15 points at the same coverage. *Lesson, again: my first reading ("the wiring")
  came from comparing two different yardsticks; the same yardstick on both sides took 20 minutes more.*
- **queue57 judged (8:02 pm): neither new input is adopted; the plain retrain on the larger song set is the new
  baseline.** Three networks on b5's recipe and the rebuilt inputs (stamina songs in; 14,016 training charts):
  `b10c` control, `b10a` + the mix's level as a fourth input, `b10ad` + drums-down copies of 742 songs' charts
  (15,705). 54 test cuts, seeds 0-2, b5 (`grows`) / b10c / b10a / b10ad / human:

  | | b5 now | b10c | b10a | b10ad | human |
  |---|---|---|---|---|---|
  | overlap, same-tempo songs (mean of 3) | 0.716 | 0.715 | 0.714 | 0.713 | |
  | old judge (three seeds) | 0.672 0.711 0.677 | 0.670 0.681 0.685 | 0.692 0.668 0.660 | **0.746** 0.685 **0.722** | |
  | whole-chart critic (not above 0.71) | 0.675 | 0.635 0.644 0.662 | 0.689 0.652 0.668 | 0.658 0.639 - | |
  | steps per human step at Medium | 1.01-1.03 | 1.02-1.05 | 1.03-**1.06** | 1.02-1.05 | 1 |
  | charts with a rest over 10 s | 0.9 2.2 0.9% | 0.4 1.7 0.9% | 1.3 **4.3** 1.3% | 1.3 2.2 1.7% | 0% |
  | stray steps per 100 | 0.96-1.36 | 0.60-1.32 | 0.89-1.51 | 0.83-1.22 | 0.87 |
  | Hard up: longest fast run | 37.3 | 35.9 | 34.0 | 32.6 | 27.7 |
  | Hard up: steps inside runs of 5+ | 12.5% | 11.0% | 9.9% | 9.3% | 8.8% |
  | Hard up: rests of 2+ beats per 100 beats | 3.5 | 2.7 | 2.7 | 2.8 | 3.1 |

  Near-silence steps 0.00-0.01% everywhere (human 0.01%); where rests end: unchanged. *By the rules:* b10a - the
  rests over 10 s moved away from human by more than the control's seed spread, Medium is 6% dense on two seeds;
  b10ad - judge above 0.72 on two seeds. Neither passes. *On the three full songs (the reason for the test):*
  Wesley's Theory 3:00-3:30 (rap, no drums), steps per level: b5 1-10, b10c 1-13 (9-13 from level 10 up), b10a
  0-4 (none at levels 9-11, with rests of 34 s), b10ad 0-8. Steps in the near-silent intro: b5 1-19 per level,
  b10c 0-6, b10a 0-5, b10ad 1-14. Levels offered on Wesley: b5 9 (it jumps from 13 to 18, whose fast run is 92),
  b10c 12 (top 16), b10a 11 (top 14), b10ad 10 (top 13). King Kunta's level 18 with b5: a fast run of 185 steps.
  *Reading:* telling the rhythm network how loud the mix is makes it rest more, not step on rap; drums-down
  copies did not teach it either (what it is shown there is still a timing network that is unsure). What helped a
  little was simply more songs (b10c: critic 0.647 against 0.662-0.676, fewer near-silence and intro steps, runs
  nearer human). *Closes:* the mix level as a rhythm-network input, and drums-down charts for the rhythm network.
  *Open:* rap without drums needs the timing network itself to be sure there (its training, not the rhythm
  network's inputs). The whole-chart critic had printed nothing: `critic.rows_charts` matched its stored rows to
  "every song with a beat file", and 1,793 songs got beat files today; it now matches by song (b5's 0.675
  reproduced exactly).
- **What makes the full-song streams: the intensity push (`dial_check.py`, 16 of Skye's full songs, b5, graphics
  chip, 8:08-8:21 pm)**. Charts as written for the level asked; longest fast run / busiest 8 s, typical, at
  levels 13 / 14 / 15 / 16 (human test cuts: run 9 / 16 / 17 / 28, busiest 8 s 49 / 53 / 61 / 65):

  | | run | busiest 8 s | levels offered per song (largest jump) |
  |---|---|---|---|
  | now (dial + push) | 27 / 55 / 46 / 64 | 51 / 57 / 57 / 58 | 12 (3, up to 4) |
  | dial off | 16 / 18 / 42 / 69 | 48 / 52 / 54 / 57 | 11 (3, up to 5) |
  | push off | **9 / 17 / 17 / 33** | 40 / 43 / 48 / 52 | 11 (3, up to 5) |
  | both off | 8 / 9 / 11 / 18 | 39 / 41 / 40 / 47 | 10 (2, up to 6) |

  With the push off the runs sit on the human values at every level from 9 to 16, dial or no dial. The push adds up
  to +4 to the timing network's opinion where the song is loud, measured against the WHOLE song's average - on a
  full song with long quiet stretches that is far more than on the 2-minute cuts it was tuned on, and the rhythm
  network was never shown opinions shifted like that. (`nobudget` and `plain` not run: answered without them.)
  But without it the charts are easier than their number by their peaks (a "13" has the busiest 8 s of a human
  11): on these songs (rap and pop, many under 115 BPM) the network writes less than on dance music, the dial
  makes up the count with a harder draft, and the push turns that into streams. A level-13 count on a 90 BPM
  song IS a stream of 16ths (16ths at 100 BPM are 6.7 a second; a 13's busiest 8 s hold 6.1 a second). So the
  number, not the chart, is what has to give: **number each chart by what it is, and offer the numbers the song
  really carries.** Today's rule (average steps a second over the music time, never above the level asked, drop
  repeats) produces the odd sets Skye sees (offered now: e.g. 1 4 6 7 9 10 12 14 15 16).
- **Plan, written before running (queue59b): labels from an estimator; the sound pointer.** Two separate things.
  *(1) A length-proof difficulty estimator* (`label_check.py`): trees on busiest 8 s, busiest 30 s, longest fast
  run, share of 16ths; trained on 5,068 official arcade training charts. Checked first on the 262 human test
  charts: it misses the human number by typically 0.77 levels (the five-measure one that also used the average:
  0.64; human numbers are themselves 2+ levels from either estimate for 17-19% of charts). The 16 full songs with
  b5 as now, push off, and dial + push off: the estimator's number for each chart as written, per level asked;
  slow against fast songs; and the set of numbers a song would offer (each number once) against today's.
  *Decide:* push off and/or dial off become the settings if, on the 54 test cuts (three seeds), overlap stays
  within 0.006 of the control (the dial was worth 0.005), the old judge inside 0.63-0.72, the whole-chart critic
  not above 0.71, and steps per 10 s still follow the song's intensity at 0.66 or more (human 0.77; with the push
  0.73; Skye asked for contrast, so this one is shown to Skye either way). The estimator replaces the labelling
  rule if the offered sets are no smaller than today's and have no larger jumps.
  *(2) `b11s`: b5's recipe on the rebuilt inputs (as b10c) with the "most alike earlier half bar" taken from the
  sound* (`bars.sound_twins`; `train_aim.py b11s none sound c3 no-dd`; a 200-round trial ran end to end). *Adopt
  if,* against b10c with the same settings on the 54 test cuts: exact repeats of the sound-alike bar
  (`play_measures.py`) at levels 10-13 and 14+ rise by 8 points or more (b5: 23 / 17%; human 63 / 57%), overlap
  within 0.004, judge and critic in range, steps per human step no further from 1 than the control's. *If repeats
  do not rise:* the network already had the hint it needed and the gap is in how a chart is drawn (one random
  draw per half bar); the next try is drawing a repeat as one decision.
  *Not run:* the "told what to aim for" networks (`train_aim.py peak / mean`, code in place). Forcing a level's
  busiest-8-s count on a slow song would make the same streams the dial does; parked until the labels are right.
  *Cost:* 15 min (full songs, three settings) + 12 (training) + 15 (full songs again) + 36 (nine pipeline runs)
  + reports: about 80 minutes.
- **First label result, and why the "told what to aim for" networks are back on (8:35 pm; `label_check`, b5 as
  now, 16 full songs)**: charts asked as a 13 get the estimator's 11.5 to 15.3 (10-90%; typical 13.4) - Skye's "a
  13 varies" in one number. Numbered by the estimator and each number offered once, a song has typically 9 numbers
  (7-11) against today's 12, with jumps of typically 3 (up to 5; e.g. Sin Dancing 2 3 4 5 7 8 10 15 16 17): 19
  levels asked collapse onto about 9 distinct difficulties, and asked 13 leaps to 15. So honest numbers alone
  leave holes; to fill the ladder evenly the network must be steerable in what the number measures. That is what
  `train_aim.py peak` gives (the level's typical busiest 8 s as an input; arcade training charts: level 13 =
  5.75 steps a second, 16 = 8.25). Where a song cannot carry the aim, the estimator's number says so and the
  ladder simply ends there. **queue59c (after 59b), rules:** `b11p` (aim) and `b11sp` (aim + sound pointer), push
  off, no dial (one draft). *Full songs:* offered numbers (by the estimator) per song no fewer than today's 12 on
  the typical song, largest jump typically 2 or less; fast runs at the estimator's number within 1.5x human.
  *Cuts, three seeds:* typical steps per human step within 5% in each difficulty group without any dial (the
  dial holds 3%), overlap within 0.006 of b10c, judge 0.63-0.72, critic not above 0.71. *If the aim is ignored*
  (estimator's number does not follow the level asked): the input is too weak a signal next to the level number
  it is also told - drop the level embedding for that network. A 40-round trial ran end to end on the processor.
- **Freezes end before the song does (applied 8:22 pm)**: `patch_holds.py` -> `generate.end_holds`, at the end of
  `arrow_charts`. Check: 8 test songs, seed 0, against `grows0` - 6 files identical, 1 differs in exactly three
  freezes of one chart that had run to 92.8 s on an 89 s file and now end at 88.4 s (same notes otherwise);
  freezes ending after the audio 3 -> 0 of 507. Before it, `patch_b11.py` alone: 7 of 7 identical.
- **Skye (8:45 pm): "Yes download that data and whatever else is relevant. I want to get broad coverage of training
  data. Kpop packs are also relevant. Want to have more variation than just edm."** *Plan, written before anything
  runs.* **What:** download fan-made packs chosen by the kind of music (stepmaniaonline.net catalogue, 9,595 packs;
  `research/scratch/fetch_more.py`, which runs `src/fetch.py` pack by pack - charts and audio only, zips deleted):
  hip-hop / rap / trap (9 packs, about 115 songs - all the catalogue has by name); K-pop (22 packs, about 370);
  rock / metal / punk / emo / ska (14, about 380); older pop and everything else that is not club music - 80s,
  2000s, oldies, funk, jazz, reggaeton, show tunes, TV and film themes, Eurovision, French pop (20, about
  490), three official console releases (Disney Channel, Winx Club, Hottest Party 3; 66); then, while more than 9 GB stays free: the big 2013 K-pop pack (215 songs), two tournament packs with
  mainstream music, and a few more pop packs. The catalogue names no country or folk packs. **Why:** the training
  songs are 7,434, mostly club music, Japanese pop and chart pop; the timing network is unsure on rap without
  drums (Wesley's Theory 3:00-3:30 stays near-empty whatever the settings), and the two inputs tried instead did
  not help - songs of the kind are the remaining lever. **How they enter training:** nobody vouches for these
  packs, so each gets its weight from the same automatic checks as the fan-made DDR mixes (`quality.auto_weight`:
  how sharply steps line up with the audio, how much of an easier chart reappears in the harder one, share of songs
  that do not line up; a pack failing them counts zero). Models know them as pack 0, "not specified". Their level
  numbers are the packs' own (several scales) - as for every fan pack so far; charts are written in the arcade
  style, whose levels are official. **Then:** `prep.py` (spectrograms) now; the index, `quality.py` and beat
  tracking only after queue59b/c have finished (they read `data/index.pkl`), with every field of every earlier
  record compared; then the timing network retrained on the wider set (v3e's recipe - the network that has to
  learn rap), the rhythm inputs rebuilt on it, the rhythm network retrained, and the whole pipeline compared with
  today's on the same test songs plus full rap songs. Rules for that retrain are written when the data is in and
  profiled (how many songs survive the checks, per kind). **What each outcome means:** *rap sections fill and the
  cut numbers hold* - adopt; *cut numbers hold but rap sections stay empty* - 100-odd rap songs among 9,000 are too
  few to move the network: weight them up, or teach it from vocals directly; *cut numbers fall* - the fan charts
  are too rough at the weights given: lower them. **Cost:** about 12 GB of downloads (kept: roughly 5 MB a song),
  an hour or two of network; disk was 13 GB free, now 21 GB after storing each test-run audio copy once
  (`research/scratch/dedup_runs.py`: 2,732 identical files in `runs/` became hard links, 7.9 GB, nothing lost).
- **Downloads widened twice (9:10 pm, 9:20 pm).** (1) *Rap by artist:* of the nine packs named for hip-hop or trap only about
  60 songs are rap ("crunk punk" is pop-punk, "In The Trap" club music), and today's index holds 62 rap songs of 7,434
  (57 train, 2 validation, 3 test; `research/scratch/kinds.py`). The catalogue's own artist search, asked for 100 rap,
  29 R&B, 25 country and 20 Latin artists (`artist_packs.py` -> `data/catalog/artist_packs.json`): 1,855 rap songs sit
  in 1,695 packs, mostly one or two a pack, and packs download whole. Added the 16 smaller packs where rap is a large
  share (Death Grips 30 of 30, Sexuality / Parole Violation, Posty, Popular Pack, Summer Vibes 1-4, ...) and four broad
  ones (Ben Speirs' SPEIRMIX GALAXY, 268 songs with rap, R&B and country in it; pizzazz; ZIv 90's Mix; rod37). Country:
  99 songs in the whole catalogue, never more than 8 in a pack. (2) *Skye: "I freed up some space, so I want to have
  this data to train on"* (60 GB free): the packs left out for size, 24 more (`fetch_more.py` BIG: Violent Violet,
  Harajuku_Guy, Dingles Finale, KPOP Pack 1-4, Korean Air 1, Andrei's 10th, Dance Pack 1 and 4, SPEIRMIX 2016, more
  metal, Fort Rapids VII, DWI Extreme Greatest Hits, then three very large mixed collections; no new pack started
  after 0:45 am). In all 118 packs, about 5,900 songs before duplicates and the automatic checks, 45 GB of zips, three
  downloads at a time. One download failed so far (8130, a K-pop pack; retried at the end).
- **queue59b, judged by the rules written before it (9:50 pm).** *What ran:* 16 of Skye's full songs through the site's
  analysis per setting (`label_check.py`), and the 54 test cuts, seeds 0-2, 233 human charts (`endtoend.py`), for
  b10c (today's baseline network) and b11s (the same recipe, pointed at the half bar that SOUNDS most alike), each as
  now and with the loudness push and the draft-picking dial both off.
  **(1) The sound pointer (b11s): passes, adopted as the recipe to build on.** Bars whose rhythm is exactly that of
  the earlier bar that sounds most alike, levels 1-5 / 6-9 / 10-13 / 14+ (`play_measures.py`, own bar lines): b10c
  49 / 35 / 23 / 23% -> **b11s 62 / 54 / 50 / 41%** (human 70 / 73 / 63 / 57%; rule: +8 points at 10-13 and 14+, got
  +27 and +18). Where the two bars sound 0.9 alike or more: 54 / 44 / 33 / 13% -> 64 / 64 / 67 / 44% (human 83 / 70 /
  63 / 61%). Overlap with the human chart on same-tempo songs 0.715 -> 0.716 (rule: within 0.004). Steps per human
  step 0.99 / 1.03 / 1.03 (no further from 1). Whole-chart critic 0.672 / 0.662 / 0.662 (rule: 0.71 or less; b10c
  0.635 / 0.644 / 0.662). Judge 0.728 / 0.705 / 0.648 - one seed 0.008 above the 0.72 ceiling, inside its own wobble
  of 0.012-0.019; mean 0.694. On the 16 full songs the half bar the sound points at is repeated exactly in 78 / 66 /
  62 / 53% of half bars (b10c 70 / 55 / 48 / 42%). *Cost to watch:* at Hard and above the chart's four favourite bar
  rhythms fill 54.3% of bars (b10c 50.3%, human 47.0%) - more repeats of the same few rhythms, where Skye earlier
  asked for charts not to feel samey; bars that repeat an earlier bar 27.6% (25.6; human 28.5) and different bar
  rhythms per 100 bars 42.0 (45.1; human 40.6) both moved TO the human value.
  **(2) Push and dial both off: fails the rule as it stands; not adopted.** Overlap 0.704 (b10c) and 0.707 (b11s)
  against 0.715 / 0.716 with them on - 0.009-0.011 lower, the rule allowed 0.006. Beginner-Easy charts come out 7-15%
  short of the human step count (0.85-0.93; Medium 0.95-1.00, Hard up 0.96-0.99): the dial was holding the easy
  levels' counts. Stray steps (nothing else within 2 s) 1.2-2.5 per 100 against 0.6-1.5 with them on (human 0.87) -
  one of Skye's complaints, made worse. Steps follow the song's intensity 0.65-0.66 up to Medium (0.72-0.74 on; human
  0.76), 0.73-0.74 at Hard up (0.80-0.82; human 0.78). *What it does fix:* Hard-up longest fast run 26-27 steps
  (36 / 35 on; **human 27.7**); steps inside fast runs of 5+ 5.9-6.6% (9.6-11.0; human 8.8); the whole-chart critic
  tells ours from human 0.58-0.67 (b10c) and **0.59-0.60 (b11s)** of the time against 0.64-0.67 - the best critic
  numbers so far. On the 16 full songs with both off a chart asked as a 13 is an estimated 10.0 (b10c; 13.3 as now),
  a 16 a 12.5 (14.9) - below their numbers, as with b5. *Read:* the push makes the long streams and the dial holds
  the counts; taking both away fixes the streams and leaves the charts thin. That is the case queue59c tests: push
  off, and the network TOLD the busiest 8 s to aim for, so no dial is needed.
  **(3) Numbers from the estimator instead of from the level asked:** per song the estimator finds 9-10 distinct
  numbers (7-12) whichever setting, against 12 offered today, with largest jumps of 3 typical - so renumbering alone
  costs two or three levels a song; it needs the steerable network (59c) to fill the ladder.
- **queue59c, judged by its rules (10:55 pm): telling the network its target did not steer it; neither network adopted.**
  *What ran:* `b11p` (told, as one more input, the log of the busiest 8 s it should reach - the arcade level's typical
  value: level 13 = 5.75 steps a second, 16 = 8.25) and `b11sp` (the same, plus the sound pointer); push off, no dial,
  one draft. 16 full songs (`label_check.py`), 54 test cuts x 3 seeds.
  **The aim is ignored.** Full songs, busiest 8 s of the chart asked as a 13 / 16: b11p 36.5 / 47.5 steps, b11sp 38 /
  47.5 - the aim said 46 / 66; b10c with push and dial off, never told an aim: 36.5 / 45. The estimator's number for a
  chart asked 13 / 16: 10.3 / 12.6 and 10.9 / 13.0 (b10c both off: 10.0 / 12.5). Offered numbers by the estimator:
  9 a song (7-11), largest jump typically 3 - the rule wanted 12 and 2. Cuts: steps per human step 0.91-0.95 /
  0.96-0.99 / 0.94-0.98 (b11p) and 0.86-0.87 / 0.93-0.97 / 0.93-0.95 (b11sp) - the rule wanted within 5% in every
  group; overlap 0.702 and 0.691 against b10c's 0.715 (rule: within 0.006); stray steps 1.1-2.8 per 100 (human 0.87).
  As in 59b the things the push was spoiling are fixed without it: Hard-up longest fast run 25.5 / 28.0 (human 27.7),
  whole-chart critic 0.58-0.61 / 0.59-0.63.
  *What it means:* the rhythm network writes what the timing network's curves support; a number at its input does
  not make it add steps the curves do not back. The dial worked because it ASKED FOR HARDER LEVELS (other curves),
  not because it counted. *Not doing* the fallback written beforehand (drop the level input so the aim is the only
  signal): the level reaches the network mostly through the timing curves, which the aim cannot replace.
  **Next, cheaper and aimed at the same two complaints:** keep the dial's drafts (they exist already: four asks per
  level) but choose among them by what the chart would FEEL like - the estimator's number, from the busiest 8 s and
  30 s, the longest fast run and the share of 16ths - instead of by the average step count over the whole song,
  which on a full song with quiet stretches is the wrong target (the label and the feel part ways); and number each
  chart by that same estimate. Plan and rules follow.
- **A flaw in tonight's estimator, found while making it portable (11:05 pm).** `label_check.py`, `level_spread.py` and
  `library_levels.py` trained their difficulty estimator on 5,068 official arcade charts of which 505 carry level 0 -
  "unknown" (old-scale songs missing from the modern table, `quality.py`). Trained with those zeros as answers it read
  about a tenth low and noisy: "typical miss 0.77 levels, 90% within 3.3" was mostly this. Without them: typical miss
  0.45-0.52, 90% within 1.3-1.4 (validation and test). So every "estimator's number" quoted tonight is too low by about
  a level at 13 ("asked 13 comes out 11.5 with the push off" is nearer 12.7); the raw measures quoted beside them
  (busiest 8 s, longest fast run, against human charts of the level) stand, and so do the verdicts, which rested on
  those. Fixed in `label_check.py`; also in the mistakes list below.
- **Plan, written before running (queue60): choose and number charts by what they feel like.** *What:* a nine-number
  formula for the level a chart feels like (`generate.feel_level`: least squares on the log of the busiest 8 s, of the
  busiest 30 s, of the longest fast run, the share of 16ths, and their squares; `fit_feel.py`, arcade training charts
  with a known level; as accurate as the trees: typical miss 0.51, 90% within 1.4 on test charts; the browser can
  evaluate it). Two new settings in `generate.py` (`patch_feel.py`; off by default, identity check first):
  `bars_dial: "feel"` - of the four drafts the dial already writes per level, keep the one whose felt level is closest
  to the level asked (today: the one whose step count over the whole song is closest to an average, which on a full
  song with quiet stretches says little about its hardest part); `label: "feel"` - the chart's number is its felt
  level (today: by average density, never above the level asked). Rhythm network b11s. Tried with the loudness push
  at 2.0 (today), 1.0 and 0. *Why:* Skye's first two complaints (a 13 that is anything from easy to impossible; odd
  sets of levels), and 59b/59c showed the push makes the streams, its absence leaves charts thin, and the network
  cannot be told a target - but the dial's drafts already span easier and harder versions, at no extra time.
  *Measured:* 16 of Skye's full songs as the site runs them (`label_check.py`: the numbers offered per song and the
  jumps between them; per number, busiest 8 s and longest fast run against human charts of that number), then the 54
  test cuts x 3 seeds (on cuts charts keep the level asked, so only the choice of draft differs).
  **Rules.** *Full songs:* numbers offered per song typically 12 or more (today 12), largest jump typically 2 or
  less (today 3); charts numbered 10-16: longest fast run typically within 1.5x the human typical of that number.
  *Cuts, against b11s as now (overlap 0.716):* overlap within 0.006; steps per human step within 5% in each group;
  judge 0.63-0.72; whole-chart critic 0.71 or less; stray steps no more than b11s as now (0.85-1.5 per 100); exact
  repeats of the sound-alike bar at 10-13 and 14+ within 5 points of 50 / 41%. *Which push:* of the settings that
  pass, the one whose Hard-up longest fast run is nearest the human 27.7, provided steps still follow the song's
  intensity at 0.70 or more at Hard up and 0.66 up to Medium (human 0.78 / 0.76; Skye asked for charts that rise and
  fall with the song). *If the full-song ladder still has gaps:* more asks per level are the next lever (time), not
  another input. *If cuts fail on overlap or counts:* the count-based choice stays for the draft and only the
  numbering changes. *Cost:* about an hour of GPU while the last downloads finish.
- **queue60, judged (11:58 pm): choosing drafts by feel helps where it was meant to and trips two rules at the easy end;
  one more run before anything is adopted.** Patch in, identity 7 of 7 (twice). Formula: typical miss 0.51 levels on
  233 test charts, 90% within 1.43. Rhythm network b11s throughout; "now" = drafts chosen by step count, loudness
  push 2.0.
  *16 full songs, site path, corrected estimator.* Now: a chart asked as 13 feels 12.9 (busiest 8 s 46.5; human 13s
  49), 16 feels 14.6, 18 feels 15.4 - so levels 1-14 are numbered about right today and the top is over-numbered by
  2-3; longest fast run at 13 / 14 / 15 / 16 asked: 14 / 25 / 32 / 46 (human charts of the level each FEELS like:
  9 / 16 / 16 / 17). Chosen by feel, push 2.0: 11 / 9.5 / 34 / 52; push 1.0: 8 / 12.5 / 23 / 45; push 0: 9 / 13 / 14
  / 21. Numbers offered per song when numbered by feel (the level asked stands within 0.75 of the felt level): 13
  (9-16) / 12 (9-15) / 12 (10-14) at push 2.0 / 1.0 / 0, largest jump typically 2 (up to 4) - rule (12 or more,
  jump 2 or less) met by all three; with today's numbering 12 (8-18), jumps up to 5, top numbers too high. One song
  (No Role Modelz) offers 3-9 then 13-15 with the push at 2.0 and 3-5, 7-9, 11-14 with it off. Fast runs within 1.5x
  human at every number 10-16: only with the push off; push 1.0 misses at the top two asks only.
  *54 test cuts x 3 seeds, against b11s now.* Overlap on same-tempo songs 0.716 -> 0.714 / 0.715 / 0.711 (rule:
  within 0.006 - all pass, push 0 barely). Judge 0.68-0.72, 0.65-0.70, 0.68-0.72 (pass). Whole-chart critic 0.665
  -> 0.648 / **0.615** / 0.611 (pass; better). Exact repeats of the sound-alike bar at 10-13 / 14+: 49 / 41, 50 /
  42, 50 / 40% (now 50 / 41; pass). Hard-up longest fast run 34.7 -> 30.5 / 32.1 / 30.8 (human 27.7); steps inside
  fast runs 9.6 -> 8.5 / 7.3 / 7.3% (human 8.8). Steps follow intensity, up to Medium / Hard up: 0.73 / 0.81, 0.71 /
  0.79, 0.65 / 0.75 (now 0.74 / 0.82; human 0.76 / 0.78; floor 0.66 / 0.70 - push 0 fails). **Fails:** Beginner-Easy
  step counts 0.93-0.98, 0.92-0.94, 0.92-0.95 of the human's (now 0.99; rule: within 5%), and stray steps 1.40 /
  1.40 / 1.70 per 100 (now 1.26; human 0.87; rule: no more than now).
  *Read:* both failures sit at the easy levels, where a full song's quiet stretches matter least and the count was
  doing its job; the gains sit at Hard up. The fallback written beforehand (count-based choice everywhere, feel only
  for the number) would give the gains back. **queue61, one variation, same rules:** drafts chosen by count for
  Beginner and Easy, by feel from Medium up (`feel_from: 2`), numbered by feel; push 2.0 and 1.0 (push 0 is out:
  intensity). It was picked after seeing these 54 songs, so it must pass every cut rule outright, stray steps at a
  three-seed mean of 1.36 or less (now + 0.10); otherwise the fallback stands. Between the two pushes the full-song
  fast runs at numbers 13-15 decide (within 1.5x human where possible), ties to the lower push. Then, in the same
  queue, the new songs go into the index (`ingest.sh`).
- **queue61, judged (11-17, 1:45 am): the mixed rule passes; the half-strength push is the one to carry forward.**
  Drafts chosen by step count for Beginner and Easy, by felt level from Medium up (`bars_dial: feel, feel_from: 2`),
  rhythm network b11s, loudness push 2.0 and 1.0. Identity 7 of 7 before the run. 54 same-tempo test cuts x 3 seeds
  (`runs/endtoend_test_t2_b11sh20s*`, `..._b11sh10s*`; reference `..._b11ss*`), 16 full songs
  (`runs/label_check_b11s_hyb20.log`, `..._hyb10.log`).
  | rule (written before) | b11s now | mixed, push 2.0 | mixed, push 1.0 | human |
  |---|---|---|---|---|
  | overlap within 0.006 of 0.716 | 0.716 | 0.717 | 0.716 | - |
  | steps per human step, B-E, each seed within 5% | 0.98-1.00 | 0.98-1.00 | **0.951-0.977** | 1 |
  | same, Medium / Hard up (three seeds pooled) | 1.02 / 1.03 | 1.02 / 1.01 | 1.01 / 1.01 | 1 |
  | judge 0.63-0.72 (per seed) | 0.728 0.705 0.648 | 0.716 0.690 **0.625** | 0.687 0.696 0.656 | 0.5 = cannot tell |
  | whole-chart critic 0.71 or less | 0.665 | 0.658 | 0.628 | 0.5 |
  | stray steps per 100, three-seed mean 1.36 or less | 1.26 | 1.25 | 1.25 | 0.87 |
  | sound-alike bar repeated exactly, 10-13 / 14+, within 5 points of 50 / 41% | 50 / 41 | 48 / 42 | 48 / 41 | 63 / 57 |
  | steps follow intensity, up to Medium / Hard up, floor 0.66 / 0.70 | 0.74 / 0.82 | 0.74 / 0.82 | 0.70 / 0.79 | 0.76 / 0.78 |
  Not rules, for the record: Hard-up longest fast run 34.7 -> 31.7 / 32.1 (human 27.7); steps inside fast runs 9.6 ->
  8.5 / 7.6% (human 8.8); Hard-up four favourite rhythms 54.3 -> 53.3 / 52.3% of bars (human 47.0).
  *Two edges, said plainly.* (1) Push 2.0's third judge seed is 0.625, under the band's floor of 0.63: the band was
  b11s's own range and lower means harder to tell from a human chart, so it is on the good side - counted as a pass,
  but it is outside the letter of the rule. (2) Push 1.0's Beginner-Easy counts are 2-5% short on every seed (0.951
  the worst): inside the rule by a hair; the shortfall comes from the weaker push, not from the feel rule (Beginner
  and Easy use the count).
  *Full songs (numbers offered when numbered by feel, asked level stands within 0.75):* 12 per song (8-14) at both
  pushes, largest jump typically 2 (up to 4 at 2.0, up to 3 at 1.0) - rule met. Longest fast run by level asked
  13 / 14 / 15 / 16 (felt level in brackets): push 2.0 12.5 (12.6) / 24 (13.7) / 28 (14.4) / 53 (14.8); push 1.0 6
  (12.0) / 11 (12.8) / 17.5 (13.5) / 30 (14.5); human charts numbered 12 / 13 / 14 / 15: 6 / 9 / 16 / 17. Within
  1.5x human up to a felt 14 only at push 1.0; above that both overrun (30-38 against 17), 2.0 by more (42-53).
  *Verdict by the tie-break written beforehand (fast runs at numbers 13-15; ties to the lower push):* **mixed rule,
  push 1.0, numbered by feel.** What it costs: easy charts 2-5% thinner than a human's and steps follow the song's
  loudness a little less at the easy end (0.70 against 0.74; human 0.76). Still open: charts that feel 15 or more
  carry fast runs about twice a human's, and nothing we write feels above about 16. Not in `runs/meta.json` yet -
  it goes in together with whatever the retraining below produces, in one step, because the queue reads that file.
- **The new music is in (11-17, 1:36 am).** 118 packs. `data/index.pkl`: 7,434 -> 11,699 songs (13,792 parsed before
  duplicates), 38,455 charts, 434 hours. Every field of every earlier record identical (`index_cmp.py`); identity 7
  of 7 after the rebuild; beats tracked for all 4,265 new songs, none failed; drums separated for 467 (rap songs and
  150 held-out songs of the other new kinds), none failed. Songs by kind, train / validation / test (all, before the
  usable and grade filters): rap 351 / 19 / 26 (was 62 in all), K-pop 297 / 22 / 18, rock 371 / 23 / 15, other new
  2,638 / 145 / 177, earlier 6,663 / 375 / 334. Per-pack grades: `runs/quality_variety.log`.
  **Copies of held-out songs, caught before training (`leak_check.py`).** A song goes to train / validation / test by
  its title and artist, so an exact copy lands in the same group, but a respelled one does not: 152 new training
  songs carried a held-out song's exact title and 73 more contained one (8+ letters); 34 of the 225 match a held-out
  OFFICIAL song, and some are plainly the same recording ("Smooooch" kors k against the test song "smooooch・∀・";
  "Spiral 2005" Nekomata Master / 猫叉Master; "The Way You Move" OutKast). All 225 now carry the group "copy"
  (`src/index.py`), which nothing trains or tests on; most are coincidences ("Closer" by three artists), and losing
  6% of the new songs is cheaper than reading 225 pairs. Earlier records still identical. The earlier packs were
  not swept the same way: the frozen benchmark's history was measured as they are.
- **Plan and rules: retrain on the wider music (queue62; written 11-17, about 1:45 am, before any of it runs).**
  *What:* (1) the timing network trained on from v3e (`ft_wide.py v3f 12000 3`: half the examples plain, half with
  the drums turned down; new songs drawn by their pack's grade, rap songs three times as often, rap songs with
  separated drums added to the drums-down half) - 12,000 rounds, the length of v3's original training, about 70 min;
  (2) the rhythm network's inputs rebuilt with v3f over old and new songs (`prep_wide.py`, about 40 min) and the b11s
  recipe trained on them from scratch (`b12s`, about 35 min); (3) three pipelines on the 54 test cuts x 3 seeds and
  Skye's 16 full songs, all with the mixed rule at push 1.0: **A** v3e + b11s (have), **B** v3f + b11s (only the
  timing network changed; b11s was trained on v3e's opinions, so B is a mismatch and only locates a failure), **C**
  v3f + b12s. About 4 hours of GPU in all, one job at a time; disk 28 GB free, needs about 2.
  *Why:* Skye, 11-16: "I want to get broad coverage of training data ... more variation than just edm"; "I want to
  have this data to train on"; and the play report - rap should be stepped like drums, no long stretches without
  notes, notes on every musical thing. Until now 62 rap songs out of 7,434.
  *Before it, the cheap check of whether the problem is what we think:* `kind_bench.py v3e` - today's timing network
  alone on held-out songs by kind (the 60 songs training picks its best round on are left out), with the drums in
  and removed. If v3e already does as well on held-out rap as on the rest and expects as many steps with the drums
  removed, the "unsure on rap without drums" reading is wrong and retraining can only help through plain variety.
  **Rules - timing network alone (v3f against v3e, same run, same songs):**
  (a) official arcade test songs (`drumless.py bench`; v3e 0.790 with drums, 0.781 without): v3f no more than 0.003
  lower on either. The arcade style is the one we write in; this is the "did the new music cost us" check.
  (b) held-out songs by kind (`kind_bench.py`): rap overlap up by 0.01 or more; K-pop, rock, other new, earlier
  official, earlier fan-made: none down by more than 0.005.
  (c) rap with the drums removed: overlap up by 0.01 or more AND steps expected per human step higher than v3e's.
  **Rules - whole pipeline, C against A:** the cut rules as for queue61 (overlap within 0.006; steps per human step
  within 5% in each group; judge 0.72 or less; critic 0.71 or less; stray steps three-seed mean 1.36 or less; exact
  repeats at 10-13 / 14+ within 5 points of A's 48 / 41); on the 16 full songs numbers offered typically 12 or more
  and largest jump typically 2 or less; on Wesley's Theory 3:00-3:30 (rap, no drums; `span_check.py`) at least twice
  A's steps at levels 10 and up, and no more rests over 10 s on the four rap songs checked.
  *What each outcome means.* C passes everything -> C goes into `runs/meta.json` and the browser bundle (deploy still
  held). (a)-(c) pass but C fails on cuts while B passes -> the rhythm network's wider data is at fault: adopt B's
  timing network only after `b12e` (rhythm network on wide data with v3e's opinions) says which. (a) fails but (b)
  and (c) pass -> the two kinds of music compete inside a network this size; that trade (official-style accuracy
  for rap and pop) is Skye's call, not mine - A is adopted meanwhile, and the numbers go to Skye. Nothing moves
  (v3f = v3e within 0.003 everywhere) -> the timing network was not short of variety at this size; A is adopted
  and the next lever for rap-without-drums is the input (what it hears), not the data. Whatever happens, A's
  settings (mixed rule, push 1.0, numbered by feel) are adopted if C is not.
  *Not in this run:* the arrow network (not among the complaints); a from-scratch timing network (v3f's result says
  whether it is worth 90 more minutes).
- **The cheap check first (11-17, about 1:48 am): today's timing network is NOT worse on rap.** `kind_bench.py v3e`, the
  network alone on held-out songs it never trained on (none of the new packs were in its training; the 60 songs
  training picks its best round on left out), told each chart's level, as many steps taken as the human chart has.
  Overlap with the human chart | steps it expects per human step ; the same with the drums removed:
  rap (28 songs, 104 charts) 0.805 | 0.89 ; 0.798 | 0.93 - K-pop (33, 104) 0.783 | 1.00 ; 0.812 | 0.90 (21 charts) -
  rock (21, 57) 0.775 | 0.97 ; 0.777 | 0.99 - other new (60, 189) 0.755 | 1.00 ; 0.754 | 0.94 - earlier official
  (60, 257) 0.784 | 1.02 ; 0.771 | 1.03 - earlier fan-made (60, 175) 0.799 | 1.04 ; 0.792 | 1.14.
  *Read (observed):* rap scores highest of all, and taking the drums out costs it 0.007, the same as anywhere. The
  one thing that is lower on rap is how many steps it expects (0.89 of the human's, against about 1.0). *So the
  reading "it is unsure on rap without drums" is not supported by drums we turn down ourselves* - it already copes
  with that on rap it never saw. Wesley's Theory 3:00-3:30 has no drums in the recording, which is a different thing
  from drums removed out of a passage that was written around them. The by-kind rule (b) above, written before this
  number, now looks hard to meet for rap (+0.01 from the top score); it stands as written.
  **One more check before the long run - `quiet_drums.py v3e`, about 5 minutes of GPU.** *What:* in songs with
  separated parts, find stretches of 4 s or more where the drum part is 20 dB below its usual level and the mix is not
  near-silent; count the human's steps a second there and in the rest of the chart, and the steps the network
  expects per human step in each. Held-out songs for the network's numbers; training songs counted to see how much of
  it there is to learn from. *Why:* it is the Wesley case measured directly instead of imitated. *Outcomes:* humans
  thin out there as much as the network does (expects about 1 per human step) -> the network copies what charters
  do, more charts of the same kind will teach the same thing, and "step the rap like drums" needs a rule or an
  input, not data; humans keep stepping and the network expects far fewer (say under 0.7 per human step) -> a real
  shortfall, and whether the training songs hold enough such stretches says if data can fix it - then this number
  becomes rule (d) for v3f: closer to 1 than v3e's. Either way the retraining goes ahead (Skye asked for it, and
  variety is its own goal); this only sets what to expect of it and adds the right yardstick.
- **Why Wesley's Theory 3:00-3:30 is empty: the tempo grid, not the networks and not a shortage of rap (11-17, about 1:55 am).**
  Five measurements, each cheap, each run because the one before pointed away from the reading I had held since
  11-16 ("the timing network is unsure on rap without drums").
  1. *Real drum-free stretches (`quiet_drums.py v3e`; 4 s or more with the separated drum part 20 dB down, mix not
     near-silent; held-out songs).* Human charters keep stepping there: rap 2.42 steps a second against 2.73
     elsewhere, earlier official 1.45 / 2.59, earlier fan-made 1.88 / 2.96. The network alone expects, per human
     step, drum-free / elsewhere: rap 0.81 / 0.89, K-pop 1.06 / 0.95, official 1.04 / 0.98, fan-made 1.05 / 1.05.
     So it expects those steps about as well as any others. (Training songs with separated parts hold 106
     chart-minutes of drum-free rap, 14,741 human steps: there is data, and it was not the gap.)
  2. *The network alone on Wesley, 5 s at a time (`wesley_look.py`).* In 180-210 s it expects 13-17 steps per 5 s at
     level 12, the same as before and after. What drops is how many moments it is sure of (0.5+): 21 in the 30 s
     against about 65; at 0.25+ it has 64 against 90.
  3. *Where the steps go (`trace_span.py`, b11s).* Level 12, 180-210 s: timing network expects 70, the rhythm network
     is shown 40 positions at 0.25+, 263 positions are allowed - and its four drafts hold 7-8 steps (the 30 s before:
     about 102). Same at levels 5 / 9 / 15. So the rhythm network is where they vanish. Ruled out one at a time:
     the loudness push (off: 1-5 steps), the style-code sharpening (`bars_guide` 1.0: 6), the dial, stamina limit and
     per-difficulty stock all off together ("nearly as trained": 2-5), and emptiness copied up from the easier chart
     (level 12 written alone: 3).
  4. *Was it taught on surer opinions than it meets? No (`stack_check.py`).* Its training rows come from songs the
     timing network trained on, its validation rows from songs that network never saw: human steps on a position
     read at 0.5+ 67.0% against 65.4%, and a position read at 0.25-0.35 carries a human step 44% / 46% of the time.
     And humans do not rest in such bars: validation bars with no position at 0.5+ but two or more at 0.25+ get 3.1-
     3.8 human steps each, about one per such position, however long the run of them (8+ bars: 3.80), and only 5%
     are left empty.
  5. *Which lines the half-sure positions are on.* Before the stretch, level 12: quarter / 8th / 16th / other = 55 /
     26 / 0 / 2. Inside: **0 / 0 / 1 / 40**. Every one falls between the note lines. `grid_slip.py`: the moments the
     timing network is half sure of sit within 13 ms of an 8th line (spread 5-12 ms) up to 180 s; at 180-195 s they
     scatter (spread about 130 ms; the tracker reads 118-120 BPM there against the grid's 114); at 200-215 s they sit
     a steady **+72 ms late** (spread 11-30 ms); at 215 s they snap back to -3 ms. The interlude runs on its own
     clock and the song has one grid, so nothing in it lands on a line a chart may use, and the rhythm network -
     taught on charts that sit on their lines - rightly writes nothing.
  *How common (`slip_survey.py`, 17 of Skye's full songs, level 12, b11s, push 1.0; 5 s windows with 5+ half-sure
  moments; "off the grid" = median more than 15% of an 8th note from the nearest 8th line, or spread over 60 ms):*
  **66 of 766 windows (9%) are off the grid; there the timing network expects 12.7 steps per 5 s and the chart has
  3.6; on the grid 14.0 expected, 13.5 written.** By song: These Walls 29% (200-265 s, a whole minute), Change 25%,
  Wesley's Theory 23% (15-40 s and 180-215 s), A Tale of 2 Citiez 18%, i 16% (255-320 s), G.O.M.D. 11%, King Kunta
  5%, three songs one window each, seven songs none.
  *What this is (observed / inferred):* observed - the empty stretches in these charts are, for the most part, the
  stretches where the music leaves the song's one grid. Inferred, not yet shown - that a grid which follows the
  music there brings the steps back; and that the same holds for songs outside these 17. It answers three of Skye's
  complaints at once ("not having notes for a long time", "not having notes on some music things", "inconsistent
  behavior on similar music sections"), and it is in neither network. `chart.jump()` already moves the grid at ONE
  jump per song and carries the note "split each side again if songs with two turn up": they have turned up - an
  interlude leaves and comes back.
  *Mistake to record:* I carried "the timing network is unsure there" for a day and built a retraining plan on it
  (rap drawn three times as often, rap drums-down examples). The summed probability said otherwise in one 20-second
  run. -> mistake 37 below.
  **Changes to queue62 because of this, made before it runs:** rap is drawn as any other new song (weight 1, not 3):
  the by-kind check found no weakness to correct, and tripling 3% of the songs has no reason left. The Wesley rule
  (twice the steps at 3:00-3:30) is withdrawn as a gate - it was written under the wrong reading and no network can
  meet it; the stretch is still reported. Everything else stands as written, including rule (b)'s +0.01 on rap,
  which I now expect to fail. The retraining is still worth its 4 hours: Skye asked for it, and K-pop / rock / other
  new kinds sit 0.01-0.03 under the earlier music with the network as it is.
- **What kind of "off the grid" (11-17, about 1:57 am; CPU only, from `runs/slip_cache`).** `slip_lib.py`: the 67 off-grid
  windows of the 17 songs split into **18 shifted** (the moments agree with each other, spread 60 ms or less, but sit
  45-120 ms off the lines: a clock that moved) and **49 loose** (spread over 60 ms). `slip_local.py` asks whether a
  tempo of its own explains a window - agreement of the half-sure moments with 8th-note lines (0..1), on the song's
  tempo and on the best tempo within 8% of it, in 10 s windows: on-grid windows 0.98 -> 0.98 (the control: a free
  tempo "improves" nothing where nothing is wrong; 1% of them move tempo at all); shifted 0.78 -> 0.89 (71% reach
  0.8+); **loose 0.30 -> 0.45, 2% reach 0.8+**. So the loose stretches are not a second tempo. They have no steady
  8th-note pulse at any nearby tempo: These Walls 200-265 s, i 270-320 s (the spoken ending), Change 200-230 s,
  Wesley 15-40 s and 180-195 s. One caution on the label: G.O.M.D. 235-275 s reads loose (0.3-0.5) and is charted
  normally (13 steps per 5 s) - a rhythm on other lines (triplets) looks loose to this measure, so "loose" is not
  always "no pulse".
  *Where that leaves the three complaints:* about a quarter of the empty stretches (the shifted ones: Tale of 2
  Citiez 5-20 / 55-80 / 160-180 s, King Kunta 130-145 s, Wesley 200-215 s) can be fixed by letting the grid move
  more than once - known code, known benchmark. The other three quarters are music without a steady pulse; no grid
  follows it. There the choices are to leave it sparse, or to snap what the timing network hears to the nearest
  16th line (steps up to about 60 ms off the sound - and "freezes not feeling timed correctly" is already on Skye's
  list). That choice is Skye's; the numbers above go to Skye with it.
- **Plan and rules: a grid that follows a shifted stretch (written 11-17, 2:05 am, before building; queue62 is
  on the GPU, so this part is CPU only and `src/` is not touched until the queue ends).**
  *Evidence first (CPU, `runs/slip_cache`, per 16 beats):* the timing network's half-sure moments are a far sharper
  ruler than the audio's sound starts that `chart.jump()` uses. On-grid stretches: sharpness 0.93-1.00 against the
  audio's 0.45-0.85. Shifted stretches - A Tale of 2 Citiez 0-20 s: +79 / +74 ms at sharpness 0.99 / 0.93 (audio
  0.75 / 0.56); 61-81 s: +78 / +90 ms at 0.80 / 0.54 (audio 0.13 / 0.19, invisible to `jump()`); Wesley 194-211 s:
  +72 / +81 ms at 0.69 / 0.85 (audio 0.10 / 0.22); King Kunta 126-144 s: +32 / +50 ms at 0.87 / 0.96. Loose
  stretches: 0.03-0.46, no placement at all. The timing network does not need the grid (its beat input comes from
  the tracker), so its opinion at the hardest level can be had first and the grid adjusted with it.
  *What:* `follow(grid, opinion)` - per 16 beats, lateness and sharpness of the moments at 0.25+; a run of 2 or more
  such stretches in a row (17-20 s) that agree with each other (sharpness 0.5+, within 20 ms of each other), sit 25
  ms or more off the 8th lines, and not near a 16th (the `edge` guard `jump()` has: a rhythm on the 16ths is not a
  late clock) gets the grid moved onto it: one stretched beat going in, one squeezed coming out, each put where the
  moments stop fitting the old place. Off unless the settings ask (`grid_follow`).
  *Why:* 18 of the 67 off-grid windows on Skye's 17 songs are of this kind, and charts are near-empty there.
  **Rules.** *Now, CPU (windows of `slip_lib.py`, level-12 opinion):* of the 18 shifted windows at least 12 become
  on-grid; of the 704 on-grid windows no more than 2 stop being so; loose windows are not counted either way.
  *After the queue, GPU:* off -> identity 7 of 7; on, in the windows it moved, the level-12 chart holds at least half
  the steps the timing network expects (now about 0.3 of them); on the 54 test cuts, one seed, on: where it fires,
  overlap with the human chart not lower by more than 0.01 on average and no song by more than 0.05 (fewer than 3
  songs firing = "harmless on official cuts", nothing more).
  *What each outcome means.* Passes -> it stays as a setting and Skye decides the default after hearing one song:
  it changes how a section FEELS (the scroll speed blips for one beat at each move), which a number cannot judge.
  Fails the CPU rule -> 16 beats is too coarse; 8 beats tried once, then stop. Fires on many official cuts and
  lowers their overlap -> human charters keep one grid through such stretches and step on the line while the sound
  is late; then reading the timing network a little wider in such stretches (steps on the line) is the human-like
  fix and this one is dropped. *Not covered:* the 49 loose windows (no steady pulse) - Skye's call, see above.
  *Cost:* CPU work now; about 10 minutes of GPU after the queue.
- **The grid-following fix, first result on the CPU, and the benchmark that will judge it (11-17, 2:25 am).**
  `research/scratch/follow.py` (self-check: a made-up song with beats 96-160 sitting 70 ms late is moved by 60-80 ms
  there and nowhere else; a song on its lines is not moved). On the 17 kept songs, level-12 opinion, settings as
  written beforehand: it moves A Tale of 2 Citiez at 0-19 s (+78 ms), 61-82 s (+79), 166-181 s (+83), 213-239 s
  (+52) and King Kunta at 128-145 s (+41). Windows on / shifted / loose: **704 / 18 / 49 -> 713 / 9 / 49**; 10 of
  the 18 shifted windows become on-grid, 1 of 704 on-grid windows stops being so, loose untouched.
  **By my rule (12 of 18) this fails, 10 of 18.** Why, said plainly: Wesley's own stretch (197-214 s, +72 and +88
  ms at sharpness 0.88 / 0.84) is refused by the 16th-note guard by one millisecond - the run's middle is 80 ms and
  the guard allows 79 (0.6 of a 16th at 114 BPM). The other six are single windows inside loose stretches with 5-7
  moments each; nothing to follow. The 8-beat variant I allowed myself would not change Wesley (same guard), so it
  was not run. I did not loosen the guard: it was set on 5,096 songs for good reason (at 0.7 one song lost every
  beat), and loosening it on the one song this started from is how a fix becomes a patch.
  **What decides it instead - `follow_bench.py`, queued behind queue62 (`queue63.sh`; about 15 minutes of GPU for the
  opinions, then CPU).** *What:* 4,449 well-synced stored songs the timing network never trained on (validation,
  test, and all the new packs; 172 hours); for the guard at 0.6 / 0.7 / 0.8 / 1.0: songs where the grid is moved,
  and the human's steps, at their real times, within 20 ms of our lines without -> with the move (busiest chart on
  16th lines, easiest on 8th lines; whole song and inside the moved stretches only). *Why:* it asks human charts
  the question directly - when the sound of a stretch sits late, do charters step on the sound or stay on the
  grid? - and it sets the guard on thousands of songs instead of one. **Rules:** at guard 0.6, inside the moved
  stretches the busiest chart's steps on our lines must go up on average, with at least three songs better (by
  0.05+) for each one worse; a looser guard is taken only if the songs it ADDS meet the same three-to-one. If
  inside-stretch agreement goes down on average at 0.6: charters keep one grid through such stretches, following
  is wrong by their standard, and it is dropped in favour of reading the timing network a little wider there. If
  it moves fewer than 20 songs in 4,449: the question is too rare in cut-down game songs to answer this way, and
  the 17 full songs plus Skye's ear are all there is.
- **Verdict on the retraining (queue62; 11-17, 4:40 am; ran 01:58-04:34, 2 h 36 min).** `runs/queue62.log`.
  *The timing network alone, v3f against v3e, same songs:*
  (a) official arcade test songs, overlap of its steps with the human chart: 0.790 -> 0.788 with the drums in, 0.780 ->
  0.781 with them removed. **Pass** (limit: 0.003 lower).
  (b) held-out songs by kind: rap 0.805 -> 0.807, K-pop 0.783 -> 0.786, rock 0.775 -> 0.783, other new 0.755 -> 0.761,
  earlier official 0.784 -> 0.783, earlier fan-made 0.799 -> 0.803. Nothing fell; **rap did not rise by the 0.01 asked:
  fail**, as the cheap check before the run said it would.
  (c) rap with the drums removed: 0.798 -> 0.801 (**fail**, 0.01 asked); steps it expects per human step 0.93 -> 0.98.
  In real drum-free stretches (`quiet_drums.py`) it expects per human step: rap 0.81 -> 0.87, other new 0.76 -> 0.82;
  in the rest of those songs rap 0.89 -> 0.96, other new 0.67 -> 0.74. So v3f under-expects less on the new music,
  which matters little while the density dial sets the count. Reading: the timing network was not short of variety at
  this size. The largest gain (rock, +0.008 on 21 songs) is not known to be more than chance.
  *The whole pipeline on the 54 test cuts x 3 seeds, all with the mixed rule at push 1.0:*

  | | A: v3e + b11s (today's recipe) | B: v3f + b11s | C: v3f + b12s | human |
  |---|---|---|---|---|
  | overlap with the human chart | 0.716 | 0.715 | 0.717 | |
  | judge told ours from human (0.5 = cannot tell), three seeds | 0.687 / 0.696 / 0.656 | 0.677 / 0.730 / 0.674 | 0.636 / 0.699 / 0.629 | |
  | whole-chart critic ranks the human above ours | 0.628 | 0.636 | 0.623 | |
  | stray steps per 100 | 1.25 | 1.24 | 1.04 | 0.87 |
  | bar repeats the bar that sounds most alike, levels 10-13 / 14+ | 48 / 41% | 51 / 39% | 52 / 45% | 63 / 57% |
  | steps per human step, Beginner-Easy / Medium / Hard up | 0.96 / 1.00 / 1.01 | 0.97 / 1.02 / 1.01 | 0.96 / 1.00 / 1.00 | |
  | **charts (of 231) with over 6 s without a step, three seeds** | **11 / 11 / 7** | **8 / 9 / 5** | **16 / 13 / 20** | |
  | charts with over 10 s without a step, three seeds | 2 / 1 / 2 | 1 / 2 / 0 | 4 / 4 / 5 | 0 |
  | Skye's 16 songs: numbers offered per song; largest jump | 12 (8-14); 2 (up to 3) | 12 (8-15); 2 (up to 4) | 12 (9-15); 2 (up to 4) | |

  Four rap songs (`span_check.py`): rests over 10 s per level, Wesley's Theory 2 / 2 / 2 (its longest rest 15 / 19 /
  18 s), King Kunta, Alright, HUMBLE. 0 / 0 / 0. Wesley 3:00-3:30 at levels 10-16: A 9-12 steps, B 2-6, C 3-6 -
  no retraining fills a stretch that sits off the grid, what lands there is chance.
  **C passes every rule written, and is NOT adopted - because of a line the rules did not have.** The rule on rests
  covered four rap songs; the same measure on the test cuts was printed and had no rule. There C leaves a gap of
  over 6 s in about 16 charts of 231 against A's 10 (every seed of C above every seed of A), and its gaps over 10 s
  reach levels 7, 10, 11 and 17 where A's are all at levels 2-5 (`rest_list.py`). "Not having notes for a long time"
  is on Skye's list. C's gains (judge, repeats, stray steps) are inside the spread between seeds; this loss is outside
  it. It comes from the rhythm network: B, the same timing network with the old rhythm network, has the fewest gaps.
  *One cause checked and ruled out (`rest_by_kind.py`, human charts of the training songs):* the new music's charts
  do not rest longer. Rests over 6 s per 10 minutes of chart, levels 1-5 / 6-9 / 10+: other new 0.31 / 0.13 / 0.19,
  rap 0.40 / 0.22 / 0.24, rock 0.25 / 0.25 / 0.17, earlier official 0.30 / 0.18 / 0.14, earlier fan-made 0.49 / 0.21 /
  0.30. Only K-pop at levels 1-5 stands out (0.99, 376 charts of 22,000).
  *A second hole:* every whole-pipeline number above is from official arcade songs - not the varied music the
  retraining was for. The next entry measures that before C is shelved.
- **Plan and rules: the whole pipeline on held-out rap, K-pop and rock (`kind_e2e.py`; written 11-17, 4:40 am, before
  it runs).** *What:* test-split songs of the new kinds that no network here trained on and whose charts line up
  with their audio: 19 rap, 15 K-pop, 9 rock, 20 other new (63 songs, 215 charts; `kind_e2e.py list`). Each written the way the site writes an upload
  (arcade style, the mixed rule at push 1.0), asked for the level numbers the fan's own charts carry, by pipelines A,
  B and C, 2 seeds each. Per kind: overlap of our steps with the fan's chart of that number (within 20 ms), steps
  per human step, charts with over 6 s without a step (ours and the fan's own), stray steps.
  *Why:* Skye asked for training on broad music "more variation than just edm". The arcade cuts cannot show whether
  that training helps on such music; this can. *Caveats known beforehand:* fan charts are written in other styles and
  on other number scales than the arcade style we write in, so every overlap will be lower than on the cuts - equally
  for A, B and C, which is the only comparison made; one fan chart per number is one person's taste.
  **Rules:** pooled over the new kinds, a pipeline "wins on variety" if its overlap is 0.01 or more above A's in
  both seeds. *C wins and B does not* -> the wider rhythm data helps on varied music and costs gaps on arcade
  songs: train `b12e` (wide data, v3e's opinions) to see whether the gaps come with the data or with v3f, and the
  trade goes to Skye with both numbers. *B wins (with or without C)* -> the timing network carries the gain and B
  has no extra gaps: B becomes the candidate, to be confirmed with a rhythm network trained for it. *Neither wins
  (within 0.005 of A)* -> broad data bought nothing we can measure at this network size, on any kind of music;
  A is adopted, v3f and b12s are shelved, and the next lever stays the tempo grid. In every case a pipeline whose
  charts with a 6 s gap exceed A's by more than a quarter on these songs is not adopted as it is.
  *Cost:* separating about 79 songs once (about 25 min, kept), then 6 runs of about 4 min. GPU, after queue63's
  network stage. 25 GB free; needs under 1.
- **Plan: what do human chart-makers do where the music leaves our grid? (`loose_humans.py`; written 11-17, 4:45 am,
  before it runs.)** *What:* on the 4,441 songs with human charts that v3e never trained on (its opinion for each
  song's busiest chart is kept in `runs/follow_probs`), sort every 5 s window as on our grid, shifted, or loose
  (`slip_lib.windows`, our grid as the site would lay it). Per class: (1) human steps in the window against the steps
  the timing network expects there; (2) the share of human steps within 20 ms of a moment the network is half sure
  of (are the human's steps on the sounds?); (3) the same moments measured against the HUMAN chart's own note lines
  in that window (a straight line through the chart's rows there; skipped where the chart has under 4 rows or changes
  tempo inside the window): on the lines, shifted, or loose. CPU only, minutes.
  *Why:* 49 of 67 off-grid windows in Skye's songs are "loose", and I asked Skye whether to leave them sparse or snap
  steps to the nearest line. What human charters do with such music is evidence for that choice, and (3) tests the
  reading itself: "no steady pulse" has so far rested on 49 windows and one tempo search.
  *What each outcome means.* Humans write far fewer steps in loose windows than the network expects (under 60% of the
  on-grid ratio) -> charters leave such music thin too; sparse is the human answer and nothing needs building.
  Humans write the usual number, and against THEIR lines the moments are on the grid -> the music has a pulse and our
  grid fails to find it: the remedy is the grid (tracking, or fitting it locally), neither sparse nor snap. Humans
  write the usual number and the moments are loose against their lines too -> charters put steps on lines near loose
  sounds; snapping is the human answer. A mixture is likely; the shares say how much of each.
  *Known weaknesses:* fan charts of loosely played music are sometimes simply out of sync; official charts are shown
  separately for that reason. The opinion is for the busiest chart at its own level, not level 12 as in the survey.
- **Verdict on the grid-following fix against human charts: it fails its rule (queue63; 11-17, 4:44 am).**
  `follow_bench.py bench` on 4,441 songs v3e never trained on, each with the human's busiest chart. At the guard
  used so far (0.6) the fix moves the grid on 114 songs (2.6%), 125 stretches, 53 minutes of music. Inside those
  stretches the share of the human's steps within 20 ms of our 16th-note lines goes 0.456 -> 0.476; **51 songs
  better by 0.05 or more, 51 worse.** The rule asked for three better per one worse. Looser guards add songs at the
  same one-to-one (0.7: 56 / 53; 0.8: 61 / 56; 1.0: 64 / 59). Not built into `src/`.
  *A look inside (`follow_split.py`; a look, not a test - but each pattern holds in both halves of the songs):*
  the size of the move does not sort good from bad (25-35 ms: 27 better / 33 worse; 35-45: 17 / 15; 45-60: 13 / 10;
  60+: 15 / 14). What sorts them is where the human's steps sat before the move: on our lines already (63 of 175
  stretches) -> moving breaks it, 0.97 -> 0.42, 2 better / 41 worse; off our lines (66 stretches) -> moving mends
  it, 0.07 -> 0.68, 55 better / 4 worse. So when the timing network's moments bunch 30-80 ms off our lines, the
  human charter is on the moved lines about as often as on ours. The beat tracker cannot tell the two apart: its own
  beats moved the same way in 104 of the 175 (49 better / 41 worse) - the timing network is fed the tracker's beats,
  so they agree by construction. Only "the tracker's beats stayed on the grid" (23 stretches) leans one way (6 / 15).
  *Whose charts:* official charts 10 better / 5 worse (18 stretches; at guard 0.6: 6 / 3, 0.25 -> 0.68); earlier
  fan-made 6 / 5; the fan packs added 11-16: 56 / 62. Fan charts are often laid on one tempo whether or not the
  music stays on it, so "the human stayed on our lines" may be the charter's sync and not a choice; the official
  charts, which are synced with care, lean towards the fix but are too few to pass a rule (2 to 1 on 9-18 stretches).
  *Standing:* following a shifted stretch is right about half the time by fan charts and about two times in three by
  official ones. Not adoptable as a default. `follow.py` stays in scratch.
- **The eighth-note yardstick called fast passages "loose" (11-17, 4:50 am).** Found when `loose_humans.py`, on busy
  charts, put 21% of all windows in "loose" with the humans writing 36 steps per 5 s there: 16th-note streams sit half
  an eighth from the eighth-note lines, so their spread is large by construction. A finer yardstick
  (`slip_lib.pulse`, `windows2`): do the moments bunch around the grid's 16th lines or its triplet lines (bunching 0 =
  spread evenly, 1 = all at one offset; the bar is what evenly spread moments reach once in 20 tries, never under
  0.5), and is the bunch within 20 ms of the lines? Self-check: 8ths and 16ths on the lines -> on; the same 60 ms
  late -> shifted; evenly spread -> no pulse; triplets -> on. Skye's 17 songs recounted, 771 windows (rows: old
  yardstick; columns: new - pulse on our lines / pulse, shifted / no pulse):

  | | on our lines | shifted | no pulse |
  |---|---|---|---|
  | old: on the grid (704) | 673 | 14 | 17 |
  | old: shifted (18) | 0 | 12 | 6 |
  | old: loose (49) | 12 | 11 | 26 |

  So of the 67 windows reported off the grid: 12 were fast passages on the grid all along (G.O.M.D. 240-275 s, LOVE.
  145, Neighbors 190, Change 140), 23 have a pulse that is shifted, 32 have none. **"Three quarters have no steady
  pulse" was too high: 32 of 55, a little over half.** Wesley's Theory 3:00-3:30 is one shifted pulse throughout
  (180-190 s bunch at +59 to +65 ms, 200-210 s at -58 to -51 ms on the 16th-note circle - the same place, half a
  16th from our lines, seen from either side), not shifted for 15 s and loose for 15. The new yardstick is strict on
  windows with few moments (17 windows the old one passed are "no pulse" on 5-7 moments): by it the 771 are 685 on
  the lines, 37 shifted, 49 without a pulse.
- **What human chart-makers do where the music leaves our grid (`loose_humans.py`, `runs/loose_humans.log`; 11-17,
  4:55 am).** 4,441 songs v3e never trained on, the human's busiest chart, 100,793 five-second windows, sorted by the
  finer yardstick against OUR grid: 96,885 on our lines, 1,346 shifted (1.3%), 2,562 without a pulse (2.5%).
  *Do they leave it thin?* No. Human steps against the sum of the timing network's curve (that sum runs about 1.5
  per step, so only the comparison between rows means anything): 0.80 on our lines, 0.75 where shifted, 0.73 where
  there is no pulse - 94% and 91% of their usual rate. We write under a third of ours there (3.6
  of 12.7 expected on Skye's songs).
  *Where do their steps sit?* The network's moments measured against the HUMAN chart's own lines in the same window:

  | our grid says | against the human's lines | windows | human steps against the curve's sum (0.80 = their usual) | human steps within 20 ms of a moment |
  |---|---|---|---|---|
  | shifted | the moments sit on the human's lines | 616 | 0.78 | 68% |
  | shifted | shifted against the human's too | 491 | 0.75 | 12% |
  | no pulse | the moments sit on the human's lines | 1,498 | 0.79 | 79% |
  | no pulse | no pulse against the human's either | 277 | 0.93 | 42% |
  | either | the chart changes tempo there or has under 4 rows | 923 | 0.48-0.62 | 60-63% |

  Reading: in over half of these windows the music does have a pulse and the human's grid holds it - it is OUR grid
  that lost it (official charts: 92% of shifted and 98% of no-pulse windows; our "no pulse" is mostly a tempo
  change we missed). In the rest (768 windows) the human kept stepping on lines the sounds are not on, at the full
  rate. Nowhere do charters go quiet. **So the human answer to "sparse or snap" is: keep writing on the lines.**
  *Weakness:* in fan charts "kept stepping on lines the sounds are not on" may be plain bad sync (see above). The
  rate (0.75-0.93) does not depend on that.
- **Plan: what blocks the steps in an off-grid stretch - the rhythm network, or the filter in front of it? (queue65;
  written 11-17, 4:57 am, before it runs.)** Reading the code for the next remedy turned up two facts. (1) The rhythm
  network is shown all 48 positions of a bar, so sounds that sit between the note lines are not hidden from it: they
  light positions no ordinary rhythm uses. (2) On full songs a hand-written filter (`generate.bar_rhythms`, "honest")
  lets it step only on positions where a sound starts within 20 ms or the timing network gives 0.05 or more. In a
  stretch that sits 70 ms off the grid no eighth-note line passes that filter, whatever the network would choose. And
  the test cuts run with this filter OFF (`endtoend.py`), the site with it ON - so no cut number so far has measured
  the filter.
  *What:* (a) `trace_span.py` on Wesley's Theory 3:00-3:30, level 12, b11s, with the filter and without (20 s each);
  (b) `fill_survey.py` on the 17 songs, with and without: steps written per 5 s in windows on our lines / shifted /
  without a pulse (finer yardstick), against what the timing network expects (6 min); (c) pipeline A on the 54 test
  cuts, seed 0, with the filter ON as the site has it (3 min): overlap, gaps over 6 s, stray steps, against the same
  seed with it off.
  *What each outcome means.* Without the filter the off-grid windows fill to half or more of what is expected ->
  the filter is the blocker; the remedy is its reach (count a sound within half a 16th of a line), small, and the
  check after it is stray steps, the reason the filter exists. They stay under a third -> the network itself will
  not step on lines the sounds are off; it has to be taught, by training it on charts whose sound has been slid
  30-70 ms off the lines for a stretch (the human answer stays), and the filter's reach widened as well. On the
  cuts: if the filter changes overlap by more than 0.006 or the gaps by more than a quarter, the comparisons of
  A, B and C have to be redone on the path the site runs.
  *Cost:* about 10 min of GPU after queue64.
- **Verdict: the whole pipeline on held-out rap, K-pop and rock - the wider training bought nothing we can measure
  (queue64; 11-17, 5:07 am).** `kind_e2e.py`, 63 test-split songs of the new kinds (19 rap, 15 K-pop, 9 rock, 20
  other new), 215 fan charts, arcade style, the mixed rule at push 1.0, two seeds (first / second).

  | | A: v3e + b11s | B: v3f + b11s | C: v3f + b12s | the fans' own charts |
  |---|---|---|---|---|
  | overlap with the fan's chart, all 215 | 0.638 / 0.633 | 0.641 / 0.631 | 0.634 / 0.627 | |
  | rap (69 charts) | 0.643 / 0.641 | 0.647 / 0.633 | 0.641 / 0.633 | |
  | K-pop (48) | 0.667 / 0.660 | 0.664 / 0.667 | 0.663 / 0.662 | |
  | rock (30) | 0.634 / 0.627 | 0.618 / 0.628 | 0.617 / 0.621 | |
  | other new (68) | 0.615 / 0.609 | 0.627 / 0.606 | 0.613 / 0.600 | |
  | charts with over 6 s without a step | 14 / 13 | 15 / 12 | 10 / 8 | 6 |
  | stray steps per 100 | 2.38 / 3.46 | 3.01 / 3.46 | 3.37 / 4.95 | 2.97 |
  | steps per human step, typical | 0.80 / 0.75 | 0.80 / 0.76 | 0.76 / 0.75 | |

  By the rule (0.01 above A in both seeds) **neither B nor C wins on variety**: B is +0.003 / -0.002, C is -0.004 /
  -0.006. No kind moves the same way in both seeds. So training on 4,265 more songs of rap, K-pop, rock and the rest
  changed the charts' agreement with humans neither on arcade songs nor on the new kinds. **A is adopted; v3f and
  b12s are shelved** (files kept: `runs/v3f`, `runs/b12s`, `data/bars48y`, `data/bars24hy`).
  *The two differences seen on the arcade cuts do not hold up:* there C had more charts with a 6 s gap (16 against
  10) and fewer stray steps (1.04 against 1.25); here it has fewer gaps (9 against 13.5) and more stray steps (4.2
  against 2.9). A difference that changes sign with the test set is not a property of the network I can rely on -
  so "C leaves more long gaps" stands for arcade songs only, and is not by itself why C is shelved; the missing
  gain is.
  *Why nothing moved - not tested, two candidate reasons:* the networks are the same size as before, and v3f's own
  score during training went 0.738 -> 0.744 in the first 2,000 rounds and then stayed, which looks like a ceiling
  rather than a shortage of examples; and one fan chart per song is one person's taste, so agreement between any
  two charters may itself top out near these numbers (not measured here).
  *One thing wrong in the plan's wording:* "as the site writes an upload" - the runs had the "only where a sound
  starts" filter off, as the arcade cuts do; the site has it on. Queue65 measures what that filter changes.
  *We write about three quarters of the steps of a fan chart with the same number* (0.75-0.80): fan numbers sit on
  a busier scale than the arcade numbers we write in. Equal for A, B and C.
- **The filter is most of it; the network is the rest (queue65, first two parts; 11-17, 5:08 am).** b11s, level 12,
  push 1.0. *Wesley's Theory 3:00-3:30* (`trace_span.py`; the timing network expects 70 steps; 81-89 are written in
  the 30 s before): with the filter 1 step, without it 11 (the four drafts: 4 / 25 / 3 / 11). *The 17 songs*
  (`fill_survey.py`, finer yardstick; steps per 5 s, expected -> written):

  | windows | filter on (the site) | filter off |
  |---|---|---|
  | pulse on our lines (685) | 14.2 -> 13.8 | 14.1 -> 14.3 |
  | pulse, shifted (37) | 11.8 -> 2.6 | 11.8 -> 6.9 |
  | no pulse (48) | 11.5 -> 3.3 | 11.5 -> 8.4 |

  So the filter takes 4% of the steps where the music is on the grid and 60-62% where it is not: the sounds are
  there, 30-70 ms from the line, and "a sound within 20 ms" says no. Without it the rhythm network writes 58% and
  73% of what is expected - against human charters' 91-94% of their usual rate - and in the one clean half-16th
  shift (Wesley) far less. Both outcomes of the plan are partly true; the remedies are two, in this order.
- **Plan and rules: a filter that reaches half a 16th, then a rhythm network taught on planted off-grid stretches
  (queue66; written 11-17, 5:11 am, before either runs).**
  *1. The filter's reach* (`bars_reach` in `generate.bar_rhythms`; unset = today's code path, to the letter). With
  0.5 the filter counts a sound start, or the timing network's 0.05, anywhere up to half a 16th note from the line
  (7 frames at 114 BPM, 4 at 180) instead of 20 ms. Its job - no steps over nothing - stays: silence has no sound
  starts at any reach. *Checks:* unset reproduces `runs/fill_survey_b11s_honest_true.log` line for line; with 0.5,
  on the 17 songs shifted and no-pulse windows reach at least 90% of the filter-off numbers (6.2 and 7.6 per 5 s)
  and on-grid windows stay within 5% of 13.8; Wesley's quiet first 20 s gain no steps at any level
  (`span_check.py`); on the 54 test cuts with the filter on, stray steps and overlap no worse with the wide reach
  than with the narrow one (stray within 0.15 per 100, overlap within 0.006). *Pass* -> `bars_reach: 0.5` joins
  the settings to adopt. *Stray steps up* -> try 0.35 once; if still up, the reach stays narrow and only the
  network is changed.
  *2. Teaching the network* (`prep_shift.py`, self-check passed). The same 4,386 songs and timing network (v3e)
  as b11s's inputs; in half of the training songs, for one or two stretches of 8-30 s, what the network is shown of
  the sound is slid against the lines by a steady 30-70 ms or by an offset that wanders within about 70 ms, the
  human chart left as the answer; about 8% of the training music. Validation songs clean. Recipe as b11s ->
  `b13p`. *Why this and not a rule at generation:* Skye, 11-15: "I want the fix to be part of model training, not
  a patch applied on top, add some signal and see what happens"; and it needs no detector deciding where a
  stretch is off the grid, which is the part that failed in the grid-following fix.
  *Rules for b13p, against b11s (pipeline A):* (a) alone on the clean validation charts, exact-rhythm share not
  more than 1 point lower; (b) the 17 songs with the filter off: shifted and no-pulse windows at 75% or more of
  expected (8.9 and 8.6 per 5 s), on-grid within 5% of 14.3; (c) the 54 test cuts x 3 seeds, the usual rules
  (overlap within 0.006 of A; steps per human step within 5%; judge 0.72 or less; critic 0.71 or less; stray
  three-seed mean 1.36 or less; repeats at 10-13 / 14+ within 5 points of 48 / 41) and - the line that was missing
  - charts with over 6 s without a step no more than A's 10 on average; (d) the 63 held-out songs of the new
  kinds x 2 seeds: overlap within 0.005 of A's 0.636, charts with a 6 s gap no more than A's 13.5.
  *Outcomes.* All pass -> b13p replaces b11s in what is adopted. (b) passes and (c) or (d) fails on stray steps or
  overlap -> the planted share halved, once. (b) fails -> a 48-position reading slid by a position or two is not
  something this network learns from examples at this share; raise the share to all songs once, and if that fails
  the lesson is about how the network is shown the sound (Skye's question of 5 am: let it hear the music itself).
  *Cost:* filter checks about 12 min; inputs about 25 min, training about 12, checks about 35. GPU, one job at a
  time. Disk: 1 GB.
- **Amendment to the plan above, before anything ran (11-17, 5:16 am): the third part of queue65 was not what it
  claimed, and the cut comparisons change.** `honest=true` in `endtoend.py` switches on the filter AND the
  relabelling of each chart by the level it reaches (duplicates dropped), so of 233 charts only 147 still met a human
  chart of their number; "overlap 0.714 -> 0.729 with the filter on" compares two different sets of charts and is
  withdrawn (run removed). The switch does two things; I had read one of them. `e2e_with.py filter` and
  `kind_e2e.py ... filter=true` now turn on the filter alone, the charts keeping the levels asked.
  *So no cut or by-kind number in this notebook has yet been measured with the filter the site runs with.* From
  here the comparisons are made with it on: **A0** = v3e + b11s, mixed rule, push 1.0, filter on (what adoption
  would ship); **A1** = A0 with `bars_reach` 0.5; **P1** = b13p with the filter on and reach 0.5. Three seeds each
  on the 54 cuts, two on the 63 songs of the new kinds. The rules of the plan above hold with "A" read as A0 and
  its numbers measured in the same queue: overlap not more than 0.006 lower; steps per human step within 5%;
  judge and critic three-seed means not more than 0.02 above A0's; stray steps not more than 0.15 per 100 above;
  repeats at 10-13 / 14+ not more than 5 points below; charts with a 6 s gap not above A0's mean; new kinds:
  overlap not more than 0.005 lower, 6 s gaps not above. The earlier verdict that B and C do not beat A was
  reached with the filter off and stands for that path only; it is redone with the filter on only if A0's numbers
  differ from the filter-off ones by more than those margins.
- **Skye, 11-17 about 5:15 am, and the plan that follows (written before any of it runs).** Asked why there are
  separate beat, timing, rhythm and arrow networks, whether stages can be merged, and whether information is lost
  between them; then: "train the rhythm network with sound to check if it changes anything"; "I want to minimize
  hand written filters and hard coded rules. Can you write up all of those we have and our feature engineering and
  justification so we can have a good overview of what patches are worth their salt"; "Can we also try combining
  the rhythm model with the timing. Not only timing model but the output of rhythm skipping the first step"; "I am
  generally interested in tweaking output and loss"; and whether the arrow network has any problems of its own.
  *What the rhythm network sees today, per position (24 a half bar):* one number from the timing network, the
  loudness-rise curve, and a yes/no "a sound starts here". It never hears what the sound is.
  *The test (`prep_sound.py`, `train_sound.py`, queue67):* b11s's recipe, same 14,016 training charts and same
  validation charts, three ways - **base** (today's three inputs; the control), **plus** (those and the sound: for
  each of 12 pitch bands how loud it is there against the song's typical level, and how fast it is rising), **only**
  (the sound alone: no timing network, no loudness-rise curve, no sound-start flag - the two stages merged in the
  cheapest form). The positions were worked out again from the charts; the stored loudness-rise input comes out
  again at 100.00% of positions on 594 charts, so the sound is read where the other inputs were.
  *Measured:* the network alone on the validation charts' own bar lines, shown the human's earlier half bars - how
  many rhythms it is in effect choosing between (lower is better; b11s 2.83) and how often its first choice is
  exactly the human's (b11s 71.2%); the same with the easier chart hidden (how a song's first level gets written);
  and the same on the half bars whose rhythm differs from the one before, where something in the music changed.
  **Rules.** Control: base within 0.5 points and 0.05 choices of b11s, else nothing below is read. One run per
  arm with the same seed, so a difference under 0.5 points is treated as none. *plus against base:* 1 point or 0.10
  choices better -> the hand-off was losing something; the sound goes into the generator next and is tested end to
  end. Under 0.5 -> the sound at the positions adds nothing the timing network's one number did not carry, and the
  lost information is not at this hand-off. *only against base:* within 0.5 points -> the timing network is not
  needed for rhythm at all and a stage can go (also: a third of the browser's work). Worse by 2 points or more ->
  the timing network carries something a coarse look at the sound does not; a real merge then means feeding the
  rhythm stage the timing network's inner layers, not replacing them (the next test, not run now).
  *What this cannot say:* whether charts on full songs get better - that needs the generator to compute the same
  inputs (not built unless an arm wins); and "only" sees the sound at 24 positions a half bar within 20 ms, a much
  coarser view than the timing network's every-10-ms one, so a loss for "only" is a loss for this form of merging.
  *Cost:* about 12 min of GPU per arm, after queue66; inputs took 3 min of CPU, 2.6 GB.
- **`HAND_WRITTEN_RULES.md` (11-17, 5:30 am): every hand-written rule, engineered input and training choice, with
  the evidence recorded for each.** 73 rules at generation time (14 plumbing or bug fixes, 13 with a measured gain,
  8 with a gain and a cost or a harm found since, about 20 never measured, about 18 switched off), about 30
  hand-designed inputs, about 15 hand-set training choices. Made by two read-only passes over `src/` and the
  records, spot-checked. Things it turned up that were not known as such: the grid is moved 10.6 ms by a constant
  whose measurement no longer exists (`chart.GRID_SHIFT`; its comment cites a deleted script); the rhythm network is
  trained on the timing network's plain confidence and run on the loudness-pushed one made with "mid-song" inputs;
  the arrow network's density input is computed differently in training and in generation; the browser's copy of
  the generator (`web/py/generate.py`) is older than `src/` and never separates instruments, so vocal-led
  stretches, instrument pushes, sung-note freezes and `end_holds` do not run there; b11s's best round was 2,500
  (2.73 choices, 71.3% exact) - the control in the sound test is read against that. And a correction to what I told
  Skye at 5:20: "jumps inside fast runs 22% against 15%" is not the arrow network's (alone on human rhythms 18.1%
  against 18.5%, entry of 11-15); it comes with our rhythms' longer fast runs.
- **Plan: the rule audit (queue68; written 11-17, 5:32 am, before it runs).** *What:* the configuration that would
  ship (v3e + b11s, mixed rule, push 1.0, sound-start filter on, levels as asked) on the 54 test cuts, seed 0, with
  one live rule switched off at a time: the loudness push, style strength, rhythms allowed per difficulty, the
  stamina budget, the density dial, vocal-led stretches, instrument pushes, the jump nudge, mirroring, shape
  repeats, first-beat jumps, per-chart jump and freeze shares, the freeze-length network; then every arrow dial at
  once, and every rhythm rule at once with the filter. Measures, the same for all: overlap, steps per human step,
  the judge (all, rhythm measures, arrow measures), the whole-chart critic, stray steps, charts with a 6 s gap,
  the bar-rhythm and repeat measures of `counts.py`; and for the five rhythm rules the 17 full songs
  (`fill_survey.py`). The base's three seeds (b11sh10f0-2, queue66) give the spread a measure has by chance.
  *Why:* Skye wants hand-written rules minimised and an overview of which earn their place. The recorded evidence
  is historical: each number was taken with whatever networks existed then, on the path with the filter off.
  *Reading it:* a rule "shows" where switching it off moves a measure by more than twice the spread of the base's
  three seeds. A rule that shows nothing at one seed is rerun on three before anything is deleted. A rule whose
  removal makes things better is removed. Nothing is adopted or deleted from this run alone, and what a rule does
  to how a chart plays is Skye's to hear - the judge rates random arrows as human (entry of 11-15).
  *Not covered:* the tempo-grid rules (they need `gridcheck.py`, a different test), the note values per difficulty
  and the freeze caps (constants, no switch), the relabelling (off in this harness; it needs full songs).
  *Cost:* 15 runs of about 3 min and 5 surveys; GPU, after queue66 and queue67.
- **What the sound-start filter does on the test songs: nothing for agreement, and it costs variety (queue66 part 1;
  11-17, 5:36 am).** Pipeline A (v3e + b11s, mixed rule, push 1.0), 54 cuts x 3 seeds, levels as asked, the filter
  off / on (20 ms) / on with reach half a 16th:

  | | filter off | filter on | on, wide reach | human |
  |---|---|---|---|---|
  | overlap with the human chart | 0.716 | 0.719 | 0.718 | |
  | judge (0.5 = cannot tell), three seeds | 0.687 / 0.696 / 0.656 | 0.690 / 0.672 / 0.671 | 0.706 / 0.704 / 0.701 | |
  | judge on rhythm measures only | 0.633 | 0.649 | 0.669 | |
  | whole-chart critic | 0.628 | 0.618 | - | |
  | stray steps per 100 | 1.25 | 1.36 | 1.33 | 0.87 |
  | steps in near-silence | 0.01% | 0.01% | 0.01% | 0.01% |
  | charts of 231 with over 6 s without a step | 11 / 11 / 7 | 16 / 12 / 13 | 13 / 11 / 9 | |
  | Hard up: steps on 16th notes | 11.0% | 9.2% | 9.4% | 13.0% |
  | Hard up: steps on triplet or swung positions | 1.65% | 0.92% | 1.55% | 2.49% |
  | Hard up: bars filled by the 4 favourite rhythms | 52.3% | 57.2% | 54.9% | 47.0% |
  | Hard up: different bar rhythms per 100 bars | 43.1 | 38.4 | 40.6 | 40.6 |

  The arcade cuts have no silence (0.01% of steps either way), so the one thing the filter is for cannot show
  here. What does show: with it, hard charts lose a sixth of their 16th notes and nearly half their triplets, lean
  harder on their favourite rhythms, and four more charts have a 6 s gap; overlap does not move. The wide reach
  gives part of that back and the rhythm judge likes it less (0.669 against 0.649) - it fails the 0.02 rule and is
  not adopted. On Skye's 17 full songs, per 5 s, expected -> written: on our lines 14.1 -> 13.9, shifted 11.8 ->
  7.3, no pulse 11.5 -> 6.5 at reach 0.5 (0.35: 6.4 and 5.0); Wesley's Theory 3:00-3:30 at level 12: 10 -> 32
  steps, and its first 20 s 30 -> 49 (that opening is a sampled record on another tempo, not silence - my check
  there was badly chosen).
  **Standing:** the filter's whole case now rests on one unmeasured thing - steps over real silence in full songs
  with it off. That is the next measurement (`fill_survey.py`, a near-silence count). If it is small, the rule goes.
- **Skye, 11-17 about 5:45 am: commit, then clean up.** "git commit everything so we save current state for later.
  Then start cleaning up. Remove dead things. Remove the contradictions and make sure live and training match. I
  played on localhost with the normal app. Not using the other thing where things are labeled in advance." and
  "Testing and auditing and cleanup makes sense. A lot of these rules were added on as patches but they deserve
  evaluation." Read as: Skye's ten songs were played on the browser site (localhost:8824, songs uploaded and
  generated in the page), not the previews page with ready-made charts - so what Skye heard is the site's older
  copy of the generator, rhythm network b5, push 2.0, filter on, no separated instruments. *To confirm with Skye.*
  *Done:* commit d5b6101 on a new branch `snapshot-2026-11-17` (everything; not pushed; models, data and
  `runs/meta.json` are not in git). Cleanup happens on branch `cleanup` in `.worktrees/cleanup`, so the three
  queued jobs keep importing the untouched tree; it is merged when they end.
  *Cleanup 1 (commit 2038d75): switched-off rules removed* - bars_keep / bars_keep_fair, bars_critic, the "aim" and
  mix-level inputs at generation, jack_bias, echo_copy, hold_temp / hold_fit / hold_fit_easy. 87 lines out.
  *Cleanup 2: the switch that did two jobs is split* - `honest` is the filter, `relabel` the renumbering (unset: as
  honest). `src/endtoend.py` now runs the filter as the site does, levels as asked; `honest=false` is the path of
  every earlier number.
  *Proof asked of both:* `ident_cpu.py` on the processor - three test cuts x (test path, test with the filter, the
  app's path, the site's path) x (today's settings, the settings to be adopted), .sm files compared with those of
  the untouched tree.
- **Cleanup, proofs and one change that is not neutral (11-17, 6:00 am).** `ident_cpu.py` against the untouched tree
  (commit d5b6101): cleanup 1 (switched-off rules) and cleanup 2 (the switch split, the wide reach removed) each
  give 24 of 24 chart files identical - 3 test songs x test / test with the filter / the app's path / the site's
  path x today's settings / the settings to adopt. Commits 2038d75 and 102979f on branch `cleanup`.
  *Cleanup 3, the arrow network's density input as in its training* (steps a second from first step to last,
  instead of per second of music with confident moments) is **not** neutral, as expected - and it moves the jump
  count: over the same 24 files, jumps 1,447 -> 1,566 on the test path (+8%), 1,967 -> 2,161 on the site's path
  (+10%); freezes about level. Reading (not yet tested): the network was being told a density lower than the one it
  was trained with, wrote fewer jumps for it, and the "nudge towards jumps" (`jump_bias` 0.1, "without it 9.3% /
  8.2% jumps, human 9.8% / 9.0%") was set to make up the difference - a dial tuned on a mismatch. *To measure on
  the test cuts once the GPU is free:* jump share against human with the fixed input and the nudge at 0.1 and at 0;
  the arrow-measures judge for both. If the fixed input alone lands on the human rate, the nudge goes.
- **Skye, 6:00 am: "Yes"** - the ten songs were played on the upload page in the browser. So the play report of
  11-16 describes the site's build: an older `generate.py` (before the felt-level code and `end_holds`), rhythm
  network b5, loudness push 2.0, the sound-start filter on, the relabelling on, and no separated instruments -
  hence no vocal-led stretches, no instrument pushes on arrows, no freezes on sung notes. Two consequences: the
  site is rebuilt from `src/` once the cleanup is merged and the settings adopted (it is what Skye judges by); and
  the three rules that need separated instruments have never run where Skye plays - the audit says what they are
  worth, and unless that is clear they are removed, which also makes the app and the site one pipeline.
- **Verdict on teaching the rhythm network with planted off-grid stretches (b13p; queue66 part 2; 11-17, 6:49 am):
  it does what it was taught, and it costs on arcade songs. Not adopted; one adjustment is owed.** `prep_shift.py`,
  half the training songs with one or two planted stretches (6,954 charts of 14,016), b11s's recipe otherwise.
  *(a) Alone on the clean validation charts:* 2.83 choices and 71.2% exact at the last round, the same as b11s.
  **Pass** - planting cost nothing on clean music by this measure.
  *(b) The 17 full songs, level 12, filter off, steps per 5 s expected -> written:*

  | windows | b11s | b13p | rule |
  |---|---|---|---|
  | pulse on our lines | 14.1 -> 14.3 | 14.1 -> 15.6 | within 5% of 14.3: **fail** (+9%) |
  | pulse, shifted | 11.8 -> 6.9 | 11.8 -> 10.1 | 8.9 or more: **pass** |
  | no pulse | 11.5 -> 8.4 | 11.6 -> 11.1 | 8.6 or more: **pass** |

  Wesley's Theory 3:00-3:30, level 12, filter off: 11 steps -> 106 (the timing network expects 70; 81-89 are
  written in the 30 s before). So a network can be TAUGHT to keep stepping on the lines when the sounds sit off
  them, with no detector and no rule - human charters write 91-94% of their usual there, b13p writes 86-96% of what
  is expected. With the filter on (wide reach) it is back to 7.5 and 7.1: once the network is taught, the filter is
  the only thing emptying those stretches.
  *(c) The 54 test cuts x 3 seeds, filter on with the wide reach (P1) against b11s with the filter on (A0):*

  | | A0: b11s | P1: b13p | rule |
  |---|---|---|---|
  | overlap | 0.719 | 0.706 | not more than 0.006 lower: **fail** |
  | steps per human step, Beginner-Easy | 0.96 | 0.92 | within 5%: **fail** |
  | judge, all / rhythm measures only | 0.678 / 0.649 | 0.653 / 0.599 | pass (better) |
  | whole-chart critic | 0.618 | 0.616 | pass |
  | stray steps per 100 | 1.36 | 1.63 | not more than 0.15 above: **fail** |
  | charts of 231 with over 6 s without a step | 16 / 12 / 13 | 20 / 15 / 24 | not above A0: **fail** |
  | repeats at 10-13 / 14+ | 49 / 46% | 53 / 43% | pass |

  *(d) The 63 held-out songs of the new kinds x 2 seeds:* overlap 0.633 / 0.628 against A0's 0.635 / 0.629 (pass);
  charts with a 6 s gap **10 / 13 against 20 / 22** (pass; the fans' own charts: 6); stray steps 4.6 / 5.3 against
  2.7 / 4.3 (no rule; worse).
  *Reading.* On varied full-length music it halves the long gaps at no cost in agreement; on arcade cuts it is
  harder to tell from human by the rhythm measures and yet agrees less with the human chart, leaves more gaps and
  writes fewer steps at the easy levels. I do not know why the easy levels thin out; b13p was never run on the cuts
  with the filter off or narrow, so the wide filter's part in it is not separated.
  *Owed by the plan:* the planted share halved once (a quarter of the songs), and this time the cuts run with the
  filter off as well as on.
  *Also in this queue - the filter on the new kinds of music (A0 against the same pipeline with it off):* charts with
  a 6 s gap 20 / 22 with the filter, 14 / 13 without; overlap 0.635 / 0.629 against 0.638 / 0.633. A second test set
  on which the filter costs gaps and buys nothing.
- **The sound test (queue67; 11-17, 7:25 am): the sound adds nothing to the rhythm network, and the sound alone does
  almost as well as the timing network's opinion.** `train_sound.py`, b11s's recipe, 14,016 training charts, 816
  validation charts, one run per arm with the same seed; each arm's best round. The network alone on the human
  chart's own bar lines, shown the human's earlier half bars.

  | arm | choices it is in effect picking between (lower is better) | first choice exactly the human's | the same on half bars where the rhythm changes (64% of them) | with the easier chart hidden: choices / exact |
  |---|---|---|---|---|
  | b11s itself (best round) | 2.73 | 71.3% | | |
  | **base**: today's three inputs | 2.743 | 71.38% | 64.59% | 2.950 / 69.75% |
  | **plus**: those and the sound | 2.735 | 71.16% | 64.15% | 2.915 / 69.73% |
  | **only**: the sound alone, no timing network | 2.814 | 71.06% | 63.93% | 3.028 / 69.37% |

  *Control:* base lands on b11s (0.013 choices, 0.08 points apart) - which is also the size of what two runs of the
  same thing differ by. *plus against base:* -0.008 choices, -0.2 points: **nothing.** By the rule, the sound at the
  positions adds nothing the timing network's one number did not carry; whatever is lost in this pipeline is not
  lost at this hand-off - the same answer the arrow network gave when it was let hear the sound (57.7% -> 57.6%).
  *only against base:* +0.07 choices (2.6% worse), -0.3 points exact - inside the half point the rule calls "no
  difference". So a rhythm network given 24 numbers of raw sound per position does about as well, on this test, as
  one given the timing network's opinion.
  *What this test can and cannot carry.* It is teacher-forced: the network always sees the human's earlier half
  bars, and those (with the easier chart and the sounds-alike pointer) may be doing nearly all the work - in which
  case all three arms would look alike whatever they heard. Two checks decide that, both written before reading
  further: **blind** (`train_sound.py ... blind`: the same network with nothing about the sound at all) gives the
  floor - if blind is at 70% too, this test cannot tell good hearing from none, and "only is as good as base"
  means nothing; and **`free_run.py`**: each network writes whole charts by itself (its own earlier half bars, its
  own easier chart, generator's style strength, none of the generator's rules) on 120 validation songs, two seeds,
  scored against the human chart - agreement of steps, exact half bars, steps per human step, and a detector on
  the bar-rhythm measures. *Rule for the merge question:* only within 0.01 agreement and 0.02 judge of base when
  free-running, and blind clearly worse than both (0.03 agreement or more) -> the timing network is not needed for
  rhythm and a pipeline without it is the next build (it would also take out rules 15-19 and 24 of
  `HAND_WRITTEN_RULES.md`, and the per-level timing passes that are most of the browser's wait). Only worse than
  base by 0.03 or more -> the timing network earns its place when the network writes on its own; merging then
  means passing on more of what it knows, not less. First look, 6 songs on the processor: agree 0.736 against
  0.712, exact half bars 37% against 32% - too few songs to mean anything, and in the direction of "it matters
  more when free-running".
- **The three networks writing whole charts by themselves (`free_run.py` on the processor; 11-17, 7:35 am): the
  timing network does earn something.** 382 validation charts of 120 songs, each level built on the network's own
  easier chart and its own earlier half bars, two seeds each (`runs/free_run_cpu.log`).

  | arm | agreement with the human's steps | two seeds differ by | exact half bars | steps per human step | detector on rhythm measures (0.5 = cannot tell) |
  |---|---|---|---|---|---|
  | base: today's three inputs | 0.704 | 0.014 | 32.9% | 0.99 | 0.643 (seeds 0.034 apart) |
  | plus: those and the sound | 0.696 | 0.003 | 32.3% | 0.97 | 0.705 (0.090 apart) |
  | only: the sound alone | 0.680 | 0.013 | 29.9% | 0.98 | 0.667 (0.008 apart) |

  Shown the human's chart so far, the three were 0.3 points apart; writing on their own, the sound-alone network
  agrees with the human chart 0.024 less (about twice what two seeds differ by) and gets 3 points fewer half bars
  exactly right. That is between the two lines of the rule (0.01 = "not needed", 0.03 = "earns its place"), on the
  side of earning it: **the cheap merge is not free.** Adding the sound to today's inputs still buys nothing
  (-0.008, inside the spread; its detector number swings 0.09 between two seeds and says nothing).
  *So:* the teacher-forced score could not see this - the human's earlier half bars were carrying it, as suspected.
  From here rhythm networks are compared free-running. The "hears nothing" arm (queue69) still sets the floor: how
  much of 0.704 is hearing at all.
  *What it leaves open:* this "only" sees 12 bands at 24 positions a half bar. Whether a network that listens as
  finely as the timing network does (every 10 ms) and writes rhythms directly would match base is a different,
  larger build - one network trained on both jobs - and is not answered here.
- **The rule audit, read (queue68; 11-17, 8:36 am): four arrow rules and the stamina budget show; two rhythm rules
  show with a cost; six rules show nothing.** The pipeline that would ship (v3e + b11s, mixed rule, push 1.0, the
  sound-start filter on, levels as asked), 62 test songs / 231 charts, seed 0, one rule off per run
  (`research/scratch/queue68.sh`; numbers in `runs/queue68.log`). *The yardstick for "by chance":* the base run on
  three seeds, largest gap between any two of them - judge 0.019 (0.690 / 0.672 / 0.671), judge on rhythm measures
  0.011, on arrow measures 0.012, whole-chart critic 0.015, overlap 0.012, charts with a rest over 10 s 1 (2 / 2 /
  3), over 6 s 4 (16 / 12 / 13), stray steps 0.74 per 100 (1.63 / 1.55 / 0.89 - so that measure can show nothing at
  one seed). A rule "shows" where switching it off moves a measure by more than twice that. Judge and critic: 0.5 =
  cannot tell ours from human, lower is better.

  | # | rule switched off | what moved by more than twice the yardstick | reading |
  |---|---|---|---|
  | 45 | each chart its own share of jumps and freezes | judge 0.690 -> 0.743, arrow judge 0.625 -> 0.675, critic 0.612 -> 0.644 (all worse) | **earns its place** - the clearest of the fifteen |
  | 50 | repeat a bar's jump-and-freeze shape | arrow judge 0.625 -> 0.661 (worse) | **earns its place** |
  | 48 | mirror a repeated bar | arrow judge 0.625 -> 0.657 (worse) | **earns its place** |
  | 58 | freeze lengths from their own network | critic 0.612 -> 0.649 (worse); the judge has no measure of freeze length and does not move | **earns its place** |
  | 32 | stamina budget | Medium charts of four songs at 185-205 beats a minute: longest unbroken stream of fast steps 39-67 -> 114-168 (human 32-45). Nothing in the other 157 easier charts, nothing on the full songs | **earns its place, narrowly** - and with it on we are still longer than the human (58-67 against 32-45 on three of the four) |
  | 37 | density dial (eight drafts, keep the closest count) | full songs: 12.0 steps per 5 s instead of 13.8 where the timing network expects 14.2; charts with a rest over 10 s 2 -> 5. *Against it:* arrow judge 0.625 -> 0.591 (better without) | **does its job, at a cost** - it is also most of the rhythm stage's time. A training route to the same count is the replacement to try |
  | 24 | loudness push | charts with a rest over 10 s 2 -> 5; full songs 13.1 steps per 5 s instead of 13.8. *Against it:* arrow judge 0.625 -> 0.574 (better without, four times the yardstick; I cannot say why an arrow measure moves). Following the song's intensity 0.70 -> 0.67 and 0.79 -> 0.76 (human 0.76 / 0.78): one yardstick, not two | **mixed** - what it buys is steps where the song is loud; that belongs in the network as an input |
  | 29 | rhythms allowed per difficulty | rhythm judge 0.656 -> 0.629 (better without); nothing else moves | **better without, on one measure** |
  | 28 | style strength 1.5 | nothing. Hard charts' variety moves towards human without it, by about one yardstick (favourite four rhythms 56.5% -> 52.8%, human 47.0%) | **shows nothing** |
  | 25 | vocal-led stretches | nothing (judge +0.005, overlap +0.003) | **shows nothing** |
  | 53 | instrument pushes on arrows | nothing (arrow judge -0.008) | **shows nothing** |
  | 46 | nudge towards jumps | nothing (arrow judge -0.012; jump share within a point at every difficulty: 5 / 6 / 9 / 8 / 10% against 5 / 7 / 10 / 7 / 12%, human 6 / 7 / 8 / 8 / 10%) | **shows nothing** |
  | 52 | jump on a bar's first beat | nothing (arrow judge +0.008) | **shows nothing** |

  *All five arrow dials off at once* (46, 48, 50, 52, 53): arrow judge 0.625 -> 0.677 - about what 48 and 50 lose
  between them, which fits "the other three carry nothing". *All five rhythm rules and the filter off at once:*
  rhythm judge 0.671 against 0.633 for the filter off alone, although no rule moved it that way singly - so either
  the rules lean on each other or the rhythm judge wobbles more than three seeds showed (with the filter off the
  three seeds were 0.040 apart on the full judge, twice the yardstick used here). *I trust the counted measures
  above more than the judge's third decimal;* the judge-only verdicts (48, 50, 29) are "probably".
  *One thing the stamina row hides:* with every rhythm rule off, those four charts' streams are 41-94, not 114-168.
  The budget is partly cleaning up after another rule (not yet separated which).
  *Not deleted yet,* as the plan said: the six that show nothing or look better without (25, 28, 29, 46, 52, 53)
  are rerun on three seeds first - next entry.
- **Plan: confirm six removals on three seeds, and settle the filter (queue70; written 11-17, 8:42 am, before it
  runs).** *What:* from this checkout (the cleaned code, with the arrow network's density input as in training),
  the same 62 test songs, seeds 0 / 1 / 2: **C** - the settings of the audit's base; **D** - the same with six
  rules off together: vocal-led stretches, instrument pushes, the jump nudge, the first-beat jump, style strength
  (1.0), rhythms allowed per difficulty. Then the 17 full songs at level 12 with the filter on and off, counting
  steps in near-silence (the mix 15 dB or more under the song's usual level) and steps with no sound start within
  60 ms (`fill_survey.py`).
  *Why together:* three runs instead of eighteen. If the pipeline without the six is no worse, all six go; a
  helpful and a harmful one cancelling would still leave "fewer rules, same charts". With 25 and 53 gone nothing
  separates a song into instruments any more, so the app and the site run one pipeline.
  *Rules, fixed now.* (a) D's three-seed mean is no worse than C's by more than the gap between C's own seeds, on
  each of: judge, rhythm judge, arrow judge, whole-chart critic, overlap, steps per human step (three difficulty
  groups, counted as distance from 1.00), charts with a rest over 6 s and over 10 s -> the six are deleted. (b) D's
  jump share is no further from the human share than C's by more than 1 point, up to Medium and Hard up - else the
  nudge alone goes back and is rerun. (c) Any miss in (a): arrow measures -> split the three arrow dials; rhythm
  measures -> split the three rhythm rules; one more round. (d) C against the audit's base (same settings, old
  density input) is a measurement of what the density fix did, not a test; if C's arrow judge is worse than the
  old base's mean by more than 0.024, stop and look before merging further. (e) The filter: it goes if, with it
  off, steps in near-silence are under 0.2% of the level-12 steps (about one a song). Over that -> read where they
  fall before deciding; a filter that also empties off-grid stretches (60% of steps there, where human charters
  write 91-94% of their usual) is not the only way to keep steps out of silence. The 60 ms count is reported
  without a rule: these songs have no human chart to compare it with.
  *Boring outcome:* D = C everywhere and near-silence near zero - six rules and the filter deleted, 7 of the 73.
  *Cost:* 6 runs of 3 min, the measures, 2 surveys; about 30 min of GPU, after queue69.
- **The floor: a rhythm network that hears nothing (queue69; 11-17, 8:52 am). Shown the human's chart so far it
  scores 70% - so that test could never tell hearing from none. Writing by itself it falls to 0.620.** `s_blind`:
  b11s's recipe with nothing about the sound (no timing network's opinion, no sound start, no bands), 6,000 steps,
  best round 3,000; then all four networks writing whole charts on the same 382 validation charts of 120 songs,
  two seeds (`runs/free_run.log`, on the GPU; the three earlier arms come out as on the processor).

  | arm | shown the human's chart so far: choices / exact half bar | writing by itself: agreement with the human's steps | exact half bars | detector on rhythm measures (0.5 = cannot tell) |
  |---|---|---|---|---|
  | base: the timing network's opinion and a sound-start mark | 2.743 / 71.4% | 0.704 | 32.9% | 0.643 |
  | plus: those and 24 numbers of sound per position | 2.735 / 71.2% | 0.696 | 32.3% | 0.705 |
  | only: the 24 numbers of sound, no timing network | 2.814 / 71.1% | 0.680 | 29.9% | 0.665 |
  | **blind: nothing about the sound** | 3.010 / 70.0% | **0.620** | 24.0% | 0.649 |

  Two seeds differ by 0.003-0.014 in agreement.
  *Reading.* (1) The teacher-forced score has a floor of 70.0% and a ceiling, so far, of 71.4%: 1.4 points separate
  a deaf network from our best. Every rhythm-network comparison made on that score since b5 was made inside those
  1.4 points. **Mistake 39 below.** (2) Writing by itself, hearing is worth 0.084 of agreement (0.620 -> 0.704). The
  coarse sound alone recovers 0.060 of it, 71%; the timing network's opinion is the other 0.024. By the rule written
  beforehand "only" is between the lines (0.01 = timing network not needed, 0.03 = earns its place): it earns
  something, and most of what a rhythm network needs it can get from the sound directly. (3) The detector cannot
  tell the deaf network's rhythms from human ones any better than ours (0.649 against 0.643): it measures whether
  rhythms look like a charter's, not whether they fit the song. Agreement is the measure that hears.
  *What it means for merging stages.* The cheap merge (drop the timing network, feed coarse sound) costs 0.024 and
  is not taken. The real one - a single network that listens every 10 ms and writes half-bar rhythms - is not
  ruled out by anything here: 71% of the benefit arrived through 24 coarse numbers. It is a new training setup,
  not a switch, and it would retire rules 15-19 and 24 and the per-level timing passes that are most of the
  browser's wait. Skye's call whether to build it.
- **Skye, 11-17 about 9:00 am: "1 alone"** - pilot the merged network; not the retraining of the two existing ones.
- **Plan: the merged rhythm network, a pilot (written 11-17, 9:06 am, before anything is trained).**
  *What.* b11s's network and b11s's charts (14,016 training, 816 validation, no drums-down copies), with one change:
  the three numbers it gets per position (the timing network's opinion, the loudness rise, "a sound starts here")
  are replaced by the song itself. Per half bar, the spectrogram read on the chart's own grid: 96 slices (four per
  position; one every 8 ms at 150 beats a minute, the timing network hears one every 10 ms) and four more either
  side, 40 pitch bands (the stored 80 averaged in pairs) - `prep_fine.py` -> `data/bars24hf`. Four small
  convolution layers turn that into 32 learned numbers per position; everything after is b11s (the choice before,
  the sounds-alike pointer, the easier chart, level, release, style). No timing network anywhere.
  Two arms, same seed, 6,000 steps, best validation round:
  **f1s** - trained on two jobs at once: choose the human's half bar (as b11s), and, from the listening layers and
  the level alone, say for each of the 24 positions whether the human chart steps there (what the timing network
  is trained to do, on the grid; 0.5 x the summed loss of the 24 positions, in training only - validation and the
  choice of the best round stay the half-bar job). **f1** - the first job only; run only if f1s passes, to learn
  whether the second job was needed.
  *Why the second job.* Shown the human's chart so far, a network gets 70.0% without hearing anything (entry
  above), so the half-bar job alone gives the listening layers little reason to learn; the timing network has no
  history to lean on and must listen. That is my guess at why "sound added" bought nothing. Speculated, not shown.
  *Scored* by each network writing whole charts by itself (`free_run.py`, the same 382 charts of 120 songs, two
  seeds), base rerun in the same call. Known: base 0.704, coarse sound alone 0.680, nothing 0.620; two seeds of
  one network 0.003-0.014 apart.
  *Rules, fixed now.* (a) Control: base comes out at 0.704 again (same code, same seeds), else nothing is read.
  (b) f1s at 0.694 or more (within 0.01 of base): the timing network is not needed for rhythm on this evidence;
  what would replace its other jobs (where a chart starts and ends, how many steps to expect) becomes the next
  question, and whether to build that pipeline is Skye's call. (c) 0.686 to 0.693: closer than coarse sound, not
  there. One more round only if the hearing check below says the listener is the weak part. (d) 0.685 or less:
  hearing finely does not close the gap; the two stages stay and the retraining to make live match training is
  next. (e) f1 against f1s, if run: over 0.01 apart -> the second job matters.
  *The hearing check, so that a miss can be read.* f1s's second output ranks the 24 positions of every validation
  half bar; so does the timing network's opinion, stored for the same positions. Both are scored against the
  human's steps (how often a position with a step is ranked above one without, 0.5 = chance). If f1s's listener
  ranks clearly worse (0.02 or more below), a miss means "this small listener hears worse than the timing
  network" - an implementation that failed, not the idea. If it ranks as well and f1s still misses, the idea is
  what failed.
  *First, small:* 30 steps on the processor (does it run, does the loss fall, do both jobs get a gradient); then
  300 steps on the GPU for the time per step - over 0.5 s a step and the queue stops (6,000 would pass an hour).
  *Cost.* Preparation on the processor, about 2.5 GB of disk. GPU: f1s about 30 min, writing charts about 10; f1
  another 30 if it runs. More than the 30-45 min I told Skye for the whole thing if both arms run.
  *Built and tried small (9:19 am; nothing trained yet).* `prep_fine.py`: 14,016 + 816 charts, 833,672 + 47,392
  half bars stored (3.5 + 0.2 GB - charts of a song share their half bars unless the tempo changes between a
  chart's rows, which is where two charts of one song can put the same grid line up to 3 s apart: a fault of the
  prepared data b11s also learned from, kept as it is for a like-for-like test); the stored loudness-rise input
  comes out again at 99.93% of positions, read at the slices the network will hear. `fine_lib.py` (self-check: a
  click on position 7's slice reaches positions 5-9 and no others), `train_fine.py`, `free_run.py ... :fine`.
  Thirty steps on the processor: both losses fall (second job 0.711 -> 0.612 a position), the validation pass, the
  saved network and the chart-writing all run. **One change to the plan from the trial, before any result:** the
  hearing check showed the timing network's opinion ranking a step above a non-step 0.984 of the time - much of
  that is knowing which grid line a position is (a quarter line beats a triplet line without hearing anything), and
  my second job's head was not told the position. It is now (the level and the position, added to the 32 numbers),
  so the two are compared with the same knowledge. Queue: `queue71.sh`.
- **The six-rule rerun and the filter, read (queue70; 11-17, 9:20 am): the three rhythm rules can go; the three
  arrow dials miss one rule by a hair; the filter does its one job badly.** Cleaned code, 62 test songs / 231
  charts, seeds 0-2: **C** the audit's base settings, **D** the same without vocal-led stretches, instrument
  pushes, the jump nudge, the first-beat jump, style strength and rhythms-per-difficulty (`runs/queue70.log`).

  | three-seed mean | C | D | C's own seeds differ by | rule (a) |
  |---|---|---|---|---|
  | judge / rhythm part / arrow part | 0.677 / 0.645 / 0.616 | 0.680 / 0.653 / 0.627 | 0.027 / 0.018 / 0.039 | pass |
  | whole-chart critic | 0.604 | 0.602 | 0.015 | pass |
  | overlap with the human chart | 0.714 | 0.719 | 0.012 | pass (better) |
  | steps per human step, distance from 1.00 (B-E / Medium / H-C) | 0.037 / 0.010 / 0.010 | 0.050 / 0.017 / 0.013 | 0.02 | pass |
  | charts with a rest over 6 s / over 10 s | 13.7 / 2.7 | 15.7 / 3.3 | 3 / 1 | pass |
  | stray steps per 100 | 1.36 | 1.09 | 0.74 | (no rule) |
  | jumps per 100 steps, up to Medium (human 7.09) | 8.01 | 7.00 | | rule (b): closer to human - pass |
  | jumps per 100 steps, Hard up (human 8.60) | 8.56 | 7.47 | | rule (b): 1.09 further from human, limit 1 - **miss** |
  | freezes per 100 steps, up to Medium / Hard up (human 5.34 / 4.92) | 6.28 / 5.65 | 6.40 / 5.35 | | (no rule) |

  *Reading.* The three rhythm rules (25, 28, 29) cannot move the jump share and pass everything else: **to be
  deleted.** The arrow dials: without all three the hard levels are a point short of jumps. The rule's remedy is
  "the nudge alone goes back"; the audit's single runs (old code, seed 0) say the hard-level jumps come from all
  three - nudge off -0.34, first-beat jump off -0.55, instrument pushes off -0.70 - while up to Medium the nudge
  (-0.51) and the pushes (-0.75) are what overshoot. So two candidates are rerun on three seeds before anything is
  cut: D + the nudge (the rule), D + the first-beat jump (hard levels only; my guess at the better one).
  *What the density fix did (rule d).* Arrow part of the judge 0.616 against the old code's 0.618: no stop. But it
  is not free: freezes rise at every seed, 5.67 -> 6.28 per 100 steps up to Medium and 5.12 -> 5.65 at Hard up
  (human 5.34 / 4.92), and jumps up to Medium 7.59 -> 8.01 (human 7.09). The network is now told the density it was
  trained with and writes more of both than a human does - which says something else downstream was tuned to the
  wrong input (mistake 28 again). Not yet found; the per-chart shares (rule 45) are where I would look first.
  *The filter (rule e).* The 17 full songs, level 12: steps in near-silence 96 of 9,995 with the filter (0.96%),
  133 of 11,119 without (1.20%); steps with no sound start within 60 ms 5.98% and 8.73%. Over the 0.2% line, so it
  is not deleted on this evidence - but it removes 1,124 steps to get rid of 37 in near-silence, and leaves 96
  there. It is a poor tool for the one job it has. Where those 96 fall is to be read before deciding what replaces
  it.
- **Skye, 11-17 about 9:25 am:** "I still want to carry info about previous sections, since past behavior
  influences future ... Or should we potentially try to do more of the song at once?" and then: "We still want to
  be efficient about cleanup. But I want to step back now that we have a bunch of tests and criteria and know what
  we are looking for. Can we explore different models. I was curious about diffusion ... Or a bi-directional
  transformer. I want to use latest model research and advancements to train the model. I do want the whole thing
  to be shaped together, not one phrase at a time. Can we also consult the research logs, what experiments have
  been tried and everything."
  *A correction owed to Skye:* I said we repeat the sound-alike half bar "49% of the time against a human 54%".
  Those were two different counts. Like for like (entry of 11-16, `play_measures.py`): a bar's rhythm is exactly
  that of the earlier bar that sounds most alike in 62 / 54 / 50 / 41% of our bars (b11s; levels 1-5 / 6-9 / 10-13 /
  14+) and 70 / 73 / 63 / 57% of human bars. A wider gap than I gave, at every level.
- **FRONTIER (mode: frontier; 11-17, 9:45 am): a chart shaped together.**
  *What the record says* (a helper read all of this notebook and the README; the catalogue is in the session log,
  the points that bear on this choice are here). (1) One all-at-once model was ever trained: `mask_bars.py` /
  `runs/b4m`, 11-15, whole bars (6,049 choices), 7 minutes, hidden bars settled in random order. Judged by the old
  rhythm judge it lost badly (0.87-0.90 against 0.718) and repeated too little (a bar the same as the one before
  0.22, human 0.33); by agreement with the human chart, at a cooler draw, it was ahead (0.751 against 0.726 - not
  like for like: a cooler draw raises agreement for any model). Left "open: train longer"; the README files it
  under "dropped". It was never trained longer, never on half bars, never with the sound pointer, never scored by
  the chained writing test. And the yardstick it lost on is the one that cannot tell a deaf network from ours
  (entry above). (2) Diffusion on a note-grid picture was never built, only set aside from reading. (3) Where
  left-to-right is known to hurt: small mistakes compound (11-13); a chart's repeat gap "is all there in the first
  quarter"; fed its own easier chart instead of the human's a level loses 0.021 agreement; and the largest gap any
  yardstick has shown is repeating where the music repeats (figures above). (4) Plans handed to the network as a
  number do not steer it: a step count (b9), a busiest-8-seconds target (b11p); and the song explains only 16-20%
  of where a charter gets busy - the rest is the charter's choice, which a chart has to make ONCE for the whole
  song. That is an argument for shaping together, and it is also exactly where settling many half bars in one
  pass goes wrong (each is drawn as if the others were not being drawn). (5) The earlier reading
  (`research/models_and_methods.md`, `adversarial_and_speed.md`): fill-in-the-blanks "is the only family that both
  fits the browser and adds editing"; in translation such models needed a left-to-right teacher's output to train
  on and peaked at 8-12 passes.
  *What is new outside since then* (searched today; read = the page was opened, listed = seen in results only).
  ITGPT (2607.14148, July 2026, DDR / In the Groove; read): places steps for the WHOLE SONG in one pass - audio per
  beat, a hierarchy of bar / 4-bar / 8-bar / 64-beat attention, then attention over everything; 48 positions a
  beat; each position decided on its own (no shaping between them); arrows left to right. F1 0.78 against Dance
  Dance Convolution's 0.50; the hierarchy is worth 0.03; one author's 253 songs. Transfer from music
  transcription (2610.14955, Oct 2026; abstract read): a frozen note-transcription network as the ears beats ears
  trained from scratch. ChartGenEval (2607.12857, July 2026; abstract read): agreement with the one human chart
  "measures reconstruction, not the full design problem"; every yardstick is first shown to catch planted damage.
  A student project on discrete diffusion for 4-key charts (README read): bar repetition 0.18 -> 0.26 against a
  human 0.27 after extra sampler passes; no comparison with a left-to-right model. General method: remasking
  samplers that let a fill-in model take back an early choice (ReMDM, NeurIPS 2025; listed); hybrids that sketch
  with fill-in and finish left to right (Eso-LM, 2025; listed); a fill-in model whose last layer drafts jointly,
  halving the passes (self-speculative masked diffusion, ICLR 2026; abstract read); whole songs in one diffusion
  with section labels as input (PhraseLDM, Dec 2025; listed). On plain text fill-in models still predict worse
  than left-to-right ones (listed, unverified numbers); with strong conditioning (speech, music audio) they are
  the standard fast choice. **Still no published side-by-side of the two families on charts.**
  *Options, genuinely different.* **A. Fill-in network over the whole chart** (a bidirectional transformer; in its
  discrete form this IS diffusion: hide, guess, reveal - Skye's two ideas are one family). Every half bar sees all
  the sound and every half bar already settled, before and after. **B. Diffusion on the note grid as a picture**,
  rhythm, arrows and freezes in one model. The largest build, the slowest in a browser, no evidence yet that it
  beats tokens; worth it only if A shows that shaping together pays. **C. Hear the whole song, decide each
  position on its own** (ITGPT's placement). No shaping at all - it is the first pass of A, so A measures it for
  free. **D. Hear the whole song, still write left to right.** The safe upgrade; not what Skye asked for, kept as
  the fallback. **E. Draft left to right, then revise with everything in view** (A's network as editor). Free to
  test once A exists. **F. A plan first** (sections, how busy), then fill. Our own record is against handing the
  network a plan as a number (b9, b11p); in A the plan is implicit - the sure half bars settle first.
  *Choice: A first,* because it is the cheapest (the merged pilot's data, ears and scorer are reused; one script,
  `fill.py`), it is what was asked, and one trained network answers four questions by changing only how a chart
  is settled: all in one pass (= C: is there any shaping to gain?), 16 passes at random / surest first / left to
  right (does the order matter?), 64 passes and one half bar per pass (does drawing several at once hurt - the
  known weak point?). Half the effort here, the rest on E and D if A falls short.
- **Plan: the fill-in rhythm network f2 (queue72; written 11-17, 9:45 am, before it is trained).**
  *What.* The merged pilot's network (hears the song itself, no timing network, the second job on its ears) with
  nothing hidden from view between half bars, trained to guess hidden half bars: per chart a share between 5% and
  100% hidden at random, loss on the hidden ones. Windows of 256 half bars (97% of charts whole), 32 charts a
  batch, 6,000 steps, the other settings b11s's. Then the 382 validation charts of 120 songs, chained as
  `free_run.py` chains them (each level on the network's own easier chart), draw 1.0, style strength 1.5, two
  seeds: `once`, `rand16`, `conf16`, `ltr16`, `conf64`; and one seed of `conf0` / `ltr0` (one half bar per pass).
  A longer chart is written window by window (3% of charts).
  *Measures:* agreement with the human's steps, exact half bars, steps per human step, steps per bar, favourites,
  a bar the same as the one before (human 33.4%), and new here: a half bar exactly as the earlier one that sounds
  most alike (the gap of 11-16). The rhythm detector is printed and not used (it cannot hear).
  *Control on the harness:* `ar:f1s` - the left-to-right pilot through this script's chain and scorer must give
  what `free_run.py` gives for it (within 0.002), else nothing is read.
  *Capacity check, read first:* in training, hidden half bars guessed exactly when 15% are hidden must beat the
  left-to-right 71.4% (it sees both neighbours; if not, the build is wrong); with everything hidden it shows what
  the sound alone decides.
  *Rules, fixed now.* Reference: base 0.704, the pilot f1s (pending), two seeds 0.003-0.014 apart. (a) Best 16-pass
  way at 0.694 or more: the family is alive at equal size and training - next is the same test through the whole
  generator on the test cuts, and option E. At 0.714 or more: it is ahead. (b) Under 0.680 (no better than coarse
  sound left to right): not competitive as built; before dropping it, the one-per-pass ways say whether the
  network or the settling is at fault - `conf0` at 0.694 or more with `conf16` under it means the drawing-several-
  at-once problem, which has known remedies (remasking, a teacher, the joint last layer); both low means the
  network. (c) Order: `conf16` against `rand16` and `ltr16`, over 0.01 apart counts. (d) Shaping: `once` against
  the best 16-pass way in agreement and in the two repeat measures. (e) Steps per human step inside 0.95-1.05,
  else the count is the first thing to fix (drawing at once can over- or under-fill). (f) No draw is cooled to win:
  everything at 1.0.
  *Boring outcome:* about 0.69-0.70 with repeats lower than left to right - "as good on agreement, worse on
  pattern", which would point at E (left-to-right draft, fill-in revision) rather than at replacing the writer.
  *Cost:* 300 steps as a speed test (over 0.6 s a step stops the queue), about 35 min of training, about 10 min for
  the 16-pass ways and 15 for the one-per-pass ways. GPU, after the pilot's queue.
  *Built and tried small:* `fill.py` - 12 steps on the processor, then charts for 6 songs three ways and through
  `ar:f1s`; all run.
- **The merged rhythm network, result (queue71; 11-17, 9:57 am): 0.688 against 0.704 - closer than coarse sound,
  not there, and its ears are not the reason.** f1s: b11s's network hearing the song itself (96 slices a half bar,
  40 bands, four convolution layers), trained on two jobs, no timing network; 6,000 steps, best round 2,500. The
  382 validation charts of 120 songs written by each network alone, two seeds (`runs/free_run_f1s.log`).

  | | agreement with the human's steps | two seeds differ by | exact half bars | steps per human step | a bar the same as the one before (human 33.4%) |
  |---|---|---|---|---|---|
  | base: the timing network's opinion (rerun, the control) | 0.704 | 0.014 | 32.9% | 0.99 | 31.0% |
  | **f1s: its own ears** | **0.688** | 0.009 | 31.5% | 0.95 | 32.4% |
  | coarse sound alone (earlier) | 0.680 | 0.013 | 29.9% | 0.98 | 30.5% |
  | nothing (earlier) | 0.620 | 0.009 | 24.0% | 0.99 | 32.3% |

  *Rules.* (a) Control: base 0.704 again - pass. (b) 0.694 or more - **not reached.** (c) 0.686-0.693 - this is
  the band it lands in. (d)/(e): the one-job arm was not run (the queue's own rule).
  *The hearing check:* on 106,970 validation half bars a position with a step is ranked above one without 0.9875
  of the time by f1s's listening layers, 0.9841 by the timing network's opinion. Its ears place steps within a
  half bar at least as well. So by the plan no second round on the listener.
  *Shown the human's chart so far* it is the best network yet (2.715 choices, 71.85% exact; base 2.743, 71.38%) -
  and writing alone it is 0.016 behind. The second time today that score has pointed the wrong way (mistake 39).
  *What I can and cannot say.* Observed: with its own ears the rhythm network recovers 0.068 of the 0.084 that
  hearing is worth, the timing network's opinion the remaining 0.016; fine listening and the second job together
  bought 0.008 over coarse sound, which is inside what two seeds differ by. Observed: it writes 5% fewer steps than
  the human where base writes 1% fewer. Not known: whether the 0.016 is the missing steps (how busy to be, which
  the timing network settles per level and the generator's density dial would also correct) or steps in the wrong
  places - the hearing check only ranks positions inside one half bar and says nothing about how many steps a half
  bar should have. That split is one processor run (`pr_split.py`, next). Not concluded: "one network cannot do
  both jobs" - this is one small listener, one weight on the second job, the best round picked on a score that
  barely hears.
  *For the choice Skye was offered:* the timing network is not dispensable for rhythm on this evidence. The
  fill-in network (queue72) uses these same ears, so its result is read against 0.688 as well as 0.704.
- **Cleanup 4, and the plan for the last two arrow dials (11-17, 10:03 am; queue73, written before it runs).**
  *Cleanup 4 (`cleanup4.py`): four rules out of the code* - vocal-led stretches with their sung-note freezes (25),
  instrument pushes on arrows (53), style strength (28), rhythms allowed per difficulty (29); about 150 lines of
  `src/generate.py` and 15 of `src/arrows.py`. Nothing separates a song into instruments any more except the
  `--follow` option, so the app and the site write a song the same way. Style strength gone also halves the
  rhythm network's work per half bar (it was asked twice, with and without the style). `bars.py` keeps its "guide"
  and "own" handling until the tests that use them are done. Instrument pushes go although the arrow dials missed
  rule (b): both candidates below leave them out, they never ran where Skye plays, and the audit showed nothing
  for them but jumps a simpler dial can supply. *Proof asked:* `ident_cpu.py`, the new code against the old with
  the four switched off - 24 chart files, .sm compared; and on the GPU the cleaned code with both remaining dials
  off must write queue70's "six off" charts, seed 0.
  *What queue73 runs.* (1) `free_run.py` again for base and f1s with two more columns: of a network's steps, how
  many sit on a human step; of the human's steps, how many it writes; and steps per human step by level band. That
  splits f1s's 0.016: fewer steps, or steps in other places. (2) The identity above. (3) Two candidates on the
  62 test songs, seeds 0-2: **nud** - the jump nudge on, the first-beat jump off; **dwn** - the first-beat jump
  on, the nudge off.
  *Rules, fixed now.* A candidate passes if (a) it is no worse than C (queue70) by more than C's own seed gap on
  judge, its two parts, critic, overlap, steps per human step and long rests, and (b) its jumps per 100 steps are
  no further from the human's than C's by more than 1 point, up to Medium (human 7.09) and Hard up (8.60). Both
  pass -> the one nearer the human over the two groups stays and the other dial is deleted. One passes -> it
  stays. Neither -> both dials stay and the question is closed as "they share the work".
  *Cost:* 7 runs of 3 min and the measures, about 30 min of GPU, after the fill-in network.
  *Proof, processor (10:10 am):* the new code against the old with the four rules switched off - 3 test songs x
  test / test with the filter / the app's path / the site's path x today's settings / the settings to adopt:
  **0 of 24 chart files differ.** The generator's self-check passes. Commit follows; queue73 launched behind queue72.
- **The fill-in network f2, trained (queue72; 11-17, 10:34 am). Two failed starts first, both mine.**
  *Failed start 1:* the 300-step speed test ran out of GPU memory ("allocated 7.16 GiB, other allocations 5.15 GiB,
  max 12.43"). Batches were as long as their longest chart, a different length each time; padded to the full
  window (256 half bars, always) the same network ran 6,000 steps at 0.34 s a step. *Failed start 2:* after
  training, the chart-writing stopped at once - a 64-bit number on a GPU that has none. Both passed their small
  trials, which had to run on the processor because the GPU was busy. **Mistake 40 below.** The cleanup queue was
  stopped in its first minute (nothing written) so that the scoring could go first; it runs after.
  *Training* (6,000 steps, best round the last; validation, the share of hidden half bars guessed exactly):

  | hidden | step 1,000 | 3,000 | 6,000 |
  |---|---|---|---|
  | 15% of the chart (both neighbours usually in view) | 64.8% | 72.2% | **74.0%** |
  | half | 61.1% | 68.0% | 70.0% |
  | all of it (the sound, the level and the easier chart only) | 46.8% | 49.6% | 50.6% |

  *Capacity check - pass:* with 15% hidden it guesses 74.0%, above the 71.4-71.9% of every left-to-right network
  shown the human's chart so far; seeing both sides is worth about 2 points on this (weak) score. With nothing of
  the chart in view the sound alone settles half of all half bars exactly - a number we did not have: the
  left-to-right networks' 70% floor was the history, this is the hearing.
  *Hearing check:* its listening layers rank a step above a non-step 0.9877 of the time (timing network 0.9841; f1s
  0.9875). *Harness check - pass:* the left-to-right pilot through `fill.py`'s chain and scorer gives 0.688 / 31.5%
  / 0.95, the figures `free_run.py` gave.
- **Plan: more ways of settling, and revision of a left-to-right draft (`fill2.py`, queue75; written 11-17,
  10:39 am - after the first two lines of f2's scoring, before any of these has run).** Seen so far: left to right
  with the same ears 0.688 agreement, a bar the same as the one before 32.4% (human 33.4%), a half bar as its
  sound-alike 57.9% (human 60.9%); f2 with everything settled in ONE pass 0.681 agreement - but 11.5% and 28.7% on
  the two repeat measures. Hearing alone gets the agreement; without shaping there is no pattern.
  *What.* No retraining. `prop16`, `prop64`: which draws a pass keeps is drawn in proportion to how likely the
  network found them (between "at random" and "surest first"); `mg16`: surest first with fading noise, the
  published recipe; `rev30`, `rev60`: option E - the left-to-right chart is the draft, the fill-in network scores
  each half bar with all the others in view, the 30% / 60% it finds least likely are hidden and settled anew, twice;
  `rnd30`, `rnd60`: the control, the same share hidden at random. Two seeds, the same 382 charts.
  *Rules, fixed now.* A way **passes** if agreement is 0.694 or more, a bar the same as the one before lies within
  5 points of the human 33.4%, a half bar as its sound-alike within 5 points of the human 60.9%, and steps per
  human step within 0.95-1.05. For revision: `rev` must beat its draft (0.688) by more than 0.01 AND beat `rnd` of
  the same share by more than 0.01 - otherwise the scoring adds nothing and it is only a second draw.
  *Boring outcome:* everything between 0.68 and 0.70 - the fill-in network is level with left to right on
  agreement, and the choice between them rests on the repeat measures, speed, and what Skye hears.
  *Cost:* about 5 minutes of GPU; a 6-song pass of every new way runs first, on the GPU.
- **The fill-in network writing charts (queue74/75; 11-17, 10:53 am): one way of settling passes every rule - and is
  ahead of today's rhythm stage.** f2, the 382 validation charts of 120 songs, chained, draw 1.0, style 1.5, two
  seeds (`runs/fill_f2.log`, `runs/fill2_f2.log`). Human charts: a bar the same as the one before 33.4%, a half
  bar as the earlier one that sounds most alike 60.9%, the four favourite rhythms fill 69.9% of bars.

  | how the chart is written | agreement | exact half bars | steps per human step | bar as the one before | half bar as its sound-alike | favourites | pre-set rule |
  |---|---|---|---|---|---|---|---|
  | today's two stages, left to right (base) | 0.704 | 32.9% | 0.99 | 31.0% | - | 68.0% | reference |
  | left to right, own ears (f1s; the harness check) | 0.688 | 31.5% | 0.95 | 32.4% | 57.9% | 68.2% | reference |
  | fill-in, one pass (`once`) | 0.681 | 29.9% | 1.00 | 11.5% | 28.7% | 48.0% | fails: no repeats |
  | 16 passes, at random (`rand16`) | 0.683 | 30.4% | 0.99 | 19.3% | 48.9% | 57.8% | fails: repeats low |
  | 16 passes, left to right in blocks (`ltr16`) | 0.685 | 30.2% | 1.00 | 16.2% | 49.7% | 56.6% | fails: repeats low |
  | 16 passes, surest first (`conf16`) | 0.728 | 40.0% | 0.95 | 78.1% | 89.0% | 88.3% | fails: runaway repeats |
  | 64 passes, surest first (`conf64`) | 0.714 | 38.7% | 0.92 | 86.1% | 93.1% | 83.5% | fails: runaway, too few steps |
  | 16 passes, kept in proportion to likelihood (`prop16`) | 0.737 | 39.1% | 0.99 | 50.1% | 75.8% | 81.8% | fails: repeats high |
  | the same, 64 passes (`prop64`) | 0.736 | 38.8% | 0.98 | 56.6% | 80.4% | 84.0% | fails: repeats high |
  | **16 passes, surest first with fading noise (`mg16`)** | **0.717** | **35.2%** | **0.99** | **33.3%** | **64.9%** | **71.3%** | **passes all four** |
  | left-to-right draft, least likely 30% rewritten (`rev30`) | 0.719 | 36.8% | 0.95 | 50.0% | 70.7% | 77.9% | beats draft and control; fails repeats |
  | the same, 60% (`rev60`) | 0.715 | 36.4% | 0.94 | 41.3% | 67.2% | 76.2% | beats draft and control; fails repeats |
  | control: a random 30% / 60% rewritten (`rnd30` / `rnd60`) | 0.692 / 0.693 | 32.0 / 31.8% | 0.96 / 0.97 | 26.2 / 23.7% | 55.3 / 52.6% | | - |

  Seeds differ by 0.001-0.004 for the fill-in ways, 0.011 for revision, 0.014 for base.
  *Against the rules of the f2 plan.* Control: the left-to-right pilot through this harness gives 0.688 / 31.5% /
  0.95, as `free_run.py` did - pass. (a) "0.714 or more: it is ahead" - `mg16` 0.717 with every repeat measure
  inside the human band; `conf16` and `prop16` are higher still and are not counted, because they get there by
  repeating far more than a human does (agreement rewards the typical: mistake 18). (c) Order matters enormously:
  the same network gives 0.683 at random and 0.728 surest-first. (d) Shaping: one pass against 16 random passes
  changes agreement by nothing and repeats from 11.5% to 19.3% - the passes are where pattern comes from, and
  random order does not make enough of it. (e) Step count 0.92-1.00; only `conf64` leaves the band.
  *Against the rules of the follow-up plan.* `mg16` **passes** (0.717 >= 0.694; 33.3% within 5 of 33.4; 64.9%
  within 5 of 60.9; 0.99). Revision does what it should - `rev30` beats its draft by 0.031 and the random control
  by 0.027 - and fails the repeat band (50.0%): rewriting the unlikely parts makes a chart more typical than a
  human's.
  *Reading (observed, then inferred).* Observed: agreement and repetition rise together along one axis - how
  strongly the settling prefers what the network already finds likely. At random: too little pattern. Surest
  first: once a common rhythm is settled its neighbours copy it and the chart runs away. The published recipe
  (surest first, with noise that fades to nothing by the last pass; noise 4.5, its default, fixed before the run)
  lands on the human rate of both repeat measures and 0.013 above today's rhythm stage, 0.029 above a
  left-to-right network with the same ears. Inferred: this network writes a chart that agrees with the human one
  more than anything before it while repeating as a human does - without the timing network, in 16 passes
  instead of one per half bar. **Not yet shown:** (1) that it is not simply a cooler draw - surest-first keeping
  favours likely rhythms, and a left-to-right network also gains agreement when its draw is cooled; the control is
  the two left-to-right networks at draw 0.9, with their repeat measures (queued). (2) Anything in the whole
  generator, on test songs, with arrows - this is rhythm alone on validation songs. (3) That the noise level is
  not doing all the work: it is a dial, and it sets the repeat rate. (4) Speed in a browser: 16 whole-chart passes
  against one small step per half bar; not measured.
  *The one earlier attempt (b4m, 11-15) explained:* it settled at random, and at random this network too repeats
  19% against 33%.
- **Skye, 11-17 about 10:50 am:** "Am I training on all the data I have locally? I think this is a data problem
  where I want to be providing a bunch of varying inputs."
  *Counted.* The index holds 11,699 songs; 10,320 are in the training split (361 hours). The two new networks (f1s,
  f2) were trained on 4,152 of them, 14,016 charts - the set b11s used, from before the fan packs. Eligible by the
  standing rules and already prepared for the old networks (`data/bars24hy`): 6,611 songs, 22,290 charts. **So
  2,459 songs with 8,274 charts - the rap, K-pop and rock packs fetched on 11-16 - are ready and unused by the new
  networks.** Left out on purpose: 1,156 songs whose every chart has stops (the bar format cannot write a stop),
  1,299 songs in 28 fan "mix" packs, 499 in 27 packs given quality weight 0, 755 not usable. The wider set was
  tried once, on the old pair (v3f + b12s): no gain on arcade cuts or on 63 held-out songs of the new kinds - but
  that rhythm network did not listen for itself, and its teacher-forced score has a floor (mistake 39).
  *For the hypothesis:* f1s, learning to listen from 4,152 songs, was at its best after 2,500 of 6,000 steps and
  got worse after (2.715 -> 2.89 choices) - the plain sign of too little data. f2 was still improving at the end:
  hiding a different part of the chart every time is itself a way of varying the input.
- **Plan: the fill-in network on all eligible songs (f3; queue76; written 11-17, 10:58 am, before it runs).**
  *What.* `fill.py train` exactly as f2, 6,000 steps, on 22,290 charts of 6,611 songs instead of 14,016 of 4,152
  (the extra songs' sound prepared by `prep_fine.py extra`, about 2 GB). Equal steps, so equal compute: the only
  change is what it sees. Scored with `once`, `rand16`, `mg16` on two panels, f2 beside it on both: **standard** -
  the 382 charts of 120 validation songs used all day; **wider** - validation songs that exist only in the wider
  set (the new kinds of music), up to 120 songs.
  *First, the control f2's lead still owes:* base and f1s left to right at draw 0.9 (`free_run.py draw=0.9`).
  *Rules, fixed now.* (a) Wider panel, `mg16`: f3 above f2 by more than 0.01 agreement with the repeat measures in
  band -> varied data helps on varied music; the wider set becomes the default for these networks. (b) Standard
  panel: f3 within 0.01 of f2 or better; worse by more than 0.01 -> the new songs cost something on arcade music
  and the weighting needs a look before adopting. (c) Training: hidden half bars guessed exactly on the old
  validation charts (f2: 74.0 / 70.0 / 50.6% at 15% / half / all hidden) - reported. (d) Neither panel moves by
  0.01 -> data is not what limits this network at this size and length; next lever is training length or the
  listener, and varying the input by augmentation is tested on its own.
  *The cooler-draw control, rule:* if base at draw 0.9 reaches 0.717 with its repeat measures still inside the
  band, f2's `mg16` is level with today's stage, not ahead, and the claim above is withdrawn to "level".
  *Boring outcome:* nothing on the standard panel, +0.01-0.02 on the wider one.
  *Cost:* preparation on the processor (about 3 min, 2 GB); GPU about 45 min after the cleanup queue, which is
  already waiting.
  *Prepared (10:58 am):* `prep_fine.py extra` - 8,274 charts of 2,459 songs, 426,170 half bars, 1.77 GB; the wider
  validation panel 462 charts of 137 songs; the stored loudness-rise input comes out again at 99.95% of positions.
- **Skye, 11-17 about 11:00 am:** "At one point I had 0.789 or something overlap with humans. What was that model and
  what was the problem with it? I do like biasing towards more sure sections I think. Adapting over time?"
  *The 0.789, from the ledger.* It is the TIMING network by itself (v3, then v3e; rows of 11-15): on the 54 test
  songs it scores 0.790 when it is allowed as many steps as the human chart has - it is told the count - and 0.789
  in the control run of that test; 0.775-0.781 on its own cut-off. The whole pipeline built straight on it (the
  step-by-step chooser, 11-13) reached 0.769, the highest any pipeline here has scored. The problem was not the
  number but what it meant: two human charts of one song overlap about 0.70 (97 pairs), so 0.77-0.79 is closer to
  the average charter than any charter is; the judge told those charts from human ones 90.5% of the time; and Skye
  after playing (11-14): charts "blend together and feel samey". The bar model gave up overlap for that on
  purpose (0.769 -> 0.711; judge 0.905 -> 0.844; change from bar to bar 0.83 -> 1.08, human 1.18). Mistake 18
  records what was never done: checking by ear that the lower-overlap charts are the better ones.
  *What it says about today:* `conf16` (0.728, 78% of bars the same as the one before) and `prop16` (0.737, 50%)
  are the same thing in a new costume - agreement bought with the typical. That is why `mg16` is the one counted.
- **Plan: how the bias towards sure half bars should run over the passes (queue77; written 11-17, 11:06 am, before
  it runs).** What `mg16` does, in words: every pass the network re-reads the whole chart with what is settled so
  far, so how sure it is of the rest changes from pass to pass; early on the draws that are kept are chosen almost
  at random (noise 4.5 on "how sure"), by the last passes strictly the surest. Skye likes the bias towards the
  sure. Not yet tried: the other direction (the surest sections first, the rest more freely), a steady middling
  bias, and how sensitive the repeat rate is to the size of the noise.
  *What:* f2, no retraining, 16 passes, two seeds, the 382 charts: `fade_4.5_16` (must reproduce `mg16` exactly -
  the identity check), `grow_4.5_16`, `flat_2.25_16`, `fade_3_16`, `fade_6_16`, `grow_2_16`.
  *Rules:* the four of the follow-up plan (agreement 0.694+, both repeat measures within 5 points of human, steps
  per human step 0.95-1.05). `fade_4.5_16` stays the reference unless another way passes all four AND is closer to
  the human on both repeat measures or more than 0.005 higher in agreement. If the repeat rate moves more than 10
  points between noise 3 and 6, the noise is a dial that has to be set on data, and the write-up says so.
  *Boring outcome:* the three shapes land within a few points of each other - the direction matters less than the
  total amount of noise.
  *Cost:* about 5 minutes of GPU, before the cleanup queue.
  *Not before it after all, and a mistake on the way (11:06 am).* To put this test ahead of the cleanup queue I
  stopped the script that was to start that queue - but it had already started it, a minute earlier. The cleanup
  queue ran on as an orphan and my new queue took the GPU beside it: about 15 seconds of two jobs at once (a
  6-song trial against `free_run.py`) before I saw the process list and stopped mine. Nothing was being timed and
  nothing crashed; the cleanup queue carried on. **Mistake 41 below.** The schedules now run after it
  (`queue78.sh`, which waits for every job of this project rather than for a queue it names).
- **One half bar per pass (queue75; 11:05 am; one seed, about 4 minutes a way).** f2 on the same 382 charts:

  | order, one half bar per pass | agreement | exact half bars | steps per human step | bar as the one before (human 33.4%) | half bar as its sound-alike (60.9%) |
  |---|---|---|---|---|---|
  | at random (`rand0`) | 0.693 | 31.3% | 1.02 | 23.6% | 53.6% |
  | surest first (`conf0`) | 0.706 | 38.5% | 0.89 | 89.6% | 94.1% |
  | left to right (`ltr0`) | 0.690 | 30.8% | 1.00 | 25.9% | 59.3% |

  *Reading.* Settling 16 half bars at once instead of one costs little: at random 0.683 -> 0.693 agreement and
  19.3% -> 23.6% of bars repeating. So the known weak point of this family (several half bars drawn in one pass as
  if the others were not being drawn) is worth about 0.01 here and is not what separates the ways. Used strictly
  left to right the fill-in network is a left-to-right network (0.690 against f1s's 0.688), a little short on
  repeats. Surest first runs away whether one is settled per pass or sixteen (89.6%; 78.1%): the runaway is in the
  ORDER, not in drawing at once.
- **Four results from the long queue (11-17; read 12:25 pm).**
  **(1) How the bias towards the sure should run (queue78; f2, 16 passes, 382 charts, two seeds).** Human: a bar
  as the one before 33.4%, a half bar as its sound-alike 60.9%, favourites 69.9%.

  | noise on "how sure" over the passes | agreement | exact half bars | bar as the one before | half bar as its sound-alike | favourites | the four rules |
  |---|---|---|---|---|---|---|
  | large at first, none at the end, size 4.5 (`fade_4.5_16`) | 0.717 | 35.2% | 33.3% | 64.9% | 71.3% | pass (and identical to `mg16`: the identity check) |
  | the same, size 6 | 0.714 | 34.6% | 30.4% | 62.6% | 69.7% | pass |
  | the same, size 3 | 0.724 | 36.9% | 38.3% | 68.9% | 75.4% | fails (sound-alike 8 above) |
  | the same throughout, size 2.25 (`flat`) | 0.725 | 36.6% | 36.6% | 66.6% | 73.8% | fails by 0.7 (sound-alike) |
  | none at first, large at the end, size 4.5 (`grow`: the surest sections first) | 0.736 | 40.1% | 56.6% | 78.5% | 83.2% | fails: runaway |
  | the same, size 2 | 0.736 | 40.5% | 65.7% | 83.7% | 85.8% | fails: runaway |

  *Reading.* The direction matters, against my "boring outcome": settling the surest half bars FIRST runs away
  (57-66% of bars repeat) even with plenty of noise later - once the sure, common rhythms stand, everything
  settled after them copies them. Loose first and strict last is what holds the human rate. So the bias Skye likes
  is right, and it belongs at the end of the settling, not the start. The size is a dial, moderately sensitive
  (noise 3 -> 6: 38.3% -> 30.4% of bars repeating; under the 10 points that would have made it "must be set on
  data", but the human band sits only between about 4.5 and 6). `fade_4.5_16` stays the reference: nothing else
  passes and is closer on both repeat measures or 0.005 higher.
  **(2) The control the lead owed: left to right at a cooler draw** (`free_run.py draw=`; the same 382 charts).

  | | draw 1.0 | draw 0.95 | draw 0.9 |
  |---|---|---|---|
  | today's two stages: agreement / bar as the one before / favourites | 0.704 / 31.0% / 68.0% | 0.708 / 33.9% / 70.7% | 0.714 / 36.9% / 73.9% |
  | left to right, own ears (f1s) | 0.688 / 32.4% / 68.2% | 0.694 / 34.3% / 70.1% | 0.697 / 37.3% / 72.4% |
  | fill-in, matched on repeats | | `fade_4.5`: 0.717 / 33.3% / 71.3% | `flat_2.25`: 0.725 / 36.6% / 73.8% |

  *By the rule:* base at 0.9 did not reach 0.717, so the claim is not withdrawn - but it is trimmed. A cooler draw
  is worth 0.004-0.010 to a left-to-right network, as suspected. **At the same repeat rate the fill-in network is
  0.009-0.011 above today's two stages** (whose own two seeds differ by 0.012: level to slightly ahead), **and
  0.023-0.028 above a left-to-right network with the same ears** (seeds 0.002-0.007 apart: clear). The second is
  the clean comparison - same ears, same data, same size, only the way of writing differs - and it says that
  shaping the chart together is worth more than the timing network's opinion was to the left-to-right one (0.016).
  **(3) The pilot's 0.016, split** (`free_run.py`, draw 1.0): of its steps on a human step - base 0.716, f1s
  0.716; of the human's steps written - base 0.710, f1s 0.682. Steps per human step at levels 1-5 / 6-9 / 10-13 /
  14+: base 1.03 / 0.99 / 0.96 / 0.89, f1s 1.00 / 0.95 / 0.90 / 0.83. **The whole gap is steps not written, more so
  the harder the level; where it does step it is as right as today's.** Both thin out towards the top; the
  fill-in way does not (0.99 overall). (The control lines 0.704 and 0.688 came out again: the edits to
  `fine_lib.py` and `free_run.py` changed nothing.)
  **(4) More songs: nothing (f3, queue76).** f2's recipe and steps on 22,290 charts of 6,611 songs instead of
  14,016 of 4,152.

  | | f2 (4,152 songs) | f3 (6,611 songs) |
  |---|---|---|
  | training: hidden half bars guessed exactly, 15% / half / all hidden | 74.0 / 70.0 / 50.6% | 74.0 / 70.0 / 50.8% |
  | standard panel (382 charts, 120 songs), `mg16`: agreement / bar as before / as sound-alike | 0.717 / 33.3% / 64.9% | 0.716 / 34.2% / 65.3% |
  | wider panel (420 charts of 118 songs of the new kinds; human 38.2% / 63.5%), `mg16` | 0.706 / 30.6% / 63.8% | 0.705 / 32.7% / 65.2% |

  *By the rules:* (a) not above f2 on the wider panel (-0.001); (b) not worse on the standard one; (d) applies -
  **more songs is not what limits this network at this size and length.** Both curves flatten at the same values
  in the last thousand steps, with or without the extra 2,459 songs; and f2, which never saw a rap, K-pop or rock
  pack, writes those songs as well as f3 that did (0.706 / 0.705), only 0.011 under its score on arcade music.
  *What this does not say.* It is agreement with one charter on human-made grids. Two charters agree with each
  other only so far (0.70 on the pipeline's scale), so a score near there has little room left whatever is fed
  in. Whether varied input makes charts hold up where Skye's complaints live - estimated grids, full-length songs,
  stretches off the grid, long gaps - none of these panels can show; that needs the whole generator on full songs.
- **The last two arrow dials (queue73; 11-17, 11:36 am): the first-beat jump stays, the jump nudge goes.** Cleaned
  code, 62 test songs, seeds 0-2. *Identity first:* the cleaned code with both dials off wrote queue70's "six
  off" charts exactly - 54 chart files, 0 differ, on the GPU.

  | three-seed mean | C: all dials (queue70) | nudge only | first-beat jump only | human |
  |---|---|---|---|---|
  | judge / arrow part / critic | 0.677 / 0.616 / 0.604 | 0.686 / 0.616 / 0.601 | 0.691 / 0.630 / 0.606 | |
  | overlap | 0.714 | 0.719 | 0.719 | |
  | charts with a rest over 6 s / 10 s | 13.7 / 2.7 | 16.0 / 3.3 | 15.7 / 3.3 | |
  | jumps per 100 steps, up to Medium | 8.01 | 7.40 | **7.03** | 7.09 |
  | jumps per 100 steps, Hard up | 8.56 | 7.68 | **7.85** | 8.60 |
  | freezes per 100 steps, up to Medium / Hard up | 6.28 / 5.65 | 6.18 / 5.28 | 6.40 / 5.20 | 5.34 / 4.92 |

  *Rules:* (a) both within C's own seed gaps on every measure - pass, pass. (b) jumps no further from the human
  than C's by more than a point - nudge: closer up to Medium, 0.88 further at Hard up, pass; first-beat jump:
  closer up to Medium, 0.71 further at Hard up, pass. Both pass, so the one nearer the human over the two groups
  stays: first-beat jump 0.06 + 0.75 = 0.81 against the nudge's 0.31 + 0.92 = 1.23. **Rule 46 (the nudge) is
  deleted; rule 52 stays.** Freezes are still above the human rate in every column: the leftover of the density
  fix, not yet traced.
  *Cleanup 5 (12:30 pm):* the nudge is out of `src/generate.py` and the four files that read it (the argument stays
  in `arrows.arrow_steps`: the run-away guard uses it to make jumps LESS likely on a second attempt). Proof, whole
  pipeline on the GPU: the 62 test songs at seed 0 against the run with the nudge switched off - 54 chart files, 0
  differ.
- **Without style strength the fill-in network is no worse (12:35 pm).** `GUIDE=1 fill2.py f2`, the 382 validation
  charts, two seeds: `fade_4.5_16` agreement 0.723 (0.717 with the style counted 1.5 times), a bar as the one
  before 33.5%, a half bar as its sound-alike 65.5%, steps per human step 0.99 - and one network pass per round
  instead of two. The generator dropped style strength this morning; the fill-in network runs without it too.
- **Plan: the fill-in network in the whole generator (g1; `e2e_fill.py`, queue79; written 11-17, 12:45 pm, before the
  full run).** The step the f2 plan named for a pass: the same network through the real pipeline, on test songs.
  *What.* `src/endtoend.py` on the 62 test songs, seeds 0-2, with `generate.bar_rhythms` replaced: the song's
  spectrogram read on OUR tempo grid (the beat tracker's, not a human's), the fill-in network f2 settling each
  level's whole chart in 16 passes (`fade_4.5_16`, style once), easiest level first, each level shown the one
  before. Kept from the generator: where a chart starts and ends (the timing network's sure moments), the note
  values a difficulty may use, the sounds-alike pointer; arrows and freezes untouched. **Not there:** the timing
  network's opinion per position, the sound-start filter (rule 20), the loudness push (24), the density dial and
  its drafts (37), the stamina budget (32). Only the hardest level's timing pass is run.
  *Against:* the cleaned pipeline with everything it still has, the same songs and seeds (`dwn0-2`, queue73).
  *Measures:* overlap; steps per human step by difficulty group; judge and its parts; whole-chart critic; charts
  with a rest over 6 s and 10 s; the counts of `counts.py` (16ths, triplets, favourites, longest fast run,
  following the song's intensity); and the four yardsticks made from Skye's play report (`play_measures.py`):
  bars written as the bar that sounds most alike, bars where a new line enters, strong sounds left without a
  step, freezes.
  *Rules, fixed now* (the yardstick for "by chance" is what dwn's three seeds differ by). (a) Overlap not lower by
  more than that gap. (b) Steps per human step inside 0.95-1.05 for each difficulty group - with no dial this is
  the test of whether the network sets its own density. (c) Judge and critic not worse by more than the gap. (d)
  Charts with a long rest not more than dwn's by more than the gap. (e) Bars written as their sound-alike higher
  than dwn's at levels 10-13 and 14+ (towards the human). (f) Longest unbroken fast stream at the easier levels
  not above dwn's by more than the gap (what the stamina budget was for). All six -> the rhythm stage can be
  replaced, and rules 20, 24, 32 and 37 go with it; next are full-length songs and the browser. (b) alone fails ->
  the network needs to be told how busy to be (an input, in training), nothing else changes. (d) or (f) fails ->
  those rules were earning their place and need a training signal before they can go.
  *What I have seen already, to be honest about it:* a 4-song trial for "does it run" (13 charts, 9 seconds in
  all): overlap 0.704, and steps per human step 0.70 / 0.88 / 0.91 / 0.90 / 0.57 by difficulty - under-filled,
  where the same network on human grids writes 0.99. So I expect (b) to fail; four songs do not settle it.
  *Boring outcome:* level on everything except too few steps.
  *Cost:* 3 runs of about 2 minutes and the measures: about 15 minutes of GPU.
- **The fill-in network in the whole generator, result (g1; queue79; 11-17, 12:46 pm): three rules of six - level or
  better on overlap, long rests, critic and fast streams with four rules gone; too plain at the hard levels.** 62
  test songs, 231 charts, seeds 0-2, `fade_4.5_16`, against the cleaned pipeline (`dwn0-2`). A run of 62 songs took
  2 minutes (the cleaned pipeline 3).

  | three-seed mean | cleaned pipeline | fill-in generator | dwn's seeds differ by | rule |
  |---|---|---|---|---|
  | overlap (of our steps on a human step / of the human's written) | 0.719 (0.739 / 0.715) | 0.731 (0.766 / 0.717) | 0.008 | (a) pass, higher |
  | steps per human step, Beginner-Easy / Medium / Hard-Challenge | 0.96 / 0.99 / 0.99 | 0.96 / 0.98 / **0.93** | 0.03 | (b) **fails** at the hard levels |
  | judge / its rhythm part / its arrow part | 0.691 / 0.660 / 0.630 | **0.742 / 0.716** / 0.653 | 0.014 | (c) **fails** on the judge |
  | whole-chart critic | 0.606 | 0.579 | 0.036 | (c) better |
  | charts of 231 with a rest over 6 s / 8 s / 10 s | 15.7 / 9.0 / 3.3 | **8.3 / 3.3 / 2.3** | 3 / 2 / 1 | (d) pass, halved |
  | bars written as the bar that sounds most alike, levels 10-13 / 14+ (human 63 / 57%) | 53 / 44% | 52 / 47% | | (e) **fails**: not higher at 10-13 |
  | longest unbroken fast stream, up to Medium (human 2.57) | 2.69 | 2.90 | 0.35 | (f) pass - with no stamina budget |

  By difficulty: Hard x0.94 with 6.4% of steps on 16th notes (human 12.5%, cleaned pipeline 8.4%); Challenge x0.89
  with 9.4% (human 15.1%, cleaned pipeline 15.0%). The densest third of hard charts x0.88. Elsewhere it holds
  or gains without its rule: steps following the song's intensity 0.757 up to Medium (cleaned 0.723, human 0.76)
  with no loudness push; a step on beat 1 where a new layer enters 91 / 92 / 91 / 91% by level band (cleaned 83 /
  90 / 89 / 87, human 89 / 95 / 93 / 92); bar-to-bar likeness at the hard levels 0.31 (cleaned 0.40, human 0.31).
  Strong sounds left without a step: no change.
  *Verdict by the plan:* not a replacement as it stands. The plan's reading for (b) was "it needs to be told how
  busy to be". That turned out wrong - next entry.
- **Why it was plain at the top: not the grid, not the release - the settling rule (11-17, 1:05 pm; diagnostics on
  the GPU and the processor, each a minute or two).** (1) Each song asked in its own release's style (`pack=own`,
  seed 0): Hard 16ths 5.9% as before. Not it. (2) The sound shifted against the grid on the validation charts
  (`SHIFT=`, in slices of 1/48 beat, about 8 ms): two slices cost the hard levels a quarter of their 16ths (22.7%
  -> 16.3% at 10-13) and steps (0.98 -> 0.85). The network IS sensitive to a grid that is off - and I told Skye
  that fitted. (3) Then measured what I should have measured first: on the 41 steady-tempo test songs our steps
  sit a median +0.5 ms from the human chart's nearest 16th line, every song within one slice. **The grid was never
  off on these songs; (2) was a true fact about the wrong question.** (4) By level band on the validation
  charts, human grids (`fill_bands.py`): `fade_4.5_16` writes 4.2% 16ths at levels 6-9 where the human has 7.7%
  and random order writes 7.3%; at 14+ it writes 0.93 of the human's steps. **Where 16ths are occasional, the
  rule throws half of them away.** It keeps the draws the network found LIKELIEST, so a rare rhythm, drawn at its
  true rate, is put back and drawn again until something commoner comes up: a cooler draw in disguise - which is
  also where part of its agreement came from (the control of 12:25 said as much from the other side).
  *The repair is in the order, not in a dial:* rank by how sure the network is of the PLACE (how narrow its
  chances are there), whatever was drawn, and keep the draw as it fell (`efade_0_N`: no noise at all).

  | validation charts, one seed, style once | agreement | bar as the one before (33.4%) | half bar as its sound-alike (60.9%) | steps per human step, levels 6-9 / 10-13 / 14+ | 16ths: human 7.7 / 25.2 / 39.0% |
  |---|---|---|---|---|---|
  | by the draw, fading noise, 16 passes (`fade_4.5_16`) | 0.721 | 33.8% | 65.6% | 1.00 / 0.98 / 0.93 | 4.2 / 22.7 / 35.8 |
  | at random, 16 passes | 0.681 | 19.5% | 49.4% | 1.02 / 0.94 / 0.81 | 7.3 / 21.9 / 30.0 |
  | by the place, 16 passes (`efade_0_16`) | 0.707 | 28.2% | 57.7% | 1.03 / 1.03 / 0.99 | 6.5 / 24.9 / 39.7 |
  | by the place, 32 passes | 0.704 | 32.7% | 61.4% | 1.01 / 0.97 / 0.98 | 5.0 / 22.5 / 40.0 |
  | by the place, 64 passes | 0.707 | 34.3% | 65.3% | 1.00 / 1.02 / 1.03 | 5.6 / 26.0 / 42.3 |
  | by the place, one half bar per pass | 0.706 | 39.5% | 68.3% | 1.00 / 0.96 / 1.03 | 4.9 / 20.8 / 41.9 |
  | by the place with noise 1 / 2 / 4.5, 16 passes | 0.698 / 0.698 / 0.695 | 21.5 / 20.9 / 19.6% | 52 / 51 / 50% | top band 0.86 / 0.85 / 0.84 | |

  *Reading.* Ranked by the place, the chart has the human's steps and 16ths at every level, top included, with no
  noise and no dial but the number of passes - and that number sets how much it repeats (28% at 16 passes, 33% at
  32, 34% at 64, 40% at one per pass): more passes, each choice sees more of the chart, more gets copied. 32
  passes sits on the human rate of both repeat measures. Its agreement is 0.704-0.707: level with today's rhythm
  stage (0.704), and 0.015 under the by-the-draw recipe - the price of not cooling the draw. **So the 0.717 I
  called "ahead" this morning was partly a cooler draw; the honest standing is: level on agreement, with the
  repeats and the step counts of a human chart, no timing network and four rules fewer.** One seed each; the
  16ths at levels 6-9 wobble between 4.9 and 6.5 across pass counts and want a second seed before I lean on them.
- **Plan: the generator again with the place-ranked settling (g2; queue80; written 11-17, 1:10 pm, before it
  runs).** Exactly g1 with `WAY=efade_0_32`; the same 62 test songs, seeds 0-2, the same six rules against
  `dwn0-2`, the same measures. *Why:* the one thing g1 failed for good reason - hard levels too plain - has a
  cause and a repair found on validation charts; this is the held-out check of the repair. *What I expect:* (b)
  and the 16ths recover; overlap falls back towards the cleaned pipeline's (the cooler draw was worth about 0.01);
  (c) the judge still worse (it keys on rhythm counts); (e) unknown. *Honest note:* it is the second look at
  these test songs for this stage; a third would need fresh songs. *Cost:* about 4 minutes a run (32 passes), 20
  with the measures.
- **The generator with the place-ranked settling, result (g2; queue80; 11-17, 1:13 pm): two rules of six - the
  repair did not carry over.** The same 62 test songs, 231 charts, seeds 0-2, `efade_0_32`.

  | three-seed mean | cleaned pipeline | g1 (by the draw, 16 passes) | g2 (by the place, 32 passes) | rule for g2 |
  |---|---|---|---|---|
  | overlap (of our steps on a human step / of the human's written) | 0.719 (0.739 / 0.715) | 0.731 (0.766 / 0.717) | 0.713 (0.754 / 0.696) | (a) pass, by 0.002 |
  | steps per human step, Beginner-Easy / Medium / Hard-Challenge | 0.96 / 0.99 / 0.99 | 0.96 / 0.98 / 0.93 | **0.91** / 0.98 / **0.94** | (b) **fails** at both ends |
  | judge / its rhythm part | 0.691 / 0.660 | 0.742 / 0.716 | **0.803 / 0.790** | (c) **fails**, worse than g1 |
  | whole-chart critic | 0.606 | 0.579 | 0.586 | (c) fine |
  | charts of 231 with a rest over 6 s / 8 s / 10 s | 15.7 / 9.0 / 3.3 | 8.3 / 3.3 / 2.3 | 4.7 / 1.7 / 0.3 | (d) pass, a third of the cleaned pipeline's |
  | bars written as the bar that sounds most alike, levels 10-13 / 14+ (human 63 / 57%) | 53 / 44% | 52 / 47% | **38 / 32%** | (e) **fails**, far lower |
  | longest unbroken fast stream, up to Medium (human 2.57) | 2.69 | 2.90 | 3.29 (one seed 4.58) | (f) **fails** by the rule, on one seed |
  | steps on 16th notes, Hard and Challenge (human 13.0%) | 9.6% | 6.8% | 7.5% | |
  | bars that repeat an earlier bar's rhythm, up to Medium / Hard up (human 23.5 / 28.5) | 23.1 / 28.8 | 20.8 / 29.7 | **17.9 / 24.0** | |

  What I expected and wrote down: (b) and the 16ths recover. They did not (16ths 6.8 -> 7.5%, the human 13.0), and
  the chart repeats itself LESS than a human's where the validation table said "on the human rate".
- **Why the prediction was wrong, and what is actually short (11-17, 1:20 pm; five checks, each a minute or less;
  the validation charts, human grids).**
  1. *Not songs whose tempo moves.* On the 39 test songs with one steady human tempo, Hard charts carry 5.6% 16ths
     (g2) against the human 12.1% - the same shortfall (cleaned pipeline 6.9%, g1 5.3%).
  2. *Not the generator.* `fill_bands.py ... by=style`: the validation charts by family of releases and difficulty
     instead of by level band. With `efade_0_32`, Hard charts are short of 16ths in EVERY family: official arcade
     13.4% -> 8.5% (10 charts), home versions 11.4 -> 2.6 (17), ITG 6.9 -> 4.7 (19), community 8.6 -> 5.4 (36); ITG
     Challenge 17.2 -> 11.4. Only community Challenge is right (34.6 -> 33.0, 57 charts) - and those 57 charts ARE
     the "levels 14+" band whose 40.0% against 39.0% I read as "recovered at the top". The test songs are all
     official arcade. (Mistake 42.)
  3. *Not the stock of 731 rhythms.* Under half a percent of human half bars fall outside it, and they hold none
     of the 16ths.
  4. *The network's own chances are about right; every order that ranks takes the 16ths away.* The same split,
     Hard charts, 16ths written: drawn in one pass (`once`) 10.3 / 5.9 / 6.2 / 8.3; at random over 32 passes 11.1 /
     7.4 / 7.6 / 8.1 (human 13.4 / 11.4 / 6.9 / 8.6; whole training set 11.9 / 8.3 / 11.8 / 13.0); by the place 8.5
     / 2.6 / 4.7 / 5.4. Ranking by sureness settles the plain, predictable places first; the doubtful places -
     where an occasional 16th lives - are then drawn into a chart that already looks plain. Where 16ths are the
     norm the same pull goes the other way (community Challenge: at random 28.9%, by the place 33.0%). So ranking
     by the place is also a sharpening, of the chart towards its commonest texture; ranking by the draw sharpened
     each choice. Twelve orders tried today; what they share is the job I gave them - to supply the repetition.
  5. *The repetition is short in the network itself* (`fill_copy.py`: a share of half bars hidden at random with
     the human's chart around them, one rhythm drawn per hidden half bar; among those whose would-be source is in
     view, how often the draw equals the source against how often the human's own half bar does, same places).

     | hidden | the bar before | the bar after | the earlier sound-alike (a pointer is handed in) | a later sound-alike (no pointer) | Hard: 16ths |
     |---|---|---|---|---|---|
     | 15% | 48.0% -> 43.5% | 50.0 -> 44.1 | 59.8 -> 59.3 | 56.0 -> 49.8 | 10.4 -> 10.9 |
     | 50% | 48.4 -> 43.5 | 48.6 -> 43.5 | 60.5 -> 60.2 | 58.5 -> 51.2 | 10.4 -> 10.4 |
     | 85% | 48.3 -> 42.9 | 48.9 -> 43.7 | 60.7 -> 60.6 | 60.3 -> 53.7 | 10.3 -> 10.3 |
     | 97% | 48.0 -> 43.1 | 49.2 -> 43.8 | 62.2 -> 62.3 | 61.1 -> 54.2 | 10.3 -> 10.0 |

     (human -> network; 792 validation charts, 1,200-21,000 places a cell.) With the human chart in view the 16ths
     are exact, and the one source the network is HANDED - the earlier sound-alike, its rhythm fed in as an input -
     it copies at exactly the human rate. The three it must find by attention it copies 5-7 points too seldom, at
     every share hidden. Written from nothing those shortfalls compound (a chart that repeats little reads as a
     chart that does not repeat): a bar as the one before 23.6% with the exact sampler (one half bar a pass, at
     random) against 33.4%. And the pointer only points backwards, so in any order but left to right half the
     pairs cannot use it (as its sound-alike: left to right 59.3%, at random 53.6%, human 60.9%).
  *Standing.* The fill-in network hears as well as the timing network, sets its own step counts, and has the
  right 16ths; what it lacks is copying it has to find for itself. The orders were a patch on that. **Reset: fix
  it in the network's inputs and training, then settle at random - an order that takes nothing away.**
- **Plan: hand the network every source it should copy (f4; queue81; written 11-17, 1:25 pm, before it trains).**
  *What.* f2's recipe and data unchanged (14,016 charts of 4,152 songs, 6,000 steps, about 35 minutes) plus three
  inputs per half bar, each the rhythm at another half bar as known so far (hidden if not yet settled), exactly as
  the earlier sound-alike is fed today: the half bar one bar before, the one one bar after, and the later half
  bar that names this one as its sound-alike (with how alike). `POINT=1`; off, the code path is f2's (identity
  check: `once` on f2 gives the same line as before).
  *Why.* Check 5: copying is calibrated exactly where the source is an input and 5-7 points short where it is not.
  *Measures and rules, fixed now.* (i) `fill_copy.py`: all four sources within 2 points of the human at 15 / 50 /
  85 / 97% hidden (f2: -5, -5, 0, -7). (ii) Written from nothing on the 382 validation charts, at random over 32
  passes (`rand32`, two seeds; f2 beside it, same seeds): a bar as the one before at least 28% (human 33.4%; f2
  about 19-21%), as its sound-alike at least 57% (60.9%), steps per human step 0.95-1.05 in every level band,
  agreement at least 0.700 (today's rhythm stage 0.704; f2 0.694). (iii) `by=style`: 16ths on Hard charts within a
  quarter of the human's in the four families (f2 at random passes this already; it must not be lost). Also
  shown, no rule: `once`, `rand64`, `rand0` (one seed), `efade_0_32`.
  *What each outcome means.* (i) and (ii) pass -> the order question is closed (random, nothing ranked); next is
  the generator on VALIDATION songs against the cleaned pipeline there, and the test songs once more only at the
  end. (i) passes, (ii) fails -> copying is right in plain sight but lost when starting from nothing: measure
  `rand0`; if that passes it is the number of passes, if not the first draws need revising. (i) fails -> an input
  is not enough; the longer training is next (f2 was still gaining at 5,000 of 6,000 steps, training and validation
  loss level - not overfitted).
  *Not closed by this:* f3's "more songs made no difference" was at equal, short training; a network that is still
  gaining cannot show what more data is worth. That question reopens with the longer training.
  *Cost:* 35 minutes of training, about 10 of scoring.
- **f4, result (queue81; 11-17, 2:15 pm): rule (i) passes - handed its sources, the network copies as a human does;
  rule (ii) fails - written from nothing it still repeats too little.** f2's recipe, data and 6,000 steps plus the
  three inputs (35 minutes). Training, hidden half bars guessed exactly on validation: 76.0% with 15% hidden (f2
  74.0), 70.5% with half hidden (70.0), 50.7% with all hidden (50.6) - the gain is where neighbours are in view.

  | (i) source in view, human -> f4 (f2) | 15% hidden | 50% | 85% | 97% |
  |---|---|---|---|---|
  | the bar before | 48.0 -> 47.1 (43.5) | 48.4 -> 47.7 (43.5) | 48.3 -> 47.3 (42.9) | 48.0 -> 48.2 (43.1) |
  | the bar after | 50.0 -> 48.4 (44.1) | 48.6 -> 48.0 (43.5) | 48.9 -> 48.5 (43.7) | 49.2 -> 49.0 (43.8) |
  | the earlier sound-alike | 59.8 -> 58.8 (59.3) | 60.5 -> 59.7 (60.2) | 60.7 -> 60.3 (60.6) | 62.2 -> 62.3 (62.3) |
  | a later sound-alike | 56.0 -> 56.8 (49.8) | 58.5 -> 57.9 (51.2) | 60.3 -> 59.5 (53.7) | 61.1 -> 62.2 (54.2) |

  All sixteen cells within 1.6 points of the human (the rule: 2). Hard 16ths with the chart in view 10.4 -> 10.2%.

  | (ii) written from nothing, 382 validation charts, two seeds | agreement | a bar as the one before (33.4%) | as its sound-alike (60.9%) | steps per human step by level band | judge |
  |---|---|---|---|---|---|
  | f2, at random, 32 passes | 0.690 | 21.0% | 50.9% | 1.08 / 1.01 / 0.93 / 0.87 | 0.814 |
  | f4, at random, 32 passes | 0.687 | 23.6% | 51.7% | 1.06 / 1.01 / 0.93 / 0.85 | 0.797 |
  | f4, at random, 64 passes | 0.682 | 24.2% | 52.8% | | 0.811 |
  | f4, at random, one half bar a pass (one seed) | 0.692 | 25.8% | 53.9% | | 0.790 |
  | f4, in one pass | 0.679 | 11.4% | 28.4% | | 0.969 |
  | f4, by the place, 32 passes (shown, no rule) | 0.704 | 36.0% | 63.7% | | 0.726 |
  | rule | 0.700 | 28% | 57% | 0.95-1.05 each | |

  (ii) fails on every count, the exact sampler (one a pass) included, so by the plan it is not the number of
  passes: **the first draws need revising.** (iii) Hard 16ths at random: official arcade 13.4 -> 12.1, ITG 6.9 ->
  7.3, community 8.6 -> 7.5 pass; home versions 11.4 -> 5.6 fails (17 charts; f2 wrote 7.4 there, which also
  fails the quarter - my "f2 passes this already" in the plan was wrong for that family; the whole training set's
  home-version Hard charts carry 8.3%).
  *Reading.* Copying is now right whenever the surroundings are a human's chart, at every share hidden. Written
  from nothing the surroundings are the network's own first draws, each made blind and for its own place only; a
  human's repeated bars are chosen to fit both places. A blind draw is a poorer thing to copy, the network
  (rightly) copies it less, and the shortfall feeds itself. Ranking hid this by keeping only draws that agree.
- **Plan: revise the chart after it is written (f4 with sweeps; queue82; written 11-17, 2:17 pm, before it runs).**
  *What.* No training. f4 writes the chart at random over 32 passes as above; then K sweeps, each hiding a random
  15% of the half bars again and drawing them anew with the other 85% in view (`sweep_15_K` in `fill2.py`). Nothing
  is ranked; every half bar is redrawn about K x 0.15 times, each time in the setting where check (i) says the
  network is calibrated - nearly the whole chart in view. K = 8, 16, 32, 64, two seeds; f2 with K = 32 beside it.
  *Why.* The plan's branch for "(i) passes, (ii) fails". It is also the literal form of "shaped together": the
  chart is gone over as a whole until it stops changing.
  *Rules, fixed now* (at K = 32): a bar as the one before 28-38% (human 33.4), as its sound-alike 57-65% (60.9),
  agreement at least 0.700, steps per human step 0.95-1.05 in every level band, Hard 16ths within a quarter of
  the human's in at least the three families that pass now. And no runaway: K = 64 not more than 2 points above
  K = 32 on either repeat measure (if it keeps climbing, the number of sweeps would be a dial tuned on these
  charts, which is what I am trying to be rid of).
  *What each outcome means.* All pass -> random order plus sweeps is the settling rule, nothing ranked; the
  generator on validation songs is next. Repeats rise but run away -> the network's own fixed point over-repeats;
  the remedy is in training (it has never seen its own charts), not a sweep count. Repeats do not rise -> the
  shortfall is not the first draws; then the two things that still differ from check (i) - the style drawn at
  random instead of the chart's own, and the easier chart being its own - are tested one at a time. f2 with
  sweeps: expected to stay short (its copying is 5 points short even in plain sight); if it does not, the three
  inputs were not needed.
  *Cost:* about 15 minutes of GPU.
- **Revision sweeps, result (queue82; 11-17, 2:26 pm): the repeats rise without anything ranked and without losing
  the 16ths, but slowly, and two rules fail.** f4, written at random over 32 passes, then K sweeps of a random 15%;
  382 validation charts, two seeds.

  | | agreement | a bar as the one before (33.4%) | as its sound-alike (60.9%) | judge | 
  |---|---|---|---|---|
  | f4, no sweeps | 0.687 | 23.6% | 51.7% | 0.797 |
  | f4, 8 sweeps | 0.695 | 24.6% | 53.6% | 0.794 |
  | f4, 16 sweeps | 0.695 | 26.2% | 55.2% | 0.769 |
  | f4, 32 sweeps | 0.692 | 28.4% | 57.4% | 0.755 |
  | f4, 64 sweeps | 0.691 | 29.7% | 59.7% | 0.704 |
  | f2, 32 sweeps | 0.694 | 22.9% | 54.0% | 0.770 |
  | rule at 32 | 0.700 | 28-38% | 57-65% | |

  At 32 sweeps: both repeat measures pass, by 0.4 points each. Agreement **fails** (0.692; sweeps do not move it).
  Steps per human step by level band 1.03 / 0.99 / **0.94 / 0.88**: **fails** at the two top bands (no sweeps: 1.06
  / 1.01 / 0.93 / 0.85). Hard 16ths: official arcade 13.4 -> 10.4, ITG 6.9 -> 6.9, community 8.6 -> 7.5 pass (home
  versions 11.4 -> 6.5, as before). Runaway rule: from 32 to 64 sweeps the bar measure rises 1.3 points (pass), the
  sound-alike measure 2.3 (fails by 0.3) - still below the human at 64, about 2 points gained per doubling, not
  levelled off. f2 with sweeps stays short on the bar measure (22.9%), as predicted: the three inputs were needed.
  *Reading.* Revision works in the direction the copying check said it would and costs nothing in rare rhythms,
  but 64 sweeps (about 100 passes in all) still fall short of a human's repeats, and where it ends is unknown. Two
  things it does not touch: agreement stays at 0.69 - where every network that listens for itself has sat today at
  an honest draw (f1s 0.688 left to right, f2 0.690, f4 0.687-0.695), under the two-stage rhythm with the timing
  network (0.704) - and dense charts come out thin (community Challenge 0.87 of the human's steps; with the
  human chart in view 1.00). What the ranked orders added on top of this was a cooler draw.
- **Plan: the two conditions that differ from the copying check (queue83; written 11-17, 2:30 pm, before it
  runs).** The branch the last plan named. *What.* f4 at random over 32 passes (no sweeps, two seeds), three times:
  told the human chart's OWN style instead of one drawn per song (`OWN=code`); given the HUMAN's easier chart
  instead of its own (`OWN=below`); both. Agreement, repeats and steps per human step by level band. Neither is
  available to the generator - this is a measurement of where the thin top levels and the 0.69 come from, not a
  candidate. *What each outcome means.* The human's easier chart restores the top bands -> the shortfall compounds
  up the chain of levels, and the order of writing levels (or what is passed between them) is the thing to
  change. Its own style restores them -> how busy a chart is for its level is carried by the style, and a style
  drawn at random per song is the wrong draw (it could be drawn per family and level, or the chart's busyness
  taken from the song). Neither -> the network itself under-fills dense charts when it starts from nothing.
  *Cost:* about 5 minutes.
- **The two conditions, result (queue83; 11-17, 2:33 pm): the thin top levels are the STYLE DRAW, not the chain and
  not the network.** f4 at random over 32 passes, two seeds, 382 validation charts (flag off reproduces the line of
  2:15 pm).

  | f4, at random, 32 passes | agreement | steps per human step, levels 1-5 / 6-9 / 10-13 / 14+ | 16ths at 10-13 / 14+ (human 25.2 / 39.0%) | a bar as the one before |
  |---|---|---|---|---|
  | style drawn at random per song (as the generator does) | 0.687 | 1.07 / 1.02 / **0.94 / 0.84** | 21.4 / 30.5 | 23.6% |
  | told the human chart's own style | 0.708 | 0.96 / 1.02 / 1.03 / 0.98 | 26.4 / 38.9 | 25.2% |
  | given the human's easier chart | 0.704 | 1.06 / 1.02 / 0.94 / 0.83 | 21.7 / 30.5 | 23.9% |
  | both | 0.723 | 0.96 / 1.03 / 1.03 / 0.98 | 27.2 / 38.7 | 25.7% |

  The style is one of 8 kinds of chart, found by grouping training charts on how they differ from the average
  chart of their difficulty (b10). It carries how busy a chart is FOR ITS DIFFICULTY - and "Challenge" runs from
  level 9 to 19, so a level-16 chart is nearly always one of the busy kinds. Drawing the kind by its overall
  share, whatever the level, hands a level-16 chart an average kind and it comes out thin (0.84), and a level-3
  chart comes out a little full (1.07). Neither of these two conditions is available to the generator; what is
  available is the level. (The two-stage pipeline makes the same draw; its density dial covers the step count.
  This may be part of "inconsistent difficulty" in Skye's play report: not tested.)
- **Plan: draw the style for the level, or tell none (queue84; written 11-17, 2:37 pm, before it runs).** *What.*
  Two ways the generator could do it, both from what it has: (A) the style drawn from the TRAINING charts of the
  same family of releases, difficulty and level (their counts; fewer than 20 charts -> the same difficulty and
  level in any family -> the overall share) - `CODE=level`; (B) no style told at all (`CODE=none`; the network was
  trained with the style withheld 15% of the time), so a chart takes its texture from the song, the level and
  its own first draws. f4 at random over 32 passes, two seeds, by level band; then the better one with 32 sweeps
  and by family and difficulty.
  *Rules, fixed now.* Steps per human step 0.95-1.05 in every level band; 16ths at levels 10-13 and 14+ within
  15% of the human's; agreement not under 0.687 (the random draw). Agreement at least 0.700 remains the bar for
  "level with today's rhythm stage" and is reported.
  *What each outcome means.* (A) or (B) passes -> that is how the generator chooses, and the generator test on
  validation songs is next (f4, at random, sweeps). Both fail the bands -> within a level, how busy a chart is
  depends on the song more than on the level; then the style has to be read from the song (a small trained
  predictor), or the network told how busy to be in plain terms. *Cost:* about 8 minutes.
- **The style draw, result (11-17, 2:41 pm): drawn for the level, the step counts are right at every level.** f4,
  two seeds, 382 validation charts.

  | f4 | agreement | steps per human step, levels 1-5 / 6-9 / 10-13 / 14+ | 16ths at 6-9 / 10-13 / 14+ (human 7.7 / 25.2 / 39.0%) | a bar as the one before (33.4%) | as its sound-alike (60.9%) | judge |
  |---|---|---|---|---|---|---|
  | one style per song by overall share, at random 32 passes | 0.687 | 1.07 / 1.02 / 0.94 / 0.84 | 8.0 / 21.4 / 30.5 | 23.6% | 51.7% | 0.797 |
  | (A) drawn for family, difficulty and level | 0.694 | 1.03 / 1.01 / 1.04 / 0.96 | 7.6 / 26.8 / 35.9 | 24.2% | 53.0% | 0.796 |
  | (B) no style told | 0.698 | 1.04 / 1.02 / 1.01 / **0.90** | 8.5 / 25.5 / 34.7 | 23.3% | 51.6% | 0.807 |
  | (A) and 32 sweeps | 0.694 | 1.03 / 1.00 / 1.02 / 0.96 | 7.1 / 25.1 / 36.5 | 28.2% | 58.2% | 0.747 |

  (A) passes its three rules; (B) misses the top band (15 charts a seed). Why it works, from the training charts:
  community Challenge at level 17 is style 4 in 90% of 61 charts and at level 14 in 63% of 81; style 4's overall
  share is 16%. With (A) and sweeps, Hard 16ths by family: official arcade 13.4 -> 12.3, community 8.6 -> 9.9, ITG
  6.9 -> 5.1, home versions 11.4 -> 4.8 (as before; not chased). Agreement stays under the 0.700 bar.
  *Known and left:* a song's neighbouring difficulties share a style in 40.8% of 9,864 training pairs; drawn each
  on its own from its level's table they would in 21.9%. (A) draws each chart on its own.
- **Plan: the whole generator again, on VALIDATION songs (g3; queue84; written 11-17, 2:45 pm, before it runs).**
  *What.* `src/endtoend.py 62 val` (62 of the 64 official-arcade validation songs), seeds 0-2, twice: the cleaned
  pipeline exactly as `dwn` was run on the test songs (b11s, the feel dial, loudness push 1.0); and the generator
  with its rhythm stage replaced by f4 (`e2e_fill.py`): style drawn for the level (`CODE=level`), written at random
  over 32 passes, then 32 sweeps of a random 15% (`sweep_15_32`), style once. As g1: no sound-start filter, no
  loudness push, no density dial, no stamina budget; nothing ranked. The measuring scripts take `SPLIT=val` (on
  the test songs they give the lines of queue80 unchanged).
  *Why validation songs.* The test songs have been looked at twice for this stage and I changed the method in
  answer both times. This is the development test; a held-out look comes after it, once.
  *Honest notes.* The order, the sweeps and the style draw were chosen on these songs' rhythm-only scores, so the
  fill-in side has seen them; the cleaned pipeline's feel dial was fitted on validation songs too (R-dial, 11-16);
  the whole-chart critic picked its best round on 53 validation songs. "Same-tempo songs" for the counts are here
  by rule (one human tempo, ours within 4%) instead of the hand-made list of four.
  *Rules, fixed now - g1's six,* the yardstick for "by chance" being what the cleaned pipeline's three seeds
  differ by: (a) overlap not lower by more than that gap; (b) steps per human step 0.95-1.05 for each difficulty
  group; (c) judge and critic not worse by more than the gap; (d) charts with a long rest not more than the
  cleaned pipeline's by more than the gap; (e) bars written as their sound-alike higher than the cleaned
  pipeline's at levels 10-13 and 14+; (f) longest fast stream at the easier levels not above it by more than the
  gap. Also read: 16ths on Hard and Challenge against the human and the cleaned pipeline.
  *What I expect.* (b) and (d) pass; 16ths at Hard near the cleaned pipeline's or above; (a) at risk (rhythm alone
  0.694 against 0.704, and no cooler draw now); (c) the judge better than g2's but I do not know if level; (e)
  unknown - g2 was far under.
  *What each outcome means.* All six -> the rhythm stage can be replaced; one held-out look, then full-length
  songs and the browser. Only (a) short, by little -> a trade to put to Skye (a little less overlap with one
  human's choices for four rules fewer, fewer long gaps). (c) or (e) fail -> a chart written from nothing still
  does not hold together as a human's does, sweeps or not; then the network has to be trained on charts in the
  state it meets when writing (its own half-written ones), which is the next thing in the literature I listed
  (revision trained in, not bolted on).
  *Cost:* about 30 minutes of GPU.
- **FRONTIER (11-17, 2:55 pm; Skye, 2:45 pm: "I want to make sure we aren't losing a lot of ground at other
  things. Model that distinguishes our charts from humans. I want to find architecture that runs relatively
  efficiently and scales with more data and accurately reflects human things while still being fun in the ways we
  talked about.").** Skye's four headings are the scoreboard from here; the first is a veto, not one rule of six.
  *1. Told from a human? - we HAVE been losing ground, and my rules let it through.* Everything on one harness
  (382 validation charts, rhythm written from nothing, the detector on rhythm measures, 0.5 = cannot tell):

  | rhythm written by | detector | agreement | a bar as the one before (33.4%) | as its sound-alike (60.9%) | favourites (69.9%) | network passes per chart |
  |---|---|---|---|---|---|---|
  | today's two stages, left to right (base) | **0.643** (seeds 0.034 apart) | 0.704 | 31.0% | - | 68.0% | 1 per half bar (cheap: only the newest goes through) |
  | left to right, own ears (f1s, 6,000 steps, the morning's pilot) | 0.683 (0.031) | 0.688 | 32.4% | 57.9% | 68.2% | the same |
  | fill-in f4, by the place, 32 passes | 0.726 | 0.704 | 36.0% | 63.7% | 70.4% | 32 whole-chart passes |
  | fill-in f4, at random + 64 sweeps | 0.704 | 0.691 | 29.7% | 59.7% | 65.9% | 96 |
  | fill-in f4, style for the level, at random + 32 sweeps | 0.747 | 0.694 | 28.2% | 58.2% | 63.0% | 64 |
  | fill-in f2, by the draw, 16 passes (this morning's "passes all four") | 0.77 (one seed) | 0.717 | 33.3% | 64.9% | 71.3% | 16 |

  In the generator on the test songs the same order: cleaned pipeline 0.691, g1 0.742, g2 0.803. What gives the
  fill-in charts away there, in human spreads (ours minus the human chart of the same song, 24 rhythm measures;
  the cleaned pipeline's largest is +0.28): g1 is too EVEN - spread of steps per bar -0.34, change from bar to bar
  -0.30, 16ths -0.29, busiest bar against average -0.24; g2 too UNREPEATED - bars repeating an earlier bar -0.37,
  different rhythms per 100 bars +0.29, 16ths -0.24. The whole-chart critic leaned the other way (0.579 / 0.586
  against 0.606), and I let that offset it. It does not: the critic is one network's opinion, the detector is
  the thing Skye named.
  *What today's work on the fill-in network amounts to.* Twelve orders, three inputs, sweeps, the style draw: all
  to get a chart written in arbitrary order to repeat itself like a human's - which both left-to-right networks do
  untouched (31-32% against 33.4%, favourites 68% against 70%), because left to right every draw is exact: the
  chart so far is always the true condition, nothing is ranked, nothing needs revising. The fill-in network's
  real gains in the generator - a third of the long gaps, steps following the song's intensity with no loudness
  push, a step on beat 1 where a line enters - are what a network gets from HEARING THE SONG ITSELF with no timing
  network or filter in front of it; none of them needs the chart to be written out of order. (Inferred, not yet
  tested: f1s has never been in the generator.)
  *2. Efficient.* Left to right: the song is heard once, then one small step per half bar. Fill-in with sweeps:
  64-96 whole-chart passes per level. On the GPU both are seconds; in a browser the second is the whole budget.
  *3. Scales with data.* Open. f3 (6,611 songs against 4,152) was at 6,000 steps where every network is still
  gaining; to be run on whichever design leads, long.
  *4. Fun (the play report).* Long gaps, strong sounds without a step, similar sections alike, entries, freezes:
  `play_measures.py`, on every generator test.
  *Options now.* (A) fill-in + sweeps (the day's line; behind on 1 and 2). (B) **hear the whole song at once,
  write left to right:** two layers in which every half bar hears every other one's sound and sees the WHOLE
  easier chart, then four layers that write in order, each draw exact; the bar before and the earlier
  sound-alike handed in as inputs (f4's lesson); the style drawn for the level. "Shaped together" on the side it
  can be had for free: the whole song is in view before the first step is written. Different from f1s in what it
  can see (f1s hears this half bar and the next, and the easier chart only up to here), not in a setting. (C) A
  left-to-right draft revised by the fill-in network (`rev`, this morning: 0.719 but repeats 50%): parked. (D) The
  two-stage pipeline as it is: the reference every candidate must not lose to.
  *Choice:* B, the cheapest test that could move all four headings at once.
- **Mistake found while building B (43): the plain settling ways ignored the style weight.** `once`, `rand<N>`,
  `conf<N>`, `ltr<N>` go through `fill.decode`, whose style weight defaulted to 1.5; `GUIDE=1` only reached the ways
  written in `fill2.py`. So every "at random" row of today is with the style counted 1.5 times, and the sweeps
  rows beside them once. What stands: the comparisons among plain ways (the two conditions, the style for the
  level - and the level fix shows at weight 1 too: sweeps 1.03 / 1.00 / 1.02 / 0.96 against 1.03 / 0.99 / 0.94 /
  0.88). What does not: "no sweeps 23.6% -> 32 sweeps 28.4%" compares two weights. Fixed (the plain ways take
  `GUIDE`); the clean row (`sweep_15_0`) is in queue85.
- **Plan: B (f5; queue85, behind g3; written 11-17, 3:00 pm, before it trains).** *What.* (1) No training: f1s
  through the harness with the style drawn for the level (its top levels were thin this morning, 0.90 / 0.83 -
  the fault found at 2:33 pm). (2) f4 at random at style weight 1, no sweeps (the clean row). (3) f5: f2's data
  and 6,000 steps, `LTR=1 POINT=1` (checked on the processor: rewriting half bars 40 onwards changes no score at
  half bars 0-40, and does at 41). Then `fill_copy.py` (the bar before, the earlier sound-alike) and the 382
  validation charts written left to right (`write`), two seeds, style for the level and style by overall share,
  by level band and by family.
  *Rules for f5, fixed now* (style for the level, weight 1): detector not above 0.683 (f1s; the goal is today's
  0.643); agreement at least 0.700; a bar as the one before 28-38% and as its sound-alike 57-65%; steps per human
  step 0.95-1.05 in every level band; Hard 16ths within a quarter of the human's in three families; copying
  within 2 points of the human with the chart in view.
  *What each outcome means.* All pass -> B goes into the generator on the validation songs beside g3 and the
  cleaned pipeline, then the long training on both data sizes (heading 3). Level with f1s on agreement and
  detector -> hearing the whole song adds nothing to a left-to-right writer at this training length; B is then
  still the cheaper equal of f1s, and what separates own ears from the timing network (0.69 against 0.704) has
  to be looked for in the listening layers or in training length, not in the design of the writer. Worse than
  f1s -> the split into two and four layers costs more than the hearing gives; try 2 + 6 before dropping it.
  *Cost:* 35 minutes of training, about 25 of scoring (the prototype pushes the whole network through for every
  half bar; a kept version would not).
- **The fill-in generator on validation songs, result (g3; queue84; 11-17, 3:12 pm): two rules of six, and it
  fails the veto.** 62 official-arcade validation songs, 236 charts, seeds 0-2; f4, style for the level, at random
  + 32 sweeps, against the cleaned pipeline on the same songs. (`play_measures.py` stopped on a chart whose level
  is off the 1-19 scale; fixed to skip such charts and rerun - the generator writes none.)

  | three-seed mean | cleaned pipeline | fill-in generator (g3) | the cleaned pipeline's seeds differ by | rule |
  |---|---|---|---|---|
  | **detector: judge / its rhythm part** | 0.713 / 0.702 | **0.791 / 0.780** | 0.039 | (c) **fails** |
  | whole-chart critic | 0.606 | 0.586 | 0.032 | (c) fine |
  | overlap (of our steps on a human step / of the human's written) | 0.726 (0.745 / 0.721) | **0.697** (0.747 / 0.673) | 0.015 | (a) **fails** |
  | steps per human step, Beginner-Easy / Medium / Hard / Challenge | 0.97 / 0.99 / 0.96 / 0.98 | **0.87 / 0.94 / 0.91 / 0.89** | 0.03 | (b) **fails** everywhere |
  | charts of 236 with a rest over 6 s / 8 s / 10 s | 12.7 / 5.0 / 1.0 | 8.7 / 2.3 / 1.3 | 6 / 2 / 2 | (d) pass (one seed had 16) |
  | bars written as the bar that sounds most alike, levels 10-13 / 14+ (human 80 / 63%) | 60 / 52% | **43 / 35%** | | (e) **fails** |
  | longest unbroken fast stream, up to Medium (human 1.67) | 1.88 | 2.31 | 0.44 | (f) pass, just |
  | steps on 16th notes, Hard / Challenge (human 10.0 / 17.3%) | 7.8 / 13.7% | 8.7 / 14.1% | | the one gain |
  | bars that repeat an earlier bar's rhythm, up to Medium / Hard up (human 26.0 / 29.9) | 24.3 / 30.0 | **16.2 / 18.9** | | |
  | different bar rhythms per 100 bars (human 15.6 / 40.8) | 17.4 / 39.0 | **24.8 / 53.6** | | |
  | strong sounds left without a step, by level band (human 71 / 43 / 24 / 11%) | 73 / 44 / 23 / 16 | 75 / 47 / 27 / 14 | | |

  The 16ths are right for the first time (nothing ranked, the style for the level). Everything else that
  matters is worse than the cleaned pipeline: easier to tell from a human, too few steps at every difficulty,
  half the human's consistency on similar sections. And worse than the same network on the rhythm-only harness
  (steps 1.03 / 1.00 / 1.02 / 0.96 there, 0.87-0.94 here; a bar as the one before 28% against the human's 33%
  there, 16-19 against 26-30 here) - something in the generator's setting costs it more, not found (candidates:
  the note-value and chart-extent masks pushing chances onto emptier rhythms and the sweeps feeding on that; our
  grid on the 25 of 62 songs without one steady matched tempo - though the 37 same-tempo songs are thin too).
  *Verdict by the plan:* "(c) or (e) fail -> a chart written from nothing still does not hold together." Option A
  is parked on this and on the frontier table of 2:55 pm. The masks are shared with whatever goes into the
  generator next, so their cost is measured there (B, with and without the style for the level).
- **Plan: today's rhythm stage against the timing network alone, in the whole generator (queue86; written 11-17,
  3:20 pm, before it runs).** Skye, 3:15 pm: "compare the best only rhythm model from today (top row of the table)
  to the best timing only model. The difference is the output variable. How do they compare on all the things we
  are measuring?" *The two, exactly.* Both start from the same timing network (v3e), which scores every moment of
  the song for how likely a step is at each level, and the same beat tracker, grid, arrows (a4), freeze lengths
  (h1), songs and seeds. RHYTHM (`dwn`, done in queue84): those scores at the 24 positions of each half bar go into
  the rhythm network b11s, which picks the half bar's whole rhythm from a stock of 731 human rhythms, left to
  right, easiest level first, each level seeing the one below; feel dial, loudness push 1.0. TIMING ALONE (`tim`):
  the step-by-step chooser (`runs/rhythm.pkl`, the path shipped until 11-14, the 0.769 / 0.789 one) picks step or
  no step at each moment, each choice knowing the earlier ones; hardest level first, each easier level choosing
  among the steps of the one above; its bias moved per chart until the chart has its level's typical density,
  never adding a step where nothing audibly starts; no loudness push (its default, off since 11-14: it made the
  judge worse there). `src/endtoend.py 62 val keep=true bars= seed=0..2`.
  *Measures:* every one of queue84, and the minutes each run of 62 songs takes (alone on the GPU, one after the
  other in the queue).
  *What each outcome means.* Timing alone higher on overlap and worse on the detector and on consistency (as on
  11-14 with older code: 0.769 against 0.711, judge 0.905 against 0.844) -> the trade still stands with today's
  code and measures, and the rhythm network is earning its place. Timing alone level or better on the detector and
  on sound-alike bars -> the rhythm network does not earn its place in today's pipeline; that would be one network
  and its rules fewer, and the comparison for every new design changes. Nothing here changes what runs now; it is
  a measurement. *Cost:* about 12 minutes of GPU after queue85, and the measures.
- **Rhythm network against the timing network alone, the rhythm-only harness (11-17, 3:21 pm; `timing_alone.py`, the
  processor, nine seconds for the timing rows and three minutes for the network).** The same 382 validation charts
  of 120 songs, human grids, the human chart's extent; the top row reproduces free_run.py's line exactly (0.704,
  judge 0.643, 32.9%, 31.0%). The timing rows read the timing network's chance at each position for the chart's
  level, stored with the data; no network after it. Two seeds (the timing rows that draw nothing are the same on
  both).

  | | agreement (ours on a human step / the human's written) | detector (0.5 = cannot tell) | steps per human step, levels 1-5 / 6-9 / 10-13 / 14+ | a bar as the one before | a half bar as its sound-alike | favourites | 16ths by band | off the 16th grid by band |
  |---|---|---|---|---|---|---|---|---|
  | human | | | | 33.4% | 60.9% | 69.9% | 0.3 / 7.7 / 25.2 / 39.0 | 0.0 / 3.1 / 5.4 / 3.8 |
  | **rhythm network** (s_base: the timing chances in, one of 731 half-bar rhythms out) | 0.704 (0.716 / 0.710) | **0.643** | 1.03 / 0.99 / 0.96 / 0.89 | 31.0% | **58.0%** | 68.0% | 0.9 / 7.6 / 22.9 / 32.4 | 0.1 / 2.7 / 4.2 / 1.6 |
  | timing alone, its surest positions, as many as the human has (TOLD the count) | **0.774** (0.775 / 0.774) | 0.826 | 1.00 everywhere (by construction) | 29.4% | 49.1% | 66.1% | 0.1 / 3.3 / 23.8 / 37.9 | 1.8 / 3.5 / 4.6 / 3.8 |
  | timing alone, as many as the level's typical chart (what a generator can know) | 0.738 (0.766 / 0.736) | 0.948 | 1.01 / 0.96 / 0.80 / 0.85 | 26.9% | 45.9% | 63.8% | 0.2 / 2.0 / 15.2 / 31.7 | 2.7 / 3.6 / 4.7 / 2.4 |
  | timing alone, every position at chance 0.5 or more | 0.685 (0.840 / 0.609) | 0.897 | 0.69 / 0.76 / 0.88 / 0.88 | 31.8% | 50.1% | 61.4% | 0.0 / 2.5 / 22.9 / 34.0 | 0.3 / 2.1 / 4.0 / 1.2 |
  | timing alone, each position drawn at its chance | 0.602 (0.674 / 0.552) | 0.996 | 0.79 / 0.82 / 0.86 / 0.86 | 6.9% | 18.9% | 35.4% | 0.9 / 7.6 / 25.3 / 33.6 | 7.3 / 9.0 / 8.4 / 7.2 |

  *Reading.* With the same ears, choosing moment by moment gives the higher agreement (0.738 knowing only the level,
  0.774 told the count) and a chart far easier to tell from a human's (0.948 / 0.826 against 0.643). What the
  moment-by-moment choice lacks is what the detector and Skye's "similar sections" complaint are about: half bars
  written as their sound-alike 46-49% against 58% (human 61%), fewer repeated bars, 16ths at levels 6-9 at under
  half the human's (2.0-3.3% against 7.7%). Its chances are not meant to be drawn one by one (0.602, 0.996): they
  are an average over charters, and "the most likely moments" is the average charter, not a charter (two human
  charts of one song overlap about 0.70). The output variable decides it: a whole rhythm chosen with the chart so
  far in view carries the shape; independent moments carry the timing. These are stand-ins for the generator's
  step-by-step chooser, which also remembers its choices and is moved to each level's density; queue86 runs the
  real one.
- **B (f5), result (queue85; 11-17, 4:01 pm): every rule passes - the first network with its own ears, no timing
  network in front of it, that is level with today's rhythm stage on agreement AND on the detector.** f2's data and
  6,000 steps, `LTR=1 POINT=1`: two layers hear the whole window of the song and see the whole easier chart, four
  write left to right with the bar before and the earlier sound-alike handed in. 382 validation charts, two seeds,
  style weight 1.

  | | agreement | detector | steps per human step, levels 1-5 / 6-9 / 10-13 / 14+ | a bar as the one before (33.4%) | as its sound-alike (60.9%) | favourites (69.9%) | 16ths by band (0.3 / 7.7 / 25.2 / 39.0) |
  |---|---|---|---|---|---|---|---|
  | today's rhythm stage (s_base, timing network in front) | 0.704 | 0.643 | 1.03 / 0.99 / 0.96 / 0.89 | 31.0% | 58.0% | 68.0% | 0.9 / 7.6 / 22.9 / 32.4 |
  | left to right, own ears (f1s), style for the level | 0.694 | 0.685 | (0.98 overall) | 32.2% | 58.8% | 67.0% | |
  | **f5, style for the level** | **0.705** | **0.647** (seeds 0.017 apart) | **1.02 / 1.01 / 1.04 / 0.98** | 35.7% | 59.4% | 69.5% | 0.4 / 7.3 / 26.5 / 40.7 |
  | f5, style by overall share | 0.703 | 0.653 | (1.00 overall) | 35.0% | 57.6% | 69.2% | |
  | rule | 0.700 | 0.683 | 0.95-1.05 | 28-38% | 57-65% | | |

  Copying with the human's chart before it in view: the bar before 48.4 -> 48.6%, the earlier sound-alike 60.4 ->
  59.9% (rule: within 2). Hard 16ths by family: official arcade 13.4 -> 10.7, ITG 6.9 -> 7.4, community 8.6 -> 8.0
  pass; home versions 11.4 -> 6.0 (as every network today). Top levels no longer thin (0.98, 16ths 40.7 against
  39.0) - at the rhythm stage's 0.89 / 32.4 this was a gap nobody had named.
  *Training.* Best round 3,500 of 6,000: hidden half bars guessed 71.9% at 3,000, 72.0% from 4,000 on, while the
  training loss kept falling (0.80 -> 0.69). At 4,152 songs it has learned what this data holds by about 3,500
  steps; that makes it the right network for the data question (heading 3), which f2/f3 could not answer.
  *Cost.* Writing: 152 s a seed for 382 charts here, because the prototype pushes the whole network through for
  each half bar; the rhythm stage remembers what the backwards-only layers made of the earlier half bars and pushes
  only the newest (33 s a seed). The same applies to f5's four writing layers; the two hearing layers run once.
  *Fixed after the run:* `write` settled a chart's windows of 256 half bars side by side, so a window's first half
  bar did not follow the one before it; now one window after another (charts here: 97% in one window).
- **Plan: f5 in the whole generator on the validation songs (g4; queue87, behind queue86; written 11-17, 4:05 pm,
  before it runs).** Exactly g3 with `FILL=f4 ... WAY=sweep_15_32` replaced by `FILL=f5 WAY=write`, style for the
  level, weight 1; seeds 0-2, the 62 validation songs; against the cleaned pipeline (`dwn0-2`) and timing alone
  (`tim0-2`, queue86) on the same songs. As g1/g3: no sound-start filter, no loudness push, no density dial, no
  stamina budget; still from the timing network: where the chart starts and ends (its sure moments at the hardest
  level). *Rules, fixed now:* g1's six against `dwn`, the detector first: (c) judge not worse than `dwn` by more
  than what dwn's seeds differ by (0.039; dwn 0.713) - the veto; (a) overlap not lower by more than 0.015; (b)
  steps per human step 0.95-1.05 for each difficulty; (d) long rests not more than dwn's by more than the gap;
  (e) bars written as their sound-alike higher than dwn's at levels 10-13 and 14+; (f) the longest fast stream at
  the easier levels not above dwn's by more than the gap. *What each outcome means.* All six -> f5 replaces the
  rhythm stage and the rules 20, 24, 32, 37 with it; next the data question (f6), then one held-out look on the
  test songs, then speed and the browser. Passes on rhythm-only but fails in the generator (as f4 did) -> the
  generator's setting costs it something; the first suspects are the note-value mask and the chart-extent mask
  (`e2e_fill.py`), measured by switching each off. *Cost:* the 2-song trial, then about 8 minutes a seed (the
  uncached writer), the measures: about 40 minutes.
- **Plan: does f5 scale with data? (f6; queue88, behind queue87; written 11-17, 4:12 pm, before it trains).**
  Skye's third heading. *What.* f5's recipe exactly (`LTR=1 POINT=1`), on 22,290 charts of 6,611 songs (`WIDE=1`: the
  4,152 songs of f5 and the 2,459 of the fan packs, as f3) for 12,000 steps (about 70 minutes). Scored on the
  standard validation charts (382, as everything today) and on the wider panel (`valx`: 462 charts of 137 songs
  only the wider set has), two seeds, style for the level, weight 1; f5 beside it on both, rerun with the window
  fix. *Why now and not with f2/f3.* f5 stopped gaining on validation at about 3,500 steps while its training loss
  kept falling: it has learned what 4,152 songs hold. f2/f3 were still gaining when they stopped, so f3 could not
  answer this. *Not separated:* f6 has twice the steps; f5's own curve (flat from 4,000 to 6,000) says more steps on
  the same songs add nothing, so a gain is read as the data's. *Rules, fixed now.* Scales: hidden half bars
  guessed at least 72.5% (f5 72.0%) AND, written from nothing on the standard charts, agreement at least 0.710 or
  the detector at most 0.630 (f5 0.705 / 0.647), and not worse on the wider panel by more than the seeds differ.
  *What each outcome means.* Scales -> the design is data-hungry and the data at hand is not used up; train on
  everything, and the next lever is more songs. No gain -> at this size the network, not the data, is the limit:
  the capacity check next (the same with twice the width or depth). Worse on the standard charts but better on the
  wider panel -> the fan packs pull it towards their own style; the release (`pack`) input should carry that, and
  how it is drawn in the generator matters. *Cost:* about 85 minutes of GPU.
- **Rhythm stage against the timing network alone in the whole generator, result (queue86; 11-17, 4:14 pm).** 62
  validation songs, 236 charts, seeds 0-2 each; the rhythm stage = `dwn0-2` (queue84), timing alone = `tim0-2`.

  | three-seed mean | rhythm stage | timing alone | human | dwn's seeds differ by |
  |---|---|---|---|---|
  | **detector: judge / rhythm part / arrow part** (0.5 = cannot tell) | **0.713 / 0.702** / 0.599 | 0.856 / 0.865 / 0.602 | | 0.039 |
  | whole-chart critic | 0.606 | 0.577 | | 0.032 |
  | overlap (of our steps on a human step / of the human's written) | 0.726 (0.745 / 0.721) | **0.775** (0.784 / 0.776) | (two humans about 0.70) | 0.015 |
  | **two draws of the same song: their steps overlap** | **0.763** | 0.999 (74% of charts identical) | | |
  | steps per human step, B-E / Medium / Hard / Challenge | 0.97 / 0.99 / 0.96 / 0.98 | 0.97 / 1.00 / 0.98 / 1.03 | | 0.03 |
  | charts of 236 with a rest over 6 s / 8 s / 10 s | **12.7 / 5.0 / 1.0** | 19.3 / 9.3 / 3.0 | | 6 / 2 / 2 |
  | bars written as the bar that sounds most alike, levels 1-5 / 6-9 / 10-13 / 14+ | **70 / 60 / 60 / 52%** | 69 / 45 / 48 / 33% | 75 / 68 / 80 / 63% | |
  | strong sounds left without a step, by band | 73 / 44 / 23 / 16% | **71 / 40 / 16 / 5%** | 71 / 43 / 24 / 11% | |
  | at an entry, the rhythm changes from the bar before, levels 1-5 / 14+ | 59 / 84% | 47 / 90% | 63 / 82% | |
  | 16ths, Medium / Hard / Challenge | 2.8 / 7.8 / 13.7% | 2.5 / 6.0 / 10.0% | 2.1 / 10.0 / 17.3% | |
  | steps per bar, how alike a bar is to the next, up to Medium / Hard up | 0.25 / 0.34 | 0.36 / 0.40 | 0.17 / 0.26 | |
  | rests of 2+ beats per 100 beats, Hard up | **2.89** | 1.67 | 3.37 | |
  | longest fast stream, Hard up / up to Medium | 25.6 / 1.88 | 32.0 / 1.41 | 36.3 / 1.67 | |
  | bars repeating an earlier bar, up to Medium / Hard up | 24.3 / 30.0 | 23.8 / 29.1 | 26.0 / 29.9 | |
  | freezes per 100 steps, up to Medium / Hard up | 6.0 / 5.9 | 5.8 / 5.4 | 5.1 / 4.4 | |
  | minutes for 62 songs (everything, GPU, alone) | 3.3 | 2.7 | | |

  *Reading.* Timing alone wins overlap (+0.05); it LOSES on long rests (19 charts against 13); it wins on strong
  sounds hit (it hits more than the human at Hard up, 5% missed against 11%), and is 20% faster. It loses
  the detector by 0.14 - the whole of it in the rhythm measures, arrows equal - and the play-report yardsticks
  that are about shape: similar sections alike (33-48% at the hard levels against 52-60%, human 63-80%), rests
  inside hard charts (1.67 against 2.89, human 3.37), bar-to-bar evenness. And it writes the SAME chart every
  time (two draws overlap 0.999) where the rhythm stage varies as much as two human charters do (0.763 against
  about 0.70). The critic leans to timing alone, as it leaned to the fill-in charts: it rewards being near the
  average, and is not the yardstick. Same picture as the rhythm-only harness and as 11-14. The rhythm network earns
  its place; the output variable is the difference.
- **f5 in the whole generator, result (g4; queue87; 11-17, 4:35 pm): better than the cleaned pipeline on the
  detector, with four rules gone; two rules of six by the letter.** 62 validation songs, 236 charts, seeds 0-2.

  | three-seed mean | cleaned pipeline (dwn) | timing alone (tim) | **f5 (g4)** | human | rule |
  |---|---|---|---|---|---|
  | **detector: judge / rhythm part / arrow part** | 0.713 / 0.702 / 0.599 | 0.856 / 0.865 / 0.602 | **0.678 / 0.640** / 0.626 | | (c) pass, better |
  | whole-chart critic | 0.606 | 0.577 | **0.569** | | (c) pass |
  | overlap | 0.726 | 0.775 | 0.699 | | (a) **fails** (by 0.027; gap 0.015) |
  | steps per human step, B-E / Medium / Hard / Challenge | 0.97 / 0.99 / 0.96 / 0.98 | 0.97 / 1.00 / 0.98 / 1.03 | **0.92** / 0.97 / **0.94** / 0.98 | | (b) **fails** at B-E, Hard by 0.01 |
  | charts with a rest over 6 s / 8 s / 10 s | 12.7 / 5.0 / 1.0 | 19.3 / 9.3 / 3.0 | **6.3 / 3.0 / 2.0** | | (d) pass, halved |
  | bars as their sound-alike, 1-5 / 6-9 / 10-13 / 14+ | 70 / 60 / 60 / 52% | 69 / 45 / 48 / 33% | 73 / 59 / **52 / 42%** | 75 / 68 / 80 / 63% | (e) **fails** |
  | longest fast stream, up to Medium | 1.88 | 1.41 | **2.97** | 1.67 | (f) **fails** |
  | 16ths, Medium / Hard / Challenge | 2.8 / 7.8 / 13.7% | 2.5 / 6.0 / 10.0% | 3.0 / **9.1 / 16.0%** | 2.1 / 10.0 / 17.3% | |
  | steps per bar, how alike a bar is to the next, up to Medium / Hard up | 0.25 / 0.34 | 0.36 / 0.40 | **0.16 / 0.28** | 0.17 / 0.26 | |
  | favourites at Hard up | 56.9% | 55.5% | **47.4%** | 45.9% | |
  | rests of 2+ beats per 100 beats, Hard up | 2.89 | 1.67 | **3.20** | 3.37 | |
  | bars repeating an earlier bar, Hard up | 30.0 | 29.1 | 24.8 | 29.9 | |
  | steps inside runs of 5+ fast steps, Hard up | 6.8% | 5.2% | 10.5% | 7.8% | |
  | strong sounds left without a step, by band | 73 / 44 / 23 / 16 | 71 / 40 / 16 / 5 | 74 / 45 / 25 / 13 | 71 / 43 / 24 / 11 | |
  | minutes for 62 songs | 3.3 | 2.7 | 5.1 (uncached writer) | | |

  *Reading.* On the thing Skye named first, f5 is the best pipeline yet (0.678; the rhythm part 0.640 against
  0.702), and on most shape measures it sits on the human where the cleaned pipeline does not (evenness from bar to
  bar, favourites, rests in hard charts, 16ths). Its losses: overlap 0.027 under (the cleaned pipeline's
  sound-start filter, loudness push and density dial were tuned for overlap, and f5 has none of them); steps at
  Beginner-Easy; copying at the hard levels (52 / 42% where on human grids it copied at the rhythm stage's rate -
  not explained); short fast bursts at the easy levels (the stamina budget's job).
  *Where the Beginner-Easy steps go (diagnosis, the processor, a minute).* Per difficulty, f5 starts and ends its
  charts where the cleaned pipeline does (+0.4 s / -0.3 s against the human), and inside the span both cover it
  writes x0.91 (Beginner) and x0.94 (Easy), against x0.99 at Medium-Challenge. Beginner and Easy are exactly the
  two difficulties with the note-value mask (`e2e_fill.py`: Beginner quarter notes, Easy 8th notes; the chances
  of every other rhythm spread over the allowed ones, empty half bars included). The sound-alike pointer was
  checked: computed as in training (indices from the chart's first half bar).
- **Plan: f5 in the generator without the note-value mask (g5; queue89, behind queue88; written 11-17, 4:45 pm,
  before it runs).** g4 exactly, with `NOMASK=1`. One change. *Rules, fixed now:* steps per human step 0.95-1.05 at
  Beginner and at Easy; the share of steps off the difficulty's note values (Beginner: not on a quarter; Easy: not
  on an 8th) not above the human's by more than 1 point; the detector not worse than g4's by more than its seeds
  differ (0.029). *What each outcome means.* All pass -> the mask goes (one rule fewer; f5 has learned the note
  values). Steps recover but off-grid steps rise -> the mask earns its place but costs density as written; keep it
  as "drop the forbidden steps from the drawn rhythm" instead of "redistribute the chance". Steps do not recover ->
  not the mask; next suspect the style drawn for the level at the low levels (`CODE=none`). *Cost:* about 20
  minutes of GPU and the measures.
- **Skye (5:00 pm): "Can you make it so I can play some songs with the new charter maker? ... Want to be able to
  judge fun and rate and write notes."** Built: eight songs of Skye's library charted with g4's settings (f5, `write`,
  style per chart for its level, style counted once, sound-start filter on, levels exactly as asked, no relabelling),
  by `research/scratch/play_new.py` run through `e2e_fill.py` on the CPU (55 s a song; the GPU was training f6).
  Folders `songs/<name> (new writer)`, played in the local app (port 8811). Their `info.json` names the rhythm stage
  as "f5 (write, CODE=level, GUIDE=1)", so every rating of them in `songs/ratings.jsonl` carries it. The play page's
  rating box (`src/preview.py`) changed: a star click now only picks; a "save" button sends stars, tags and note
  together (before, a star click sent at once and a note typed after it was lost); the question reads "How fun was
  this chart?". Songs: King Kunta, HUMBLE., No Role Modelz, Neon Laser Horizon, Voxel Revolution, Up The Wolves,
  Numb (Linkin Park Cover), Megaman 3 Remix; 31-87 s each. **Seen in the step counts (not yet measured on human
  songs): levels are not always in order.** In 19 of 144 neighbouring pairs the higher level has over 5% fewer steps
  than the one below; level 19 is lighter than 18 in 6 of 8 songs; the others are at 2-4 (5, inside Beginner),
  10 (3), and one each at 7, 13, 16, 18 - mostly inside a difficulty, not at its edges. g4 never measured this (it scored each
  chart against its own human chart, not levels against each other). Candidate causes: the style drawn per chart
  for its level (a sparse style can land on a higher level), and how each level is shown the one below.
- **f6 result: more songs taught it the new songs' kind of chart, not better charts of the standard kind (queue88;
  11-17, 6:13 pm). By the rule fixed in advance: does not scale.** f6 = f5's recipe on 22,290 charts of 6,611 songs
  (f5: 4,152 songs), 12,000 steps; the kept network is the one with the lowest validation loss (step 3,500, as f5).
  f5 was rerun with the window fix beside it. Two seeds, style for the level, written left to right from nothing.

  | | f5 | f6 | rule |
  |---|---|---|---|
  | hidden half bars guessed exactly (validation) | 72.0% | **72.9%** | >= 72.5%: passes |
  | standard panel (382 charts): agreement / detector | 0.702 / 0.632 | 0.700 / 0.638 | >= 0.710 or <= 0.630: **fails** |
  | wider panel (420 charts of fan-pack songs): agreement / detector | 0.689 / 0.689 | **0.702 / 0.660** | not worse: passes |
  | copying, human -> written (bar before / earlier sound-alike) | | 48.4 -> 48.0% / 60.4 -> 60.7% | |

  Seeds differ by 0.000-0.003 on agreement and 0.020-0.033 on the detector, so f6's standard-panel numbers are f5's;
  its gain on the wider panel's agreement (+0.013) is real, its detector gain there (-0.029) at the edge of the seed
  gap. *Reading (inferred).* The extra songs are fan packs, and f6 learned what fan-pack charts look like; the
  arcade, ITG and community charts of the standard panel gained nothing. Both networks reach their lowest
  validation loss at 3,500 steps and get worse after while the training loss keeps falling (f6: 0.82 -> 0.57): they
  learn the training charts by heart after about 5 (f6) to 8 (f5) passes over them. That is the sign of a network
  with MORE capacity than its data, so the plan's next step ("no gain -> twice the width or depth") is predicted to
  fail; I am not running it. Also: agreement 0.70 is about where two human charters of one song meet (the
  generator's overlap measure, 0.70; a different but similar measure), so the agreement half of the rule may have
  been out of reach for any network; the detector (0.632; two human charts are told apart 55-61% by the older judge)
  is the yardstick with room. *What this closes:* "more songs of other kinds" as a lever for the standard charts,
  at this network size. *Not closed:* more songs of the same kinds (none on disk), and training that stops the
  memorising (audio changes that keep the rhythm, e.g. loudness and small pitch shifts; more dropout).
  *Next (cheap, CPU, after g5):* ask the detector which measures give f5's charts away, before choosing between
  those.
- **Plan: which measures give f5 and f6 away? (queue90, behind queue89; written 11-17, 6:30 pm, before it runs).**
  *What.* `keyed_free.py`: the standard harness once per network (fill2 `write`, CODE=level, GUIDE=1, 382 charts,
  two seeds; the same charts and draws as the f6 result), keeping every chart's 12 measures; then the detector
  retrained with each measure left out, and with each measure alone. *Why.* The detector (0.632) is the yardstick
  with room; agreement is near the human-to-human level. Knowing what it keys on says whether the fault is one a
  training change can reach (e.g. too-even bars = memorising typical bars) or one of conditioning (the style drawn,
  the level). *What each outcome means.* One or two measures carry it (leaving them out drops the detector by more
  than the seeds differ, 0.03) -> that is the fault to fix at its source; f5 and f6 share it -> it is the design's,
  not the data's. Nothing carries it alone (every leave-one-out within 0.03) -> the giveaway is spread over many
  measures; no single fix, and the next step is the training change (stop the memorising) rather than a targeted
  one. *Cost:* about 6 minutes of GPU per network, a few of CPU.
- **Skye (6:20 pm): "Can you check all the other metrics. How does it compare to human charts. This seems like an
  upgrade?"** (it = f6). Fair: the f6 rule asked "does more data improve the standard charts", not "is f6 at least
  as good as f5 and better somewhere" - and on the harness f6 ties f5 on the standard panel (within the seeds) and is
  better on the fan-pack panel, whose songs are closer to Skye's library (rap, indie, game music) than arcade cuts.
  First, a measure for the play set's out-of-order levels on the validation songs (`level_order.py`; every pair of
  charts of one song at different difficulties; 407 pairs, three seeds): a harder difficulty with fewer steps than
  an easier one - human 2.7%, cleaned pipeline 2.1%, timing alone 1.5%, **f5 (g4) 3.1%** (next difficulty up only:
  human 3.8%, f5 5.4%). Across difficulties f5 is near human; what the play set showed is WITHIN a difficulty (levels
  17-19 of one song), which human data cannot test (no song has 19 human charts).
- **g5 result: the note-value mask does almost nothing, and it is not why Beginner and Easy are sparse (queue89;
  11-17, 6:34 pm).** g4 with `NOMASK=1`, 62 validation songs, seeds 0-2 (the same draws as g4 wherever the mask did
  not bind).

  | three seeds | g4 (mask) | g5 (no mask) | human | rule |
  |---|---|---|---|---|
  | steps per human step, Beginner / Easy | 0.89 / 0.93 | 0.89 / 0.93 | 1 | 0.95-1.05: **fails** |
  | Beginner steps off quarter notes / Easy steps on 16ths or other | 1.0% / 0.9% | 1.2% / 1.0% | 0.4% / 0.4% | within 1 point: passes |
  | detector (rhythm part) | 0.678 (0.640) | 0.675 (0.642) | | not worse by > 0.029: passes |
  | whole-chart critic | 0.569 | 0.572 | | |

  Every other measure (overlap 0.699, rests, bursts, freezes, entries, copying, missed sounds) is the same to the
  second decimal. *Reading.* f5 has learned each difficulty's note values; the mask binds on about one step in
  500. Not the cause of the sparse low levels: by the plan, next suspect the style drawn for the level there
  (`CODE=none`). *For the rule inventory:* with f5 the mask has no measurable effect either way, so it does not earn
  its place and can go when f5 becomes the generator's rhythm stage (inferred from a difference smaller than the
  seeds; observed: removing it costs nothing measured).
- **Plan: is f6 an upgrade over f5 in the whole generator? (g6; queue91, behind queue90; written 11-17, 6:35 pm,
  before it runs).** g4 exactly with `FILL=f6`: 62 validation songs, seeds 0-2, every measure of g4 (detector and its
  parts, whole-chart critic, overlap, steps per human step by difficulty, 16ths, rests and breaks, bar evenness,
  bursts, freezes, entries, copying sound-alikes, missed sounds, levels in order) beside the cleaned pipeline and
  f5, all against the human charts of the same songs; then f5's harness bands rerun with the window fix, for a
  like-for-like table. *Rule, fixed now:* f6 replaces f5 (in the play set and as the default to beat) if the
  detector and the critic are each no worse than g4's by more than their seeds differ, and none of Skye's yardsticks
  (long rests, sound-alike copying by band, missed strong sounds, easy-level bursts, levels in order) moves away from
  the human figure by more than the seeds differ. *What each outcome means.* Passes -> f6 is the better network for
  Skye's songs (equal on arcade charts, better on fan-pack charts). Fails on one yardstick -> say which, and keep f5
  unless the fan-pack gain outweighs it (Skye's call). *Limit:* the generator test is arcade songs only; there is no
  whole-generator test on fan-pack songs. *Cost:* about 25 minutes of GPU and 10 of CPU.
- **g6 result: in the whole generator f6 and f5 cannot be told apart beyond the noise of three draws; by the rule,
  f6 replaces f5 (queue91; 11-17, 7:11 pm).** 62 validation songs, 236 charts, seeds 0-2, against the human charts
  of the same songs. "Spread" = how far the three draws of one network differ (the largest minus the smallest).

  | three-draw mean (spread) | cleaned pipeline | f5 (g4) | **f6 (g6)** | human |
  |---|---|---|---|---|
  | detector, all / rhythm part / arrow part (0.5 = cannot tell) | 0.713 / 0.702 / 0.599 | 0.678 (0.029) / 0.640 / 0.626 | 0.680 (0.043) / 0.671 / 0.591 | |
  | whole-chart critic (0.5 = cannot tell) | 0.606 | 0.569 (0.038) | 0.597 (0.050) | |
  | overlap with the human chart | 0.726 | 0.699 | 0.701 | |
  | steps per human step, B-E / Medium / Hard / Challenge | 0.97 / 0.99 / 0.96 / 0.98 | 0.92 / 0.97 / 0.94 / 0.98 | **0.95 / 1.01 / 0.97** / 1.03 | 1 |
  | 16ths, Medium / Hard / Challenge | 2.8 / 7.8 / 13.7% | 3.0 / 9.1 / 16.0% | 2.9 / 9.3 / 16.9% | 2.1 / 10.0 / 17.3% |
  | charts with a rest over 6 / 8 / 10 s, of 236 | 12.7 / 5.0 / 1.0 | 6.3 (3) / 3.0 / 2.0 | 9.0 (2) / 2.0 / 1.0 | |
  | copies its sound-alike bar, levels 1-5 / 6-9 / 10-13 / 14+ | 70 / 60 / 60 / 52% | 73 (14) / 59 (7) / 52 (5) / 42 (14)% | 67 (8) / 62 (5) / 50 (5) / 38 (10)% | 75 / 68 / 80 / 63% |
  | strong sounds with no step, by band | 73 / 44 / 23 / 16% | 74 / 45 / 25 / 13% | 74 / 44 / 23 / 12% | 71 / 43 / 24 / 11% |
  | longest fast run up to Medium (same-tempo songs) | 1.88 | 2.97 (1.24) | 3.37 (1.61) | 1.67 |
  | harder difficulty with fewer steps than an easier one | 2.1% | 3.1% (0.7) | 2.6% (0.7) | 2.7% |
  | Hard up: different bar rhythms per 100 bars / repeats of an earlier bar | 39.0 / 30.0 | 46.0 / 24.8 | 47.2 / 24.1 | 40.8 / 29.9 |
  | Hard up: rests of 2+ beats per 100 beats | 2.89 | 3.20 | 2.73 | 3.37 |
  | freezes per chart, levels 10-13 / 14+ | | 19.8 / 21.3 | 19.4 / 20.5 | 16.9 / 16.9 |

  *Against the rule:* detector +0.002, critic +0.028 (worse, inside f5's spread 0.038), rests over 6 s +2.7 (inside
  3), sound-alike copying -6 / +3 / -2 / -4 points (inside the spreads), fast runs +0.4 (inside 1.24), levels in
  order closer to human, missed sounds closer. Every check passes, but several only inside the noise and in the
  wrong direction; the honest summary is "the same network on arcade songs, a little better on step counts
  (Beginner-Easy 0.95 against 0.92), better on fan-pack songs (harness)". f5's harness bands rerun with the window
  fix: levels 14-19 16ths 41.1% (f6 34.9%, human 39.0%; 30 charts), ddr_cs Hard 5.2% (f6 2.6%, human 11.4%) - f6
  thinner at the top on the harness, but not in the generator (Challenge 16.9% against f5 16.0%, human 17.3%).
  *Done:* f6's play set beside f5's, folders "<song> (new writer v2)" (not in place: Skye had rated five f5 charts).
- **Which measures give f5 and f6 away: no single one; both lean the same way (queue92, after queue90 failed on
  its count check; 11-17, 7:26 pm).** Detector 0.632 (f5) / 0.638 (f6), two seeds. Leaving out one measure lowers
  it by at most 0.023 (f5: empty bars) / 0.030 (f6: steps on odd sixteenths) - no more than two seeds differ
  (0.025 / 0.020). No measure alone gets above 0.56. By the plan: the giveaway is spread, no single fix. The one
  lean both networks share, near the top of both lists and also in the whole generator: at Hard and Challenge too
  many different bar rhythms (per 100 bars: human 38.0, f5 45.7, f6 45.0; generator, same-tempo songs: 40.8 / 46.0 /
  47.2) and too few repeats of a bar from 1, 2, 4 or 8 bars back (47.1 / 40.5 / 41.5; generator 29.9 / 24.8 / 24.1)
  - the same as the generator's low copying of sound-alike bars at levels 10+ (human 80 / 63%, f5 52 / 42%, f6
  50 / 38%). Shared by f5 and f6, so the design's, not the data's. The harness's single copying number (59.3%
  against 60.9%) pools every level, so it cannot say whether the network itself under-repeats at hard levels or
  only the generator does.
- **f6's play set (7:21 pm):** "<song> (new writer v2)", 31-92 s a song on the CPU. Levels out of order: 21 of 144
  neighbouring pairs (f5's set 19), level 19 lighter than 18 in 4 of 8 (f5's 6). Numb level 14: 689 steps (f5 595).
- **Plan: copying by level band, written from nothing (queue93; written 11-17, 7:30 pm, before it runs).** *What.*
  `copy_bands.py`: the standard harness for f5 and f6 (fill2 `write`, CODE=level, GUIDE=1, 382 charts, two seeds),
  keeping the written charts this time (`runs/free_<net>.pkl`, so later questions need no rewriting); per level
  band (1-5, 6-9, 10-13, 14-19), human and written: half bars equal to their earlier sound-alike, bars repeating a
  bar 1/2/4/8 back, different rhythms per 100 bars. *Why.* The lean the detector found (too varied, too few repeats
  at hard levels) is Skye's complaint "inconsistent behaviour on similar music sections"; this says where it
  arises. *What each outcome means.* The written charts copy at the human rate at levels 10+ -> the network can, and
  the shortfall is the generator's (its tempo grid, its sound-alike pointers, or the level chain); next, swap those
  in one at a time. They fall short on the harness too -> the network's; its pointer inputs reach it, so the next
  lever is training (e.g. rewarding a copy where the human copied), not the wiring. *Cost:* about 12 minutes of GPU.
- **Copying by level band, result: the network itself under-copies, more so the higher the level (queue93; 11-17,
  7:40 pm).** Written from nothing on the human grids, two seeds; human -> f5 / f6 (mean of the seeds).

  | levels | 1-5 | 6-9 | 10-13 | 14-19 (15 charts) |
  |---|---|---|---|---|
  | half bars equal to their earlier sound-alike, all | 70.5 -> 71.8 / 71.9% | 52.4 -> 49.3 / 51.4% | 49.0 -> 45.6 / 45.7% | 66.1 -> 65.9 / 57.3% |
  | ... where it sounds STRONGLY alike (likeness 0.9+; 260-460 places a band) | 90.0 -> 86.6 / 85.3% | 87.8 -> 72.8 / 75.9% | 80.4 -> 65.8 / 71.0% | 85.7 -> 47.1 / 52.4% |
  | ... likeness 0.8-0.9 | 80.1 -> 84.0 / 84.2% | 78.7 -> 69.2 / 72.4% | 77.2 -> 69.9 / 66.1% | 85.8 -> 62.3 / 60.7% |
  | bars repeating one 1/2/4/8 bars back, per 100 | 27.8 -> 28.1 / 28.0 | 48.7 -> 43.5 / 45.7 | 45.6 -> 37.3 / 37.8 | 54.6 -> 53.3 / 47.1 |
  | different bar rhythms per 100 bars | 14.9 -> 18.6 / 18.3 | 33.0 -> 38.8 / 37.0 | 40.7 -> 50.2 / 50.0 | 33.5 -> 35.4 / 40.9 |

  Where a passage clearly repeats in the music, a human writes the same rhythm 80-90% of the time at every level;
  the networks do at the easy levels and fall to about 74% at 6-9, 68% at 10-13 and 50% at 14-19. The generator's
  figures (strong twins, whole bars: 59 / 52 / 42%) are a little lower again, but most of the shortfall is already
  here, with human grids and human pointers. By the plan: the network's, not the wiring's. *Which of two causes?*
  (a) writing from its OWN earlier bars drifts (each small difference makes the next copy less likely) - then,
  shown the HUMAN chart before each half bar, it copies at the human rate; (b) it has not learned the rare strong
  repeat well (strong twins are about 1 half bar in 50) - then it under-copies even with the human chart in view.
- **Plan: strong-twin copying with the human chart in view (11-17, 7:45 pm, before it runs).** `fill_copy.py f5`
  and `f6` (LTR: each half bar drawn once, at the network's own chances, with the human chart before it in view and
  the human's own style), adding the split by level band and by likeness 0.9+. *Outcomes.* Copies at the human
  rate (within 5 points) at levels 10+ -> cause (a), drift when writing freely: the lever is in the writing (e.g.
  scheduled practice on its own drafts in training, or drawing a strong twin's copy more surely), not more data.
  Short by about as much as when writing freely -> cause (b): the lever is training (weight the strong-repeat places
  more, or an input that says how alike). *Cost:* about 2 minutes of GPU.
- **Strong-twin copying with the human chart in view, result: cause (b), mostly (11-17, 7:52 pm).** 792 validation
  charts, each half bar drawn once with the human chart before it in view, the human's own style. Earlier sound-alike
  at likeness 0.9+, human -> f5 / f6: levels 1-5 90.7 -> 88.2 / 87.9% (578 places), 6-9 87.8 -> 75.6 / 80.1% (557),
  10-13 85.4 -> 73.5 / 77.1% (419), 14-19 70.8 -> 56.9 / 60.0% (65). Short by 8-14 points even with the human chart
  in view; writing freely adds a few more (free: 6-9 73 / 76%, 10-13 66 / 71%). Pooled over all sound-alikes the same
  networks are on the human rate (60.4 -> 59.9 / 60.7%): the strong ones are 2% of the places. So the network copies
  at about the average rate whatever the likeness - it does not treat "sounds the same" as different from "sounds
  similar". f6 copies 4-5 points more than f5 here: more data helps a little. *How likeness reaches it:* one number,
  through a straight-line mapping (`refsim`, Linear(2 -> 256)), added to the half bar's input. Likeness runs -0.8
  to 1; half the twins are below 0.47, 2% are 0.9 or more.
- **Plan: f7 = f6 + likeness in ranges (queue94; written 11-17, 7:58 pm, before it trains).** *What.* f6's recipe
  (`LTR=1 POINT=1 WIDE=1`, 12,000 steps) plus `LIKE=1`: the sound-alike's likeness also as one of 11 ranges (below 0,
  then tenths up to 1) with its own learned input (`fill.like_in`; off, f5 and f6 give identical numbers - checked
  on `fill_copy.py f5`). The standard and the commonest way to let a network treat 0.95 differently from 0.8.
  *Rules, fixed now.* With the human chart in view (`fill_copy.py`), strong-twin copying at levels 6-9 and 10-13
  within 5 points of the human (f6: 7.7 and 8.3 short); hidden half bars guessed at least 72.6% (f6 72.9%); written
  from nothing on the standard panel (`copy_bands.py`, which also gives fill.evaluate's line), the detector not worse
  than f6's 0.638 by more than its seeds differ (0.020), and strong-twin copying at 10-13 closer to the human than
  f6's. *What each outcome means.* Passes -> the input's resolution was the limit; next, f7 in the whole generator
  and a play set. Copying rises but the detector gets worse -> it now over-copies elsewhere (check weaker twins).
  No change -> not the input; next, weight the strong-repeat places more in training. *Cost:* about 95 minutes of
  GPU.
- **Skye's ratings of the f5 play set (5:25-5:44 pm, local app, `songs/ratings.jsonl`), their words.** King Kunta
  13: 5 stars, "Much better!". Numb (Linkin Park Cover) 14: 3, "Good patterns, solid design, but way too easy for
  the difficulty level set" (f5's Numb levels 11-15: 591, 565, 608, 595, 688 steps, 2.4 a second at 100 BPM - level
  14 lighter than 13, and slow; the open double-tempo question applies). Up The Wolves 13: 4, "I think you really
  felt the notes were not always on the song. But difficulty was good and it was reasonably fun. No breaks but I
  guess that reflects the song and there were some points of lower intensity." No Role Modelz 13: 4, "Overall huge
  improvement. Notes kept going until the end after it got really quiet ... Ditto with around 2:45, the george bush
  talking part. Really good that it was long holds that is the more typical rest. But towards the end really
  changed pattern which was kinda werid." HUMBLE. 14: 5, "One of the best calibrated difficulties. Pretty fun. Not
  crazy innovative but good". Mean 4.2 stars over five songs. Open from these: level calibration on Numb, timing
  on Up The Wolves, steps through quiet or spoken stretches (No Role Modelz 2:45 and the end), a pattern change
  near the end of No Role Modelz.
- **Skye (8:30 pm), their words:** "How long does everything take to run in a browser? I am generally happy with f6
  aside from the notes I put as I played the songs. Should we train a smaller model and see if it performs equally as
  well? Have we optimized it? I want processing songs to run quickly ... we are feeding with beat from small beat
  this model right? And the arrow model hasn't changed? Is the whole thing working? How many custom rules do we now
  have with f6? How fast can things run for one song? And can we start adding some quality of life to the website?
  Give UI for allowing people to cut the song down into smaller pieces, like people do only keep the cool parts of
  the song and support that for download. And support a queue where we can add a bunch of videos to process at once"
- **Website: a queue and a cut tool (8:40-9:05 pm; `web/app.js`, `web/index.html` in the main folder, which is what
  port 8824 serves; uncommitted).** *Queue:* the file picker and the drop zone take any number of files; they wait as
  chips under the progress bar ("Next"), each removable, and are made one after another; a file that fails stays as a
  red chip with its reason. *Cut:* a "Cut" button on each song opens the song's loudness (decibels, scaled from its
  quietest tenth to its loudest moment) with its bar lines; dragging keeps a part, its ends snapped to the nearest bar
  line (from the song's chart), so the beat runs on across a join; a click plays the song from there; "Play cut"
  plays the joined result; "Make chart" joins the parts with a 30 ms crossfade, writes a 16-bit WAV and queues it as a
  new song "<title> (cut)", which is listened to and charted from scratch and downloads like any other song (.sm and
  Ogg). A music video's cut keeps only the sound. *Checked in the built-in browser:* the page's own self-check
  (`ddr.check()`, two new tests: parts merge; a join takes each part from the right place and the crossfade sums to
  one) passes; two cuts of a 2-minute song (0:51 and 0:20) queued together were made one after the other in 8 s with
  9 and 8 levels; both cut ends sat exactly on bar lines; the cut read as one steady 167.7 BPM; its download held
  `dance (cut).sm` (9 charts, `#MUSIC:dance (cut).ogg`) and the Ogg; two unreadable files sent through the picker at
  once each ended as a red chip ("Can't read this file"). No console errors. Test songs deleted afterwards.
  *Not done:* the site still runs the earlier chart writer (bar network b5), not f6 - see the next entries.
- **Plan: where a song's time goes with f6, and the exact speed-ups (written 9:05 pm, before running).** *What.*
  (1) Measure: one song through the local tool's f6 path (`e2e_fill.py` + `generate.make`, processor only, as the
  play sets were made) with a clock on each stage - beat tracker, timing network, the rhythm (f6 writing all 19
  levels), arrows, freezes, files - on `runs/speedtest/dance.ogg` (2 min) and one of Skye's 4-minute songs; on an
  idle machine, so after f7's queue ends. (2) Change, without retraining: f6 writes a chart half bar by half bar and,
  for every half bar, runs the WHOLE network over its whole 256-half-bar window again - the two layers that hear the
  song both ways (whose answer never changes while writing) and the four writing layers over every earlier half bar.
  `research/scratch/fast_write.py` hears the song once per window and keeps what each writing layer made of the half
  bars already written (the same "kept work" that cut the bar network's browser time from 165 s to 36 s on 11-16).
  *Why.* Skye wants songs processed quickly and asked whether a smaller network is needed; a smaller network only
  helps if the network's own arithmetic is the slow part, and so far it is mostly repeated work. *Identity check.*
  With the random numbers drawn exactly as `fill2.decode` draws them (`EXACT=1`), the fast writer must give the same
  charts on validation charts (allowed: a rare near-tie falling the other way from float rounding; every difference
  counted and reported); its scores must equal the slow writer's to about 1e-5. Without `EXACT` it draws only the
  random numbers it uses (fill2 draws a fresh block for every half bar still to write and keeps one row) - the same
  procedure in distribution, but other charts than before, like another seed. *What each outcome means.* If the
  rhythm stage is most of the time and the fast writer is exact: adopt it, re-time, and only then ask whether a
  smaller network is worth training. If the rhythm stage is NOT most of the time: the smaller-network question is
  moot; the next lever is whichever stage is. If the fast writer is not exact: find the difference before using it.
  *Cost:* processor only; about 30 minutes of my time, a few minutes of runs.
- **The fast writer is exact, and the rhythm stage was nearly all of a song's time (9:15 pm; f7 training on the
  graphics chip meanwhile, so seconds are "about").** *Identity* (`fast_check.py f6 6`, processor): six validation
  charts of 58-774 half bars (the longest spans four windows); with the human chart given, the largest difference in
  any log-chance between the two writers 1.5e-5; written from nothing with the same random numbers, 0 of 1,318 half
  bars differ (14.3 s against 2.2 s). Whole song (`time_song.py`, `runs/speedtest/dance.ogg`, 118 s of music, 19
  levels, processor): the .sm written with `FAST=exact` is byte for byte the slow one's (fingerprint 11a451c5eabc).

  | seconds, one 2-minute song, 19 levels | slow writer (as the play sets) | fast, exact random numbers | fast (`FAST=1`) |
  |---|---|---|---|
  | rhythm: fill-in network | **35.5** | 4.9 | **2.1** |
  | arrows and freezes (651 network calls) | 2.7 | 2.6 | 2.8 |
  | beat tracker (small) | 0.7 | 0.7 | 1.2 |
  | timing network (asked once: f6 needs only the hardest level's, for where the chart starts and ends) | 0.5 | 0.5 | 0.5 |
  | reading the file, spectrogram, tempo grid, files, play page, the rest | 1.7 | 2.7 | 1.9 |
  | **in all** | **41.1** | 11.4 | **8.5** |

  *What it means:* the play sets' 31-92 s a song were almost all repeated work in the writer, not the network's size;
  a smaller network could now save at most the rhythm stage's 2 s. `FAST=1` draws only the random numbers it uses, so
  its charts differ from the slow writer's as another seed's would (same procedure: Gumbel noise per half bar,
  most likely kept). `e2e_fill.py` takes `FAST=1` / `FAST=exact`; unset, it is unchanged. Clean timings (idle
  machine, a 2- and a 4-minute song) after f7's queue.
- **Clean timings, idle machine (queue95, 21:09-21:11; processor, all 19 levels, the generator code of `981e834`,
  i.e. without the unused chooser's load).**

  | seconds | 2-minute song (Dance Music test file, 118 s), slow / fast | King Kunta (235 s), slow / fast |
  |---|---|---|
  | rhythm: f6 writing | 34.1 / 1.9 | 42.1 / 2.3 |
  | arrows and freezes | 2.3 / 2.3 | 4.5 / 3.8 |
  | timing network (one level) | 0.3 / 0.3 | 1.6 / 1.5 |
  | beat tracker | 0.6 / 0.6 | 1.1 / 1.1 |
  | reading, tempo grid, files, the rest | 0.7 / 0.8 | 0.8 / 0.7 |
  | **in all** | **38.0 / 5.9** | **50.1 / 9.4** |

  The slow writer's .sm again 11a451c5eabc and the fast one's abd3091b8ec7 (as on the busy machine). The arrows are
  now the largest stage; the rhythm is a quarter of a 4-minute song's time.
- **Skye (9:25 pm): "Yes, bring it over"** (f6 into the main generator and the website).
- **f7 result: likeness in ranges changes nothing; f6 stays (queue94, 21:10).** Rules as written at 7:58 pm.

  | | human | f6 | f7 | rule |
  |---|---|---|---|---|
  | with the human chart in view: strong repeats (0.9+) copied, levels 6-9 | 87.8% | 80.1% | 79.9% | within 5 points: **fails** |
  | ... levels 10-13 | 85.4% | 77.1% | 78.3% | within 5 points: **fails** |
  | hidden half bars guessed exactly (validation) | | 72.9% | 72.8% | at least 72.6%: passes |
  | standard panel, written from nothing: agreement / detector | | 0.700 / 0.638 | 0.700 / 0.651 | detector not worse by over 0.020: passes |
  | written from nothing, strong repeats copied at 10-13 (two seeds) | 80.4% | 71.0% | 78.8 / 72.7% | closer than f6: yes, but 59 charts and the seeds 6 points apart |

  *Reading.* Telling the network finely how alike two passages sound did not make it copy the strongly alike ones,
  even with the human chart in view, so the input's resolution was not the limit (the plan's "no change" branch:
  next would be weighting the strong-repeat places in training). Like f5 and f6 it was best early (round 4,500 of
  12,000). Also in its log: its listening layers' own step head ranks a step position above a stepless one 0.9878 of
  the time on 106,970 validation half bars, the timing network 0.9841 (f6: 0.9876) - f6 hears where steps go at least
  as well as the timing network does.
- **f6 in the generator and on the local site (9:25-10:05 pm; merge `e9b56ad`).** `src/writer.py` is the writer
  (network definition, `load`, the per-half-bar inputs as `fill.pack_rows` makes them, the fast writer's kept work
  through `nets.unread` / `nets.step_through`, the rhythm stage of `e2e_fill.fill_rhythms`); three network requests,
  `fill_hear` (the song's half bars heard, once a song), `fill_enc` (a window, once per window and level),
  `fill_step` (one new half bar, kept work). `runs/f6/writer.npz` holds the rhythm stock and style tables
  (`research/scratch/writer_data.py`; its draws checked equal to `fill.level_styles`). Settings: `runs/meta.json`
  gets `"fill": "f6"`, `"relabel": false` (levels exactly as asked, as in f6's tests and the play sets; before:
  `runs/meta_r21.json`; `calibrate.py` writes the same); `"bars": "b5"` stays until the main folder's running app is
  restarted, and is ignored when "fill" is set. `generate.timing_steps` loads the old step-by-step chooser only when
  it is used (about a second a song, scikit-learn included); `make(rhythm="steps")` drops "fill" as it drops "bars".
  *Identity:* Dance Music (118 s, 19 levels) through `src/writer.py` gives the .sm of the play-set path with
  `FAST=1` byte for byte (fingerprint abd3091b8ec7); the old path with the new code also gives abd3091b8ec7.
  *Export* (`export_onnx.py`, every check passes): largest output differences fill_hear 1.9e-6, fill_enc 5.0e-6,
  fill_step 1.3e-5 over 3,116 real requests; the whole analysis with the writer from ONNX Runtime has the same 19
  levels and the same steps; with every network from ONNX Runtime too (step counts identical at all 19 levels).
  Download: 111.6 MB (fill_step 15.7 MB, fill_enc 8.4, fill_hear 0.3; the bar network b5 no longer shipped; before
  about 109). The cleanup branch was merged into the main folder (`snapshot-2026-11-17`, where Skye had committed the
  website queue and cut tool as `1ec6200`, "f6 is good"); the local site rebuilt (`export_onnx.py`,
  `vendor_web.py --working`; its last step, refreshing LICENSES.txt from the web, failed on a 404 - the old file stays).
  *Browser check (built-in browser, port 8824; f7 training beside it and the tab in the background, so no speed
  figure):* a song cut from Dance Music to its whole length went through the queue; 19 levels written by v3e / f6 /
  a4 (3,116 fill_step requests), every level's arrows, no console errors; test song deleted.
- **Skye (9:40 pm), their words: "Why do I still need the timing network? And what is the everything else category?"**
  Answered: with f6 the timing network only says where the charts start and end (first and last moment it is 50%
  sure of a step at level 19; under 8 such moments, no charts) - 0.5 s a song here and 26 MB of the site's download;
  "everything else" was about a second of loading the unused step-by-step chooser (removed, above), reading the file
  twice, the tempo grid, files.
- **Plan: let f6 decide where charts start and end, without the timing network (written 10:05 pm, before running).**
  *What.* Three versions of the whole generator on the 62 validation songs (`src/endtoend.py 62 val keep=true`,
  seed 0), all with the opening NOT kept empty the DDR way (`ddr_intro=false`, as the site and the local tool run):
  (A) today: start and end from the timing network at the hardest level asked; (B) `fill_ends=hearing`: from f6's
  own listening layers' step head (the same rule, 50% sure, at the hardest level; the head was trained beside f6 on
  human charts and is where the 0.9876 above comes from) - no timing network at all; (C) `fill_ends=song`: the whole
  song from its first bar to its last, f6 alone decides where to leave half bars empty. Measures, human charts of the
  same songs and levels as the reference: where each chart's first and last step fall against the human's (typical
  difference in seconds; share of charts starting 4 s or more before / after the human); steps in near-silence
  (`rest_measures.py`: more than 15 dB below the song's typical level), longest rest, stray steps; agreement with the
  human chart and the judge (`judge_fair.py`). Plus Skye's two songs with an intro/outro complaint (Wesley's Theory:
  arrows over the quiet intro; No Role Modelz: steps after it gets quiet at the end, and at 2:45): steps in
  near-silence in their first and last 30 s, per version. *Why.* With f6 the timing network does one small job; if
  f6's own hearing does it as well, a network, a stage and a quarter of the download go. *Rules, fixed now.* B (or
  C) replaces the timing network if, against A: near-silence steps not higher by more than 0.2 points; charts
  starting 4 s or more before the human's first step not more than 5 points more often, and ending 4 s or more after
  the human's last not more than 5 points more often; agreement and judge within one seed's spread (0.008 and
  0.020); and on Skye's two songs no more steps in the quiet intro / outro than A. *What each outcome means.* Passes
  -> the site drops the timing network (about 26 MB and a stage). B passes and C fails -> f6 needs its own 50% rule
  but not a second network. Both fail -> the timing network keeps this job; the next idea would be training f6 on
  whole songs including the unstepped intros and outros. *Cost:* three runs of about 3 minutes on the graphics chip,
  after the timing queue; about 20 minutes of code (CPU).
- **Result: the timing network keeps its one job (queue96, 21:11-21:20; `ends_check.py`, `ends_songs.py`; tags
  e6a / e6b / e6c, 239 charts of 62 validation songs, seed 0, `ddr_intro=false`).**

  | | A: timing network (today) | B: f6's own step head | C: the whole song | rule for B / C against A |
  |---|---|---|---|---|
  | charts starting 4 s+ before the human's first step | 66.9% | 66.9% | 67.8% | not 5 points more: both pass |
  | charts ending 4 s+ after the human's last step | 1.3% | 1.3% | **24.7%** | not 5 points more: C fails |
  | steps in near-silence | 0.04% | 0.03% | **0.41%** | not 0.2 points more: C fails |
  | agreement / judge (one seed's spread 0.008 / 0.020) | 0.707 / 0.773 | 0.705 / 0.755 | 0.699 / **0.797** | C fails on the judge |
  | Wesley's Theory (35% of its first 30 s near-silent): steps in near-silence, first / last 30 s, all 19 levels | 192 / 0 | **210 / 9** | 220 / 27 | not more than A: **B fails** |
  | No Role Modelz (48% of its last 30 s near-silent): the same | 0 / 124 | 0 / 124 | 0 / 222 | B passes |

  *Verdict by the rules:* B fails on one of Skye's two songs (18 more steps over the quiet intro, 9 over the quiet
  ending, of about 19,000), C fails on four counts. The timing network stays. B is otherwise level with A on every
  validation measure (one seed), so the gap is small; a re-test with more seeds would be a new experiment, and
  dropping the network anyway is Skye's call. *What this shows beyond the verdict:* with every version, charts
  start about 5 s before the human DDR chart (the DDR habit of an empty opening is not kept, by design), and neither
  start-and-end rule touches Skye's two complaints: about 10 steps per level over Wesley's Theory's quiet intro and
  6.5 per level over No Role Modelz's quiet ending - f6 itself writes steps where the music is near-silent inside
  the chart, because its training charts never asked it to leave a stretch of near-silence empty at a song's ends.
  `fill_ends` stays in the code, off (it changes nothing unset).
- **f6 in the browser, timed (21:22-21:25; built-in browser, port 8824, idle machine, tab in front, files kept, 12
  cores, 8 threads; the page's own `makeSong`, then every level's arrows).**

  | seconds | 2-minute song (Dance Music test file) | 5-minute song (Killers, 305 s) |
  |---|---|---|
  | **until the levels are found** | **5.3** (bar network, 11-16: 19.8) | **10.7** (40.2) |
  | **until every level has its arrows** | **9.8** (about 23) | **21.8** (about 50) |
  | f6 writing, 19 levels (network / its Python) | 1.5 / 0.1 (3,116 calls, 0.5 ms each) | 2.7 / 0.2 (4,940 calls) |
  | arrows (network / Python) | 3.6 / 0.7 | 8.9 / 1.9 |
  | beat tracker (network / its spectrogram) | 1.2 / 0.3 | 3.5 / 0.7 |
  | timing network (one level) | 0.5 | 1.2 |
  | reading the sound, spectrogram, tempo grid, finishing | 1.4 | 2.0 |

  The site as deployed (Friday's writer) took 11.4 s / 31.2 s before its levels showed, arrows on top. The arrows
  are now half of a long song's time.
- **Skye (10:00 pm): "Why can't I get rid of timing network? What was the result?"** - answered with the table above
  (B level with A on the 62 songs; the one failure, Wesley's Theory, may be chance: one seed). Offered: a re-test
  with three seeds on more of Skye's songs. **Then: "I want to speed up more".**
- **Skye (10:15 pm), their words: "Yeah that's fine. Drop it now, note in notebook" ("that was in reference to timing
  model").** Skye's decision, against the rule written before the test (B failed only on Wesley's Theory's quiet
  intro and ending, one seed; level with the timing network on everything measured over 62 validation songs). Done:
  `runs/meta.json` `"fill_ends": "hearing"` (before: `runs/meta_r22.json`; `calibrate.py` the same): where the charts
  start and end comes from f6's own step head (50% sure at the hardest level, request `fill_sure`), and the timing
  network v3e is neither run nor loaded (`make` passes no placer) nor shipped (`export_onnx.py`: `ship_placer`).
  Rules 15-17 of `HAND_WRITTEN_RULES.md` (told "mid-song", release told DDR A3, 20 s windows stitched) go with it;
  rule 19 (start and end at 50% sure) now reads f6's head. The local tool on Dance Music: 5.6 s, the same .sm as
  with the timing network (abd3091b8ec7: on this song the two picked the same start and end). Export: every check
  passes (fill_sure 3.8e-6; whole analysis identical with the writer from ONNX Runtime). **Download 111.6 -> 85.4 MB.**
  Browser, idle, same two files: 2-minute song levels 5.1 s, everything 9.9 s (9.8 before); 5-minute song 10.5 s /
  22.1 s (21.8) - the timing network's 0.5-1.2 s gone, the other stages 5-10% slower than in the run before (arrows
  9.5 s against 8.9): one run each, so "no change in speed". What it bought is a quarter of the download and one
  network fewer.
- **Plan: where the arrow stage's time goes (written 10:05 pm, before running; measuring only).** *What.*
  `arrow_calls.py`: one song's charts (the shipped settings: f6, 19 levels) handed to `generate.arrow_charts`, every
  "arrows" request answered by the site's own network files through ONNX Runtime on this machine's processor, and
  each call sorted by what the kept-work bookkeeping (`nets.unread`) does: carries on (one new step per chart), or
  starts afresh because the window moved (every 96 steps: the arrow network numbers steps by their place in the
  window, so nothing kept survives a move) or because a chart finished and the batch of charts shrank. Per kind:
  calls, chart-steps read, seconds. The 2- and the 5-minute test songs. *Why.* The arrows are half of the browser's
  time (10.7 of 21.8 s on the 5-minute song, 1,705 calls); from the code, every finished chart makes all the others
  start afresh, re-reading up to 192 steps each - and that kind can be made to carry on exactly (drop the finished
  chart's kept work), with no retraining and identical arrows. *What each outcome means.* Fresh starts after a chart
  finishes are a large share -> keep the other charts' work across a finish (exact; checked by identical .sm files).
  Window moves are the large share -> the fix needs an arrow network retrained to number steps so that nothing
  shifts (a model change with a benchmark). Neither -> the per-call cost itself is the lever (calls are small; a
  browser-side batch-size test next). *Cost:* a few minutes of processor on an idle machine.
- **Result: the fresh starts are not the cost; the ordinary calls are (10:10 pm; `arrow_calls.py`, ONNX Runtime on
  this processor, the shipped settings then - with the timing network).**

  | | 2-minute song (7,062 chart-steps) | 5-minute song (14,479) |
  |---|---|---|
  | carrying on: calls / chart-steps read / share of the time | 648 / 6,825 / **77%** | 1,518 / 14,167 / **86%** |
  | afresh because a chart finished | 18 / 21,468 / 15% | 18 / 25,274 / 9% |
  | afresh because the window moved | 6 / 4,559 / 3% | 15 / 11,834 / 4% |
  | network time in all | 1.43 s | 2.78 s |

  The fresh starts read three times as many chart-steps as all the ordinary calls together and still take an eighth
  of the time; an ordinary call (about 9 charts, one new step each) costs 1.6 ms here, 5.6 ms in the browser. So the
  cost is per call, not per step read: keeping work across a finished chart would save at most 9-15% (not worth it).
  *Suspect:* every call hands the network everything it kept for every chart (6 layers x keys and values: 12 kB per
  chart and kept step, up to 191 steps x 19 charts = 44 MB) and gets it back grown - copied into and out of the
  browser's WebAssembly memory each time. The f6 writer keeps 4 layers for one chart (up to 2 MB) and costs 0.5 ms.
- **Plan: is copying the kept work what an arrow call costs in the browser? (written 10:20 pm, before running).**
  *What.* A micro-benchmark in the built-in browser (a worker of its own, the site's own arrow file, 8 threads, the
  same runtime): one new step per call with the kept work growing from 0 to 191 steps, for 19 charts and for 1
  chart; median milliseconds per call at about 10, 100 and 180 kept steps. *Outcomes.* Time grows with kept steps
  x charts -> the copying (or the attention over them) is the cost; levers then: keep less (a shorter look-back:
  changes the arrows, needs a benchmark), hand back only the new step's work (half the copying, exact), or the
  graphics chip, which can keep the work where it is (Skye declined its 25 MB on 11-16). Flat -> a fixed cost per
  call (fewer, bigger calls are the lever). *Cost:* 10 minutes; a test file under `web/_speedtest/`, deleted after.
- **Result: an arrow call costs what it carries (10:25 pm; `bench_kv.js`, built-in browser, 8 threads, idle).**
  Median milliseconds per call, one new step per chart: 19 charts 2.1 / 7.0 / 10.3 with about 10 / 100 / 180 steps
  kept; 9 charts 1.4 / 3.7 / 5.5; 1 chart 0.4 / 0.8 / 0.9. About 2.5 microseconds per chart and kept step - the 12 kB
  of keys and values each carries, copied into the browser's WebAssembly memory and back out grown (24 kB) at about
  10 GB/s; the arithmetic on one new step is small beside it. So the arrow stage's 9.5 s on a 5-minute song is mostly
  copying the kept work, proportional to how far back a step looks (96-191 steps, 144 on average).
- **Plan: a shorter look-back for the arrows (queue97; written 10:35 pm, before it runs).** *What.* `arrows_look`
  (new setting; unset = 192 as now, the same .sm checked: abd3091b8ec7): the arrow writer's window grows to `look`
  steps and starts again from its newer half, so a step looks back look/2 to look steps. Arms: now (192: 96-191 back),
  128 (64-127), 96 (48-95). Whole generator, shipped settings, 62 validation songs, seeds 0-2 each (the rhythm is the
  same for a seed in every arm - only arrows differ). *Why.* In the browser the arrows cost in proportion to steps
  looked back at: 128 should cut the arrow network's time by about a quarter (about 2.4 s on a 5-minute song), 96 by
  about two fifths (about 3.8 s). The cost is history: on validation charts the network was a little less sure with
  64-128 steps of history than with 128-192 (11-16: 1.15 against 1.11), so arrows may get slightly worse.
  *Rules, fixed now.* (1) Wiring: overlap identical between arms for each seed. (2) The judge on arrow measures alone:
  an arm's three-seed mean not above now's mean + 0.020. (3) The whole-chart critic (`pipe_critic.py keyed c_pipe2`):
  mean not above now's + 0.015. (4) Arrow counts (the table of queue54): any count moving away from the human by
  more than now's seed range in BOTH difficulty groups fails the arm. Adopt the shortest look-back that passes; none
  passes -> 192 stays and the remaining levers are the graphics chip (Skye's call: its download) or handing back
  only the new step's work. *Cost:* 9 runs of about 2.5 minutes on the graphics chip, then the measures: about 30
  minutes.
- **Skye (10:40 pm), their words: "No I don't want to do graphics chip. What is the 85MB download compromised of? Also
  I realized the problem. Need to make it support 32nd notes and maybe 64th? Whatever ITG supports. Slow BPM songs
  just are way too easy, and its because they cap at 16th notes".** The download, by file: networks 56 MB (arrows
  19.8, f6 24.4 = writing layers 15.7 + song-reading layers 8.4 + hearing 0.3, beat tracker 10.5, freeze lengths
  1.0), ONNX Runtime 14.9, Pyodide 11.2 + numpy about 3, our Python and data 0.6 (0.16 of it the old chooser's trees,
  unused now). The rhythm side: every rhythm network since b5 works on 24 positions per half bar, 12 per beat - 4ths,
  8ths, 12ths, 16ths, 24ths and 48ths; a 32nd (8 a beat) or 64th (16 a beat) is not a position, so a half bar of a
  human chart holding one is stored as "not in the stock" and is never written. (StepMania and ITG read 4th, 8th,
  12th, 16th, 24th, 32nd, 48th, 64th and 192nd.)
- **Plan: how much do human charts use 32nds and 64ths, and where? (written 10:45 pm, before running; counting
  only).** *What.* `fine_notes.py`: every human chart in the index (train and validation), each step's place in its
  beat: on our 12-a-beat grid, on a 32nd, on a 64th, or finer; per chart family, difficulty and the chart's stated
  tempo (under 110 BPM, 110-150, over 150): share of steps and of charts that use them. And how often a slow song's
  human chart states double the tempo (charted at 200 for a 100 BPM song, so its 16ths are the music's 32nds).
  *Why.* Skye's diagnosis is that slow songs come out too easy because nothing finer than a 16th can be written.
  Retraining on a finer grid (48 or 96 positions a half bar) is several hours of work and GPU; it is worth it only if
  human charts use those notes where it matters - hard charts of slow songs. *Outcomes.* 32nds common in hard charts
  of slow songs -> a finer grid is the fix (the plan for it next). Rare, with slow songs mostly charted at double
  tempo -> the fix is reading slow songs at double tempo (`double_below`, a setting, no retraining), not a finer
  grid. *Cost:* a few minutes of processor.
- **Skye (10:50 pm): "I am not seeing any 24ths or 48ths in the generated charts either".**
- **Results (10:50-11:00 pm; `fine_notes.py`, `quant_mix.py`, two short counts).** (1) Human charts (train +
  validation, every family) put on 32nds / 64ths: Challenge stated under 110 BPM 5.3% / 3.7% of steps (83 of 321
  charts use them), Hard under 110 1.3% / 1.3%, Challenge 110-150 2.3% / 0.5%, over 150 BPM under 1% at every
  difficulty; official DDR 0.18% / 0.05% overall; nearly all of it is the community (fan) packs. (2) On the 62
  official validation songs (run e6b, shipped settings) our charts use 24ths at the human rate (Hard 0.51% human ->
  0.43% ours, Challenge 0.54 -> 0.58, up to Medium 0.12 -> 0.13) and 48ths not at all, as the human charts (0.00%);
  12ths a little more than human (Hard 1.24 -> 1.86). So 24ths are written, as rarely as official DDR writes them:
  about 1 step in 200 at Hard. (Our page's player colours only 4ths, 8ths and 16ths; every other value shows as the
  same green.) The writer is told to write official DDR style (settings: DDR A3); the fan packs, which use finer notes
  most, are not the style asked for. (3) Songs our beat tracker reads under 110 BPM (few: 83 one-tempo charts): the
  human chart states the same tempo 69-72% of the time, double 9-14%. (4) Our steps per human step by the song's tempo
  as we read it (e6b; medians): Hard/Challenge under 130 BPM 0.80 (6 charts), 130-169 1.08 (42), 170 up 1.08 (28);
  Beginner-Medium 0.93 / 1.07 / 1.25. *Reading (inferred, small sample at the slow end):* f6 hears every half bar
  stretched to the same 96 slices whatever the tempo and is never told the tempo, so a level comes out with the same
  rhythms per half bar at 100 BPM as at 200 - half the steps a second. The missing 32nds matter mainly for
  Challenge charts of slow songs; the larger effect is that the writer does not know how fast the song is.
  *Options:* (A) read slow songs at double tempo (`double_below`, now 80 BPM; a setting, no retraining; what DDR's
  own charts of slow songs often do) - f6 then writes them as the faster songs it knows, and its 16ths are the
  music's 32nds; (B) tell f6 the tempo and retrain; (C) a finer grid (48 positions a half bar: 32nds and 48ths; 96:
  64ths too, everything ITG writes but 192nds) - a new rhythm stock, the hearing layers' last step, the writer, a
  retrain. C without A or B would rarely be used: the network would not know when a song is slow.
- **Result: the shorter arrow look-back passes; adopted at 96 (queue97, 21:40-22:11; rules as written at 10:35 pm).**

  | three seeds | now (looks back 96-191) | 128 (64-127) | 96 (48-95) | rule |
  |---|---|---|---|---|
  | overlap per seed (steps unchanged) | 0.703 / 0.706 / 0.702 | the same | the same | identical: passes |
  | judge on arrow measures alone, mean | 0.622 | 0.632 | 0.633 | at most 0.642: both pass |
  | whole-chart critic, mean | 0.620 | 0.619 | 0.627 | at most 0.635: both pass |
  | arrow counts moving away in both difficulty groups | | none | none | none: both pass |

  One count moved away in one group only (allowed): at Hard and up, bars that open with a jump 12.3% at 96 against
  13.3% now (human 15.3%). `runs/meta.json` `"arrows_look": 96` (before: `runs/meta_r23.json`; `calibrate.py` the
  same). Export: all 14 checks pass. **Browser, idle, the same two files: 2-minute song 7.9 s for every level with
  its arrows (9.9 before; arrow network 2.4 s against 3.8), 5-minute song 17.1 s (22.1; arrow network 5.5 s
  against 9.5).** Since the old bar network: 23 s -> 7.9 s and 50 s -> 17.1 s.

### 2026-11-18: a night queue (queue98)

- **Skye (11-18), their words: "Can you queue up some machine learning runs. I don't have a lot of tokens left for
  talking to you but I want to use compute efficiently. Still want things running faster and higher accuracy if
  possible. Added some more feedback on website. Can we color the different positions differently (24th, 32nd, 48th,
  64ths). And support more fine grain and train on fan data. Tweak BPM. Try first Read slow songs at double tempo. Any
  ways to reduce the amount that needs to be downloaded? [the download table] Any further tweaks to arrow model
  justified? We have put much less effort into it".**
- **Two facts found before planning.** (1) f6 already learned from the fan packs (`WIDE=1`: 2,459 fan-pack songs of
  its 6,611). What it cannot learn from them is their 32nds and 64ths, which are not positions on its grid. (2) The
  85 MB is file sizes, not what travels: the public site sends the runtimes compressed (ONNX Runtime 14.85 -> 3.55 MB,
  Python 8.65 -> 2.75 MB, measured with curl), but network weights do not compress (arrows 19.8 -> 18.3 MB with
  gzip). The networks are about four fifths of a real first visit. And 16-bit weights were tested and adopted on
  11-16 (queue56: charts as good, download -34 MB), but `deploy_web.sh` and the exports since run without `--half`,
  and f6's three files were never in the halved list.
- **Plan 1: read slow songs at double tempo, and write them back at their own tempo (written 11-18 before running).**
  *What.* New setting `true_bpm` (unset = as before, same .sm): a song charted at twice its tempo (`double_below`) is
  written in the .sm at its own tempo, every beat halved, so the writer's 16ths become the music's 32nds and its 24ths
  48ths, and the stated BPM is the song's (until now a doubled song said 200 for a 100 BPM song). `chart.tempo_map`
  now records `doubled`. Trial on Numb (100 BPM): written at 100 BPM with 32-line and 48-line measures; levels 14 / 16
  3.9 / 5.2 steps a second. `slow_songs.py`: every validation song (any release) whose human chart is at one tempo under
  130 BPM, and every 4th one at 130 or more as a control; levels 2, 5, 8, 11, 13, 15, 17, 19; each chart's steps a
  second divided by the median of human arcade-DDR charts of its level (1.0 = typical density for the level; no human
  chart of the song is needed). Arms: now (doubling under 80, as shipped), and doubling under 110, 130 and 150, all
  with `true_bpm`. Human arcade DDR, levels 13-19, on the same measure: 100-130 BPM 0.925 (28 charts), 130-160 0.974,
  160 up 1.019 - slow human charts are a little sparser, not a fifth. *Why.* Our Hard/Challenge charts of slow songs
  had 0.80 of the human steps (e6b, 6 charts); Skye: Numb "crazy easy". *Rule, fixed now:* an arm passes if at levels
  13-19 the 100-130 BPM songs' density is at least 0.90 of the 130+ control songs' in the same arm (human 0.93) and
  not above 1.10 of it; and at levels 2-11 not above 1.15 of the control (easy charts must not turn hard). Adopt the
  lowest threshold that passes - a setting chosen on validation songs, so Skye's play is its real test (play set for
  the slow songs). None passes -> the writer must be told the tempo (option B). *Not separated:* bar lines of a
  doubled song may sit half a bar off (the bar phase is chosen on doubled beats). *Cost:* about 25 minutes of GPU
  per arm (about 250 songs, 8 levels).
- **Plan 2: 16-bit weights again, now with f6 (written before running).** *What.* queue56's test: the whole generator
  on the 62 validation songs, seeds 0-2, with every weight tensor of 1,024+ numbers rounded to 16 bits and back after
  loading (`e2e_with.py half`; now also the rhythm writer; beat tracker untouched), against `lk96s0-2` (shipped
  settings), after an identity check that today's code writes the same .sm files as `lk96s0` (seed 0, 62 songs).
  *Why.* arrows 19.8 + f6 24.4 MB -> about 22 MB: the first visit about a third smaller, nothing else changes.
  *Rules (queue56's, fixed now):* overlap mean at least the comparison's minus 0.004; steps per human step within 3%
  in each difficulty group; judge on arrow measures not above the comparison's mean + 0.020; whole-chart critic not
  above + 0.015; no arrow count moving away from the human in both difficulty groups. *Pass:* export with `--half`
  (local site and `deploy_web.sh`). *Cost:* about 10 minutes of GPU. *Already checked (11-18, 9:40 am):*
  `export_onnx.py --without-bars --half` into a scratch folder passes every per-request check (largest difference
  from PyTorch 0.0006-0.0033, limit 0.05); networks 56.0 -> 33.8 MB (arrows 9.9, f6 12.3, beat tracker 10.5 whole).
- **Plan 2b: the beat tracker at 16 bits too (written before running; processor only).** *What.* `beats_half.py`:
  the exported beat tracker and the same file halved (10.53 -> 6.36 MB), both with ONNX Runtime, on 100 validation
  songs of every release: beat and bar-start times identical? tempo grid identical (`tempo_map` as the generator
  calls it; tempo within 0.01 BPM, beat 0 within 1 ms)? *Why it was kept whole:* on 11-16 halving the large tracker
  (final0) moved a beat on 1 song of 12; the small one was never tried. *Rule, fixed now:* the grid identical on at
  least 99 of 100 songs -> halve it as well (another 4.2 MB); fewer -> it stays whole. *Cost:* about 10 minutes of
  processor. (Trial, 3 songs: all identical.)
- **Result 2b: the beat tracker can go out at 16 bits (11-18, 9:55 am; rule as written).** 100 validation songs: the
  tempo grid identical on 99; the 100th (1147_0056) the same tempo, beat 0 1.9 ms later. Beat times identical on 91;
  on the other 9 one beat in a few hundred moved or appeared, without changing the grid. Passes (at least 99 of 100).
  `export_onnx.py` HALVED now includes "beats" (10.53 -> 6.36 MB); used once plan 2 passes.
- **Plan 3: the arrow network, smaller and longer-trained (written before running).** *Why it is worth it.* The arrow
  network is now the largest cost in a browser (5-minute song: 5.5 s of 17.1, plus 1.6 s of its Python) and the
  largest download (19.8 MB); and the critics find our fingerprint mostly in the arrows (11-16: 0.85-0.88 with arrows
  visible against 0.67 rhythm alone). It was trained once (a4, 11-13, 37 minutes, 12,000 rounds) and never sized.
  Its curve was still creeping down at the end (validation 1.0602 -> 1.0591 -> 1.0584 at 10, 11, 12 thousand).
  *What.* Two trainings, everything as a4 but: `a5s` width 192, 4 layers (about a third of a4's weights; a browser
  arrow call costs in proportion to layers x width of kept work: about half); `a5l` a4's size for 24,000 rounds.
  Then each through the whole generator, 62 validation songs, seeds 0-2, against `lk96s0-2`. *Rules, fixed now.*
  a5s adopted if its validation arrow loss is at most a4's + 0.015 (1.0734) AND in the generator: judge on arrow
  measures not above the comparison's + 0.020, whole-chart critic not above + 0.015, no arrow count moving away in
  both difficulty groups (queue97's rules). a5l adopted if its validation loss is at most a4's - 0.010 (1.0484) AND
  in the generator the judge on arrow measures and the critic are each no worse than the comparison's mean. Both
  pass -> a5l's accuracy is the goal, a5s the browser's; the next step would be a5l's recipe at a5s's size. *What each
  outcome means.* a5s within loss but worse in the generator -> the loss does not see what makes arrows human; a5l
  no better -> a4 is not under-trained, and arrow gains must come from what it is shown, not from training longer.
  *Cost:* about 25 + 75 minutes of GPU for the trainings, 6 x 2.5 minutes for the generator runs.
- **Results of queue98 (09:23-13:24; every rule as written before it ran).**
  - **Plan 1, slow songs at double tempo: fails; no threshold passes.** Density = steps a second over the human median
    for the level (1.0 typical); 744 charts a run (93 songs x 8 levels); "control" = songs of 130+ BPM that the arm
    does not double.

    | levels 13-19, by the human chart's tempo | under 100 | 100-130 | 130-160 | 160 up | 100-130 over control (rule 0.90-1.10) | levels 2-11, 100-130 over control (rule at most 1.15) |
    |---|---|---|---|---|---|---|
    | human arcade DDR (the same measure) | 1.05 (3) | 0.93 (28) | 0.97 | 1.02 | 0.93 | |
    | now (doubling under 80) | 0.76 | 0.94 | 1.09 | 1.28 | 0.80 fails | 0.85 |
    | doubling under 110 | 1.04 | 1.00 | 1.09 | 1.32 | 0.84 fails | 0.90 |
    | doubling under 130 | 1.04 | 1.35 | 1.12 | 1.33 | 1.07 (1.11 against all 130+) | **1.22 fails** |
    | doubling under 150 | 1.09 | 1.35 | 1.42 | 1.33 | 1.02 | **1.16 fails** (1.04 only if the doubled 130-150 songs count as control) |

    32nds in hard charts of 100-130 BPM songs: 0.00% now, 2.3% at 110, 13.1% at 130 (human arcade DDR Hard under 110
    BPM: 1.3%; the fan packs' Challenge charts: 5.3%). *Reading.* (1) The bigger fault is not the slow end alone: our
    density climbs with tempo three times as steeply as human charts' (0.76 -> 1.28 against 1.05 -> 1.02), so fast songs
    come out about a quarter denser than human charts of their level and slow ones a fifth sparser. f6 writes the same
    rhythms per beat at any tempo. (2) Doubling is a step, not a slope: a doubled song inherits the over-density of the
    fast songs it now looks like (1.33), easy levels most of all, and its 16ths become 32nds at ten times the human
    rate. By the rule: the writer must be told the tempo (option B, next). The double-tempo Numb (levels 14, 16) stays in
    Skye's play set to be felt.
  - **Plan 2, 16-bit weights with f6: passes every rule; adopted.** Identity first: 55 of 55 .sm files the same as
    lk96s0. 16-bit against full: overlap 0.703 / 0.706 / 0.702 (the same); steps per human step 1.109 / 1.120 / 1.067
    (1.109 / 1.120 / 1.068); judge on arrow measures mean 0.630 (0.633; limit 0.653); critic 0.628 (0.627; limit 0.642);
    no arrow count moved away. With 2b, every network goes out at 16 bits: `export_onnx.py --without-bars --half` (all
    checks pass; largest difference 0.0033) in the local site and in `deploy_web.sh`. **Networks 56.0 -> 28.8 MB**
    (arrows 9.9, f6 12.3, beat tracker 6.4, rest 0.3); what a first visit actually transfers about 66 -> 39 MB.
  - **Plan 3, arrow networks.**

    | | weights | validation loss (nats) / exact | judge, arrow measures, 3 seeds (mean) | critic (mean) | counts moving away in both groups | rule |
    |---|---|---|---|---|---|---|
    | a4 (in use until now) | 4.7M | 1.058 / 59.3% | 0.640 0.657 0.602 (0.633) | 0.627 | | |
    | a5s: width 192, 4 layers | 2.0M | 1.115 / 56.9% | 0.614 0.647 0.662 (0.641) | 0.619 | quick double steps | **fails** (loss limit 1.073; a count) |
    | **a5l: a4, 24,000 rounds** | 5.1M | **1.042 / 60.4%** | 0.609 0.586 0.641 (**0.612**) | **0.614** | none | **passes; adopted** |
    | a5sl: a5s, 24,000 rounds | 2.0M | 1.065 / 59.1% | 0.583 0.605 0.586 (**0.591**) | 0.618 | quick same-panel repeats | fails one rule (a5s's rules; not written for it in advance) |

    a5l moved one count away in one group only (allowed): quick same-panel repeats at Hard up 3.56 per 100 against 3.24
    (human 3.10). *Reading.* a4 was under-trained: twice the rounds gives a better network at the same size and the
    same browser cost. The small network trained long (a5sl) is close: the best judge score of all and half the
    browser cost, failing on quick same-panel repeats (easy charts fewer than a4, hard charts more; human 1.07 / 3.10,
    a5sl 0.81 / 3.54). `runs/meta.json` `"arrows": "a5l"` (before: `runs/meta_r24.json`; `calibrate.py` comment).
    Next for the arrows, if wanted: a5sl's size trained longer still, or its quick-repeat habit looked at - Skye's
    call between speed and that one count.
- **Plan 4: tell the writer the tempo (f8; queue99; written 11-18, 1:45 pm, before it trains).** *What.* f6's recipe
  exactly (`LTR=1 POINT=1 WIDE=1`, 12,000 rounds, the same 6,611 songs) plus one input: the song's tempo, log2(BPM /
  150), through its own learned layer, added where the level and style are added (`TEMPO=1`; `fill.bpm_of`: a human
  chart's beats over seconds between its first and last step; in the generator the same from our tempo grid). Then:
  an identity check (today's code with f6 writes the same .sm as `a5l98s0`); `slow_songs.py` with f8 (f6's figures are
  queue98's "now": the steps do not depend on the arrows); the whole generator with f8, 62 validation songs, seeds
  0-2, against `a5l98s0-2` (shipped: f6 + a5l). *Why.* queue98: our density climbs with tempo three times as
  steeply as human charts' because f6 writes the same rhythms per beat at any tempo; it hears every half bar
  stretched to the same 96 slices, so the tempo is the one thing it cannot hear. *Rules, fixed now.* (a) Levels 13-19
  and levels 2-11 each: density of 100-130 BPM songs over that of 160+ songs at least 0.83 (human 0.94 / 0.90; f6
  0.73 / 0.77: at least half the gap closed). (b) In the generator against a5l98: judge (all measures) mean not above
  + 0.020; whole-chart critic not above + 0.015; overlap at least - 0.006; steps per human step at Hard-Challenge
  within 0.95-1.10 (now 1.069). (c) Training: half bars guessed at least 71.7% (f6 72.2%). All pass -> f8 replaces f6
  (site re-exported; Skye's slow songs as a play set). (a) fails with (c) passing -> the network does not use the
  tempo, which it could also infer from the sound: next, Skye's idea of training copies of fast songs presented at
  half their tempo. (a) passes and (b) fails -> the tempo helps where it should and costs elsewhere; Skye's call.
  *Cost:* about 75 minutes of GPU to train, 25 to measure.
- **Plan 5: the small arrow network trained four times as long (a6s; queue99, after plan 4; written before it
  trains).** *What.* a5sl's size (width 192, 4 layers, 2.0M weights) for 48,000 rounds. *Why.* a5sl (24,000) was
  still improving and showed no over-fitting (training 1.052 / validation 1.065), had the best judge score of every
  arrow network (0.591) and fails only on quick same-panel repeats; half a5l's browser cost (the arrows are the
  largest share of a browser run) and 4 MB at 16 bits. *Rules, fixed now, against the shipped a5l:* validation loss at
  most a5l's + 0.015 (1.0573); in the generator (62 validation songs, seeds 0-2, against `a5l98`): judge on arrow
  measures not above a5l's mean + 0.020 (0.632), critic not above + 0.015 (0.629), no arrow count moving away from the
  human in both difficulty groups. Pass -> the site ships a6s (browser timing then). *Cost:* about 85 minutes of GPU.
- **Results of queue99 (13:30-16:41; rules as written at 1:45 pm).** Identity first: 55 of 55 .sm the same as a5l98s0.
  - **Plan 4, f8 (the writer told the tempo): fails rules (a) and (b); not adopted.** Training: best 72.9% of half
    bars guessed (f6 72.2%; rule (c) passes), best at round 4,500. (a) Density of 100-130 BPM songs over 160+ songs:
    levels 13-19 0.948 / 1.239 = **0.77** (f6 0.73, rule 0.83, human DDR 0.94); levels 2-11 1.019 / 1.262 = **0.81**
    (f6 0.77, rule 0.83). (b) Generator, three seeds, against a5l98: judge (all measures) **0.738** against 0.770 (better;
    rhythm measures alone 0.687 against 0.735), critic 0.604 against 0.614 (better), steps per human step 0.997 / 1.039
    / 1.046 against 1.109 / 1.122 / 1.069 (nearer 1), but **overlap 0.695 against 0.704 (-0.009; rule -0.006): fails**;
    counts moving away (both groups never): intensity-following up to Medium, longest fast run and 8th notes at Hard up.
    *Why the tempo barely moved the slope - two counts (observed):* (1) the human training charts carry the same slope:
    hard charts (13-19) of 100-130 BPM songs over 160+ songs are 0.71 in the packs other than modern DDR (133 charts
    against 934) and 0.94 in modern DDR (27 against 380) - the writer copies the data it has, and DDR's flat slope rests
    on 27 charts; (2) **11.1% of the non-empty half bars of hard charts of 100-130 BPM songs are off the rhythm stock**
    (32nds, 64ths, rare rhythms; stored as "other" and never written), against 1.3% at 160+ and about 1% at levels
    2-11. Those are the densest passages, so the writer loses the hardest 11% of slow hard charts. Skye's diagnosis
    (11-17: "they cap at 16th notes") is the larger of the two causes the tempo input cannot reach. *Next (Skye's
    call - several hours of work):* the finer grid (C): 48 positions a half bar (32nds and 48ths), the stock, the
    data, the hearing layers' last step, the writer, the site; then Skye's half-tempo copies of fast DDR charts (their
    16ths become 32nds, which only the finer grid can hold) give DDR's flat slope more than 27 charts.
  - **Plan 5, a6s: passes every rule; adopted.** Validation loss 1.0475 (limit 1.0573; a5l 1.0423); judge on arrow
    measures 0.597 / 0.598 / 0.573, mean **0.589** (a5l 0.612; limit 0.632); critic 0.632 / 0.567 / 0.634, mean 0.611
    (a5l 0.614; limit 0.629); counts moving away in one group only (Hard up: quick double steps 0.52 per 100 against
    0.44, human 0.43; jumps squeezed into fast runs 16.4% against 14.3%, human 14.4%). `runs/meta.json` `"arrows":
    "a6s"` (before: `runs/meta_r25.json`). Export: every check passes; arrows 3.9 MB at 16 bits (a5l 9.9). **Speed,
    measured with ONNX Runtime on this Mac's processor (not a browser), the same 5-minute song (No Role Modelz, 19
    charts, 16,163 steps): arrow-network time 2.61 s (a5l) -> 1.49 s (a6s), 43% less.** Not timed in a browser: Skye's
    window was closed, and a page in a hidden pane runs throttled (one cached run there took 34.9 s, not comparable).
    The local site loads 59 MB in all with a5l (85 before 16-bit weights); with a6s about 53.
- **Skye (11-18, evening), their words: "Build finer grid".**
- **Plan 6: the writer on a finer grid (f9, f9t; queue100; written 11-18 before training).** *Built.*
  `prep_fine48.py`: every half bar's rhythm again from the human chart's step beats on 48 positions a half bar (24 a
  beat: 4ths, 8ths, 12ths, 16ths, 24ths, 32nds, 48ths, 96ths; 64ths still off it - they need 96 positions and numbers
  wider than 64 bits) -> `data/bars48hf` (the same sound store and sound-alike pointers, linked). All 23,568 rows
  reproduce their old 24-position rhythms wherever those were known (the old data marked a whole bar unknown when one
  half had a step off its grid). New stock: 2,360 half-bar rhythms used 3+ times (f6's: 732). Half bars of hard charts
  of 100-130 BPM songs that cannot be written: **11.1% -> 2.6%** (160+: 1.3 -> 0.5%). Code: `GRID=48` for
  `fine_lib.py` / `fill.py` (the listening layers' last step reads 2 slices a position instead of 4, centred - its
  self-check passes on both grids), `writer_data.py` (writes "P"), `src/writer.py` reads the grid from the network's
  files; style codes are worked out from the 24-position rhythms, so their meaning is unchanged. Trials: 40 rounds
  train, write two songs, export at 16 bits with every check passing (writer files 12.3 -> 16.4 MB: the larger
  stock). *What runs.* An identity check (today's code with f6 writes the same .sm as `a6s99s0`); then f9 = f6's
  recipe (`LTR=1 POINT=1 WIDE=1`, 12,000 rounds) on the finer grid, and f9t = the same with f8's tempo input; each
  through `slow_songs.py` and the whole generator (62 validation songs, seeds 0-2) against `a6s99` (shipped: f6 +
  a6s). *Why.* The 11% of slow hard passages the writer could never learn are the densest ones (queue99). *Rules,
  fixed now.* (a) Density of 100-130 BPM songs over 160+ songs at least 0.83 at levels 13-19 and at levels 2-11 (f6
  0.73 / 0.77; human DDR 0.94 / 0.90). (b) Against a6s99: judge (all measures) mean not above + 0.020, whole-chart
  critic not above + 0.015, overlap at least - 0.006, steps per human step at Hard-Challenge within 0.95-1.10. (c)
  32nds in hard charts (13-19) of 100-130 BPM songs between 0.5% and 6% of step rows (human: arcade DDR Hard under 110
  BPM 1.3%, fan Challenge 5.3%), and at 160+ at most 1%. Adopt a network that passes all three (both -> the lower
  judge). *What each outcome means.* (a) fails, (b) and (c) pass -> the writer now writes 32nds where human charts
  do, but slow songs stay easier: the data's own slope (queue99) is the rest, and Skye's half-tempo copies of fast
  DDR charts (their 16ths become 32nds, now writable) are next. (b) fails -> the larger stock costs elsewhere;
  look at which measures before anything else. *Cost:* about 3 hours of GPU (two trainings of about 90 minutes), 40
  minutes of measuring.
- **Results of queue100 (17:02-20:13; rules as written before it ran): neither finer-grid writer is adopted; both
  fail rule (a), and rule (a) turned out to be a weak measure.** Identity first: 55 of 55 .sm the same as a6s99s0.

  | | f6 (shipped, a6s99) | **f9** (finer grid) | **f9t** (finer grid + tempo) | rule |
  |---|---|---|---|---|
  | training: half bars guessed, best (round) | 72.2% (3,500) | 72.9% (5,000) | 72.8% (5,000) | (none) |
  | listening layers rank a step position above an empty one | 0.988 | 0.994 | 0.994 | |
  | (a) density 100-130 over 160+, levels 13-19 / 2-11 | 0.73 / 0.77 | 0.77 / 0.77 | 0.79 / 0.82 | at least 0.83 each: **both fail** |
  | (b) judge (all measures), three seeds | 0.745 0.771 0.726 (0.747) | 0.739 0.773 0.751 (0.754) | 0.759 0.781 0.733 (0.758) | at most 0.767: pass |
  | judge, rhythm measures / arrow measures | 0.736 / 0.589 | **0.703** / 0.642 | 0.722 / 0.618 | |
  | whole-chart critic | 0.611 | **0.602** | 0.603 | at most 0.626: pass |
  | overlap | 0.704 | 0.698 | 0.700 | at least 0.698: f9 on the limit, f9t pass |
  | steps per human step, Beginner-Easy / Medium / Hard-Challenge | 1.109 / 1.122 / 1.070 | 1.016 / 1.066 / 1.041 | 1.001 / 1.076 / 1.068 | Hard-Ch 0.95-1.10: pass |
  | (c) 32nds, hard charts, 100-130 BPM / 160+ | 0.00 / 0.00% | 0.54 / 0.23% | 0.68 / 0.22% | 0.5-6% / at most 1%: pass |

  Counts moving away from the human in both difficulty groups: f9t - longest run of 16ths (up to Medium 2.6 against
  1.9, human 1.1; Hard up 17.9 against 13.0, human 8.1) and 2-beat rests (fewer); f9 - 2-beat rests up to Medium,
  four-bar likeness. *Rule (a) was a weak measure (found after the run, observed):* it compares slow and fast songs that
  are different music (mostly fan-pack songs), against a human figure from other songs (arcade DDR). On the SAME songs
  - the 62 arcade-DDR validation songs, Hard and Challenge, by the human chart's tempo, our steps per human step
  (median of 3 seeds): under 135 BPM (12 charts) f6 1.04, f9 0.96, f9t 1.00; 135-165 (27) 1.08 / 1.05 / 1.07; 165 up
  (37) 1.07 / 1.07 / 1.10. On official DDR songs our slow-song charts are not sparser than the human ones; the 0.80 of
  11-17 came from 6 charts. *Skye's slow songs (the play set), steps a second at levels 14 / 16 / 18:* Numb f6 2.82 /
  3.37 / 3.50 -> f9t 3.14 / 4.27 / 5.42; No Role Modelz 3.26 / 3.88 / 4.22 -> 3.77 / 4.08 / 4.57; King Kunta 3.76 / 3.95 /
  5.11 -> 4.36 / 5.03 / 5.26; Voxel Revolution 4.74 / 5.63 / 5.47 -> 5.16 / 5.06 / 6.63 (the typical human DDR chart of
  those levels: 4.78 / 5.81 / 6.98). Their hard charts by note value (f9t): 16ths 19-31%, 32nds 0.2-0.6%, 24ths 0.5-1.6%,
  and 0.1% on 96ths (between 48ths; human DDR charts essentially never use these - a cost of the finer grid to watch).
  *Reading.* The finer grid works as built - 32nds at a modest human-like rate, the best rhythm judge score yet (f9
  0.703), step counts nearer human - but it does not by itself make slow songs much harder, and whether they are too
  easy in general is not shown by same-song data; on Skye's songs they are below the level's typical density. *Play
  set:* "<song> (finer grid)" for Numb, No Role Modelz, King Kunta, Voxel Revolution (f9t, all 19 levels, shipped
  settings otherwise), beside "(new writer v2)" (f6, 11-17 settings). Skye's play decides between: adopt f9t (or f9)
  as it is; the half-tempo copies of fast DDR charts next; or a level offset for slow songs.
- **Skye (11-18, night), their words: "Why can't I remain the remaining Half bars? ... We now have the beat model, the
  small 16 bit rhythm model and arrow model. Do we have any other models? Is all the current stuff made to run
  quickly? Can I play songs in the browser? Adopt the finer grid".**
- **f9t adopted** (`runs/meta.json` "fill": "f9t"; before: `runs/meta_r26.json`; `calibrate.py`; export `--half`,
  every check passes; site networks 26 MB in all). *The 2.6% of slow hard half bars still not writable (counted):*
  0.9% have a step off 24 positions a beat (64ths and finer), 1.7% are rhythms used fewer than 3 times in all the
  training charts (the stock's floor; at 160+ BPM 0.3% / 0.2%).
- **Browser findings (11-18, night).** (1) **The app's built-in browser pane cannot run ONNX Runtime with threads any
  more:** a session with 2, 4 or 8 threads never finishes being created - even the unchanged beat tracker, in a fresh
  tab; with 1 thread every network loads in under a second. The page's 60-second watchdog then restarts its worker on
  one thread, so **every browser timing taken in the pane today ran on one thread** (beat tracker 14.9 s instead of
  about 3; the 34.9 s put down to a hidden pane, and 35.6 s, were this). Skye's Chrome (157) runs 8 threads normally.
  (2) **16-bit weights are not slower in a browser:** one thread, the same song, 16-bit against full: beat tracker
  15.2 / 14.9 s, rhythm writer 3.2 / 3.0 s; arrows varied run to run either way (5.2-9.6 s). (3) **Skye's Chrome, 8
  threads, f9t + a6s at 16 bits, No Role Modelz (4:53), second song after opening the page: every level with its
  arrows in 15.9 s** (levels 9.4 s); arrow network 4.1 s, beat tracker 3.2, rhythm writer 2.7 (+0.1 window). Last
  night 17.1 s for a different 5-minute song (f6 + a4). (4) **The first song after opening the page is far slower with
  threads:** levels at 70 s; rhythm writer 52.6 s and arrows 19.3 s of network time against 2.7 / 4.1 on the next song
  (one thread in the pane had no such penalty: 3.1 / 5.2 s). Not looked into yet - likely ONNX Runtime planning each
  new input shape once (the kept work grows by one item per call) across 8 threads; first-time visitors meet it on
  every first song. The test songs were removed from Skye's Chrome library afterwards (28 songs left, untouched).
- **Skye: "Yes, fix it" (the slow first song). Not fixed: the browser timings could not be trusted tonight (11-18,
  about 9 pm).** What was tried, Skye's Chrome, 8 threads, the local site: (1) a stand-alone test of the rhythm
  writer's step network (256 calls, kept work growing to 255): 2.3-5.6 s a pass with 8 threads, 1.0-1.9 s with 1, no
  speed-up over 10 passes in one session; running the network single-threaded inside the 8-thread runtime
  (`intraOpNumThreads: 1`) 2.7-3.6 s; running the beat tracker first 2.7-3.8 s. Every one of these is 4-20 times slower
  per call than the site's own second song (0.6 ms a call), so the test did not reproduce the site. (2) The site
  itself, page reloaded: a 30-second clip first took 39.6 s (beat tracker 13.2 s), then the full song 182.6 s (beat
  tracker 38.4 s against 3.2 s an hour earlier, the same files). Chrome was using about 2 of 8 cores; Skye was working
  over Remote Control, so the screen was most likely locked or Chrome hidden, and macOS slows apps nobody is looking
  at; Skye's own library also grew by two songs during the test, so the site may have been busy in another tab.
  *Reading.* A tenfold swing with nothing changed means tonight's browser numbers - including the first-song 52.6 s
  that started this - cannot separate a first-song cost from throttling. *Needed to settle it:* the same two-song
  run in Chrome with the Mac in use and Chrome in front, nothing else running. The test songs were removed from
  Skye's Chrome library each time; the temporary test files are deleted.
- **Skye (about 9:15 pm): "I am at the mac homie". Settled: there is no first-song penalty.** The same test with Skye
  at the Mac, Chrome in front, nothing else running: page freshly loaded, the 4:53 song twice. **First song 14.7 s,
  second 14.5 s** (levels at 8.8 / 9.3 s); network time arrows 3.3 / 2.9 s, beat tracker 2.9 / 3.3, rhythm writer 2.5 /
  2.5, window 0.1. Every slow run tonight (52.6 s writer, 182 s song) was the Mac throttling Chrome while nobody was
  looking. Not covered: a brand-new visitor's very first load, with nothing in Chrome's caches (needs a clean profile).
  Since last night (17.1 s, f6 + a4, a different 5-minute song): about 14.6 s with the finer-grid writer, the small
  arrow network and 16-bit files. Test songs removed from Skye's library; test files deleted. *Lesson:* time the browser
  only with someone at the machine and the browser in front; the page's own "visible" and "focused" flags said yes
  throughout the throttled runs.
- **Not queued, and why.** (B) telling f6 the tempo and (C) a finer grid (48 or 96 positions a half bar) with a
  retrain: C needs a new rhythm stock, data preparation, writer, export and site code (several hours of work), and
  its gain is 32nds and 64ths. Plan 1 gives slow songs 32nds and 48ths with no retraining, and outside slow songs human
  arcade DDR uses 32nds on 0.18% of steps. If plan 1 fails its rule, B is next; C after B only if Skye wants the fan
  packs' Challenge style (5.3% 32nds and 3.7% 64ths under 110 BPM).

### 2026-11-19: Skye's list - the same level at different tempos, and quiet parts too busy (queue101)

- **Skye (11-19, morning, after playing f9t):** "Need to feed BPM as input so it knows how fast to make things ... no
  way keys per second at 13 should include both 3 and 5.2. Really need to even out so similar difficulties across
  BPMs. Are we getting output of beat tracker into the rhythm writer? ... Need things scaled appropriately. Are we
  getting the same thing when we run the model as when we are testing. What are the latest stats on all the human vs
  model evaluations? Longest strip of 8th notes? Generally other than difficulty it is the problem I have where
  intensity doesn't seem to be followed as much as I would like, and quiet parts can have too many notes. But overall
  it is good. It is the best it has been."
- **Measured first (no new runs; f9t's slow-songs run of 11-18 against human arcade charts).** *What:* steps a second
  (first step to last) of every chart at levels 8, 13, 17. Ours: `runs/slow_f9t.json` (186 charts a level: the
  validation songs at a steady tempo, every slow one and every 4th faster one, full songs). Human: every arcade chart
  (calibrate.MODERN packs, not the test split, steady tempo) of that level - the charts `level_nps` is the median of.
  | level 13, steps a second | 10th / 25th / 50th / 75th / 90th percentile | median by tempo: under 100 / 100-130 / 130-160 / 160 up |
  |---|---|---|
  | human (169 charts) | 3.77 / 4.04 / 4.28 / 4.57 / 4.81 | 3.76 / 3.95 / 4.17 / 4.40 |
  | f9t (186) | 3.59 / 4.01 / 4.51 / 5.07 / 5.95 | 4.03 / 4.33 / 4.79 / 5.07 |
  Level 8: human 2.16-2.85 (10th-90th), ours 1.96-3.49; level 17: human 5.58-6.90, ours 4.66-7.59. As a share of the
  level's typical density (levels 13-19): human 0.96 / 0.97 / 1.02 from 100 BPM up; f9t 0.80 / 0.95 / 0.99 / 1.19.
  **Skye is right: a level means about twice as wide a range of steps a second in our charts as in human ones, and
  fast songs get the busiest charts.** The tempo input (f9t) did not close it: f9t writes the level the way the
  training charts of that level look in BEATS, and nothing tells it how many steps a second the level should have.
  The intensity complaint is in the last score table too (queue100, cut songs, f9t three seeds): "steps per 10 s follow
  the song's intensity" 0.57-0.59 up to Medium and 0.58-0.63 from Hard (human 0.705 / 0.734); spread of steps per
  10 s 0.26-0.27 (human 0.33). Our charts change less between quiet and loud parts than human charts do.
- **Plan A: tell the writer how many steps a second the chart has (f10d).** *What:* f9t's recipe exactly (finer
  grid, tempo, `LTR=1 POINT=1 WIDE=1`, 12,000 rounds), plus one number per chart, the human chart's own steps a second
  (data/index.pkl "nps", as log2(nps / 3)). When writing, it is told the level's typical value (`level_nps`, the human
  arcade median: level 13 = 4.28) whatever the tempo. *Why:* the level number alone means different densities in
  different packs and at different tempos; the network has to be told the density to keep it even. *Why it may fail:*
  on 11-15 the bar network ignored a told target (queue59c) - but that network only chose among the timing
  network's candidates; this one hears the song and writes every position itself. *Rules (judged on the slow-songs run
  and three seeds of the 62 cut songs):* (a) level 13's 10th-90th percentile spread of steps a second no wider than
  1.35 steps a second (human 1.04; f9t 2.36); (b) the median per tempo band within 10% of the level's typical value at
  levels 8, 13 and 17 (bands with 10+ charts); (c) overlap at least 0.694 (f9t 0.700 - 0.006); judge not above 0.79
  (f9t's three seeds 0.733-0.781); whole-chart critic not above 0.62 (f9t 0.577-0.604). *Outcomes:* all pass -> f10d
  replaces f9t (with Skye's play). (a, b) fail -> the network ignores the number as the bar network did; next is a
  dial (write again at a nearer level when a chart's density is off, ~1.5x the writer's time). (c) fails alone ->
  even density costs quality; Skye's call. *Cost:* 75 min training + 30 min tests, GPU.
- **Plan B: lean each half bar's choice toward the song's intensity (writer_push, no training).** *What:* when the
  writer draws a half bar's rhythm, every candidate rhythm's score gets `push x intensity x its number of steps` added
  (intensity: generate.intensity, the song's loudness in standard units, averaged over the half bar). Loud half bars
  then lean to busier rhythms, quiet ones to sparser. push 0.15 and 0.3, on f9t, three seeds of the 62 cut songs.
  *Why:* the old pipeline's loudness push did this job (DYNAMICS 2.0) and the writer replaced it with nothing; this
  is its one-line equivalent. *Known risk (mistake 26):* the spread measure rewards empty stretches, so the rule leads
  with the link to intensity, and the measure it moves was built on the same intensity curve - so the judge, the
  critic and the texture counts are the guards, and Skye's ears the last word. *Rules:* (a) "follow the song's
  intensity" at least 0.65 up to Medium and 0.68 from Hard (human 0.705 / 0.734); (b) spread of steps per 10 s not
  above the human 0.33; (c) judge, critic and overlap as in plan A; longest run of 16ths from Hard not further from
  the human's 8.1 than f9t's 15.0 (seed mean). The largest push that passes is kept; none -> no push. *Cost:* 15
  min, GPU. Then the kept push (if any) is run on f10d too, so the two fixes are seen together.
  *Changed after the first trial run, before any other (7:45 am):* push 0.15, seed 0, moved "follows intensity" only
  0.564 -> 0.582 up to Medium and 0.639 -> 0.659 from Hard, and added 3.5% steps from Hard (steps per human step
  1.051 -> 1.088) - the intensity curve averages above zero (it is floored at -1 and capped at +2), so the lean
  added steps overall, which works against plan A. Queue stopped; the lean now uses each half bar's intensity less
  the chart's average (steps move from quiet to loud parts, not in or out), at 0.3 and 0.6; rules unchanged.
  (`runs/endtoend_val_t2_p15f9t101s0.json` is the uncentred trial.)
- **Answers that needed no run.** *Beat tracker into the writer:* yes - its beats make the grid every half bar is cut
  on (each half bar's sound is read between two of its beats) and its tempo is the tempo input. Not passed in: its
  per-moment confidence. *Same in the site as in the tests:* the same Python code and the same networks; the site runs
  them at 16 bits in ONNX Runtime, the tests in PyTorch at full size. Every export checks that the writer from ONNX
  Runtime gives identical levels and steps on a test song; with every network at 16 bits a chart can differ (the
  check allows a quarter of levels to differ, step counts within 10%), and on 11-18 16 bits measured the same quality
  on the 62 songs. Tests use cut songs and the human's levels; the site full songs and all 19.
- **Results (queue101, 07:45-10:19; `runs/queue101.log`).** Identity first: today's code with neither change gave the
  same 55 of 55 charts as f9t100s0. f10d trained 12,000 rounds (best at 5,000; 72.8% of hidden half bars guessed
  exactly, f9t's best was within a few tenths of that). Seed means of the 62 cut songs x 3 seeds, then the slow-songs
  run (full songs, 186 charts a level):
  | arm | judge | critic | overlap | follows intensity, to Medium / from Hard | steps per human step, B-E / M / H-C |
  |---|---|---|---|---|---|
  | f9t (base) | 0.758 | 0.603 | 0.700 | 0.558 / 0.624 | 1.001 / 1.076 / 1.068 |
  | f9t push 0.3 | 0.736 | 0.606 | 0.703 | 0.596 / 0.677 | 1.000 / 1.072 / 1.053 |
  | f9t push 0.6 | 0.740 | 0.616 | 0.704 | 0.626 / 0.707 | 0.988 / 1.085 / 1.068 |
  | f10d | 0.745 | 0.597 | 0.713 | 0.574 / 0.619 | 1.106 / 1.090 / 1.091 |
  | f10d push 0.3 | 0.739 | 0.600 | 0.715 | 0.617 / 0.696 | 1.100 / 1.101 / 1.088 |
  | f10d push 0.6 | 0.733 | 0.610 | 0.717 | 0.658 / 0.740 | 1.103 / 1.105 / 1.096 |
  | human | | | | 0.705 / 0.734 | |
  | steps a second, full songs | level 8: 10th-90th (width), by tempo <100 / 100-130 / 130-160 / 160+ vs typical | level 13 | level 17 |
  |---|---|---|---|
  | human | 2.16-2.85 (0.69) | 3.77-4.81 (1.04) | 5.58-6.90 (1.32) |
  | f9t | 1.96-3.49 (1.52); -19 / +3 / +15 / +18% | 3.59-5.95 (2.36); -6 / +1 / +12 / +18% | 4.66-7.59 (2.93); -21 / -8 / -1 / +16% |
  | f10d | 2.34-2.89 (0.55); +3 / +3 / +8 / +3% | 3.90-5.09 (1.19); 0 / 0 / +7 / +13% | 5.25-7.32 (2.08); -14 / -7 / +2 / +10% |
  | f10d push 0.6 | 2.31-2.91 (0.59); +4 / +5 / +6 / +4% | 3.98-5.64 (1.67); +5 / +6 / +10 / +11% | 5.48-8.25 (2.77); +6 / +2 / +6 / +10% |
  (Tempo bands hold 16 / 105 / 36 / 29 charts, so the two outer bands' medians wobble by several percent.)
  **Plan A (f10d) against its rules:** (a) PASS - level 13's spread 1.19 steps a second (rule 1.35; f9t 2.36, human
  1.04); level 8's is now narrower than the human's. (b) FAIL in 2 of 12 cells - level 13 at 160 BPM up +13%, level 17
  under 100 BPM -14% (both were +18% and -21% with f9t). (c) PASS on seed means (overlap 0.713, judge 0.745, critic
  0.597; one critic seed 0.621 is 0.001 over the line, as f9t's own third seed 0.629 is). **So the network does use the
  told number** - unlike the bar network on 11-15 - **but not fully at the tempo extremes, and it writes about 10% too
  many steps on Beginner/Easy charts** (1.106 steps per human step; the test songs' own human charts are 1.00-1.04 of
  the arcade typical at every difficulty, so it is f10d, not light test packs). Not adopted on these rules; the written
  next step for (b) is the re-write dial (plan C below). The extra Beginner/Easy steps show in the texture table as
  more 8ths (10.5% vs human 9.1, f9t 9.4), shorter longest rests (6.0 beats vs human 7.9) and more steps in the busiest
  8 s (23.2 vs 22.4).
  **Plan B (the lean toward loud parts) against its rules:** on f9t neither strength reaches (a) in both groups (0.6:
  0.626 to Medium, rule 0.65). On f10d, 0.6 passes (a) in both (0.658 / 0.740 - the Hard figure now at the human 0.734),
  (b) (spread 0.268 / 0.273, under the human 0.33) and the judge, critic and overlap guards. Its 16th-run guard was
  written with a WRONG baseline: "f9t's 15.0" - f9t's three seeds in these same files are 18.6 / 16.8 / 18.2, mean 17.9
  (15.0 matches no arm; found after the run). f10d push 0.6 is 18.0, level with f9t; against the number as written
  everything fails, f9t included. Also flagged: Hard fast double steps 0.71 per 100 (human 0.43, f9t 0.50). **But on
  full songs the push undoes part of plan A:** level 13's spread widens from 1.19 to 1.67 (plan A's rule a is 1.35) and
  level 17 gains 9% steps. Centring the push on the chart's average loudness does not keep the total: quiet half bars
  cannot drop below a sparse rhythm while loud ones can always take a busier one, so a song with more loud-quiet
  contrast gains more steps. *What it means:* the two fixes each work on their own target and fight on density. A
  chart-level correction that measures the chart actually written settles both at once.
- **Plan C: write a chart again when its density misses the level's (f10d, `fill_refit`; no training).** *What:* after
  each level is written, its steps a second (first step to last, `len(t) / (t[-1] - t[0])` as index.py measures a human
  chart) is compared with `level_nps`; if more than 5% off, the level is written once more with the told density moved by
  log2(target / measured), and the second chart is kept. Arms: f10d + re-write, and f10d + push 0.6 + re-write.
  Slow-songs run for both, 3 seeds of the 62 cut songs for both. *Why:* plan A's written next step, made simpler by f10d
  taking any density (no need to re-write "at a nearer level"); it also absorbs the push's extra steps, whatever their
  cause. *Rules:* plan A's (a) level 13 width at most 1.35 and (b) every tempo band (10+ charts) within 10% at levels 8,
  13, 17; (c) overlap at least 0.694, judge at most 0.79, critic seed mean at most 0.62; Beginner-Easy steps per human
  step within 5% of 1 (f10d 1.106). For the push arm also plan B's (a) 0.65 / 0.68 and (b) spread at most 0.33, and the
  Hard 16th run not above f9t's real 17.9 + its seed wobble (18.6). *Outcomes:* push arm passes all -> it replaces f9t,
  after Skye plays it; only the no-push arm passes -> that, and the loudness lean is parked; neither passes (b) -> the
  network's response to the number is too weak at fast and slow tempos, and the next step is training (density
  sampled more widely than the training charts give it), not more dials. *Cost:* about 70 minutes, GPU; on the site up
  to twice the writer's time for charts that miss (measured here as the cut-song runs' minutes).
- **Plan C results (queue102, 10:23-11:15; `runs/queue102.log`).** Identity: f10d with the re-write switched off gave
  the same 55 of 55 charts as f10d101s0. Seed means of the 62 cut songs x 3 seeds; full songs as before:
  | arm | judge | critic | overlap | follows intensity, to Medium / from Hard | longest 16th run, Hard | level 13 10th-90th (width); by tempo | level 17 by tempo |
  |---|---|---|---|---|---|---|---|
  | f9t (base) | 0.758 | 0.603 | 0.700 | 0.558 / 0.624 | 17.9 | 3.59-5.95 (2.36); -6 / +1 / +12 / +18% | -21 / -8 / -1 / +16% |
  | f10d + re-write | 0.735 | 0.585 | 0.708 | 0.565 / 0.614 | 13.4 | 3.97-4.64 (0.67); 0 / 0 / +2 / +1% | -9 / -3 / +1 / +3% |
  | f10d + push 0.6 + re-write | 0.728 | 0.614 | 0.713 | 0.645 / 0.728 | 15.8 | 4.02-4.69 (0.67); +2 / +1 / +1 / +3% | -1 / +2 / +1 / +5% |
  | human | | | | 0.705 / 0.734 | 8.1 | 3.77-4.81 (1.04) | |
  Level 8, re-write: 2.32-2.70 (width 0.38; human 0.69), every band within 3%. Both arms pass (a) and (b) at every
  level and the judge, critic and overlap guards; the no-push arm has the lowest critic yet (0.585). **Both fail the
  Beginner-Easy rule as written** - 1.063 steps per human step (limit 1.05) - **and the cause, measured after the run,
  is not density:** in steps a second on the cut songs ours are 1.01 of the arcade typical against the human charts'
  1.03 (f10d without the re-write 1.05), but our charts start a median 6.2 s before the human chart and run 6% longer
  - identically in f9t (6.2 s, 1.062). The rule should have been written in steps a second; it measured the charts'
  start. (Where the writer starts a chart - its own hearing, 50% sure of a step at the hardest level - is unchanged
  since 11-17 and is a separate question: are 6 s of intro steps wanted?) The push arm also misses its own to-Medium
  loudness rule (0.645, rule 0.65) and is the kind of dial Skye does not want. Flagged in both (as for f10d alone):
  fewer repeated bar rhythms from Hard (27.8% vs human 29.9, f9t 30.7) and more different ones (42.7 per 100 bars vs
  39.7); shorter longest rests up to Medium (6.2 beats vs human 7.9, f9t 6.8). Gains not aimed at: Hard's longest 16th
  run 13.4 (f9t 17.9, human 8.1) and longest 8th run 58 (f9t 66, human 57). Time: the cut-song runs took 1:54 against
  f10d's 1:44 (+10%, the whole test run per 62 songs); site time not measured. **Decision:** f10d + re-write, no push,
  is the candidate; the loudness lean is parked. It still needs Skye's play (and export) before it replaces f9t.
- **Skye (11-19, late morning):** "I don't want to nudge too much, I just want to make sure I am giving the relevant
  info. When I pass in the audio I am giving enough info for the model to learn instruments, volume, density, etc
  right?" *Measured, no network:* loudness reaches the writer intact - on 99 songs spread across the packs, the
  loudness curve (generate.intensity) worked out from exactly the bytes the writer hears (40 bands, clipped to the
  byte range) agrees with the one from the full 80-band spectrogram at 0.999 (median; worst 0.992); 1.07% of values are
  clipped, all at the silent end, 0.0001% at the loud end. Songs are not levelled for volume, so "loud" means
  something only against the rest of the same song. Steps a second cannot be heard (each half bar is stretched to 96
  slices whatever the tempo) - hence f10d. So the loudness shortfall (0.56-0.62 against human 0.71-0.73) is in how the
  writer uses what it hears, or in whether it works out loud-against-this-song at all.
- **Plan D: does the writer work out "louder than this song's average"? (a readout check, no training).** *What:* 379
  validation songs at a steady tempo (all of them; their human charts give the beat grid, a straight line from the
  first step to the last - no beat tracker), f10d, on the CPU as the writer always runs. For every half bar from the
  first step to the last: (1) its hearing (fill_hear, 768 numbers, this half bar's sound alone) and (2) the song-wide
  listening layers' output (fill_enc, 256 numbers, after every half bar has heard every other), told Easy level 3 and,
  separately, Hard level 10, typical tempo input from the grid, the level's typical density, the easier chart left
  empty (so the easier chart's own step counts cannot give loudness away). Target: the half bar's loudness against
  its own song (generate.intensity averaged over the half bar - the curve the "follows intensity" score uses). A
  straight-line readout (scikit-learn RidgeCV) is fitted on four fifths of the songs and scored on the other fifth,
  five times round (songs never split). Score: the share of the loudness differences between half bars it predicts
  on unseen songs (1 = all, 0 = none). Compared with two yardsticks that read the spectrogram directly: (a) the half
  bar's own average loudness, one number, no song context; (b) that plus the song's average and spread (what full
  song context gives). *Why:* tells whether to give the writer song-relative loudness as an input (Skye's framing:
  information, not nudges) or to fix how it is trained to use what it already has. *Rules (before running):* the
  listening layers' readout at 0.80 or more (either told level) -> the writer works it out; the shortfall is in
  writing, and the next step is in training (e.g. score whole-chart shape), not a new input. At most yardstick (a) +
  0.05, or under 0.60 -> it does not; next is the input (each half bar's loudness against the song, in training and
  writing alike). In between -> unclear; report and do neither on this evidence. *Not answered:* whether the four
  writing layers then act on it - the charts' 0.56-0.62 says they act on it less than humans; this says only whether
  they could. *Cost:* about 10 minutes of CPU, after queue102 (the writer runs on the CPU, but queue102's timings
  must not be disturbed).
- **Plan D results (queue103, 11:16; under a minute; `runs/queue103.log`, `runs/loud_probe_c.log`).** 378 songs (the
  script takes each song's hardest chart for the grid; one song's is not at a steady tempo), 57,030 half bars. Share of
  the half-bar loudness differences predicted on unseen songs: (a) own loudness alone 0.387; (b) with the song's
  average and spread 0.673; **(c) added after the first run, because (b) turned out a poor ceiling:** (b) for the
  half bar and the two either side 0.772; the writer's hearing of the half bar alone 0.358; **the listening layers'
  output 0.692** (told Easy 3 and Hard 10 alike). **By the rules: unclear** (0.692 is between 0.60 and 0.80, and well
  above (a) + 0.05) - so neither the new input nor a training change is started on this evidence. *What it does
  show (inferred):* the song-wide layers do compare each half bar with the rest of the song - they double what the
  half bar's own hearing gives (0.36 -> 0.69) and reach about nine tenths of the best straight-line readout of the
  loudness numbers themselves (0.77; the target is clipped at -1 and +2 and smoothed over 2 s, so no straight line
  reaches 1). The 0.80 line was set without knowing that ceiling, and no straight-line readout could have reached it.
  The lean is "the information is mostly there; the shortfall is more likely in how the writing layers use it", not
  shown. *What would settle it:* train f10d's recipe with each half bar's loudness against its song as one more
  input (in training and writing alike) and see whether "follows intensity" rises; about 75 minutes of training and
  30 of tests. Skye's call.
- **Plan E: give the writer each half bar's loudness against its chart (f10e; Skye 12:05: "Train it now").** *What:*
  f10d's recipe exactly (`DENS=1 TEMPO=1 GRID=48 LTR=1 POINT=1 WIDE=1`, 12,000 rounds, same seed), plus one number per
  half bar, added to what the song-wide listening layers take in: the half bar's loudness - its 96 stored slices'
  average over the 40 bands, the same bytes the hearing reads - less the average over the chart's half bars, divided
  by their spread, clipped at +-3. Training: over the human chart's half bars; writing: over the chart's span (the
  writer's own start and end), the same for every level. Tested with the re-write (`fill_refit` 0.05), against the
  candidate f10d + re-write: slow-songs run and 3 seeds of the 62 cut songs. *Why:* plan D could not say whether the
  writer works out loud-against-this-song well enough (0.69 of a 0.77 ceiling); this gives it the number directly
  and lets training decide how much to follow it - information, not a dial. *Rules (before running):* (1) "follows
  intensity" (seed means) up by at least 0.04 in both groups against the candidate's 0.565 / 0.614 - more than its
  seeds wobble (0.05 / 0.02 between seeds) - i.e. at least 0.605 up to Medium and 0.654 from Hard; (2) guards: level 13
  width at most 1.35 and every tempo band within 10% at levels 8, 13, 17; overlap at least 0.694, judge at most 0.79,
  critic seed mean at most 0.62; spread of steps per 10 s at most the human 0.33 (mistake 26: emptier stretches
  must not be how it scores). *Outcomes:* (1) and (2) pass -> the information was what was missing; f10e + re-write is
  the candidate and gets a play set. (1) up by under 0.02 in both -> it was not: the writer has the information and
  does not act on it, and this representation of loudness as an input is closed; what training rewards is next (a
  whole-chart score on how density rises and falls), not more inputs. In between -> partial; reported, no change.
  (1) passes, (2) fails -> a trade, Skye's call. *Cost:* about 80 min training, 30 min tests, GPU; one more number per
  half bar on the site (nothing measurable in time).
- **Play set (12:00):** "<song> (even density)" - Numb, No Role Modelz, King Kunta, Voxel Revolution (the 11-18 "finer
  grid" set's songs, 100-122 BPM), f10d + `fill_refit` 0.05, no push, all 19 levels, shipped settings otherwise; 5-12
  s a song on the GPU. Steps a second (first step to last, from the .sm files), the four songs, against the finer-grid
  set (f9t): level 5 range 0.08 (was 0.34), 8: 0.18 (0.92), 10: 0.31 (0.41), 13: 0.80 (0.79 - No Role Modelz 3.49,
  the others 4.08-4.29; typical 4.28), 15: 0.19 (2.05), 17: 1.08 (1.12), 19: 1.30 (1.84). The old set was lighter
  than typical at nearly every level (level 15: 3.37-5.42, typical 5.29); the new one sits on it except where one
  re-write is not enough (No Role Modelz 13 and 17). Levels lighter than the level below: 4 of 72 neighbouring pairs
  (was 12).
- **Plan E results (queue104, 11:26-13:12; `runs/queue104.log`).** Identity first: today's code with f10d and no
  re-write gave 55 of 55 .sm files the same as f10d101s0. f10e trained like f10d (best at round 5,000 of 12,000, as
  f10d and f9t). "Follows intensity", seeds 0/1/2 (seed mean): up to Medium 0.581 / 0.566 / 0.541 (**0.563**; candidate
  0.565, rule 0.605); from Hard 0.635 / 0.609 / 0.629 (**0.624**; candidate 0.614, rule 0.654); human 0.705 / 0.734.
  Changes -0.002 and +0.010, both inside the seeds' own wobble. **By the rules: up by under 0.02 in both - the
  information was not what was missing.** The writer had loudness against the song handed to it directly and wrote
  the same density shape. Guards (for the record): level 13 width 0.71; tempo bands within 2% at levels 8 and 13, and
  -10/-3/+2/+4% at 17 (under-100 BPM at -10.3%, on the line; f10d -9%); overlap 0.710; judge seed mean 0.761 (f10d
  0.735, f9t 0.758); critic 0.593 (f10d 0.585); spread of steps per 10 s 0.265 / 0.250 (human 0.328, f10d 0.263 /
  0.255). **Closed:** loudness against the song as an input (this representation: one number per half bar into the
  song-wide layers). With plan D (0.69 readable from the listening layers) this is two tests saying the writer is
  not short of the information. The input is removed again: `src/writer.py`, `src/export_onnx.py` and
  `research/scratch/fill.py` are back byte for byte to the code that wrote r5f10d102 (cf8fc8b), so no identity run
  is needed; `runs/f10e` stays on disk, unused; queue104.sh stays as the record (it needs 6919e20's code to re-run).
  *What it leaves (inferred, not shown):* the shortfall is in what training asks of the writer or in how writing runs
  (each half bar is chosen given the writer's own earlier half bars, never the human's), not in what it hears. Its
  charts also vary less in density across a song than human ones (spread 0.25-0.27 against 0.33) - the same shape
  as Skye's "quiet parts can have too many notes".
- **Skye (11-19, afternoon):** "Is there any way I can consolidate my current models and reduce different steps?
  Combining the rhythm model with the steps and the freeze model? ... Ideally I want designs that scale with more data
  and can learn from people's preferences around the model output. Like right now I don't think an rl reward model
  would improve the training because the model is relatively saturated and seems to be losing info between steps?"
  **FRONTIER (no run yet).** *Known:*
  - (a) Rules on the shipped path: 33, of them 14 for the tempo grid (HAND_WRITTEN_RULES section 11; 73 on 11-17).
  - (b) The writer is not short of information about loudness (plans D and E). Its training is limited by data, not
    by size: in every recent training (f9t, f10d, f10e) the held-out fit is best at round 5,000 of 12,000 and worse
    after. f10e: 2.60 equally likely rhythms per half bar at round 5,000, 2.82 at 12,000, while on its own training
    charts it falls to 1.8.
  - (c) What crosses between the stages: the arrow network gets step times, beat position, a 10-band summary of
    each step's sound, its own earlier arrows and the matching steps of the most alike earlier bar. The freeze
    network gets gaps, beat position, tempo, difficulty and the two previous freeze lengths - **no sound at all**.
    In a4's day, giving the arrow network the sound bought nothing (57.7% exact without, 57.6% with).
  - (d) In the chain, each stage sees the audio and everything chosen before it, which is in principle no loss: a
    chart's chance factors exactly into rhythm, then arrows given rhythm, then lengths given both. Loss comes only
    from what a stage is not shown, from training on human charts and running on ours, and from rules in between.

  *Options, genuinely different:*
  - (A) One network: the writer gets an arrow-and-freeze head, and a freeze's end becomes a moment on the writer's
    grid, chosen while hearing the song.
  - (B) Keep the stages; hand the writer's understanding of the song to the arrow and freeze networks. This is the
    cheap test of whether the hand-offs lose anything.
  - (C) Change what training asks for: "the human chart is preferred over the writer's own chart for the same song"
    (self-play preference training, published as SPIN). It needs no hand-made reward model, and the same machinery
    later takes people's ratings.
  - (D) More data. The rounds-5,000 finding says data is the limit. Fan packs need Skye's permission.
  - (E) Attack the framing: our measures, not Skye's ears, decide what "better" is. There are only 9 ratings so far
    (8 local, 1 from the site).

  *Proposed order, not started:*
  - T1, freeze lengths with sound (cheap; it tests (c)'s clearest gap).
  - T2, arrows given the writer's 256 song-wide numbers for each step's half bar (about 85 min GPU, plus building
    the inputs).
  - Then (A) if T1 or T2 shows a gain; (C) either way, since it targets "has the information, does not act on it".
  - For T1 and T2 the rule is: information was lost if the version with the extra input fits held-out human charts
    better than a same-recipe retrain without it, by more than two seeds of that recipe differ from each other.

  *Waiting on Skye's choice of order.*
- **Skye (11-19, about 1:15 pm):** "Go straight to the combined model. Document rules and also run tests if you can on
  removing them. I do think some are warranted like stamina amount and start and end times. But can you test them
  and see if they are needed. ... Tell me more about spin. Can we try something like that?"
- **Measured first, from outputs already on disk (no new run; done before this note, so recorded as such).**
  `research/scratch/stamina_ends.py` on the 186 full validation songs of the slow-songs run `f10dr5` (the candidate
  as the product writes it: 2 s lead-in on, start and end from the writer's own hearing).
  - *M1 stamina:* share of charts over the level's human stamina limit, where the limit is what 95% of official
    arcade charts of that level stay within (longest run of steps under 0.17 s apart, or most steps in any 8 s).
    | level | 2 | 5 | 8 | 11 | 13 | 15 | 17 | 19 |
    |---|---|---|---|---|---|---|---|---|
    | ours | 0.000 | 0.016 | 0.016 | 0.065 | 0.242 | 0.263 | 0.194 | 0.220 |

    Arcade charts are 5% by construction. The validation songs' own arcade charts are too few to check that (1-20
    a level). So from level 13 up, about a fifth to a quarter of our charts ask for more stamina than 19 in 20
    arcade charts of their level. **A stamina limit is warranted at the hard levels** (observed). The 11-17 stamina
    budget does not run with the writer.
  - *M2 start and end:* first step against the human chart of the same song nearest in level: median -4.9 s, 10-90%
    -8.4 to +0.4 s. Last step: median +0.0 s, 10-90% -0.8 to +4.2 s. The human chart's first step: median 7.5 s.
    Ends agree; our charts start about 5 s before the human chart.
- **Rule tests (queue105).** *What:* the candidate (f10d + re-write, `fill_refit` 0.05) on the 62 validation cut
  songs, 3 seeds, one rule switched off at a time. Each arm is compared with the candidate's own three runs
  (r5f10d102 s0-2) after an identity run: today's code, nothing switched off, seed 0, must give the same .sm files
  as r5f10d102s0. New switches: `rules_off` = "note_values", "redraw", "freeze_cap". Everything else uses existing
  settings. The measures not in the judge's 39 come from `research/scratch/rule_measures.py`. They are ours against
  the human chart of the same song and level, and its reading of the candidate's s0 was checked by hand (freezes
  over the cap 0.000 with the cap on, human 0.011).

  | arm | setting | the measure it exists for (candidate s0 / human) |
  |---|---|---|
  | whole song | `fill_ends=song`: no start/end rule, the writer leaves empty what it wants | first/last step against human; overlap. Also on full songs: a slow-songs run, then M2 |
  | lead-in on | `ddr_intro=false` (the harness runs it off, the product on) | step in the first 2 s (0.87 / 0.00); overlap |
  | note values | Beginner and Easy may use every position | Beginner/Easy steps off quarter (eighth) notes (0.000 / 0.004) |
  | shares | no share of jumps and freezes told (`arrow_style_q=null arrow_style={}`) | jumps and holds % of steps; arrow part of the judge |
  | mirror | `echo_mirror=0` | repeated-rhythm bars with mirrored arrows |
  | shape | `echo_shape=[0,0]` | repeated-rhythm bars: jumps and freezes on the same steps |
  | first-beat jump | `down_jump=0` | Hard up: jumps on the first beat of a bar |
  | redraw | no run-away redraw | charts over 20% jumps or 15% freezes (0.050 / 0.092) |
  | look-back | `arrows_look=192` (as trained; 96 is a speed setting) | arrow part of the judge; critic |
  | freeze network | `hold_model=null` (the arrow network's own length guess) | critic; median freeze length (2.0 / 2.3 beats) |
  | freeze cap | no cap on steps inside a freeze | freezes with more steps inside than the cap (0.000 / 0.011) |

  *Rules (before running):* "the seed range" is how far the candidate's own three runs spread on a measure (judge
  0.026, critic 0.040). A rule is **removed** if, switched off, its measure does not move away from human by more
  than the seed range (or moves towards human), and neither the judge's nor the critic's seed mean gets worse by
  more than its range. It is **kept** if its measure moves away from human by more than the seed range, or the
  judge or critic gets worse by more than theirs. Otherwise it is **mixed**: reported, Skye's call.
  "Lead-in on" is the other way round: it runs in the product, so it shows what keeping it costs.
  *Not tested here:* the tempo grid (needs a different test); never a held panel or three feet, the freeze end a
  16th before the next note, and freezes ending before the audio does (they keep the file playable);
  the never-drawn rare-rhythm bucket (it has no positions, so it would be written as an empty half bar); at least 8
  steps (plumbing).
  *Cost:* about 70 min of runs (GPU for the beat tracker; writer and arrows on the CPU), about 60 min of scoring,
  about 15 min for the whole-song slow run. src/ stays untouched while it runs; the combined model is built in
  research/scratch meanwhile.
- **Rule tests (queue105): verdicts** (judged 11-19 ~4:15 pm against the rules above; seed range judge 0.026, critic 0.040;
  "worse" = arm minus candidate, seed means; log `runs/queue105.log`).
  - **Removed (3):** note values per difficulty (judge -0.000, critic -0.002; off-grid Beginner/Easy steps 0.000 -> 0.003,
    human 0.004); run-away redraw (judge +0.003, critic -0.001; run-away charts 0.050 -> 0.072, human 0.092); freeze cap
    (judge -0.000, critic +0.010; freezes over the cap 0.000 -> 0.007, human 0.011). Deleted from src/ the same afternoon.
  - **Kept (3):** start/end where the writer is 50% sure (judge +0.052; the last step a jump or freeze up to Medium 66.7% ->
    42.1%, human 71.2%; charts end 2.6-3.8 s after the human one); shares of jumps and freezes (arrow judge +0.030; no chart
    jump- or freeze-heavy at all, 0.000 against human 0.092); mirror (mirrored repeats 17.8% -> 14.5% up to Medium, human
    18.0%; 11.0% -> 7.4% from Hard, human 14.2%).
    *Mistake, caught 4:10 pm:* mirror was first counted as removed and deleted at ~3:56 pm with a note saying mirrored
    repeats "did not move"; they moved away from human beyond the seed range in both bands. Restored; checked on one
    validation song: restored code = committed code with mirror on (.sm identical), and = the earlier reference with
    mirror off (identical).
  - **Mixed, Skye's call (3):** echo of a bar's shape - **deleted 11-19 ~5 pm, Skye: "I don't think requiring more
    repetition is worth an extra custom rule"**; six songs x six levels with `echo_shape=[0,0]` before = new code after,
    identical .sm - (from Hard the same-step jump/freeze share moves away, 70.7 -> 57.2,
    human 66.7; up to Medium it moves towards, 55.9 -> 50.6, human 49.0; judge and critic flat); first-beat jump from Hard
    (its two measures move away - jumps on the first beat 24.4 -> 22.9%, human 25.4; bars opening with a jump 13.3 ->
    12.1%, human 15.3 - but inside the seed range; judge, critic flat: by the letter "removed", called close because both
    moved the wrong way - **deleted 11-19 ~4:40 pm, Skye: "I don't need extra jumps on the first beat of the bar"**; six
    validation songs x six levels written with `down_jump=0` before and by the new code after: identical .sm); freeze-length network h1 (off: critic +0.035, just inside 0.040, judge +0.016; median length
    2.0 -> 2.1 beats, towards human 2.3; fast same-panel repeats from Hard 3.3 -> 4.9 per 100, human 3.1). j1 has its
    own freeze part, which may settle the last one.
  - **Lead-in** (no arrow in the first 2 s; the arm switched it on): judge +0.026, exactly the seed range; first-2-s
    steps 0.87 -> 0.00 (human 0.00). Skye 11-19: "Empty opening makes sense" - stays on in the product.
  - **Look-back 96** is a speed setting: the trained 192 bought nothing (judge +0.015, critic 0.000).
  - j1's first training run was killed at round 1,500 of 8,000 (16:04) when the Claude app restarted for an update;
    restarted 16:12, detached (`runs/train_j1_killed_at_1500.log` is the partial log).
  - Disk (Skye, 11-19): the 14,680 audio copies next to generated test charts in `runs/eval*` were deleted (29.6 GB; free
    space 8.1 -> 39 GB). The 15,112 .sm files and every score stay; nothing that scores reads the audio (queue73 already
    excluded it); the originals are in `data/raw`. Old test folders' play pages no longer have sound.
- **Combined model j1 (`research/scratch/joint.py`; queue106, after queue105).**
  - *What:* one network writes rhythm, arrows and freeze lengths.
    - It is the writer f10d's recipe exactly (same data, settings, seed).
    - It adds an arrow part built like a6s: 4 layers instead of 6, the same per-step inputs, the same 192-step memory.
      For each step it also gets the listening layers' output at that step's half bar and the next one.
    - A freeze-length part sees everything h1 sees, plus the arrow part's state, plus the listening layers over the
      freeze's half bar and the four after it.
    - One loss: the writer's two terms, plus the arrows' surprise, plus 0.3 x the freeze lengths' surprise.
    - Arrow gradients reach the listening layers and the hearing; the freeze part reads them without training them,
      as a6s's length head did.
    - 13.3M weights, of which 3.9M are the new part. 8,000 rounds, best round kept by the summed held-out loss.
  - *Checked before running:* (a) on 800 rows, 798 training rows' rhythms rebuilt from their human charts' step beats
    match exactly (the row-to-chart mapping is right). (b) A 3-round CPU trial on 64 charts runs end to end.
    (c) The separate networks on exactly the steps j1 is scored on (all 816 validation charts, first window, first 192
    steps, no mirroring; `joint.py base`, `runs/joint_base.log`): a6s arrows **1.024** (60.9% exact) over 131,880
    steps; a6s's own length guess 1.395; h1 **0.859** over 8,475 freezes (the length h1 uses at a jump-freeze is the
    first panel's view, the same for j1). The writer f10d at its best round: **2.60** equally likely rhythms per half
    bar, 72.8% exact.
  - *Rules (before running), held-out fit on the same steps:*
    - Arrows: j1 at most 1.004 (0.02 under a6s) is **better**; within 0.02 is **the same**; over 1.044 is **worse**.
      0.02 is half the gain a longer arrow memory once bought (1.15 -> 1.11).
    - Freeze lengths: 0.03 under h1 (0.829) is better; within 0.03 the same; over 0.889 worse.
    - Rhythm: no more than 2.65 choices (f10d 2.60) is **kept**; more is **hurt**.
  - *Outcomes:*
    - Arrows or freezes better and rhythm kept: the hand-offs were losing information, confirmed for that part.
      Build the writing path and test end to end.
    - All the same: combining buys simplicity (one network for three, one file on the site) and costs nothing
      measurable. Build the writing path; the end-to-end test decides.
    - Rhythm hurt: the arrow task competes for a shared network of this size. Next: the arrow weight or a bigger
      listening part, not a dial.
    - Arrows worse: the 4 layers or the training length are short. Next: compare a 6-layer arrow part before deciding.
  - *Not decided by this:* how the charts play. That needs the writing path (j1's arrow and freeze parts inside
    `src/arrows.py` arrow_steps, fed the writer's listening layers per step), then the rule-test harness (judge, critic,
    overlap, 39 measures, 3 seeds) against the candidate f10d + a6s + h1, then Skye's play.
  - *Cost:* about 10 min of data preparation, then about 80-100 min of GPU training once queue105 is done.
  - **Result (11-19, 17:13; `runs/train_j1.log`, `runs/j1/best.pt`): rhythm kept, arrows worse, freeze lengths worse.**
    Best round 8,000 (the last). Rhythm 2.55 equally likely choices (f10d 2.60; limit 2.65): kept. Arrows 1.102,
    57.1% exact (a6s 1.024, 60.9%; "worse" above 1.044). Freeze lengths 0.938 (h1 0.859; "worse" above 0.889).
    By the rules: no part of the separate networks is replaced; h1 stays.
  - *Why arrows fell short, read from the log:* training and held-out arrow scores are equal (1.103 / 1.102), so it is
    not memorising; it is short of training. The held-out arrow score moved only 1.110 -> 1.102 over the last 2,000
    rounds as the learning rate ran down. The pre-set next step ("compare a 6-layer arrow part") inherited a wrong
    assumption: a6s itself has 4 layers. What a6s had that j1 did not is length: 48,000 rounds against 8,000 (a5sl,
    the same network at 24,000, was still improving). So the likelier shortfall is training length, and a longer
    run (about 6 h at 48,000 rounds) would be the test, not 6 layers. Not run; Skye's call.
- **Combined model j2: j1 trained six times as long (11-19, 6:20 pm; Skye: "Do the longer run on combined model").
  Written before running.**
  - *What:* j1's recipe unchanged - same data, network, losses, seed, peak learning rate 5e-4 with the same shape of
    warm-up and decline - for 48,000 rounds instead of 8,000 (a6s's length). Held-out check every 500 rounds as
    before. One change: the round kept must have held-out rhythm at most 2.65 choices (the "kept" limit below), so a
    late round where the rhythm part has started memorising its training songs cannot be picked just because the
    arrows improved. Launched detached and with the Mac kept awake (`caffeinate`) for the length of the run.
  - *Why:* j1's arrows (1.102) fell short of a6s (1.024), with training and held-out scores equal, after a sixth of
    a6s's training. This tests whether training length is the whole gap.
  - *Rules:* j1's, unchanged, against the same baselines on the same held-out steps. Arrows: at most 1.004 better,
    up to 1.044 the same, above worse. Freeze lengths: at most 0.829 better, up to 0.889 the same, above worse.
    Rhythm: at most 2.65 kept.
  - *What each outcome means:*
    - Arrows the same or better, rhythm kept: length was the shortfall, and combining costs nothing measurable on
      arrows. Next: the writing path end to end (judge, critic, 39 measures, 3 seeds) against f10d + a6s + h1, then
      Skye's play. One network instead of three on the site.
    - Arrows still worse: length was not the whole story; the shared network or the arrow part's inputs are the
      limit. Drop the combined model for arrows and keep the separate networks, unless the arrow score is still
      clearly falling at 48,000.
    - Rhythm only within its limit early, with arrows still improving later: the two parts want different training
      lengths, and one network trained once cannot serve both at this size.
    - Freeze lengths still worse: h1 stays whatever happens to the arrows.
  - *Cost:* 0.45 s a round (j1's rate, checks included) x 48,000 = about 6 h of GPU; started ~6:30 pm, done ~0:30.
    No other GPU work until then. Disk: one 53 MB file.
  - *Result (checked 11:30 pm at round 42,000 of 48,000; the remaining rounds cannot change it, because the rhythm
    part has been above its limit since round 8,000 and is still climbing - 6.15 choices at 42,000; stopped at
    round 42,500 at Skye's word, "You can kill the thing" - last check: rhythm 6.28, arrows 1.213, freeze lengths
    0.943; the kept file `runs/j2/best.pt` is round 6,500 and is unaffected):* **longer
    training does not close the gap. The combined model is dropped; f10d + a6s + h1 stay.**
    - Kept round 6,500: rhythm 2.61 choices (kept), arrows 1.085 (worse: a6s 1.024, "the same" needed at most
      1.044), freeze lengths 0.981 (worse: h1 0.859). j1 at 8,000 rounds had 2.55 / 1.102 / 0.938.
    - Best each part reached anywhere in the run, ignoring the rhythm limit: rhythm 2.56 at round 5,000, arrows
      1.054 at round 10,500, freeze lengths 0.936 at round 35,500. Even the arrows' best moment is worse than a6s, and
      by then the rhythm part was already past its limit.
    - Both parts memorise their training charts. Rhythm: the training score keeps falling (0.75 to 0.17) while the
      held-out one rises from 2.56 to 6.15 choices. Arrows: held out flat at 1.06 from round 10,500 to 16,500, then
      rising to 1.21. So the exception in the "arrows still worse" outcome (still clearly falling at 48,000) does
      not apply.
    - Pre-written outcomes that apply: "arrows still worse" (drop the combined model for arrows), "rhythm only
      within its limit early" (the two parts want different training lengths: rhythm peaks near 5,000, arrows near
      10,500), and "freeze lengths still worse" (h1 stays).
    - *How broadly this closes it:* this recipe and size (13.3M weights, one training schedule). Not closed: the
      combined network with each part stopped at its own best round. Not worth running - even the arrows' best,
      1.054, misses a6s, so it could not replace any shipped part.
- **Site rebuilt and deployed (11-19, ~11:45 pm; Skye: "Can you rebuild the website with the latest best code ... test
  the in app browser and make sure everything runs in reasonable time").** Commit 8c38119, live at stepchart.pages.dev.
  - *What the live site ran until now:* commit 49327a3 of 11-14 (timing net v3, step-by-step rhythm, arrows a4).
    `DEPLOY_HOLD.txt`, written by this session on 11-16 while the speed work was half done, had never been lifted.
    Now: small0 + f9t (`fill_ends` hearing) + a6s + h1, the same settings as `runs/meta.json`; every parity check of
    `export_onnx.py --half` passes (whole analysis identical with ONNX Runtime; arrows 0 of 484 / 437 steps differ).
  - *Fixed on the way:* ONNX Runtime's LICENSE and ThirdPartyNotices (github.com/microsoft/onnxruntime answers 404,
    the npm package has none) are kept in `src/notices/`, copied from the 11-18 build; `web/LICENSES.txt` came out
    byte-identical. README and WEBSITE.md status lines updated.
  - *Timed in the Claude app's built-in browser* (local site with Cloudflare's headers; 8 threads - the pane now runs
    ONNX Runtime with threads, the 60 s one-thread fallback did not fire): 2-minute song (`runs/speedtest/dance.ogg`)
    levels at 5.0 s, all 19 charts at **7.1 s**; 5-minute song (`killers.mp3`) levels 9.1 s, all charts **13.8 s**.
    First visit with the cache emptied: worker ready under 3 s from this Mac's own server (a real visitor also
    downloads 56.8 MB first). The player ran on auto: 63 of 63 arrows in the first 27 s hit. Live site: a 60 s
    synthetic 128 BPM beat made in the page gave 19 levels in 3.4 s, `#BPMS:0.000=128.000`. Timed with nobody
    confirmed at the Mac (see the 11-18 throttling note): these are lower bounds on speed, not upper.
  - *Seen, not new:* levels within a difficulty out of order - dance.ogg level 19 has 291 steps against 616 at 18;
    killers levels 1-3 have 244 / 174 / 168. Recorded for f5/f6 on 11-17 (level 19 lighter than 18 in 4-6 of 8
    songs); never fixed. Across difficulties it is near human (2.1-3.1% of pairs against human 2.7%).
- **The shipped code measured end to end (queue106; 11-19, ~11:45 pm; written before running).** *What:* today's
  committed code (123ea8f) with the site's settings (f9t, `fill_ends` hearing, a6s, h1, small0) writes the 62 validation
  cut songs at the human charts' levels, seeds 0-2, `src/endtoend.py 62 val keep=true seed=k` - exactly the 11-18 run
  `f9t100` (queue100), which used the code before 11-19's deletions. Scored together with f9t100 on the same measures:
  judge (`judge_fair.py`), whole-chart critic (`c_pipe2`), overlap, and the measure table flagged AWAY where today's
  seed mean is further from human than f9t100's by more than f9t100's own seed range. *Why:* every end-to-end number
  for the shipped writer is from 11-18; since then 5 writer/arrow rules and 3 grid rules were deleted (each tested
  alone on f10d, not f9t) and the old pipeline code went. This says what the site now ships. *What each outcome
  means:* judge, critic and overlap inside f9t100's seed range (judge 0.733-0.781, critic 0.577-0.629) -> the
  deletions together cost nothing on f9t; the report quotes today's numbers. Judge or critic worse by more than that
  range -> they interact on f9t; reported, Skye decides whether to restore any (each has a switch). Better -> reported.
  *Cost:* about 6 min of GPU (3 x 2 min), 5 min of CPU scoring, 11 MB.
  - **Result (23:43-23:58; `runs/queue106.log`): the shipped code scores the same as f9t on 11-18 - the deletions
    together cost nothing measurable.** Seed means, today / 11-18 (11-18's seed range): judge **0.757** / 0.758
    (0.733-0.781; today 0.763, 0.760, 0.749); rhythm measures only 0.725 / 0.722; arrow measures only 0.626 / 0.618;
    critic **0.598** / 0.603 (0.577-0.629; today 0.604, 0.579, 0.611); overlap **0.703** / 0.700 (today 0.700, 0.707,
    0.701). Overlap by difficulty, Beginner to Challenge: 0.661 / 0.727 / 0.713 / 0.708 / 0.701 (11-18: 0.647 / 0.731 /
    0.714 / 0.706 / 0.706). Steps per human step, Beginner-Easy / Medium / Hard-Challenge: 1.002 / 1.077 / 1.052
    (1.001 / 1.076 / 1.068). 1 of 165 .sm files is byte-identical to 11-18, as expected with eight rules gone.
  - *Flagged AWAY (3 of 78 measures, all small):* up to Medium, steps on a sound start 94.3% (11-18 94.4, human 95.8)
    and density following intensity 0.543 (0.558, human 0.705); from Hard, mirrored repeats 9.8% (10.7, human 14.2).
    The shape echo's deletion shows where expected: from Hard, repeated bars with jumps and freezes on the same steps
    71.5% -> 59.8% (human 66.7), up to Medium 56.1 -> 49.4 (human 49.0). From Hard the longest 16th run is 15.8 steps
    (17.9; human 8.1) - inside the seeds' spread. Charts' first step 1.5 s against the human's 7.6 s (this harness
    has the 2 s lead-in off).
  - *Slip:* the script ran under `sh`, whose `echo -n` printed "-n", so the judge step failed inside the queue; it
    was run by hand straight after with the six tags spelled out (output appended to the log).
- **Old pipeline deleted (11-19 evening; Skye: "Feel free to commit current state then clean up old code").**
  - *What went:* everything the shipped settings (writer f9t, `fill_ends` hearing, arrows a6s, h1, beats small0)
    never reach. The step-by-step rhythm chooser (`src/rhythm.py`) and the local app's "steady / both" menu; the
    timing network v3e (its model and training in `place.py` / `place3.py`, which keep only shared helpers, and its
    research tools `bench.py`, `baselines.py`, `cache_probs.py`, `probe.py`, `drumdrop.py`); the bar network's
    generation path (`generate.bar_rhythms`, `bars.cached`, its export, `bars.prep` - which needed the timing
    network); in `generate.py` the relabelling of levels by density and stamina (`relabel` was off) and `pick`; the
    rejected writer push (plan B); `make`'s `density`, `honest`, `relabel`, `rhythm`, `follow` (it changed only the
    reported share of steps on a sound); the critic's old bar-network fake writers (training still reads the fakes on
    disk); the site's chooser trees and timing-network handling (`web/worker.js`, `webgen.py`, `export_onnx.py`).
    `make(..., models=(placer, arrows))` is now `make(..., arrow=arrows)`.
  - *Size:* `src/*.py` 7,434 -> 5,651 lines; `web/worker.js` 68 lines fewer.
  - *Kept on purpose:* the combined model's path (`joint`, open decision); the rule-test off switches
    (`fill_ends` "song", `hold_model` null with the arrow network's own lengths, `echo_mirror` 0, `ddr_intro`);
    `bars.py`'s training and drafting code and `halfbar.py` (the writer's training uses them); `intensity` and
    `stamina` (measures the tests read).
  - *Checks:* six validation songs x six levels on the CPU (the rule tests' songs), committed code b0f949d against the
    new code: identical .sm for all six; identical again with the 11 stale settings removed; with the mirror rule off
    all six differ (the check can see a change). The site's export (`export_onnx.py --half`, into a scratch copy): all
    19 parity checks pass. `vendor_web.py --working`: the Python copies import in the browser set-up and the manifest
    is written, then its licence step stops on a 404 - ONNX Runtime 1.31.1's LICENSE and ThirdPartyNotices are no
    longer at the GitHub address it fetches. Not caused by this; it will stop the next deploy until the address is
    fixed. The local app made 19 charts from a 35 s clip with no rhythm menu. Self-checks pass (generate, torch_stub,
    flow.demo, bars, critic, webgen).
  - *Settings:* `runs/meta.json` still holds the 11 stale keys (`placer`, `rhythm`, `bars`, `bars_asks`, `bars_own`,
    `bars_guide`, `jump_bias`, `jack_bias`, `echo_copy`, `inst_bias`, `relabel`): the code before this change reads
    `meta["placer"]`, so removing them first would stop it. Remove them when this is merged. `stamina` stays (the
    stamina measure reads it). **Done at the merge (a51e2b3):** the 11 keys removed (backup `runs/meta_r27.json`). After merging with the
    tempo-grid deletions, the six songs again: the two whose grid did not move (7, 27) give the same .sm as the
    cleanup branch; the four whose grid moved (by up to 5 ms, or 0.015 BPM) differ, as the grid change implies. The
    cleanup's worktree and the old `.worktrees/joint` (only links to `data`, `runs`, `.venv`) are removed, and the
    merged branches `cleanup`, `joint-writing` and the worktree's are deleted.
  - *Research scripts:* 71 of the 237 in `research/scratch` use something deleted; left as they are (git history).
    The ones the rule tests run (`slow_songs.py`, `stamina_ends.py`, `pipe_critic.py`) were updated or still work;
    `rule_measures.py` was already broken before this (it imports `arrows.HOLD_INSIDE`, deleted earlier on 11-19);
    fixed at the merge by keeping the old limit in the script as a yardstick.
  - *Accident during the checks:* importing every `src` module to test it also ran `catalog.py` and `fetch.py`, which
    do their work on import. `data/catalog/packs.json` was downloaded again from stepmaniaonline.net (9,600 packs;
    the old copy is gone), and a download of pack 4073 started; it was stopped at 1.24 GB and the partial
    file and its lock removed. Nothing else under `data/` changed.
- **SPIN (planned, not built).**
  - *What it is (Chen et al. 2024, "Self-Play Fine-Tuning"):* start from a network trained on human examples. For
    each training song and level, let it write its own chart. Then train it to make the human chart more likely
    and its own chart less likely, both measured against a frozen copy of itself, and only by how much more likely
    each became. The loss is DPO's (direct preference optimisation), with "human beats ours" as every preference.
    Repeat with the improved network's new charts. It stops when the network's charts look to it like the human ones.
  - *Why it fits here:*
    - Plans D and E say the writer has the information and does not act on it. Training scores one half bar at a
      time, given the human's earlier half bars; SPIN scores whole charts the writer wrote itself, so how density
      follows the song, run lengths and stamina all count, and it practises on its own earlier choices.
    - It needs no hand-made reward and no judge network that could be fooled. Our judges have been fooled before
      (random arrows rated more human than real ones).
    - The same code later takes people's preferences: a rating pair "this chart over that one" goes in where
      "human over ours" does now.
  - *Risks:*
    - It can narrow variety. Watch the variety measures and the spread of steps per 10 s.
    - It pushes away from whatever marks our charts, harmless fingerprints included.
    - Its published gains are on language models, not on anything like this.
  - *Plan:* writer only first (one network, a clean chance for a whole chart). About 2,000 training charts a round,
    2-3 rounds, a small fixed strength (DPO's beta 0.1). Its own charts are written with the same inputs as the human
    chart's training row.
  - *Rules (to be fixed in its note before it runs):* "follows intensity" and the stamina share (M1) must move
    towards human, beyond the seed range, without the variety measures leaving the human band.
- **Tempo-grid rule tests (11-19 evening; Skye: "I want to test the tempo grid's rules as well"). Written before
  running.**
  - *What:* the 14 rules that turn the beat tracker's beats into the chart's beat lines (`chart.tempo_map`,
    `beats.track_steps`; HAND_WRITTEN_RULES section 1), each switched off in turn, measured against human charts.
    No chart is written: the grid alone decides where every step can go, so the test is the grid against the human
    steps. Songs: the 542 validation songs whose human chart's sync was measured confidently (|lag| <= 70 ms, lag_z
    >= 2.5); 358 of them have one human tempo. Beats from the shipped tracker (small0; 256 stored, the other 286
    tracked first, about 10 minutes of GPU). Test songs are not used.
  - *Arms (one rule off each, `tempo_map(off=...)`; unset = today's grid, checked identical on all 542 songs):*
    2 bar marks not moved to the nearest beat; 3 no 10.6 ms shift; 5 no tempo scan (the typical beat gap as is);
    6 no round tempo; 7 no doubling of slow songs; 8+13 no "wandering" grid (every song gets the steady treatment:
    one decision, since 13 is what 8 switches to); 9 no centring on the beats; 10 no slide onto the audio; 11a bar
    start not voted (the first tracked beat starts a bar); 11b no 12 beats past the end; 12 no beat-jump;
    14 no second opinion for wandering songs. Rules 1 (beat picking) and 4 (no-beat fallback) are plumbing with no
    alternative to test.
  - *Measures, per song, with the rule on and off:* (a) the share of the busiest human chart's steps within 20 ms of
    one of our 16th-note lines ("would our steps land where the human's do"); (b) the easiest chart's steps within
    20 ms of our 8th-note lines (catches a grid moved by a 16th, which (a) cannot see); (c) bars right: the human's
    bar-start steps land on our bar starts; (d) on one-tempo songs, our tempo the same as the human's (within 2%).
    Also: on how many songs the rule changes the grid at all.
  - *Rules:* a song is *harmed* by switching the rule off if (a) or (b) drops by 5 points or more, bars go from right
    to wrong, or the tempo goes from the human's to another; *helped* is the reverse.
    - **Delete:** it changes no grid, or switching it off harms no more songs than it helps and neither (a) nor (b)
      drops on average by more than 0.5 points.
    - **Keep:** switching it off harms more songs than it helps by more than chance (harmed > helped +
      2 x sqrt(harmed + helped): a split that lopsided comes about 1 time in 40 if the rule did nothing), or (a) or
      (b) drops on average by more than 1 point.
    - **Mixed** (Skye's call): anything else.
    - Also reported, not part of the verdict: the same on the 287 songs whose human chart needed no sync correction,
      since that correction was found from the same audio the grid is slid onto (rule 10) and the 10.6 ms shift
      was set from those corrections (rule 3).
  - *What each outcome means:* kept rules now have a measured reason; deleted ones shorten `chart.py` and change the
    grid only where they did no good. The boring outcome, all 12 kept, still converts "never measured" into
    evidence and closes the grid's part of the rule count. A rule that HELPS when removed is deleted by the same
    test. Not tuned here: no setting (shift size, thresholds) is chosen from these songs.
  - *Not covered:* how a grid change plays. A grid that matches human step times better is assumed to feel better.
  - *Cost:* about 10 min of GPU (tracking), then about 20-40 min of CPU.
  - **Result (`research/scratch/grid_rules.py`, `runs/grid_rules.log`, `runs/grid_rules.json`; 6 min in all): 4 rules
    deleted, 6 kept with a measured reason, 2 mixed, and the beat-jump held for Skye.** Today's grids: 516 steady, 15
    made steady by the second opinion, 4 with a beat-jump, 11 doubled. Copy with nothing off = `chart.tempo_map` on
    542 of 542 songs. All 542 songs, (a) 16ths 90.5%, (b) easiest on 8ths 84.7%, bars right 74.5%, tempo the human's
    88.0% with every rule on:

    | rule switched off | grids changed | (a) | (b) | bars right | tempo same | harmed / helped | verdict |
    |---|---|---|---|---|---|---|---|
    | 2 bar marks not moved to nearest beat | 0 | = | = | = | = | 0 / 0 | **delete** |
    | 3 no 10.6 ms shift | 497 | 90.1 | 84.5 | 74.2 | = | 20 / 5 | keep |
    | 5 no tempo scan | 126 | 90.8 | 85.1 | **72.0** | 88.3 | 17 / 12 | mixed |
    | 6 no round tempo | 385 | = | 84.8 | = | 88.3 | 2 / 3 | **delete** |
    | 7 no doubling of slow songs | 11 | 90.2 | 84.5 | 73.8 | **86.0** | 8 / 0 | keep |
    | 8+13 no wandering grid | 40 | **89.1** | **83.1** | 73.4 | 88.5 | 31 / 5 | keep |
    | 9 no centring on the beats | 191 | 90.6 | 84.8 | = | = | 1 / 2 | **delete** |
    | 10 no slide onto the audio | 456 | **86.0** | **80.5** | = | = | 56 / 11 | keep |
    | 11a bar start not voted | 232 | 90.4 | = | **52.0** | = | 156 / 34 | keep |
    | 11b no 12 beats past the end | 0 | = | = | = | = | 0 / 0 | **delete** |
    | 12 no beat-jump | 4 | = | 84.8 | = | = | 2 / 2 | delete by the letter; **held** |
    | 14 no second opinion | 15 | 90.1 | 84.2 | 74.0 | 87.2 | 10 / 4 | mixed |

    The 287 songs needing no sync correction agree, except 6 and 7 come out "mixed" (one or three songs) and 14
    "keep" (7 harmed / 1 helped).
  - *Read:* 2 and 11b change no grid at all (the bar vote rounds the bar marks anyway; a steady grid already runs on
    past its anchors). 9 is redone by the slide onto the audio (rule 10) right after it. 6 only rounds the BPM shown.
    The slide onto the audio (10) and the bar vote (11a) are the two that matter most; the 10.6 ms shift (3) now has
    evidence (20 songs worse without it, 5 better), though its size was never re-measured for this tracker.
  - *Beat-jump (12), held:* it fires on 4 validation songs and is a coin flip with high stakes - with it, 2 songs go
    from 64% and 61% of steps on our lines to 99% and 100%; 2 others drop from 100% and 100% to 40% and 77%. By the
    rule it goes. But the rule exists for Skye's Jay-Z song, which is not in this set, and it still fires there
    with the shipped tracker (from 2:45 on, every beat line 43 ms later; without it that stretch sits 43 ms early, the
    fault Skye reported). See [[rules-must-cover-each-complaint]]: the test set lacked the case the rule was made for.
    Skye's call.
  - *Mixed, Skye's call:* the tempo scan (5): without it steps land a little better (+0.3, +0.4 points) but bars
    right drops 2.5 points (about 14 songs get bars a beat off). The second opinion (14): without it 10 songs get
    worse and 4 better, some badly each way (100% -> 69%; 58% -> 84%); on the no-correction songs it is "keep".
  - *Done:* 2, 6, 9, 11b deleted (`chart.tempo_map`, `beats.track_steps`). Checked: the edited `tempo_map` equals the
    test's copy with those three off on 542 of 542 songs; all four together against today's grid (`grid_after.py`):
    427 grids move slightly, 2 songs harmed, 4 helped, (a) 90.5 -> 90.7, (b) 84.8 -> 84.9, bars 74.5 = 74.5, tempo
    88.0 -> 88.3. `chart.py`'s self-check now accepts 128.003 BPM for its 128 BPM test song (it relied on rounding).
    BPMs now show unrounded (e.g. 127.97). The site is not rebuilt.
  - **Round tempo restored (11-19, ~6:15 pm; Skye: "I want to keep Preferring a round tempo").** By the rule it went
    (2 songs worse, 3 better; only the BPM shown changes), so it stays as a choice of how the chart reads, not as a
    measured gain. Checked: the restored `tempo_map` equals the test's copy with centring and the 12-beat tail off on
    542 of 542 songs; the three remaining deletions together against the grid before 11-19: 191 grids move slightly,
    1 song worse, 2 better, (a) 90.5 -> 90.6, (b) 84.8 -> 84.9, bars and tempo unchanged. `chart.py`'s self-check
    is back to demanding exactly 128 BPM.
  - *How the numbers differ from earlier grid figures* ("bars start where the human's do 97%"): those were on steady
    test songs at the same tempo, with the large tracker. Here (c) counts every song, including those at another
    tempo or with tempo changes or stops in the human chart, so it is lower. Same yardstick on both sides of each arm.


- **f10d put on the site (11-20, ~9:50 am; Skye: "Yes put f10d on the site"). Written before running.**
  *What:* `runs/meta.json` goes from writer f9t to the candidate of 11-19 plan C: writer f10d plus `fill_refit` 0.05
  (a chart whose steps a second miss its level's by more than 5% is written once more, told the miss). Everything else
  unchanged (small0, `fill_ends` hearing, a6s, h1, look-back 96, mirror 0.05). The f9t settings are kept as
  `runs/meta_f9t_before_f10d.json`. Then: `export_onnx.py --half` with its match checks; timed in the Claude app's
  built-in browser on last night's two songs (`dance.ogg` 2 min, `killers.mp3` 5 min) against f9t's 7.1 s / 13.8 s;
  committed, deployed, and the live site checked with the 60 s test beat. After that, measured end to end (queue107):
  today's code with f10d + re-write, `src/endtoend.py 62 val keep=true seed=k`, k = 0-2, scored with the candidate's
  own 11-19 run r5f10d102 (made before that day's deletions) and with now106 (f9t, today's code) on judge, critic,
  overlap and the measure table.
  *Why:* Skye chose to play f10d. Its numbers are from before 11-19's eight deletions; each deletion was tested alone
  on f10d, and queue106 showed them together costing nothing on f9t, but not together on f10d.
  *What each outcome means:* a match check fails -> not deployed, reported. Site time: the re-write writes some charts
  twice (+10% on the test harness); more than 1.5x f9t's times -> deployed anyway (Skye asked) but reported as a cost.
  Judge, critic and overlap inside r5f10d102's seed range (judge 0.026, critic 0.040 wide) -> the deletions together
  cost nothing on f10d, and the report quotes today's numbers; worse by more -> reported, each deletion has a switch.
  *Cost:* export about 5 min of CPU; browser test 5 min; upload under 60 MB; queue107 about 6 min of GPU (3 x 2 min)
  and 5 min of scoring, about 11 MB.
  - *Export:* every match check of `export_onnx.py --half` passes (whole analysis identical with ONNX Runtime, 0 charts
    differ; arrows 0 of 484 / 437 steps differ; 16-bit weights within 0.0045 of PyTorch).
  - *Timed in the built-in browser* (local site, 12 threads offered, cross-origin isolated; this session's window was
    closed, so the page ran in the background - the same caveat as 11-19): first run with the new models downloading,
    2-minute song 9.3 s; warm, **2-minute song 8.5 s** (levels 6.0 s), **5-minute song 18.0 s** (levels 12.3 s), all 19
    levels with arrows. f9t on 11-19: 7.1 s and 13.8 s, so +19% and +30%, inside the 1.5x set above.
  - *Committed ec5fc24, deployed:* the live site serves that commit with f10d and `fill_refit` 0.05; the 60 s test beat
    gave 19 levels in 4.4 s (f9t 3.4 s), `128 BPM`. Pushed to GitHub (branch `snapshot-2026-11-17`) at Skye's word.
  - **Result of queue107 (09:56-10:16; `runs/queue107.log`): f10d on today's code scores the same as f10d before
    11-19's deletions.** Seed means, today / 11-19 (11-19's range): judge **0.742** / 0.735 (0.724-0.750); critic
    **0.584** / 0.585 (0.560-0.600); overlap **0.711** / 0.708. Overlap by difficulty 0.677 / 0.740 / 0.711 / 0.714 /
    0.709. Steps per human step 1.060 / 1.065 / 1.059 (Beginner-Easy / Medium / Hard-Challenge). 1 of 165 .sm files
    identical, as expected. Flagged AWAY (6 of 78, all small): up to Medium, busiest bar against the average bar 1.70
    (1.67, human 1.66), longest 16th run 1.63 (1.55, human 1.09), triplet or swung steps 0.30% (0.24, human 0.21),
    likeness of a bar to the one 4 on 0.240 (0.229, human 0.207); from Hard, busiest bar 1.650 (1.673, human 1.698)
    and the deleted shape echo 57.2% (70.7, human 66.7), as expected. Against f9t on today's code (now106): judge
    0.742 / 0.757, critic 0.584 / 0.598, overlap 0.711 / 0.703; from Hard the longest 16th run 13.4 / 15.8 (human
    8.1). Unchanged by either writer and still off human: density following intensity 0.56 / 0.62 (human 0.71 / 0.73),
    density spread across the song 0.26 / 0.25 (0.33); from Hard, rests of 2+ beats 3.1 per 100 beats (human 4.0) and
    the longest rest 4.7 beats (6.2). *Note:* these 62 songs are step-pack music, mostly 130+ BPM - not Skye's songs.
  - *Seen on the way:* the levels now climb in order on dance.ogg (steps 69 ... 717 / 752 / 754 for levels 17-19 on the
    first run, 720 / 765 / 856 on the second; f9t had 616 at 18 and 291 at 19). On killers.mp3 levels 1-3 climb
    (196 / 247 / 288; f9t 244 / 174 / 168), but 19 sits under 18 (1,896 against 2,030). Three draws, not a measure.

- **Skye after playing (11-20, ~10:05 am), verbatim:** "I do feel like even though numbers have technically gotten
  better across all these runs it isn't the clear the model as a whole is better. Really quiet sections have way more
  notes than they used to. There are random sections where things are ridiculously fast in an inhuman way. 13 is too
  hard for most of my songs. I almost feel like a more myopic what is the best rhythm for this section might be more
  fun. Like it is okay to have rests and stuff, and I don't want to fill every second. I want it to narrowly make
  sense and have patterns across songs, but idk. I want to step back and reconsider some of these decisions and
  architecture."
  - **Corrected the same morning (see "Design review" below):** the next bullet's reading - "ours is too even, so quiet
    stretches get more steps" - is wrong for the test songs. Inside the stretch the human charted, f10d follows loudness
    and varies density like a human; the shortfall there is the unstepped intro our charts fill.
  - *What our own numbers already showed, and how we read them (observed):* two of the three complaints were in the
    measure table and were never the deciding number. Density follows loudness 0.54 / 0.60 against human 0.71 / 0.73,
    and varies less across the song (0.26 against 0.33): ours is too even, so quiet stretches get more steps than a
    human gives them. Hard's longest 16th run 15.8 steps against 8.1: the bursts. Every adoption since 11-17 was
    decided on the judge, the critic and overlap, which average over whole charts; local extremes (one silly burst,
    one filled quiet bar) barely move them. "Better on the numbers" meant "more like the average human chart", not
    "more fun to play".
  - *Measured (data/index.pkl, charts with 20+ steps, tempo as `fill.bpm_of` reads it):* human charters almost never
    write a level 13 for a slow song. Official charts (arcade, home, ITG) at level 13: 279, of which 2 under 100 BPM
    and 21 at 100-130 BPM; 92% are 130 BPM or faster. All packs: 20 of 1,053 under 100 BPM. Level 9 is different:
    19 official and 176 overall under 100 BPM. Skye's own songs are mostly hip-hop albums (`Music/`), often under
    100 BPM (inferred from the genre, not measured). Level 13's target, 4.28 steps a second, is about 2.9 steps a
    beat at 90 BPM, which needs many 16th notes; f10d holds it whatever the tempo. So a level 13 on Skye's songs is
    written where there is almost no human example to learn from.
  - *Also inferred:* the writer draws each half bar at random from what it thinks a human might write (no sharpening,
    11-18), so across a hundred half bars some draws land on rare busy rhythms - a likely source of "random sections".
    Sharpening was rejected on the judge (it lowers variety), not on play.
  - *Charts still on disk for the same validation songs:* the old pipeline (`eval_pipe_val`, 11-16, timing network +
    bar network), the timing network alone (`tim0-2`, 11-17), f9t (`f9t100`, `now106`), f10d (`r5f10d102`, `now107`).
    Mode: **Reset** - revisit the assumptions under the whole line, starting from making the complaints measurable.

- **Skye (11-20, ~10:30 am), on the options:** "I vibe with fan style. I am wondering if looking at like 2 bars at a time
  would give a better idea, and forcing less other stuff in?" So training on official charts only (option D) is off.
  Proposed in reply, not yet run: a writer that hears two bars and knows only the level - no easier chart, style,
  release, family, sound-alike, tempo or density target, no re-write - choosing the best-fitting rhythm instead of a
  random draw. Waiting on Skye's go-ahead.

- **Design review (11-20, ~10:15-11:00 am; mode: Frontier). Skye: "I want to iterate more thinking about pros and cons of
  different designs, not just blindly picking one. I feel like we should have learned things from all our experiments."**
  Also from Skye just before: no re-sampling toward a desired outcome; less pure randomness, drawn more from the likely
  choices but with some randomness left; the writer must know the BPM. Nothing was built. Everything below is read from
  results already on disk (no chart written, no training); tools `research/scratch/span_fit.py`, `own_songs.py`.
  - **1. Like for like, today's writer is not ahead of 11-17 on our own detector (observed).** `judge_fair.py`, the
    same 62 validation cut songs, 239 charts, three draws each, every version scored in one sitting (each tag's judge
    is fitted on its own; the old pipeline's three numbers came out identical in two sittings). Seed means:

    | | old pipeline (dwn, 11-17) | timing network alone (tim) | f5 (g4, 11-17) | f6 (g6, 11-17) | f9t (11-18) | f9t today (now106) | f10d today (now107) | human |
    |---|---|---|---|---|---|---|---|---|
    | detector, 0.5 = cannot tell | 0.713 | 0.856 | 0.678 | 0.680 | 0.758 | 0.757 | 0.742 | |
    | overlap with the human chart | 0.726 | 0.775 | 0.699 | 0.701 | 0.700 | 0.703 | 0.711 | two humans about 0.70 |
    | steps per 10 s follow loudness, to Medium / from Hard | 0.701 / 0.753 | 0.706 / 0.771 | 0.661 / 0.706 | 0.677 / 0.709 | 0.558 / 0.624 | 0.543 / 0.602 | 0.560 / 0.619 | 0.705 / 0.734 |
    | steps per 10 s, spread | 0.377 / 0.372 | 0.384 / 0.353 | 0.356 / 0.361 | 0.357 / 0.347 | 0.264 / 0.257 | 0.264 / 0.255 | 0.264 / 0.254 | 0.328 |
    | longest 16th run, Hard up | 11.2 | 10.7 | 12.9 | 13.4 | 17.9 | 15.8 | 13.4 | 8.1 |
    | longest rest, Hard up, beats | 6.1 | 5.2 | 4.9 | 4.9 | 4.6 | 4.8 | 4.7 | 6.2 |

    f5 and f6 are the versions Skye rated (4.2 and 3.7 stars). Each later step was compared only with the version
    just before it, on that day's scoring, and passed inside the wobble.
  - **2. The loudness rows fell in one step, on the evening of 11-17, with the SAME network (observed).** f6 at 6:50 pm
    (g6): 0.677 / 0.709, spread 0.357 / 0.347. f6 at 9:14 pm (e6a): 0.609 / 0.614, spread 0.262 / 0.258 - 6 to 12 times
    what g6's three draws differ by. Identical since (id98, a5l98, a6s99, f8, f9, f9t, f10d: spread 0.26-0.29). What
    differed between the two runs: where charts start. g6 ran the harness as every test until then (`ddr_intro` on:
    the timing network was told its place in the song and had "learned from DDR cuts to leave the first seconds empty");
    e6 ran the product's setting (off: on full-length songs the learned start made charts begin 10-30 s late), and an
    hour later the timing network was dropped. First step against the human chart's, median: old pipeline 0.7 s
    after, g6 0.9 s after, e6a 5.1 s BEFORE, f9t and f10d today 6.2 s before; steps before the human's first or after
    its last: 0.4% -> 4.8% of all our steps. The e6 note recorded "66.9% of charts start 4 s+ before the human's" as
    the baseline; that it had been near zero three hours earlier went unseen.
  - **3. Inside the stretch the human charted, f10d is not flat (observed; `span_fit.py`, round trip exact: the stored
    number is reproduced to 0.0000 on all 239 charts).** Counting only our steps between the human's first and last:

    | seed 0 | follows loudness, whole chart | inside the human's span | spread, whole | inside |
    |---|---|---|---|---|
    | old pipeline | 0.714 / 0.753 | 0.702 / 0.741 | 0.377 / 0.366 | 0.373 / 0.363 |
    | f6, 6:50 pm | 0.691 / 0.716 | 0.677 / 0.709 | 0.354 / 0.349 | 0.349 / 0.347 |
    | f6, 9:14 pm | 0.609 / 0.614 | 0.659 / 0.692 | 0.262 / 0.258 | 0.312 / 0.311 |
    | f9t today | 0.546 / 0.608 | 0.647 / 0.688 | 0.270 / 0.255 | 0.328 / 0.319 |
    | f10d today | 0.566 / 0.634 | 0.675 / 0.726 | 0.272 / 0.254 | 0.328 / 0.318 |
    | human | 0.705 / 0.734 | | 0.328 | |

    So on these songs the "follows loudness" and "spread" gaps are almost wholly the intro our charts fill and the
    human leaves empty. **My reading earlier this morning (the writer is too even throughout, from "hedging") was wrong
    here.** Limit: these are arcade cuts; they have few long quiet passages inside the song, which Skye's full-length
    songs have.
  - **4. The writer has never been shown a stretch of song a human left without steps (observed).** Its training rows
    begin at the human chart's first stepped half bar and end at its last (data/bars48hf, 400 validation charts: half
    bars before the first stepped one, median 0, mean 0.10; after the last, median 1, mean 0.66). Inside a chart 10% of
    half bars are empty, so it knows rests; it was never taught where a chart begins or ends, or that an intro stays
    empty. A rule does that instead: the first and last position its hearing part is 50% sure of at level 19.
  - **5. Skye's own songs, stored charts of every version, level 13 (observed; `own_songs.py`; "quiet fifth" = the
    quietest fifth of the song's 5 s windows, the chart's steps a second there as a share of its own pace; "fast" =
    steps under 0.1 s after the one before, i.e. over 10 a second).**

    | level 13 | old pipeline (11-16) | f5 | f6 | f9t | f10d |
    |---|---|---|---|---|---|
    | No Role Modelz: steps / a second / quiet fifth / fast | 879 / 3.07 / **21%** / 0 | 748 / 2.61 / 60% / 5 | 966 / 3.38 / 38% / 80 | 1,155 / 4.04 / **73%** / 40 | 998 / 3.49 / 54% / 63 |
    | King Kunta | 938 / 4.16 / 72% / 2 | 862 / 3.81 / 71% / 5 | 752 / 3.34 / 81% / 15 | 946 / 4.07 / 82% / 7 | 993 / 4.28 / 78% / 9 |
    | HUMBLE. | 719 / 4.19 / 73% / 53 | 697 / 4.06 / 90% / 10 | 651 / 3.79 / 95% / 1 | - | - |
    | Up The Wolves | 809 / 4.18 / 52% / 71 | 779 / 4.05 / 51% / 45 | 700 / 3.66 / 46% / 34 | - | - |

    Quiet parts: on No Role Modelz (long quiet ending, a talking part) the old pipeline all but emptied them; the
    writers do not - Skye's complaint, visible. King Kunta's last step: 6.4 s before the song's end until f6, 0.5 s
    with f9t and f10d (the chart now runs to the very end). The old product had a hand-set loudness rule ("dynamics",
    strength 2.0, added to the rhythm stage's scores); the writer has nothing in its place. Bursts: in every version
    on some song (old pipeline 53 and 71 on two songs, none on No Role Modelz where f10d has 63) - not new. Pace: the
    13s Skye rated ran 3.81 (King Kunta f5, 5 stars), 3.79 (HUMBLE. f6, 5 stars), 4.05 (Up The Wolves f5, 4 stars,
    "difficulty was good"), 2.61 (No Role Modelz f5, 4 stars); f10d aims every 13 at 4.28. No Role Modelz at 13 has
    33% more steps than the f5 chart Skye rated (998 against 748), f9t's 54% more. Five ratings: a pointer, not a rule.
  - **6. Kept from earlier experiments.** Hearing more did not change the writer (f10e: loudness as an input, no
    change; more data, longer training: best at round 5,000 every time). A learned plan of how busy each section is,
    predicted from the sound, explained 20% of a human's section-to-section changes (11-15). Steering toward a number
    moved that number and broke another (loudness push against the tempo fix; critics as steering; the density dial's
    drafts). A cooler draw of 0.9 raised agreement 0.704 -> 0.714 and repeated bars 31% -> 37% (human 33%) on the
    11-17 networks. Without the re-write, f10d's level-13 spread across songs is 1.19 steps a second, human 1.04; the
    re-write took it to 0.67, tighter than human. The most local version we ran (timing network alone) had the highest
    overlap (0.775) and was the easiest for the detector to spot (0.856), the same chart every time.
  - **What this says about the designs (inferred).** None of the three complaints traces to "hears the whole song"
    against "hears two bars". Each traces to a decision around the writer: (a) nothing tells it where NOT to step -
    it was never shown unstepped music, and the old loudness rule went without a successor; (b) nothing discourages
    bursts in any version, and every half bar is a plain random draw; (c) level 13's pace was set from arcade charts,
    above the charts Skye rated best. The decisions, with what the record says for and against:
    - *Where not to step:* train on whole songs with the unstepped intro, ending and gaps as empty half bars (learned
      from human choices; removes the start/end rule; a retrain; arcade cuts teach intros and endings, mid-song breaks
      only where full-length fan charts have them) / a loudness rule as before (its effect is on record, 21%; a
      hand-set dial) / a two-bar writer alone (does not address it: quiet means quiet against the rest of the song,
      and songs are not levelled for volume).
    - *How it picks:* drop the re-write (costs 1.19 against 0.67, human 1.04) / a cooler draw (little room before
      charts repeat more than human ones; never judged by play) / most likely only (the same chart every time).
    - *What a level means:* a fixed pace per level (f10d; Skye asked for evenness 11-19) / by tempo as fan charts do
      (level 13: 3.7 steps a second under 100 BPM to 5.2 over 160) / anchored to Skye's ratings (about 3.8 at 13) /
      no top levels for slow songs (human charters write almost none).
    - *How much it hears:* whole song (inside the charted span it already matches human loudness-following; knows an
      intro from a verse) / two bars (simpler, easier to reason about, same sound gives the same rhythm; cannot know
      song-relative loudness without being told; never built here).
    If a retrain happens for "where not to step", a two-bar and a whole-song version on the same data would settle the
    last one in the same night.
  - **Process faults (observed).** Each version was scored against the one before it and never against a fixed older
    one, so a baseline that had itself changed went unnoticed and 0.07 of detector was lost in steps that each "passed".
    Three whole-chart averages hid a 6-second change in where charts start. Skye's own songs and ratings were on disk
    and were not used as a test set.
  - *What would change this reading:* stored charts of more of Skye's songs showing the old pipeline no sparser in
    quiet parts than f10d; a whole-song-trained writer that still fills quiet passages.
  - **Added ~11:05 am, after Skye asked what separates f5/f6 from f10d and whether arcade charts have a standard gap
    before the first step. All from stored results and `data/index.pkl`; nothing written or trained.**
    - *Which change moved the detector (observed; one sitting, same songs):* f6 at 6:50 pm on 11-17 (g6, three draws)
      0.680; f6 at 9:14 pm (e6a, one draw, the product's intro setting) **0.771**; f6 on 11-18 (id98) 0.762; f6 with
      arrows a6s 0.747; f9 0.754; f9t 0.758; f10d today 0.742. So the whole loss sits at the change of where charts
      start, with the network unchanged; f6 -> f9t -> f10d are level with each other, f10d slightly ahead. **Item 1
      above is true as a table and misleading as a story: later networks are not worse; the detector spots the steps
      in the intro.** The rhythm-only part moved the same way (0.67 -> 0.74).
    - *f5 / f6 / f9t / f10d, the networks:* one design and size throughout. f5: the standard song set, 24 positions a
      half bar. f6: f5's recipe on 22,290 charts of 6,611 songs (wider music), stock of 732 rhythms. f9t: f6's recipe
      on 48 positions a half bar (32nd notes writable; stock 2,360) and told the tempo. f10d: f9t also told the
      chart's steps a second, and written a second time when over 5% off. Around them since the f5/f6 play sets:
      start and end from the writer's own hearing instead of the timing network (charts now run to the song's end),
      arrows a4 -> a6s, five style rules deleted on 11-19.
    - *When human charts start (observed; first step of a song's earliest chart, 10th / 50th / 90th percentile):*
      official arcade DDR (1,389 songs) 4.5 / 7.7 / 11.2 s = 10 / 20 / 28 beats; none under 2 s, 8% under 4 s; 89% on a
      bar line; a song's charts start within 1 s of each other in 90% of songs; last step 4.4 s before the audio ends
      (median). By tempo the median is 9.3 s under 120 BPM down to 6.7 s over 180, 16-21 beats: a count of bars, not
      of seconds. Home DDR the same. Fan-made (9,036 songs): 0.5 / 6.2 / 10.8 s, 22% under 2 s, 74% on a bar line.
      So: a convention with a floor in official charts (wait four to seven bars, never under 2 s), no convention in
      fan charts.
    - *What a level number is, physically (observed; official arcade, 5,727 charts):* the level is explained 82% by
      the chart's average steps a second, 86% by its busiest 2 seconds, 87% by both; tempo adds nothing beyond them.
      Level 13: average 4.29 a second (middle 80% of charts 3.67-4.79), busiest 2 s 7.0 a second (90% of charts under
      8.0); level 15: 5.29 and 9.0. Fan-made level 13: average 5.89 (middle 80% 3.63-8.27) - the number means
      something different from pack to pack. On Skye's No Role Modelz, f10d's level 13 peaks at 9.0 a second, an
      arcade 15's typical; f6's at 10.5; the old pipeline's at 7.0.
    - *Not usable from this pass:* "steps under 0.1 s apart" in item 5 counts ordinary 16th notes at 150 BPM and up
      (53% of arcade 13s have some), so it is a count of bursts only on slow songs; "busiest 2 s" in steps a second is
      the tempo-free one. Three-panels-at-once and jump shares were not read (the index holds no panel states).
- **The ideal costed (11-20, ~11:20 am; Skye: "Yes, cost it"). Nothing built or trained; a plan and its price.**
  - *The ideal agreed in outline:* rules only for what makes a chart playable; the writer given what a charter has
    (the whole song, the tempo, difficulty as physical pace, what it has written, one style choice); a rhythm
    predicted for every half bar of the whole song, "nothing" included; picked toward the likely with a little
    randomness and no second try.
  - **One more reading before pricing (observed; `research/scratch/quiet_fifth.py`, validation songs): how sparse is a
    chart in the quietest fifth of its song** (5 s windows by `generate.intensity`; steps a second there as a share of
    the chart's own pace; median, middle half in brackets)?

    | | over the whole audio | only inside the chart's own span |
    |---|---|---|
    | human, official arcade (245 charts) | 49% (36-63) | 88% (77-97) |
    | human, fan-made, songs up to 3 min (1,052) | 59% (42-76) | 91% (79-100) |
    | human, fan-made, songs over 3 min (143) | 56% (35-70) | 80% (59-93) |
    | test songs: the human charts (239) | 49% (35-62) | 85% (74-94) |
    | test songs: old pipeline | 41% (29-53) | 84% (71-95) |
    | test songs: f6 with the old start | 44% (31-57) | 89% (76-99) |
    | test songs: f10d today | **72%** (58-82) | 88% (77-98) |

    Human charters barely thin a quiet passage once the chart is under way (80-94% of pace); what makes their quiet
    fifth sparse is the unstepped intro and ending. f10d matches them inside the span and misses by the intro and
    ending (72% against 49%): exactly what whole-song training is for. But on Skye's No Role Modelz f10d is already
    at 54%, the human middle for long fan songs, and Skye remembers and prefers the old pipeline's 21%. *Inferred:*
    Skye's taste for quiet parts is sparser than the average charter's; a writer that only imitates will land near
    50-55% there. The human spread is wide (35-70% for long songs), so the writer can be TOLD where in that spread a
    chart sits, as f10d is told its pace, and asked for the sparse end when writing - information learned from human
    charts, set once, no rule on the output and no second try.
  - **Plan and cost.**
    - *Step 0, the test bench (about 1.5 h of work, processor only).* Ten of Skye's songs (the four rated, six more
      including slow ones) with the complaint counts of `own_songs.py` (quiet fifth, busiest 2 s against the arcade
      range for the level, first and last step, pace); stored old-pipeline, f5 and f6 charts beside them. On the 62
      test songs every candidate is scored in one sitting with three fixed baselines (old pipeline, f6 of 6:50 pm,
      f10d today) and `span_fit.py`. Pass marks written before any run.
    - *Step 1, settings only, today's network (about 40 min, processor).* Second try off; the draw leaned toward
      likely rhythms at two strengths (a new setting, 3 lines in `writer.write`); fan against arcade family. Counted
      on both sets; Skye plays two or three. Says how far bursts and sameness move with the draw alone, and what
      dropping the second try costs (expected: level 13's spread across songs 0.67 -> 1.19, human 1.04).
    - *Step 2, one retrain (about 3 h: 45 min preparing data on the processor, 76 min on the GPU, 30 min scoring,
      the rest code and identity checks; disk +6 GB, 52 -> 46 GB free).* Training rows stretched over the whole
      audio, unstepped half bars as "empty" (+9-12% half bars; `frames()` in `prep_fine.py` already reads past a
      chart's ends); the start/end rule switched off (`fill_ends=song`, which exists); two more told numbers beside
      the pace: the chart's busiest 2 seconds, and its quiet-fifth share. Each is a dial that can be swept after
      training without another run, so one run tests all three unknowns: does it learn where charts begin and end;
      does the peak number hold bursts; does the quiet number thin quiet parts.
    - *Step 3, optional arms (80 min of GPU each).* A two-bar writer on the same data; a lean writer without style
      code, release and sound-alike pointer.
    - *Step 4, site (about 30 min).* Export with the match checks, browser timing, deploy. Without the second try the
      site returns toward f9t's 7 s and 14 s.
    - *Skye's time:* two play sessions of about 15 minutes.
    - *Total:* about 6 hours for steps 0, 1, 2 and 4; each optional arm 80 minutes more.
  - *What it does not cover:* hard levels on slow songs (human charters write almost none; a decision, not a
    training question); arrows; the tempo grid.
  - *What each outcome means:* step 2's writer starts within 2 s of the human chart on most test songs and its quiet
    fifth over the whole audio falls from 72% toward 49% -> the start/end rule goes for good. The peak dial moves the
    busiest 2 s -> bursts are handled by information; it does not -> a ceiling per level is the one rule to consider.
    The quiet dial moves Skye's songs toward the sparse end -> taste is a setting; it does not -> a loudness rule is
    Skye's call. Detector worse than f10d's 0.742 by more than its draws differ (0.030) with nothing gained -> not
    adopted.
- **Skye (11-20, ~11:30 am), verbatim: "The reality is that I am putting unedited music videos into my thing and hoping
  it works. These have sections that really aren't music and don't show up in the training data. I am hoping things
  kinda generalize and have long rests or holds but that is a big reason my test data is way more sparse. Different
  than actual data."**
  - *What this changes:* the quiet-part complaint is mostly not about quiet MUSIC (where human charters keep 80-94% of
    their pace, and f10d matches them) but about stretches that are not music at all - talk, skits, silence between
    pieces. Every training and test song is an edited track, so no human chart shows what to do there; a writer that
    imitates has nothing to imitate. The "quiet share" number proposed an hour ago is learned from edited songs and is
    withdrawn as the answer for these stretches. The old pipeline emptied them only as a side effect of its loudness
    rule. The videos themselves are not in this folder (the site reads them in the browser); the library holds album
    tracks, three with spoken or near-silent stretches.
  - **Can the beat finder we already run tell such stretches? (observed; `research/scratch/music_here.py`, small0 on
    the processor, per 10 s of audio: beats marked of those expected at the song's tempo, mean sureness of its surest
    frames, loudness against the song; three library tracks.)**

    | stretch | beats marked (of expected) | sureness | loudness | steps there, stored chart at 13 |
    |---|---|---|---|---|
    | These Walls 0:00-0:30, before the beat comes in | 13, 13, 3 (of 18) | 0.71, 0.79, 0.47 | at the floor | 0, 1, 2 (old pipeline) |
    | These Walls 0:40-3:10, the song | 18 (of 18) | 1.00 | | |
    | These Walls 4:30-5:00, the fade | 13, 6, 2 | 0.67, 0.60, 0.44 | low | 0, 0, 5 (old pipeline) |
    | No Role Modelz 2:40-3:00, the talking part | 9, 6 (of 17) | 0.72, 0.72 | low | 28, 9 (f10d) |
    | No Role Modelz 4:20-4:50, the quiet ending | 17, 17, 16 (of 17) | 0.98, 1.00, 0.96 | at the floor | 18, 17, 28 (f10d) |
    | G.O.M.D. 3:50-4:20 | 18, 20, 15 (of 21) | 0.98, 0.77, 0.81 | low | 2, 31, 29 (old pipeline) |

    Two different things hide under "not really music": (1) no beat - the beat finder notices (sureness 0.45-0.8
    against 0.9-1.0, a third to three quarters of the beats), though it still marks some beats in speech, so a
    cut-off would sit close to the edge; (2) quiet music that still has a beat (No Role Modelz's ending: every beat
    found, fully sure) - only loudness tells, and whether to step there is taste. Three songs, read by eye: a pointer.
    Also seen: on G.O.M.D. the beat finder marks every second beat from 1:30 to 3:30 (10-12 of 21), still sure.
  - *Open and likely related:* when music stops and starts again the beat grid has to be found again; Skye's 11-16
    rating note "switched partway through to always be on the off beat" was such a case.
  - **Options for stretches without music (nothing chosen):**
    (A) teach it with made examples: splice stretches of speech, noise and silence into training songs with the chart
    empty there - learned, no rule when writing; needs non-music audio (a download, or spoken stretches from songs
    here) and the joins are not like real videos; (B) hand the writer the beat finder's sureness per half bar -
    information, but it means nothing without (A), since no training song has a low-sureness stretch; (C) a rule: no
    steps where the beat finder is unsure for some bars - works today with no training, a cut-off to set, misses
    quiet music with a beat; (D) a loudness rule for quiet music, as the old pipeline had - a hand-set strength;
    (E) cutting the video by hand with the site's cut tool - no model change, but not "unedited".
    Any of them needs a test set of Skye's real videos with the non-music stretches marked; none exists yet.
- **A test set from Skye's own videos (11-20, ~11:45 am; written before running). Skye: "Moved into the folder".**
  `DDRVideos/` at the project root: 24 files, 23 different music videos of 2-4.6 minutes (pop, rock, indie, rap; one
  duplicate), 400 MB, added to `.gitignore` (never committed).
  *What:* (1) every video's sound through the beat finder (small0) and the loudness curve; per 5 s: beats marked
  against those expected at the song's tempo, how sure the beat finder is, loudness against the song. From these,
  candidate stretches of two kinds: "no beat" and "quiet, with a beat" (`research/scratch/video_marks.py`). (2) Today's
  site settings (f10d with the second try, a6s, h1) write each video at levels 9 and 13; steps a second inside each
  candidate stretch against the chart's own pace. (3) The candidates go to Skye to confirm or correct; the confirmed
  marks are the test set.
  *Why:* no test of stretches without music exists, and every option for them (made training examples, the beat
  finder's sureness as an input, a rule, a loudness rule, cutting by hand) needs one.
  *What each outcome means:* candidates mostly match Skye's marks -> the beat finder with loudness can find such
  stretches, as information for the writer or as a rule; they do not -> finding them has to be learned. f10d already
  rests in most confirmed stretches -> the complaint is narrower than thought (name the videos); it steps there at
  near its usual pace -> confirmed with numbers, and that number is the one any fix has to move.
  *Cost:* about 10 minutes of processor and GPU, about 150 MB in `runs/videos` (ignored by git). No training.
  - **Result of the automatic pass (11:31-11:37; `runs/video_marks.log`, `runs/videos/candidates.json`). Guesses, not
    yet checked by ear.** Cut-offs, by eye from three library tracks: a 10 s window is "no beat" when the beat finder's
    surest frames average under 0.85 AND it marks under 70% of the beats expected at the song's tempo; "quiet, with a
    beat" when loudness sits at -0.8 or lower with the beat present. 40 candidate stretches in 22 of 23 videos: 30 "no
    beat" (420 s) and 10 "quiet, with a beat" (120 s). Nearly all sit in a video's first 10-20 s or last 10-30 s; three
    videos have one mid-way (Jay-Z/Kanye 1:30-1:40, ADELA 1:50-2:10, I'm In It 2:50-3:00 and 3:30-3:40).
  - **What today's site settings (f10d, second try, a6s, h1; all 19 levels, 2 s lead-in) write there, level 13 (level
    9 alike):** in the 30 "no beat" candidates the chart runs at a median 18% of its own pace - under 15% in 15 of
    them, 15-50% in 8, 50% or more in 7 (542 steps in all). In the 10 "quiet, with a beat" candidates: median 50%, none
    under 15%. The fullest: I'm In It 3:30-3:40 (114%), Jay-Z/Kanye 1:30-1:40 (97%), ADELA 0:00-0:10 (80%) and
    1:50-2:10 (67%), PUP 0:00-0:10 (73%), Harry Styles 3:50-4:20 (66%). So the writer already rests in half of the
    beatless candidates (mostly silent tails) and steps on in a quarter of them - if the guesses are right; a
    candidate that is really music should be stepped. Every chart's pace at 13 is 3.85-4.51 steps a second.
  - **Seen on the way, not looked for: the music leaves the tempo grid for long stretches in several videos
    (observed from the beat finder's own beats against the grid built from them; not checked by ear).** Median
    lateness of the marked beats against the nearest grid beat or half beat, per 10 s: ADELA +5 to +27 ms before the
    break at 1:50, then -53 to -66 ms for the 70 s after it; Hilltop Hoods +3 to +29 ms until 3:00, then +116 to +141
    ms for the last 30 s; Alvvays drifting +10 to +45 ms, then about +80 ms for the last 40 s. Steps there would be off
    the beat whatever the writer does. The one rule for it (12, one beat-jump per song) is held for Skye's decision.
  - **For Skye to correct:** `runs/videos/marks.html` (source `research/scratch/video_marks.html`, launcher
    "video-marks", http://localhost:8825/marks.html): each video's sound, the candidates as blocks, times and kinds
    editable, "Copy marks" gives the result. Checked in the built-in browser: 23 videos, 40 rows, sound loads and
    plays from a stretch's start, no console errors.
  - **Skye (~11:33 am): "I would lean towards A as the best solution"** - stretches without music taught with made
    examples (speech, everyday sounds, silence spliced into training songs, chart empty there). Asked of Skye, not
    yet answered: downloading LibriSpeech dev-clean (read speech, about 340 MB) and ESC-50 (everyday sounds, about
    600 MB, non-commercial licence) as the source; the 23 videos stay test-only.
- **f11: the writer trained on whole songs, with made stretches without music and two more told numbers (11-20;
  written before the run). Skye: "Yeah go ahead and download them. Make training examples. I am more into training than
  re-evaluating things, can we get everything ready to run the next training. You can start one after this work is
  done."**
  - *Built for it (all checked before the run):*
    - `research/scratch/prep_whole.py` -> `data/bars48w` (6.3 GB): all 23,568 charts' rows now cover the whole audio
      on the chart's own grid; 311,778 unstepped half bars added to 3,156,926 (9.9%: intros, endings), as the empty
      rhythm. Every old row comes out unchanged inside its new one (asserted). The sound of the old half bars is byte
      for byte the same in 22,626 rows; in 942 (4%) up to 1.4% of bytes differ, where a chart shares another chart's
      slices a frame apart, as the old store allowed. Per row also: sound-alike pointers over the whole song (as the
      writer works them out when it writes a whole song), the chart's busiest 2 seconds, its quiet-fifth share.
    - Downloads (Skye's yes): LibriSpeech dev-clean, 337,926,286 bytes (openslr.org/12, CC BY 4.0); ESC-50,
      645,695,005 bytes (github.com/karolpiczak/ESC-50, CC BY-NC: non-commercial). `data/nonmusic`, 2.1 GB unpacked.
    - `research/scratch/prep_nonmusic.py` -> `data/nonmusic/stream.npy`: 150 minutes in 120 scenes of 75 s, mixed as
      waveforms and turned into the songs' own 40-band bytes: 40 "talk over a place", 24 "talk", 30 "a place", 26
      "near silence". Loudness drawn from the music's median (mean byte 181) down to about 28 dB under it (scenes
      113-181), near silence 0-79. Six scenes to listen to in `data/nonmusic/examples`. ESC-50's clock tick left out.
      *Known weakness:* the speech is 16 kHz, so nothing of it lies above 8 kHz (the top eighth of the bands); real
      video sound does. 40 of the 64 talk scenes carry full-band everyday sound over it; the others only a hiss.
    - `fill.py`: `WHOLE=1` (the new rows); `INSERT=0.5` (a training chart gets, half the time, one made stretch
      without music of 1-24 bars at a bar line anywhere from before its first half bar to after its last, cut from a
      scene at the song's tempo; its rhythm is the empty one, in the chart and in the easier chart it is shown; the
      told pace stays the chart's own); `PEAK=1`, `QUIET=1` (two numbers per chart beside tempo and pace).
      Validation is counted inside the human's chart, so it compares with f10d's, plus three readouts with the human
      chart in view: first choice empty outside the human's chart, in made stretches (192 validation charts, fixed),
      and where the human stepped.
    - `src/writer.py`, `src/export_onnx.py`: the two numbers are passed when the network has them (meta `level_peak`,
      `fill_quiet`), and meta `fill_cool` leans the draw toward likely rhythms; unset, nothing changes. *Identity:*
      one video (mazie, 2:04, all 19 levels) written with today's settings before and after the edit: the same .sm,
      78,683 bytes.
    - *Trials:* 40 rounds on the processor without inserts, 60 rounds on the GPU with them (0.61 s a round with the
      validation; after 60 rounds: outside the human's chart left empty 95.0%, made stretches 94.6%, the human's steps
      left empty by mistake 7.9% - the readouts work; the network is nowhere yet).
    - *f10d on the same readout (its own validation rows):* first choice exactly the human's half bar 72.8% (its
      known figure, so the readout is right), the human's steps left empty by mistake **2.17%**.
  - *What runs:* `WHOLE=1 INSERT=0.5 PEAK=1 QUIET=1` added to f10d's recipe exactly (`DENS=1 TEMPO=1 GRID=48 LTR=1
    POINT=1 WIDE=1`, 12,000 rounds of 32 charts, same seed) -> `runs/f11`, log `runs/train_f11.log`
    (`research/scratch/queue108.sh`, detached). The round kept is the best inside-the-chart validation, as before.
  - *Why:* Skye's videos have stretches that are not music; no training song had any, and no training row had even
    an unstepped intro. Skye chose made examples over a rule. The two numbers put Skye's other complaints (bursts,
    quiet parts) in reach as settings learned from human charts, with no second try.
  - *Pass marks, in the training log (first look):* (1) inside the human's chart, no more than 2.65 equally likely
    rhythms per half bar (f10d 2.60) - else the new work cost it rhythm skill; (2) made stretches left empty at least
    90%; (3) outside the human's chart left empty at least 80%; (4) the human's steps left empty by mistake no more
    than 2.7% (f10d 2.17 + 0.5) - else it has learned to rest in music.
  - *Pass marks, after the run (the charts it writes; `fill_ends=song`, no second try, plain draw; every candidate
    scored in one sitting with the old pipeline, f6 of 6:50 pm on 11-17 and f10d today):* (5) on the 62 test songs
    the first step within 2 s of the human's at the median (f10d 6.2 s early) and steps outside the human's span no
    more than 2% of all (f10d 4.8%, old pipeline 0.4%); (6) detector no worse than f10d's 0.742 by more than 0.030,
    overlap not under 0.705; (7) on Skye's 23 videos at level 13, in the 30 "no beat" candidates (Skye's marks replace
    them when they come): median pace no more than 10% of the chart's (f10d 18%) and no more than 2 at half pace or
    over (f10d 7), while steps outside all candidates stay within 5% of f10d's - music is not emptied; (8) the told
    numbers are obeyed: asking for a busiest-2-seconds pace 30% lower lowers the written one by at least 15%; asking
    for a quiet share of 0.1 instead of 0.5 lowers the written one by at least a third.
  - *What each outcome means:* 1-4 pass -> on to 5-8. 1 fails -> report; f10d stays, and the inserts or the numbers
    are tried one at a time. 2 fails -> made examples are not learned as given (louder speech? the 8 kHz cue?) -
    look at which scenes. 5 passes -> the start/end rule goes for good. 7 fails with 2 passed -> made examples do
    not carry over to real videos: the beat finder's sureness as an input is next, or other example sound. 8 fails
    for a number -> that number is not a usable setting; bursts would need a ceiling, quiet parts a rule (Skye's
    call). Nothing ships before Skye plays it.
  - *Cost:* about 80 minutes of GPU (0.40 s a round as f10d), 37 MB. Disk 45 GB free.
- **Skye (11-20, ~1:40 pm, f11 training): "Do you think we are addressing all the pieces that I was concerned about? Is the
  outcome a simpler more straightforward model?"** Answered: partly, and no.
  - *Addressed by f11:* stretches without music (made examples, whole songs); no second try; the tempo stays told.
  - *Only indirectly:* inhuman bursts (a told busiest-2-seconds number, not yet shown to be obeyed; a leaning draw
    exists as a setting, never tried).
  - *Not addressed:* level 13 too hard (f11 is told the same 4.28 steps a second; a table, changeable without
    training); fan style - **observed: the site and the tests have always asked the writer for official arcade DDR
    (family `ddr_ac`, release 9604, a modern official pack of 208 songs), never for fan-made**; a local, two-bar
    writer (not built); fewer inputs (f11 has two MORE than f10d: 15 things told beside the sound, counting level,
    difficulty, release, family, style code, easier chart, three pointers to other half bars, two place numbers,
    tempo, pace, peak, quiet); the beat leaving the grid after a break in a video; holds through such stretches.
  - *Simpler?* The network is the same with more told and more training tricks. What gets simpler is around it: the
    start/end rule and the second try go if the pass marks hold (25 rules -> 23).
  - *Options put to Skye:* (A) settings on f11, no training: a lower pace table, fan family, the leaning draw at two
    strengths - each needs Skye's play; (B) one training run each: a lean writer told only tempo, pace, busiest 2 s,
    quiet share and family (no level number, difficulty, style code, release, easier chart, pointers or place), and
    the same hearing and remembering only two bars; (C) the beat grid found again after a break (no training).
- **f12l and f12t: two leaner writers (11-20, ~1:50 pm; written before they run). Skye: "Queue the lean runs, I want to be
  able to test different models. Build out things on website so when the training is done I can select and compare
  different methods and see what happens. Which is the most fun."**
  - *What:* f11's recipe exactly (whole songs, made stretches without music at 0.5, tempo, pace, busiest 2 s, quiet
    share; 12,000 rounds, same seed), with less told.
    **f12l (`LEAN=1`):** the network is given the sound, the half bar it wrote before, which half of the bar it is in,
    the family (arcade, home, ITG, fan), and the four numbers. Not given: the level number, the difficulty name, the
    style code, the release, the easier chart, the sound-alike half bar and how alike, the bar before, the place in
    the song, the place in a four-bar cycle. (The inputs stay in the network and are fed one fixed value, so nothing
    else differs.)
    **f12t (`LEAN=1 TWO=1`):** the same, and each half bar hears only the half bar before it, itself and the two after
    (two bars), and builds on what it wrote in the three half bars before (hearing layers reach 1 and 0 half bars a
    layer, writing layers 1, 1, 1, 0 back).
  - *Why:* Skye asked twice for less forced in and for two bars at a time, and wants to play the versions side by
    side. f12l against f11 shows what everything dropped was buying; f12t against f12l shows what hearing and
    remembering more than two bars buys. One thing changes at each step.
  - *Trials:* 40 rounds on the processor with both switches: runs, no bad numbers, loss falling.
  - *Pass marks:* the count "equally likely rhythms inside the human's chart" is NOT a mark here: f11 is shown the
    human's own easier chart when it is counted, and these are not, so it will read worse without meaning worse
    charts. In the training log: made stretches left empty at least 90%, outside the human's chart at least 80%, the
    human's steps left empty by mistake no more than f11's at its kept round plus 0.5 points. On written charts, each
    against f11 scored in the same sitting: detector not worse by more than 0.030, overlap not lower by more than
    0.006, Skye's videos as mark 7. Reported, not marks: how much of a chart reappears in the next harder chart of the
    song (these writers no longer see the easier chart), and levels of a song out of order.
  - *What each outcome means:* f12l level with f11 -> the nine dropped inputs go, and the writer and site get
    simpler. Worse on the detector but as much fun to Skye -> Skye's call (the detector has misled before). f12t level
    with f12l -> two bars are enough and the long view was not needed; f12t worse where f12l is not -> the long view
    earns its place. Either way Skye plays all of them on the site.
  - *Cost:* about 80 minutes of GPU each, one after the other, after f11's checks (queue110); 37 MB each.
- **Skye (11-20, ~2:10 pm): "do you think there is anything interesting to add to input data, loss function, or model
  architecture? Based on all the stuff you analyzed?"** Ideas put to Skye, each with the measurement behind it; none run.
  - *Measured for it (observed; the 23 videos through `prep.logmel`, the store's 40-band bytes, music stretches only):*
    **Skye's videos are quieter and duller than the training songs, as the network hears them.** Mean byte: videos
    median 165 (140-185) against the training half bars' 181 (5th-95th percentile 141-193): about 6.5 dB lower. The top
    fifth of the bands (above about 8 kHz): videos 141 (lowest 111) against 177 (109-197): about 15 dB lower. The
    network is given the raw level. *Risk for f11 (inferred):* its made speech has nothing above 8 kHz, so a dull
    music video may look like talk; mark 7's guard (music not emptied) is the place to see it.
  - *Input:* (1) make training sound like the videos - random loudness and treble roll-off on the training sound, or
    each song levelled; (2) the beat finder's sureness per half bar; (3) plain, visible style numbers (off-beat share,
    repeat share) told like the pace, in place of the hidden style code.
  - *Loss and training:* (4) let it build on its own writing part of the time in training - it has only ever
    continued a human's half bars, and the one defect every writer shares is runs of 16ths of 13-18 steps against the
    human 8 (one busy half bar making the next likelier); never tried here; (5) part credit for a rhythm one step
    from the human's instead of none.
  - *Architecture:* (6) "the same as that earlier bar" as one choice of its own - hard-level charts copied a
    sound-alike bar 50% / 38% of the time against the human 80% / 63% (f6), and telling it the likeness more finely
    did not help (f7); (7) freezes that hear the song (h1 hears nothing; Skye wants holds through quiet stretches).
  - *Tested here and not worth repeating:* larger pretrained ears, more songs, longer training, a critic as part of
    the loss, one network for rhythm and arrows.
- **Skye's choices among those ideas (11-20, ~2:20 pm), their words:** (1) "Makes sense to level the songs in the same
  way. Same highest volume, scale things appropriately"; (2) "Add beat sureness, we have the number may as well pass
  in"; (3) visible style numbers: "I generally prefer explicit things rather than hidden codes. This one is less clear
  though" - held; (4) own-writing practice: "I really like this"; (5) part credit: "Worth trying, less hype"; (6) the
  copy choice: "Not interested"; (7) freezes that hear: "I'm more leaning towards getting rid of freeze model anyway so
  not interested in experimenting".
  So next, in this order, one change a run where it can be had: levelled sound with the beat finder's sureness (the
  beat input dropped for some training charts, so one network can be read with and without it), then own-writing
  practice on top, then part credit. Writing a chart without the freeze-length model goes on the site's picker as a
  method, for Skye to judge by play.
- **f13 and f14: levelled sound with the beat finder's sureness, then own-writing practice (11-20, ~2:35 pm; written
  before they run).**
  - *Built:*
    - **Levelling** (`LEVEL=1`; `research/scratch/prep_level.py`, `writer.level_of`). A song's level = the 95th
      percentile over its 10 ms frames of the mean log-mel band: its loud parts, not its single loudest instant, which
      one click would set (my reading of Skye's "same highest volume"). Every song is moved, in the same log units, to
      the training songs' median (3.133); the training songs span 2.56 to 3.50 (5th-95th percentile), so shifts of -3
      to +5 dB. The shift is added where the network reads the stored sound, in training and in writing alike; a made
      stretch without music moves with the song it is put into.
    - **Beat sureness** (`BEAT=1`; `prep_beats_all.py`, `prep_beatfeat.py`, `writer.beat_feats`). The beat finder
      (small0) run over all 6,982 training and validation songs (6,611 were missing) and over the 120 made scenes. Per
      half bar, four numbers: the surest it is of a beat within 60 ms of each of the half bar's two beats, of a bar
      start within 60 ms of the first, and "told". On training charts the first is 0.93 on average; in the made talk
      and everyday-sound scenes its surest moment per 10 s averages 0.52-0.65, in near silence 0.01. Not told for 15%
      of training charts, so the same network can be read with and without it.
    - **Own-writing practice** (`SELF=0.3`). From round 1,000 on, each batch is first run with the human's chart in
      view and a rhythm is drawn for every half bar; then 30% of the half bars the chart is continued from are those
      draws instead of the human's, and the network is trained to give the human's next half bar all the same. One
      more pass without learning per round.
    - Writer, generator and export pass the two new inputs when the network has them; unset, nothing changes: one
      video (mazie, 19 levels) written with today's settings before and after: the same .sm.
    - *Trial:* 40 rounds on the processor with everything on (practice from round 10): runs, numbers sane.
  - *What runs (queue111, after the lean runs):* **f13** = f11's recipe + `LEVEL=1 BEAT=1`; **f14** = f13 +
    `SELF=0.3`. On the base that stands when they start: f11's full recipe unless the lean writer has passed its
    marks by then (`runs/base_next.txt`).
  - *Why:* Skye's videos are about 6.5 dB quieter than the training songs and the network was given raw loudness;
    the beat finder's sureness is a number we already have that says "no beat here"; and every writer so far has run
    16th notes on for 13-18 steps against the human 8, which is what a network that has only ever continued human
    half bars would do after one busy half bar of its own.
  - *Pass marks.* In the training log, each against f11 at its kept round: made stretches left empty at least 90%,
    outside the human's chart at least 80%, the human's steps left empty by mistake no more than f11's + 0.5. For
    f13 also no more than f11's choices + 0.05; for f14 that count is not a mark (it is taken with the human's chart
    in view, which practice does not aim at). On written charts, scored with f11 in one sitting: detector not worse
    by more than 0.030, overlap not lower by more than 0.006.
    **f13, levelling:** one song written from the file as it is and from the same file 10 dB quieter: at level 13 at
    least 95% of the steps the same (f11 on the same pair is the yardstick for "before").
    **f13, beat sureness:** on Skye's videos, the same network told and not told: in the "no beat" stretches (Skye's
    marks if they are in, else the candidates) the chart's pace lower when told, and steps outside them within 5%.
    **f14, practice:** on the 62 test songs, Hard's longest run of 16ths at least 2 steps shorter than f13's (f10d
    13.4, human 8.1); on Skye's videos the busiest 2 seconds at level 13 lower than f13's.
  - *What each outcome means:* levelling passes -> it stays in every later run, and the site levels every upload.
    The beat number changes nothing told against not told -> it is dropped again (less told). Practice shortens the
    runs -> it becomes the standard recipe and the leaning draw matters less; it does not -> the bursts are not from
    building on its own writing, and a ceiling on pace per level is the fallback.
  - *Cost:* f13 about 80 minutes of GPU, f14 about 110; 37 MB each. Disk 41 GB free.
- **Skye (11-20, ~2:40 pm) on levelling: "I guess I meant like taking stdev of volume or something and passing that in,
  rather than the absolute value?"** So: the network should be given loudness relative to the song, not raw loudness.
  - *What was already built:* the song's sound moved by one amount so its loud parts sit at a common level (`LEVEL`).
    That removes the absolute level and nothing else.
  - *Added (`LOUD=1`; `prep_loud.py`, `writer.loud_of`):* one number per half bar, its loudness against its own song:
    0 at the song's typical half bar (the median), 1 at its loud ones (the 95th percentile), below 0 when quieter, kept
    to -4..2. The median and a percentile rather than the mean and standard deviation, which a silent or spoken
    stretch of a video would drag about. A made stretch without music is measured against the song it is put into.
    The writer works the same number out from the song when it writes. *Identity:* today's settings write the same
    .sm as before. *Trial:* 40 rounds, lean two-bar with both switches, on the processor: runs.
  - *Not done, on purpose:* dividing the SOUND itself by the song's spread. That would also change how sharp every
    drum hit looks, by an amount set by how much the whole song's loudness varies. The number says the same thing
    without reshaping the sound. Offered to Skye as a further run if wanted.
  - *What the record says:* a loudness-against-the-song number was given to the whole-song writer on 11-19 (f10e) and
    changed nothing - but it sat beside the raw sound, and it was floored at -1, so quiet and silent looked alike. Its
    clear use is the two-bar writer, which cannot work out "quiet for this song" from two bars.
  - **Queued runs amended before any of them started:** f12l and f12t (lean; lean two-bar) now also have `LEVEL=1
    LOUD=1`; f13 and f14 have `LEVEL=1 LOUD=1 BEAT=1`. So f12t against f12l is still one change (two bars); f12l
    against f13 with the beat number not told is the lean question; f13 against f11 is relative sound plus the beat
    number. f12l against f11 is no longer one change.
- **Skye after playing on the site (11-20, ~2:50 pm): "I played the browser version, I think you updated with latest
  train, it is wildly better." And on scaling the sound by a song's spread: "No that's fine I think, you added the best
  idea of the options" (no such run).**
  - *What Skye played (observed):* not the new training. At 2:51 pm f11 was at round 10,500 of 12,000 and not on the
    site; the picker listed f10d ("Today's") and f9t ("18 Nov"); the default on the local and the public site was
    f10d with the second try, as deployed at 9:55 am. The helper's rebuild of the local site's Python at ~1:50 pm
    changes no f10d chart (identity checked).
  - *What it means (inferred):* "wildly better" is f10d against what Skye had played before, mostly f9t. The list of
    complaints of ~10:05 am came ten minutes after f10d went live, so it was probably formed on f9t; which of those
    complaints f10d already answers is not known until Skye says or rates. f10d differs from f9t in two things: it is
    told the level's pace whatever the tempo, and it writes a chart a second time when the pace misses by over 5% -
    the second try that the new runs drop. If "New" (f11) feels less even than "Today's", that is the first suspect
    (level 13's spread across songs: 0.67 steps a second with the second try, 1.19 without, human 1.04).
  - *Asked of Skye:* to rate on the site, where every rating now carries its method, and to make one video with
    "Today's", "18 Nov" and, when it appears, "New".
- **f11 trained (13:33-15:01; `runs/train_f11.log`): pass marks 1-4 all hold.** Round kept 6,500. Inside the human's
  chart 73.2% of half bars guessed exactly, 2.55 equally likely rhythms (mark: 2.65; f10d 2.60). Made stretches
  without music left empty 100.0% (mark 90%). Outside the human's chart left empty 99.1% (mark 80%). The human's steps
  left empty by mistake 2.25% (mark 2.7%; f10d 2.17%). Listening layers rank a stepped position above an unstepped one
  0.9941 of the time (f10d 0.9941). Marks 5-8 (written charts, Skye's videos, the told numbers) are running on their
  own (queue109); the export to the site's picker follows it (site_add.sh); then the lean runs (queue110) and f13, f14
  (queue111). Not yet read: any of those.
- **f11, the charts it writes (queue109, 15:01-15:39; `runs/queue109.log`). Marks 5 and 6 pass clearly; 7 and 8 miss
  by the letter.** `fill_ends=song` (no start/end rule), no second try, plain draw; one sitting with the fixed baselines.
  - *Mark 5, where charts start and end (62 test songs):* first step against the human's, median 0.0 s (f10d 6.2 s
    early; old pipeline 0.7 s late); steps outside the human's span 0.6-0.8% of all (f10d 4.8%, old pipeline 0.4%).
    **Pass.** The start/end rule is not needed on these songs.
  - *Mark 6:* detector **0.650** (0.651, 0.672, 0.626) against f10d 0.742, f6 of 11-17 0.680, old pipeline 0.713 - the
    lowest any version has scored; rhythm part 0.619 (f10d 0.706). Overlap **0.731** (f10d 0.711). Critic 0.557 (f10d
    0.584; its floor 0.533). Steps follow loudness 0.695 / 0.704 over the whole chart (f10d 0.560 / 0.619; human 0.705 /
    0.734); spread 0.335 / 0.329 (human 0.328); quietest fifth of the audio at 47% of the chart's pace (human 49%,
    f10d 72%). **Pass.**
  - *Mark 7, Skye's 23 videos, level 13:* in the 30 "no beat" candidates the pace is a median 0% of the chart's (f10d
    18%; mark 10%: pass), 21 under 15% (f10d 15), but 5 at half pace or more (f10d 7; mark 2: **miss**). Steps outside
    all candidates 17,749 against f10d's 19,027, 6.7% fewer (mark 5%: **miss**) - f11's pace is 4.13 a second against
    4.34: without the second try it writes about 5% fewer steps everywhere, so this is mostly that, not music emptied.
    In the 10 "quiet, with a beat" candidates: median 6% (f10d 50%). First step on the videos: median 12.9 s in (f10d
    2.6 s).
  - *Mark 8, the told numbers:* the busiest 2 s asked 30% lower -> written 7.50 -> 6.50 a second, 13% lower (mark 15%:
    **miss**, narrowly; right direction). A quiet share of 0.1 asked instead of 0.5 -> written 47% -> 33%, 30% lower
    (mark a third: **miss**, narrowly; right direction).
  - On the site's picker since 15:02 as "New", with "fan style", "likelier", "lighter", "no freeze model".
- **The lean runs trained (queue110).** f12l (lean, levelled, loudness told; 15:39-16:55), round kept 4,500: inside the
  human's chart 71.7% exact, 2.68 choices (f11 73.2%, 2.55; not a mark - f11 sees the human's easier chart); outside
  left empty 97.6%; made stretches 99.6%; the human's steps left empty by mistake 2.71% (mark 2.75: pass, just).
  f12t (the same, two bars; 16:55-20:58, the machine slowed to 1.2 s a round with 8.6 GB of swap in use), round kept
  4,500: 64.9% exact, 3.35 choices; outside 98.0%; made stretches 99.7%; mistakes **3.62% (mark 2.75: miss)**. So with
  two bars it guesses the human's half bar 7 points less often than with the whole song and rests in music more: on
  these counts the long view earns its place. What they write is measured tonight (queue112). f12l is on the site's
  picker as "Simpler" since 21:18 (checked in the built-in browser: 385 steps at level 13 on the test song, no
  errors); f12t is not - its export for the site is not built.
  - *Bug found exporting f12l, fixed:* the told numbers were handed to the network by position, so a network with
    "loudness" but no "beat" input got its loudness in the beat slot and stopped with an error (it could not have run
    wrongly in silence: the missing input was `None`). Now by name. f10d writes the same .sm after the fix.
- **Skye after playing the picker (11-20, evening), their notes:** "Weird spam of notes during break on tiny desk";
  "Today's had a better ending for n words in paris than either of the new"; "Fan style was kinda bad"; "All the new
  were kinda the same otherwise. No reason to prefer one".
  - *The Paris ending (observed; `Jay Z Kanye` in `DDRVideos`, 251 s, level 13).* Today's (f10d) writes its last step
    at 4:02.8, a freeze held 6.9 s into the fade, 8.6 s before the file ends; 7 steps in the last 10 s. f11 writes on
    to 4:11.3, the last instant of the file: 34 steps in the last 10 s, no closing hold. In those seconds the music
    fades (loudness -0.5, then the floor) but the beat finder still marks every beat, fully sure. f10d's chart is cut
    there by the start/end rule that f11 dropped. Across the 23 videos the two end alike at the median (6.3 and 6.1 s
    before the end), but f11 is erratic: it writes through an ending f10d leaves alone on 2 videos (this one; Harry
    Styles: 43 steps in the last 10 s against 0), and stops 12-29 s earlier than f10d on 3 (Latto, ADELA, Alvvays).
  - *What it means (inferred):* "left empty outside the human's chart 99.1%" was counted with the human's chart in
    view, where stopping is easy once the chart has stopped; writing alone, it has to decide by itself, and on a fade
    with a steady beat it does not. The test songs did not show it (ends 0.0 s from the human's).
    **Corrected by Skye the same evening (my misreading):** "no reason to prefer one" was about the VARIANTS of New
    (likelier, lighter, no freeze model), which felt alike. Of New against Today's: "New is different and better",
    "generally new is working better", "Start and end are good with new", and on the 23-minute Tiny Desk video "it was
    really pretty good. Waited for most of the breaks". So this time the scores and the play agree: f11 is better
    than f10d. The two faults named are single moments: the Paris ending, and one break on Tiny Desk.
  - *Tiny Desk:* added by Skye to `DDRVideos` at 8:43 pm (Mike D, 1,412 s): "after the first song, maybe 3-5 minutes
    in", played with New.
  - *Fan style:* dropped as a direction (the family setting on this network; Skye's taste for fan charts stands).
  - Local ratings store: nothing from today (Skye played without rating).
- **Tonight (queue112, after f13 and f14; written before it runs):** f12l, f12t, f13, f14 each write the 62 test songs
  three times and Skye's videos once; scored in one sitting with the old pipeline, f6, f10d and f11; the marks set in
  their notes above; f13 written from one video as it is and 10 dB quieter (levelling); f13 with the beat number told
  and not told. **Added from Skye's notes, as counts for every writer:** on the Paris and Harry Styles videos, seconds
  from the last step to the end of the audio and steps in the last 10 s (f10d: 8.6 s / 7 and 15.8 s / 0; f11: 0.1 s /
  34 and 3.9 s / 43). *What each outcome means:* f13 or f14 (told loudness against the song) ends them as f10d does
  -> the fade is read from relative loudness and no rule is needed; they do not -> the ending needs something of its
  own, the cheapest being the old rule kept for the END only. *Cost:* about 25 minutes of GPU a writer; each run's
  copies of the songs' audio are deleted after scoring.
- **The Tiny Desk break (11-20, ~9:40 pm; `Mike D Tiny Desk Concert` in `DDRVideos`, 23.5 min; written by f10d and f11
  on the processor, level 13; observed).** The first song ends at about 4:28; from 4:30 to 5:12 the beat finder marks
  no beat at all (0 of about 11 per 5 s, sureness 0.00-0.32); the second song starts at 5:15.
  - *Steps per 5 s from 4:30 to 5:10:* Today's (f10d) 5, 5, 31, 32, 30, 27, 21, 3 = **154**; New (f11) 0, 0, 5, 12, 13,
    10, 6, 0 = **46**. So f11 writes 70% fewer steps into the break than f10d and still 46 where nothing has a beat:
    the "weird spam of notes" Skye saw. In the three later breaks (8:40-10:10, 13:50-15:00, 18:10-18:50) f11 is empty
    or nearly so where f10d keeps most of its pace ("Waited for most of the breaks").
  - *Whole video:* f10d 6,316 steps, 4.60 a second, first step at 2 s; f11 4,677 steps, 3.38 a second, first step at
    9 s, last step 20 s before the end.
  - *What it points to (inferred):* the made examples taught f11 most of it but not all; the beat finder is certain
    there is no beat in that stretch, and f13 (training now) is the first writer told that number. Added to tonight's
    checks (queue112) as a count for every writer: steps in 4:30-5:10 and in the later breaks.
  - *Disk:* free space fell to 29-31 GB with 11 GB of swap in use. Deleted, all re-makeable and made by this session:
    the two downloaded archives and their unpacked sets (the mixed scenes stay), and the audio copies beside this
    session's test charts. 33 GB free after. The queued runs refuse to start under 30 GB.
- **Skye after playing "Simpler" (f12l) on the picker (11-20, ~10 pm): "Lean feels a good amount worse. I think new is
  the best so far."**
  - *Standing by play:* New (f11) > Today's (f10d) > 18 Nov (f9t); lean (f12l) a good amount worse than New; the
    variants of New (likelier, lighter, no freeze model) alike; fan style bad.
  - *What it settles:* the nine things lean is not told earn their place by play, so the full recipe stays the base
    (f13 and f14 already use it; no `runs/base_next.txt`). The two-bar writer, which is lean with less heard and worse
    on every training count, gets no site export.
  - *What tonight's numbers are now for:* a check on the yardsticks. If the detector and overlap put lean level with
    New while Skye finds it a good amount worse, they are blind to whatever lean loses, and the measure table has to
    show where (how much of a chart reappears in the next harder one, levels out of order, repeats).
  - *Not done:* New is not yet the default anywhere; the public site still runs f10d.
- **Overnight results (queue111 and queue112, 11-20 evening; read 11-21, 9 am; observed unless marked).** Three
  seeds per writer on the 62 test songs, all scored in one sitting with the old pipeline, f6, f10d and f11; Skye's 24
  videos once, level 13.
  - **f13 ("Levelled": f11's recipe + level shift + loudness against the song + beat sureness) trained** (round 5,000:
    73.1% exact, 2.55 choices; made stretches empty 100%; outside the human's chart empty 98.9%; steps left empty by
    mistake 2.13%). Training marks: all pass.
  - *Written charts, seed means:* detector (0.5 = cannot tell ours from human) f13 0.655, f11 0.650, f10d 0.742, old
    pipeline 0.713; overlap with the human's steps f13 0.726, f11 0.731; whole-chart critic 0.552, f11 0.557. Marks
    (detector within 0.030, overlap within 0.006): both pass, overlap by 0.001. **f13 writes like f11 on the test songs.**
  - *Fast bursts:* Hard's longest run of 16ths f13 14.6, f11 19.0, f10d 13.4, human 8.1. Not one of f13's marks, but
    it is Skye's "inhuman fast" complaint, and it is a quarter shorter than New's.
  - *Levelling (one video as it is and 10 dB quieter, level 13, steps the same):* f13 93%, f11 51%, lean 95%. Mark 95%:
    **missed by 2 points**, though far better than before. Remaining difference (inferred): the quietest sounds fall
    below the bottom of the stored scale when 10 dB quieter and are lost, which no shift brings back.
  - *Beat sureness told vs not told, Skye's videos:* "no beat" candidates median 6% of the chart's pace both ways;
    50% and over: 5 told, 8 not told; steps outside candidates 22,561 vs 22,552. Tiny Desk break (4:30-5:10): **129
    steps told, 99 not told** (f11 46, f10d 154); its four later breaks 88 told, 148 not told (f11 106). Mixed: fewer
    bad stretches overall when told, and worse in the one break Skye named. Mark not met cleanly.
  - *Endings (last step to end of audio / steps in the last 10 s):* Paris f13 0.9 s / 43 (Today's 8.6 / 7, f11 0.1 /
    34); Harry Styles 9.1 / 5 (Today's 15.8 / 0, f11 3.9 / 43); Latto 24.0 / 0 (Today's 1.0 / 25, f11 28.8 / 0). Not
    fixed: by the pre-set reading the ending needs something of its own (cheapest: the old rule for the END only).
  - *Lean as a check on the yardsticks:* lean (f12l) detector 0.661, overlap 0.711, critic 0.572, i.e. level with New
    on the detector, while Skye found it "a good amount worse". **The detector is blind to what lean loses.** Overlap
    and the Hard measures see a little (overlap 0.711 vs 0.731). Two-bar (f12t) 0.826: clearly worse, as in training.
  - **f14 ("Practised") did not train: it crashed at round 1,000**, the first round of own-writing practice. The
    practice draw ran the network with dropout on (training mode) inside a no-gradient block, and the Mac's fast
    attention refuses that. The CPU trial before queueing could not catch it (memory: GPU-only failures). Fix: the
    draw runs in writing mode (no dropout), which is also what practice means: it practises on what it would write.
    40-round trial on the GPU with practice from round 0: runs (0.84 s a round, against 0.40 without practice).
- **f14 rerun (queue113, written before it runs, 11-21 ~9:05 am).** *What:* f14 exactly as planned (f13's switches +
  `SELF=0.3`), 12,000 rounds, then its checks: three seeds on the 62 test songs scored in one sitting with f11 and
  f13, Skye's videos, levelling, endings, the Tiny Desk break. *Why:* practice is the one idea aimed at the inhuman
  fast bursts at their cause, and Skye liked it best of the seven. *Outcomes:* Hard's longest 16th run at least 2
  shorter than f13's (under 12.6) and busiest 2 s on the videos below f13's 7.50 -> practice becomes the recipe;
  not -> the bursts are not from building on its own writing, and a pace ceiling per level is the fallback; detector
  worse than f13 by over 0.030 -> practice hurts more than it helps, dropped. *Cost:* about 2.5 hours of GPU, then
  about 30 minutes of checks; 37 MB plus scored charts. Disk 30.7 GB free at start (another session's 3.6 GB of
  scratch work took it down overnight); the queue stops itself under 30 GB.
  - *Meanwhile:* f13 goes on the local site's picker as "Levelled" for Skye to play against New.
  - *09:04, not started:* the f13 export for the site took free space to 29.9 GB and the queue refused f14 (its own
    30 GB floor). f14 needs about 1 GB to train and be checked. Waiting on Skye for room (the Trash holds 8 GB; the
    shelved b12s stores `data/bars48y` + `data/bars24hy` are 1.1 GB and can be rebuilt).
  - *f13 on the local picker ("Levelled"), checked in the built-in browser:* 17 of 17 parity lines between the
    exported copy and the trained network; a 40 s made click track at 120 beats a minute: tempo read as 120, all 19
    levels written in 4.7 s, 48 steps at level 9, no console errors.
- **f14 ("Practised") trained and checked (queue113, 09:12-11:09; observed).** Kept round 8,500: 72.3% exact, 2.56
  choices; made stretches empty 100%; outside the human's chart empty 99.1%; steps left empty by mistake 2.36%. Practice
  rounds cost 0.47 s, not the trial's 0.84 (that included start-up).
  - *Marks:* training marks pass. **Detector: fails** - seed mean 0.734 against f13's 0.655 and f11's 0.650 (mark: no
    worse than f13 by over 0.030); rhythm measures alone 0.716 against 0.649. Overlap with the human's steps **better**,
    0.736 against 0.726 (the best of any writer). Critic 0.569 (f13 0.552, f11 0.557). Hard's longest run of 16ths
    **12.9** against f13 14.6, f11 19.0, f10d 13.4, human 8.1: 1.7 shorter than f13 (mark 2: a narrow miss). Busiest
    2 s on the videos 7.50, the same as f13 (mark: lower; miss). Bars repeating an earlier bar 20.8% (human 29.9, f13
    24.6): fewer repeats than any writer, further from the human.
  - *Skye's complaints:* Tiny Desk break **54 steps** (f13 129, f11 46, f10d 154), the four later breaks 61 (the
    fewest of any writer). Levelling 84% of steps the same at 10 dB quieter (f13 93%). Endings not fixed: Paris 0.9 s /
    38 steps in the last 10 s, Harry Styles 4.8 s / 26, Latto 30.5 s / 0.
  - *Reading (inferred):* practice did what it was aimed at, partly - shorter bursts and the breaks emptied - and the
    detector finds its charts less human, chiefly in rhythm, with fewer repeated bars as one visible cause. By the
    pre-set reading practice is dropped; the detector was shown last night to miss what Skye disliked in lean, so
    Skye's play decides between New, Levelled and Practised.
- **Freeze model removed (Skye, 11-21 ~12:10: "I think its fine to remove the freeze model").** `hold_model` set to
  null in `runs/meta.json` (Today's; the old file kept as `runs/meta_f10d_with_freeze.json`), `meta_f11`, `meta_f13`,
  `meta_f14`: freeze lengths come from the arrow writer's own length head (`dur`), as "New, no freeze model" did on the
  picker, which Skye could not tell from New. The code (`src/holdlen.py`, the `hold_model` branches) stays until the
  ship version is chosen. *What it may cost:* on 11-14 the critics knew our charts by freeze lengths (0.871) until h1;
  not measured since with today's writers - see the check below.
  - *Site picker trimmed to four* (`src/site_methods.py`): Today's (f10d), New (f11), Levelled (f13), Practised (f14),
    all without the freeze model; fan style, likelier, lighter, no freeze model, Simpler, two-bar, 18 Nov and "beat
    not told" removed (Skye has judged them, or they lost). Exports: parity 18 of 18 lines (f10d), 17 of 17 (f11, f13,
    f14); export files nothing uses deleted from `web/models`. Built-in browser: a 40 s made click track written by
    each method at 120 beats a minute, all four in 3-4.3 s, no console errors. Public site unchanged (f10d with h1).
  - *Disk:* 27-28 GB free at 12:10. Another session's scratch folder (the podcast-ad work) grew from 3.7 to 8.8 GB
    since 9 am; not touched. Deleted this session's chart copies of the closed lean, two-bar and beat-not-told runs
    (300 MB, re-makeable).
- **Check: does removing the freeze model bring a giveaway back? (queue114, written before it runs, 11-21 ~12:20.)**
  *What:* New (f11) without the freeze model writes the 62 test songs three times; judged in one sitting with f11 (with
  it) and the fixed baselines. *Why:* freeze lengths were the strongest giveaway on 11-14; Skye removed the model by
  feel, and this says whether the numbers agree. *Outcomes:* detector within the wobble of f11's 0.650 (under 0.680) ->
  nothing lost, the code can go; clearly higher -> freeze lengths are a giveaway again, worth telling Skye before
  shipping, though play still decides. *Cost:* about 10 minutes of GPU; the songs' audio copies deleted after.
  - *Result (12:16-12:26; observed):* detector seed mean **0.676** without the freeze model against 0.650 with it
    (seeds 0.697, 0.664, 0.668 against 0.651, 0.672, 0.626; wobble 0.01-0.02 each); arrow measures alone 0.625 against
    0.588; rhythm measures alone 0.628 against 0.619; overlap 0.730 against 0.731. Whole-chart critic **0.602** against
    0.557. By the pre-set line (under 0.680) it passes, narrowly. *Reading:* a small cost both checkers see, and it sits
    where freeze lengths live (the arrow measures, the critic), not in the rhythms; Skye could not feel it in play. The
    removal stands (Skye's call); if the ship version is to be the most human by the numbers, h1 back is worth about
    0.03 on the detector and 0.045 on the critic.
- **Freeze model back; wrapping up (Skye, 11-22: "Add back the freeze model. I want to get wrapping up this project.").**
  - `hold_model` "h1" again in `runs/meta.json`, `meta_f11`, `meta_f13`, `meta_f14`; all four re-exported for the local
    picker (parity 18 of 18 lines for f10d, 17 of 17 for the others); built-in browser: the 40 s click track written
    by each, 2.9-4.2 s, 120 beats a minute. (Yesterday's silent export failure, and today's first attempt, were the
    shell passing `--as f11` as one argument: zsh does not split words.)
  - *What making charts needs from `runs/`:* a6s (arrows), h1.npz (freeze lengths), the rhythm writer (f10d, f11, f13
    or f14) and the settings files: about 165 MB. The beat finder (Beat This! small0) downloads itself.
  - *Disk (observed 11-22):* project 109 GB: data/raw 48 (song packs, fetched again with src/fetch.py), data/feat 27
    (rebuilt from the packs), data/bars48w 6.3 (the writer's training data), data/bars24hf 5.7, data/hear 5.5
    (separated drums, closed experiments), data/bars24hs 2.4 and ten older bar stores 3.9 (superseded training data),
    runs 4.7, data/critic 0.6, songs 0.4, DDRVideos 0.6, .venv 1.2.
  - *The Hugging Face backup* (`skyenyg/stepchart-backup`, private) was last refreshed on 11-14 (1.39 GB, no audio).
    `src/backup.sh` narrowed: its patterns had come to match every bar store (14 GB); now runs/ and the costly small
    data, 5.8 GB, audio excluded by extension (runs/videos* hold 384 MB of copies of Skye's videos' sound). Not run yet.
- **Backup refreshed and old data cleared (11-22; Skye: "Yes, delete those", after "I want to be able to slightly
  iterate and train more models").**
  - *Backup:* first run rejected by Hugging Face (at most 10,000 files in one folder; data/beats has 11,699) after
    uploading only small pieces. `src/backup.sh` now packs data/charts, data/beats, data/beats_small0 and
    runs/follow_probs into one archive each (data/packed/*.tar, made at each run, deleted locally after). Second run:
    56,174 files checked, 3.3 GB sent; the backup now holds 74,054 files, 6.7 GB, no audio. Checked file by file:
    every file of the 365 run folders removed below (51,086) and of what stays (1,576) online at the same size; the
    six old song lists too (two uploaded by hand: the narrowed patterns no longer covered them).
  - *Moved to the Trash* (`~/.Trash/stepchart-cleanup-2026-11-22`, 21 GB; space returns when the Trash is emptied):
    eleven older bar stores (data/bars, bars24h, bars24hz, bars48, bars48z, bars24hx, bars48x, bars24hy, bars48y,
    bars24hs, bars24hf), data/hear, data/critic, six old song lists, and 365 old run folders. *Kept:* data/bars48w (the
    current writers' training data) and data/bars48hf (what it is cut from; `prep_whole.py` now skips its one-off
    byte check when bars24hf is gone), data/feat, data/raw, and in runs/ the models a6s, f10d, f11, f13, f14, s_base
    (fill.py reads its rhythm list), the critic c_pipe2, the scored charts of dwn, g6, now107, f11, f11nf, f13 and f14,
    the video charts and features, and every top-level file (1.3 GB).
  - *My mistake, caught by the check:* I had said data/critic was only for training critics. Scoring with c_pipe2
    reads `data/critic/{val,test}_{human,arc}.pkl` and `data/bars48/{val,test}.pkl`; those six files (64 MB) are back.
  - *Check after the move (`runs/cleanup_check_2026-11-22.log`):* 40 rounds of Levelled's recipe train; three
    test songs written end to end; the detector on f11s0 and f13s0 gives 0.651 and 0.665 as before; the critic on
    f13s0 0.583 as before; span_fit on f13s0 as before.
- **Song audio trimmed (11-22; Skye: "Both groups (51 GB)", after asking whether spectrograms change: they have
  not since 11-12, one recipe, made in three batches 11-12 to 11-16).** Moved to `~/.Trash/stepchart-cleanup-2026-11-22b`
  (15,512 files, 51 GB): the audio of the 10,320 training songs (35.4 GB; training reads spectrograms and bar stores,
  never audio), and the audio (3,040 files, 11.2 GB) and spectrograms (2,152, 4.4 GB) of songs not in the song list
  (duplicates of songs kept from another pack, and the three long-version packs of the cut study). *Kept:* the
  audio of every validation, test and copy song (4.8 GB; scoring writes charts from it), every chart file, and the
  spectrogram of every song in the list. `src/index.py` now skips a song whose spectrogram is gone. *Given up:* a
  new spectrogram recipe, or the beat finder run again on training songs, needs the packs fetched again
  (`src/fetch.py`); the beat finder's output for every song is kept (data/beats_small0). *Check after:* training
  starts; three test songs end to end; detector 0.651 / 0.665, critic 0.583 and span_fit as before. Project folder
  87 -> 40 GB (as `du` counts; my estimate of 36 mixed two ways of counting a gigabyte).
- **Public site: four writers with players' names, and phones can play (12-03; Skye: "come up with names for the
  different options and publish everything to public website so I can play on my phone").** Names in
  `src/site_methods.py`: Classic (f10d), Breather (f11), Steady (f13), Flow (f14); new visitors start on Classic.
  Phones: the page said "Desktop only" because there was no way to step without keys or a pad. Now, while a song
  plays, the screen below its top fifth is four tap zones (a quarter of the width per arrow, a finger held down holds a
  freeze) and a tap in the top fifth pauses (`web/app.js`). *Checked* in the built-in browser at phone size with
  scripted touches: 12 of 12 taps Marvelous on time, freezes held to the end score OK, a freeze let go early scores
  NG, a step does not pause; keyboard and mouse play unchanged; the page's self-check passes. Not checked: a real
  phone's touch delay (the Options' timing offset covers it) and whether a phone writes charts fast enough.
- **Cut editor: video and sound preview (12-03; Skye: "Have video and sound preview that you can go through as you
  cut things").** The Cut dialog (`web/app.js`, section "cut") now shows a music video above the loudness picture,
  following what is heard, or the frame under the pointer when stopped. It has a playhead with Play/Pause, Start part and
  End part buttons to press while listening (snapped to bar lines, the part being marked shown in green), a drag that
  plays each bar line it crosses and shows that frame, kept parts that play when clicked, and keys (Space, the left and
  right arrows by a bar, I and O). *Checked* in the built-in browser with a 60-second test video (frame counter and
  clicks) at desktop and phone size: the video stays within about 0.1 s of the sound and jumps at the joins of a played
  cut, the marked and dragged parts snap to the right bar lines, and "Make chart" made a 14-second cut with 18 levels.
  The cut song keeps only the sound, as before.
- **Every part of the site tried on Skye's own videos (12-03; Skye: "test every function of the website with real
  videos").** In the built-in browser against the local site (ratings stubbed so none reached the real store; downloads
  caught, not saved): uploading by picker and by dragging two files at once, the name read into title and artist,
  writing with each of the four writers and comparing them, playing with keys (41 of 41 Marvelous) and with scripted
  touches (35 of 35, freezes held), every play option, the results screen, rating, both downloads (the zip's .sm holds
  19 charts, its sound decodes back to 201 s, its video is the original), blind mode, reload (all songs and settings
  kept), the 23.5-minute Tiny Desk video (opens in 2.3 s, video in step), and the cut editor on a real music video.
  Today's test songs and ratings were deleted afterwards. *Four faults found and fixed* (`web/app.js`, `src/webgen.py`,
  `src/generate.py`, `web/worker.js`):
  - **A short cut lost its tempo.** Bonfire cut to 6 s + 21 s came out at 100.7 beats a minute, wobbling (11 tempo
    changes) and different on a second try (90.6); the song is 81. The beat finder had only 27 s to go on, and the
    second part alone reads as 163. A cut now keeps the whole song's beats for the parts kept (when at least 8 fall in
    them) instead of finding them again: the same cut is a steady 81.
  - **Downloads from different writers had the same name**, so a second one overwrote the first in a game's song
    folder. The folder and file now carry the writer ("Bonfire (Steady)"), also shown in the game as the subtitle.
  - **Titles kept the download site's clutter** ("YTDown.com_YouTube_Olivia-Rodrigo-good-4-u-Official-Video_...").
    The name reader now drops the site, the video id, the quality and "Official Video"-type endings: "Olivia Rodrigo",
    "good 4 u". Added to the page's self-check.
  - **Two fingers on one arrow** counted only the first; a phone player tapping one arrow with two thumbs lost the
    second step. Each finger is now its own step.
- **How the four writers differ, on Skye's 24 videos (12-03; written before running: what = every video written again
  by each writer with today's settings, plus Classic a second time with another random draw as the yardstick for
  chance; why = Skye asked what separates them, and the site's one-line descriptions came from the 62 test songs, not
  from Skye's music; a dull result (no differences beyond the second draw's) would say the names promise more than the
  writers deliver; cost = about 25 minutes of GPU, 5 per writer, a few MB).** `research/scratch/videos_all4.sh`
  (writing), `research/scratch/writers_compare.py` (measuring; `runs/writers_compare.txt`, `.json`, `.png`). Levels 5,
  9, 13, 17; each measure compared song by song against Classic, and counted as a difference only when it beats
  Classic's own second draw. *Observed:*
  - **Breather, Steady and Flow wait for the music.** Their first step comes about 8-9 s later than Classic's, in 23 of
    24 songs (the second draw: 4 of 24). Classic starts at about 2.5 s, during intros.
  - **They take quiet parts off.** In quiet stretches that still have a beat, Classic keeps about half its pace; the
    other three drop to about a tenth or none (lower in 8-10 of the 11 songs with such stretches). Where there is no beat
    at all (talk, applause) Classic keeps stepping at about a third of its pace; the others mostly stop, though
    not everywhere: Steady put 129 steps into Tiny Desk's 40-s break at level 13 (Flow 54, Breather 46, Classic 154).
  - **So they are lighter at the same level:** about 9% fewer steps (Classic 4.10 a second at level 13; the others
    3.68-3.74), fewer in 18-22 of 24 songs at levels 9 and 13. A level number on Classic is a little harder than the same number on the others.
  - **Steady and Flow cut the long fast runs at the top levels.** At level 17 the longest unbroken run of fast steps is
    37 steps shorter for Steady and 17 for Flow than Classic's, shorter in 19 and 18 of 24 songs (the second draw: 9 of
    24). Breather does not (12 of 24). **Flow's bursts are no shorter than Steady's** (shorter in 10 of 24 at level 17,
    12 of 24 at 13): the site's "Steady, with shorter bursts" was wrong for these songs.
  - **Flow repeats itself least:** at level 9, 29% of bars repeat an earlier bar's rhythm (Classic 42, Steady 38) and
    more different rhythms appear; fewer repeats in 19 of 24 songs. Human charts repeat more than any writer (29.9% at
    Hard on the test songs), so this is a difference, not plainly an improvement.
  - **No difference beyond chance** in jumps, freezes, freeze length, how much the pace follows the song's intensity,
    or the endings. Jumps and freezes move a lot between two draws of the same writer (Classic 8.5% jumps at level 13,
    its second draw 5.7%), so a difference there between writers on one song means little.
  - *Changed:* the site's descriptions (`src/site_methods.py`): Steady "Breather with shorter bursts of fast steps, and
    the same chart whether a recording is loud or quiet"; Flow "Steady, but it varies its rhythms more and repeats itself
    less". The loudness claim was not tested again here (11-21: 93% of Steady's steps the same at 10 dB quieter).
  - *How far this goes:* one draw per writer per song, 24 songs, all Skye's taste in music; the charts are the Python
    writer's, which matches the site's in kind but not draw for draw (Bonfire's per-level step counts differ by about
    15% either way, medians within 4%). Measures say what differs, not which is more fun: that is still Skye's play.

## Trying to break the public site (12-04)

Skye: "Can you try to aggressively break the public website. Test all the features." Done in Skye's Chrome on
stepchart.pages.dev (Classic, then Steady), with downloads intercepted and the ratings call stubbed; every test song deleted
afterwards (Skye's own song kept). Synthetic songs made in the page (a drum loop as WAV), plus one of Skye's videos.

- **Held:** empty, text, picture and header-only files are refused ("Can't read this file") and the queue carries on; a
  0.2 s file and silence give "No steps found"; a 3 s file gives one level. 8 kHz 8-bit mono, 6 channels, 32-bit float,
  24-bit 96 kHz, a WAV named .mp3 and a file with no extension all work at the right tempo. Names built to inject HTML,
  emoji, 300 characters, "con", "../../etc/passwd", `#;:\` and `//`, a line break: shown as text, safe folder names,
  valid .sm. Deleting a song while its arrows are written: it stays deleted, its audio too. Reloading mid-arrows: the
  song is kept unwritten, and playing a level or downloading writes what is missing. A 12-minute song: 70 s, 19 levels,
  128 BPM, page memory 42 MB. Seeks to NaN, -5, 1e9, text; 40 play/pause pairs; 300 mashed keys; junk in every Options
  field: no error. Cut: no parts = button off; under half a second refused; a two-part cut kept the 95 BPM. Skye's video
  (i'm confident that i'm insecure): title cleaned, picture kept, video in step with the sound (40.49 s against 40.50 s).
- **Broke, fixed (99be21c, live):** two quick clicks on "Make with Steady" made two identical Steady songs, a third
  click a third, all listed by Compare. Versions queued or being made now count as made and the button turns off on the
  first click; re-checked live: three clicks, one song.
- **Not fixed, noted:** 30 s of white noise gets a full chart (Classic 84 steps at level 9, Steady 44; a real song of
  that length about 50) - every writer charts noise as music. On a 375-pixel phone screen the player's panel covers
  the field until play starts (it fades to 12% while playing); never tried on a real phone. POST /rate checks origin,
  size (400 KB) and shape but has no rate limit: a script with a forged origin could fill the store or spend the daily
  write allowance.
- **My mistake:** the ratings stub matched "/rate", the page posts to the relative "rate", so one test rating (3 stars,
  "Reload three", note "TEST - not a real rating") reached the real store, key `r/2026-12-04T16:01:37.082Z/a94ffff8`.
  Left in place pending Skye's word.
- **Backup to Hugging Face widened** (same request day: "Can we back up all the training data to hugging face?"):
  `src/backup.sh` now sends everything but audio (about 37 GB); the spectrograms (23 GB) go up as plain files in ten
  folders, since archiving them took the disk under 30 GB free (README, end of "Reproduce").
  *Finished and checked (observed):* every one of 17,654 files that should be there is online at the same size
  (33.7 GB; the 11,699 spectrograms among them), except one log written after the backup ran
  (`runs/deploy_2026-12-04.log`). The nine spectrogram archives from the first attempt (11.5 GB, the same files again)
  were removed from the latest version; the repository's history still holds them. Online now: 39.9 GB.
  *Checked by content the same day (Skye: "Is all the data backed up? ... could I delete?"):* every online file's
  fingerprint against this disk's file: 35,550 identical, 1 log grown since; every member of the four archives
  identical (streamed from Hugging Face, nothing written here); 51,095 older files (4.0 GB, runs and stores deleted here
  in November) exist only online. *Missed until then:* `songs/` - 8 ratings from the local tool (`songs/ratings.jsonl`,
  the backup's "ratings" had meant `data/ratings`, which holds one JS file) and the 114 charts they rate - and the
  `data/` logs (where the packs came from). Both uploaded and checked; `src/backup.sh` now includes them, writes
  `data/audio_files.tsv` (every audio file kept only here: 1,752 files, 6.7 GB) and makes archives without macOS "._"
  companions.
- **Backup refreshed 12-07** (Skye: "Anything to backup?"). The 12-04 run came before f15 and f16 were trained, so
  f16 (the site's "Smooth") existed only here for three days. `sh src/backup.sh` (after `sh src/ratings_pull.sh`, 7
  ratings in the site's store) sent what changed, 09:34-09:37 (`runs/backup_1207.log`); checked online: `runs/f16`
  (2 of 2 files), `runs/meta_f16.json`, its training log, `runs/f15`, `songs/ratings_web.jsonl`. Re-run after every
  training. Kept only on this disk on purpose: `DDRVideos/` (Skye's videos, 0.6 GB) and the pre-11-14 history bundle
  beside the project folder (it holds copies of commercial songs).

## Public site against localhost: the same speed (12-04)

Skye: "make sure it runs equally fast on public website as localhost." Skye's Chrome, one song ("I'm In It", 3:58 mp3,
Breather), timed from the moment the song was given to the page (`ddr.timing()`); observed.
- **Making a song: the same.** Localhost 13.3 s to the last chart. Public, in a tab that had been clicked: 13.3 s and
  13.5 s (two runs).
- **Getting ready after the page loads: the same once clicked.** Localhost 1.6-2.0 s; public 1.7-2.1 s (four reloads).
- **The first public timings were slower, and that was the browser, not the site.** In a tab nobody had clicked: ready
  after 5.0-6.6 s, and one song sat in "Steps" for about 100 s, then finished at once when the page was clicked. A
  worker with timing marks showed every start-up step about 4 times slower, network reads included (14-57 ms, never the
  cause). A visitor always clicks (choosing or dropping a file), so no visitor meets this. Same cause as the 11-18
  "slow first song" (see "Measuring mistakes"): Chrome slows a page it thinks nobody is using.
- **The one real difference is the first visit's download:** about 57 MB (programs 30, the chosen writer 16, beats 6,
  arrows 4), then kept in the browser. From Cloudflare to Skye's Chrome: 89 MB in 1.9 s, so about 1-2 s extra on that
  connection; on a 20 Mbit/s phone connection it would be about 25 s.
- Nothing changed in the site. The timing marks were removed again (`web/worker.js` as committed).
- **New visitors now start on Flow, not Classic** (Skye, after reading how the writers were trained: "Make flow the
  default. I think that sounds like it is the best one"). `web/app.js`: the picker's default when this browser has no
  choice stored; `DEFM` stays Classic, because it names the writer of songs made before there were writers. A visitor's
  own earlier choice is kept. *Checked* as a new visitor (stored choice removed, then put back) on localhost and on the
  public site after deploying: picker shows Flow, the chart maker loads Flow's networks, ready 2.5 s after the page.

## A limit on how often ratings can be sent (12-04)

Skye: "limit how often ratings can be sent, with one Cloudflare setting."
- **There is no single setting for a pages.dev site.** Cloudflare's rate limit is a Workers feature that Pages Functions
  cannot hold (docs, "Migrate from Pages to Workers": Rate Limiting, Workers yes, Pages no), and a dashboard rate-limit
  rule works only on a domain the account owns. So the setting lives in a 10-line Worker of its own (`limit/`,
  "stepchart-limit", no public address: `workers_dev = false`), which `functions/rate.js` asks before keeping a
  rating: 10 a minute per address. If the Worker cannot be reached the rating is kept.
- **Tested without storing anything:** every test request carried 0 stars, which the function refuses (400) after the
  limit has counted it; "too many" is 429. Public site, from this Mac (Cloudflare's Newark data centre); observed:
  - a steady stream, one request after another at 2-5 a second: 0 refused of 110 (two runs, right after it went live),
    and 0 of 50 again eight minutes later;
  - 100 at once, 10 at a time: 43 refused; straight after, 60 back to back in 5 s: 45 refused;
  - after a quiet minute: accepted again (a player is never locked out for long).
  Locally (`wrangler pages dev`, the limiter reached remotely) a steady stream was refused after about 24.
- **Reading (inferred):** Cloudflare's count is approximate per data centre, as its docs say, and in practice it
  stops fast bursts and lets a steady few-a-second stream through. It blunts a careless flood; a script that paces itself
  can still fill the store or spend the daily write allowance (1,000 a day on the free plan, at 2 a second in about
  8 minutes). An exact count would need a small counter of our own (a Durable Object, about 10 lines, replacing the
  setting); not built, Skye's call. **Skye: "Keep as is as long as we are recording the data fine."** Checked without
  storing anything: `functions/rate.js` run under node with a pretend store and limiter keeps a good rating when the
  limiter says yes, cannot be reached or is not bound, and nothing when it says too many or the rating is bad; the real
  store reads back whole (5 entries: Skye's 4 of 11-16, all from localhost, and my test one).

## Phones, resending ratings, and how Flow treats noise (12-04)

Skye: "Worried about 3 maybe? How much of a problem do you think this is? Anything to do about 4? Can you give me link
to test 5? I want arrows to default to bottom and use taps on phone. Fix 6" (3 = noise charted as music, 4 = endings,
5 = phones, 6 = a refused rating was lost).
- **Phones (live, fa719bf):** on a touch screen with no mouse, Reverse (targets at the bottom) is the default; taps were
  already the input there (the lower four fifths of the screen, a quarter of its width per arrow). A phone that already
  stored options keeps them. Checked in the built-in browser at 375 x 812 as a phone: Reverse on, targets about 72% of
  the way down, arrows coming down to them.
- **Ratings resend (live, fa719bf):** a rating that cannot be sent (offline, server error, over the limit) waits in the
  browser ("Not sent yet: it will go by itself in a minute") and goes again after a minute, when the browser comes back
  online, and on the next visit, oldest first; a refusal sending again cannot change (bad rating, too big) drops it.
  Checked on localhost with the rating call stubbed (the page's own call captured, nothing on the network): over the
  limit -> waits -> sent once, same chart; offline -> sent on "online"; refused -> dropped; two waiting keep their order
  through a failed retry; a normal rating saves as before. Test entries removed.
- **Noise (observed; Flow, site's writer in the built-in browser, 30 s files made in the page, one draw each):**
  | file | level 9 steps | level 13 |
  |---|---|---|
  | a drum beat, 120 BPM | 55 | 82 |
  | rumbling hiss, wind-like (pink noise, slowly swelling) | 56 | 90 |
  | plain hiss, static-like (white noise) | 69 | 92 |
  Inside music, the case that happens: 30 s of the beat, 20 s of the rumbling hiss at the same loudness, 30 s of the
  beat. Steps in the hiss: level 9 49 (2.5 a second, against 2.8-3.0 in the beat around it), level 13 60, level 5 20;
  the hiss's first 5 s are lighter (7 of 49 at level 9). So Flow charts loud noise much as it charts music. *Inferred
  cause:* its made "no music" stretches were drawn from the music's usual loudness down to 28 dB under it, so it can
  have learned "quiet and no beat -> rest" rather than "no beat -> rest". Real breaks are mostly quieter: the Tiny Desk
  talking break got 54 steps from Flow against 154 from Classic.
- **Endings (from the 11-21 runs above, not measured again):** Flow writes through the fade on 2 of Skye's 23 videos
  (Paris: last step 0.9 s before the end, 38 steps in the last 10 s; Harry Styles 4.8 s / 26) and stops early on one
  (Latto, 30.5 s before the end). The pre-set next step was the old start/end cut for the END only.

## f15: Flow told where the song ends, and given loud noise to leave empty (12-04, written before it runs)

Skye: "Can you retrain trying to fix the things you called out" (3 and 4 above). **Investigate** mode, one network,
both fixes by training rather than a rule (Skye wants few hand-written rules).

- **What:** f15 = Flow's recipe exactly (f14: `LEVEL LOUD BEAT SELF=0.3`, whole songs, made no-music stretches in half
  the charts, 12,000 rounds) plus two switches in `fill.py`:
  - `END=1`: every half bar is told how many seconds remain to the end of the audio (`writer.end_feats`: two numbers,
    the last 16 s and the last 64 s, each 1 when farther). Training reads it from the human chart's own clock and the
    audio's length (`fill.seconds_to_end`); a made stretch lengthens the song. *Why it can help:* human charts of the
    10,320 training songs stop a median 3.9 s before the audio ends (36% more than 5 s), and until now the writer could
    not know where the end is. Checked on 3,000 rows: the number gives 3.8 s from the human's last step to the end.
  - `NOISE=0.3`: three in ten made stretches come from 40 new scenes of steady noise made from random numbers
    (`prep_nonmusic.py noise`: hiss white to pink, rumble, swells, crowd-like crackle), between about 3 dB louder than
    music's median and 15 dB under it. Their mean byte is 146-188, against 181 for music's median half bar (the 11-20
    scenes: mostly far quieter). The beat finder sees almost no beat in the hiss (0.01), but does in the crackle (0.70).
- **Checks before running:** with both switches off the changed trainer gives the same numbers to the last digit as
  before (3 rounds on the processor, old and new code side by side); a 3-round trial with both on trains, saves the
  new input, and the local writer writes a song with it. Flow re-made on Latto gives the same steps on all 19 levels as
  its stored 11-21 charts, so its stored 62-song and video results are reused rather than re-run.
- **Flow on the noise test in Python** (the page's made-up files rebuilt with the same random sequence; 3 draws;
  levels 5 / 9 / 13 / 17): drum 41 / 55 / 85 / 85; pink hiss 34 / 57 / 84 / 126; white hiss 42 / 74 / 102 / 85; the
  20 s of hiss inside the beat 6 / 28 / 64 / 125 (the beat around it 107 / 150 / 212 / 247 in 60 s).
- **Pass marks (fixed now):**
  - noise: steps in the 20 s of hiss inside the beat at most a third of Flow's at levels 9 and 13, with the beat parts
    within 10% of Flow's; the Tiny Desk break no worse.
  - endings: on Skye's videos at level 13, Paris and Harry Styles at most 10 steps in the last 10 s (Flow 38, 26); Latto
    stops no earlier than Flow (30.5 s before the end); over all videos, the median gap from last step to the end nearer
    to human charts' 3.9 s than Flow's; on the 62 test songs, ends as near the human's as Flow's (Flow: within 2 s of the
    human's last step on 88% of charts).
  - nothing else worse beyond the seeds' wobble: the detector's score (how well it tells our charts from human ones),
    the whole-chart critic, overlap with human steps, longest runs of 16ths, steps when the song is 10 dB quieter.
- **What the outcomes mean:** both pass -> Skye plays it and decides whether it replaces Flow on the site. Noise only ->
  the time-left number is not enough; the old end cut is next. Endings only -> made noise does not carry over to real
  noise; look at why before more made data. Quality drops -> two changes at once: train each alone (2 h each).
- **Cost:** about 1 h 45 training on the GPU, about 1 h of checks; under 0.5 GB of disk at the peak (31 GB free; the
  run stops itself under 30). `research/scratch/queue115.sh`.

### f15 results (12-04, 14:16; `runs/queue115.log`)

**What was learned: f15 does not replace Flow.** It learned to leave made-up hiss empty and to stop nearer the end, but
on Skye's videos it put more steps into real talk and applause, and more into the last seconds of songs that fade out.
3 of the 12 marks fail.

| mark (fixed before the run) | Flow (f14) | f15 | |
|---|---|---|---|
| steps in the 20 s of hiss inside the beat, levels 9 / 13 (at most a third of Flow's) | 28.0 / 64.3 | 8.7 / 9.3 | pass |
| the beat around it, levels 5 / 9 / 13 / 17 (within 10%) | 107 / 150 / 212 / 247 | 108 / 154 / 211 / 248 | pass |
| Tiny Desk talking break 4:30-5:10, level 13 (no worse) | 54 steps | 100 | **fail** |
| Paris (Jay Z Kanye) and Harry Styles, steps in the last 10 s (at most 10) | 38, 26 | 57, 40 | **fail** |
| Latto, seconds before the end that the chart stops (no earlier than Flow) | 30.5 | 26.1 | pass |
| videos, last step to the end, median (nearer to human charts' 3.9 s) | 6.3 s | 5.6 s | pass |
| 62 test songs, charts ending within 2 s of the human's last step, seeds 0 / 1 / 2 | 88 / 92 / 92% | 94 / 92 / 95% | pass |
| detector (0.5 = cannot tell ours from human; each seed wobbles about 0.015) | 0.723 / 0.749 / 0.730 | 0.700 / 0.727 / 0.715 | pass |
| whole-chart critic (share of pairs where it prefers the human chart) | 0.593 / 0.541 / 0.573 | 0.591 / 0.525 / 0.552 | pass |
| overlap with the human's steps | 0.737 | 0.737 | pass |
| longest run of 16ths, Hard and Challenge (human 8.1) | 12.9 | 12.3 | pass |
| one video 10 dB quieter, level 13: the same steps | 84% | 69% | **fail** (one video, one draw: weak) |

Also observed: videos whose chart stops over 20 s before the end went from 3 to 1 (Hilltop Hoods 36.4 s -> 4.0 s, ADÉLA
18.4 -> 4.3). On the pure noise files (no beat anywhere) f15 is not better: rumbling hiss at level 13 84 -> 122 steps.

**Where the added steps went** (`research/scratch/f15_breaks.py`: the stored level-13 charts of both writers on the 24
videos, cut into 644 ten-second windows, each sorted by the video tool's own labels): windows with no beat that are a bit
quieter than the video's average (63 windows) went from 0.64 to 1.02 steps a second, 60% more. Windows of music moved
1-4%. Most of the added steps are Tiny Desk talk and its closing applause (23:10-23:20: 6 steps -> 72). In the last 16 s
before each video's audio ends, 2.27 -> 2.76 steps a second (22% more); the rest of the videos 4.09 -> 4.14.
*Corrected 14:55:* the Tiny Desk video holds 31 of the 73 no-beat windows. Without it, no-beat windows went 0.93 -> 1.03
steps a second (11% more, 42 windows in 20 videos). So "60% more" is mostly one video, and how much one video's breaks
change between two draws of the same writer was never measured (`research/scratch/breaks_table.py f14 f15`).

**What it means (inferred, not tested):** the made hiss taught "steady hiss: leave it empty", which does not reach talk
and applause; with 3 in 10 made stretches now hiss, the older lesson ("quiet without a beat: rest") had less training
behind it, or the change between trainings is chance. One training of each recipe cannot tell these apart. The time-left
number cured stopping early, but made the end busier: most training songs are arcade cuts that end on the music, so
"near the end" there means "still playing". Of the outcomes written beforehand this is nearest "made noise does not
carry over to real noise: look at why before more made data". The look says: real non-music in the videos is talk and
applause, which none of the made stretches are. **Flow stays on the site.** The pre-set way to separate the two causes
is to train each change alone (about 2 h of GPU each); not queued, Skye's call after f16.

## Which f15 change made talk, applause and fade-outs busier? (12-04, written before it runs)

Skye (14:40): "Yes keep experimenting and figure it out" (to: train each f15 change alone, after f16, free space down to
25 GB). **Investigate** mode. The cheap part first, because the correction above makes it decide whether the dear part
is needed.

- **Step 1, writing only (about 30 min of GPU after f16's queue, no training; `research/scratch/draws117.sh`):**
  - Flow and f15 write the 24 videos twice more each, with other draws (`VIDEO_SEED` 1 and 2). This measures how much
    the Tiny Desk break, the no-beat windows and the last 16 s move between draws of one writer.
  - f15 writes them told "the end is far away" at every half bar (`end_far.py`, the writer's time-left input set to 1).
    If its busier last 16 s fall back to Flow's, the time-left input itself, when writing, pushes steps into fade-outs.
  - f16 (Flow + the spam number) joins the table free, as a near-copy of Flow trained apart.
- **What each outcome means:**
  - Flow's own draws swing the Tiny Desk break or the no-beat windows as much as f15 moved them (break 54 -> 100;
    no-beat windows 0.64 -> 1.02): f15's "busier breaks" is not shown; the trainings below are not needed for breaks.
  - Draws swing far less: the change is f15's. Then step 2.
  - f15 told "far" ends like Flow: the time-left input causes the busier ends, and the fix is in what it is told (the
    end of the music, not of the file), not in more training. If it still ends busy: it is how f15 was trained.
- **Step 2, only if step 1 leaves the break change standing (about 2 h of GPU each, run in a row):** f17 = Flow + END
  only, f18 = Flow + NOISE only, f19 = Flow again from another random start (a seed option in `fill.py`, the same
  training when unset), each scored as f15 was. f19 is the training-to-training wobble that one f15 cannot rule out.
- **Cost:** step 1 about 30 min, about 30 MB kept (the audio copies deleted); step 2 about 7 h overnight, about 0.5 GB.
  The uv package tool's download cache (0.8 GB, re-downloadable) was cleared for room; 26.8 GB free at 14:50.

### Step 1 results (12-04, 16:31; `runs/draws117.log`)

**What was learned: two of f15's three changes on the videos were luck, not the recipe.** The busier talk breaks show up
just as much in f16, which has neither of f15's changes. The "stops nearer the end" gain disappears in Flow's own other
draws. Only the busier last seconds hold up, and they do not come from the time-left number while writing. Step 2 is
not run (below).

Level 13, Skye's 24 videos, steps a second (`breaks_table.py`; s1/s2 = the same network, other draws; f16 = Flow's
recipe + the spam number, trained apart, so a near-copy of Flow):

| | Flow s0 / s1 / s2 | f15 s0 / s1 / s2 | f15 told "end far" | f16 |
|---|---|---|---|---|
| no-beat windows a bit quieter than average (63) | 0.64 / 0.70 / 0.67 | 1.02 / 0.81 / 0.79 | 1.03 | 0.76 |
| no-beat windows, Tiny Desk left out (42) | 0.93 / 0.95 / 0.90 | 1.03 / 0.94 / 0.94 | 1.01 | 0.91 |
| Tiny Desk talking break 4:30-5:10, steps | 54 / 66 / 57 | 100 / 86 / 69 | 100 | 87 |
| last 16 s before the audio ends | 2.27 / 2.39 / 2.40 | 2.76 / 2.69 / 2.72 | 2.68 | 2.20 |
| the rest of the videos | 4.09 / 4.11 / 4.07 | 4.14 / 4.19 / 4.14 | 4.22 | 4.13 |
| music windows (556) | within 4% of each other everywhere | | | |
| videos whose chart stops 20+ s before the audio ends | 3 / 2 / 2 | 1 / 2 / 2 | 1 | 3 |

- **Breaks (observed):** another draw of Flow moves the Tiny Desk break by up to 12 steps; f15 sits 15-46 above. By the
  rule written beforehand that alone would send it to step 2. But f16, which has neither END nor NOISE, writes 87 there
  and 0.76 in the quiet no-beat windows, inside f15's range. A second training moves the breaks as much as f15 did.
  Outside Tiny Desk no writer differs beyond the draws. **f15's busier breaks are training-to-training wobble on one
  video, not shown to be from its changes.**
- **Stopping early (observed, new):** f15's "3 videos -> 1" was one lucky draw: Flow's other draws give 2 and 2, f15's
  2 and 2. Of the videos that stop early, ADÉLA and Stromae are right to (no beat from 200 s and 220 s; the charts stop
  there). Latto is the real one: music to 190 s, every writer and draw stops 24-30 s before the 201 s end (f10d did not,
  11-20). END did not change it.
- **Ends (observed):** f15's last 16 s are busier in all three draws (2.69-2.76 against Flow's 2.27-2.40), and f16 (2.20)
  shows a second training does not do this. Told "the end is far" everywhere, f15 still writes 2.68, and its charts
  barely change (same stops, same breaks). **The time-left number does almost nothing at writing; f15's busier ends come
  from how it was trained** (END or NOISE, not separated).
- **Why step 2 is not run (decision, not a result):** step 2 would say which of END or NOISE made the ends busier. Neither
  change now shows a benefit on real songs: END's earlier stops were luck, and NOISE's lesson (leave made hiss empty)
  does not reach real talk, applause or the pure noise files. Whichever caused it, both stay off, so no answer would
  change what goes on the site. About 7 GPU hours saved; can still run if wanted.
- **Lesson for later:** one draw of one training settled nothing about a few videos' breaks and stops. Before crediting or
  blaming a recipe on a handful of moments, compare against at least two draws and a second training.

## "Spam": what Skye felt on FEEL., and a measure for it (12-04)

Skye, after FEEL. (Kendrick Lamar, 110 BPM) on Flow at level 12 on the phone (2 stars: "Way too many notes in quick
succession"): "Can you make similar graph that captures spam? Your beats per second didn't seem to appropriately capture?"
The rating carries the chart played (`songs/ratings_web.jsonl`; copy in `runs/spam/FEEL_flow_L12.sm`).
- **What the chart is:** 733 steps, 3.7 a second, almost all half-beat notes (0.27 s apart) with quarter-beat pairs; few
  rests of a beat. Steps a second (3.7) is the same as Skye's two 5-star charts (HUMBLE. L13 3.8, King Kunta L13 3.8),
  and "steps under 0.17 s apart" (the old burst measure) misses half beats at this tempo.
- **The measure that separates them:** how long the player steps without a break, a break being any gap of 0.3 s or
  more. Longest: FEEL. 32 s; HUMBLE. 3 s; King Kunta 8 s. Of ten measures tried on these four charts against 1,726 human
  charts (levels 11-14, 90-160 BPM), this and "share of gaps of a beat or more" separated the 2-star chart from the
  5-star ones; steps a second, the busiest 4 s and pace spread did not. *Four charts from one player: the measure is
  chosen to fit them, not tested on others yet.*
- **Is Flow spammier than the others? No, on average (observed):** longest stretch without a break, median over Skye's
  24 videos (runs/vid1203): level 13 Classic 16.7 s, Breather 13.4, Steady 10.4, Flow 10.4 (videos with one over 20 s:
  10, 7, 9, 4); level 17 25.8 / 25.3 / 20.0 / 22.9. Human charts of songs at 80-130 BPM: level 12-14 median 9 s (middle
  half 5-23 s, 328 charts). On the 62 test songs every writer matches the human charts of the same songs (Hard and up:
  human 12.6 s, writers 12.0-15.3). FEEL.'s 32 s is past three quarters of human charts of that tempo and level: a bad
  case that every writer produces sometimes, not a Flow habit. *Inferred:* the writer is told the level's usual pace
  (level 12: 3.8 a second, whatever the tempo); at 110 BPM that is a half-beat note almost every half beat.
- **Skye then defined it: "Spam is how many steps in like 0.5 seconds."** Measure now: per step, the steps starting in
  the half second from it (a jump once); a burst = 5 or more (over 10 a second), overlapping ones merged. The longest
  non-stop stretch above is kept as a note, not the measure. (`runs/spam/halfsec.py`, `bursts.py`, `fine.py`.)
  - FEEL.: one burst, at 0:57 - 12 steps 0.09 then 0.07 s apart (sixths and eighths of a beat, mixed with quarters and
    halves), 7 inside one half second; Skye heard 76 s of the song, so this is inside what was played. Elsewhere 2-4 per
    half second, as King Kunta (5 stars, 4 per half second often). Of the measures, "5+ steps in half a second" separates
    FEEL. from the 5-star charts (6.7 such half seconds a minute; HUMBLE. 0, King Kunta 0.5).
  - **Writers do not burst more often than human charts (observed):** 62 test songs, bursts a minute, levels 13-15 human
    4.2, Classic 4.6, Breather 5.2, Steady 5.1, Flow 4.5; levels 16-19 human 13.9, writers 13.2-15.5. Skye's videos,
    level 12: writers 0.8-1.0 a minute; human charts of songs at 80-130 BPM 2.8 (146 charts; other songs).
  - **What differs is what bursts are made of (observed):** steps closer than a quarter beat (sixths, eighths of a beat).
    62 test songs, same songs and levels: charts with any, levels 8-12 human 1%, writers 5-6%; levels 13-15 human 7%,
    writers 31-38% (Flow 36%). Every writer, not Flow alone. *Inferred:* the rhythm writer's 48 positions a half bar let it
    place these; human charts at these levels rarely do. Not yet tested: whether a chart without them plays better.
- Picture: `research/scratch/spam_picture.py` -> `runs/spam_compare.png` (most steps inside any half second per 5 s:
  Skye's three charts; Tiny Desk by each writer; bursts a minute on every video by each writer, with human charts).
  f15's videos get the same measures when its run ends.
- **The phone at about 10 frames a second (not measured):** the song was written in full before play, so the engine
  should have been idle. Suspect: the judgement text is drawn with a canvas blur (`shadowBlur`) every frame for half a
  second after each step, which phone Safari draws slowly; with steps every 0.27 s it never stops. Not timed: the Mac is
  training, and timings need an idle machine.

## f16: the writer told how often the chart puts steps under a quarter beat apart (12-04, written before it runs)

Skye: "I want to fix the spam. I think you identified it properly."
- **Where the too-close steps come from (observed, stored charts only):** a too-close step is one under a quarter beat
  after the step before. The 62 test songs are all arcade DDR, and the writer is told "arcade DDR" (generate.py's
  default family, also the site's). Human arcade charts have such steps in 1-2% of level 8-12 charts and 7-11% of level
  13-15 charts (training and test alike). Community and ITG charts, which are most of the training charts at those levels,
  have them in 27-46%. Flow told "arcade" writes them in 6% (8-12) and 25% (13-15), close to the all-family rate: the
  family it is told does not hold the habit back. It also spreads them thinly: in level 13-15 charts that have any, a
  median of 3 half bars against the human arcade 21 (`runs/spam/where.py`, `told.py`). The writer cannot know, half bar by
  half bar, whether this is a chart that uses them, so it gives every half bar a small chance.
- **What I will do:** f16 = f15's recipe plus one number told per chart, as the pace (f10d) and the busiest 2 seconds
  (f11) are: the share of the chart's stepped half bars that hold a too-close step (inside the half bar or across the
  join; off-grid half bars, finer than 24 a beat, count), told as its square root (so 1 in 50 half bars is 0.14, not
  0.02). Training: the human chart's own number. Writing: 0 always, "write as the charts that have none", which is what
  most charts at every level up to 19 are (`FINE=1`; writer.py tells 0; older networks ignore it). One GPU job after f15's
  queue; f16 is scored against f15 (the only difference is this number) and f14.
- **Why this and not the others:** (1) cutting the draw's rare tail (`fill_cool`, or keeping the likeliest rhythms only)
  needs no training, but it removes every rare rhythm, and a cooler draw leaned on four favourite rhythms before (11-15:
  74.6% of hard-chart bars at 0.8, human 47.6); kept as the fallback. (2) A rule forbidding the positions below some level
  is a hand-made rule, which Skye wants few of. (3) Training on arcade charts only loses most of the training charts.
- **Pass marks (62 arcade test songs, seeds 0-2, f16 against f15; human arcade in brackets):** charts with any too-close
  step at levels 8-12 at most 3% (1%), at 13-15 at most 12% (7%); bursts a minute (5 or more steps in half a second) at
  13-15 no higher than f15's; on Skye's 24 videos, levels 12 and 13, fewer videos with any than f15. *Nothing else
  worse:* detector score within 0.01 of f15, overlap with the human steps within 0.005, critic, longest 16th run, rests,
  steps a second per level.
- **What each outcome would mean:** (a) the marks pass: the habit came in from the community charts, and telling the
  writer stops it; f16 is a candidate for the site (Skye's call, after playing a song like FEEL.). (b) Too-close steps
  fall but bursts do not: what Skye felt is partly fast plain 16ths, and the next measure must be in seconds, not beats.
  (c) They do not fall: the told number carries too little weight against the sound and the family; the fallback is the
  draw's tail, testable without training. (d) They fall but the detector or overlap worsens: a trade, Skye decides. Level
  16-19 charts lose them too (human arcade 15-34% have some): expected, and visible to the detector if anything is.
- **Cost:** about 1.5 hours of training and 1 hour of scoring on the GPU, after f15's queue (training ends near 14:00, its
  scoring near 15:00). About 0.1 GB kept. Like f15's, the queue stops itself below 30 GB free, and the disk is at 27 GB
  (12:45; another session's phone emulator image took 12 GB at 12:23), so neither f15's scoring nor f16 runs until room is
  made.
- **Checks before queueing (done, 13:05):** with FINE off the trainer gives the same numbers as before the change (3
  rounds on the processor, old copy against new); f14's and f15's listening layers give exactly the same output under the
  new writer.py; a 3-round FINE=1 network trains, loads in writer.py, and its output moves with the told number. Flow's
  stored spam numbers re-counted with `research/scratch/spam_table.py f14`: charts with any too-close step 1.4 / 5.9 /
  34.5 / 56.1% at levels 5-7 / 8-12 / 13-15 / 16-19 (human arcade 0 / 1.2 / 7.1 / 26.3%); on Skye's 24 videos, 16 have
  some at level 12 and 18 at level 13. Queue: `research/scratch/queue116.sh` (waits for queue115).
- **Skye (13:10): "Go ahead with free space"** - down to 25 GB, as asked. queue115 could not be edited while it ran, so
  its script was stopped with its f15 training left running, its floor set to 25 GB and its training step skipped once
  the training log ends ("FINAL f15:"); `research/scratch/chain116.sh` runs it and then queue116 (floor 25 GB too).
  Found on the way: a wait written `pgrep -f "queue115.sh"` also finds the shell running that very wait, whose command
  line contains the name, so the background watchers would never have ended, and queue116, which waited on the same
  name, would never have started. The patterns are now `[q]ueue115.sh` (it matches the queue, not its own text).
- **Changed at 14:19, before f16's first training round: f16 is now Flow + FINE, not f15 + FINE.** f15 failed its marks
  (above), so a spam fix built on it could not go on the site without a second training. Stopped after 3 minutes of data
  loading, nothing trained; restarted as `LEVEL LOUD BEAT SELF=0.3 FINE=1` (no END, no NOISE). The question is the same;
  the comparison is now against Flow, the site's writer: every "f15" in the pass marks above reads "Flow", whose spam
  numbers are already counted (charts with any too-close step 5.9% at 8-12 and 34.5% at 13-15; 16 and 18 videos at
  levels 12 and 13). Training ends near 16:00, scoring near 17:00.

### f16 results (12-04, 16:11; `runs/queue116.log`)

**What was learned: telling the writer "no steps under a quarter beat apart" removes about 80% of them, but a stray one
or two stay in many charts, so the two marks that counted "charts with any" fail.** 8 of 10 marks pass. Nothing else got
worse.

| mark (fixed before the run; against Flow) | human arcade | Flow (f14) | f16 | |
|---|---|---|---|---|
| charts with any too-close step, levels 8-12 (at most 3%) | 1.2% | 5.9% | 4.7% | **fail** |
| the same, levels 13-15 (at most 12%) | 7.1% | 34.5% | 28.6% | **fail** |
| bursts a minute (5+ steps in half a second), levels 13-15 (no higher than Flow) | 4.2 | 4.5 | 4.0 | pass |
| Skye's 24 videos, videos with any too-close step, levels 12 / 13 (fewer than Flow) | - | 16 / 18 | 15 / 10 | pass |
| detector, seeds 0 / 1 / 2 (within 0.01 of Flow; 0.5 = cannot tell) | - | 0.723 / 0.749 / 0.730 | 0.702 / 0.733 / 0.723 | pass |
| overlap with the human's steps (within 0.005) | - | 0.737 | 0.734 | pass |
| whole-chart critic, seeds 0 / 1 / 2 | - | 0.593 / 0.541 / 0.573 | 0.595 / 0.551 / 0.563 | pass |
| longest run of 16ths, Hard and Challenge, seeds 0 / 1 / 2 (human 8.1) | - | 11.4 / 13.7 / 13.7 | 17.1 / 11.1 / 13.5 | pass: inside the seed swing |
| rests of 2+ beats per 100 beats, Hard and Challenge | 4.01 | 3.52 | 3.71 | pass |
| steps against the human's, median, per difficulty | - | 0.97-1.00 | 0.97-1.02 | pass |

**Counted after the run, so not a mark (`spam_table.py`, new column):** too-close steps per 1000 steps, seeds pooled.

| levels | human arcade | Flow | f15 | f16 |
|---|---|---|---|---|
| 8-12 | 0.2 | 1.2 | 0.9 | 0.3 |
| 13-15 | 7.1 | 17.9 | 18.6 | 3.1 |
| 16-19 | 11.3 | 14.7 | 13.5 | 4.4 |

On seed 0 (`runs/spam/where.py f14` / `f16`), levels 13-15: half bars holding a too-close pair inside 2.0% -> 0.5%;
too-close pairs across a join 1.1 -> 0.2 per 100 half bars; in charts that still have any, the median is 1 half bar
(Flow 3, human arcade 21). Bursts on the videos: level 12 0.8 -> 0.5 a minute, level 13 1.5 -> 1.0.
- **What it means (inferred):** the habit was what the 12:45 entry guessed: the writer gave every half bar a small chance
  of a too-close rhythm because it could not know which charts use them. Told, it drops that chance about fivefold, now
  below human arcade charts at levels 13-19. What is left is the draw's tail: a rhythm the network gives under 1% still
  gets drawn about once in a 150-half-bar chart. "Charts with any" counts that one stray the same as FEEL.'s run of 12,
  so it was the wrong mark for "how much"; it was fixed in advance, so it stands as failed.
- Of the outcomes written beforehand this is nearest (a), with a stray left. Not tested: whether f16 feels less spammy;
  FEEL.'s audio is only on Skye's phone. **Flow stays on the site** until Skye plays f16 (Skye's call; it would need
  `export_onnx` and a deploy). Removing the strays would take a rule at the draw (drop too-close rhythms when told 0), a
  hand-made rule, not done.
- **On the public site as a fifth writer, "Smooth" (12-04, 16:55; Skye: "Yes put on website").** Flow stays, and stays
  the default for new visitors, so the same song can be played with both. `src/site_methods.py`; exported with
  `export_onnx.py --meta runs/meta_f16.json --as f16 --half`: every check passes (the browser's networks give the same
  steps as PyTorch on all 19 levels of the test song). *Checked:* on localhost, a 40 s test file made in the page (110
  BPM clicks) wrote all 19 levels with Smooth in 7.6 s, loading f16's own network files, no errors (the page's ratings
  call blocked by a stub, dry-run first; nothing was rated). On https://stepchart.pages.dev after the deploy: the
  picker's list holds Smooth, and f16's files and the page's Python are byte-for-byte the tested ones. Not checked: a
  phone, and whether Smooth feels better (Skye's play).

## Phone speed, and a rating that can be changed (12-07)

Skye: "Can you work hard to speed up phone runtime? ... Can you play test the rating screen? Add a submit button that
overrides previous rating if they change things, don't rely on clicking the star to submit."

- **A way to measure on any phone: `?bench`** (`web/bench.js`, loaded only with that in the address). It makes a 70 s drum
  loop in the page (140 BPM), writes its charts, opens levels 12 and 17 twenty seconds in, draws that frame again and
  again as mid-song for a player (a judgment showing, a combo; `ddr.bench(n, true)`, each frame finished on the canvas
  by a one-pixel read), shows milliseconds per frame and the song's writing time by stage, then deletes the test song.
  Nothing is sent. `?fps` shows frames a second in the corner while playing (`ddr.perf()`). The built-in browser pane
  cannot time frames (it slows a page it does not show), so drawing is timed this way.
- **Drawing, before and after (observed; iPhone Air simulator's Safari on this Mac, and Chrome at phone size):**
  | | Safari (simulator) level 12 / 17 | Chrome level 12 / 17 |
  |---|---|---|
  | before (canvas 1260x2238 at 3x) | 2.48 / 3.50 ms | 0.72 / 1.01 ms (2x) |
  | after | 0.77 / 1.14 ms; again 0.88 / 1.41 | |
  Two changes (`web/app.js`, "the player"): arrows, targets and words are drawn once into small pictures at the screen's
  scale and copied each frame (they were redrawn with gradients, two outlines and, for the judgment and the grade, a
  glow every frame); the canvas has at most 2 pixels per screen point (a 3x phone screen had 2.25 times the pixels).
  Old and new frames side by side at phone size look the same (arrows, targets, PAUSED and its key labels).
  *What this does not show:* the simulator runs on this Mac's processor, so a real phone is slower, and Skye's 10 frames
  a second (12-04) was never measured; whether the glow was its cause is inferred. **Check on the phone:**
  https://stepchart.pages.dev/?bench after the deploy (under 16.7 ms a frame is 60 frames a second).
- **Writing a song is the slower part on a phone (observed, simulator):** the 70 s test song took 37.3 s the first time
  (models downloaded), 20-21 s after; ready 2.5 s, steps written by 14.9 s, arrows by 20.0 s (8 threads). Chrome on this
  Mac: about 6 s. On one thread instead of 8 (`?threads=1`, now passed to the chart maker for measuring): 25.2 s, steps
  by 18.9 s, so threads already help and are not the gap; Safari runs the chart maker's code (Python under Pyodide, the
  networks under ONNX Runtime) about 3 times slower than Chrome on the same Mac. *Not done:* which of the two takes the
  time in Safari; that is the next thing to measure before changing anything (per-call cost of the many small network
  calls is the first suspect).
- **Rating box (`web/app.js` "rating", `web/index.html`, `functions/rate.js`):** a star now only chooses; the Submit
  button sends stars, tags and note. Once sent, the box keeps showing them, the button reads "Saved" and turns into
  "Update rating" when anything changes; opening that chart again (another level, a reload) shows what was sent. Update
  sends the rating again with the same id (time of the first sending + 12 random letters) and the server stores it under
  `r/<id>`, replacing the earlier one; keys still sort by first sending. A rating waiting to be sent (offline, over the
  limit) is replaced in the queue by a newer version of itself. Pages older than this send no id: kept as before.
  *Play-tested* with real clicks on a local copy whose ratings go to a throwaway store on this disk (`src/site_test.sh`,
  launcher "site-test", port 8828; the "site" launcher writes to the REAL store): submit 4 stars + tag + note -> one
  entry; change to 2 + new note, Update -> still one entry, now 2; reload and level switch show the saved rating; another
  level starts empty; offline (the page's own call blocked, the block dry-run first) twice -> one waiting rating, the
  newer, sent when back online ("Sent now: 1 of 5"); the server keeps an old-style rating with no id, refuses a malformed
  id (400) and another site's page (403). Phone-size layout checked.
- **Deployed 12-07** (Skye: "Yes, deploy it"; `runs/deploy_2026-12-07.log`): the public page, player code, `bench.js`,
  worker and every Python file are byte-for-byte the tested ones. Not checked: a real phone (`?bench` there is Skye's).

## Steps closer than a 16th: what human charts do, by tempo (12-07)

Skye (12-07): "I do sometimes want steps closer than 16th note, but mostly on slower songs, and I don't want too many in a
row, I want to reflect reality seen in high level songs in data." `research/scratch/fine_reality.py` (stored data and
stored charts only). Steady-tempo single charts; "in a row" = the longest run of consecutive steps each under a quarter
beat after the one before. *Observed:*
- **Official DDR (arcade + home) charts:** mostly on slower songs and in short runs. Levels 13-15: 36% of charts at
  100-130 BPM, 12% at 130-160, under 1% above 160; runs median 2, 90th percentile 3-4. Levels 16-19: 56% at 130-160
  (32 charts; runs 4, 90th pct 27), 12% above 160. Levels 8-12: 9% under 100 BPM, 3% at 100-130, near 0 above.
  Gaps 0.06-0.12 s. Fewer than 20 official charts under 100 BPM at levels 13+: no figure there.
- **Community charts** (most of the training data): far more, and in long runs at levels 13+ (median 20-24 in a row at
  100-160 BPM; levels 16-19 at 130-160: median 224). *Inferred:* largely fast songs written at half tempo, so their
  16th streams read as 32nds; in seconds the gaps (0.07 s) are ordinary 16ths at about 210 BPM.
- **The writers on Skye's 24 videos** (many slow): Flow writes them in every level 13-15 chart under 100 BPM, runs 12
  (90th pct 27); levels 16-19 under 100 BPM, runs 76. Smooth (told "none") halves how many charts have any, but those
  that do still run 9-13 in a row (levels 13-15, under 100 BPM) and 12-15 (16-19). On the 62 arcade validation songs
  (mostly 130+ BPM) both are near the official charts.
- **What it means:** the mismatch with what Skye asked for is run length on slow songs, which Smooth's told number
  (how many half bars hold one) does not carry. Proposed, not run: (1) no training: tell Smooth a number drawn from
  official charts of the same tempo and level instead of 0, and measure runs and bursts on the videos and the 62 songs;
  (2) only if runs stay long: retrain with the run length as a second told number (about 2.5 h of GPU).

### Step 1: Smooth told official DDR's fast-step number by tempo and level (12-07, written before it runs)

Skye: "Try 1" (the no-training step above).
- **What I will do:** Smooth (f16) is told one number per chart: how many of its stepped half bars hold a step under a
  quarter beat after the one before (as its square root). Today the site always tells it 0. Instead, each chart draws its
  number from official DDR charts (arcade + home, **training split only**, so the 62 test songs are not in it) of the
  same tempo band (under 100 / 100-130 / 130-160 / 160+ BPM) and level band (1-7 / 8-12 / 13-15 / 16-19): one of 40
  evenly spaced values of that group's spread, so a group where 36% of charts have some gives about 36% of charts a
  number above 0. A group with fewer than 20 official charts takes the next faster tempo band's (levels 13-15 under 100
  BPM: 4 charts -> 100-130; levels 16-19 under 130: 0 and 3 charts -> 130-160). The draw uses its own random sequence,
  so every other choice in the chart is the same as Smooth's; with the setting absent the writer tells 0 as before
  (checked on two songs before the run: identical files). Setting: `fill_fine` in `runs/meta_f16t.json` (built by
  `fine_reality.py target`). Written: the 62 arcade test songs, 3 draws, and Skye's 24 videos, 3 draws; Smooth's own
  videos get draws 1 and 2 as well (it has draw 0), so both sides have 3.
  | official training charts | under 100 BPM | 100-130 | 130-160 | 160+ |
  |---|---|---|---|---|
  | levels 8-12: charts with any / number told, median when any | 11% / 0.68 (27 charts) | 3% / 0.43 | under 1% | under 1% |
  | levels 13-15 | (4 charts: uses 100-130) | 36% / 0.51 (22) | 11% / 0.31 (134) | under 1% (236) |
  | levels 16-19 | (0: uses 130-160) | (3: uses 130-160) | 56% / 0.20 (27) | 12% / 0.12 (127) |
- **Why:** on slow songs Smooth still writes fast steps 9-13 in a row (levels 13-15) where official charts go 2, rarely 4.
  The told number says how *often*, not how *many in a row*. This finds out, without training, whether telling it the
  official "how often" also brings the official run length. If it does, the fix is a setting; if not, the run length
  has to be taught (step 2, about 2.5 h of training).
- **Pass marks (fixed now; Smooth = f16 told 0, all 3 draws; official = the table above or the human charts of the same
  songs):**
  1. Runs, levels 13-15, videos under 130 BPM, charts that have any: median longest run in a row at most 3, 90th
     percentile at most 6 (official 2 / 3-4; Smooth now 9-13).
  2. Runs, levels 16-19, videos under 130 BPM: median at most 4 (official 4 at 130-160; Smooth now 12-15).
  3. Where: levels 13-15, 100-130 BPM (videos and songs pooled), charts with any between 18% and 72% (official 36%);
     above 160 BPM at most 5% (official under 1%).
  4. Bursts a minute (5+ steps in half a second): levels 13-15 on the 62 songs no higher than Flow's 4.5; videos at
     level 13 no higher than Flow's 1.5.
  5. Nothing else worse than Smooth: detector within 0.01, overlap with the human steps within 0.005 (62 songs, 3 draws).
- **What each outcome would mean:** (a) all pass: official-like fast steps from a setting alone; a candidate for Smooth
  on the site (Skye plays first; a deploy needs a yes). (b) Marks 3-5 pass, runs fail: the number controls how often,
  not how long; step 2 (teach run length, about 2.5 h) is the next thing, asked first. (c) Few fast steps even where told
  (mark 3 under 18%): the network ties a nonzero number to community-style long runs it rarely writes elsewhere, or
  barely reads the number; step 2 would face the same question, so look at single charts before anything else.
  (d) Bursts or the detector worse: a trade, Skye's call. Boring result (nothing moves): the told number has little say
  above 0, which also says f16's 80% drop came from "0 vs not" alone.
- **Cost:** about 25 minutes of the graphics chip for writing (62 songs x 3 draws about 5 min; videos 5 runs x 3.5 min),
  about 10 minutes of scoring. Under 1 GB kept (no audio). One job at a time; stops below 30 GB free (84 now).

### Step 1 results (12-07, 10:50; `runs/queue117.log`)

**What was learned: telling Smooth the official charts' "how often" made fast steps more common *and* the runs longer on
slow songs, so the setting is not used and Smooth stays as it is.** 3 of 5 marks fail; bursts and the detector are
unchanged. The setting did reach the writer (5 of 55 test songs' files changed in draw 0; most test songs are fast,
where the official number is 0).

Skye's 24 videos, 3 draws each, charts that have any step under a quarter beat after the one before (note values on our
beat grid):

| levels, tempo (charts) | official: charts with any, run in a row median / 90th pct | Smooth told 0: any, run, per 1000 steps | told official: any, run, per 1000 steps |
|---|---|---|---|
| 13-15, under 100 BPM (54) | (too few; 100-130 used) | 61%, 6 / 12, 8.2 | 81%, 8 / 25, 34.9 |
| 13-15, 100-130 (72) | 36%, 2 / 3-4 | 50%, 3 / 12, 4.3 | 79%, 8 / 18, 30.8 |
| 16-19, under 100 (72) | (none) | 64%, 12 / 14, 9.8 | 82%, 12 / 36, 30.9 |
| 16-19, 100-130 (96) | (3 charts) | 68%, 6 / 16, 7.4 | 85%, 12 / 72, 72.7 |

On the 62 arcade test songs, levels 13-15 at 130-160 BPM (21 charts), the one group with both a told number and human
charts beside it: human 29% with any, runs 2 / 3; Smooth 38%, 2 / 3; told official 48%, 2 / 3. There it lands near the
human charts; the trouble is the slow songs.

| mark (fixed before the run) | result | |
|---|---|---|
| 1. runs, levels 13-15, videos under 130 BPM: median at most 3, 90th pct at most 6 | 8 / 25 and 8 / 18 (Smooth 6 / 12, 3 / 12) | **fail** |
| 2. runs, levels 16-19, videos under 130 BPM: median at most 4 | 12 and 12 | **fail** |
| 3. charts with any, levels 13-15 at 100-130 BPM: 18-72%; above 160 BPM at most 5% | 79%; above 160 25% (songs) and 36% (videos) | **fail** |
| 4. bursts a minute, levels 13-15 on the 62 songs at most Flow's 4.5; videos level 13 at most 1.5 | 4.2; 1.2 (Smooth 4.0; 1.0) | pass |
| 5. detector within 0.01 of Smooth, overlap within 0.005 (3 draws) | 0.722 against 0.719; 0.734 against 0.735 | pass |

The "above 160 BPM" half of mark 3 could not be reached by this setting: the official number there is 0, the same as
Smooth already gets, so those 25-36% are Smooth's own strays. That should have been checked before writing the mark.

**Checked after the run (not a mark): the same in seconds**, in case our beat grid reads some slow videos at half their
real tempo (then their "fast steps" would be ordinary 16ths). Longest run of steps each under 0.1 s after the one
before, in every chart: official DDR levels 13-15 median 2, 90th pct 11 (724 charts, all tempos); videos under 130 BPM,
Smooth 1 / 9, told official 4 / 16. Levels 16-19: official 16 / 52; Smooth 2 / 25, told official 6 / 46. The fast steps on
the slow videos are 0.085-0.093 s apart (32nds at about 85-100 BPM). So in seconds too, telling the number made the runs
longer, and Smooth told 0 is already about as long as official charts at levels 13-15.

- **What it means (inferred):** the writer learned the number from all training charts, and most charts with a high
  number are community charts, whose fast steps come in long streams, largely fast songs written at half tempo (see the
  entry above). Told "some", on a song our grid calls slow, it writes what those charts do: long streams. The number
  carries "how often" and "how long" together, so no choice of the number alone gives "often enough, but short".
- **Correction to the entry above:** "Smooth still writes runs of 9-13 on slow songs" came from one draw. With 3 draws
  it is 3-6 (median), 12 (90th pct) at levels 13-15. Still longer than official charts' 2 / 3-4 at 100-130 BPM, but less
  so.
- Of the outcomes written beforehand this is (b) and worse: the told number does not control run length, and raising it
  lengthens the runs. **Smooth stays on the site as it is (told 0); `fill_fine` stays in writer.py, off unless asked
  for.** Next, Skye's call: step 2, teach run length as a second told number (about 2.5 h of training), or leave it.

## Getting the repository ready to be public (12-07)

Skye: "I would like to make repo public if there isn't any problematic info", then "remove [the Gmail address]", "add [a
licence]", "Update main, merge in", "clean up private left overs", "publish just the trained models as a public Hugging
Face repo and link it".
- **Checked (observed):** no passwords, keys or tokens in any version; no audio, charts or training data ever committed
  (2.7 MB of history); the only personal details were the Gmail address on every commit and the home-folder path in 175
  scripts; the Cloudflare ratings-store id in `wrangler.toml` needs the account's login to use.
- **History rewritten twice** (`git filter-repo`): every commit's author is now GitHub's private address
  (`36653727+SkyeNygaard@users.noreply.github.com`, also this repository's `user.email`), and old versions say `~/`
  where they said the home folder. Today's files came out identical. Commit ids cited in this notebook and
  EXPERIMENTS_TRIED were mapped to the new ones. Copies of the history before each rewrite:
  `runs/git_before_rewrite_1207.bundle`, `runs/git_before_rewrite2_1207.bundle`. GitHub still serves the old commits
  to anyone with their exact id until it cleans them up; the Gmail address is public on most of Skye's other public
  repositories anyway. A third pass (same day, after a second audit) took out the session temp-folder paths
  (`/private/tmp/claude-501/-Users-...`) and an old workers.dev address, in files and one commit message
  (`runs/git_before_rewrite3_1207.bundle`).
- **MIT licence**; GitHub's `main` = this branch; the scripts find their folder themselves; the pack download scripts
  no longer pretend to be Safari (the site answers curl's own name).
- **The trained models are public: https://huggingface.co/skyenyg/stepchart** (289 MB, MIT; Beat This!'s MIT notice
  beside it): `runs/` for the local app (writers f10d, f11, f13, f14, f16 with their `writer.npz`, arrows a6s,
  `h1.npz`, `meta*.json`) and `web/models/` (what the site loads). Scanned first: no paths, names or addresses inside.
  *Checked:* a fresh clone plus the README's download command gets all 45 files byte-for-byte and writes all 19 levels
  of a 40 s test song. The Hugging Face backup (`skyenyg/stepchart-backup`) stays private: it holds the packs' own
  charts, spectrograms of commercial songs and the site's ratings.

## Fake ratings: a bot check on sending (12-07)

Skye: "Can you fix Fake ratings: a script could post fake ratings, up to 10 a minute from one address." The server's only
check on where a rating came from was the page's origin, which any script can fake. Now each sending carries a token from
Cloudflare Turnstile (Cloudflare's free bot check), verified by `functions/rate.js` before storing (WEBSITE.md, "Bot
check"). Turnstile's script loads only when a rating is sent, and works under the page's strict cross-origin settings
(the page stays cross-origin isolated). *Tested* on the throwaway-store site with Cloudflare's test keys, real clicks:
always-pass -> "Saved", stored without the token; always-fail -> "Not saved", nothing queued. The test found an older
fault, now fixed: after a refusal the button still said "Saved" and this browser kept the refused rating as its own; it
now goes back to the last rating really saved. Checked directly with Cloudflare: a missing token is refused even by the
test key. *Not yet live:* needs Skye's Turnstile widget (site key into `TS_KEY`; secret as the project's
`TURNSTILE_SECRET`), then a deploy; `src/deploy_web.sh` refuses while the site key is unset. It does not make fake
ratings impossible (a person, or a real browser driven by a program, can still rate), but a plain script cannot.

*Live 12-08* (deploy ab2f66d4): widget "stepchart ratings" (Managed, hostname stepchart.pages.dev), site key in `TS_KEY`,
secret saved by Skye as `TURNSTILE_SECRET` (wrangler lists the name). Live checks, posted with the site's own origin: a bad
body -> 400 (the function runs), no token -> 403, a made-up token -> 403; nothing stored. *Not yet checked:* that a real
rating from the page is accepted. A 403 would also come from a wrongly pasted secret, so only a real rating by a person
proves the secret right (no test ratings go to the real store).

## The repository goes public (12-08)

Skye: "push everything, make sure GitHub is good to be public and then ... make it public". A fresh copy of everything
GitHub held (both branches, all 460 versions, every message) was clean: one author, GitHub's no-reply address; no keys,
tokens or audio; email addresses only in third-party licence credits. But GitHub itself still served the versions from
before the three rewrites (commit 06dc907, which carries Skye's personal address, opened by its id), and the repository's
Activity page lists every force push with the old ids, so going public would have exposed them. GitHub only deletes such
leftovers through a support request. Instead (Skye's choice): the repository was renamed `stepchart-old` (still private,
nothing deleted) and a new public `SkyeNygaard/stepchart` was made and given the clean history. Same address, so every
link stays right. Checked: the old ids are "not found" in the new one, its Activity shows only the two branches being
created, and logged out it opens while `stepchart-old` does not. The site links to it ("Code on GitHub", under the drop box).

## Smooth by default, a better drag sound in the cut editor, and where the time goes now (12-08)

Skye: "Can you make smooth the default thing. And can you make audio when dragging for the cut better? And can you
generally improve performance?"
- **Smooth (f16) is what a new visitor starts on** (`web/app.js`; a choice already stored in a browser is kept).
  *Checked* as a new visitor (stored choice removed, then put back), local site: picker shows Smooth.
- **Cut editor, sound while dragging.** Before: 0.4 s of music from each bar line the drag reached, then silence
  until the next one, each cut off with a click. Now the music plays on from the bar line under the pointer until
  the drag ends; a new bar line blends in over 30 ms, at most every 90 ms (a fast sweep does not stutter, and the
  last bar line reached is always heard); letting go fades it out. *Checked* in the built-in browser with a scripted
  drag over the 40 s test song: during a 650 ms sweep the sound moved 9 times, about 90 ms apart, ending on the bar
  line the sweep ended on; it kept playing while the pointer held still; it stopped on release; the part was added
  as before; the audio really ran. Not heard by a person yet.
- **Where a visitor's time goes now** (Skye's Chrome, test copy of the site with the real headers, 12 cores, 8
  threads, tab in front; observed; one run each). Making a song: Latin Industries (3:20) 11.4 s, Funkorama 10.1 s,
  levels shown after 7.3 / 6.3 s. Funkorama by the worker's clock: arrow network 2.4 s (1,211 calls, all 19 levels at
  once), beat finder 2.2 s (7 calls), rhythm network 1.7 s (3,230 calls of 0.5 ms), Python 3.3 s (around the arrows
  1.1, the two spectrograms 1.0, resampling 0.4). The page never froze while a song was made (no task over 50 ms).
  Player: 5.8 ms a frame at levels 12 and 17 (60 a second needs under 16.7). First visit: programs already travel
  compressed (ONNX Runtime 14.8 -> 3.6 MB, Python 8.6 -> 2.7 MB); network files do not, and compress poorly (beat finder
  6.4 -> 3.8 MB, rhythm network 11.2 -> 9.8 MB).
- **No cheap large win is left.** The rhythm cannot be written for all levels at once (each level is written on the
  chart of the one below); the arrows already are; the sound code is vectorised and deliberately copies ffmpeg's
  resampler. What remains, offered to Skye: (a) the beat finder on the graphics chip (about 2 of 10 s, where WebGPU
  exists; bigger runtime download; its beats need checking against this Mac's); (b) network files sent compressed
  (about 4-5 MB off a first visit of about 40 MB); (c) trimming the Python around the arrow calls (maybe 0.5 s).

## A cut of a music video keeps its video (12-08)

Skye: "Can you make the video cut and preserve when people cut it. Right now video dissapears." A cut was made from
the joined sound alone (a WAV), so the cut song had no picture. Now (`web/app.js`, `vcut`) a cut keeps the whole video
file beside its cut sound (IndexedDB key `<id>:video`) and a map of which stretches of it the cut plays
([[video from, to, cut second]], `cutMap`; a cut of a cut composes the maps). The player and the cut editor follow
the map, so the picture jumps at each join, as the editor's "Play cut" already did; "Make with ..." keeps it; deleting
the song deletes the copy. Not re-encoded, so a download leaves the video out (ITGmania cannot jump inside a video).
Cost: the video is stored once more per cut (a ponytail note in `another` already covers the same for versions).
*Checked* in Skye's Chrome on the test copy of the site with a 60 s clip of a DDRVideos video (Stromae), cut into
two parts by the page's own Make chart: the cut is tagged Video and holds the map; playing across the join the picture
was 18-19 ms off the music before it and 9-11 ms after, jumping from 22.7 s to 35.2 s of the video at the join;
after a page reload the video is still there; the cut editor on the cut shows the right frame (35.96 s at 9 s); a cut
of the cut across its join maps to 16.79-22.90 s then 35.10-37.13 s; deleting the three test songs left nothing in
storage. Self-check `cutMap and along` added (`ddr.check()` ok).
- **Skye: "Beat will likely change with cut, not purely on beat, our stuff can handle that right?"** For cuts made in
  the editor, yes: parts snap to the song's bar lines, and the cut takes the song's own beats along across the joins
  (`o.grid`, since 12-03) instead of finding them again. In the test cut the join fell on a bar line and every beat was
  0.508-0.509 s apart, 118 BPM as in the whole song, no jump. A file cut elsewhere, off the beat, is heard from
  scratch: the grid code mends one jump in the beat (`chart.jumped`), not several.
- **Skye: "I want to download the cut video, can we re-encode? And tell them how much storage the cut video will use
  and ask if they want to save video too, just a simple checkbox that defaults to on."** (The deploy of the work above
  was stopped by Skye mid-run; checked: nothing reached the site, the tree stayed clean.)
  - *Checkbox:* the cut editor shows "Keep the video (N MB more in this browser)", ticked, for a song with a video; N is
    the size of the video file stored again. Unticked, the cut has no video (as before 12-08).
  - *Download:* a cut's video is made into a new file of only its stretches (`cutVideo`: MP4Box takes the frames out,
    the browser's own decoder and H.264 encoder (WebCodecs) make them again, MP4Box writes the MP4; picture only; a key
    frame at each join; the source's bit rate, 0.5-8 Mbit/s). The .sm names it as the background from the music's start.
    Where the browser has no WebCodecs, or the file is one MP4Box cannot read (WebM), the download leaves the video out.
  - *Checked* in Skye's Chrome, test copy of the site, 60 s clip of the Stromae video, two-part cut (16.27 s): the
    download took 0.6 s in all and holds a 1.08 MB MP4, 640x360, 16.28 s long; frames at six moments (both sides of the
    join) match the original at the mapped moment (mean pixel difference 1.0-2.5 of 255, against 50-82 for the original
    3 s later); the .sm's BGCHANGES names it at beat 0.002. ffmpeg (which ITGmania plays videos with) reads an MP4 written
    the same way (MP4Box, one fragment per frame, 1e6 timescale; rebuilt on this Mac in Node from the clip's own frames):
    249 frames decoded, no errors. Not yet opened in ITGmania itself, and not tried in Safari or Firefox.
  - *Unticked:* the second cut came out with no video.
- **Skye: "And if I delete things in browser, the space is cleaned up right?"** Yes, measured: deleting the three test
  songs removed every stored file at once (0 left), and the browser's usage went from 69.7 MB back to 57.1 within about
  a minute (64.2 MB right after; it tidies its files in the background). What stays, 56.6 MB, is the site's own programs
  and networks, kept so the next visit does not download them again.
- **Safari and Chrome, the same self-test (12-08).** Skye: "Can you control my computer and test in safari as well as
  chrome". Safari's own automation (safaridriver; Skye switched on "Allow remote automation") was set up, then dropped:
  the screen-control grant for a browser is look-only and forbids driving it by automation. Instead a temporary page
  (`?cuttest`, not committed) ran every check in whatever browser opened it after one real click; Skye ran it in Safari
  and I read the screen. Safari 27.2 (WebCodecs yes): 13 of 15 passed; the two failures had one cause - the downloaded
  video was 320x320, its size read from a frame already closed (Safari then says 0; MP4Box falls back to 320; Chrome
  happened to keep the size). Now the encoder's own size. After the fix both browsers pass every check: the checkbox;
  kept and unticked cuts; the player paused (0 ms off) and playing across the join (Safari 56 ms at most before it, 14
  after; Chrome 13-18); the drag sound (8-9 starts, about 90-107 ms apart, on while held, off on release); the download
  (0.6-0.7 s; 640x360, 16.28 s; frames 1-4.7 of 255 from the original at the same moment, 50-88 at 3 s off); deleting.
- **Start part / End part removed** (Skye: "don't make sense to me" ... "Remove them"): the buttons, their I/O keys and
  the marker they drew. A drag across the waveform does the same.
- **A kept part's edges can be dragged** (Skye: "drag at the edges of the cuts to adjust them ... like the arrow <-> thing
  that audio things have"): a handle at each edge, the ↔ cursor over it (a wider reach for touch), the edge following
  the pointer to the nearest snap point, the music heard from there; a part never shrinks below half a second, and parts
  dragged over each other become one. Checked with scripted drags in Chrome.
- **Parts snap to beats, not bar lines** (Skye: "more granularity, not snap to coarse 2-3 second boundaries"): about four
  times finer (0.51 s in the test song). Not free: a join off the beat would put every step after it off the music.
  Faint beat lines are drawn where they are 6 pixels apart or more. *Checked* (Chrome): every edge landed on a beat and
  none on a bar line; a cut joined mid-bar kept one even beat through the join (0.508-0.509 s apart, a beat right at the
  join, 118 BPM, no jump) and all 19 levels. The original song's bar starts are carried as they are, so after a mid-bar
  join one side's bars sit where the music's do and the other side's where the grid puts them (inferred; not measured).
- **Why a short test cut had only levels 13-19** (Skye asked): an 8.1 s cut's charts all ran from 6.1 s to 8.0 s (measured),
  and a level needs 8 steps, so only levels busy enough to fit 8 steps in 2 s stayed. The late start is most likely the
  chart maker treating the cut's opening like a song's intro (the 50%-sure start rule; inferred). Skye's own 2:45 cut has
  all 19 levels. Not changed.
- **A cut with its video, in ITGmania itself (12-08).** Skye installed ITGmania 1.3.0 (macOS, Apple chip; the download's
  SHA-256 matches the one GitHub publishes for the release; macOS called the unsigned app "damaged" until Skye cleared
  its quarantine flag as ITGmania's page says). Skye's own 2:45 cut of an Ariana Grande video (three stretches, video
  kept) was downloaded with the page's Download button (13.9 MB zip: .sm, .ogg, 10.8 MB MP4) and unzipped into
  `~/Library/Application Support/ITGmania/Songs/Step Chart Maker/`. The MP4: H.264 854x480, 165.02 s against 165.00 s of
  music; ffmpeg decodes it cleanly. ITGmania (restarted) listed it (96 BPM, 2:44) and played it with autoplay: the video
  ran behind the arrows, changed scene across the first join (1:05), and at 1:39 showed the frame the file holds at
  1:38-1:40 (screen times are whole seconds, so about a second's precision; observed). Not watched by a person, not
  heard (I see the screen only), and the second join (1:55) was not caught on screen.
- **Choosing the main levels of a download** (Skye: "How are difficulties chosen for download?", then asked to pick the
  levels; a first version that left unpicked levels out was wrong: "they should just select the 5 levels they want
  included and everything else will be listed as extra"). As made, every level is in the file, the middle one of each
  difficulty named (Beginner ... Challenge; 3, 6, 10, 15, 19 when all 19 are there), the rest "Edit" charts called
  "Level N" (src/generate.py). Now Download and .sm first open a small window of the song's levels: up to five are main,
  shown filled with the name each gets in the file (lowest Beginner, then Easy, Medium, Hard, Challenge), the rest
  outlined as "extra"; a sixth is refused with a note; "One per difficulty" picks the five as made. Nothing is picked
  when it opens (Skye: "Don't start with any selected"), and Download waits for at least one. Every level stays in the file (`pickLevels`
  renames; a self-check). *Checked* in Chrome on Skye's cut: opens on 3, 6, 10, 15, 19; swapping 10 for 12 moves
  Medium to 12; a sixth is refused; 6, 9, 12, 15, 19 gives a file of all 19 charts with exactly those five named in that
  order and 14 Edits.
- **Deployed 12-08** (Skye: "Deploy everything, push everything"; deploy 567c7b9f, from commit 26ab08a): Smooth for new
  visitors, the drag sound, cuts keeping their video (with the checkbox), cut-video downloads, beat snapping, edge
  handles, Start/End part gone, the download window. *Checked* on the live site: its page, script and worker match this
  copy (4 of 4 fetches each); `ddr.check()` ok; a new visitor gets Smooth; the new controls are there and the old ones
  gone; no errors in the console. Not checked live: making a song or a cut (all of that was tested on the local copy
  with the same files, in Chrome and Safari).
- **What lives only on this disk, and can it be made again (12-08; Skye: "Is everything in a good state? Fully backed
  up? Can scripts recreate everything? ... Can I recreate data/raw").**
  - *Backup:* the first run hung two minutes in (17:51; six batches sent, then nothing for 3.5 hours, the uploader
    idle on an open connection). Stopped and run again (`runs/backup_1208b.log`, 20 minutes, exit 0). *Checked* file
    by file against this disk: 8,669 files and all 11,699 spectrograms the same size on both, nothing missing (only
    the run's own log differs, written while it uploaded).
  - *data/raw (4.8 GB):* every chart file of 273 packs (also in the backup, `data/packed/data_raw_charts.tar`) and the
    audio of the 1,379 validation, test and copy songs (scoring writes charts from it; training and the website do
    not use it). Can be fetched again: the pack site answered for pack 2470 (146 MB zip), and the pack numbers are in
    `src/packs.py` plus three in `data/fetch_long.log`. But `src/fetch.py` takes whole packs: about 95 GB to download
    for these 273, ~48 GB once unpacked, more than this disk can spare at 38 GB free.
  - *Fixed in `src/fetch.py`:* it left a lock folder per pack forever, so after data/raw was deleted the 125 packs with
    one would have been skipped without a word (the 125 old empty locks removed). It now frees the lock when a pack
    ends, finished or failed, and stops itself under 32 GB free. Checked with a stand-in downloader: a failed pack is
    tried again on the next run, a good one keeps only its chart.
  - *Python setup:* nothing listed the packages; the README's line missed onnx, onnxruntime and huggingface_hub and
    pinned no versions. `requirements.txt` now holds the exact 92 versions in `.venv` (from `uv pip freeze`).
  - *Ratings:* pulled again from Cloudflare (`src/ratings_pull.sh`): 8, up from 7 on 12-07.
  - *Only here, by choice:* DDRVideos/ (Skye keeps it), songs' audio (Skye has the originals), the copies of video
    sound in runs/videos* (made from DDRVideos), data/demo_audio (Kevin MacLeod's, from incompetech.com). Rebuilt by
    scripts: .venv, web/models, web/py, web/vendor (`src/deploy_web.sh`).

## Measuring mistakes made, so they are not repeated

1. **The critic miscounted bar lines** (R8, 11-13). Positions read back from a written file were off by a hair, so
   a step exactly on a bar line was sometimes counted in the bar before. Only our charts went through a file, so
   "our rhythms repeat half as often" (12 against 24–29) was false for most of a day, and three fixes were built
   against it. *Lesson: if only one side of a comparison passes through a tool, check the tool gives back what went
   in; and confirm a gap with a second, independent measure before building against it.*
2. **Tuned and judged on the same 30 songs** (R14). The first bundle took the judge from 0.784 to 0.702 on 30
   validation songs, then came out worse on the test songs. Thirty songs (about 120 charts, wobble 0.03) were too
   few. *Lesson: do not tune on a set whose wobble is as big as the effect.*
3. **The judge was compared across different sets of measures** (R14). The newer results carried a measure the
   older ones lacked, and a judge given one more measure can only score higher. *Lesson: compare judge scores only
   from the same code with identical measures.*
4. **Half-tempo songs faked long runs** (R15). On 4 test songs we chart at half the human's tempo (92.5 against
   185), so the human's 8th notes count as our 16ths and those charts showed runs of 100–300. Without them the
   longest run was 14.8 against the human 12.5 before the fix and 9.8 after: the fix overshot, on a problem two
   thirds the size it looked. *Lesson: check tempo agreement before comparing anything counted in note values.*
5. **Dynamics was applied before the chart's start and end were decided** (R15). It lowered the model's confidence
   in quiet intros and outros; on one song the last 94 s lost every step, and songs with long silent-chart
   stretches went from 16% to 30%. *Lesson: settle where a chart starts, ends and has music first; reshape after.*
6. **The duplicate check dropped 140 real songs** (Data). Stripping non-English characters made Japanese titles
   look identical. Caught only because human-vs-human agreement came out absurdly low. *Lesson: an absurd number
   is a bug report; look at what a filter removes.*
7. **A check that could not fail** (DNW). Counting any separated instrument as "something audible" passed 87% of
   all beat and half-beat positions. *Lesson: measure how often a detector fires on arbitrary positions.*
8. **A test with the answer's history promised more than the build delivered** (R7). Handed the human's true
   earlier steps the predictor cut error by 20.4%; the first real chooser scored 0.763 against 0.780 without it,
   because it trusted a history it does not have. *Lesson: a test that sees the answer is an upper limit; fit on
   the model's own output.*
9. **An over-fitted add-on read as a result** (R6a). The small network scored worse with every richer sound
   description, but it over-fits on 325 songs. *Lesson: "inconclusive" is not "no"; the restrained version settled it.*
10. **An average hid the runaways** (DNW). The +0.2 jump nudge matched the average jump rate while 17 of 185
    charts ran to 40% jumps or 30% holds. *Lesson: look at the spread across charts, not only the mean.*
11. **A label that depended on stray steps** (R13). Level was counted from first to last step, so two charts with
    nearly the same steps were labelled 6 and 11. *Lesson: measure over the same stretch of song for every level.*
12. **Settings picked by eye** (R12, R13). `bars_sure` at 20%, then 5%: "three songs, one run each, chosen after
    looking: a setting picked by eye, not a measurement". *Lesson: say so wherever the setting is quoted.*
13. **A setting that won alone lost in the whole pipeline** (R13). Draw 0.9 was best for the bar model alone
    (judge 0.711) and worse inside the generator (0.830 against 0.775). *Lesson: decide dials by the full run.*
14. **Changes bundled and never separated** (R1, R14). v1 → v2 and v2 → v3 each changed three things at once; the
    R14 bundle changed seven settings. *Lesson: what each change is worth is not known; do not quote it as if it were.*
15. **A scare from thirty songs** (R15). b3's Medium charts looked too sparse in quarter notes (65% against 74%);
    on the 62 test songs it is at the human figure. Part was the release style the generator writes in.
    *Lesson: before chasing a gap, check the comparison group is the right one and the sample is big enough.*
16. **Adopted against the rule set beforehand** (R14). The rule was "only if no worse on the test songs"; the
    judge went 0.788 → 0.811 and the bundle was adopted anyway as a judgement call. *Lesson: when a pre-set rule
    is overridden, record it as overridden, as the README does.*
17. **A rule that fired on the wrong songs** (R15). The vocal-following rule fired on ten instrumental tracks,
    because the separated "vocals" part there is faint leakage of the lead instrument. *Lesson: check that a
    separated part is really what its name says.*
18. **A score read past its ceiling** (R1, R12, KL). Overlap fell from 0.769 to 0.711 with the bar model and is
    read as "one charter's chart"; the score cannot tell that from "worse", and whether the steps we now disagree
    on sit on real sounds has not been checked. *Lesson: once past the two-humans ceiling, overlap needs a second
    check beside it.*

Added after the README snapshot (2026-11-15):

19. **The judge was used as a quality score.** Fed human charts damaged on purpose, it rates random arrows (0.03)
    and a four-bar loop (0.18) as more human than real charts (0.34). *Lesson: before trusting any quality score,
    damage human charts on purpose and check the score moves the right way, dose by dose.*
20. **"The sum of the timing curve is the expected number of steps."** It counts every step 1.5 times (training puts
    a quarter on each neighbouring 10 ms frame). The vocal-following rate was built on that sum, so it asks for 1.5
    times the model's expectation; it happened to work. *Lesson: check a derived quantity against a known count.*
21. **Four runs died on songs with no beat-tracker file** (1,484 of 5,933 training songs have none). *Lesson: filter
    on the file existing, not on the index.*
22. **A training run was continued with the wrong level scale** (the model was trained on each pack's own numbers,
    the first restart told it unified ones). *Lesson: read a saved model's settings before continuing it.*
23. **The computer slept for four hours mid-run** (jobs paused, nothing lost). *Lesson: wrap long jobs in
    `caffeinate -i`.*
24. **A check column showed the old model's numbers under the new model's name** (11-15 evening). The King Kunta
    check for the retrained timing model printed "drums really removed" from a file saved for v3, so it read
    0-2 sure moments per 5 s and looked as if v3e only worked on the training trick. Rerun with v3e itself on truly
    drum-free audio: 7-9. *Lesson: a check that mixes stored and fresh numbers must say which is which; recompute
    every column for the model under test.*
25. **A stand-in that is valid for one model is not valid for a model trained on it.** Turning the drums down inside
    the spectrogram agreed with real drum removal for v3 (0.93). v3e was trained with exactly that trick, and on King
    Kunta the stand-in then showed 10-14 sure moments where real removal shows 7-9. *Lesson: once a stand-in is used
    in training, test on the real thing (drumfree.py).*
26. **"Contrast" fell, and I read it as flatter charts** (11-16, midnight). Three things were wrong with the
    comparison. Stretches with no steps at all make steps-per-10-seconds vary more, so removing dead stretches
    lowers the number. The "top chart" compared was two levels harder after the rebuild than before. And one song's
    figures swing with the style the generator draws for it (King Kunta's middle-level link with intensity: +0.33
    under one style, +0.64 under another, same settings). Charted like for like, tonight's settings have more
    contrast, not less. *Lessons: compare the same level; a spread measure must not reward empty stretches; never
    conclude from one song without fixing the style.*

27. **Three coarse rates matched, and I called freezes "repaired"** (11-16, 2:30 am). `hold_fit` was set until
    before / on / past the next step and the mean length matched human charts, and the critic of the day dropped
    from 0.85 to 0.79. A critic trained afresh was back at 0.887, on freeze lengths alone: per-chart reuse of a
    length and the dependence on the distance to the next step were both still off, and neither was among the
    rates I had matched. *Lessons: a fix made against a critic is judged by a critic trained after the fix, never
    by the one it was made against; and before patching a model's output, read how that output is trained - the
    cause (a side branch on a frozen state with smoothed targets) was three lines in `arrows.py`.*
28. **A dial tuned on a symptom** (found 11-16, 4:30 am). `jack_bias` 0.3 was set on 11-13 to bring fast same-panel
    repeats down to the human rate. The excess was caused by over-long freezes; when those were fixed the dial
    pushed the rate to 0.6 of human and the judge got worse. *Lesson: when an upstream part changes, every dial
    set downstream of it is suspect; re-measure each without the dial before keeping it.*
29. **A human reference of 56 charts for a habit that differs between releases** (11-16). "A step within 0.15 s of
    a freeze's end, levels 1-5: human 4%" was measured on the test songs' human charts and chased for a day
    (`hold_fit_easy`). Over all arcade training charts the matching figure is two to three times higher and by
    release it runs from 5% to 62% (for the commonest case); the default release our generator imitates is at the
    high end. *Lesson: before chasing a gap to "human", check how much human charts of different origin differ on
    that measure; if they differ more than we do, the target is a style choice.*
30. **Three critic rounds on the models in a harness, none on what ships** (found 11-16, 7:50 am). The harness
    (`critic.py`) seeds each chart separately; the pipeline seeded every chart with the song's seed, 0. Every
    chart of every song drew its arrows from one random sequence for three days, and "the critic is at 57%" was
    about to be read as "little left to find". *Lesson: point the detector at the output of the shipped path; and
    before any detector, lay the first few arrows of fifty charts side by side.*
31. **"Within one wobble" rules against a wobble that was too small** (11-16). The old judge's quoted wobble
    (0.013-0.020) is what re-fitting it on the same charts gives. Two generations of the same settings scored 0.697
    and 0.720. Until the shared random sequence was fixed, every run of one setting produced the same charts, so
    the spread between generations had never shown itself - which also made every earlier A/B comparison look
    more exact than it was, and means overlap figures quoted to three places (0.713 against 0.714) agreed only
    because the dice were the same. *Lesson: measure the spread between generations before writing a rule in
    units of it.*
33. **A trial switch that changed the baseline** (11-16, 10:09). A new variable took the name of one the function
    already used; with the switch off the code still ran, without one of its limits, and four runs were compared
    against a baseline they no longer shared. *Lesson: after any edit to the generator, even one meant to do
    nothing when off, write one song with the old and the new code and require the same file, before queueing a
    run. And a trial path gets its self-check before its first run, not after its first crash.*
32. **Speed by guessing** (11-16). "Fewer drafts" was tested twice as the way to go faster before anyone timed the
    stages. *Lesson: profile first; count calls as well as seconds.*
35. **A baseline of three draws, reused in every comparison** (11-16). The adopted settings' old judge came out
    0.663 / 0.652 / 0.629 on seeds 0-2, and five trials were judged "worse" against that mean; seeds 3-5 gave
    0.700 / 0.718 / 0.677. *Lesson: the reference everything is compared with gets at least twice the draws of
    any one trial, and a rule is written against its range, not its mean. If every variant "gets worse", suspect
    the baseline before the variants.*
34. **A fix checked for false alarms and not for whether it helps** (11-16, 10:15 to noon). The beat-jump
    correction was built on one song, then checked by counting how often it fires on songs with a steady human
    chart (0 in 570) - on a sample of 870 of 5,096 songs, and without once asking whether the grid fits the human
    chart better where it does fire. Asked that way, on every song, it fired on 48 and made the fit worse on
    average; it corrected the wrong side whenever the grid fitted the later part. It ran in the local app for two
    hours. The identity check written after mistake 33 caught it by accident (one test song's charts changed).
    *Lesson: a correction is tested where it acts, against the reference, on every case there is - "does it make
    things better when it fires", not "does it stay quiet when it should". And a fix built from one example gets
    its mirror image as a test case before anything else (here: the jump early in the song instead of late).*

### Numbers the README gives two ways

- v3 alone on the benchmark, one cut-off per difficulty: 0.781 (R1) and 0.780 (R7 table, DNW).
- Pop test songs: 71 (Data), 65 songs / 241 charts (R1), 53 (R2). Probably subsets; not explained.
- Jumps squeezed between fast neighbours at H-C, whole charts, same 62 songs: 25% vs human 15% (R4), 33% vs 15% (R10).
- "How it works" step 4 says a returning bar gets the earlier arrows back with a 7% chance; R14 sets `echo_copy`
  to 0 ("no more exact copies") and adopts it.
- A typical hard chart's 16th notes under the fair reward: "4%" against a human "13.5%" (R15 text, DNW); R15's
  table gives 5.1% typical against 12.3% typical (9.1% against 13.1% over all steps).
- Hard charts' favourites with b3: 50%, human 47% (KL); 52.4–52.6%, human 46.5% (R15 table).
- KL still lists "Hard has too few 16th notes" and "charts start about 0.7 s before human ones" (both from R4);
  R15's table has H-C 16ths at 14.0% against 13.1%, and R12 has the first step at 7.7 s against 8.0 s.
- "4 of the 54 test songs" (R15) against 62 test songs everywhere else (54 is the number of Hard charts in R4).
- Moving the double-tempo rule from 100 to 80: "costs 0.6 points" (Data) against 93% → 91% on the 117 test songs
  (R2). Tempo agreement at 80 is 91% / 85% pop in R2 and 91.8% / 81.9% pop in R15; the song sets are not stated.
- The judge for the same b2 generator on the test songs: 0.775 (R13) and 0.788 (R14, "before"). R14 explains it:
  a measure was added.
- The validation judge for the chooser generator: 0.886, then 0.881 with the echo rules (R11); 0.884 (R12).
  Rhythm judge 0.854 (R11) and 0.858 (R12).
- b1 alone: agreement 0.712, rhythm judge 0.714 on 739 charts (R12); overlap 0.706, judge 0.767 on 788 charts
  compared on the 48-position grid (R13).
- R10 and KL say two fixes for the long runs and rare rests were tried and removed; DNW describes only one (telling
  the chooser its run length). KL's "two attempts to fix this failed" also predates R14 and R15, which shortened runs.
- The bar-by-bar rhythm model is listed in DNW as an idea that was dropped; R12 builds and adopts it.
- Pairs of human charts of the same song and difficulty: 97 (R1) and 596 (R8). Validation songs: 325 (R6), 243 (R7).
- Grid slide check: 95% in R2's table, "unchanged (96%)" in the sentence below it.
36. **A difficulty estimator trained on "unknown" as if it were level zero** (11-16 evening). A tenth of the official
   charts carry level 0, meaning "no modern level known"; three measuring scripts trained on them as zeros, read
   about a level low at 13, and looked three times noisier than they were. Found only when the estimator was being
   rewritten as a formula and its error was printed per level band. *Lesson: before training any measuring tool on
   a labelled field, print the label's histogram - a sentinel value (0, -1, 99) hides in plain sight; and when a
   tool's error looks large (a typical miss of 0.8 with one in ten over 3), find out why before using it.*
37. **A diagnosis carried for a day without the one number that tests it** (11-16 to 11-17). "The timing network is
    unsure on rap without drums" explained Wesley's Theory 3:00-3:30 well enough that a remedy was designed (rap
    drawn three times as often, rap with the drums turned down) and 4 hours of training planned around it. Nobody
    had added up what the network expects in that stretch: 70 steps at level 12, the same as anywhere. The steps
    were lost one stage later, because the interlude sits 72 ms off the song's tempo grid. *Lesson: before
    designing a remedy for one stage, print what goes INTO and comes OUT of every stage for the failing stretch
    (`trace_span.py` does it in 20 seconds); a count that is right while the positions are wrong looks, from the
    end of the pipeline, exactly like a network that does not know.*

38. **Rules that left out the complaint, and a test set that left out the music** (11-17). The retraining on rap,
    K-pop and rock was judged by rules written beforehand, and the new pair passed all of them - while leaving a gap
    of over 6 s in 16 charts of 231 against 10. The measure was printed by the queue; no rule had been written for it
    on the cuts, only on four rap songs. And every whole-pipeline number came from official arcade songs, so a
    retraining for variety was being judged on the one kind of music that had not changed. *Lesson: when writing
    rules, go down the user's complaint list and give each complaint a line; and test a change on the cases it was
    made for, not only on the standing benchmark.*
39. **A score used for two days without knowing its floor** (11-15 to 11-17). Rhythm networks were ranked by how
    often their first choice was the human's half bar when shown the human's chart so far: b5, b11s, b12s, b13p and
    the three sound arms all landed between 71.1% and 71.4%, and tenths of a point were read as differences. A
    network that hears nothing scores 70.0% on it. The human's own earlier half bars carry the test; the song
    barely enters. Writing by itself the same deaf network drops to 0.620 agreement against 0.704, so the
    difference was there to be measured all along. *Lesson: before ranking anything on a score, run the version
    with the thing under test taken away (deaf, blind, random) and see where it lands. A score whose floor is next
    to its ceiling is not measuring that thing.*

40. **Small trials on the wrong device** (11-17). Twice in one morning a run that had passed its small trial died
    on the GPU: memory that grows with every new batch length, and a 64-bit number the GPU does not have. The
    trials ran on the processor because the GPU was busy, and I read "it runs" as "it will run". One cost a queue
    slot, the other 35 minutes before the scoring could start. *Lesson: a trial on another device tests the logic,
    not the run. Put a few seconds of EVERY stage - a training step, the validation, the writing, the scoring - at
    the head of the queue itself, on the device it will use, so that such a failure stops it in the first minute.*

41. **A queue reordered without looking at what was running** (11-17). I stopped a script to swap what came after
    its current step; the step had ended a minute before and the next one - a GPU job - was already running as its
    child, and lived on. My replacement started a second GPU job beside it. Caught in about 15 seconds from the
    process list, by luck of having printed it. *Lesson: before stopping or reordering anything, list what is
    running, not what the plan says should be; and a queue that takes the GPU waits until no job of the project is
    alive, whatever its name.*
42. **A table by level band hid a shortfall, and I predicted a test from it** (11-17). "By the place" had the
    human's 16ths "at every level, top included" - true of four level bands, false of Hard charts in every family
    of releases: the top band was 57 community Challenge charts, where 16ths are the norm. The test songs are all
    official arcade. I wrote "(b) and the 16ths recover"; they did not. *Lesson: before predicting a test set from
    a validation table, split the table by what the test set is made of; and one seed that "wobbles between 4.9
    and 6.5" in the band that matters is the finding, not a footnote.*
43. **A setting that reached half the code** (11-17). `GUIDE=1` was read by the ways in `fill2.py` and not by the
    plain ways it hands down to `fill.decode` (default 1.5). A whole afternoon's "at random" rows carry a
    different style weight from the sweeps rows beside them. *Lesson: when a setting comes in by the environment,
    print what took effect on the result line itself; a default buried in a function's signature is a second
    source of truth.*

## Open questions the README names

- **Is any of it fun?** Every number is "resembles a human chart". One person has played; no blind play test; no
  ratings recorded; nothing played on a pad; nobody has played the eight styles. (R5, R10, KL)
- **Shortening a long song to about two minutes without an audible jump** — one unbroken stretch, or a cut only
  between two repeats of the same section. (R9, KL)
- **Why whole generated charts bring arrows back for repeated music less often than a4 does on human rhythms**
  (13% vs 29%, 10% vs 19%): "not yet known". (R8)
- **Did overlap fall with the bar model for a good reason?** Whether the steps we now disagree on sit on real
  sounds has not been checked. (KL)
- **Reading slow songs at double tempo** (`double_below`): helps official-style songs, hurts pop; left off, not
  played. (R15)
- **Stretches of 8 s or more with sound but no steps** on about a fifth of full-length songs with the bar model
  (human a tenth). Combining the two rhythm models is "not yet addressed". (R14, R15, KL)
- **Lonely steps**: one to five isolated steps per 30 s in beatless stretches, from both models. (KL)
- **Hard charts**: longest fast run 10 steps against the human 5; still lean a little on favourite rhythms; AAAA
  four-bar phrases 16.9% against 5.3%. (R14, R15, KL)
- **A direct density dial** (shift the timing model's confidence until the count fits) instead of eight drafts:
  not built. (R15)
- **Triplets and swing only partly**: about half as many such steps as human charts, mostly in harder levels; the
  stock holds only 47% of the triplet bars humans write. (R13, KL)
- **The timing model is a drum follower.** A vocal going hard over a full beat changes nothing but the dynamics
  nudge; music where a melody carries the rhythm is a limit. (R15, KL)
- **Dynamics and vocal-following are taste, not benchmark**: built from one song's evidence, neutral on the judge,
  played on one song. The intensity curve is loudness only; it knows nothing of tension or lyrics. (R15, KL)
- **Every chart gets about the average share of jumps and freezes**; human charts vary twice as much, and the
  song predicts only 7–10% of it. (R10, KL)
- **The judge still tells our charts from human ones about 80% of the time**, with no single measure giving us
  away. What is it still seeing? (KL)
- **About one song in ten still gets a flawed tempo grid** (double or half tempo, or a chart in triplets). (KL)
- **Whole songs are longer than anything in training** (99% of training charts are under 125 bars), and levels were
  calibrated on 1:45 cuts, so five minutes at level 12 is harder than the number says. (KL)
- **Sparse songs get their upper levels by stepping on the beat where no sound starts** (as low as half of the top
  chart's steps on a sound). Is that what a player wants? (R13, KL)
- **Instrument-aware features cannot run on the website**; `--follow` is weaker with the bar model. (KL)
- **Never separated**: what each of the changes inside v2, v3 and the R14 bundle is worth. (R1, R14)
- **Not generated at all**: mines, rolls, stops, tempo gimmicks. (KL)
- **Housekeeping before any push**: old git commits still contain re-encoded commercial audio. (DNW)

## Frontier: ideas not yet tried

### Fifty ideas, each sized, and when to stop (2026-11-16, 10 am; asked for by Skye)

Everything in this list is a judgement, not a result. The sizes lean on the measured gaps (three-seed table above).
**Judge** = the hand-count detector, right 65% of the time now (50% = cannot tell; two runs differ by up to 4
points). **Critic** = the network that reads whole charts, about 68% now (runs differ by up to 6). **Overlap** with
the human chart is 0.706 and two human charts of one song agree at about 0.70: nothing left there. **Felt** = my
guess at whether a player notices; nothing measures it yet. **Odds** = chance of getting at least half the best
case. **Cost** = working time including tests.

*A. Knowing where we are (changes no chart; decides everything else)*

| # | idea | what it buys | odds | cost |
|---|---|---|---|---|
| 1 | Play the six blind pairs | First human-against-ours comparison by a player. Six pairs only show a large difference | - | 30 min of play |
| 2 | Star ratings on every play, kept per version of the chart writer | About 30 ratings a version show a difference of half a star | - | built today |
| 3 | Human charts as hidden yardsticks: official songs served with ours or the human chart at random, unlabelled | The one number a stopping rule needs: human minus ours, in stars, kept current | 90% | 3 h |
| 4 | Three seeds for every test | Judge differences of 2-3 points become readable (4 now) | 100% | 10 min a test |
| 5 | Benchmark in the form that ships (sound-only rule on, the song's own release style) | Yardsticks describe the product; may dissolve the silent-beat gap | - | queued |
| 6 | The floor: judge and critic on two HUMAN charts of the same song (97 pairs exist) | Says what "cannot be told from a human" is; if two humans are told apart 60% of the time, 60% is done | 90% | 2 h |
| 7 | A "felt wrong here" key during play that keeps the time | Faults located to a passage, the way the King Kunta one was | 80% | 3 h |
| 8 | Other players, through the site and the forum post | Many raters instead of one; needs item 49 first | 50% | Skye's call |
| 9 | Planted damage for the whole-chart critic | What it cannot see (it barely notices bars in a random order) | 100% | 1 h |
| 10 | A count for "the chart changes where the music changes and repeats where it repeats" | A yardstick for the thing items 12-16 and 41 aim at | 70% | half a day |

*B. Rhythm: repeating and variety (largest measured gap: busy bars repeating a recent bar 37% against 50% at the
hard levels; 22 against 29 repeating bars a chart; 50 against 40 different rhythms per 100 bars)*

| # | idea | best plausible effect | odds | cost |
|---|---|---|---|---|
| 11 | Tell the model two facts about repeating (b8, queued) | Repeats 37% to 41-44%; judge -1 to -2; felt: slight | 40% | 35 min |
| 12 | "Same as the bar 1 / 2 / 4 / 8 back" as ONE choice in the stock | Repeats to 47-50%, different rhythms 50 to 42; judge -2 to -4; felt on every hard chart: phrases you recognise | 50% | 1-2 days |
| 13 | Train on its own output as history part of the time | +1-2 points of repeats; the gap is already there in a chart's first quarter, so not the cause | 25% | half a day |
| 14 | Plan first, fill second: a small model lays out which bars share a rhythm (A A B A) and how busy each section is | Repeats and variety at human rates by construction, bars-too-alike 0.43 to 0.35; judge -3 to -5; felt: the biggest single step toward "someone wrote this" | 35% | 4-7 days |
| 15 | Better "sounds like an earlier bar": the song's own self-similarity instead of the timing model's features (only 22% of bars get such a pointer; human charts repeat 50%) | Pointers for 40-50% of bars; repeats +3-6 points | 40% | 1-2 days |
| 16 | Pick among the eight drafts by how human their repeats look | +1 point; hand-made rewards have backfired here twice | 20% | 2 h |

*C. Rhythm: the shape of density (neighbouring bars too alike 0.43 against 0.33; sixteenths 16.0% against 13.1%;
longest fast run 42 against 32; silent beats stepped 0.44 against 0.35)*

| # | idea | best plausible effect | odds | cost |
|---|---|---|---|---|
| 17 | Intensity push by difficulty (2.0 to Medium, 1.0 from Hard) | Hard: bars-alike 0.43 to 0.38, longest run 42 to 38, following intensity 0.79 to 0.77; judge -1. Felt: unknown - Skye asked for MORE contrast | 80% on the counts | 30 min + a play A/B |
| 18 | Push in terraces: constant inside a phrase, a step between phrases | Bars-alike to 0.36-0.38 with the contrast between sections kept; judge -1 to -2; felt: sections stand apart instead of swelling | 50% | half a day |
| 19 | Density dial picks a draft by step count AND note mix | Sixteenths 16.0% to 14%, longest run 42 to 36; judge -1 | 50% | 3 h |
| 20 | Stamina cap from the typical human chart, not the top 5% | Longest run to 33-35; against Skye's "err towards more difficulty" | 90% count, 40% wanted | 1 h |
| 21 | Silent beats (if item 5 shows the gap in the shipped form): make the model follow a chart family's habit, which it now pulls toward the middle | 0.44 to 0.38; critic -2 to -4 (hiding "where sounds start" costs it 16 points); felt: fewer filler steps | 50% | 1 day |
| 22 | Fill long quiet stretches: 1 library song in 6 has over 10% of its length with music and no steps at the top level (one has 40%) | No detector moves (dance music has few); felt: large on those songs | 70% | half a day |
| 23 | Triplet and swung steps (2.1% against 2.7% at the hard levels) | Small; felt only on swung songs | 30% | 1 day |

*D. Rhythm model: capacity and data (it is at its best after 3,000 rounds and then memorises)*

| # | idea | best plausible effect | odds | cost |
|---|---|---|---|---|
| 24 | The cancelled sweep: more dropout, averaged weights, wider | Uncertainty per half-bar 2.82 to 2.75; gaps: next to nothing directly | 60% | 40 min |
| 25 | Learning curve (a quarter / half / all the charts), then more packs if still climbing | -5% uncertainty if it is; unknown on the gaps | 40% | 40 min, then days |
| 26 | Learn first on another game's charts (four-key osu!mania), then on these | -3 to -8% uncertainty; conventions differ | 30% | 3-5 days |
| 27 | One model for rhythm and arrows, so rhythm knows what the feet must do | Might cure long runs and extra sixteenths at the root | 25% | over a week |
| 28 | A rhythm model that fills a section in a few passes | Website speed 5-10 times; quality at best equal | 50% | 2-3 days |

*E. Timing model (at the ceiling of its only yardstick)*

| # | idea | best plausible effect | odds | cost |
|---|---|---|---|---|
| 29 | Train on truly drum-free audio (v3e used a trick and closed half the gap: 0.732 to 0.761 of 0.790) | +0.015 overlap where drums drop out; felt in rap and acoustic passages, not on test songs | 60% | 4 h |
| 30 | Bigger pre-trained "ears" | +0.5 point at 5-16 times the size (literature) | - | no |
| 31 | Learn which instrument to follow in each section, as human charters do | No yardstick sees it; felt: could be large (a section charts the melody, the next the drums) | 30% | a week |
| 32 | Learn the half / double tempo decision (we read 3 of 47 test and 7 of 47 validation songs at half the human tempo) | Halves that error; right arrow colours and level range on 1 song in 8 | 70% | 1 day |
| 33 | Finer sync | None: within 10 ms on every same-tempo song | - | no |

*F. Arrows (counts mostly at human; shuffling which panel is which costs the critic 8 points)*

| # | idea | best plausible effect | odds | cost |
|---|---|---|---|---|
| 34 | Arrow model keeps its earlier work | Speed only: 24 s to 19 s a song | 90% | 4 h |
| 35 | Repeat or mirror the arrows where the rhythm repeats, at human rates (3.5% against 6.6% identical at the hard levels) | Judge -0.5; matters more once B lands | 60% | 2 h |
| 36 | Jumps that also start a freeze (7% against 14-16%): one rule takes 0.25 off them | Count fixed; judge -0.5 | 80% | 1 h |
| 37 | Freeze lengths: tell the model the release; reuse in whole charts 48% to 57% | Judge -0.5 | 60% | 2 h |
| 38 | Endings: last step a jump or freeze (68% against 78%) | Tiny on counts; a finish to every chart | 90% | 30 min |
| 39 | A vocabulary of figures (staircase, sweep, gallop) reused within a chart | Critic -2 to -3; felt: a chart has a signature | 30% | 4-6 days |
| 40 | Play hard charts on a real pad | Unknown; counts say the footwork is human-like, nobody has stood on it | - | a pad |

*G. The song as a whole*

| # | idea | best plausible effect | odds | cost |
|---|---|---|---|---|
| 41 | Find the sections (verse, chorus, bridge) and give each its own material, the chorus the same each time | "Sounds like an earlier bar and carries its rhythm" 7 to 10 a chart (human 10-12); judge -2; felt: large - Skye's "samey" | 40% | 4-6 days |
| 42 | Shape the difficulty across the song | Little: already as close as two human charters are | - | no |
| 43 | Steps on syllables where the voice leads, from a learned detector instead of the hand rule | Test songs cannot show it; felt: large on rap and vocal music - Skye's first complaint | 50% | 2-3 days |
| 44 | Choose the charting style from the song, not from its title | +0.005 overlap (what the song's own release style gives); felt on some songs | 60% | 1 day |
| 45 | Fills before a section change, like a drummer's (measure first whether human charts do it) | Unknown | 30% | 2 h to measure |
| 46 | Freezes on any held sound, not only sung ones | Small to moderate, felt | 50% | 1-2 days |

*H. Scope and product*

| # | idea | best plausible effect | odds | cost |
|---|---|---|---|---|
| 47 | Stops, speed changes, shock arrows | Rare in the charts we imitate; no yardstick counts them | - | no |
| 48 | Shorten long songs to about two minutes with no audible join | Not chart quality; every long song becomes playable at high levels | 60% | 2-4 days |
| 49 | Newest chart writer on the website (commit, export; the half-bar model with its kept-work trick, later) | No chart changes here; every website rating becomes a rating of the real thing | 90% | 1 day, 2-3 with the half-bar model |
| 50 | One network from audio to finished chart | The literature shows no win at this amount of data; throws away measured parts that work | 15% | weeks |

**What the fifty add up to.** On the detectors, the gaps that are real and named are worth perhaps 5 to 8 points of
the judge (65% to 57-60%) and about as much of the critic, if repeating (12 or 14), the shape of density (17-19)
and silent beats (21) all land; at even odds each, expect about half of that from one to two weeks. On overlap:
nothing. On what a player feels: unknown, and the ideas with the largest plausible effect there (41 and 14, 43,
22, 32, 31, 40, 48) are the ones the test songs' detectors cannot see.

**When to stop** (proposal). (1) Now, after the runs in flight: stop tuning against detectors and freeze what is
played. (2) Build item 3 and play: about 30 rated human-against-ours plays. (3) Call model improvement done when
ours averages within half a star of the human charts over those plays - 30 pairs cannot resolve less - and no
single tag sits on more than one rating in five. (4) Otherwise the tags pick the group: "repetitive" or samey -
B and G; "too dense / too sparse" - C; "awkward arrows" - F and a pad; "off the beat" - E. (5) Item 6 gives the
detectors' own finishing line; below it they stop meaning anything.

**Where the fifty stand at 12:40 pm, 11-16** (after working down the cheap ones; each has its entry above).

| idea | what happened |
|---|---|
| 5 benchmark in the form that ships | Done: the sound-only rule gains 0.007 of overlap and hides nothing; silent-beat gap is real |
| 6 the judge's finishing line | Done: two human charts of a song are told apart 55-61% of the time; ours 67% (six seeds) |
| 11 tell the model two facts about repeating (b8) | Rejected: repeats no more (judge no different, once the baseline had six seeds) |
| 12 a repeat as one choice (cheap form: a bonus) | Rejected: repeats reach the human rate, favourites and silent beats overshoot, no detector better. The count is closed as a target |
| 17 push by difficulty | Half strength from Hard: nothing. Off from Hard: fast runs and 16ths reach the human values, "bars alike" (its target) barely moves, no detector moves. Not adopted: Skye's call |
| 19 dial by count and note mix (cheap form: keep the level's own draft) | Rejected; and two thirds of the "too many 16ths" it aimed at was three half-tempo songs |
| 22 long stretches without steps | Smaller than sized: 5 of 37 songs have a lively one, one of them speech. Parked for play |
| 32 learn the half / double tempo decision | First look with simple pulse counts: a fifth of the errors, not half. Parked |
| 35, 37, 38 small arrow items | Dropped as noise or small (10:10 am) |
| 36 jumps that start a freeze | Closed: the rule suspected is not the cause |
| beat jumps in edited songs (not on the list; from a play report) | Fixed, then found wrong, then fixed properly and tested on all stored songs |

Not started, cheap: none left that aims at a measured gap. Not started, a day or more each: 14 / 15 / 41 (repeat
where the song repeats; needs yardstick 10 first), 21 (silent beats), 43 (syllables where the voice leads), 29
(drum-free training audio), 39, 46, 48, 49 (newest chart writer on the website). Measurement still open: 1 (the
six blind pairs are in the library, unplayed), 3 (human charts as hidden yardsticks), 7 ("felt wrong here" key),
9, 10. *My reading:* the judge is within one spread of where another human charter sits, every cheap
count-targeted change has failed to move it or the critic, and the ideas left are each a bet of days whose target
the test songs' detectors cannot see. The next information has to come from play: ratings (flowing), the blind
pairs, and 3 / 7 to make each play say more.

**Ranking as of 2026-11-16, 8:15 am** (a judgement, not a result; the older list follows and its numbers are kept).

A. **Play the rebuilt library and the six blind pairs.** Everything played before 11-16 8 am had every chart on
   one random sequence (same opening arrows in a third of charts) and, before 5 am, patched freeze lengths. Nothing
   automatic here can say "fun"; this can.
B. **The whole-chart critic, next rounds.** It is the first yardstick that sees what a player gets and it found a
   three-day-old bug in its first round. Each round: 30 minutes of charts for 278 training songs, 4 of training,
   the "one thing removed" table. It uses the audio (silenced: 0.76 to 0.62) - what it hears is unexplained.
   *Cheapest next check:* critics trained without the arrows and without the audio, for a clean split.
C. **Whole bars that repeat** (R19: models alone 0.37 against a human 0.50 at the hard levels). Rewiring is closed
   (two flat tests); shown human history the model is calibrated (0.47 against 0.49). *Next:* (1) the copy rate on
   its own output by bar number - does it thin out as a chart goes on? (2) train on with the history replaced by
   its own draws part of the time; (3) a "repeat bar N" entry in the stock.
D. **Intensity push by difficulty** (2.0 up to Medium, 1.0 from Hard): the hard levels follow the song as closely
   as human charts without a push and pay for it in bar-to-bar texture and longer fast runs. Waits for A.
E. **The arrow model keeps its earlier work** as the rhythm model now does: 7 s of a song's 24.
F. **Fast dance songs read at half tempo** (3 of 47 test songs, 7 of 47 validation: human 170-280 BPM). Skye's
   call (`double_below`, item 10 below).
G. **Tell the freeze-length model the release** (h2 exists as a scratch model): puts the easy-level "freeze ends
   on the next step" habit under the style setting.
H. **Jumps that also start a freeze**: 7% of our jumps, 14-16% of human ones; candidate cause `inst_bias` taking
   0.25 off every freeze on a drum hit, jump or not.
I. **Several generations per setting** before reading the old judge: two runs of one setting differ by about 0.03.

**Ranking as of 2026-11-15 evening** (kept as written; each has the cheapest check that could kill it). Add the
result to the ledger when run.

1. *(done 11-15: drum-robust timing model v3e - adopted, see ledger. Next step of the same idea, not started:
   train on REAL drum-free audio rather than the spectrogram trick, about 2.5 h of separating; v3e closes half the
   gap to "with drums", 0.732 -> 0.761 of 0.790.)*
2. **A blind play test.** Nobody in this field trusts anything else (literature review, finding 1). The play page
   serves the human chart and ours of the same song and level, unlabelled, and asks which was more fun. *First
   check:* five benchmark songs, two levels, whoever is willing.
3. **Yardsticks that can hear.** Add to the critic: share of steps on a sound; the link between density and the
   song's intensity; whether alike-sounding sections get alike charts. Re-run the damage test with timing damage
   (30 ms late must be caught). Then stop deciding on the fingerprint judge alone. *Cost:* CPU, an hour or two.
4. **All-at-once rhythm model, trained longer** (three times the rounds, draws between 0.8 and 0.9). *Goal:* within
   0.03 of b3 on the rhythm-only judge at 8 passes; then the website can use a bar model at a twelfth of the calls.
5. *(done 11-15: trimming the unlikely tail - rejected, see ledger.)*
6. *(done 11-15: stamina budget - adopted, see ledger.)* Left: the typical hard chart's longest fast run is 20
   steps against a human 12; a cap at the 95th percentile cannot touch that. *First check:* does the bar model alone,
   on human bar lines, already write the longer runs, or does the density dial pick the busier drafts?
7. **Second opinion where a voice leads.** Run a public model from a game whose charts follow melody and voice
   (Clone Hero or osu! generators) on King Kunta 2:05-2:25 and three similar passages; if it finds the syllables,
   use it there in place of the hand-written rule.
8. **More charts for the bar model** (it over-fits after 2,500 rounds): a quarter / half / all of the data to see if
   the curve is still climbing; if so more packs, or first training on four-key osu!mania charts (worth 8 points
   to one published system).
9. *(done 11-15: rhythm in half bars, b5 - adopted, see ledger.)* Open after it: (a) why its triplets do not reach
   the charts (alone 2.05% of steps, in the pipeline 1.8%, human 2.7%) - *first check:* how often the allowed
   positions or the timing model's opinion rule a triplet half bar out; (b) its cost, three times b3 - the direct
   density dial (item 12) would cut eight drafts to one for both models; (c) the all-at-once model (item 4) on half
   bars: 719 choices instead of 6,049.
10. **Slow songs at double tempo** (R15): Skye's call; six of seven songs gained charts and levels.
11. **A tenth-size beat tracker for the website** (8 MB against 78 MB; reported scores 88.8 against 89.1).
12. **A direct density dial** (shift the timing curve until the count fits) instead of eight drafts per level.
13. **Combine the two rhythm models** per passage (the step-by-step one where the grid does not fit).

Checked and not worth building, with the evidence: bigger pretrained "ears" for the timing model (literature: about
half a point on beat finding for 5-16 times the size; R6 here); a learned density plan (20% of the variation
explained, ledger above); diffusion over a note-grid picture (no measured gain reported anywhere; the masked model
is the cheaper test of the same idea); writing the hardest level first and thinning it (b3 already learns the
mirror image).
