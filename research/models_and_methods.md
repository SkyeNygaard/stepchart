# Models and methods we could reuse or imitate

Review for ddr-chart-gen, written 2026-11-15. Web reading only: no model was run, nothing else in the repo was touched.

**Tags.** [read] = I opened the page today. Pages came through a tool that summarises them, and for most papers I
opened the abstract or the project's front page, not the full text, so re-check a number before quoting it elsewhere.
[search] = seen only in a search-result summary. [recalled] = from memory, unchecked. [local] = read today in this
repo's code or README. [estimate] = my own arithmetic. "Parameters" are the adjustable numbers inside a model, the
usual measure of its size (M = million). Beat scores "out of 100" count both missed and extra beats.
Every page asked for could be reached. Not stated on the pages opened: the sizes of all-in-one and BEATs, and the
weights' licences of MusicFM, EnCodec and SongFormer. Newest relevant work found, searching up to November 2026:
OMAR-RQ (Jul 2025), SongFormer (Oct 2025), S-SONDO (Apr 2026), STRUM (May 2026), ChartGenEval (Jul 2026).

## What was learned, in short

1. **For deciding when to step, bigger pretrained "ears" buy almost nothing.** Listeners 5-16 times the size of our
   beat tracker gain about half a point out of 100 on finding beats (section A), and README Results 6 found the same
   from our side with add-on tests. The timing model's deafness to vocals comes from what its training charts
   reward, so the remedy is in how it is trained (E2), not in a bigger listener.
2. **The bar-rhythm model is slow in the browser because of how it is called**: for every bar it re-reads up to 64
   earlier bars, twice, in eight side-by-side copies [local]. Fixable without changing what it writes (E1).
3. **The beat tracker has a published version a tenth the size** with nearly the same score, and the beat tracker is
   83 MB of the 130 MB of networks the site downloads [read] [local] (E3).
4. **"Fill in the blanks" generators are the one other family worth a look**: a few passes over the whole chart, and
   any stretch can be re-drawn with both sides fixed. Diffusion over a note grid, as the osu! tools use, mostly solves
   problems a 4-panel chart does not have (section B).

## A. Ears: open audio and music models

"Outputs per second" is how finely the model describes time (ours: 100). NC = licence forbids commercial use.

| model | size | outputs / s | licence of the weights | use for us |
|---|---|---|---|---|
| Beat This! final / small | 20M / 2M; 78 / 8.1 MB | 50 | MIT | already our beat tracker (final). Small scores 88.8 vs 89.1 on beats, 77.2 vs 78.3 on bar starts -> E3 [read] |
| MERT-v1-95M / -330M | 95M / 330M; 12 / 24 layers | 75 | CC-BY-NC 4.0 | general music listener, trained on 5-second clips; local app only [read] |
| MusicFM | 330M | 25 | code MIT; weights licence not on its page | trained on 30-second clips; strongest open one for bar starts and sections in its own tests [read] |
| MuQ (2025) | ~310M, 12 layers | 25 | CC-BY-NC 4.0 (code MIT) | authors warn the public copy may score below the paper [read] |
| OMAR-RQ (2025) | 580M | 15.6-25 | CC BY-NC-SA 4.0 (code AGPL-3.0) | newest open one found; beats 85.5 vs MERT 86.8 in its own table [read] |
| music2vec-v1 | 95M | 50 | CC-BY-NC 4.0 | superseded by MERT; beat score 68 [read] |
| HuBERT / wav2vec 2.0 base | 95M [recalled] | 50 [recalled] | permissive [recalled] | speech models. HuBERT retrained on music: beats 70 vs MERT 79 in MERT's table [read]. Skip |
| Whisper tiny / base | 39M / 74M whole [read]; listening half ~8M / ~20M [recalled] | 50 [recalled] | MIT [read] | README 6 tried base as an add-on: nothing. Tiny's listening half would fit a browser |
| BEATs | ~90M [recalled] | not stated | page says "see LICENSE file" [read]; MIT [recalled] | trained on everyday sounds, not music. Skip |
| LAION-CLAP, music checkpoints | ~30M listener [recalled] | one summary per clip | repo marked CC0 [read] | no timeline, so useless for timing; could name a song's genre to pick a style code |
| EnCodec / DAC | ~15M / ~74M [recalled] | 75 / 86 [recalled] | EnCodec code MIT, weights not stated; DAC MIT [read] | codecs: squeeze audio into a short code and back. Built to keep the sound, not mark events. Skip |
| Jukebox | 5,000M [read] | one per ~24 s as benchmarked [read] | not checked | cannot run here; its gains were on whole-clip tasks (tags, key), not timing [read] |
| all-in-one (Kim & Nam 2023) | "relatively low", no number given [read] | 100 | MIT [read] | beats, bar starts, section edges and ten labels (verse, chorus...) at once; needs Demucs first -> local only. For E4 |
| SongFormer (Oct 2025) | small head on MuQ + MusicFM (~640M together) [read] | 8.3 | code CC-BY-4.0; weights not stated | best section labels found: 81% of the time labelled right, 70% of edges within 0.5 s [read]. Local only |
| Demucs htdemucs | ~42M [estimate from its 173 MB file] | audio | MIT [read] | already used locally to split a song into drums / bass / vocals / other |
| Open-Unmix | one older-style network per instrument [read] | audio | code MIT; best weights (umxl) NC [read] | older and weaker than Demucs [recalled]; no reason to switch |
| Band-SCNet, Moises-Light (2025) | 2.6M / ~5M per instrument | audio | not checked | small separators; no browser build found [search] |

