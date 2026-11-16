# Turning songs into rhythm-game charts: what others have built and found

Written 2026-11-15 for ddr-chart-gen. Web reading only; nothing was run. Every claim carries a tag:
**[read]** = I opened the source during this review and the claim comes from it; **[recalled]** = from memory or
from a second-hand mention, not checked against the source. Most pages were read through a tool that fetches a page
and extracts the requested facts, so a [read] number is worth re-checking before it goes into anything public. Four
papers were read as full text (Tensor Hero, GOCT, AutoOsu, most of Mania Archetype).

Words used below. *Agreement score*: 0 to 1, how well generated note times match one human chart, counting both
missed and extra notes (papers call it F1 or F-score; the timing tolerance differs per paper). *Step by step*: the
model writes one item at a time, each depending on what it already wrote. *All at once*: every position is decided
together. *Spectrogram*: loudness per pitch band over time. *CNN*: a network that looks at small windows of the
spectrogram. *LSTM / GRU*: older networks that read a sequence in order with a short memory. *Transformer*: the
network type behind current language models; it can look at any other part of the sequence. *Diffusion*: starts from
noise and cleans up the whole chart in repeated passes. *Guidance*: run the model with and without an instruction
and push the result further in the instruction's direction (our `bars_guide`). *Stems*: the song separated into
drums, bass, vocals and the rest.

## 1. What the field has learned

1. Nearly everyone splits the job in two: *when* a note falls (a listening problem) and *which* note it is (a pattern problem). One model for both failed on small data (Tensor Hero) or barely beat a model that never hears the song (audio2chart). [read]
2. The time grid matters more than the network. Feeding the audio resampled to the beat, not to the clock, is the most often repeated win (GOCT, GenéLive, DDCL/ITGPT, smlab); many hobby tools simply ask the user for the tempo. [read]
3. Easy charts are the hardest to place: few notes, chosen by the beat rather than by a sound. Telling the model where the beats are fixes much of it (GenéLive). [read]
4. Data beats model size. A transformer lost to the 2017 CNN on about 100 songs and won on 2,000 (GOCT); nine times the size bought under one point (audio2chart). [read]
5. Style is steered by telling the model who or what: charter, year, tags, pattern type, strengthened with guidance and randomly withheld in training (Mapperatorinator, MuG Diffusion). [read]
6. Following the song's shape over minutes is the least solved part. A few systems give the model section or "how hard right now" information (GenerationMania, Beat Saber Automapper, smlab, ITGPT); none reports a measured gain in how well a chart follows the song's arc. [read]
7. Playability is enforced by rules while writing, wherever it is taken seriously: left alone, models over-use holds, favour some lanes and write things two feet or one hand cannot do (smlab, midmid3, GenerationMania). [read]
8. Measuring quality is the field's weak point. Most work reports agreement with one human chart, which punishes equally valid charts; very few had people play. Two popular stand-in measures were shown to point the wrong way (ChartGenEval). [read]
9. Guitar Hero has a thin literature: one student capstone (2022), two single-author preprints (2025, 2026) and a handful of hobby models. No peer-reviewed paper, no Stanford class project and nothing on Fortnite Festival turned up in my searches. Choosing the lane is the unsolved part. [read]
10. All-at-once generators (diffusion, fill-in-the-blanks) exist for osu! and Guitar Hero but come with little documentation and no published test. [read]

## 2. The works

### Dance games (and one closely related onset paper)

