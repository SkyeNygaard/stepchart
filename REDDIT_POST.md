# I trained a model to write DDR charts for any song. What worked, what didn't, and where it's still worse than a human charter

**TL;DR**

- Give it an audio file, get a StepMania `.sm` with one chart per level (1–19, or fewer if the song is too sparse to honestly carry the top levels) plus a browser page to play it.
- Data: about 7,000 songs / 25,000 charts (official arcade DDR, home-console DDR, In The Groove, community packs), with 5% of the songs held out for testing.
- On songs it has never seen, its steps land where a human charter's steps are about as often as two *different human charters* agree with each other. That turned out to be a low bar, so I also built a "chart critic" out of community charting guides.
- Biggest lesson: giving the model better "ears" did nothing. Giving it **memory of what it already wrote** did.

Built over a few days with heavy help from an AI coding assistant. All numbers below are from songs held out of training.

## How it works

1. **Beat grid.** A pretrained beat tracker finds the beats; I fit a steady BPM to them and slide the grid onto the audio. Same BPM as the human chart on 91% of steady-tempo songs, half/double on 7%.
2. **Timing model.** For every 10 ms of the song: how likely is a step here? It is told "level 9 in the style of DDR A3", not just "Difficult".
3. **Rhythm chooser.** Walks through the candidate steps in order and decides each one knowing what it already chose: did I step half a beat ago, a beat ago, a bar ago, four bars ago?
4. **Arrow model.** Picks panels and freezes one step at a time. It sees everything it has written so far, plus the arrows it used *the last time the music sounded like this*.

## How I scored it

**Match score:** how many of its steps are within 20 ms of a step in the human chart, balanced against human steps it missed. 1.0 = identical chart.

| | match score |
|---|---|
| step whenever the music gets louder (no learning) | 0.52 |
| Dance Dance Convolution (2017 research model) | 0.59 |
| this model | 0.78 |
| *a second human chart of the same song and difficulty* | *0.70* |

That last row is the catch. I found 97 cases where two people charted the same song at the same difficulty, and they only agree at 0.70. So past that point "matches the human chart" stops meaning "better chart".

**Chart critic:** so I read charting guides and turned their rules into numbers: forced double steps, crossovers, being left facing backwards, quick jacks, jumps jammed into streams, and whether patterns come back when the music repeats. Feet aren't written in a chart, so the critic finds the least awkward footing and counts what awkwardness is left.

## What worked

- **Level numbers instead of five difficulty names.** Worth about a point of match score, and you get a chart per level.
- **"Only step where something audibly starts."** Asking for a level 13 on a slow hip-hop track used to fill it with steps on silence: 88% of steps sat on a sound at level 1, only 49% at level 13+. Human charts keep 91–99% however sparse the song. A sparse song gets its top levels by following the beat instead, and the game shows what share of each chart's steps sit on a sound.
- **Stop forcing everything onto straight 16ths.** On swung songs that dragged steps up to 40 ms off the sound. Steps are now written at whatever note value is closest to where they're played.
- **Memory for rhythm.** Handed the human charter's real history, a simple predictor made over a quarter fewer mistakes guessing their next step. First attempt at using that was a failure: running on its *own* history it scored worse than no memory at all (0.763 vs 0.780), because its small mistakes fed back into its memory. Retraining it on charts it had written itself fixed that. In the full pipeline (audio in, chart file out) the score went from 0.74 to 0.77, and Basic charts went from 13% 8th notes to 6% (human: 5%).
- **Don't inherit DDR's intro.** The timing model knows how far into the song it is, and learned from DDR cuts to leave the first ~8 seconds empty. On songs where the vocals start at once, charts began 10–30 seconds late. Telling it "you're mid-song" throughout fixed that: first step is now about 2 seconds after the music starts.
- **Asking the audio when the beat tracker slips.** Some perfectly steady electronic tracks came out with a wobbly grid because the beat tracker jumped to the off-beat for a stretch. Now, if the song's own sounds sit on a steady grid at least as well, the steady grid wins. On 317 such songs with a human chart to check against, the human's steps landing on my grid went from 61% to 95% for the ones it switched.
- **Things human charters do that I could measure, and then copy.** On the beat, a step on a sung note with no drum hit is a freeze 16% of the time in human charts and a jump 8%; on a drum hit it's the other way round (4% / 14%). Mine ignored the instrument completely (3% freezes on sung notes). When a rhythm repeats, humans bring the jumps and freezes back on the same steps 61% of the time, mine 47%. Both are now near the human rate. Also measured: human charts are written in four-bar phrases (ABAB shows up five times more often than chance). The bar-at-a-time model had already picked that up by itself.
- **Memory for arrows.** On Expert/Challenge charts the old arrow model brought a pattern back for a repeated bar only 6% of the time; human charts do it 17% of the time (more often mirrored than copied). The model could only look back about 20 seconds. Showing it "what you did last time it sounded like this" got it to 16%. In full generated charts that still fell short, until I added a rule that decides per bar instead of per step: a bar that repeats a recent rhythm is sometimes written as its mirror image. Mirrored repeats went from 9% to 16% of such bars (human: 21%).

