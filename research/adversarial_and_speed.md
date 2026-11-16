# Critics, adversarial training, honest yardsticks, own-output mismatch, and browser speed

Written 2026-11-15 for ddr-chart-gen. Web reading only: nothing was run, no model or other file was touched.
Does not repeat `lit_chart_generation.md`, `models_and_methods.md` or `craft_what_makes_a_good_chart.md`.

**Tags.** [read] = opened during this review. Pages came through a tool that fetches a page and extracts what was
asked; for papers I opened the full text unless the entry says "abstract". Re-check a number before it goes anywhere
public. [recalled] = from memory, or seen only in a search summary; not checked. Papers are cited by arXiv number
(`https://arxiv.org/abs/<number>`). Everything is paraphrased.

**Words used.** *Critic* (papers: discriminator): a network that reads a chart and says how human it looks.
*Ordinary training* (papers: maximum likelihood): the generator learns to predict the next item of human examples;
all three of our models are trained this way. *Adversarial training* (GAN): generator and critic trained against
each other, the generator rewarded for fooling the critic. *Draw sharpness* (papers: temperature): the dial that
makes sampling favour the likeliest choices more. *Embedding*: the list of numbers a network produces to describe a
chart. *Fréchet distance* (FID for images, FAD for audio): summarise each set of embeddings by its average and
spread and measure the gap between the two summaries; lower = more alike. *Fingerprint*: any regularity that gives
away which program wrote a chart, whether or not a player would notice. *Pass*: one run of a network. *BLEU*: a
0-100 translation score, used here only to show what a speed trick costs in quality.

## 0. What was learned, in short

1. **Training a generator against a critic has a poor record on discrete data.** Ordinary training plus a sharper
   draw matched or beat every GAN tested, and the best GANs moved least from their ordinary-trained start (section
   1). In our "GAN-style" plan the generator update should come last, not first.
2. **A critic shown our generator's charts as the "fake" examples learns our generator** (four sources, section 3).
   Our negatives (b) damaged human charts and (c) wrong audio are what can make it more than a fingerprint
   detector. The cleanest referee is a critic that never saw a generated chart at all.
3. **Use the critic while sampling, not to rank finished drafts.** Per-step re-weighting, subtracting a "what our
   pipeline usually writes" model, and resampling among the eight drafts mid-chart all fit one choice per half
   bar. Ranking whole drafts needs thousands of drafts (the paper that made it work drew 10,000) (section 2).
4. **The largest osu! project built a "Fréchet chart distance" and its author says it did not track quality.**
   Nobody in the field tests "does this chart fit *this* song" with wrong-audio pairs (section 3).
5. **Our mismatch (human easier chart in training, our own when writing) is the kind that is large and cheap to
   fix** elsewhere: damage the input lightly in training and tell the model how much (section 4).
6. **Speed:** a one-layer step-by-step part cost nothing in translation and ran 2.5-2.9 times faster; for networks
   our size the browser's CPU path probably beats its graphics-card path per step; all-at-once models need a
   step-by-step teacher and peak at 8-12 passes (section 5).

## 1. Training the generator against a critic

The obstacle: picking one of 719 rhythms is a hard choice, so the critic's opinion cannot flow back into the
generator as it does for images. Two workarounds: treat the critic's score as a reward and nudge the generator
toward rewarded samples (noisy), or soften the choice into a blend during training (biased).

**Text.**
- SeqGAN (Yu and others, 2017, 1609.05473): reward version after ordinary pre-training. MaliGAN (Che and others,
  2017, 1702.07983): re-weighted reward, less noise. RankGAN (Lin and others, 2017, 1705.11001): critic ranks
  instead of classifying. LeakGAN (Guo and others, 2018, 1709.08624): critic's internal features handed to the
  generator as hints. [recalled for the recipes]