**Dance Dance Convolution (DDC)**, Donahue, Lipton, McAuley, 2017. https://arxiv.org/abs/1703.06891 · code https://github.com/chrisdonahue/ddc [read]
- Hears: spectrogram, 80 pitch bands at three window lengths, every 10 ms, 150 ms of context. Told: difficulty (5 classes); for one dataset also the charter.
- Writes: (a) a step-or-not score every 10 ms, then peaks above a per-difficulty cut-off; (b) one of 256 arrow combinations per step, step by step, from an LSTM that does not hear the music, only the gaps between steps and (when a human supplies the tempo) the position in the beat.
- Data: 90 songs / 450 charts by one charter, and 133 songs / 652 charts from In The Groove; each chart also mirrored three ways.
- Tested: agreement 0.68-0.70 averaged per chart; 0.84 on the hardest charts and 0.39 on the easiest. Arrow choice 61% right for the single charter, 45% for mixed charters. A demo survey: 22 answers, 3.87 out of 5.
- Admits: letting the arrow model hear the audio over-fitted; no beat grid for new songs; one end-to-end model was judged impractical because 97% of time slots are empty.

**Dance Dance Gradation**, Tsujino & Yamanishi, 2018. https://ifip.hal.science/IFIP-LNCS-11112/hal-02128628 (blocked automated reading; this entry is from abstracts quoted by a search engine) [recalled]
- Learns how an easier chart relates to a harder one and thins a hard chart into easier ones, including in-between levels. Reported 0.69 agreement on step placement for the easiest level.

**Dance Dance ConvLSTM (DDCL; ConvLSTM = a CNN and LSTM fused into one layer)**, O'Malley, 2025. https://arxiv.org/abs/2507.01644 · code https://github.com/miguelomalley/DDCL [read]
- Same two stages as DDC, but the audio is cut at 32 points per beat (tempo from the ArrowVortex editor's detector) and the model is told tempo and a fine level number. Placement is 48 yes/no slots per beat.
- Tested on the 90-song single-charter set only: agreement 0.72 against 0.58 for their rebuild of DDC; arrows 58% against 50%. No players. Level-1 charts score about 0.15.

**ITGPT**, O'Malley, July 2026. https://arxiv.org/abs/2607.14148 · code https://github.com/miguelomalley/ITGPT [read]
- Placement: a transformer that sees the whole song at once (up to 2,000 beats) through layers that summarise beats, bars, 4-bar and 8-bar phrases; it also predicts how dense each stretch is. Arrows: step by step, hearing the audio.
- Tricks worth noting: in training the arrow model also has to predict the next three steps; up to 20% of its own history is blanked; when writing, the unlikeliest choices (the last 10% of probability) are cut off and exact repeats of 4-8 steps inside the last 20 are penalised.
- Data: 253 songs / 952 charts, one charter. Agreement 0.78 against 0.70 (DDCL) and 0.50 (DDC rebuild); arrows 59% against 55%. No players; holds worse than DDCL.

**GenéLive!**, Takada and others (KLab), AAAI 2023. https://arxiv.org/abs/2202.12823 · code https://github.com/KLab/AAAI-23 [read]
- A phone idol game, but also tested on DDC's dance data. Placement only. Hears a 229-band spectrogram; told the difficulty and a "beat guide" (2 on a bar's first beat, 1 on other beats, 0 elsewhere).
- Four CNN stacks that each blur time by a different amount (32 ms to 4 s) feed a two-direction LSTM. In early tests this beat a transformer.
- Tested (50 ms tolerance): 0.80 against DDC's 0.75 on their game. Without the beat guide 0.76, and the easiest level of a second game fell from 0.69 to 0.45.
- The only production report in the field: artists start from its drafts, time per song went from about 40 to about 20 hours, and in a worked example they kept 119 of 166 generated notes.

**smlab**, Andrew Udvare, Aug-Nov 2026 (hobby, the closest thing to our system). https://pypi.org/project/smlab/ · docs https://smlab.readthedocs.io/ [read]
- Hears: stems plus the mix, as spectrograms resampled to 24 slots per beat. Told: difficulty name, rating, rating scale, play style (feet / hands / keyboard) and note rate, applied so that the rating can switch whole stems up or down.
- One shared listener with attention inside 192 slots and across about 100 bars ("a chorus can look at the last chorus"); a placement part and a step-by-step panel part.
- Findings: a plain table of "how often is there a step at this bar position" scored 0.978 on their placement measure against 0.986 for the first model, so they now score only *within* one bar position. The model's placement is written as a correction to that table, and only a quarter of the table is used when writing (at full weight, 16ths were 1.3% of steps against 13.2% in real charts).
- Rules while writing, each read off the corpus: same panel no faster than 150 ms, jumps no closer than 130 ms to the previous step, holds capped at 4% (unchecked, the model used eight times as many), crossed-leg steps rationed, a nudge against over-used panels, note rate within stamina limits over 1 s and 10 s. Rests are tidied to start and end on bar lines (humans: 29%; raw model: 9.5%).
- No test of chart quality; one song in eight gets the wrong tempo.