## Dead ends

- **Better ears.** I tried feeding it a speech-recognition model's view of the vocals, separated drums/bass/vocals, and pitch tracking. Errors dropped by less than 1%, score unchanged. Reason: on dance-game music it already steps on the same instruments humans do. 89% of human steps and 89% of its steps sit on a drum hit; 60% vs 59% on a vocal sound. (That sentence hides a catch. See "First play test" below.)
- **"Low notes left, high notes right."** Some guides teach this. In official charts the arrow follows the pitch 50.3% of the time. A coin flip.
- **"Jumps go on the loud hits."** True at first glance, but only because jumps are on the beat. Compare on-beat steps with each other and the difference nearly vanishes.
- **Training more on "better" charts** (official charts shown three times as often): +0.003. Noise.
- **Song shape.** I expected to need something for build-ups and climaxes. But two human charts of the same song only agree on where the busy sections are at 0.38–0.48 (1 = same shape), and the model agrees with a human at 0.35–0.45. "Nothing to fix", I wrote. Then somebody played one. See below.
- **Smaller ones:** a longer listening window, averaging two models, letting similar bars vote on each other: all nothing. A "more jumps" nudge produced charts that were 40% jumps.
- **Bugs worth confessing:** freezes that never ended; a duplicate check that thought every song with a Japanese title was the same song; and my own chart critic miscounted bar lines in generated charts, which for a day made it look like the model repeated rhythms half as often as humans. I built three fixes for a problem that wasn't there. (Measured properly: 29 repeated-rhythm bars per chart for both.)

## First play test: "it doesn't know he's going hard"

The first person to actually play these said: around 2:10 in Kendrick Lamar's "King Kunta" he goes off and the chart goes quiet; the end of that run should be a freeze; and the chart should have intense parts and calm parts that match the song. All three were right, and none of my numbers had seen them.

- **The timing model is a drum follower.** In that passage the drums drop to half volume while the vocal is at its loudest and fastest. I split the song into drums, bass, vocals and the rest and fed the model each alone: the drums by themselves get almost the same steps as the full song; the vocal by itself gets nearly none. On dance-game music that's what charters do, which is why "it steps on the same instruments as humans" was true and useless here. Turning every syllable into a percussive tick didn't fool it either.
- **Fix: write it the way a charter would.** Where the drums drop out and the vocal carries on, each syllable is moved to the nearest 16th line (rap sits loosely on the grid: here a steady 30 ms behind it, and only 23% of syllables were closest to a 16th line as sung), syllables on the beat come first, easy levels keep the pulse, and a held note becomes a freeze. That passage went from 4–12 steps per five seconds to 15–28 at the top level, and from nothing to a steady pulse on the easy ones. (My first version also fired on instrumental electronic tracks, where the "vocal" stem is just faint leakage of the lead synth. It now checks that the vocal is loud enough to be a voice.)
- **The chart was flat.** Ten seconds at a time, the top chart stayed between 3 and 5 steps a second for the whole song: the bare intro got as many steps as the full sections. A drum loop is the same in an intro and a chorus. Human charts do follow loudness (modestly: about +0.3 on a −1..1 scale) and have 20–40% more contrast between sections than my timing model expected. Now an intensity curve built from the separated parts nudges every level denser where the song is full and sparser where it's bare. Same song: density now tracks intensity at about +0.5 to +0.6, where before there was no link; across my 37 songs the typical figure is +0.7. (First attempt: it also emptied quiet intros and outros, because I applied it before deciding where a chart starts and ends. A third of the songs lost their openings. Order matters.)
- On held-out songs neither change moved the "human or mine?" judge for the bar-at-a-time model. They're there because a player asked, which is a kind of evidence the benchmark can't give. For the older step-by-step model the intensity nudge made its charts measurably *easier* to tell from human ones, the more so the stronger it was, so there it stays off.