All but the last row have public weights [read; Jukebox recalled] (BEATs via OneDrive links). spleeter-web is a server app, not
in-browser [recalled]. "Transformer" below is the kind of network all three of our own models use.
Sources: https://github.com/CPJKU/beat_this · https://arxiv.org/abs/2407.21658 · https://huggingface.co/m-a-p/MERT-v1-95M ·
https://github.com/minzwon/musicfm · https://github.com/tencent-ailab/MuQ · https://arxiv.org/abs/2507.03482 ·
https://huggingface.co/m-a-p/music2vec-v1 · https://github.com/openai/whisper · https://github.com/microsoft/unilm/tree/master/beats ·
https://github.com/LAION-AI/CLAP · https://github.com/facebookresearch/encodec · https://github.com/descriptinc/descript-audio-codec ·
https://arxiv.org/abs/2107.05677 · https://github.com/mir-aidj/all-in-one · https://github.com/ASLP-lab/SongFormer ·
https://arxiv.org/abs/2510.02797 · https://github.com/sigsep/open-unmix-pytorch · https://arxiv.org/abs/2510.06785

**Which layer carries what** (a layer is one of the stacked processing stages; early ones stay close to the raw sound).
- A 2025 layer-by-layer study of MusicFM and MuQ: pitch and who-is-singing are read best from layers 1-4, key from
  3-5, instrument from 3, singing technique from 6-7, song sections from 6-9; the last layer was rarely best, and
  picking one layer beat a learned blend of all. It did not test beats or note starts [read] https://arxiv.org/abs/2505.16306
- SongFormer found layer 10 best for sections [read]; a 2025 drum-transcription system reads MERT-330M at layer 10
  [search] https://arxiv.org/abs/2509.21739. MERT's authors say to pick the layer by trial [read].
- No published layer-by-layer result for beats or note starts was found; for us it would have to be measured.
- MusicFM's own comparison: 25 outputs a second did slightly better than 50 or 75, and listeners trained on 5-second
  clips were fine for beats but worse for bar starts and sections than ones trained on 30 s [read] https://arxiv.org/abs/2311.03318

**What adapting them has bought.**
- Beats / bar starts on the GTZAN test clips, out of 100: Beat This! 88.9 / 75.5; MERT kept unchanged ("frozen")
  with a small trained add-on 87.3 / 74.8; frozen MusicFM 86.1 / 78.5; with a larger trained block on top ("BeatFM")
  89.5 / 76.7 and 89.1 / 79.6 [read] https://arxiv.org/abs/2508.09790. So about +0.5 on beats and up to +4 on bar
  starts, for 5-16 times the size (the paper does not say which MERT size it used).
  Published beat scores for MERT run from 79 to 88 depending on who measured and how [read: MERT paper
  https://arxiv.org/abs/2306.00107, MARBLE https://arxiv.org/abs/2306.10548, OMAR-RQ].
- Training all of MusicFM further did not help beats (86.5 vs 86.8 frozen) but did help sections and chords [read].
- Small trainable add-ons with the big model frozen (LoRA, adapters: 0.2-0.7M new numbers) matched or beat full
  retraining on tagging; for key and tempo a small model trained from scratch did about as well, and the authors
  question the big models' value there [read] https://arxiv.org/abs/2411.19371. One paper applies such add-ons to beat
  tracking (HingeNet), marked by its authors as an early draft not to be cited [read] https://arxiv.org/abs/2508.09788
- Sections: frozen MuQ scored 77.0 against 75.6 for a plain spectrogram [read]; SongFormer's gain came with about
  15,000 training songs and a 7-minute view of the song [read].
- Separating instruments from these listeners' features reaches about half a dedicated separator's quality [read: MARBLE].

**Browser, and shrinking a big model into a small one.**
- Fits: Beat This! small (8 MB); anything up to roughly 10M parameters; Whisper-tiny's listening half (~16 MB with
  numbers stored at half precision) [estimate].
