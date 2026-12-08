# I built a free site that writes DDR / StepMania charts for any song you give it (levels 1-19, all in your browser). What worked, what didn't

**Try it: https://stepchart.pages.dev**

Drop in an audio or video file. On my Mac a 4-minute song gets all 19 levels in about 13 seconds. Then play it in the browser (arrow keys or WASD, or tap on a phone), or download a song folder for StepMania, ITGmania or Project OutFox. You can also cut a song down to the parts you want; a music video keeps its picture, in the player and in the download. Everything runs in your browser, so your audio never leaves your device. The first visit downloads about 57 MB of models.

**TL;DR**

- You can pick from five "writers" and compare them on the same song: Classic, Breather, Steady, Flow and Smooth (the default).
- Trained on about 11,700 songs and 38,000 charts from StepMania Online packs: official arcade DDR, home DDR, ITG and community packs. About 1,150 songs were held out and never trained on.
- On held-out arcade songs, its steps line up with the official chart about as well as two different human charts of the same song line up with each other. That turned out to be a low bar.
- A classifier can still tell its charts from human ones, and it has known weak spots (list below).
- I built it over about three weeks with heavy help from an AI coding assistant.
- Code (MIT licence): https://github.com/SkyeNygaard/stepchart. Trained models: https://huggingface.co/skyenyg/stepchart

## How it works

1. **Beat grid.** A pretrained beat tracker (Beat This!) finds the beats. I fit a steady BPM to them and slide the grid onto the audio.
2. **Rhythm.** One network listens to the song and writes each level half a bar at a time. It picks from rhythms that appear in human charts, including triplet and swung ones. It sees what it has already written and can look back at the earlier bar that sounded most like this one. It's told the level and the usual pace for that level. It draws from its prediction instead of always taking the safest choice, so charts vary the way different charters do.
3. **Arrows.** A second network picks panels, jumps and where freezes go, one step at a time, looking at what it has already written. A small third one decides how long each freeze lasts.

All of it is exported to run in the browser (ONNX Runtime Web and Pyodide).

The five writers are the same design, trained with different extras:

- **Classic:** the first version. It's the busiest and keeps stepping through quiet breaks.
- **Breather:** takes a break when the music does.
- **Steady:** shorter bursts of fast steps, and the same chart whether a recording is loud or quiet.
- **Flow:** varies its rhythms more and repeats itself less.
- **Smooth:** Flow with the too-fast flurries removed (more on that below).

## How close is it to a human?

**Overlap with the official chart.** I counted how many of its steps land within 20 ms of a step in the official chart, with extra and missing steps both counting against it. Flow scores 0.74 on 62 held-out arcade songs.

The catch: I found 97 cases where two people charted the same song at the same difficulty, and they only agree at 0.70. So past a point, "matches the official chart" stops meaning "better chart".

**A detector.** I trained a classifier to tell my charts from human charts of the same songs. It scores about 0.72, where 0.5 means it can't tell them apart and 1.0 means it always can. So the charts are still recognisably machine-made.

## Things I learned

**"Spam" isn't steps per second.** I rated one chart 2 stars (FEEL., level 12): "way too many notes in quick succession". At 3.7 steps a second, it was no busier than two charts I'd rated 5 stars (both 3.8). What separated them was 5 or more steps inside half a second. FEEL. had that 6.7 times a minute, the 5-star charts 0 and 0.5.

Underneath were steps closer together than a 16th note. Official arcade charts at levels 13-15 have them in about 7% of charts. Community and ITG charts, which are most of the training data at those levels, have them in 27-46%. So my writers learned them from there.

The fix was to tell the writer, for each training chart, how often that chart uses them, and at writing time tell it "none". That's Smooth. At levels 13-15 it puts 3.1 such steps in every 1,000, against Flow's 17.9 and official arcade's 7.1. A stray one still shows up in many charts.

**Every chart started Right, Down, Left.** I trained a critic to tell finished charts from human ones, and it kept winning. The cause turned out to be the arrows. 35% of my charts opened Right-Down-Left, across 107 different songs; the most common human opening is on 7% of charts.

Every chart of every song had been drawn from the same sequence of random numbers since the first version. It was a one-line fix. Lesson: before building clever detectors, print the first few steps of fifty outputs side by side.

**My quality judge preferred random arrows.** I finally tested it by handing it human charts I had wrecked on purpose. It rated random arrows as more human than real charts. It had learned my generator's fingerprints, not quality. Check the checker.

**Music videos aren't songs.** I mostly feed it unedited music videos, with talking, skits and applause. No training song has any of that, so there was nothing to imitate.

I spliced made-up "no music" stretches into the training songs. Now the later writers mostly wait for the music to start, about 8-9 seconds after Classic's first step on my videos. They also mostly rest in breaks: in one 40-second talking break at level 13, Classic wrote 154 steps and Flow 54. But loud noise still gets charted like music. 30 seconds of white noise gets a full chart.

## Where it's still worse than a human

- **Talking, applause and noise sometimes get steps.** See above.
- **Endings.** It keeps stepping through some fade-outs (38 steps in the last 10 seconds of one song), and on another it stops 30 seconds early.
- **Long fast runs.** At Hard and Challenge, its longest run of 16ths is about 11-14 steps, against about 8 in human charts.
- **Repeats.** It brings a bar's rhythm back less often than human charters do.
- **No mines, stops, doubles or gimmick BPM changes.**
- **Levels are approximate.** At the same number, the other writers put down about 9% fewer steps than Classic.
- **Phones.** Writing works but is slower than on a computer. Playing a busy chart was choppy on my phone; I've since made drawing about 3 times faster, but a computer still plays smoother.
- I've only played it on keyboard and phone, not on a pad.

## Questions for you

- Which writer feels best, and on what song? After each song there's a rating box (stars, a few tags, a note). It sends those, the chart, the song's title and artist as read from the file, its length and tempo, a fingerprint of the file, your score and settings, and a random ID. Never the audio, and your internet address isn't stored. Sending a rating also runs Cloudflare's bot check (Turnstile), to keep out scripted ratings.
- What's the first thing that tells you a chart was made by a machine?
- Pad players: if you download a song folder and play it in StepMania or ITGmania, what feels wrong?

Credits: the step artists of the packs on StepMania Online (used for training only, nothing redistributed), the Beat This! beat tracker (CPJKU), the `simfile` library, ONNX Runtime Web and Pyodide.
