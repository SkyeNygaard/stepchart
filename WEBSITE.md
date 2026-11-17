# The website

> **In progress, 2026-11-16 (chart-model session).** Skye asked for the final chart writer to run fast in the browser,
> all levels, no level-by-level display. Changed together and uncommitted: `src/generate.py`, `bars.py`, `nets.py`,
> `webgen.py`, `export_onnx.py`, `arrows.py`, `runs/meta.json` (small beat tracker `beats=small0`, four rhythm drafts,
> the bar network `b5` and the arrow network `a4` exported as "one new item" with kept work: `meta.bars_kv`,
> `meta.arrows_kv`, the worker's `x.keep`), and `web/worker.js`. `web/placer.js` (the second worker) is deleted.
> **One site, no scratch copy:** at Skye's request (an out-of-date scratch copy broke at "write arrows") the local
> `web/` is now built from the working code: `export_onnx.py` (with the bar network) into `web/models`,
> `vendor_web.py --working` into `web/py`; served by the `stepchart-site` launcher (port 8824). The scratch copy and
> its launcher are gone. A deploy re-exports and re-vendors from the last commit anyway (`src/deploy_web.sh`).
> **At Skye's request this session also edited `web/app.js` and `web/index.html`** (4:45 pm): (1) `tx()` had its
> `const t = d.transaction(...)` inside the end-of-line comment since 7ff7e74 (11-14), so every save failed and every
> visitor saw "Storage blocked: songs not saved" - put back on its own line; (2) progress: with the bar network,
> timing and rhythm now come level by level, reported as one stage `steps` (STAGES `steps`), so the bar no longer
> jumps between Timing and Steps; (3) Options: "Drag to seek" (`opt.drag`, off by default): the progress bar along the
> top is drawn thicker and pressing in the top 16 px and moving seeks across the screen's width; a click on the bar
> jumps there (`rewind()` split out of `reset()`); (4) in the player Esc only pauses and Backspace ("delete" on a Mac) quits -
> Skye asked for Esc to pause and a separate key to quit, then ruled out Q ("stray q is risky as well").
> (5) the download's music is Ogg Vorbis, not WAV, when the original is not Ogg (`oggOf`, vendor/wasm-media-encoders,
> `py/manifest.json` "enc"); about a tenth of the size, sample-exact. (6) A new song arrives with every level's arrows
> written (one progress bar). **`DEPLOY_HOLD.txt` stops `src/deploy_web.sh` until
> this is consistent; please do not commit `web/worker.js` or `src/` for me.** Measurements and reasons: `NOTEBOOK.md`,
> "Speed in the browser".

A static site that makes dance charts from the visitor's own audio or video file, entirely in their browser: Python
(Pyodide) runs the generator and ONNX Runtime Web runs its networks on the CPU in WebAssembly. The music is never uploaded; the
only thing a visitor can send is a rating of a chart (see "Ratings" at the end), kept by the site's one function.
Cloudflare Pages hosts it (free plan).

## Build

```
python src/export_onnx.py      # the networks -> web/models/ (names carry a content hash; big ones split in parts)
python src/vendor_web.py       # Pyodide, ONNX Runtime Web, MP4Box.js, the wheels -> web/vendor/; the Python files -> web/py/
```

Both write generated files only. `vendor_web.py` copies the Python files as of the last commit (and writes that commit
into `web/py/manifest.json`); `vendor_web.py --working` copies them as they are, to try an uncommitted change locally.
The deploy refuses while any file under `web/` that git tracks is uncommitted, or any untracked file sits there:
everything under `web/` is published. Git tracks `web/models/meta.json`, the generator's settings as exported from
`runs/meta.json` (which git does not hold), so new settings reach the site only once committed.

## Run it locally, with the same headers as Cloudflare

```
npx wrangler@4.156.0 pages dev web --port 8824 --ip 127.0.0.1      # then open http://localhost:8824/
```

(`.claude/launch.json` config "site".) Wrangler applies `web/_headers` the way Cloudflare does. A plain file server
(`python -m http.server`, config "web") also works but sends no headers, so the networks run on one thread.

## Deploy

```
sh src/deploy_web.sh        # rebuilds web/models, web/vendor, web/py and LICENSES.txt, then uploads web/
```

Live at https://stepchart.pages.dev (Cloudflare Pages project "stepchart"). Cloudflare is moving new sites to Workers;
creating a new Pages project now needs `wrangler pages project create ... --force` once, after which deploys work as
always. Pages was kept because its address carries only the project name; a Workers address also carries the
account's subdomain. Cloudflare cannot build the site itself: the models come from checkpoints that exist only on this
Mac, so deploys run from here. Wrangler must be signed in once (`npx wrangler@4.156.0 login`).
Limits that matter (free plan): 25 MiB per file (the build keeps every file under it), 20,000 files per version (the
site has about 50). `LICENSES.txt` carries the licences of the beat tracker's weights and every runtime file served.

What a visitor downloads: the first visit about 159 MB, of which the networks are 130 MB (no compression helps them
much: about 7%). Later visits: nothing from `models/` or `vendor/`, which the browser keeps (their names change whenever
their contents do), and small "has this changed?" checks for the page, its scripts and the Python files.