- Does not fit: any 95M+ listener (95 MB even at one byte per number) [estimate], and separation on the CPU. Demucs
  compiled for the browser's CPU took 5-9 minutes a song on 8 threads, and that project is archived [read]
  https://github.com/sevagh/free-music-demixer. Through the browser's graphics-card access (WebGPU) a 126 MB build
  ran 8-22 times faster than real time on a desktop card [read] https://huggingface.co/monteslu/htdemucs-web-onnx -
  but ONNX Runtime's page lists WebGPU as on by default only in Chrome and Edge [read, may be out of date]
  https://onnxruntime.ai/docs/tutorials/web/ep-webgpu.html
- Teaching a small "student" to copy a big "teacher" (distillation) is well established: DistilHuBERT is 75% smaller
  and 73% faster, keeping most of the score on ten tasks [read] https://arxiv.org/abs/2110.01900; small phone-class
  networks taught by large ones set an audio-tagging record [read] https://arxiv.org/abs/2211.04772; S-SONDO (April
  2026) keeps up to 96% with students up to 61 times smaller, copying only the teacher's final summary [read]
  https://arxiv.org/abs/2604.24933. Nothing found that shrinks MERT or MuQ specifically [search].

**How this plugs into our system - verdict.** Do not swap the timing model's ears: the literature (+0.5) and README 6
agree. Where a big listener could pay is bar starts (one song in ten gets a flawed grid [local]) and section labels
for an intensity plan (E4), both in the local app only. A student copy would cost a pass of the teacher over 231
hours of audio and is not worth it until a teacher has shown a gain here first. Licences: MERT, MuQ, OMAR-RQ and
Open-Unmix's best weights are non-commercial, fine for research, a risk if the public site ever serves them or a copy
trained from them (unclear; not legal advice). Beat This!, Demucs, Whisper and DAC are MIT.

## B. Writing a time-aligned sequence: one at a time, or all at once

| approach | how it writes | what it buys | what it costs |
|---|---|---|---|
| one at a time ("autoregressive": each choice sees all earlier ones) - ours; Mapperatorinator for osu! (219M, built on Whisper); a 3-layer chart model | left to right | best prediction per choice; easy to add inputs; honest random draws | one network run per item; slips feed forward; changing the middle means re-writing what follows |
| fill in the blanks (masked generation, "discrete diffusion": MaskGIT, D3PM, MDLM, SEDD) | everything starts hidden; each pass reveals the choices the model is surest of | few passes (8 [recalled] to 36 [read]); re-draw any stretch with both sides fixed | items revealed in the same pass do not see each other; still a little behind on prediction quality |
| diffusion on a continuous grid (osu-dreamer; MuG Diffusion for 4-key charts) | start from noise, clean up over many steps | whole-chart view; natural for screen positions and curves | many steps; output must be rounded back to notes; heavy |
| diffusion in a squeezed space, flow matching | the same, in a smaller space or along a straighter path | fewer steps | an extra squeezing model to train first |
| few-step students (consistency models [recalled], Presto!) | a student learns to do in 1-4 steps what the teacher does in many | 10-18 times faster for music audio [read] https://arxiv.org/abs/2410.05167 | a second training stage; shown on audio, not on charts |

