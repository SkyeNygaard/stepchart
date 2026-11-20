# Hand-written rules and engineered inputs: what each one is, and what it is known to buy

Written 2026-11-17 for Skye's request: *"I want to minimize hand written filters and hard coded rules. Can you write
up all of those we have and our feature engineering and justification so we can have a good overview of what patches
are worth their salt."*

**How this was made.** Two read-only passes went through `src/` line by line (one for rules that act when a chart is
generated, one for what each network is fed, what it predicts and how it is scored) and looked up each item in
`README.md` and `NOTEBOOK.md`. I spot-checked a dozen of their claims against the code and the logs; all held. Where
a number is quoted it is the number the project recorded at the time, usually with an older network than today's, so
treat it as "this is why it was added", not "this is what it does now". Where nothing was ever recorded, it says so.

**Words used.**
- *Overlap*: how well our steps match the human chart of the same song and level (1.0 = identical).
- *Judge* / *critic*: a detector trained to tell our charts from human ones. 0.5 = cannot tell; lower is better.
- *Sound start*: a moment where the song's loudness rises clearly above its own average.
- *The timing network's confidence*: its chance, every hundredth of a second, that a step belongs there.

---

## The short version

There are **73 hand-written rules** acting at generation time, about **30 hand-designed inputs** to the five
networks, and about **15 hand-set choices in training** (what to hide, how to weight, how to blur).

Of the 73 rules, by my reading of the record:

| | count | what to do |
|---|---|---|
| Plumbing or bug fixes: the file or the game breaks without them | 14 | keep |
| A gain was measured when they were added | 13 | keep until re-measured |
| A gain and a cost were both measured, or harm was found since | 8 | **test removing first** |
| Never measured at all | about 20 | **test removing** |
| Switched off, optional, or dead code | about 18 | **delete** |

The five findings I think matter most:

1. **The "only where a sound starts" filter is the costliest rule we have.** Measured tonight on 17 of your songs:
   it removes 4% of the steps where the music is on the tempo grid and about 60% where it is not. Its threshold was
   "chosen by eye". What it buys has never been measured on test songs (that run is in progress).
2. **Three different pipelines exist, and they do not run the same rules.** The test harness runs with that filter
   and the relabelling off; the browser site runs an older copy of the generator with no instrument separation, so
   four rules of the local app never fire there; the local app runs everything. No number measured on the test
   songs describes what either the site or the app produces.
3. **Two networks are trained on one kind of input and run on another** (section 8). The rhythm network learns from
   the timing network's plain confidence and at generation gets it after a hand-written loudness push. The arrow
   network's "how dense is this chart" input is computed two different ways.
4. **Several rules exist to undo what another rule or input did.** The timing network is told how far it is from the
   song's start, then at generation that input is overwritten. A penalty on re-hitting a panel was tuned to offset a
   freeze fault and went wrong once the fault was fixed. This is the pattern to hunt.
5. **About a fifth of the rules are switched off and still in the code.** Deleting them is free.

What I propose to do about it is in section 9. The short of it: one uniform run that switches each live rule off in
turn, on the same songs and seeds, so that every rule has a current number next to it instead of a historical one.

---

## 1. Tempo grid (`src/beats.py`, `src/chart.py`)

