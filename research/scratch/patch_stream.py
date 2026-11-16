"""Show each level as soon as it is written (browser side): webgen.py, web/worker.js, web/app.js. The generator's part
(generate.timing_steps yielding a "level" note when the settings say "stream") comes separately; without it nothing is
announced and everything behaves as before."""
import pathlib
edits = {}
def sub(path, old, new):
    s = edits.get(path) or pathlib.Path(path).read_text(); assert s.count(old) == 1, (path, s.count(old), old[:80]); edits[path] = s.replace(old, new)

# ---------------- webgen.py
sub("src/webgen.py", '''        name, x = next(gen)
        while True:
            lap("python: " + BETWEEN.get((prev, name), "arrows" if name == "dur" else name))''', '''        name, x = next(gen)
        while True:
            if name == "level":                                  # not a network request: generate.timing_steps says one level's chart
                on_request(name, x); name, x = gen.send(None)    # is finished (settings "stream")
                continue
            lap("python: " + BETWEEN.get((prev, name), "arrows" if name == "dur" else name))''')
sub("src/webgen.py", '''async def analyse(id, wav, rate, title, artist, music, run, progress):''', '''def level_of(c):
    return dict(level=c["level"], slot=c["slot"], difficulty=SLOT_NAMES[c["slot"]], steps=len(c["t"]), steps_per_second=round(float(c["nps"]), 2))


async def analyse(id, wav, rate, title, artist, music, run, progress, announce=None):''')
sub("src/webgen.py", '''    song carries, easiest first (difficulty = the StepMania name of slot 0-4: Beginner ... Challenge)."""''', '''    song carries, easiest first (difficulty = the StepMania name of slot 0-4: Beginner ... Challenge).
    announce(JSON of one such level): called as soon as that level's steps are settled, easiest first, long before the
    rest is; from then on write() may be called for it while this is still running (their network requests alternate)."""''')
sub("src/webgen.py", '''    meta = json.load(open("models/meta.json"))
    T, nlev = mel.shape[0], len(meta["levels"])''', '''    meta = dict(json.load(open("models/meta.json")), stream=announce is not None)
    T, nlev = mel.shape[0], len(meta["levels"])''')
sub("src/webgen.py", '''    def on_request(name, x):
        seen[name] = seen.get(name, 0) + 1''', '''    def on_request(name, x):
        if name == "level":                                     # x: the song so far (the very dict returned at the end) and which chart is new
            SONG.update(id=id, song=x["song"], clock=clock); SONG.setdefault("written", {})
            announce(json.dumps(level_of(x["song"]["todo"][x["index"]])))
            return
        seen[name] = seen.get(name, 0) + 1''')
sub("src/webgen.py", '''    SONG.update(id=id, song=song, written={}, clock=clock)
    levels = [dict(level=c["level"], slot=c["slot"], difficulty=SLOT_NAMES[c["slot"]], steps=len(c["t"]), steps_per_second=round(float(c["nps"]), 2))
              for c in song["todo"]]''', '''    SONG.update(id=id, song=song, clock=clock, done=True); SONG.setdefault("written", {})    # (charts written meanwhile stay)
    levels = [level_of(c) for c in song["todo"]]''')
sub("src/webgen.py", '''    return json.dumps({"sm": sm, "chart": chart, "written": sorted(todo[i]["level"] for i in written), "complete": len(written) == len(todo), "info": info})''',
    '''    return json.dumps({"sm": sm, "chart": chart, "written": sorted(todo[i]["level"] for i in written),
                       "complete": bool(SONG.get("done")) and len(written) == len(todo), "info": info})     # (not while more levels are still to come)''')

# ---------------- web/worker.js
sub("web/worker.js", '''// Answers one network request from webgen: x = {input name: [type, data, dims]}; only the inputs a file declares are fed.
async function run(name, x) {''', '''// Answers one network request from webgen: x = {input name: [type, data, dims]}; only the inputs a file declares are fed.
// One at a time: while a song is analysed, a level already announced may be written, and the two take turns here.
let turn = Promise.resolve();
function run(name, x) { const p = turn.then(() => run1(name, x)); turn = p.catch(() => {}); return p; }
async function run1(name, x) {''')
sub("web/worker.js", '''let queue = Promise.resolve();
onmessage = ({ data: m }) => {
  if (!["analyse", "write", "tags"].includes(m?.type)) return;
  queue = queue.then(async () => {''', '''let queue = Promise.resolve(), analysing = null, early = Promise.resolve();   // analysing: the id of the song being analysed
onmessage = ({ data: m }) => {
  if (!["analyse", "write", "tags"].includes(m?.type)) return;
  const fail = (err) => postMessage({ type: "error", id: m.id, message: String(err?.message ?? err) });
  if (m.type === "write" && analysing === m.id) {   // a level announced while its song is still analysed: written at once, not after
    early = early.then(async () => {
      const webgen = await ready;
      const out = JSON.parse(await webgen.write(m.id, m.levels, run, (stage, done, total, text) => postMessage({ type: "progress", id: m.id, stage, done, total, text })));
      postMessage(out.error ? { type: "error", id: m.id, code: out.error, message: "this song is no longer analysed here; analyse it again" } : { type: "charts", id: m.id, ...out });
    }).catch(fail);
    return;
  }
  queue = queue.then(async () => {''')