## Why `_headers`

ONNX Runtime can only use several CPU threads when the page is *cross-origin isolated*: the browser has promised that
nothing from another site is mixed into it. Two headers make that promise (`Cross-Origin-Opener-Policy: same-origin`,
`Cross-Origin-Embedder-Policy: require-corp`); it costs nothing here because every file comes from the site itself. With
it, the timing network took 0.60 s per song level on 8 threads instead of 3.06 s on one (M4 Pro, Chromium).
Browser support (MDN compatibility data 2026-11-12, caniuse): these headers and isolation work in Chrome/Edge 83+,
Firefox 79+ and Safari 15.2+ (desktop and iPhone/iPad), about 97% of browsers in use; threads started from inside the
generator's worker also need Safari 16.4+. The alternative `credentialless` does not work in Safari, hence `require-corp`.

The rest: a Content-Security-Policy that lets the page run only the site's own scripts and WebAssembly and play the
visitor's own file (`blob:` media), `nosniff`, and caching: the page, scripts, Python files and `models/meta.json` are
re-checked on every visit; `models/` and `vendor/` are kept for a year.

## Which generator the site runs

The site runs the same generator code as `src/generate.py`, with one deliberate difference: it is exported with
`--without-bars`, so it chooses steps with the step-by-step rhythm chooser (`runs/rhythm.pkl`) even when `runs/meta.json`
names the bar-rhythm network (`"bars"`), which the native generator then uses. Measured 2026-11-14 (Node, the site's own
worker, 8 threads, a 2-minute song, back to back): levels shown after 14 s with the chooser, 70 s with the bar network.
Both paths are exact in the browser (the .sm matches the native generator's byte for byte given the same settings), so
switching is only the flag in `src/deploy_web.sh` once the bar network is fast enough here.

## Generator changes waiting for the next export (written 2026-11-16 by the chart-model session)

Nothing below is committed, so the site does not have it. When it is committed, the export needs:

- **A new Python file**, `src/holdlen.py` (numpy only), imported at the top of `src/arrows.py`.
- **A new model file**, `runs/h1.npz` (0.5 MB of plain arrays): freeze lengths. `generate.arrow_charts` loads it with
  `np.load(f"runs/{meta['hold_model']}.npz")` and passes it as `arrow_steps(hold_model=...)`. With it, `arrow_steps`
  never yields the `"dur"` network call.
- **`runs/meta.json`**: new `hold_model`, `arrow_style_q`; `jack_bias` 0.0, `down_jump` 0.3; `hold_fit`,
  `hold_fit_easy`, `hold_temp` gone. From the evening before: `placer` v3e, `bars` b5, `stamina`, and `DYNAMICS = 2.0`
  in `generate.py`.
- **`generate.style_shares`** draws each chart's share of jumps and freezes from `default_rng([seed, crc32(title), ...])`:
  the browser and the local tool agree only if the title string is the same.

Why: README, Results 16-18.

- 2026-11-16 morning: `src/bars.py` gained `cached()` and asks for a half-bar's two versions in one call;
  `src/generate.py` gained `fast_runner()` (used by `make()` only). Neither is reached by the site, which ships
  without the bar-rhythm model; listed so a diff of the shared files is not a surprise.

## Ratings from the site's player (2026-11-16)

Under the level buttons in the player: "How was this chart?", five stars (1 = not for me, 3 = OK, 5 = fun, labelled under
those three), eight tags, a note. A click on a star posts (tags and note are set before it; a second click is a second
rating, and the latest per browser, song and level is the one to count)
to `/rate`, the site's only server code (`functions/rate.js`, a Pages Function; `wrangler.toml` binds the key-value space
`RATINGS`, title "stepchart-ratings"). One entry per rating, key `r/<time>/<8 characters>`.

- **Sent** (`ratingOf` in `web/app.js`): rating (1-5, with `scale: 5`), tags, note; title, artist, length, tempo, the levels the song carries;
  the level played and that level's part of the `.sm`; how the play went (per cent, judgements, longest combo, seconds
  heard, average ms late; nothing if no step was pressed); the player's options; which chart writer the page runs (the
  commit in `py/manifest.json`, the plain settings and the weights' hashes from `models/meta.json`); a random name for
  the browser (kept in its local storage, so one person's ratings can be told from another's); a SHA-256 of the audio
  file. **Never the audio.** The line under the buttons says so.
- **Not stored:** address, cookies, browser or device details.
- **Refused:** posts from any other site's page, bodies over 400 kB, anything that is not a rating with a chart.
- **Read them:** `sh src/ratings_pull.sh` -> `songs/ratings_web.jsonl` (not in git).
- **Try it locally:** `npx wrangler pages dev web` from the repository root (ratings go to `.wrangler/`, not to Cloudflare).
- `wrangler.toml` now decides the project's settings instead of the dashboard. Its date is the newest the pinned
  wrangler can run locally (2026-10-30); the dashboard had 2026-11-14.
- The local app's own ratings (`songs/ratings.jsonl`, `src/app.py`) are separate and unchanged.