The beat tracker is a published, pre-trained network; nothing here is learned by us. Everything after it is
hand-written. 11-19: each switched off in turn on 542 validation songs against human charts (NOTEBOOK "Tempo-grid
rule tests"): 3 deleted (2, 9, and 11's 12-beat tail), 1 and 4 plumbing, 6 earn their place, 6 kept at Skye's word,
5 and 14 Skye's call, 12 held for Skye. 12 live.

| # | Rule | What it does | Recorded evidence | Verdict |
|---|---|---|---|---|
| 1 | Beat picking | A beat is a local high point of the tracker's score | none; copied from the tracker's own library | plumbing |
| 2 | ~~Bar marks moved to the nearest beat~~ | | 11-19: changes no grid on 542 validation songs | **deleted 11-19** |
| 3 | **Fixed shift of 10.6 ms** | Every beat is moved 10.6 ms earlier | 11-19, off: 20 songs worse, 5 better; steps on our 16ths 90.5% -> 90.1% (its size never re-measured for this tracker) | earns its place |
| 4 | No-beat fallback | Under 8 beats: a plain 120 BPM grid | none | plumbing |
| 5 | One steady tempo | Tries 1,201 tempos near the typical beat gap, keeps the best | 11-19, off: bars right 74.5% -> 72.0%, steps on our lines +0.3 points; 17 worse, 12 better | mixed: Skye's call |
| 6 | Prefer a round tempo | Takes a whole or half BPM if nearly as good | 11-19, off: 2 songs worse, 3 better, only the BPM shown changes | kept at Skye's word (how the BPM reads) |
| 7 | Double slow songs | Under 80 BPM the chart runs at twice the tempo | 11-19, off: tempo the human's 88.0% -> 86.0%; 8 songs worse, 0 better | earns its place |
| 8 | Steady or wandering? | Steady if 60% of beats sit within 35 ms of the grid | 11-19, off (every song steady): steps on our 16ths 90.5% -> 89.1%; 31 worse, 5 better | earns its place |
| 9 | ~~Centre the grid on its beats~~ | | 11-19: redone by rule 10 straight after; 1 worse, 2 better | **deleted 11-19** |
| 10 | Slide the grid onto the audio | Up to 40 ms, in 2 ms steps | 11-19, off: steps on our 16ths 90.5% -> 86.0%; 56 worse, 11 better | earns its place |
| 11 | Bar start by vote; ~~grid runs 12 beats past the end~~ | | 11-19, vote off: bars right 74.5% -> 52.0%; the 12 beats changed no grid and went | vote earns its place |
| 12 | One beat-jump per song | If the sound sits differently before and after a point, one beat is stretched | 11-19: fires on 4 of 542; fixes 2, ruins 2 (to 40% and 77%); still fixes Skye's Jay-Z song (43 ms) | held: Skye's call |
| 13 | Wandering songs: pin the grid to the tracker at every bar | | 11-19, with 8 off: 31 songs worse, 5 better | earns its place |
| 14 | Second opinion for "wandering" songs | Searches a steady grid in 24 s sections | 11-19, off: 10 songs worse, 4 better (some badly each way) | mixed: Skye's call |

**Found tonight, not a rule but the consequence of rules 5-14:** one grid per song loses the music wherever it
leaves that grid: about 11% of 5-second windows in 17 of your songs. A grid that follows such a stretch was tried and
failed its benchmark (right as often as wrong against 4,441 human charts).

## 2. Timing network (`src/place.py`, `src/place3.py`; model v3e)

**What it is fed (hand-designed inputs)**

| Input | How it is made | Recorded evidence |
|---|---|---|
| The spectrogram | 80 pitch bands, 100 slices a second | the raw material |
| Nine beat-tracker columns | beat and bar-start strength; position inside the beat at three speeds; tempo | **none** |
| Two place-in-song columns | seconds from the start and from the end, capped at 30 | added so charts wait before the first step, as arcade charts do. **Overwritten at generation** (rule 15) |
| Told: difficulty, chart family, game release, level | lookups | level and release: overlap 0.771 to 0.781 |
| Told: exact density | a number and a "told" flag | "worth nothing" (0.775 / 0.781 / 0.777). **Never told at generation: a dead input** |

**What it predicts and how it is scored**

- Two scores per hundredth of a second: "this chart steps here" and "any chart of this song steps here". Only the
  first is used.
- Scored by how surprised it was at each step / no step. The second score counts 0.3. The target is 1.0 on the step
  and 0.25 on the slice either side (a 10 ms blur). **No recorded evidence for the 0.3, the blur, or the second
  score.**
- Training choices: only songs whose charts line up with the audio; random loudness shift and a blanked pitch band
  (no evidence); what it is told is hidden at random (25% nothing, 30% level and release, and so on: no evidence for
  the rates).
- Half of v3e's extra training used songs with the drums turned down. Measured: overlap with the drums really
  removed 0.732 to 0.761, unchanged with drums (0.790). Earns its place.

**Rules on its output**

| # | Rule | What it does | Recorded evidence | Verdict |
|---|---|---|---|---|
| 15 | Told "mid-song" throughout | Overwrites the two place-in-song inputs | first step typically 8.1 s after the music starts, then 1.8 s | earns its place, but it is a rule undoing an input: retrain without the input instead |
| 16 | Game release told to the networks | Always "DDR A3" | none for the choice | never measured |
| 17 | Stitching 20 s windows | | none | plumbing |

## 3. From timing to rhythm: the hand-off (`src/generate.py`)

This is where most of the hand-written logic that touches your complaints lives.

| # | Rule | What it does | Recorded evidence | Verdict |
|---|---|---|---|---|
| 18 | What counts as a sound start | Loudness rise above 0.5 of its typical swing, within 20 ms | human charts keep 91-99% of steps on such moments up to level 12 | a definition; rules 20 and 43 rest on it |
| 19 | Where a chart may start and end | First and last moment the hardest level is 50% sure | "no number of its own" | never measured |
| 20 | **The sound-start filter** | A position is allowed only if a sound starts within 20 ms of it, or confidence is 5% or more | the 5% was "chosen by eye". **Tonight: removes 4% of steps on the grid, about 60% off it** (17 songs). Benefit on test songs: being measured | **costly; first to go or be replaced** |
| 21 | Wider reach for that filter | Counts a sound within half a 16th note | added tonight; fills off-grid stretches about as well as no filter (2.6 to 7.3 and 3.3 to 6.5 steps per 5 s) | a patch on a patch; only if 20 stays |
| 22 | Note values per difficulty | Beginner: quarter notes only. Easy: quarters and 8ths | a code comment (99% and 99.5% of official charts); no test | never measured |
| 23 | Seconds of music to step on | Counts only time near a confident moment | fixed a case where near-identical charts were labelled 6 and 11; no number | never measured |
| 24 | **Loudness push ("dynamics")** | A 2-second loudness curve is added to the confidence: louder sections get more steps | steps follow intensity +0.70 to +0.73 (human +0.77). Cost: longest fast run at hard levels 38 to 43 steps (human 32). Needed two guards of its own | mixed; and it creates mismatch 8.1 |
| 25 | Vocal-led stretches | Where drums drop out and a voice is present, syllables are moved to 16th lines and confidence raised | King Kunta level 3: 2,0,0,0 to 8,6,8,6 steps per 5 s. One threshold "an accident that happened to work" | one song's evidence. **Local app only: the site never runs it** |
| 26 | "Follow" one instrument | | optional, command line only | off |

## 4. Rhythm network (`src/bars.py`, `src/halfbar.py`; b5 in the settings file, b11s in tonight's tests)

**What it is fed, per half bar**

| Input | How it is made | Recorded evidence |
|---|---|---|
| The timing network's confidence at each of 24 positions | the largest value within 20 ms, never past halfway to the next position | so a sound on a 16th does not also light the triplet beside it; no number |
| Loudness rise at each position | the same curve as rule 18 | **none as an input** |
| "A sound starts here" yes/no | rise above 0.5 | **none as an input** |
| How quiet the mix is | built, then hidden | rejected: charts with a 10 s rest went up (1.3 / 4.3 / 1.3% against 0.4 / 1.7 / 0.9%) |
| The next easier chart of the song | its steps in this half bar | judge 0.811 to 0.802; hard-level 16th notes 9.1% to 12.7% (human 13.1%). Earns its place |
| Its own previous choice | | part of the design |
| "The earlier half bar that sounds most alike" | compared on the raw spectrogram | bars repeating their sound-alike: 23% to 50% at levels 10-13 (human 63%). Cost: favourite rhythms 50% to 54% of bars (human 47%). Earns its place |
| Place in the chart; place in an 8-half-bar cycle | lookups | **none** |
| Difficulty, level, release, chart family | lookups | none of their own |
| Style code 1-8 | charts grouped by 7 hand-picked measures | it steers (a bar repeats the one before 26% to 52% across styles); "not yet played" |

It never hears the song itself. That is tonight's test (section 9).

**What it predicts and how it is scored**

- One choice per half bar out of **731 rhythms**: every half-bar rhythm seen 3 or more times in training. Anything
  rarer is lumped into one "other" entry that can never be drawn. That is a hand-made limit on what it can write
  (it covers 99.5% of human half bars).
- Scored by how surprised it was at the human's choice. **A rhythm one step away from the human's counts exactly as
  wrong as an unrelated one.** No partial credit.
- It always sees the human's earlier choices while learning, and its own while generating.
- Hidden at random while training: the easier chart 30%, the release 25%, the style 15%. No evidence for the rates.

**Rules when choosing**

| # | Rule | What it does | Recorded evidence | Verdict |
|---|---|---|---|---|
| 27 | One style per song | Drawn by how common each style is, fixed by the title | styles differ; "not yet played" | never measured by ear |
| 28 | Style strength 1.5 | Pushes the choice 1.5 times as far towards the style | spread between styles 0.117 (human 0.149) | mixed |
| 29 | Rhythms allowed per difficulty | Only rhythms human charts of that difficulty or easier use 3+ times | "no number of its own" | never measured |
| 30 | Draw setting | Neutral | lower was worse (favourites 83%, human 70%) | neutral |
| 31 | "Other" never drawn | | none | never measured (0.5% of half bars) |
| 32 | Stamina budget | No longer fast run, no busier 8 s, than 95% of human charts of the level | Medium longest fast run 12.5 to 9.0 (human 7.6). Cost: judge 0.794 to 0.810 | mixed |
| 33 | Reward for keeping the easier level's steps | | made hard charts collapse; replaced by the easier-chart input | **off: delete** |
| 34 | Look-back window | 64 bars | none | plumbing |
| 35 | Own random draws per chart | | fixed the bug where 87% of charts began on Right | bug fix |
| 36 | A critic picks among drafts | | overlap 0.714 to 0.718, judge worse | **off: delete** |

## 5. How many steps, and which level (`src/generate.py`)

| # | Rule | What it does | Recorded evidence | Verdict |
|---|---|---|---|---|
| 37 | Density dial | Writes four drafts asked at neighbouring levels, keeps the one closest to the level's typical step count | without it: overlap 0.013 lower and 8% too few steps | earns its place |
| 38 | Choose the draft by felt level | The "mixed rule" from Monday night | passed its tests; **not switched on** | waiting to be adopted |
| 39 | Level tables | Typical steps per second per level, which levels belong to which difficulty | counted from arcade charts | data, not a rule |
| 40 | At least 8 steps | | none | never measured |
| 64 | 2 s before the first arrow | | no number of its own | never measured |
| 65 | **Relabel and drop duplicates** | A chart is renumbered by the density and stamina it actually reaches; one that repeats a lower number is dropped | "no number of its own". This is where "weirdness in which difficulties are available" is decided | never measured; off in the tests |
| 66 | Label by felt level | | part of the mixed rule; not switched on | waiting |

## 6. Arrow network (`src/arrows.py`; model a4)

**What it is fed, per step**

| Input | Recorded evidence |
|---|---|
| Time gaps to the previous step and the next four; which panels are still held; place in the beat and bar | none |
| Its own earlier arrows, up to 192 steps back | a longer memory helps a little (uncertainty 1.11 against 1.15) |
| **What the step sounds like** (10 pitch bands: level, attack, sustain) | **bought nothing**: 57.7% exact without, 57.6% with. Recorded as "the idea was wrong, not the implementation" |
| "The last time the music sounded like this": the matching step in the most alike earlier bar | 58.1% to 60.2% exact; arrows return on a repeated bar 6% to 16% (human 17%). Earns its place |
| Asked share of jumps and freezes | stopped run-aways (17 of 185 charts went to 40% jumps or 30% freezes before it) |
| Density, difficulty, level, release | none of their own. **Density is computed differently in training and generation** (8.2) |

**What it predicts and how it is scored.** One of 81 combinations per step (each of four panels: nothing, tap, or
freeze start), scored by surprise. A side output for freeze lengths is trained and no longer used.

**Rules when choosing.** These are the dials sitting on its output.

| # | Rule | Setting now | Recorded evidence | Verdict |
|---|---|---|---|---|
| 45 | Each chart asked for its own share of jumps and freezes | drawn from the human range | arrow-only judge 0.741 to 0.643 | earns its place |
| 46 | Nudge towards jumps | 0.1 | without it 9.3% / 8.2% jumps (human 9.8% / 9.0%); no test of 0.1 itself | never measured |
| 47 | Penalty on re-hitting a panel | 0 | it was 0.3, tuned to offset a freeze fault; once the fault was fixed it pushed repeats to 0.6 of human | **off: delete** |
| 48 | Mirror a repeated bar | 5% of such bars | judge 0.886 to 0.877 | small gain |
| 49 | Copy a returning bar | 0 | overshot (8.2% against human 6.6%) | **off: delete** |
| 50 | Repeat a bar's jump-and-freeze shape | 12% / 50% of such bars | hard levels 44% to 61% (human 71%) | earns its place |
| 51 | Fixed parts of 48-50 | look 1, 2, 4, 8 bars back; pull strength 4.0 | none | never measured |
| 52 | Jump on a bar's first beat, hard levels | 0.3 | at 0.4: 10.8% to 15.2% (human 15.0%); at 0.3 "shows nothing of its own" | unclear |
| 53 | **Instrument pushes** | freezes on sung notes, jumps on drum hits | freezes 3.8% to 4.6% of steps (human 4.9%). **Suspected harm: jumps that also start a freeze are 7% in the pipeline against 14-16% human, while the network alone is at the human rate** | mixed; **local app only** |
| 54 | Never a held panel; never three feet | | none needed | plumbing |
| 55 | Run-away guard | redraw up to 3 times if over 20% jumps or 15% freezes | origin only; how often it fires now: unknown | never measured |
| 57 | Memory restart at 192 steps | | none | plumbing |

**Is the arrow stage free of problems?** Mostly, by the measures we have: on 699 generated charts against the human
charts of the same songs, no single arrow measure tells ours from human better than 0.62 (0.5 = cannot tell), and
the network alone on human step positions matches human rates on most of them (its jump share is a little low, 6.5%
against 7.8%, which is what rule 46 nudges). Three things qualify that:

- Rule 53 is a suspected case of a dial introducing a fault the network does not have.
- A correction to my message of 5:20 am: "jumps inside fast runs, 22% against 15%" is **not** the arrow network's
  doing. Alone on human rhythms it writes 18.1% against the human 18.5%. The excess comes with our rhythms, whose
  fast runs are longer than human ones (longest run of 8th notes or faster at hard levels: 76 steps against 62).
- Nothing measures whether a freeze starts and ends where the sound does (section 7).

## 7. Freeze lengths (`src/holdlen.py`; model h1)

A small network picks one of 40 lengths for each freeze. **It gets no audio at all.** Its inputs are the gaps to
the coming steps, the place in the beat, tempo, difficulty and the chart's two previous freeze lengths. Each group
was tested (the previous lengths and the gaps matter most; the rest barely).

| # | Rule | Recorded evidence | Verdict |
|---|---|---|---|
| 58 | Lengths from this network | a critic that recognised the old freezes 87% of the time fell to 64% | earns its place |
| 59 | At most 0 / 2 / 3 / 4 / 4 other steps inside a freeze, by difficulty | the 99% marks of 46,563 human freezes | data-derived |
| 60 | Three older freeze patches | each recognised by a critic 87-89% of the time | **off: delete** |
| 61 | A held sung note forces a freeze of its length | King Kunta: ten of twelve levels end the passage on it | one song. **Local app only** |
| 62 | Freezes end a beat before the audio ends | freezes past the end: 3 to 0 of 507 | bug fix. **Missing from the site's copy** |
| 63 | A freeze ends a 16th before the next note on its panel | fixes freezes that never ended | bug fix |

Your complaint "freezes not feeling timed correctly" most plausibly lives here: the network deciding the length
never hears the note it is holding. The one yardstick built for it found no gap on test songs, which may mean the
yardstick is too blunt. I still need one example of a freeze that felt wrong.

## 8. Where training and generation disagree

These are not rules; they are places where a network runs on something it was not trained on. Each one is a
candidate cause of problems that no single stage shows when tested alone.

1. **The rhythm network learns from the timing network's plain confidence and runs on the pushed one.** In training
   the confidence comes with the real place-in-song inputs and no loudness push. At generation it comes with
   "mid-song" throughout (rule 15) and the push added (rule 24). No measurement of the effect exists.
2. **The arrow network's density input** is steps per second from first to last step in training, and steps per
   second of "music with confident moments" at generation. No measurement exists.
3. **The test harness is not the product.** It runs with the sound-start filter (20) and the relabelling (65) off
   and the opening behaviour (15, 64) switched to the arcade one. One flag turns the filter and relabelling on
   together, so until tonight nothing could measure the filter alone.
4. **The site is not the local app.** The browser runs an older copy of the generator and never separates
   instruments, so rules 25, 53, 61 and 62 do not run there. If you played your ten songs in the browser, you heard
   a pipeline without vocal-led stretches; if in the local app, with them.
5. **The settings file is two decisions behind the notebook.** It still names rhythm network b5 and loudness push
   2.0; every test since Monday uses b11s and 1.0.

## 9. What I propose

**a. One uniform audit (not yet run).** Take the configuration that would ship (today's networks, the mixed rule,
filter on, levels as asked). Switch each live rule off in turn: 20, 24, 28, 29, 32, 37, 25, 53, 46, 48, 50, 52, 45,
58, plus "all arrow dials off" and "all rhythm rules off" together. Same 54 test songs, same random draws, same
measures for every run: overlap, the judge, steps where nothing sounds, charts with a 6-second gap, how many levels
a song offers, and on your 17 full songs the steps written in off-grid stretches. A rule whose removal changes
nothing we can measure gets deleted. About 16 runs of 3-4 minutes. This replaces the historical numbers above with
current ones measured one way.

**b. Delete what is switched off** (rules 33, 36, 47, 49, 60, the step-by-step chooser's rules 42-44 if we drop that
path, and the unused density input and freeze-length side output). No behaviour changes; the code gets smaller.

**c. Replace rules with training where a rule fights an input.** The clearest cases: rule 15 (retrain the timing
network without the place-in-song inputs), mismatch 8.1 (train the rhythm network on what it will actually see, or
drop the push), rule 20 (if the audit shows the filter protects against steps over silence, teach that instead).

**d. Tonight's two trainings** (running): the rhythm network with the sound itself added, and with the sound alone
and no timing network. Note the precedent in section 6: letting the arrow network hear the sound bought nothing.

**e. Output and loss, in the order I would try them.**
1. *Partial credit for the rhythm network.* Alongside "which of 731 rhythms", also predict "which of the 24
   positions get a step", so that being one step off counts as nearly right. Cheap: same data, same training time.
2. *A more forgiving target for the timing network.* It is punished for a step 20 ms from the human's as if it had
   missed. Fan-made charts are often that far off the sound, which may be why training on 4,265 more songs bought
   nothing. Widen the blur or accept the best match within 20 ms.
3. *Let the freeze network hear the song*, and predict where the freeze ends relative to the sound rather than a
   bare length.
4. *Drop the unused outputs* (the timing network's second score, the arrow network's length side output) and see
   whether anything changes. Nothing recorded says they help.

One idea I checked and dropped: that our charts, once quiet, stay quiet longer than human ones because the rhythm
network never practises recovering from its own empty half bars. On the test songs it is not so: of rests of 4
beats or more, 10% go on to 8 beats in ours against 14-21% in human charts.

---

## Appendix: every rule not in a table above

| # | Rule | Status |
|---|---|---|
| 41 | A "density" argument that scales the step target | default 1.0; no evidence |
| 42-44 | The older step-by-step rhythm chooser and its three groups of rules (candidate snapping, its own density dial and silence caps, vocal pushes) | runs only when asked for |
| 56 | Arrow draw setting | neutral (1.0); 0.8 and 1.2 were both worse on the judge |
| 67-69 | Difficulty names, title tidy-up, preview clip | plumbing |
| 70-71 | Always write Ogg audio from the same decode; row layout | plumbing |
| 72 | Cut long songs to arcade length | off: the joins did not sound good |
| 73 | Instrument separation and its fixed loudness scales | no evidence for the scales; local app only |

---

## 10. What has changed since this was written

Kept current as the cleanup goes on. Rule numbers are those above.

**2026-11-17, branch `cleanup` (merged once the jobs queued that night have finished)**

| Change | Rules | Output |
|---|---|---|
| Switched-off rules removed from the code | 33, 36, 47, 49, 60; the "aim" and mix-level inputs of rejected rhythm networks | must be identical; checked chart file by chart file |
| The wider reach for the sound-start filter removed again | 21 | identical when unset; it failed its rule (the rhythm judge went from 0.649 to 0.669) |
| One switch that did two jobs is now two | 20 and 65: `honest` is the filter, `relabel` the renumbering | identical for the site and the app |
| The whole-pipeline test runs the filter as the site does | mismatch 8.3 | **test numbers from here on are not comparable with earlier ones** unless run with `honest=false` |
| The arrow network's density input is computed as in its training | mismatch 8.2 | changes arrows where a song has long stretches without confident moments; measured before it is kept |

**New evidence on rule 20 (the sound-start filter), test songs, three runs each:** overlap 0.716 without it, 0.719
with it; judge 0.680 against 0.678. The test songs contain no silence, so its purpose cannot show there. Its cost
does: hard charts lose a sixth of their 16th notes (11.0% to 9.2%; human 13.0%) and nearly half their triplets
(1.65% to 0.92%; human 2.49%), and four more charts in 231 have a 6-second gap. What is left to measure is how many
steps land on real silence in full songs without it.

### The rule audit: each live rule switched off in turn (2026-11-17, morning)

**What was done.** The pipeline that would ship wrote charts for the same 62 test songs (231 charts) fifteen
times, each time with one rule switched off and everything else, including the random draws, the same.

**How to read it.** Three kinds of measure:

- *The judge* is a small program trained to tell our charts from human ones using 39 counted properties (how many
  16th notes, how often a bar repeats, how many jumps, and so on). 0.5 means it cannot tell them apart; 1.0 means
  it always can. Lower is better. It can be limited to the rhythm properties or to the arrow properties.
- *The critic* is a network shown the human chart and ours for one song and asked which is human. Same scale.
- *Counted things*: steps written per 5 seconds, charts with a long rest, the longest unbroken stream of fast steps.

**What counts as an effect.** Running the unchanged pipeline three times with different random draws moves the
judge by up to 0.019, its arrow part by 0.012, its rhythm part by 0.011 and the critic by 0.015. A rule "shows"
only where switching it off moves something by more than twice that. Each rule was run once, so these are first
readings, and the ones that rest on the judge alone are "probably".

| # | Rule | With it switched off | Verdict |
|---|---|---|---|
| 45 | Each chart gets its own share of jumps and freezes | judge 0.690 to 0.743, arrow part 0.625 to 0.675, critic 0.612 to 0.644: all clearly worse | **earns its place** (the clearest result of the fifteen) |
| 50 | Repeat a bar's jump-and-freeze shape | arrow part of the judge 0.625 to 0.661: worse | **earns its place** |
| 48 | Mirror a repeated bar | arrow part of the judge 0.625 to 0.657: worse | **earns its place** |
| 58 | Freeze lengths from their own network | critic 0.612 to 0.649: worse. (The judge counts no property of freeze length, so it cannot see this.) | **earns its place** |
| 32 | Stamina budget | On the Medium charts of four very fast songs (185-205 beats a minute) the longest unbroken stream of fast steps grows from 39-67 steps to 114-168; the human charts have 32-45. Nothing changes on the other 157 easier charts | **earns its place, narrowly**; and even with it we are longer than the human on three of the four |
| 37 | Density dial (write several drafts, keep the one with the right step count) | On full songs the chart has 12.0 steps per 5 seconds where the timing network expects 14.2; with the dial it has 13.8. Charts with a rest over 10 seconds: 2 becomes 5. Against it: the arrow part of the judge is *better* without (0.625 to 0.591) | **does its job, at a cost**: it is also most of the time the rhythm stage takes. Worth replacing with a network that is told the count |
| 24 | Loudness push | Charts with a rest over 10 seconds: 2 becomes 5. Full songs: 13.1 steps per 5 seconds instead of 13.8. Against it: the arrow part of the judge is better without (0.625 to 0.574), and I cannot yet say why an arrow measure moves | **mixed**: what it buys belongs in the network as an input, not as a push on its output |
| 29 | Rhythms allowed per difficulty | rhythm part of the judge 0.656 to 0.629: *better* without. Nothing else moves | **looks better without** |
| 28 | Style strength 1.5 | nothing beyond chance; hard charts' variety drifts slightly towards human without it | **shows nothing** |
| 25 | Vocal-led stretches | nothing | **shows nothing** |
| 53 | Instrument pushes on arrows | nothing | **shows nothing** |
| 46 | Nudge towards jumps | nothing. Jumps per 100 steps by difficulty without it: 5 / 6 / 9 / 8 / 10; with it 5 / 7 / 10 / 7 / 12; human 6 / 7 / 8 / 8 / 10 | **shows nothing** |
| 52 | Jump on a bar's first beat | nothing | **shows nothing** |

Two more runs switched off groups at once. All five arrow dials off (46, 48, 50, 52, 53): the arrow part of the
judge goes from 0.625 to 0.677, about what 48 and 50 lose between them, which fits the other three carrying
nothing. All five rhythm rules and the filter off: the rhythm part of the judge is worse than with the filter off
alone (0.671 against 0.633) although no single rule moved it that way. So either those rules lean on each other, or
the rhythm part of the judge wobbles more than three reruns showed. I trust the counted measures more than the
judge's third decimal.

**One thing the stamina row hides.** With every rhythm rule off, those four charts' streams are 41-94 steps, not
114-168. So the budget is partly cleaning up after another rule. Which one is not yet separated.

**Not covered:** the tempo-grid rules (they need a different test), the fixed note values per difficulty and the
freeze caps (no switch to turn), and the renumbering of levels (it needs full songs).

### The three-rerun confirmation, and what was deleted (2026-11-17, later that morning)

The six rules that showed nothing were switched off together and the 62 test songs written three times with
different random draws, next to the unchanged pipeline written three times.

| Three-run average | With the six rules | Without them | The unchanged pipeline's own runs differ by |
|---|---|---|---|
| Judge (0.5 = cannot tell from human; lower is better) | 0.677 | 0.680 | 0.027 |
| Critic (same scale) | 0.604 | 0.602 | 0.015 |
| Overlap with the human chart (1.0 = identical) | 0.714 | 0.719 | 0.012 |
| Charts of 231 with a rest over 6 seconds | 13.7 | 15.7 | 3 |
| Jumps per 100 steps, easier levels (human 7.09) | 8.01 | 7.00 | |
| Jumps per 100 steps, hard levels (human 8.60) | 8.56 | 7.47 | |

Everything is inside what the pipeline differs from itself by, except jumps at the hard levels: a point short of
the human rate without the three arrow dials.

**Deleted from the code (cleanup 4, about 150 lines):**

| # | Rule | Why it could go |
|---|---|---|
| 25 | Vocal-led stretches, with freezes on sung notes | no measurable effect; needed the song separated into instruments, which the site never does |
| 53 | Instrument pushes on arrows | no effect on judge or critic; its jumps can come from a simpler dial; same dependence on separated instruments |
| 28 | Style strength 1.5 | no measurable effect; it also made the rhythm network run twice per half bar |
| 29 | Rhythms allowed per difficulty | the rhythm part of the judge was, if anything, better without it |

Proof that nothing else changed: the new code and the old code with these four switched off wrote 24 chart files
(3 songs, the test's path, the app's and the site's, two sets of settings); none differ.

With 25 and 53 gone, nothing separates a song into instruments except the optional "follow one instrument"
setting. The app and the site now write a song the same way, which closes mismatch 8.4 in the code (the site's
copy still has to be rebuilt from it).

**Still being decided:**

- **46 nudge towards jumps: deleted (cleanup 5). 52 jump on a bar's first beat: stays.** Each was run alone on three
  sets of random draws. With the first-beat jump alone the charts have 7.03 jumps per 100 steps at the easier levels
  (human 7.09) and 7.85 at the hard levels (human 8.60); with the nudge alone 7.40 and 7.68. Proof of the deletion:
  54 chart files from the whole pipeline, none differ from the run with the nudge switched off.
- **20 the sound-start filter.** On 17 full songs, 1.20% of steps land in near-silence without it and 0.96% with
  it. So it removes about a tenth of all steps to get rid of a quarter of the ones it is for. It stays until
  something better does that job.
- **24 the loudness push, 37 the density dial.** Both do something real and both cost something. They are the kind
  of thing a retrained or redesigned rhythm network should absorb, so they wait for the outcome of the model work
  below.

**A side effect found on the way.** Giving the arrow network the step density it was trained with (cleanup 3) is
right in principle and made its output slightly worse in two counts: freezes rose from 5.7 to 6.3 per 100 steps at
the easier levels (human 5.3) and jumps there from 7.6 to 8.0 (human 7.1). Something downstream was tuned while
the input was wrong. Not yet found.

### Where the rule count stands

Of the 73 rules in this document: about 18 that were switched off are deleted (cleanups 1 and 2), 4 more are
deleted on evidence (cleanup 4), and 1 or 2 arrow dials are about to follow. Five live rules have shown that they
earn their place (45, 48, 50, 58, and 32 narrowly). The rest are plumbing, bug fixes, data-derived caps, or have
not been tested because they need a different kind of test (the tempo grid).

**The larger change under way.** Skye asked on 2026-11-17 for a model that shapes a whole chart together. Most
rules in sections 3 to 5 exist to patch the hand-off between the timing network and a rhythm network that writes
left to right. A rhythm model of a different kind would replace them, so they are not being audited one by one
while that is tested. See the notebook entries "FRONTIER: a chart shaped together" and what follows.

**Still to do, in order:** the two arrow dials (queued); the settings file brought up to the notebook (mismatch
8.5); the site's copy rebuilt from `src/` (mismatch 8.4); then, depending on the model work, either the timing and
rhythm networks retrained on what they are actually given (mismatch 8.1) or their replacement.

---

## 11. Where things stand on 2026-11-19 (Skye: "what is the current state of added rules beyond the audio file
decomposed in and expected output?")

Read from the code as it runs today (`runs/meta.json`: writer f9t, `fill_ends` "hearing", arrows a6s, freezes h1,
beat tracker small0, relabel off) and checked against the git history of each file since this document was written.

**The big change since 11-17.** The rhythm writer replaced the timing network and the bar network. With
`fill_ends` "hearing" the timing network is never asked (`generate.timing_steps`, `timed` is false), so every rule
in sections 2, 3 and 5 except two is gone from the shipped path: the place-in-song overwrite (15), the sound-start
filter (20), the loudness push (24), the density dial and its drafts (37), the stamina budget (32), the relabelling
(65, off). **73 rules then; 33 on the shipped path now, 14 of them the tempo grid.**

**What runs between the audio and the .sm file**

| stage | rule | status |
|---|---|---|
| Tempo grid | rules 1-14; 2, 9 and the 12-beat tail deleted 11-19 (6 deleted, then kept at Skye's word) | audited 11-19 against human step times (section 1): 6 earn their place, 2 plumbing, 2 mixed, beat-jump held |
| Writer | where a chart starts and ends: the first and last position the writer's own "step here" head is 50% sure of at the hardest level, +-40 ms | replaces 19; 50% never varied |
| Writer | ~~Beginner quarter notes only, Easy quarters and 8ths (22)~~ | **deleted 11-19** (switched off: nearer human, judges flat) |
| Writer | the rare-rhythm bucket ("other", 0.5% of half bars) is never drawn (31) | never measured |
| Writer | at least 8 steps, or the chart is dropped (40) | plumbing |
| Writer | no arrow in the first 2 s (64) | 11-19: costs the judge exactly its noise; Skye: keep (empty opening, as arcade) |
| Writer (f10d; live since 11-20) | one re-write if the chart is over 5% off its level's typical steps a second (`fill_refit` 0.05) | added 11-19, measured (level 13 spread across songs 2.36 -> 0.67); shipped 11-20 at Skye's word |
| Arrows | each chart's own share of jumps and freezes, from the human spread; a song's levels share it at 0.45 / 0.65 (45) | earns its place |
| Arrows | mirror a repeated bar 5% (48); ~~repeat a bar's jump-and-freeze shape 12% / 50% (50)~~ | mirror earns its place again 11-19; **shape deleted 11-19** at Skye's word (mixed by band) |
| Arrows | their fixed parts: look 1, 2, 4, 8 bars back, likeness 0.7, pull 4.0 (51) | never measured |
| Arrows | ~~a jump on a bar's first beat, hard levels, 0.3 (52)~~ | **deleted 11-19** at Skye's word (measures moved inside noise) |
| Arrows | ~~run-away redraw: over 20% jumps or 15% freezes, or under 97% of steps written; up to 3 redraws at jumps -0.3, freezes -0.6 each (55)~~ | **deleted 11-19** (switched off: run-away charts 5% -> 7%, human 9%) |
| Arrows | look back 96 steps | the 11-17 speed setting |
| Arrows | never a held panel, never three feet (54) | plumbing |
| Freezes | lengths from h1, which hears nothing (58) | earns its place |
| Freezes | ~~at most 0/2/3/4/4 steps inside a freeze by difficulty (59)~~ | **deleted 11-19** (switched off: over-cap freezes still rarer than human) |
| Freezes | end a 16th before the next note on the panel (63); a beat before the audio ends, under a quarter beat becomes a tap (62) | bug fixes |

So, of the 19 after the grid: 5 earned their place when switched off, 4 are plumbing or bug fixes, 2 come straight
from human data, 1 is today's, and 6 were never measured (start/end at 50%, note values per difficulty, the
never-drawn bucket, the 2 s lead-in, echo's fixed parts, the redraw guard).

**Found during this pass: things that look live and are not, or the reverse**

1. ~~**The local app's rhythm menu still runs the oldest pipeline.**~~ **Deleted 11-19 evening** (Skye: "clean up old
   code"; NOTEBOOK "Old pipeline deleted"): the menu, the step chooser and everything only it used. "steady: step by
   step" and "both" called `rhythm="steps"`: the timing network v3e, the step chooser, the sound-start filter, the
   loudness push and the density dial - about 20 of the old rules, alive behind a menu.
2. ~~**Three options do nothing on the writer path.**~~ **Deleted 11-19 evening:** `--follow` (it separated the song into
   instruments but reached only the reported share of steps on a sound, never the chart), `--density`, `honest`.
3. **Stale settings** in `runs/meta.json` and the site's copy, read by nothing on the shipped path: `bars`,
   `bars_asks`, `bars_own`, `bars_guide`, `rhythm`, `jump_bias` 0.1 (its rule was deleted in cleanup 5),
   `jack_bias`, `echo_copy`, `inst_bias`; `placer` is only named in the info file. After 11-19's deletion nothing
   reads them (nor `relabel`); they go from `runs/meta.json` when that code is merged.
4. **The site downloads the arrow network's unused freeze-length output** (`dur`, 170 KB): with h1 set it is never
   asked.
5. ~~**Code only those old paths use**~~ **Deleted 11-19 evening** (src/*.py 7,434 -> 5,651 lines; charts unchanged
   byte for byte): `rhythm.py`, the timing network (`place.py`/`place3.py` keep only shared helpers), its research
   tools, the bar network's generation path, and in `generate.py` `with_memory`, `bar_rhythms`, `pick`, the density
   and stamina labelling, the writer push. Kept: `bars.py`'s training and drafting code and `halfbar.py` (the writer's
   training uses them), `intensity` and `stamina` (measures the tests read).

**Engineered inputs the writer is given** (each is information, not a rule on its output): the sound as 40 bands
clipped to a byte (0.999 agreement with the full spectrogram's loudness curve), the earlier half bar that sounds most
alike and how alike, the easier chart, place in an 8-half-bar cycle, tempo, the level's typical steps a second
(f10d), level, difficulty, release, family, style code 1-8.

**11-19 afternoon: the rule tests (NOTEBOOK, "Rule tests (queue105): verdicts").** Deleted: 22 note values, 55 run-away
redraw, 59 freeze cap, 52 first-beat jump (Skye's call). Kept: start/end, 45 shares, 48 mirror, 64 lead-in (Skye's call).
Also deleted at Skye's word the same afternoon: 50 shape echo ("I don't think requiring more repetition is worth an
extra custom rule"). Open: h1 freeze network (j1 has its own freeze part).
**Count after these (each line of this table that is still live, 62 and 63 as one):** 12 after the grid - style 5 (start/end,
lead-in, shares, mirror, mirror's fixed parts), open 1 (h1), playability 5 (at least 8 steps; never a held panel or three
feet; freeze ends a 16th early; freezes end before the audio, short ones become taps; the never-drawn bucket), speed 1
(look-back 96) - plus the tempo grid's 14: 26 live. The f10d re-write is a 27th once f10d ships (live writer: f9t; it
shipped 11-20, see the last line).
After the grid's own test the same evening the grid has 12 (1 beat picking, 3 shift, 4 no-beat fallback, 5 tempo scan,
6 round tempo (Skye's word), 7 doubling, 8 steady or wandering, 10 slide onto the audio, 11 bar vote, 12 beat-jump, 13 wandering grid, 14 second
opinion): **24 live** (12 + 12). Two of the grid's (5, 14) are Skye's call and one (12) is held for Skye.
**11-20: writer f10d shipped (Skye: "Yes put f10d on the site"), and with it the density re-write: 25 live (12 grid + 13
after).**