- **"Language GANs Falling Short"** (Caccia and others, ICLR 2020, 1811.02549) [read]. SeqGAN, MaliGAN, RankGAN,
  LeakGAN, TextGAN and three others against an ordinary-trained model whose draw sharpness is swept. Ordinary
  training was better everywhere on the quality-against-variety curve. News text: LeakGAN quality 0.27 at
  sameness 0.51; ordinary model 0.32 at sameness 0.41, better on both. On a made-up task with known true odds
  (lower is better): SeqGAN 8.74, RankGAN 8.25, LeakGAN 7.04; ordinary training 9.40 at draw 1.0 but 5.50 at a
  sharper draw. A 300-trial search over their own GAN's settings chose the smallest learning rate and the most
  pre-training. Variety drops sharply the moment adversarial training starts.
- **"On Accurate Evaluation of GANs for Language Generation"** (Semeniuta, Severyn, Gelly, 2018, 1806.04936)
  [read]. No GAN convincingly beat a tuned ordinary model; the best setting was the lowest generator learning
  rate, which is almost no adversarial training; GANs varied far more between random seeds.
- **ScratchGAN** (de Masson d'Autume and others, 2019, 1905.09922) [read]: the one GAN without ordinary
  pre-training that reached "comparable". What mattered: very large batches; a critic held back from memorising
  (dropout, layer normalisation, weight decay); a critic that reads left to right and scores **every position**.
  It still predicted held-out text far worse (154 equally likely next words against 42).

**Symbolic music.**
- C-RNN-GAN (Mogren, 2016, 1611.09904) and MuseGAN (Dong and others, 2018, 1709.06298) work on continuous values
  (note frequency and length; a piano-roll picture thresholded afterwards), so they sidestep our problem. [recalled]
- **"Symbolic Music Generation with Transformer-GANs"** (Muhamed and others, AAAI 2021) [read, via a text mirror].
  The one positive result close to ours. Generator started from the best ordinary-trained model; ordinary loss
  kept, five ordinary updates per adversarial one; soft-choice trick; critic = a network first trained on the
  same music to fill in hidden spans, then **mostly frozen**. Essential: a penalty that keeps the critic smooth.
  Failed: a critic trained from scratch (worse than no GAN); a fixed softness (collapsed into repeated notes).
  Gain: an outside classifier told its output from real music 81.8% of the time against 83.8%; listeners
  preferred it 57 to 43. Prediction quality unchanged (1.75 against 1.74).

**Rhythm games.** Two searches found no adversarially trained generator of discrete charts for osu!, StepMania or
Beat Saber. The only GAN is osumapper's, for cursor positions (continuous; see `lit_chart_generation.md`).

**Consensus, and what it means for us** [inferred from the three read comparisons]. Adversarial training of a
discrete generator buys at most a small gain, and only as a light touch on ordinary training: pre-trained
generator, ordinary loss kept, tiny steps, frozen pre-trained critic scoring every position. Much of what GAN
papers reported was lower variety, which one dial gives for free. So any generator update must be compared with
"same model, sharper draw" over the whole quality-against-variety curve, not at one point.

## 2. Using a critic without retraining the generator

| method | recipe | cost | reported gain | fits one choice of 719 per half bar? |
|---|---|---|---|---|
| Rejection by critic score (Azadi and others, 2018, 1810.06758) [read] | accept each finished sample with a chance set by its score against the best score seen | most samples discarded (down to 14% kept in their sweep) | images: quality score 52.3 -> 61.4; a hard cut-off instead of a chance kept only 4 of 25 varieties | only as "keep some of 8 drafts": weak |
| Optimal-transport nudging (Tanaka, 2019, 1910.06832) [read] | slide each sample along the critic's slope | many slope steps | Fréchet distance, small images 20.7 -> 15.8; large ones only 43.3 -> 42.4 | **no**: needs continuous outputs |
| Residual energy model (Deng and others, ICLR 2020, 2004.11714) [read] | critic trained on real continuations against the generator's own; draw many drafts, re-draw one in proportion to score | **10,000 drafts** per output; critic bigger than generator (355M on 203M) | readers preferred it 56-59% | natively yes (drafts are cheap); in a browser no |
| FUDGE (Yang & Klein, 2021, 2104.05218) [read] | small classifier trained on **every prefix** to predict "will the finished piece have the property"; each step, multiply the generator's odds for its top 200 options by the classifier's | one small pass per candidate per step | topic success 0.59 against 0.22 base and 0.48 PPLM; fluency cost 37 -> 41 | **best fit**: score the top ~20 of 719 |
| PPLM (Dathathri and others, 2020, 1912.02164) [read] | push the generator's internal state along the critic's slope, then draw | 3-10 forward-and-backward passes per item; 25 s against 0.09 s | on-topic 11% -> 52% | **no**: needs slopes through the generator; not exportable |
| GeDi (Krause and others, 2020, 2009.06367) [read] | a second generator told "wanted" or "unwanted"; the ratio of its two answers re-weights all options | 2 extra passes; 30 times cheaper than PPLM | topic relevance 1.95 -> 4.41 of 5 | yes |
| DExperts (Liu and others, 2021, 2105.03023) [read] | base odds pushed toward an "expert" copy and away from an "anti-expert" copy trained on unwanted text | 3 passes: 2-3.5 times the time | worst-case toxicity 0.527 -> 0.314; **anti-expert alone 0.352**; ~650 bad examples sufficed | **yes**: all 719 options in one extra pass, no critic |
| Particle resampling (Lew and others, 2023, 2306.03081) [read] | keep several partial drafts; every so often clone the well-scored and drop the rest | about a search over a few drafts | avoids early choices that look fine and end badly | **yes**: our eight drafts per level are the particles |
| Token-Critic (Lezama and others, 2022, 2209.04439) [read] | for all-at-once models: a critic marks which positions look generated; those are hidden and redrawn | 2 passes per round | images 6.56 -> 4.69 (lower is better) at 18 rounds | yes, for the all-at-once rhythm model |

Related: a diffusion model improved by 32-57% when pushed *away* from a copy trained on its own samples (SIMS,
Alemohammad and others, 2024, 2408.16333) [read]: DExperts' anti-expert again, with no critic involved.

Reading across the table. (i) Methods that act per step need far fewer samples than methods that rank finished
drafts; with eight drafts, ranking can only pick the best of eight, and README 14 found picking arrow drafts by
awkwardness made things worse [local, via the earlier review]. (ii) A per-step critic must be trained on prefixes
and score every position, which is also what ScratchGAN needed. (iii) Deng and others warn that with a weak
generator the critic need only detect its artifacts and sampling becomes inefficient [read]: our old judge's
failure, in their words.

## 3. Yardsticks that do not collapse into fingerprint detection

**Why critics become fingerprint detectors: the evidence.**
- Critics telling machine text from human text: 88-92% right at home, **59-65%** on a generator trained on other
  data; training on the union of three sources restored 81-90%. The authors conclude the critic learns the
  regularities of *generated* text, not of real text. Harder negatives helped a little (82.9 -> 84.6).
  (Bakhtin and others, 2019, 1906.03351) [read]
- A detector trained on one image generator caught ten or so others (90 of 100 on average), and its "fakeness"
  score barely followed visual quality: generators share low-level habits. Variety of training material mattered
  more than amount (81 with 2 classes, 91 with 16). (Wang and others, 2020, 1912.11035) [read]
- Train-a-classifier tests (Lopez-Paz & Oquab, 2017, 1610.06545) [read]: on raw pixels the classifier scored near
  100% on every generator, good or bad, from one pixel-level artifact; it became informative only on an embedding
  that could not see the artifact. Its per-sample scores show *what* it keyed on, which is worth copying.

**Set-level measures and how each fails.**
- *Fréchet distance.* (a) It measures what the embedding was trained to care about: one image generator's score
  went from 5.30 to 1.78 by re-weighting which samples were kept, with no visible change, while a differently
  trained embedding barely moved (2.76 -> 2.64) (Kynkäänniemi and others, 2023, 2203.06026) [read]. (b) With the
  standard embedding it ranked models against human judgement in a 1,000-person study; an embedding trained
  without labels fixed most of it (Stein and others, 2023, 2306.04675) [read]. (c) For music, the standard audio
  embedding predicted listeners' quality ratings barely above chance (Gui and others, 2023, 2311.01616) [read].
  (d) Small samples inflate it: for symbolic music, a random part of one human dataset against the whole scores
  0.28 with 1,000 pieces and **11.14 with 100** (Retkowski and others, "Fréchet Music Distance", 2024,
  2412.07948) [read]. The fix: compute it at several sample sizes and extend the line to "infinitely many" (Gui
  [read]; Chong & Forsyth 2020 [recalled]). (e) Blind spots follow the embedding: that music distance did not
  react at all to damaged note loudness.
- *Precision and recall* (Kynkäänniemi and others, 2019, 1904.06991) [read]: are ours inside the human cloud, and
  is the human cloud covered by ours; shows the quality-for-variety trade one number hides. *Density and
  coverage* (Naeem and others, 2020, 2002.09797) [read] repairs two faults (one odd human sample inflates the old
  version; two identical sets scored only 0.68). With 5 neighbours and 10,000 samples identical sets give
  coverage 0.97, a built-in control. Away from the embedding's home ground an **untrained random network** gave
  more sensible answers than a trained one.
- *MAUVE* (Pillutla and others, 2021, 2102.01454) [read]: embed, sort into 500 groups, compare group counts both
  ways; about 5,000 samples a side; agreed with 214 human raters at 0.95. A follow-up found it works for the
  wrong reasons and ignores surface damage: text with every "the" and "a" removed scored *better* than a strong
  generator (Pimentel and others, 2023, 2205.16001) [read].

**What rhythm-game projects do** (beyond the earlier reviews).
- Mapperatorinator's `calc_fid.py` [read] computes a Fréchet distance on two embeddings: a classifier trained to
  name which of 3,731 mappers wrote an 8-second stretch (12.5% right), and CM3P, a network trained to match maps
  to their metadata (https://github.com/OliBomby/CM3P, no numbers published). Also note-time agreement within
  10 ms. **The classifier's own page says its Fréchet scores did not track the quality of generated maps well.**
- ChartGenEval uses no learned distance; the nearest thing is the average distance to the 20 closest human charts
  over 32 hand measures, marked exploratory. It lists wrong-song pairing as an error it does not cover. [read]
- Human studies remain tiny: one player's blind pairs for Ensomi R2 (the human chart won all three) [read]; 5, 8
  and 22 people in the studies already reviewed. A CHI 2026 study of game levels found that levels people
  *believed* human-made were rated more fun, and people could not tell which were (Bazzaz & Cooper, 2602.14254)
  [read, abstract]. Our play test must be blind, and should also ask "which one is human?".

**What a "Fréchet chart distance" should use here** [my recommendation, inferred].
1. An embedding trained **only on human charts**, never shown a generated one, so it cannot key on our habits.
   Train it on questions whose answers matter to a player: does this 8-bar stretch of chart belong to this
   stretch of audio (wrong answers: another song; the same song a bar off; 30-60 ms off), and which level is it.
2. Units of 8 bars, not whole charts: 62 test songs are far too few for a set-level number (0.28 against 11.14
   above); windows give thousands. With few samples a kernel-based distance is not inflated this way [recalled].
3. Controls every time: human half against human half (near zero; coverage near 0.97); planted damage in rising
   doses; wrong-audio pairs. Baselines: a random untrained network, and the 39 hand measures.
4. Three numbers, not one: distance, precision, coverage. Only coverage can see a generator that has narrowed to
   a few safe patterns, which is what steering by a critic tends to cause (section 1).
5. Never use the critic that steers the generator as the yardstick for that steering.

## 4. Trained on human input, run on its own output

Two different problems share the name "exposure bias".

**The model's own earlier output as history.** Measured directly in text, this is small: real instead of
generated history improved quality by 1-2%, the gap did not grow with length, and models recovered after damaged
history (30% damaged words cost about 10%) (He and others, 2019, 1905.10617) [read]. Scheduled sampling (feed the
model's own guess in place of the true previous item, more often as training goes on; Bengio and others, 2015,
1506.03099) [read] gained 2.6 points on a 90-point captioning score and 1.5 on parsing, but *always* feeding own
output collapsed (49.7 against 89.5), and switching per sequence instead of per item was about as bad. In theory
its end point is a model that ignores context (Huszár, 2015, 1511.05101) [read]. A translation variant gained
1.3-1.5 of 100 (Zhang and others, 2019, 1906.02448) [read]. Blanking part of the history (ITGPT) is the same
family; so is refitting on the model's own multi-step predictions ("data as demonstrator", Venkatraman, Hebert,
Bagnell, 2015) [recalled].

**A later stage fed an earlier stage's output.** This is our case, and here the effects are large.
- Image cascades (Ho and others, 2021, 2106.15282) [read]: a sharpening stage trained on real small images and
  fed generated ones made the pipeline *worse than having no cascade* (6.02 against 2.35, lower is better).
  Adding noise to the small image in training, and telling the model how much, gave 2.13. Too much noise hurt
  again, because the model learns to ignore its input; the amount was chosen after training.
- Speech (Shen and others, 2018, 1712.05884) [read]: a voice stage trained on real sound pictures and fed
  predicted ones scored 4.36 of 5; trained on predicted ones, 4.53, equal to the all-real score.

For us: first check that the mismatch costs anything (experiment 2). If it does, the tested recipe is light,
graded damage to the human easier chart with the amount given to the model. Swapping in our own easier chart
wholesale is the "always own output" case, and the human harder chart would no longer be a fair target for it.

## 5. Speed for small step-by-step transformers in a browser

| lever | realistic gain | quality cost | source |
|---|---|---|---|
| Keep earlier items' intermediate results (key-value cache) | re-reading a window each step is window-squared work, with a cache linear: up to 22 times per item on long windows, 1.6 times on ~25-item sentences | none if nothing leaves the window | StreamingLLM (Xiao and others, 2023, 2309.17453) [read]; Mask-Predict's baseline timing [read] |
| ...with a sliding window | same | **can be severe**: dropping the oldest items from the cache took some models from 5 to over 5,000 equally likely next words; needs positions counted inside the cache and relative, not absolute, position codes | StreamingLLM [read] |
| One-layer step-by-step part, deeper run-once part | 2.5-2.9 times one draft at a time; 1.4-2.0 times in batches | none in translation (28.3 = 28.3 BLEU) | Kasai and others, 2020, 2006.10369 [read] |
| Student with half the layers | 60% faster, 40% smaller | keeps 97%; starting the student from the teacher's layers mattered most | DistilBERT, 1910.01108 [read] |
| One byte per number (int8) | 4 times smaller than full precision on paper [recalled]; one speech test measured 45% smaller, 15% faster | unknown for 5M networks; speech models are "extremely sensitive", most of all the listening half | transformers.js guide [read]; 2503.09905 [read, weak: 10 files, one model] |
| Half precision (fp16) | 2 times smaller | negligible [recalled] | - |
| Graphics card (WebGPU) instead of CPU (WASM) | 19 times on a large picture network, 3.8 times on its small part; a mid-size text embedder 378 ms -> 32 ms [recalled: search summary] | - | ONNX Runtime blog, Feb 2024 [read] |
| ...for tiny networks run step by step | **probably a loss**: each GPU operation carries a fixed cost (24-71 millionths of a second natively; a step has hundreds), and the official guide says the CPU path suits very light models | - | ONNX Runtime WebGPU guide [read]; 2604.02344 [read, abstract; since withdrawn for a newer version] |
| All-at-once, few passes | 3 times at 4 passes; 30-64 times for long image sequences at 8 | 4 passes: about 2 of 100 BLEU; 10 passes: 0.6-1.2; 1 pass: 17% of words repeated | Mask-Predict (Ghazvininejad and others, 2019, 1904.09324); MaskGIT (2202.04200) [read] |
| Draft-then-verify (speculative decoding) | 2-3.4 times | none | needs a drafter ~100 times smaller than the main model; **a 5M network has no useful 50,000-weight drafter**. Skip. (Leviathan and others, 2023, 2211.17192) [read] |

Three findings on all-at-once models that bear on Frontier item 4. (a) They depend on training on a step-by-step
teacher's output: without it 10 passes lost a further 2.4 BLEU and 1 pass a further 7.4 (Mask-Predict) [read].
(b) The teacher's *most likely* output helps and its randomly drawn output does not (19.5 against 6.6), because
the point is to remove variety the student cannot model; weak students want a weak teacher (Zhou, Gu, Neubig,
2020, 1911.02727) [read]. For charts that is a real price: less variety, and our generator's habits baked in.
(c) More passes are not better: MaskGIT peaks at 8-12 and declines after [read].

The cache for our models [inferred]: a song is about 200 half bars, so the simplest design keeps the whole song
in the cache and never slides, which avoids the eviction problem, but only if the model was trained on contexts
that long with relative position codes. Check how `bars.py` codes position before building.

## 6. Rhythm-game items from 2024-2026 not in the other three reviews

- **Time-based Chart Partitioning** (Hanzen, Halina, Guzdial, AIIDE 2025). osu!mania: a note-time network, beat
  snapping by rule, then patterns looked up from human charts. Reported better note-time precision and local
  pattern coherence than AutoOsu. [recalled: search summary; publisher page blocked]
- **Ensomi R2** (hobby, osu!mania 4K, https://huggingface.co/sed-i/ensomi-r2) [read]. 4.5M weights in two
  networks; the lane-arranging one does not hear the audio. A "corpus prior" sets the chart's overall character
  from the 64 most similar human charts. One-player blind pairs; the human chart was preferred 3 of 3.
- **BarScript** (Lin, 2026, taiko, https://huggingface.co/JacobLinCool/softchart-barscript) [read]. 9M weights; one
  token stream per bar under a grammar, in three stages (plan, skeleton, detail). Kill conditions written in
  advance; one fired on every variant. Easier levels nest inside harder ones 66% of the time against 97% in human
  charts: the problem our level link addresses.
- **Robo-Saber** (Kim and others, Eurographics 2026, 2602.18319) [read, abstract]: simulated Beat Saber players
  learned from recorded play, offered for automated play testing. Nothing comparable exists for pad games.
- **Osu2MIR** (Liu & Donahue, 2025, 2509.12667) [read, abstract]: beat and bar-start labels extracted from osu!
  maps in genres ordinary beat datasets lack (anime, Vocaloid, game music); reliable when a map has one tempo
  marker or markers at least 5 s apart. A possible refresher set for the beat tracker.
- Search summaries only: a 2025 Tallinn thesis (240M-weight transformer, 100,000 osu! maps); a 2023 Ohio
  University student poster comparing enjoyment of generated and human DDR charts (no results on its page).

## 7. Eight experiments, ranked

Ranked by my judgement of expected value for "charts that look and play like human charts". Costs are estimates;
none was run. One GPU job at a time. 1-6 are about quality. **7 and 8 are the speed and size items.** 4a is free
in generator calls; 4b and 5 roughly double the rhythm stage and need 7 before they are usable on the site.

**1. Gate the critic before anything uses it.**
- *Do:* hold out entirely one generator the critic never sees (the step-by-step chooser, or an older bar model),
  one kind of damage, and the wrong-audio pairs of some songs. Train two critics: one on all three negative
  kinds, one on damaged and wrong-audio charts only (**no generated chart ever**). Ask of each: random arrows on
  human timing rated not human? wrong audio caught? held-out damage worse dose by dose? unseen generator caught?
  two sets of human charts told apart no better than chance?
- *Cheapest kill:* the random-arrows test on the first critic. Failing it means the old judge again.
- *Cost:* minutes of GPU for a small critic; the damage tools exist.
- *Success:* all five pass, and the never-saw-a-generator critic still rates our charts below human ones. It is
  then the referee: whatever it sees in our charts cannot be a fingerprint it was taught.

**2. Does seeing our own easier chart cost anything? Answer in plain sight.**
- *Do:* on validation songs write each level twice, once shown the human chart of the level below and once shown
  ours; compare on the summary measures and the gated critic.
- *Outcomes:* no difference: the mismatch is not our problem; stop. A clear difference: retrain the rhythm model
  with the human easier chart lightly damaged (steps dropped, added, moved one slot, at rates read off how our
  easier charts differ from human ones), the amount given as an input and chosen when writing.
- *Cost:* one generation run (about an hour), then minutes of training.
- *Success:* own-chart writing within noise of human-chart writing; easier steps kept stays near the human 92%.

**3. A referee embedding trained on human charts only.**
- *Do:* section 3's recipe: 8-bar windows, chart-fits-audio and which-level tasks; then distance, precision and
  coverage against held-out human windows.
- *Cheapest kill:* the controls. If human-against-human is not near zero, or planted damage and wrong audio do
  not move it dose by dose, or a random untrained network does as well, do not use the trained one.
- *Cost:* minutes of training; CPU for the rest.
- *Success:* passes the controls. It is then reported beside the play test, and is the only number here able to
  see lost variety.

**4. Steer the rhythm model with the critic while it writes.**
- *Do:* a left-to-right critic with a score at every half bar, trained on prefixes. (a) Every four bars clone the
  best-scored of the eight drafts and drop the worst. (b) At each half bar re-weight the model's top 20 options.
- *Cheapest kill, no generation:* does the score after 8, 16, 32 bars predict the same chart's final score? If
  prefixes are uninformative there is nothing to steer by.
- *Cost:* minutes of training; (a) one critic pass per four bars; (b) about 20 small passes per half bar.
- *Success:* better on the referee (3) and summary measures **at equal coverage**, not merely on the steering
  critic; then the blind play test.

**5. Subtract what our pipeline usually writes.**
- *Do:* fine-tune a copy of the rhythm model on charts the whole pipeline has already written (on disk); when
  writing, push each half bar's odds away from the copy. No critic.
- *Cheapest kill:* on held-out songs, does the copy predict our charts clearly better than the base model does?
  If not, the pipeline writes what the model says and there is nothing to subtract.
- *Cost:* minutes of training; one extra pass per half bar.
- *Success:* referee and summary measures move toward human as the push strengthens, before coverage falls.

**6. Only then let the critic change the generator, lightly.**
- *Do:* write many drafts, keep those the gated critic rates highest, add them to training as at most a quarter
  of the mix with the ordinary loss kept; retrain the critic; two or three rounds.
- *Cheapest kill:* after round one, compare with the unchanged model at a sharper draw across the whole
  quality-against-variety curve. If the curves coincide, the loop does what one dial does; stop.
- *Cost:* hours of generation per round; hard to undo once its charts are mixed into training sets.
- *Success:* a curve above the sharper-draw curve on the referee, confirmed by players.

**7. (speed) One-layer step-by-step parts, on the CPU path.**
- *Do:* move everything that reads audio features and the easier chart into a part run once per song; keep one
  layer that runs per step; train with the current model's odds as soft targets. Add the cache from the earlier
  review's E1, whole song kept, no sliding.
- *Cheapest kill, before training:* time one cached step in the site's own worker on the CPU path and on the
  graphics-card path, and time the glue code between calls. If glue dominates, this is the wrong fix.
- *Cost:* minutes of training per model; about a day of export work. Ends the byte-for-byte match with today.
- *Success:* equally likely choices per half bar within about 2% of today's model; at least half the
  milliseconds per step.

**8. (speed, and editing) All-at-once rhythm model taught by the step-by-step one; critic chooses what to redraw.**
- *Do:* train the all-at-once model on the step-by-step model's likeliest charts mixed with human ones; 8-12
  passes; then let a per-position critic pick which half bars to hide and redraw.
- *Cheapest kill:* teacher data alone, at 8 passes, on the rhythm-only measure. If it does not beat today's
  all-at-once model, stop, and do not expect "train three times longer" (Frontier item 4) to rescue it.
- *Cost:* minutes to an hour of training. Risk: less variety by construction; watch coverage.
- *Success:* Frontier item 4's goal, within 0.03 of the step-by-step model at 8 passes.

## 8. Could not verify or reach

- The AIIDE 2025 paper's page (blocked by an automated-visitor check); its entry rests on a search summary.
- Recipes of SeqGAN, MaliGAN, RankGAN, LeakGAN, C-RNN-GAN and MuseGAN are from memory; their numbers above come
  from Caccia and others' re-runs, which I read. Venues of the Azadi, Tanaka and Yang & Klein papers also.
- DExperts' second toxicity column came through garbled and is left out. Mask-Predict's text and table disagree
  on which setting gave 27.03 BLEU; I used the table.
- No trustworthy measurement exists of one-byte numbers on networks of about 5M weights, nor of CPU against
  graphics card in a browser for a network that small. Both must be measured here.
- No adversarial generator, critic-guided sampler, or play study with more than 22 people was found for any
  rhythm game. Two searches finding nothing is not proof there is nothing.
