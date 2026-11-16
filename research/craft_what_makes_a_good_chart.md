# What makes a chart good: what chart writers and players say, across games

Written 2026-11-15 for ddr-chart-gen. Web reading only; nothing was run and no chart was measured for this note.

Tags on claims: **[read]** = I opened the source during this review; **[recalled]** = from memory, or seen only in a
search-result summary and not checked against the page. Most pages were read through a tool that fetches a page and
extracts what was asked, so re-check a number before it goes anywhere public. Read as full text: the three Rock Band
Network pages (RBN-G, RBN-D, RBN-M), the 2010 paper on converting between difficulties (GOLD) and one contest
judge's notes (JUDGE).

Tags on principles: **[we measure this]** (the README already has the number) / **[measurable from a chart and
audio, not yet measured]** / **[needs a human]**.

Sources are cited by short keys such as (RBN-G); section 7 gives the URL for every key. One direct quote is used in
the whole note; everything else is paraphrase. "Translation (mine)" marks my own carrying-over of a rule from
another game to a dance pad: that is a guess until checked on our human charts.

**Words used.** *Chart*: the notes a player must hit for one song at one difficulty level. *Lane*: one of the
columns notes arrive in (a panel on a dance pad, a coloured button on a plastic guitar, a key). *Jump*: two panels at
once; guitar and keyboard games call several lanes at once a *chord*. *Freeze*: a step that is held down; other
games say hold, long note or sustain. *Run*: an unbroken string of fast notes (communities say "stream"). *Note
values*: quarter note = one per beat, 8th = two per beat, 16th = four per beat. *BPM*: beats per minute, the tempo.
*Strand* (communities say "layer"): one part of the music a chart can follow - the drums, the bass, the vocal, a
lead melody. *Thinning*: making an easier chart by removing notes from a harder one. *Link*: how closely two things
move together, from -1 to +1, as in the README. *Drum words*: bass drum = the low drum played by foot; snare = the
sharp drum on the back beats; crash = the loud cymbal used for accents.

**Who is speaking.** *Harmonix* made Guitar Hero 1-2 and Rock Band; its *Rock Band Network* (2009-13) let outside
authors publish songs and came with public authoring rules, kept alive by the fan group *C3*. *Clone Hero* and *YARG*
are free Guitar Hero-style games; *CSC* is a Clone Hero charting group. *osu!* is a PC rhythm game with several
modes - standard (click circles), taiko (a drum), mania (falling notes on keys, the closest to a pad); its *ranking
criteria* are the rules a chart must pass to be officially listed. *Beat Saber* is the VR sword game; *BSMG* is its
charting wiki and *ScoreSaber* a leaderboard with its own chart rules. *StepMania / ITG* are the free dance games
our human charts come from. *XDRV* and *Cytoid* are smaller games with written charting guides.

## 1. Ten-line summary: what recurs across games