Evidence. MaskGIT: up to 64 times faster than one-at-a-time for images, plus fill-in editing [read]
https://arxiv.org/abs/2202.04200. MAGNeT (music audio): 7 times faster than its one-at-a-time baseline at comparable
quality, and it lets an outside model re-rank its guesses between passes [read] https://arxiv.org/abs/2401.04577.
VampNet: 36 passes; hiding patterns give fill-in, continuation and looping with variation [read]
https://arxiv.org/abs/2307.04686. SEDD: similar quality with 32 times fewer network runs, fill-in anywhere [read]
https://arxiv.org/abs/2310.16834. MDLM: masked models come close to one-at-a-time on prediction, not equal [read]
https://arxiv.org/abs/2406.07524. A variant that scrambles instead of hiding can revise earlier choices and takes
guidance better [read] https://arxiv.org/abs/2412.10193. Symbolic music: note-level fill-in works, and its authors
warn the usual quality statistics can be fooled by nonsense [read] https://arxiv.org/abs/2305.09489. A one-at-a-time
model can also be given fixed future events to write around [read] https://arxiv.org/abs/2306.08620.

Charts. Mapperatorinator: mel spectrogram in, events out at 10 ms steps; told difficulty, mapper, year and
descriptors; long songs in windows overlapping 90%; a small diffusion model only polishes screen positions [read]
https://github.com/OliBomby/Mapperatorinator. osu-dreamer trains a squeezing model, a flow model and a style model in
turn [read] https://github.com/jaswon/osu-dreamer. MuG Diffusion: built on Stable Diffusion; four charts of a
3-minute song in about 30 s on a laptop graphics card; controls for difficulty, long-note share and pattern types
[read] https://github.com/Keytoyze/Mug-Diffusion. A 2023 one-at-a-time model (3 layers, 256 wide - our size) found
feeding the audio lined up to the beat essential: 16th notes 64 vs 48 out of 100 with and without [read]
https://arxiv.org/abs/2311.13687. No published side-by-side of diffusion against one-at-a-time for charts was found.

For us: our sequences are short (about 100 bars, one of 6,048 choices each), so the cost is in how the network is
called (E1), not in the family. Fill-in-the-blanks is the only family that both fits the browser and adds editing (E8).
Continuous diffusion earns its cost on cursor paths and sliders, which we do not have.

**Controls for "creativity".**
- *Temperature* (flatten or sharpen all the odds). Ours: 0.9 best for the bar model alone, worse in the whole
  generator [local]. Below 1 a music model starts repeating itself [search] https://arxiv.org/abs/2506.13001
- *Top-p* (keep the likeliest choices that together cover a share p of the probability, drop the rest) and *typical
  sampling* (keep choices about as surprising as the model expects on average; fewer stuck repeats in text [read]
  https://arxiv.org/abs/2202.00666). A melody study: cutting the tail lowers variety and structure when the model is
  well trained, and helps when it is not [read] https://arxiv.org/abs/2308.09454 -> E6.
- *Classifier-free guidance* (run with and without a condition, then go further in the direction the condition moves
  the scores; ours is `bars_guide`). Works for one-at-a-time text models, on some tasks worth a model twice the size
  [read] https://arxiv.org/abs/2306.17806; costs a second run and trades variety for obedience [recalled]. In image
  diffusion it helps only in the middle of the process and harms at the start [read] https://arxiv.org/abs/2404.07724
- *Style or author codes.* Mapperatorinator is told the mapper and year, sometimes replaced by "unknown" in training,
  which is what makes guidance and "not like this" prompts possible [read]. Ours: pack and eight style codes.
- *Re-ranking* drafts with a second model (MAGNeT, above). README 14 tried picking arrow drafts by awkwardness: worse.

## C. Structure and dynamics

- **Plan first, fill in after.** Whole-song cascaded diffusion writes four levels - form (key and phrase labels over
  256 bars), a reduced melody, the melody, the accompaniment - each seeing the level above and the most similar
  earlier stretches with the same phrase label. Same-label phrases came out 2.05 alike against 2.28 in human songs
  and 1.89 for a one-at-a-time model given the labels; on *rhythm*, that plain model did better (1.71 vs
  1.49) [read] https://arxiv.org/abs/2405.09901. For rhythm, telling an ordinary model the section labels may be enough.
  Dance: Lodge draws a coarse plan of key movements, then fills the detail in parallel [read] https://arxiv.org/abs/2403.10518
- **Looking back at related bars.** Museformer attends in full to the bars 1, 2, 4 and 8 back (chosen from how
  often bars resemble each other) and to summaries of the rest [read] https://arxiv.org/abs/2210.10349. Ours already
  sees 64 bars plus the most alike-sounding earlier bar [local], so nothing to add. Theme Transformer forces a
  theme to return; its authors claim only partial success [read] https://arxiv.org/abs/2111.04093
- **Control curves over time.** Music ControlNet is steered by a loudness curve, a melody and beat positions, all
  read off the training audio itself, and tolerates curves given for only part of the song [read]
  https://arxiv.org/abs/2311.07069. This is the template for E4: learn the control, do not bolt it on.
- **Reward-trained generators.** Bailando builds dances from a learned stock of moves and is trained further with a
  reward for landing on beats [read] https://arxiv.org/abs/2203.13055; EDGE edits a dance by fixing some joints or
  frames and filling the rest [read] https://arxiv.org/abs/2211.10658. Training against a score risks learning to
  fool the score; our judge wobbles by 0.015 [local].
- **What human music does.** Pop songs reuse a small vocabulary of their own, repetition follows a trend through the
  song, and generated music has a larger rhythm vocabulary than real songs [search] https://arxiv.org/abs/2209.00182 -
  the same finding as README 11 (ours 28.8 different bar rhythms per 100 bars, human 23.6).
- **"Pattern, then divergence" at human rates.** No source measures this for dance charts. TaikoNation claims more
  human-like patterning (abstract only) [read] https://arxiv.org/abs/2107.12506. README 10-14 already hold finer
  numbers than anything found (repeat, mirror, AAAA / ABAB rates), and README 14-15 show the bar model alone is
  close to human on run length and favourite rhythms: the problem sits in the generator around it (E5).
- **Section analysers** (all-in-one, SongFormer: section A) give verse / chorus labels about 80% right [read].

## D. Data and training practice

- **Remixing instruments so the model cannot lean on one.** Beat tracking: splitting each training song into drums and
  the rest and training on the parts showed that how much drum sound the training data holds matters, on four unseen
  test sets [read abstract] https://arxiv.org/abs/2106.08703. Beat This! refuses separation as an *input* (it assumes
  certain instruments are there) and gets its robustness from altered audio instead [read]. Ours: the timing model's
  training alters only loudness and blanks a narrow pitch band [local: src/place3.py] -> E2.