**AutoStepper** (phr00t, hobby). https://github.com/phr00t/AutoStepper [read] Rule-based, no learning; finds tempo itself, with a tap-along fallback; writes all difficulties with holds and jumps. The README does not say how steps are chosen.
**StepCOVNet** (cpuguy96, hobby). https://github.com/cpuguy96/StepCOVNet [read] DDC-style pair of models (CNNs and transformers); reports no results.

### osu!, mania, taiko, Beatmania

**GOCT, "Beat-Aligned Spectrogram-to-Sequence"**, Yi, Lee, Lee, 2023. https://arxiv.org/abs/2311.13687 · https://stet-stet.github.io/goct [read, full text]
- Hears four beats of spectrogram sampled at 48 points per beat whatever the tempo. Writes the notes of the last two beats as pairs of symbols (position 0-95, then one of 80 key actions), step by step. Told a difficulty number. Small transformer (3 layers); bigger did not help.
- Data: 2,004 songs / 6,781 four-key osu!mania charts, kept from 3,166 / 14,648 after dropping odd tempo changes and extreme density.
- Tested: 0.846 on osu!mania against 0.839 for DDC's model. On DDC's small dance sets it *lost* (0.705 against 0.756) until it was first trained on osu!mania and then on the dance data (0.789). The same model fed clock-time audio fell apart on fine notes: triplets 0.09 against 0.59, 16ths 0.48 against 0.64.
- Admits: fails badly on very sparse, easy dance charts.

**AutoOsu**, Lee & Jeong, 2023. https://github.com/issyun/AutoOsu [read, full text] CNN plus two GRUs trained together so the key-choosing part also hears the audio; told beat number, position in the beat and star rating. 400 hand-picked songs. Scores no better than the split version; the authors say holds and chords land on musical events more often. Needs tempo and first beat typed in.

**Mania Archetype**, Wang, Huang, Li, 2024. https://doi.org/10.54941/ahfe1005000 [read, most of the text] Key choice only, CNN + LSTM, 120 well-rated charts at 150-170 beats a minute. Inputs chosen from interviews with two charters (the last three notes and their lanes). Eight experienced players rated placement, patterns and playability against DDC; I did not get to the result numbers.

**Mapperatorinator** (OliBomby; builds on **osuT5**). https://github.com/OliBomby/Mapperatorinator · https://github.com/gyataro/osuT5 [read]
- The largest public system: 219 million weights, a speech-recognition-style listener and step-by-step writer; hears 16.4 s at a time with 90% overlap and each window starts from the previous window's notes. Writes events only where something happens, times in 10 ms steps. All osu! modes.
- Told: mode, star difficulty, charter ID, year, pattern tags, and more; each is randomly replaced by "unknown" in training. Guidance strengthens charter and tags, and tags can be given as things to avoid. Can write the tempo map itself; the careful mode does so 20 times and averages.
- About 5,700 GPU hours. No published test numbers. Admits it ignores a requested style that does not fit the song.