1. **Every note sits on a sound the player can hear.** Notes with no sound are the most widely named fault (osu!, Beat Saber, Guitar Hero, dance judges). Leaving sounds out is fine, most of all at easy levels. [read]
2. **Follow one strand of the music at a time, and move to whichever strand carries the song** - at a section change, not in the middle of one (Harmonix, osu!taiko, Beat Saber, XDRV, keyboard guides, Cytoid). [read]
3. **The chart's intensity rises and falls with the song's.** A written rule in osu!, Beat Saber, ScoreSaber, Cytoid and XDRV; Harmonix applies it even to Easy. This is what our first player asked for. [read]
4. **Emphasis is relative, and the same sound gets the same treatment each time.** Big moves only for big sounds (Beat Saber, osu!, Harmonix, Cytoid, a dance judge). [read]
5. **Repeat when the music repeats, vary a little, change when the music changes, and mark the high point** (osu!, Beat Saber, XDRV, keyboard guides, both dance contests' score sheets). [read]
6. **Held notes are for sounds that ring long enough to hold, need air after them, and suit the end of a busy passage** (Harmonix, YARG, osu!mania, keyboard guides, the first DDR paper). [read]
7. **Space is part of the chart**: rests after phrases, and on a schedule at easy levels (Harmonix, osu!taiko, osu!mania, osu!). [read]
8. **The body must be able to do it without guessing**: alternate, do not leave the player twisted or turned away, no patterns with two plausible footings (dance, Beat Saber, Harmonix drums). [read]
9. **Easier charts are made by thinning the hardest one, and thinning keeps the song's accents** - never "delete every other note" - with limits that depend on tempo, and more air around everything as the level falls (Harmonix, Guitar Hero tutorial, Beat Saber, osu!). [read]
10. **Difficulty should be even within a chart and honestly labelled; "fun" is still judged by people.** The only lab result found: difficulty matched to the player's skill gives the most absorption. [read]

A caution on how far this carries. Dance communities write down fewer rules than osu! or Rock Band, and their main
written guides were already read for README Results 8. So much of the weight here comes from other games - and the
README has already shown one such convention (low notes left, high notes right) does not hold on a pad. Every
"not yet measured" item below should be checked on our human charts before anything is built on it.

## 2. Principles

### A. Following the music

- **A1. Every note sits on an audible sound; none without one.** Who: osu! and osu!mania rules (OSU, MANIA); Beat Saber wiki and ScoreSaber (BS-B, SS); the Guitar Hero tutorial, which faults added notes as much as dropped ones (GH2); Harmonix: the top chart is never made harder than the real part (RBN-G); a pad-contest judge calling a fast run he could not hear in the song artificial (JUDGE); a paper noting that notes without a sound are common in DDR charts (GM). [read] **[we measure this]** (steps on an audible event, Results 5, 15).
- **A2. Follow one strand at a time, two at most, and make it obvious which.** Harmonix: chart one guitarist at a time, though you may hop between players to take the most interesting part; for vocals, the most prominent part, not the hardest (RBN-M). osu!taiko: every note must belong to a nameable strand; do not follow several when it is unclear which leads (TAIKO). Beat Saber: pick a main rhythm, usually one instrument (BS-I). XDRV: never more than two parts at once. Keyboard guide: piling on strands just for difficulty is frowned on (NC). [read] **[we measure this]** (which separated instrument steps land on, Results 8; most- against least-vocal section, Results 14).
- **A3. Change strand where the music changes, and stay on each long enough to be heard.** Beat Saber: do not switch the main rhythm abruptly (BS-I). Keyboard guide: change occasionally; frequent changes confuse (NC). Cytoid judges ask whether the focus shifts at fitting points (CYT). [read] **[measurable from a chart and audio, not yet measured]** - we know *which* instrument, not *when* the switch comes or how long a strand is kept (check 10).
- **A4. Judge a sound in the full mix, not in the isolated instrument.** Harmonix: details heard in the drum track alone often vanish in the whole song, and charting them fills the part with notes that feel arbitrary; very quiet hits only if clearly audible in the game (RBN-D, RBN-M). [read] **[measurable from a chart and audio, not yet measured]** - it matters to us because we place steps from separated instruments, and a separated sound the mix drowns is not a sound to the player (check 11b).
- **A5. Emphasis is relative: big moves for big sounds only.** "If everything is emphasized, nothing is emphasized" (BS-I). Beat Saber: one block for a base sound, a double only for a bigger one; leaving out minor sounds is itself a way to stress the main ones (BS-B, BS-I). osu!: jumps as emphasis only where clearly set apart (OSU). Harmonix drums: two cymbals at once for extra weight; a crash on a strong beat gets the bass drum under it (RBN-D). The first DDR paper describes jumps as marking accents (DDC). [read] **[we measure this]** - and found it weak: jumps do not follow loudness even in official charts (Results 6c, 15). The sources say *accent*, not *loudness*, so the right test may be a different one (check 12).
- **A6. The same sound gets the same treatment each time.** Beat Saber (BS-B); ScoreSaber: a repeated sound of the same volume and pitch must not be charted two ways within a section (SS); Cytoid judges: similar sounds, similar patterns (CYT); Harmonix: one pitch keeps one colour, one chord one shape, and when thinning you remove the same things in every bar (RBN-G, RBN-D); the pad judge was thrown by a deliberate double step at one pause when the identical pauses around it had none (JUDGE). [read] **[we measure this]** for whole bars (arrows, jumps and freezes coming back with a repeated bar, Results 8, 14); per single sound it is **[measurable from a chart and audio, not yet measured]** (check 11).
- **A7. Held notes are for sounds that ring, need air after them, and can close a busy passage.** Harmonix: hold only a note that lasts longer than three quarters of a beat (half a beat under 100 BPM); if the player could not sensibly do anything during the hold, make it a tap; leave at least an eighth of a beat, normally a quarter, before the next note (RBN-G, RBN-M). YARG: holds of at least 0.2 s, gaps of 0.05-0.15 s. osu!mania: shortest hold a full beat on Easy, half on Normal, a quarter on Hard (MANIA). Keyboard guide: a hold may also stand for a background texture, and how many holds a chart has strongly colours its feel (NC). The DDR paper: freezes mark the move from an intense rhythmic passage to a calmer one (DDC). [read] **[we measure this]** for how many freezes and where (mellow against intense sections, phrase ends, sung notes: Results 10, 14, 15). Freeze *length* against how long the sound rings, and the gap after a freeze, are **[measurable from a chart and audio, not yet measured]** (checks 2, 3).
- **A8. Pitch maps to position by direction of movement - in guitar and keyboard games.** Harmonix: keeping the feel of a line going up or down outranks consistency; when a melody has more notes than lanes, reuse lanes in overlapping groups so the motion survives (RBN-G). YARG: pitch rises left to right, never placed by which speaker a sound comes from. Keyboard guide: keep it for first beats, accents and a phrase's highest and lowest notes; drop it when playability asks (NC). osu!taiko does not use pitch (TAIKO). [read] **[we measure this]** - and pad charts do not do it (50.3%, Results 8). One narrower version is untested: only at a phrase's highest and lowest notes.
- **A9. Chart what the performer meant, on the grid.** Harmonix: loose playing is written as intended and snapped to 16th notes (RBN-G). This supports `generate.vocal_led` moving each syllable to the nearest 16th line. [read] **[we measure this]** (steps on grid lines, Results 2).

### B. Structure over a song

- **B1. The chart's intensity follows the song's.** A written rule in osu! (OSU-S), Beat Saber (BS-I, SS), Cytoid (CYT) and XDRV; section 5 has the detail. [read] **[we measure this]** (link between steps per section and loudness, Results 15).
- **B2. Sections that sound alike are charted alike; sections that sound different are charted differently, in proportion.** osu!: set up ideas, then shift them when the song enters a new section, by as much as the section differs (OSU-S). ScoreSaber: a big musical change must bring a charting change (SS). Keyboard guide: the chart takes the song's form - if the song goes A A B A, so does the chart; choruses are the most consistent, verses may vary (NC). Cytoid: structure well defined, shifts not abrupt (CYT). Both dance contests score structure by name (TS). [read] **[measurable from a chart and audio, not yet measured]** at the scale of whole sections; Results 14 looked at four-bar groups (check 8).
- **B3. A gradual change in the song is charted gradually.** osu! says so directly (OSU-S); XDRV: build-ups get harder patterns. [read] **[measurable from a chart and audio, not yet measured]** (check 9).
- **B4. The chart has an arc with a marked high point and eases off at the end.** Keyboard guide: opening, rise, climax, fall; mark the climax, for instance by varying the last chorus (NC). Beat Saber: chorus or drop most intense, bridge in between, ending winds down (BS-I). [read] **[we measure this]** (song shape over 12 parts, Results 8; ours are flatter).
- **B5. Repeat when the music repeats - varied a little, never pasted.** osu!: repeat with the song, but so that it does not feel copied (OSU-S). XDRV: mirror a returning pattern, and after three mirrors write a new one. Keyboard guide: a recurring musical figure gets a recurring, memorable pattern, strongest in the chorus, changed when the figure changes (NC). Beat Saber: identical repeats get boring (BS-I). Guitar games differ - they transcribe, so exact repeats are correct, and the 2010 paper counts inconsistency on a repeated passage as breaking Harmonix's guidelines (RBN-G, GOLD). Human taiko and DDR charts use only about 14-16% of all possible eight-step rhythm patterns (TN). [read] **[we measure this]** (identical and mirrored arrows on a returning bar, exact copies, favourite bar rhythms: Results 8, 10, 14).
- **B6. Space is part of the chart.** Harmonix: when a note is removed, never stretch the one before it to fill the hole - the gap is there so the player can think ahead (RBN-G). osu!taiko requires rests on a schedule (section 3). osu!mania: a long run needs a pause after each musical phrase; full breaks only where the song is very calm (MANIA). osu!: at its easiest level, a gap of a beat or more every two bars (OSU). [read] **[we measure this]** for how many rests (Results 10); *where* they fall is **[measurable from a chart and audio, not yet measured]** (check 6).
- **B7. A sound that happens once should stand out.** osu! (OSU-S). Harmonix: on Medium, the seldom-used fifth lane is saved for one-off moments - a slide, the bridge, the last big note of a solo (RBN-G). [read] **[needs a human]** to say whether a moment stands out; a rough stand-in is whether a chart's rarest moves sit on the song's one-off moments.

### C. Physical flow and readability

- **C1. Alternate feet; no forced same-foot-twice at speed; crossed legs only on purpose.** The dance guides of Results 8; the pad judge's most frequent complaint after bad timing (JUDGE); the 2018 contest asks judges whether unintended double steps are absent (TS). Beat Saber's version: swings must alternate forehand and backhand, strictly at the top levels and loosely at easy ones (BS-B, BS-D). [read] **[we measure this]** (`src/flow.py`).
- **C2. Do not leave the player turned to one side, or away from the screen, for long.** The DDR paper says charters avoid it (DDC); the judge marks charts down for facing left too long, several times (JUDGE); a current foot-assignment tool charges a cost for facing away and for spins (STEP). [read] **[measurable from a chart and audio, not yet measured]** - we count crossed and twisted-backwards steps, not time spent turned (check 4).
- **C3. The player must be able to tell which foot goes where.** Contest criterion: patterns consistent, unambiguous, playable on instinct (TS). The judge double-stepped through a crossover passage without knowing why (JUDGE). Charters place mines (panels to avoid) as a hint that a change of foot is meant (STEP). Beat Saber lists ambiguous patterns among weak charting (BS-I). [read] **[measurable from a chart and audio, not yet measured]** - `flow.py` already searches every footing; the gap between the best and the second best is a direct ambiguity score (check 5).
- **C4. Hard moves need a run-up and a way out, more so at easier levels.** Beat Saber: every pattern needs a set-up before it and an escape after (BS-B). Harmonix drums: on Medium drop the note right after a crash in fast songs; on Hard a two-cymbal hit only with empty space around it (RBN-D). Guitar: on Hard avoid quick leaps between the two outermost lanes (RBN-G). [read] **[we measure this]** for jumps squeezed between fast neighbours; the space around jumps *level by level* is **[measurable from a chart and audio, not yet measured]**.
- **C5. No jumps in the middle or at the end of a fast run.** The judge: it makes a pad chart feel like a keyboard chart (JUDGE). osu!mania limits chords inside fast runs level by level (MANIA). [read] **[we measure this]**.
- **C6. The same rhythm can feel smooth or punchy depending on the order of lanes; choose to fit the passage.** Keyboard guide: a run that rolls across the lanes flows, one that changes side on every note hits hard (NC). Translation (mine): runs that sweep round the pad against runs that bounce between far panels. [read] The feel itself is **[measurable from a chart and audio, not yet measured]** (distance moved per step, per section); whether it suits the passage **[needs a human]**.

### D. Difficulty

- **D1. Hardness is more than notes per second.** A DDR difficulty study separates how many, how fast and how irregular from which arrows (GROOVN). CSC's guitar scale rises with speed, with how often fast passages come and with hand movement, not with a note count (CSC-D). Beat Saber: pattern choice should set difficulty more than rhythm; notes per second is only a reference (BS-D). [read] ITG ratings are said to track survival, so awkward-footing charts rate low yet are hard to play accurately [recalled, search summary only]. **[measurable from a chart and audio, not yet measured]** - our level is set mainly by density and note values; longest run, fastest burst and footing awkwardness are computed by `flow.py` but not part of the level.
- **D2. No spike the music does not justify.** osu! (OSU); ScoreSaber: no pattern much faster than the rest of the chart supports (SS); Cytoid: spikes reasonable and predictable (CYT); Beat Saber: fast bursts are the usual spike, and unusual moves should be introduced early and plainly (BS-I); the pad judge: an ending run far harder than the rest (JUDGE). [read] **[we measure this]** (busiest bar against average bar, Results 10; longest run of fast notes, 10 against the human 5, Results 15).
- **D3. The level printed on a chart must be honest.** A judged item in the 2018 contest (TS); Beat Saber: rename a chart that is harder than its label (BS-D). Human labels do not agree between chart collections: a model trained on one is off by up to a level on another, and when people were asked which of two charts is harder (217 answers), the model agreed with them more often than the original labels did in four of five collections - only the studio-made ITG labels did better (FRANKS). [read] **[needs a human]**.
- **D4. Matched difficulty is what feels best.** 201 students playing Beat Saber: difficulty matched to skill gave the most absorption; too hard lowered it; too easy did not (FLOW). Harmonix: nobody complains that Easy is too easy, they move up (RBN-G). Translation (mine): many closely spaced levels is the right product, and at the bottom it is safer to err easy. [read] **[needs a human]**.
- **D5. Easier charts are made from the hardest by taking away, one level at a time.** Harmonix, the Guitar Hero tutorial and Beat Saber all work top-down (RBN-G, GH2, BS-D); the tutorial adds that nothing missing from a harder chart appears in an easier one. In real DDR charts the easier ones overlap the harder ones heavily but are not exact subsets (DDC). [read] **[we measure this]** (easier steps kept: human 92.2%, Results 15).
- **D6. Thinning keeps the song's feel; it is not "delete every other note".** Harmonix says it three ways: keep the strong beats even when they fall between the main beats; on Medium pick the notes that best carry the feel, not every quarter note; in a drum fill find the pattern of accents and keep that (RBN-G, RBN-M, RBN-D). The 2010 paper's learned model chose what to drop from two things only - time since the last kept note and whether the note is on the beat - and its own listed failures were dropping held notes that fall off the beat and ignoring tempo (GOLD). [read] **[measurable from a chart and audio, not yet measured]** (check 1).
- **D7. The easiest charts are a different kind of chart, not only a sparser one.** Harmonix drums: Easy never uses hands and foot together; quiet sections become bass drum and snare, loud sections hands only (RBN-D). Beat Saber: lower levels follow the song's basic pulse, and every level keeps the song's key moments (BS-D). A Beatmania paper: easy charts follow the melody only (GM). [read] For pad charts the README's own numbers contradict that last specific - easy charts are *more* drum-led (83% against 61%) - so take the general point only. **[we measure this]** in part (note values and instrument by level).
- **D8. The limits depend on tempo, not only on note values.** Harmonix: above 160 BPM a Hard chart should not demand continuous 8th notes; the drum limits change at 140 and 170 BPM (RBN-G, RBN-D). osu! writes its limits for 180 BPM, loosens them towards 120 and 90 and tightens them towards 240 (OSU-BPM). [read] **[measurable from a chart and audio, not yet measured]** - we match the note-value mix per level overall; whether it is right at each tempo is unchecked (check 7).

### E. What people call boring or bad

- Steps off the sound, on no sound, or the whole chart slightly out of time: first in the judge's notes (JUDGE [read]) and reportedly first in forum lists of what makes a chart good [recalled: thread unreachable]. **[we measure this]**
- Flat: every section the same weight, a chorus no different from a verse (BS-I, OSU-S [read]). **[we measure this]** - and it was our first player's complaint.
- Too few steps where the song is busy, too many where it is not (XDRV, JUDGE [read]). **[we measure this]**
- Copy-paste: the same bars again and again, or a hard chart pasted from the level below with runs added (OSU-S, JUDGE [read]). **[we measure this]** (our hard charts repeat a four-bar group unchanged 16.9% of the time against the human 5.3%, Results 14).
- Generic: only stock patterns, nothing particular to this song (XDRV [read]). Both dance contests give points for originality (TS [read]). **[needs a human]** - our "does this look human" judge cannot see it.
- Uncomfortable at speed: forced double steps, long stretches turned sideways, twists (JUDGE [read]). **[we measure this]**, except facing (C2).
- A sudden spike, or a level label that lies (D2, D3).
- Easy charts with long empty stretches or nothing enjoyable in them. Harmonix: Easy must still be fun, with no giant empty sections (RBN-M). Beat Saber: a chart that feels too easy is usually leaving the music out (BS-I). [read] **[we measure this]** (long stretches of sound without steps, Results 14, 15).
- The wrong song: some music does not suit a pad chart at all (JUDGE [read]). **[needs a human]**, though "how many levels a song honestly carries" (Results 5) is a start.
- The charter's habits overriding the song (GROOVN [read]). **[needs a human]**.

## 3. Rules for making the easier levels

All [read] unless marked. Guitar games have four levels (Expert, Hard, Medium, Easy); columns give what each lower
level changes. Last column is my translation to a pad.

| # | rule (source) | Hard | Medium | Easy | on a dance pad (mine) |
|---|---|---|---|---|---|
| 1 | Order of work (RBN-G, GH2, BS-D) | copy the top chart, simplify | copy Hard, simplify | copy Medium, simplify | each level is a thinning of the one above; b3 builds upward instead, which is fine while the kept share matches (92%) |
| 2 | Fastest notes, guitar (RBN-G) | remove movement at 16ths or faster, by tempo; above 160 BPM also thin steady 8ths (drop every fourth note in each half bar) | remove the remaining 8ths; notes on strong beats | remove quarter notes where possible; about two beats between notes | a ceiling on note value per level, lowered again in fast songs |
| 3 | Do not thin mechanically (RBN-G, RBN-M) | keep accents between the beats if they are the song's strong points | keep such an accent and clear space round it rather than drop it; pick the notes that carry the feel | - | survivors should be the accented notes, not the on-beat ones by default |
| 4 | Three notes in the time of two (RBN-G, RBN-D) | drop the second or third | keep only the first; drums: plain quarter notes | - | same |
| 5 | Never fill the hole (RBN-G) | do not lengthen the note before a removed note | same | same | do not turn the step before a removed step into a freeze |
| 6 | Chords (RBN-G) | keep every chord; no three-note chords, no widest stretch | keep chords, narrow shapes only; quick chord changes become single notes | none | jumps kept at Hard; at Medium not in quick succession; none at the bottom |
| 7 | Lanes (RBN-G, YARG) | all five | four; the fifth only at one-off moments | three; yet every lane used at the top appears at least once | easy levels use all four panels but never need a turn; Beat Saber likewise bans crossed arms at its two easiest levels (BS-D) |
| 8 | Re-fit after thinning (RBN-G) | re-choose lanes so the line still moves the right way; more time allows simpler, step-by-step motion | again | again | re-choose arrows for the thinned chart rather than keep the survivors' panels |
| 9 | Holds, guitar (RBN-G) | as at the top (gap of a quarter beat) | each hold half a beat shorter, about a beat free before the next note | a further quarter beat shorter, at least a beat free; a stub becomes a tap | the gap after a freeze grows as the level falls |
| 10 | Holds, osu!mania (MANIA) | shortest hold a quarter beat | half a beat; nothing during a half-beat hold | a full beat; nothing during a one-beat hold | no steps inside a freeze at easy levels |
| 11 | Fast runs (RBN-D, OSU, MANIA) | drum rolls of 16ths for a beat or two, not at 140+ BPM; osu!: 5 notes at most | rolls become 8ths; mania: at most 5 quarter-beat notes in a row | quarter notes; mania: at most 5 half-beat notes in a row | a cap on run length per level |
| 12 | Two things at once, drums (RBN-D) | hands and foot fully independent | no foot or snare between the time-keeping hand's notes; never three limbs at once | never hands and foot together in a section; nothing paired with the bass drum | one demand at a time at easy levels: no jump beside a fast step |
| 13 | Thin the same way everywhere (RBN-D) | remove about half the small accents, the same ones all through; same choice bar to bar | same | same | whatever a level drops, it drops throughout a section |
| 14 | Room after big hits (RBN-D) | two-cymbal hits only with a beat of space | drop the note right after a crash in fast songs | - | space after a jump grows as the level falls |
| 15 | Tempo limits, drums (RBN-D) | steady 8ths up to about 170 BPM | steady 8ths only under 140 BPM; foot on beats only above about 105; one foot note a bar at 170+ | one foot note a bar at 170+ | ceilings in steps per second, not in note values |
| 16 | Scheduled rests, osu!taiko (TAIKO) | 1.5 beats every 32-36 beats (top level: 1 beat every 16-20) | 2 beats every 32-36 | 3 beats every 32-36 | a guaranteed breather about every 8-9 bars at easy levels |
| 17 | How much thinner, Beat Saber (BS-B, BS-D) | about 20% fewer notes per level down; typical notes a second from 0.8-2.3 at the easiest to 3.2-10.7 at the top | | | ours: 1.0 / 2.5 / 3.8 a second at levels 3 / 8 / 12 |
| 18 | Key moments survive (BS-D, RBN-M) | every level keeps the song's key moments | same | an important crash is kept in place of the foot notes; busy sections may have more notes; no giant empty sections | a section-opening jump and a phrase-ending freeze at every level |
| 19 | Comfort rules relax downward (RBN-G, BS-D) | - | no notes that demand a special technique | Beat Saber: strict alternation not required | already in `flow.py`: slow steps leave time to reposition |
| 20 | Guitar Hero tutorial (GH2) | a beat between the two outermost lanes; fastest strumming halved; in 16th runs keep the highest and lowest notes and simplify between; break steady 8ths every bar or two | no fifth lane; 8ths or slower; strongest beats first; half a beat of rest after a hold | three lanes, no chords, a beat between notes | - |
| 21 | Community rules of thumb [recalled: page gone, search summary only] | at most seven 8ths in a row | mostly quarter notes | mostly half notes | - |

Harmonix's stated aims per level (RBN-G): Hard is the sensible version, playable perfectly by a top-level player
with little practice; Medium is the hardest to write and the most important, because most casual players start
there; Easy must leave time to look at the screen, find the button, press, and look back up. [read]

Evidence that such rules can be learned rather than written: a simple statistical model trained on 25 Guitar Hero
songs and tested on 6 unseen ones placed its notes where the official easier charts have theirs 88% / 64% / 70% of
the time (Hard / Medium / Easy) and recovered 93% / 92% / 68% of the official notes; four of five players found its
charts about as good as the official ones (GOLD). [read] Five players is a hint, not a result.

## 4. Twelve cheap checks

Each reads: the claim; the number A to compute on our human charts; then the same number on our generated charts.
All use charts and audio already on disk; none trains or runs a model. If the human number shows no pattern, the
principle does not hold for pad charts and is dropped - a result too, as with low-left-high-right. If humans show it
and ours do not, that names a concrete gap. Rough cost: minutes each; 3, 8, 10 and 11 need separated instruments.

1. **Which steps survive thinning** (D6, table rows 3 and 8). For every two adjacent human levels of a song, mark each step of the harder chart kept or dropped (a step at the same moment in the easier chart). A = share kept, split by: on the beat / half-beat / quarter-beat; loudest third against quietest third of that song's sound starts; first or last step of a run; freeze or tap; first beat of a four-bar group. Also, of kept steps, the share on the same panel. Then the same table for our level pairs.
2. **Air after a freeze** (A7, row 9). A = typical beats and seconds between a freeze's end and the next step, per level; share of freezes followed within a quarter beat; share of steps that fall inside a freeze, per level. The claim predicts the gap grows as the level falls.
3. **Freeze length against the sound** (A7). A = freeze length in beats, spread per level; share under three quarters of a beat; and freeze length divided by the time until that instrument's loudness has halved.
4. **Time spent turned** (C2). From `flow.py`'s footing, call the body straight when the feet are on Left and Right, half-turned when one foot is on Up or Down, fully turned when the feet are on Up and Down. A = share of steps taken half- and fully turned; longest stretch in beats without returning to straight; balance between turned-left and turned-right.
5. **Ambiguous footing** (C3). For each fast passage (steps under 0.25 s apart), the `flow.py` cost of the best footing and of the best footing that starts on the other foot. A = share of passages where the two differ by less than one cost unit.
6. **Where the rests fall** (B6, row 16). A = share of rests of two beats or more that begin in the last bar of a four-bar group (25% if phrases were ignored); and, up to Medium, the longest stretch in beats without such a rest.
7. **Limits by tempo** (D8, rows 2 and 15). Per level and tempo band (under 110, 110-140, 140-170, over 170 BPM): A = steps per second, share of steps that are 8ths and 16ths, longest run in seconds. If humans keep steps per second steady across tempo and we keep the note-value mix steady, our fast songs are too hard for their level and our slow songs too easy.
8. **Section contrast** (B2). Cut each song into 8-bar sections. For every pair within a song: how different they sound (loudness per pitch band and per separated instrument) and how different the chart is (steps per bar, mix of bar rhythms, share of jumps and freezes). A = the link between the two, averaged over songs; and the chart difference for the most alike-sounding pairs (the claim: alike, not identical).
9. **Build-ups** (B3). Find stretches of 4-8 bars where loudness, or drum hits per bar, rises bar after bar. A = share in which steps per bar never falls from one bar to the next; the average rise in steps per bar from first to last; the bar after the build against the bar before it.
10. **When the followed instrument changes** (A3). Per bar, the separated instrument most steps land on. A = typical length in bars of a stretch on one instrument; changes per minute; share of changes within one bar of a section boundary (a bar that sounds sharply different from the one before).
11. **One sound, one treatment** (A6, A4). (a) In the separated drums, sort sound starts into low, middle and high (roughly bass drum, snare, cymbals) and by position in the bar; within each 8-bar section, for each kind-and-position, the share that get a step. A = share of such cells that are all-or-nothing (under 10% or over 90%). (b) A = share of steps whose only nearby sound start is in an instrument about 12 dB or more under the full mix at that moment - the "drowned sound" rate.
12. **Jumps mark accents, not loudness** (A5). A = jump rate on the first beat of a four-bar group, on other first beats, and elsewhere; on sound starts with a crash (a burst of high-pitched energy in the drum part that rings 0.3 s or more) against those without; and on the first step after a rest of two beats or more. Loudness alone showed nothing in Results 15; this asks the question the sources actually pose.

## 5. Intensity and dynamics

Our first player said a passage where the rapper pushes hard over dropped drums went quiet, that the run should
end on a hold, and that intense and calmer parts should be felt and should match the song (README Results 15).
What the communities say about exactly that:

- **It is a rule, not a taste.** osu!: intense sections get denser rhythm than calm ones (OSU-S). Beat Saber: a section's intensity should track the song's energy and be in proportion across sections (BS-I); ScoreSaber: no section raised or lowered too far against the rest of the song (SS). Cytoid judges ask whether the difficulty matches the song's intensity (CYT). XDRV names both faults: a chart weaker than its song and a chart stronger than its song. The 2018 dance contest asks for a convincing musical reason for anything heavier (TS). [read]
- **Intensity has more than one dial.** osu!: denser rhythm, bigger distances, faster held notes, more complex shapes (OSU-S). Beat Saber: bigger hits, wider spacing, larger turns, faster rhythm - and leaving out small sounds so the big ones stand out (BS-I). XDRV: harder, more technical patterns at drops and build-ups, simpler ones in calm parts. Harmonix Easy drums change *which limbs* play: quiet sections bass drum and snare, loud sections both hands (RBN-D, RBN-M). [read] On a pad the dials would be steps per second, note values, jumps, size of movement and fewer freezes. Results 15 found human pad charts turn mainly the first and last: density follows loudness with a modest link (+0.26 to +0.36), freezes are about twice as common in mellow sections, jumps do not follow loudness. Whether *movement size* follows intensity is untested (C6).
- **It is relative to the song.** Beat Saber: take the pace that matches the song's own tempo as the base and go above or below it for emphasis (BS-I). [read] Our intensity curve is already in units of the song's own average.
- **Gradual in the song, gradual in the chart; sudden in the song, sudden in the chart** (OSU-S, SS). [read] Unmeasured (check 9).
- **Where the peak goes.** Chorus or drop highest, bridge in between, ending winds down (BS-I); an arc with a marked climax (NC). osu!taiko reserves its "highlight" marker for choruses and emphasised sections (TAIKO). [read] Rock Band song files carry hand-placed markers telling the on-screen band to play "mellow" or "intense" (RBN-G) [read]; how consistently authors used them was not checked. If they are reliable, official Rock Band files are a source of human-labelled intensity.
- **Follow whatever carries the intensity.** Chart one part at a time, hopping to the most interesting; for vocals the most prominent part (RBN-M); vocals are an ordinary strand to chart in Beat Saber (BS-B). [read] This is the principle behind `generate.vocal_led`: when the drums drop out and the vocal carries the song, the vocal is the part to chart.
- **An intense passage without a clear beat still wants notes.** Harmonix: for clouds of guitar sound with no clear rhythm, a stream of 16th notes is more satisfying than long holds (RBN-G). [read]
- **Ending a run on a hold is standard.** Harmonix treats the last big note of a solo or of the song as an event of its own, and holds any note that rings longer than three quarters of a beat (RBN-G). The DDR paper: freezes mark the move from an intense passage to a calm one (DDC). [read] Results 15: human charts end a busy phrase with a freeze 27-37% of the time.
- **Easy levels follow intensity too.** Harmonix: Easy may have more notes in a very busy section and must not have giant empty ones (RBN-M); Beat Saber: every level highlights the song's key moments (BS-D). [read]
- **Do not overshoot.** ScoreSaber and osu! both guard against sections pushed beyond what the song supports (SS, OSU). [read] This matches our own finding: the stronger the dynamics nudge on the step-by-step model, the easier its charts were to tell from human ones (Results 15).
- **How strong the evidence is.** These are rules and opinions of experienced chart writers, agreed across five communities. No study was found in which players rated charts with and without intensity-following. The nearest lab work is about overall difficulty (FLOW, D4). One playtest by one person is still the only direct evidence for our own charts.

## 6. What could not be reached

- The Rock Band community's "Quick Guide to Reduction Rules" and drum-reduction threads (rhythmgamingworld.com): pages now missing; row 21 rests on a search summary.
- Forum threads on "what constitutes a good chart" and "how to judge a simfile" (flashflashrevolution.com): blocked by an automated-visitor check, which I did not try to get past.
- Reddit r/Stepmania threads on charting advice and on how ITG ratings treat technical charts: blocked.
- The "ITC" dance charting guide that a Reddit thread recommends: not found by search.
- Harmonix's 2007 conference talk as reported by GameSpot, a Sound & Vision interview with a Harmonix audio lead, and the "Laws of guitar authoring" forum post: refused the request. An Engadget interview was read and had nothing on chart writing.
- CSC's rules for lower difficulties: published only as an image. Clone Hero's own charting standards live mostly in videos and chat servers; no written standard was found beyond CSC's and YARG's submission rules.
- Rock Band Network pages were read from an Internet Archive copy (the live site's security certificate has expired). The end of the Easy drums section was cut off.
- A 2025 Beat Saber study of mental effort (32 players) and judge comments from the two dance contests were seen only in search summaries and are not used above.

## 7. Sources

- **RBN-G** Guitar and Bass Authoring, Rock Band Network / C3 documentation: https://web.archive.org/web/20240303200020/http://docs.c3universe.com/rbndocs/index.php?title=Guitar_and_Bass_Authoring
- **RBN-D** Drum Authoring, same: https://web.archive.org/web/20250108120341/http://docs.c3universe.com/rbndocs/index.php?title=Drum_Authoring
- **RBN-M** Common Authoring Mistakes, same: https://web.archive.org/web/20250105101737/http://docs.c3universe.com/rbndocs/index.php?title=Common_Authoring_Mistakes
- **GH2** Guitar Hero II tutorials by mariteaux: https://mariteaux.somnolescent.net/modding/guitar-hero/tutorials/authoring-lower-difficulties/ and https://www.nofi.mariteaux.somnolescent.net/modding/guitar-hero/tutorials/authoring-expert-guitar/
- **GOLD** Gold and Olivier, "Using Machine Translation to Convert Between Difficulties in Rhythm Games", AAAI AIIDE 2010: https://cdn.aaai.org/ojs/12396/12396-52-15924-1-2-20201228.pdf
- **CSC**, **CSC-D** Custom Songs Central guest-charter rules and guitar difficulty scale: https://customsongscentral.com/monthly-pack-submission-guidelines , https://customsongscentral.com/diff-guitar
- **YARG** submission rules and lower-difficulty range shifts: https://wiki.yarg.in/wiki/YARN_submission_guidelines , https://wiki.yarg.in/wiki/5-Fret_Guitar_Lower_Difficulty_Range_Shifts
- **OSU**, **OSU-S**, **OSU-BPM** osu! ranking criteria, the simplified version, and scaling by tempo: https://osu.ppy.sh/wiki/en/Ranking_criteria/osu%21 , https://osu.ppy.sh/wiki/en/Ranking_criteria/Simplified_ranking_criteria , https://osu.ppy.sh/wiki/en/Ranking_criteria/Scaling_BPM
- **MANIA**, **TAIKO**: https://osu.ppy.sh/wiki/en/Ranking_criteria/osu%21mania , https://osu.ppy.sh/wiki/en/Ranking_criteria/osu%21taiko
- **BS-B**, **BS-I**, **BS-D** Beat Saber wiki, basic and intermediate mapping and making lower difficulties: https://bsmg.wiki/mapping/basic-mapping.html , https://bsmg.wiki/mapping/intermediate-mapping.html , https://bsmg.wiki/mapping/downmapping.html
- **SS** ScoreSaber mapping criteria: https://wiki.scoresaber.com/ranking/criteria/mapping-criteria.html
- **NC** CosmoVibe's "Rhythm Simulation Guide" for four-key keyboard charts (pages structure, layering, themes, hold, flow, pr, chords): http://www.cosmovibe.com/ncguide/
- **XDRV** EX-XDRiVER charting guide, general practices: https://theblockiest.github.io/xdrv-charting-guide/patterns/general-practices
- **CYT** Cytoid contest judging criteria: https://cytoid.io/posts/contest-judgement-criteria
- **TS** Technical Showcase 3 and 4, dance-pad chart contests (ITG community), rules and score sheets: https://xrgtmx.github.io/Technical-Showcase-3/guidelines.html , https://xrgtmx.github.io/Technical-Showcase-4/guidelines.html
- **JUDGE** One judge's notes on entries to a 2016 pad-chart contest ("Summer Contest 2016"): https://docs.google.com/document/d/19GFPE372hdUbMyduSzLOj03kxtvViGuXSOIMaJzdHA4
- **DDC** Donahue, Lipton, McAuley, "Dance Dance Convolution", 2017: https://ar5iv.labs.arxiv.org/html/1703.06891
- **TN** Halina and Guzdial, "TaikoNation", 2021: https://ar5iv.labs.arxiv.org/html/2107.12506
- **GM** Lin, Xiao, Riedl, "GenerationMania", 2019: https://ceur-ws.org/Vol-2313/KEG_2019_paper_13.pdf
- **FRANKS** Franks et al., "Ordinal Regression for Difficulty Estimation of StepMania Levels", 2023: https://ar5iv.labs.arxiv.org/html/2301.09485
- **FLOW** Lemmens and von Münchhausen, "Let the beat flow", Acta Psychologica 232, 2023: https://dare.uva.nl/id/d9fed69c-e25f-442a-b635-c256755e4ec3
- **STEP** mjvotaw, notes on assigning feet to steps: https://mjvotaw.github.io/posts/step-annotation/step-annotations
- **GROOVN** D'Amato, a study of arrow-placement difficulty: https://groovn.blogspot.com/p/intro.html