## A measuring mistake, and learning the link between levels

Every harder level is supposed to build on the easier one (in human chart sets, 92% of an easier chart's steps reappear in the next). I had been rewarding the bar model by hand for each step it kept. One version of that reward made Expert charts run on in sixteenths; my fix for that made them square (a typical Expert chart fell to 4% sixteenth notes; human: 13.5%).

Two things I should have checked first. One: the bar model *by itself* already matched human charts on all of this; my wiring was the problem. Two: two thirds of the "long runs" I was fixing came from four test songs my tempo stage reads at half the human's BPM, so the human's eighth notes counted as my sixteenths. Same steps, same moments, alarming number.

So the reward is gone. The bar model is now shown, bar by bar, what the level below did, and learned from human chart sets what a harder chart adds. Held-out songs: Expert charts back to 12.7% sixteenths (human 13.1%), bars drawn from a chart's four favourite rhythms down from 60% to 53% (human 47%), 91% of the easier steps kept, judge and match score unchanged.

## My quality judge preferred random arrows

The "judge" I'd been steering by is a classifier that tells my charts from human ones. I finally tested it the obvious way: hand it human charts I had wrecked on purpose. It rated **random arrows as more human than real charts**. A four-bar loop repeated for the whole song also passed. It had learned to recognise my generator's fingerprints, not quality. So: a second judge trained on intact-versus-wrecked human charts (it catches every kind of damage 96-100% of the time, and says my charts look as intact as human ones), three measures that actually listen to the song (are steps on a sound; does density rise and fall with the song's intensity: human +0.77, mine +0.72), and a blind A/B play page, human chart against mine with the labels hidden, because nothing automatic can be trusted here. Nobody has published a trustworthy automatic measure either.

## Three cheap checks that each found a real fault

All three were "run one stage by itself on human inputs" checks, minutes each.

- **The timing model was a drum follower.** Remove the drums from the audio and its match with human charts fell from 0.790 to 0.732, and it expected a quarter fewer steps. I kept training it with the drums turned down in half the examples. Now 0.761 without drums, still 0.790 with. (My first test of this used the same shortcut I trained with, which flatters the model. Really removing the drums gave the honest number.)
- **Freezes were too long.** The arrow model starts freezes where humans do, then draws a length that runs past the next step up to 49% of the time (human: 22%). Cause: its length head was trained with label smoothing, so one freeze in ten got a near-random length. Drawing closer to the likeliest length: 31% against a human 27%.
- **"Jumps crammed into fast runs" was not the arrow model.** On human rhythms it puts 18% of jumps there, same as humans. My rhythms simply had more fast runs. A rhythm model that picks **half bars** from 719 patterns instead of whole bars from 6,049 fixed most of that: Expert charts' favourite-rhythm share landed on the human figure (47%), their longest fast run went from 50 steps to 37 (human 32). I built it to get more triplets. It did not give me more triplets.

## I trained a network to tell my charts from human ones. It knew mine by one thing

Borrowing from GANs: a small critic network reads 16 bars of a chart (arrows, freezes, and what the song is doing) and says "human" or "mine". I didn't train the generator against it (that mostly fails for discrete outputs, and the papers say so). I used it as a detective.

- **Round 1: right 87% of the time.** To find out *how*, I rescored human charts and mine with one thing removed from both: jumps, the audio, the freezes. Jumps gone: still 87%. Audio silenced: still 87%. Freezes turned into taps: 52%, a coin flip. Only the freeze *lengths* hidden: 54%. Everything it knew about my charts was how long the freezes lasted. That was my own doing: the "draw closer to the likeliest length" fix from the section above had made a third of all freezes exactly one beat.
- **Round 2: I matched the statistics, and it didn't care.** I re-weighted the lengths until the share ending before / on / after the next step matched human charts, and the average length too. A fresh critic: 89%. Still freeze lengths only. What it saw and I hadn't measured: a human charter picks a length and reuses it (4 different lengths in a chart, the commonest covering 63% of its freezes; mine: 6.3 and 45%), and how long a freeze lasts depends on how far away the next step is.
- **Round 3: fix the part, not the output.** The arrow model's length guess turned out to be a side branch trained on a frozen copy of the model with smoothed targets. I replaced it with a tiny separate network (130k weights, 40 seconds of training on 417k human freezes) that sees the distance to the next few steps and the chart's own previous freeze lengths. Then the hard test: put its lengths into *human* charts and train a critic to spot which charts were touched. 55%.

Two things fell out of that:

- **A dial I'd set two days earlier was a patch for the freeze bug.** With freezes fixed, my overall "judge" got *worse*. One measure had moved: quick repeats of the same panel dropped to 60% of the human rate. I had a penalty on those, tuned back when half the freezes were too long, which leaves one foot holding and the other hammering a panel. The repeats were a symptom. Penalty off, rate back to human, one setting fewer.
- **Every chart was "average" because I asked for average.** The arrow model takes a target share of jumps and freezes; I always passed the difficulty's mean. Human Medium charts run from 3% to 15% jumps. Asked for a specific share, the model writes it almost exactly. Now each song draws its own, partly shared across its difficulties (human songs share about half). Variety went from half the human spread to 85% of it, and the judge fell to 0.70, its lowest (0.5 = can't tell; it started at 0.91).

One number I chased for a day turned out to be nothing: easy charts where a freeze ends right on the next step, "18% mine, 4% human". The 4% came from 54 test songs. Across game releases it runs from 5% to 62%, and the release I imitate by default is at the high end.

## Then I pointed the critic at the finished product. Every chart started Right, Down, Left

A fresh critic trained against the fixed charts was right 57% of the time. Nearly a coin flip. I almost wrote "done".

But all three rounds had tested my rhythm and arrow models in a harness: writing on the human chart's own bar lines, one chart at a time. What a player gets goes through more: my tempo grid, the timing model, a density dial, a stamina budget. So I had the whole pipeline write charts from audio for 278 training songs, trained a critic on *those* against the human charts, and scored it on 54 held-out songs.

**76%.** And the round-3 critic, shown the same whole charts, was at 47%: what it had learned in the harness said nothing about the product.

Same detective work. Is it reading my tempo grid? I moved the *human* chart onto my grid and asked the critic to tell it from the original: 51%, no. Freezes into taps: 74%. Jumps removed: 76%. Bars shuffled: 75%. Arrows scrambled with the rhythm kept: 56%. So: the arrows. I counted panels.

- First step of the chart on Right: human charts 35%. Mine: **87%**.
- First three steps "Right, Down, Left": **35% of my charts**, across 107 different songs. The commonest human opening is on 7%.

The generator seeded every chart's random draws with the song's seed. The default seed is 0. So every chart of every song had been drawn from the *same sequence of random numbers* since the first version. Not identical charts (the model's probabilities differ from song to song) but the same luck, every time, and that luck happened to like Left-Right back-and-forth and dislike Down. My harness seeded each chart separately, which is why three rounds of critics and every model benchmark were clean.

One line to fix (seed from the title and the level). After it: 67 different three-step openings in 179 charts against a human 79, commonest on 7% against a human 7%; the old judge at 0.66, its lowest. The critic that learned the old charts drops to 67% on the new ones, which flatters the fix; a fresh one trained against the new charts is right 71% of the time, and what it leans on now is the audio, not the arrows.

What I took from it: **test the thing you ship, not the parts in a harness**, and before any clever detector, print the first few tokens of fifty outputs next to each other.

The same morning I finally timed where a song's 62 seconds went instead of guessing. I had twice tried "fewer drafts per level" to go faster. The profile said drafts were nearly free: the time was 7,676 tiny calls to the rhythm model, each re-reading the last 64 bars to write half a bar. Keeping each layer's earlier work and computing only the new half-bar (on the CPU; the calls are too small for a GPU to pay off): 24 seconds, same scores to the sixth decimal while the window is still filling.

## Bonus: how DDR cuts of pop songs are made

I found 67 songs that exist both as a DDR-length cut and as the full track, and matched the audio to recover each edit. Human editors almost always do the same thing: 78% start within the first 15 seconds of the song, 70% run to the last 10 seconds, and the middle gets skipped. Typical cut: the first minute, then jump to the ending ("TiK ToK": 0:00–1:38 + 3:02–3:19). A model trained on those edits could not beat that simple recipe (67% vs 66% overlap with the human cut), so the tool just uses the recipe, splicing on a bar line where the music matches.

## Critic results (official charts, model writing arrows for the same step positions)

| per 100 steps | Basic/Difficult: human / model | Expert/Challenge: human / model |
|---|---|---|
| forced double steps in fast passages | 0.0 / 0.0 | 0.5 / 0.4 |
| crossovers | 0.8 / 0.9 | 4.0 / 3.2 |
| left facing backwards | 0 / 0 | 0 / 0 |
| quick jacks | 0.7 / 1.3 | 3.0 / 2.9 |
| pattern returns when the bar repeats | 21% / 21% | 17% / 16% |

Nobody told it about foot alternation. It picked that up from the charts.

## Where it's still worse than a human

- **Expert charts' fast runs are still longer than human ones** (a typical chart's longest: 10 steps against 5), though the amount of sixteenths is now right.
- **Neighbouring bars were too alike - partly fixed.** I trained a "judge" to tell my charts from human ones using every measure above. It got it right 91% of the time, mostly from one thing: how little the number of steps changed from one bar to the next. Humans switch often between a few clearly different bar rhythms. Five rules and chance tricks all made it worse. What worked was moving up a level: a model that picks a whole bar's rhythm at a time, and is told which of eight "charting styles" (found by grouping real charts) the chart should be in. Each song now draws a style. The judge is down to about 80%, and my charts now agree with a human chart about as much as two humans agree with each other (0.71 vs 0.70) instead of being the average of everyone. A second version of that model works on 48 positions per bar instead of 16, so it can write triplets and swing: on a swung test song half of the hardest chart's steps now sit on the swung off-beats (before: none). It still writes only half as many triplet steps as human charts overall, and mostly in the hard charts.
- **Two rhythm models, different strengths.** The older step-by-step one steps wherever a sound is, at any note value, so it copes with loosely timed vocals and with a tempo grid that's slightly off. The bar-at-a-time one writes cleaner, more varied rhythms but only on its grid. I kept both as a switch.
- **Fixing named flaws didn't move the overall judge.** A late round fixed half a dozen specific things (Hard charts running 26 sixteenths in a row where humans average 14, freezes in the wrong places, too many exact pattern copies). Each landed at the human rate on held-out songs. The judge stayed where it was: better on one held-out set, slightly worse on the other. I also fooled myself for an hour by tuning on 30 songs and judging on the same 30.
- **Whole bars repeat less than in human charts.** At the hard levels a busy bar repeats the rhythm of a recent bar 37% of the time against a human 50%. Two rewiring ideas did nothing. Shown a human chart so far, the model is close overall but short in exactly the two decisions that make a whole bar repeat. Next: give it those two facts as inputs and retrain.
- **A critic trained on whole charts is still right about three times in four**, and it listens to the audio, which the earlier ones never did. What it hears is the next thing to find.
- About 1 song in 8 gets half/double BPM or a flawed grid. No mines, stops, BPM gimmicks or doubles.
- **Intensity is still just loudness.** The new "follow the song" step knows how loud each instrument is, not tension or lyrics, and "follow the vocal" only starts when the drums drop out.
- Matching a human chart is not the same as being fun. One person has played a few on a keyboard; nobody on a pad.

## Questions for you

- What's the first thing you'd check to decide whether a generated chart is trash?
- Charters: is "bring the pattern back, often mirrored" something you do on purpose? The data says yes, about 1 bar in 5.
- Would anyone want to try charts for a few songs and tell me what feels wrong?

Credits: charts from the step artists of the packs on StepMania Online (used for training only, nothing redistributed); the "Beat This!" beat tracker; the `simfile` library; Dance Dance Convolution as the baseline.