**osumapper** (kotritrona). https://github.com/kotritrona/osumapper [read] Older: a CNN+LSTM decides note or not on a user-supplied tempo grid, two small networks trained against each other (one proposes, one judges) place the cursor. Style comes from whichever maps you train it on. No tests.
**osu-dreamer** (jaswon). https://github.com/jaswon/osu-dreamer [read] Diffusion over a whole map; told five difficulty settings; no released weights or tests. It treats a map as continuous curves over time [recalled].
**MuG Diffusion** (Keytoyze). https://github.com/Keytoyze/Mug-Diffusion [read] Four-key charts by a modified image-diffusion model that also takes audio. Told: difficulty on two community scales, share of long notes, and named pattern types (stream, jumpstream, chordjack, stamina, technical). Four charts for a 3-minute song in about 30 s on a small GPU. No paper or test found. The chart is squeezed into a compact code first [recalled].
**BeatLearning / BEaRT** (sedthh). https://github.com/sedthh/BeatLearning [read] Fill-in-the-blanks model over 100 ms symbols, written left to right with a look ahead at the audio; 1, 2 or 4 lanes; unfinished, and points users to Mapperatorinator.

**GenerationMania**, Lin, Xiao, Riedl, 2019. https://arxiv.org/abs/1806.11170 · https://github.com/xxbidiao/GenerationMania [read]
- Beatmania: the song arrives as separate sound samples and the model decides which the player plays. Told the position in the beat, a running "how hard is it right now" curve borrowed from osu!'s difficulty formula, and a summary of what was playable over the last 2-32 beats.
- 366 songs / 1,454 charts. Agreement 0.70; the hardness curve was worth 8% of it; plain networks with these summaries beat an LSTM (0.56). Lane choice is a network plus rules and was not tested.

**TaikoNation**, Halina & Guzdial, 2021. https://arxiv.org/abs/2107.12506 · https://github.com/emily-halina/TaikoNationV1 [read]
- One model for timing and note type every 23 ms; sees its last 15 outputs; predicts four slots ahead and averages the overlapping guesses, which the authors say favours longer patterns. 100 hard charts.
- Tested by counting which 8-slot patterns occur: it covers 94% of the patterns humans use against 83% for DDC, while placing notes slightly less accurately. No players.

### Beat Saber and VR

