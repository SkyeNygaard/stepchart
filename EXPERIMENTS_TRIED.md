# What has been tried

A catalogue of the experiments in `NOTEBOOK.md`, compiled on 2026-11-17 by a helper that read the whole notebook and
the README. Line numbers refer to `NOTEBOOK.md` as of commit `6277037`; entries added later that day sit after line
3250 and shift what follows. Everything was measured in this project unless marked otherwise. Where the helper could
not confirm something, it says so.

Three terms used throughout:

- **Overlap / agreement**: how closely our steps match the human chart of the same song (1.0 = a copy; two human
  charters agree at about 0.70).
- **Judge**: a small program trained on counted properties to tell our charts from human ones (0.5 = cannot tell;
  lower is better). It measures whether a chart looks like a charter's, not whether it fits the song.
- **Critic**: the same idea as a small network.

## 1. By stage

**Tempo grid**
- To 11-14: steady-tempo fit, grid slid up to 40 ms onto the sound, tempo doubled below 80 beats a minute, a steady
  grid searched for "wandering" songs. Same tempo as the human on 91% of 117 test songs; beat lines within 10 ms
  75% to 95%. Adopted (L142-150). Doubling below 105: open (L151).
- 11-16 mid-song beat-jump fix: the first version made the fit worse (0.70 to 0.67 on 48 songs); the second was
  adopted (0.64 to 0.84 on 20) (L977-1015).
- 11-16 learned half/double-tempo choice: 94.8% to 95.9% right. Parked (L1228-1249).
- 11-16 small beat tracker (8.5 MB): test songs at the human tempo 50 to 53 of 54. Adopted (L1599-1630, 1695-1715).
- 11-17 a grid that follows a shifted stretch: 51 songs better, 51 worse of 4,441. Rejected (L2760-2779).
- 11-17 finding: about 9% of 5-second windows in 17 full songs sit off our single grid; there we write 3.6 of 12.7
  expected steps, human charters 91-94% of their usual rate. Open (L2590, L2802-2824).

**Timing network**
- 11-12: loudness baseline 0.52, Dance Dance Convolution 0.59, v1 0.75, v2 0.76 (L159-162).
- 11-13 v3 (told the level and the game release; pop data): 0.775 / 0.781 / 0.776. Adopted (L163-164).
- About nine rejected add-ons: true-density input, cut-off schemes, model averaging, alike-bar voting, a 41 / 82 s
  listening window, quality-weighted retraining, five richer sound descriptions, vocal-only input (L165-175,
  L181-191).
- 11-15 v3e (drums turned down in half the examples): with drums truly removed 0.732 to 0.761; with drums 0.790.
  Adopted (L369, L383).
- 11-16 v4 (about a tenth of the compute): pipeline overlap 0.704 against a pass line of 0.706. A narrow miss; v3e
  stays. Open (L1866-1882, L2044-2051).
- 11-17 v3f (4,265 more rap / K-pop / rock songs): no gain. Shelved (L2861-2864).

**Rhythm**
- 11-13 step-by-step chooser, refitted on its own output: pipeline 0.737 to 0.769. Adopted, kept as the alternative
  (L197-201). It is what the public site runs.
- 11-14 nine hand rules on it (three tidy passes, opposite-leaning neighbours, two section moods, three
  chance-based): all rejected (L204-212).
- 11-14 b1 (a whole bar chosen from a stock of human rhythms): judge 0.905 to 0.844, overlap 0.769 to 0.711. b2 (48
  positions a bar); eight style codes adopted (L214-223).
- 11-14/15 four hand-made links between levels: rejected. b3 (learned, shown the easier chart): adopted (L217-220,
  L237-238).
- 11-15 draw sharpness (3 variants) and tail trimming (5): rejected (L362, L374).
- 11-15 b5 (two half-bar choices from 719): rhythm-only judge 0.697 to 0.630. Adopted (L381, L387). Stamina budget
  adopted (L386).
- 11-16 loudness push 1.0 to 2.0 adopted (L396); later set back to 1.0, not yet in the settings file (L2450-2481).
- 11-16 rejected or not adopted: b6 instrument curves (L501-504), b7 (L692-700), b8 told repeat facts (L1477-1510),
  a repeat bonus (L1261-1289), b9 told the step count (L1335-1399), b10a / b10ad loudness input and drums-down copies
  (L2200-2231).
- 11-16 adopted: four drafts instead of eight (L1792-1799); b11s, the sounds-alike pointer (L2340).
- 11-17: b12s (wider data) shelved (L2861-2864); b13p (planted off-grid stretches) overlap 0.719 to 0.706, not
  adopted (L3068-3106); sound inputs s_base / s_plus / s_only / s_blind (the "hears nothing" floor); the merged pilot
  f1s (running as this was written).

**Arrows**
- a1 to a4: exact match 57.7% to 60.2%. a4 (sees the arrows of the last alike-sounding bar) adopted (L251-257).
- 11-14: mirror rule adopted; exact echo adopted, then switched off; picking among 2-3 arrow drafts rejected
  (L268-277).