- **Pitch and speed changes.** Beat This! without pitch shifting fell from 92.6 to 88.3 on beats, the largest single
  loss; without speed changes (up to 20%) 85.4 -> 84.9 on bar starts; without hiding short stretches 92.6 -> 92.2
  [read] https://arxiv.org/abs/2407.21658. Ours has neither. But our benchmark sits at the human-vs-human ceiling
  [local], so a gain would show only on music unlike dance-game songs.
- **Labels that are slightly off in time.** Beat This! scores the best prediction within 3 time-steps of each label
  (about 60 ms at its rate) and ignores "no beat here" penalties next to a label; removing this cost 1.4 points on
  beats and 3.2 on bar starts [read]. Ours: one measured shift per song, and a quarter credit on the neighbouring
  10 ms [local]. Charts drift without beat-lined-up input [read: 2311.13687]. Music transcription with unaligned
  scores: train, re-align the labels to the model's own predictions, repeat [read] https://arxiv.org/abs/2204.13668
- **Mixed-quality sources: tell the model the source rather than filter.** SongFormer adds a learned code per label
  source, skips the part of the answer a source is bad at, and at use asks for the cleanest source [read].
  Mapperatorinator does the same with mapper and year [read]. Ours has pack codes; weighting training toward
  better-made charts gave +0.003 [local]. Hard filtering elsewhere: 14,648 charts cut to 6,781 [read: 2311.13687].
- **Order of difficulty in training.** No evidence found that teaching easy charts first helps chart models. Ours
  already writes the easiest level first and shows it to the next one [local].
- **Small on-device models.** Storing each number in one byte instead of four ("8-bit quantisation") is recommended
  in its on-the-fly form for transformers and in its calibrated form for convolutional networks, and can cost
  accuracy [read] https://onnxruntime.ai/docs/performance/model-optimizations/quantization.html. It would end the
  site's byte-for-byte match with the native generator. The export script can already store the beat tracker at
  half precision (`--half`); the build on disk today does not (83 MB) [local].
- **Checking the yardstick itself.** ChartGenEval (July 2026): matching the official notes measures copying, not chart
  design; every measure is tested by planting known faults in known doses (timing shifts of 15 / 30 / 60 ms, collapse
  into loops, rewriting into common patterns) [read] https://arxiv.org/abs/2607.12857 -> E7. STRUM (May 2026, Guitar
  Hero-style charts): note-start scores of 84 for drums but 54 for vocals out of 100 [read]
  https://arxiv.org/abs/2605.12135 - vocals are hard for everyone.

