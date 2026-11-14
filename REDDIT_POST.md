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
- **"Only step where something audibly starts."** Asking for a level 13 on a slow hip-hop track used to fill it with steps on silence: 88% of steps sat on a sound at level 1, only 49% at level 13+. Human charts keep 91–99% however sparse the song. Now a sparse song simply tops out at level 7–11.
- **Stop forcing everything onto straight 16ths.** On swung songs that dragged steps up to 40 ms off the sound. Steps are now written at whatever note value is closest to where they're played.
- **Memory for rhythm.** Handed the human charter's real history, a simple predictor made over a quarter fewer mistakes guessing their next step. First attempt at using that was a failure: running on its *own* history it scored worse than no memory at all (0.763 vs 0.780), because its small mistakes fed back into its memory. Retraining it on charts it had written itself fixed that. In the full pipeline (audio in, chart file out) the score went from 0.74 to 0.77, and Basic charts went from 13% 8th notes to 6% (human: 5%).
- **Memory for arrows.** On Expert/Challenge charts the old arrow model brought a pattern back for a repeated bar only 6% of the time; human charts do it 17% of the time (more often mirrored than copied). The model could only look back about 20 seconds. Showing it "what you did last time it sounded like this" got it to 16%. In full generated charts that still fell short, until I added a rule that decides per bar instead of per step: a bar that repeats a recent rhythm is sometimes written as its mirror image. Mirrored repeats went from 9% to 16% of such bars (human: 21%).

## Dead ends

- **Better ears.** I tried feeding it a speech-recognition model's view of the vocals, separated drums/bass/vocals, and pitch tracking. Errors dropped by less than 1%, score unchanged. Reason: it already steps on the same instruments humans do. 89% of human steps and 89% of its steps sit on a drum hit; 60% vs 59% on a vocal sound.
- **"Low notes left, high notes right."** Some guides teach this. In official charts the arrow follows the pitch 50.3% of the time. A coin flip.
- **"Jumps go on the loud hits."** True at first glance, but only because jumps are on the beat. Compare on-beat steps with each other and the difference nearly vanishes.
- **Training more on "better" charts** (official charts shown three times as often): +0.003. Noise.
- **Song shape.** I expected to need something for build-ups and climaxes. But two human charts of the same song only agree on where the busy sections are at 0.38–0.48 (1 = same shape), and the model agrees with a human at 0.35–0.45. Nothing to fix.
- **Smaller ones:** a longer listening window, averaging two models, letting similar bars vote on each other: all nothing. A "more jumps" nudge produced charts that were 40% jumps.
- **Bugs worth confessing:** freezes that never ended; a duplicate check that thought every song with a Japanese title was the same song; and my own chart critic miscounted bar lines in generated charts, which for a day made it look like the model repeated rhythms half as often as humans. I built three fixes for a problem that wasn't there. (Measured properly: 29 repeated-rhythm bars per chart for both.)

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

- **Expert charts don't breathe.** The longest unbroken run of 8ths-or-faster averages 116 steps in mine against 62 in human charts, with fewer rests (2.0 per 100 beats vs 3.2). Humans use 16ths as short bursts; mine come in long runs. A third of its jumps are jammed into fast runs (humans: 15%). Two attempts to fix this failed.
- **Neighbouring bars are too alike.** I trained a "judge" to tell my charts from human ones using every measure above. It gets it right 88% of the time (50% would be a coin flip), and it leans mostly on one thing: how much the number of steps changes from one bar to the next (1.12 in human charts, 0.88 in mine). Humans switch often between a few clearly different bar rhythms; mine writes stretches of near-identical bars. I tried five ways of adding variety by rule or by chance. All five made the judge's job easier.
- **Every chart is "average".** Human charts vary twice as much in how jump-heavy or freeze-heavy they are, and the song itself explains under 10% of that. It's the charter's style, which the model averages away.
- About 1 song in 8 gets half/double BPM or a flawed grid. No mines, stops, BPM gimmicks or doubles.
- Matching a human chart is not the same as being fun. These are barely play-tested, and not on a pad.

## Questions for you

- What's the first thing you'd check to decide whether a generated chart is trash?
- Charters: is "bring the pattern back, often mirrored" something you do on purpose? The data says yes, about 1 bar in 5.
- Would anyone want to try charts for a few songs and tell me what feels wrong?

Credits: charts from the step artists of the packs on StepMania Online (used for training only, nothing redistributed); the "Beat This!" beat tracker; the `simfile` library; Dance Dance Convolution as the baseline.