- 11-15/16: arrow draw sharpness rejected (L363); a share of jumps and freezes per chart adopted (L505-517);
  same-panel dial removed (L566-578); look-back 96 to 192 steps adopted (L1840-1893).

**Freeze lengths**
- A sharper draw (L385), then re-weighting (L399-401), then h1, a separate network trained on 416,685 human
  freezes: adopted (L476-553). h2 (told the release): unused (L579-587).

**Data**
- 7,045 songs / 25,323 charts, split by song (README L119-135).
- 11-16/17: 118 more fan packs, 11,699 songs; 225 retitled copies of held-out songs caught (L2482-2495).
- Stamina packs teach long-song structure at the hardest level only (L2018-2019).
- Long-song cropping: adopted, then switched off after listening (L288-292).
- Rule audit, 11-17: 73 hand rules catalogued, 13 switched off in turn (L2972-3002, L3166-3201).

## 2. Anything not strictly left to right, or about whole-song structure

- **All-at-once fill-in model** (`runs/b4m`, `mask_bars.py`, L364). Built and trained once: 3,000 rounds, 7 minutes,
  whole bars, b3's size and inputs, measured alone on 781 validation charts.
  - Rhythm-only judge: b3 0.718; all-at-once 0.904 at 4 passes, 0.894 at 8, 0.875 at 16.
  - With a cooler draw at 8 passes: judge 0.794, agreement with the human rhythm 0.751 (b3 0.726).
  - It repeated too little (a bar the same as the one before 0.22, human 0.33) and was still improving when stopped.
  - Notebook verdict: "Open. Train longer." The README lists it as dropped. The two disagree.
  - Never trained longer, never run in the whole pipeline, never on half bars.
- **Diffusion on a note grid.** Not built. Set aside from reading only: "no measured gain reported anywhere; the
  masked model is the cheaper test of the same idea" (L3738-3739).
- **Look-ahead.** b5 sees this half bar and the next. A model seeing four more was planned (L437-440); no result was
  found and it is unclear whether it ran.
- **Plans.**
  - Learned density plan: a prediction test only. The audio explains 16-20% of where human charters get busy.
    Rejected: "four fifths is the charter's choice" (L370).
  - b9 (told the step count): the model treats the number as a hint. Not adopted (L1367, L1394-1395).
  - b11p (told its busiest-8-seconds target): telling the network its target did not steer it (L2367).
  - "Plan first, fill second" and section finding: not started (L3571, L3624, L3669).
- **Easier chart as input.** b3 adopted. Fed its own easier chart instead of the human's, a level loses agreement,
  0.732 to 0.711 (L519-528). Training on its own output (b7): no worse, not shown better (L699).
- **Sounds-alike pointer.** Helped arrows (a4). b11s: bars written exactly as the earlier bar that sounds most alike
  rose from 49 / 35 / 23 / 23% to 62 / 54 / 50 / 41% by level band; human 70 / 73 / 63 / 57%. Adopted (L2163-2164,
  L2340-2351). Before b11s this was the largest gap any yardstick had shown.
- **A critic picking among drafts.** Alone, the favourite of 8 raised agreement 0.709 to 0.725-0.732 (L395). In the
  pipeline: a wash, not adopted (L397). Steering every four bars made charts more typical than human (L395).
- **Left-to-right weaknesses measured.**
  - The chooser's own small mistakes fed back and compounded (L198).
  - One early rounding flip changes every later draw (L1901-1902).
  - A chart's repeat gap is all there in its first quarter (L797-810).
  - A rhythm network that hears nothing scores 70.0% against 71.4% when shown the human's chart so far, but 0.620
    against 0.704 when writing alone (L3241-3242).
- **One network from audio to chart**: from reading only, "no win at this amount of data" (L3638).

## 3. Literature already reviewed