## E. Eight experiments sized for this machine, ranked by expected value

Costs are estimates; none was run. One GPU job at a time. "Judge" = README 11's model trained to tell our charts
from human ones (0.5 = cannot tell; wobble 0.015).

**1. Make the bar model fast enough for the website, without changing what it writes.**
- *Idea.* Three changes [local: src/bars.py, src/generate.py]. (a) Keep each earlier bar's intermediate results
  instead of re-reading up to 64 bars for every new bar (standard "key-value cache"; ONNX Runtime documents feeding
  outputs back as inputs for networks run repeatedly [read]). (b) The second run per bar exists because style
  strength is 1.5: retrain with the strength as an input so one run suffices [recalled technique]. (c) Replace the
  eight copies per level (the density dial) with the direct dial README 15 describes but did not build.
- *Weakness.* Slow in browser. The site ships the step-by-step chooser, which the judge spots 0.906 of the time
  against 0.804 for the bar model [local], so this is also the largest quality gain on offer for web visitors.
- *Cost.* (a) and (c): no training, a day of export work. (b): one bar-model training, minutes.
- *First check.* Count calls and time one call for a 2-minute song in the site's own worker. If the time goes to the
  Python glue between calls (the generator runs as Python in the browser) rather than to re-reading earlier bars,
  (a) is the wrong fix; know before building. Success is the same chart file as the native generator, well under
  the 70 s measured in WEBSITE.md (the step-by-step chooser takes 14 s).
- *Must not repeat.* README 15: simply dropping the dial cost 0.013 overlap and was rejected; judge (c) by that rule.

**2. Teach the timing model to hear without drums (remix training).**
- *Idea.* In half the training examples turn the drums down by a random amount, to silence at the extreme, keeping
  the human chart as the answer; sometimes turn down vocals or bass instead. Starts from v3; no new inputs.
- *Weakness.* Drum-only hearing: on the one song measured, v3 finds 0-2 sure moments per 5 s with the drums
  removed and 10-15 with them [local: README 15].
- *Cost.* Separating ~1,000 training songs (seconds each on the GPU per the code's note: 2-4 h), then 30-60 min.
- *First check.* No new separation: train a copy of v3 a little further (~20 min) on two thirds of the 325
  validation songs already separated; on the other third compare with untouched v3 (i) agreement with the human
  chart on normal audio, (ii) the same with drums removed. Stop if (ii) rises by under 0.05 or (i) falls by over
  0.01. A flat result means the limit is the charts (they step on drums) and the vocal rule in
  `generate.vocal_led` stays the answer. Songs trained on here cannot be used to pick settings afterwards.
- *Must not repeat.* README 6a (instruments as extra inputs: nothing) and 15 (the vocal alone, or ticks, at
  generation time: nothing). Do not judge by the benchmark: 6b caps the possible gain there at 1.4-1.6% of steps.

**3. The tenth-size beat tracker on the website.**
- *Idea.* Swap Beat This! `final0` (78 MB) for `small0` (8.1 MB): beats 88.8 vs 89.1, bar starts 77.2 vs 78.3 [read].
- *Weakness.* Slow in browser: first-visit download falls from about 130 MB of networks to about 55 [estimate]
  (`--half` alone would give about 90), and the beat stage itself gets quicker.
- *Cost.* No training; 10-20 minutes to run the small tracker over the benchmark songs.
- *First check.* Tempo-grid agreement with the human chart (README Results 2) on the 172 benchmark songs, bar-start
  agreement separately. Stop if usable grids fall by more than 1-2 points. Then re-score v3: it takes the tracker's
  output as an input and was trained on `final0`'s [local], so it may need a short refresher.
- *Must not repeat.* Nothing; the tempo fit of README 2 and 14 stays as it is.

**4. A learned intensity plan.**
- *Idea.* Give the bar model one more input per bar: how busy the human chart is in this 4-bar section against its
  own average. When generating, supply that curve from the song's intensity (`generate.intensity`). The model learns
  how charters make a section busier, where today the timing model's odds are pushed by hand (section C).
- *Weakness.* Flat intensity: human charts differ 20-40% more from section to section than the model expects [local].
- *Cost.* One bar-model training (minutes) and one whole-generator run on the 62 test songs (about an hour).
- *First check.* No training: across the 770 validation charts, how much of the section-to-section difference the
  timing model does not expect can the audio curve predict? If under about 5%, the plan cannot be supplied and the
  idea stops. Then the answer-in-plain-sight run: generate with the human chart's own curve; if the judge does not
  improve even then, intensity is not what gives our charts away.
- *Must not repeat.* README 11 (section moods by rule: judge 0.92-0.94), 14 (phrase planner: no gap), 15 (the
  hand-made curve on the step-by-step chooser: worse). Add section labels (all-in-one) only if loudness proves too weak.

**5. Find which part of the generator makes long runs, then ask for breathing outright.**
- *Idea.* The bar model alone writes human-length runs (6.0 against 5.4), yet inside the generator a typical hard
  chart's longest run is 10 against 5 [local]. Step 1: switch off one part at a time (density dial, dynamics, vocal
  following, the 5% allowance `bars_sure`, the level link) and measure runs and rests. Step 2, only if no single
  part explains it: tell the bar model each chart's longest run and rests per 100 beats, as a3 is told its share of
  jumps and holds.