sub("web/worker.js", '''      const out = JSON.parse(await webgen.analyse(m.id, m.wav, m.rate, m.title ?? "", m.artist ?? "", m.music, run, progress));
      fronts = [];                                             // only the analysis uses it''', '''      analysing = m.id;
      let out;
      try { out = JSON.parse(await webgen.analyse(m.id, m.wav, m.rate, m.title ?? "", m.artist ?? "", m.music, run, progress,
                                                    (level) => postMessage({ type: "level", id: m.id, level: JSON.parse(level) }))); }
      finally { analysing = null; }
      await early.catch(() => {});                             // a level being written when the analysis ended: finish it first
      fronts = [];                                             // only the analysis uses it''')
sub("web/worker.js", '''//                 {type: "levels", id, levels: [{level, slot, difficulty, steps, steps_per_second}], info}: the levels this
//                  song carries. The worker keeps the song (one at a time: a new "analyse" replaces it) and its charts.''', '''//                 {type: "level", id, level: {level, slot, difficulty, steps, steps_per_second}}: one level's steps are settled
//                  (easiest first, each as soon as it is); a "write" for it is answered at once, while the analysis goes on
//                 {type: "levels", id, levels: [{level, slot, difficulty, steps, steps_per_second}], info}: the levels this
//                  song carries. The worker keeps the song (one at a time: a new "analyse" replaces it) and its charts.''')

# ---------------- web/app.js
sub("web/app.js", '''    else if (m.type == 'progress'){ const w = mine.find(w => (w.kind == 'charts') == (m.stage == 'arrows')); if (w && w.show) w.show(m); }''',
    '''    else if (m.type == 'progress'){ const w = mine.find(w => (w.kind == 'charts') == (m.stage == 'arrows')); if (w && w.show) w.show(m); }
    else if (m.type == 'level'){ const w = mine.find(w => w.kind == 'levels'); if (w && w.show) w.show(m); }   // one level is ready while the rest is listened for''')
sub("web/app.js", '''const write = (...a) => serial(() => write1(...a));''', '''// (a level of the song still being listened to is written at once: the worker takes it between two steps of the analysis)
const write = (s, ...a) => busy && TM && TM.id == s.id ? write1(s, ...a) : serial(() => write1(s, ...a));''')
sub("web/app.js", '''    const r = await serial(() => analyse(s, f, listening, sound));
    TM.levels = performance.now();''', '''    // Levels arrive one by one, easiest first: the song is listed with its first, and each can be played while the rest come.
    let listed = null;
    const level = m => { s.levels = [...(s.levels || []), m.level]; TM.first = TM.first || performance.now();
      listed = (listed || put(s, f).then(() => { openRow = s.id; })).then(() => { render(); if (song === s) diffButtons(); }).catch(() => {}); };
    const r = await serial(() => analyse(s, f, m => m.type == 'level' ? level(m) : listening(m), sound));
    if (listed) await listed;
    TM.levels = performance.now();''')
sub("web/app.js", '''    Object.assign(s, {levels: r.levels, info: r.info, title: clean($('title').value) || title, artist: clean($('artist').value) || artist});
    await put(s, f); $('work').hidden = true; openRow = s.id; await refresh();''', '''    Object.assign(s, {levels: r.levels, info: s.chart ? s.info : r.info, title: clean($('title').value) || title, artist: clean($('artist').value) || artist});   // (a level written meanwhile brought fuller info)
    await put(s, listed ? undefined : f); $('work').hidden = true; if ($('stage').hidden) openRow = s.id; await refresh(); if (song === s) diffButtons();''')
sub("web/app.js", '''const timing = () => ({ready: readyAt == null ? null : Math.max(0, ms(readyAt)), levels: ms(TM.levels), charts: ms(TM.charts), complete: ms(TM.complete)});''',
    '''const timing = () => ({ready: readyAt == null ? null : Math.max(0, ms(readyAt)), first: ms(TM.first), levels: ms(TM.levels), charts: ms(TM.charts), complete: ms(TM.complete)});''')

for path, s in edits.items():
    if path.endswith(".py"): compile(s, path, "exec")
for path, s in edits.items(): pathlib.Path(path).write_text(s)
print("patched:", ", ".join(edits))