- In the notebook: Dance Dance Convolution (2017) as a baseline; beat trackers ("nothing found that is small,
  released and better", L1578-1597); a review of training against critics (L390): training a generator against a
  critic loses to ordinary training; a critic learns its own generator's habits; choosing among 8 drafts is too
  weak; all-at-once models in translation needed a step-by-step teacher.
- In `research/`: `models_and_methods.md` names MaskGIT, D3PM, MDLM, SEDD, MAGNeT, VampNet, Mapperatorinator,
  osu-dreamer, MuG Diffusion and Presto!, and concludes that no published side-by-side of diffusion against
  one-at-a-time exists for charts and that fill-in-the-blanks is the only family that both fits the browser and
  adds editing. `lit_chart_generation.md`: beat-aligned audio is the most repeated win; following a song over
  minutes is the least solved part.
- Recorded and not acted on: train the all-at-once model longer (L3714); pre-train on osu!mania charts
  (L3723-3725); a second-opinion model where a voice leads (L3720-3722); fine-tune the small beat tracker
  (L1628-1629); a critic trained on human-against-human pairs (L1206); a blind play test (L3708).

## 4. How charts are judged

| Measure | Human reference | Ours | Lines |
|---|---|---|---|
| Overlap with the human chart | two humans about 0.70 | 0.706-0.716 | L102-105 |
| Old judge | two humans told apart 55-61% | 67% | L3658 |
| Damage judge ("looks damaged") | 0.18 | 0.25 | L366 |
| Steps on a sound start | 94.2% | 92.9% | L372, L379 |
| Step density following the song's intensity | +0.77 | +0.72 | L372, L379 |
| Referee critic, never shown our charts | 0.5 = cannot tell | 0.57-0.60 | L111-119 |
| Whole-chart critic | no floor measured | about 0.61-0.69 | L1203-1204 |
| Bar rhythm equal to its sound-alike's | 70 / 73 / 63 / 57% | 62 / 54 / 50 / 41% | L2163, L2340-2351 |
| Stray steps per 100 | 0.87 | 0.96-1.36 | L1999-2001 |
| Charts with a rest over 10 s | 0% | 0.9-2.2% | L1999-2001 |

Also in use: counted properties (human 16th notes 13.0%, four favourite rhythms 47.0%, 40.6 different rhythms per
100 bars; L1151-1161), a difficulty estimator (typical miss 0.51 levels; L2422), writing-alone agreement (the
standard for rhythm networks since 11-17), an identity run before each queue.

**The 39 recorded measuring mistakes** (L3306-3496), one line each:
1. Bar lines miscounted on our side only.
2. Tuned and judged on the same 30 songs.
3. Judge compared across different measure sets.
4. Half-tempo songs faked long runs.
5. Intensity shaping applied before a chart's start and end were fixed.
6. A duplicate check dropped 140 real songs.
7. A check that could not fail.
8. A test that saw the answer over-promised.
9. An over-fitted add-on read as a result.
10. An average hid runaway charts.
11. A level label depended on stray steps.
12. Settings picked by eye.
13. A setting that won alone lost in the pipeline.
14. Bundled changes never separated.
15. A scare from thirty songs.
16. Adopted against a pre-set rule.
17. A rule fired on the wrong songs.
18. Overlap read past its ceiling.
19. The judge used as a quality score; it rates random arrows as human.
20. A timing-curve sum counted each step 1.5 times.
21. Runs died on missing beat files.
22. Training continued with the wrong level scale.
23. The computer slept mid-run.
24. An old model's numbers printed under the new name.
25. A stand-in used in training, then used to test.
26. A "contrast" drop misread as flatter charts.
27. Freezes called repaired against the critic they were tuned on.
28. A dial tuned on a symptom.
29. A 56-chart human reference for a habit that varies by release.
30. Critics pointed at a harness, not the shipped path.
31. Rules written against a wobble that was too small.
32. Speed work by guessing.
33. A trial switch changed the baseline.
34. A fix checked for false alarms, not for benefit.
35. A three-draw baseline reused everywhere.
36. "Unknown level" trained as level zero.
37. A diagnosis carried a day without its one test.
38. Rules omitted the complaint; the test set omitted the music.
39. A score whose floor (70.0%) sat next to its ceiling (71.4%).

## 5. Open questions and ideas not yet tried

- README-named (L3498-3535): is any of it fun; why whole charts bring arrows back less often than the arrow model
  does alone; stretches with sound but no steps; lonely steps; long fast runs at hard levels; triplets only partly;
  the timing model as "a drum follower"; whole songs longer than anything in training.
- Not started, a day or more each (L3669-3672): repeat where the song repeats; silent beats; syllables where the
  voice leads; drum-free training audio.
- Later: charts that feel 15 or more carry fast runs about twice a human's (L2479-2480); off-grid stretches, a
  choice left to Skye (L2624-2626).

## 6. Skye's complaints, as recorded

- The ten-song play report (L2139-2142): inconsistent difficulty; weirdness in which difficulties are available;
  processing speed; freezes not feeling timed correctly; missing a cool thing where a new music line is added;
  weird false positives of notes; inconsistent behaviour on similar music sections; no notes for a long time; no
  notes on some music things.
- Elsewhere: wants more contrast with the song (L660); a chart switched partway to always being on the off beat
  (L977-979); arrows over a silent intro and none while rapping (L1953-1954); rests not consistently ending on solid
  notes, and a 13 varying from impossible to not that hard (L2022-2023); full songs differ from the 2-minute
  training cuts (L1995-1996); "I want the fix to be part of model training, not a patch" (L1968-1973); "more
  variation than just edm" (L2296-2297); charts feel "samey" (L3624).

## Disagreements in the record, and things not confirmed

- "Where things stand" (L73) and the README name b5 as the rhythm model; later entries adopt b11s.
- Draft count: "eight" at L3183 against four adopted at L1792-1799.
- The test set is quoted as 54 or 62 songs, and 231 or 233 charts.
- Unclear whether the look-ahead model or a from-scratch v4 retrain ever ran.
- The all-at-once model: "open" in the notebook, "dropped" in the README.