- *Weakness.* Long fast runs.
- *Cost.* Step 1: five generator runs on Hard and Challenge of the 62 test songs, 1-2 h, no training. Step 2: minutes.
- *First check.* Step 1 is the check. If one part carries most of the excess, fix that part and stop.
- *Must not repeat.* Telling the chooser its current run length (README 10); the fair reward at strength 1.0 (14).
  Leave out the four half-tempo songs that faked two thirds of this problem before (15).

**6. Cut only the unlikely tail when drawing bar rhythms.**
- *Idea.* Top-p at 0.95-0.98 or typical sampling, temperature left at 1.0. Temperature 0.9 also sharpens the choice
  among likely rhythms, which made charts samey [local]; this removes only rhythms the model itself finds far-fetched.
- *Weakness.* Still distinguishable from human charts. The bar model over-fits after 2,000 rounds [local], so its odds
  for rare rhythms are its least reliable part (inferred), the case where cutting helps (section B).
- *Cost.* A one-line change; `bars.py eval` on 788 validation charts (minutes), then one whole-generator run.
- *First check.* Model alone: if the judge does not beat the same model's draw-1.0 figure (b2 had 0.753) by more
  than its wobble, stop.
- *Must not repeat.* The draw 0.9 / 0.8 / 0.6 table (README 13). Decide in the whole generator, not on the model alone.

**7. Stress-test the judge with planted faults.**
- *Idea.* Corrupt human charts in known ways and doses (shift 15 / 30 / 60 ms, collapse into loops, swap in common
  rhythms, lengthen runs) and check each measure reacts to its own fault and stays still for the others (section D).
- *Weakness.* Still distinguishable from human charts - a claim only as good as the judge. Measuring mistakes have
  misled work here before (repeats undercounted, then three fixes for a gap that was not there; half-tempo songs
  faking long runs) [local].
- *Cost.* No GPU; an hour or two of CPU with the existing `flow.py` measures.
- *First check.* The experiment is the check. All measures behaving is the dull result, and still worth having.
- *Must not repeat.* Nothing like it has been run; it uses the existing measures unchanged.

**8. A fill-in-the-blanks bar model.**
- *Idea.* Retrain the bar model to fill hidden bars from the bars on both sides (hide 0-100% at random), then write a
  chart in about 8 passes, surest bars first, all copies side by side in one call (section B).
- *Weakness.* Slow in browser; and it could re-draw just an over-long run with its surroundings fixed (long fast runs).
- *Cost.* Training in minutes to an hour; about a day of rewiring. Ranked last because experiment 1 may suffice.
- *First check.* Train b3 once with the earlier bars' rhythms hidden entirely. If its number of equally likely
  choices per bar stays near b3's 9.1, bars barely depend on each other given the audio and few passes are safe; if
  it rises a lot, same-pass draws will break bar-to-bar flow - what the judge leans on most - so stop.
- *Must not repeat.* README 11's independent weighted-chance draws, which made every bar different.

**Not recommended now.** A big listener (MERT, MuQ) feeding or teaching the timing model: same family as README 6,
and +0.5 points at best in the literature. Diffusion over a note grid: heavy, and no evidence it beats our approach.
Pitch and speed changes for the timing model: sensible practice, but our benchmark cannot show the gain.