**DeepSaber** (OxAI). https://github.com/oxai/deepsaber [read] Two stages after DDC: when, then which block out of the commonest block layouts, with a search over several candidate sequences. Dials for note threshold and randomness. Second version trained on a "more curated" set. No tests.
**Beat Sage** (Donahue & Agarwal, 2020). https://beatsage.com · press: https://uploadvr.com/beat-sage-ai-beat-saber-custom/ [read, press only] Two networks, when and which, trained on human levels. Best on pop with a strong beat; ballads and rock come out odd or dull.
**InfernoSaber** (fred-brenner). https://github.com/fred-brenner/InfernoSaber---BeatSaber-Automapper [read] Separate learned stages for intensity, timing, position, direction and more, with rule-based clean-up between them; one continuous difficulty dial (level 5 aims at 5 notes a second). No tests; the design notes could not be reached.
**Beat Saber Automapper** (Kwoolford). https://kwoolford.github.io/project/beatsaber-automapper/ [read] Three transformers (when, which, lights) on a shared listener trained from scratch. Every stage is told difficulty, genre and *song-structure features*: loudness, onset strength, energy per band, which section this is and how far through it. Training also penalises awkward hand movement. No numbers.
**Level generation for rhythm VR games**, Rizhko, 2023 (bachelor's thesis, the game Ragnarock). https://arxiv.org/abs/2304.06809 [read, abstract only] Pulse detection for timing, a GRU for placement.

### Guitar Hero, Clone Hero, YARG

**Tensor Hero**, Waissbluth, Carr, Popescu, Hu (UC Berkeley capstone, 2022). https://www.ischool.berkeley.edu/sites/default/files/sproject_attachments/tensorhero_capstone.pdf [read, full text]
- Hears the "other" stem (where the lead guitar usually ends up), 512-band spectrogram every 10 ms.
- Their first model (when and which together) did not train: 28.6 hours of data, and guitar notes have soft starts. They ended with a hand-made onset detector for timing and a small transformer for lanes.
- Lane idea, "contour": predict the note's *shape* (single, which kind of chord) and how far it *moves* from the last note (-4 to +4), not the lane itself, because a rising melody can sit on any rising run of buttons.
- Easier levels: tables, counted from 124 official songs, of what each Expert note becomes (or that it is dropped); 14 / 24 / 32% of notes go for Hard / Medium / Easy. No holds, no hammer-ons.
- Data cut to 450 rock songs with a clear lead guitar after a broad set failed. No agreement numbers reported.

**audio2chart**, Tripodi, Nov 2025. https://arxiv.org/abs/2511.03337 · https://github.com/3podi/audio2chart [read]
- Hears a pretrained audio compressor's codes (Encodec). Writes one symbol per 20 or 40 ms slot: empty or one of 63 button combinations, step by step. About 10,000 community songs, 70% Expert.
- Tested by next-symbol accuracy on real notes: 75.2% for a small model that never hears the song (and does not have to place notes in time), 75.3% hearing it (25 million weights), 76.1% at 227 million.
- No holds, hammer-ons or difficulty control; no players.

**STRUM**, Opria, May 2026. https://arxiv.org/abs/2605.12135 · https://github.com/opria123/strum [read]
- A transcription pipeline: six stems, then per instrument an onset detector; guitar and bass get a pitch tracker and a rule that maps pitch to five lanes around the current key; vocals come from speech recognition.
- Tested on 29 songs (100 ms tolerance): drums 0.84, bass 0.69, guitar 0.65, vocals 0.54. Guitar lanes match the human chart about 20% of the time: human lane choice is ergonomic, not pitch-true.
- Useful aside: only 89% of human drum notes lie within 100 ms of any audible onset. No lower difficulties.

**CloneCharter** (thejorseman). https://huggingface.co/thejorseman/CloneCharter [read] 8 million weights; per beat it gets a pretrained music model's description (MERT) plus a spectrogram and the tempo; writes beat and bar markers, waits, 31 note shapes, hammer-on / tap / forced-strum marks and holds. Told instrument and difficulty. About 42,600 charts. No tests.
**Tab Hero** (MattGroho). https://huggingface.co/MattGroho/tab-hero [read] 150 million weights; hears the matching stem; each note is four symbols (time gap in 10 ms, button set, modifier, hold length). Told difficulty and instrument. No tests.
**midmid3** (markury). https://huggingface.co/markury/midmid3-19m-0326 [read] Fill-in-the-blanks on a 16th-note grid from the Beat This! tracker: all slots start blank and are filled in over 12 passes. Hears MERT plus loudness and brightness per slot; told difficulty. Trained on official Guitar Hero games only. Lane limits and note spacing per difficulty are rules afterwards. Its author calls it "pretty mid".
**Fretformer / AutoChart** (2026, paid service). https://huggingface.co/Dvaro/autochart-models [read] Stems, then Beat This!, then a note model told the difficulty, with dials for speed, chords, technique, hand movement and repetition. No tests.
**Audio2Hero** (Banaag & Gubski). https://huggingface.co/mb6611/audio2hero [read] A pop-to-piano transcription model retrained for charts; the description is otherwise empty.
**EasyChartGenerator** (eerovil). https://github.com/eerovil/EasyChartGenerator [read, source code] Rules only, Expert to easier: Easy keeps notes on the main beats, first note of a chord, three lanes; Medium adds the half beats, two-note chords, four lanes; Hard keeps the 8th-note grid. Each relaxes after a long gap.

### Measuring charts

**ChartGenEval**, Lin, July 2026. https://arxiv.org/abs/2607.12857 · https://github.com/JacobLinCool/ChartGenEval [read]
- Argues that agreement with one human chart measures copying, not quality, and scores separate things instead: timing against the song's grid, whether note sequences look familiar, repetition, note rate and sudden density spikes, each against the middle 80% of human charts of that level.
- Each measure is first tested on human charts damaged on purpose in graded doses (timing jitter, whole-chart shift, shuffled notes, a short loop repeated, shuffled bars, doubled rate, inserted bursts). A measure is trusted only if it worsens as the dose rises.
- Two common measures failed: a pattern model was 37% *less* surprised by charts whose patterns had been rewritten into the commonest ones, and "self-similarity" rose 62% when a chart collapsed into a loop. Measures that look only at the notes cannot see a whole chart shifted by 60 ms.
- Taiko only; five public generators profiled; no players.

## 3. Comparison

| work | audio input | told | output form | model type | evaluation |
|---|---|---|---|---|---|
| DDC 2017 | spectrogram, 10 ms | difficulty, charter | step score per 10 ms; 256 arrow combos | CNN+LSTM; LSTM step by step | agreement 0.68-0.70; 22-person survey |
| Dance Dance Gradation 2018 | chart of a harder level | level | easier chart | sequence network [recalled] | agreement 0.69 [recalled] |
| DDCL 2025 | spectrogram, 32 per beat | tempo, level | 48 slots per beat; 256 combos | CNN+LSTM hybrid; step by step | 0.72 vs DDC 0.58; no players |
| ITGPT 2026 | spectrogram, 32 per beat | tempo, level | same | transformer, whole song at once; arrows step by step | 0.78 vs 0.70; no players |
| GenéLive! 2023 | spectrogram, 32 ms | difficulty, beat guide | note score per frame | multi-scale CNN + LSTM | 0.80 vs 0.75; artists' hours halved |
| smlab 2026 | stems + mix, 24 per beat | rating, style, note rate | correction to a position table; panel rows | transformer; panels step by step + rules | placement within bar position only |
| GOCT 2023 | spectrogram, 48 per beat | difficulty | (position, action) pairs | small transformer, step by step | 0.85; transfer to dance 0.79 |
| AutoOsu 2023 | spectrogram, 10 ms | beat position, stars | 256 combos per frame | CNN + two GRUs | no measurable gain |
| Mania Archetype 2024 | spectrogram, 23 ms | last 3 notes | 4 lanes, each on/off/hold | CNN + LSTM | 8 players vs DDC |
| Mapperatorinator | spectrogram, 16 s windows | mode, stars, charter, year, tags | events, 10 ms | 219M transformer, step by step | none published |
| osumapper | sound spectrum | tempo grid (user) | note types; cursor | CNN+LSTM; two rival networks | none |
| osu-dreamer | not stated | 5 difficulty settings | whole map | diffusion | none |
| MuG Diffusion | "audio waves" | 2 difficulty scales, long-note share, pattern types | whole 4-key chart | diffusion | none |
| BeatLearning | spectrogram | lane count | 100 ms symbols | fill-in-the-blanks transformer | none |
| GenerationMania 2019 | per-sample sound class | beat position, hardness curve, 2-32 beat summary | play or not; 8 lanes | plain network + rules | 0.70 |
| TaikoNation 2021 | spectrogram, 23 ms | own last 15 outputs | 7 note types x 4 slots | CNN + LSTM | pattern overlap 94% vs 83% |
| DeepSaber | spectrogram | difficulty | when; block layout | DDC-like; search over sequences | none |
| Beat Sage | audio | difficulty, modes | when; block type | two networks | press reviews |
| InfernoSaber | not stated | difficulty dial | staged, incl. intensity | several small models + rules | none |
| Beat Saber Automapper | own listener | difficulty, genre, section features, charter group | when; 183 symbols; lights | three transformers | none |
| Tensor Hero 2022 | "other" stem | - | onsets by rule; shape + movement | small transformer for lanes | none reported |
| audio2chart 2025 | compressor codes | - | 63 combos per 20-40 ms | 25-227M transformer, step by step | 75.3% vs 75.2% deaf |
| STRUM 2026 | 6 stems | - | transcription to lanes by rule | onset networks + rules | guitar 0.65; lanes 20% |
| CloneCharter | MERT + spectrogram per beat | instrument, difficulty | 187 symbols | 8M transformer | none |
| Tab Hero | stem spectrogram | instrument, difficulty | 4 symbols per note | 150M transformer | none |
| midmid3 | MERT on 16th grid | difficulty | 32 combos per slot | 19M, all at once in 12 passes | none |
| Fretformer | stems + beat tracker | difficulty, 5 dials | chart file | not stated | none |
| EasyChartGenerator | Expert chart | target difficulty | easier chart | rules | none |
| ChartGenEval 2026 | - | - | seven scores | measurement, tested on damaged charts | 80 songs; no players |

## 4. Ideas we could take, ranked

Ranking is my judgement (speculation), not a result. Each check is the cheapest test that could kill the idea.
Unless stated, a check needs no GPU.

**1. A blind side-by-side play test.**
- *What:* on benchmark songs, the play page serves the human chart and ours at the same level in random order, unlabelled, and asks which was more fun.
- *Who:* the only quality evidence anyone trusts came from people: DDC's 22-person survey, Mania Archetype's eight players rating placement / patterns / playability, GenéLive's count of how many generated notes artists kept (119 of 166). [read]
- *Why us:* "nobody has run a real play test"; the judge and the overlap score both stopped being informative (Known limits).
- *First check:* five songs, two levels, three players, using the rating box that already exists. If players cannot tell or prefer ours at easy levels, effort belongs at the hard levels only; if humans win everywhere, the notes say where.

**2. Damage human charts on purpose and see what our judge and critic notice.**
- *What:* take held-out human charts, apply graded damage (jitter of 10/20/30 ms, a whole-chart shift, a short loop repeated, bars shuffled, bursts inserted, 16ths run together), and check each critic measure and the judge move the right way, dose by dose. Add smlab's check: how well does a plain "how often is there a step at this bar position, at this level" table score on our timing measure?
- *Who:* ChartGenEval; smlab (table 0.978 against model 0.986). [read]
- *Why us:* the judge decides what gets adopted, and the README records three measuring mistakes already (undercounted repeats, half-tempo runs, a 30-song tuning set). If the judge barely reacts to "long runs" damage, the 80% is about something else.
- *First check:* one script over `runs/endtoend_*.json`, about an hour of CPU.

**3. A stamina budget enforced while the bar rhythm is chosen.**
- *What:* for each level, read off human charts the most fast notes (16ths or quicker) found in any 2-beat, 1-bar and 4-bar window (say the 95th percentile) and forbid bar rhythms that would exceed it.
- *Who:* smlab applies exactly such corpus-derived limits as hard rules (1 s and 10 s note-rate windows, 150 ms same-panel limit); ChartGenEval scores a "density spike limit"; ITGPT penalises repeated 4-8 step figures. [read]
- *Why us:* hard charts' longest fast run is 10 against the human 5, and both earlier fixes worked through rewards or hints, not a limit (Results 14, 15; the bar model alone already writes human-length runs).
- *First check:* compute the human limits; count how many generated bars break them and whether those bars are the ones inside the over-long runs. If yes, re-write five validation songs with the mask and compare run length and step count.

**4. Learn the density plan instead of adding loudness by hand.**
- *What:* a small model that predicts, per 4-bar section, how much busier or sparser than the chart's own average a human chart is, from stem loudness, how far through the song and section we are, whether the section has been heard before, and the level; its output replaces the hand-made `dynamics` curve.
- *Who:* Beat Saber Automapper feeds section number and progress to every stage; ITGPT's placement model has a second output that predicts density; GenerationMania's "how hard right now" curve was worth 8% of its score; InfernoSaber has a learned intensity stage. [read]
- *Why us:* "charts were flat in intensity"; human charts vary 20-40% more between sections than the timing model expects, and loudness explains only part (Results 15). Section moods drawn at random were rejected (Results 11); this is predicted from the song, not drawn.
- *First check:* boosted trees on cached features of the 770 validation charts: how much of the section-to-section variation is predicted by the timing model's expectation alone, plus stem loudness, plus the section features. If the last step adds little, the hand rule is as good as it gets and this is dropped.

**5. Borrow ears from a game whose charts follow melody and voice.**
- *What:* our timing model follows drums because dance charts do. Guitar Hero charts follow the lead melody and osu! maps often follow the vocal [recalled]. Use a public model from one of those games as a second opinion on "is there something to step on here", in place of the syllable rule.
- *Who:* GOCT shows learning carries across games in the dance direction (0.705 to 0.789 after first training on osu!mania); Tensor Hero states guitar charts sit on the melody's note starts; public weights exist for Mapperatorinator (four-key mode), CloneCharter and audio2chart. [read]
- *Why us:* "deaf to a bare vocal", and the current rule only fires when drums drop 13 dB for 4 s. This differs from the rejected attempts (Results 15), which changed what our model *hears*; the limit is what its *labels* follow.
- *First check:* run one public model on King Kunta 2:05-2:25 and three other voice-led passages (one inference each, GPU idle) and count notes on vocal syllables where v3 finds 0-5 per 5 s. Nothing there means the idea is dead for that model.

**6. More charts for the bar model before anything bigger.**
- *What:* the bar model over-fits after 2,000 of 8,000 rounds (Results 12). Train it on a quarter, half and all of the charts and see whether the left-out-song score is still climbing; if so add packs (152 of 9,595 are used) or first train on four-key osu!mania charts.
- *Who:* GOCT (lost on ~100 songs, won on 2,004, gained 8 points on dance data from osu!mania); audio2chart (nine times the weights, under one point). [read]
- *Why us:* rhythm is what gives our charts away (rhythm-only judge 0.74).
- *First check:* three short training runs (GPU, minutes each).

**7. Check whether clock-time listening is what costs us triplets.**
- *What:* compare, from cached timing-model outputs, how often it finds human steps on triplet positions against straight 16ths at the same density.
- *Who:* GOCT's clock-time twin scored 0.09 on triplets against 0.59 beat-aligned; DDCL, ITGPT and smlab all resample to the beat. [read]
- *Why us:* the bar model writes half as many triplet steps as humans (Known limits).
- *Outcomes:* a large gap says a beat-aligned timing model is worth training; no gap says the bottleneck is the rhythm stock (which holds 47% of human triplet bars) and this is dropped.

**8. Let the bar model see both directions.**
- *What:* fill in the surest bars first and the rest over a few passes, so a rest can be placed *because* a burst follows.
- *Who:* midmid3 (12 passes); ITGPT's placement sees the whole song at once; MuG Diffusion and osu-dreamer write whole charts at once. [read]
- *Why us:* hard charts "do not breathe"; our model only looks back.
- *First check:* as in Results 7, a boosted-tree probe: does knowing the human's next two bars improve the guess of this bar's rhythm beyond what the model already sees? Little gain means do not build.

**9. Make the arrow model predict a few steps ahead, and blank part of its history in training.**
- *Who:* ITGPT (next three steps; 20% of history blanked); TaikoNation (four slots ahead, averaged). [read]
- *Why us:* arrows drift when fed their own output (the jump nudge) and figures come back less often than in human charts.
- *First check:* measure whether a4's share of jumps and holds drifts with position in a chart. No drift, no need; otherwise one training run (GPU).

Looked at and not recommended: richer listening bolted on (pretrained music models, stems as inputs) is used by smlab, CloneCharter, midmid3 and Tab Hero, but none reports a measured gain, so nothing contradicts Results 6; beat information, mirroring in training, style codes with guidance and echoing earlier bars are already in; writing the hardest level first and thinning it (Dance Dance Gradation, Tensor Hero, EasyChartGenerator) is the mirror image of what b3 learns; mapping pitch movement to panel movement (Tensor Hero's contour) is cautioned against by STRUM's 20% lane match.

Could not reach: the Dance Dance Gradation paper, InfernoSaber's design notes and Beat Sage's own site (blocked or empty); MuG Diffusion and osu-dreamer document little; no dated source for Rock Band / Harmonix internal tools or Fortnite Festival.
