# The website

> **Methods side by side, local site only (2026-11-20; Skye: "Build out things on website so when the training is done I
> can select and compare different methods ... Which is the most fun").** `src/export_onnx.py --half --meta <settings>
> --as <id>` exports another writer beside the default one (`web/models/meta.<id>.json`; networks with the same content
> share one file). `src/site_methods.py` writes `web/models/methods.json`: the presets on offer, each a settings file plus
> settings laid over it. The page shows a Method picker under the file chooser, tags each stored song with its method,
> starts a worker per method (`worker.js?method=<id>`), and adds "Make with <method>" (the same file again with another
> method), "Compare" (one song's versions at the level on screen: steps, steps a second, busiest 2 seconds, first step,
> longest rest, your stars), "Hide the method until I rate" (a random method, shown as "?" until rated) and "Your ratings
> by method" under the song list. Ratings carry the song's own method. With no `methods.json` the page is as before.
> Built by a helper session, checked here in the built-in browser with two methods (today's f10d and the 18 November f9t):
> the test song came out with both, 481 and 482 steps at level 13, and the compare table listed both. **Not deployed:** the
> two new files are ignored by git, so `src/deploy_web.sh` would publish the picker without asking - decide before deploying.
> Known: songs stored before this are tagged "Today's" whatever made them; each copy stores the audio or video again.

> **Writer f10d since 2026-11-20 (Skye: "Yes put f10d on the site").** The rhythm writer f9t was replaced by f10d with
> the density re-write (`fill_refit` 0.05); nothing else changed. In the built-in browser (session window closed, so a
> background page): 2-minute song 8.5 s, 5-minute song 18.0 s (f9t 7.1 / 13.8 s: some charts are written twice).
>
> **Rebuilt and redeployed 2026-11-19 (Skye: "Can you rebuild the website with the latest best code").** The site runs
> what the local tool runs: beat tracker small0, rhythm writer f9t, arrows a6s, freeze lengths h1 (settings exported
> from `runs/meta.json`). Before this the live site still ran the 11-14 writer: `DEPLOY_HOLD.txt`, left by the
> chart-model session on 11-16 while the speed work was half done, had never been lifted; it is gone now. In the Claude
> app's built-in browser (8 threads now work there; no fallback to one thread): a 2-minute song 7.1 s, a 5-minute song
> 13.8 s, all 19 levels with arrows; the worker downloads 56.8 MB on a first visit. ONNX Runtime's licence texts are
> kept in `src/notices/` (github.com/microsoft/onnxruntime answers 404 since 11-19). The 11-16 notes on what changed
> then are in git history (this file before commit of 11-19).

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

Ratings (`functions/rate.js`) are limited to about 10 a minute from one address by Cloudflare's own rate limit, held in
a Worker of its own (`limit/`, "stepchart-limit", no public address) because Pages Functions cannot hold one and a
dashboard rate-limit rule needs a domain of our own. `deploy_web.sh` publishes it too. Cloudflare's count is
approximate: on 12-04 it refused most of a fast burst but none of a steady 2-3 a second (NOTEBOOK, 12-04).

What a visitor downloads: the first visit about 57 MB (12-04: Python and ONNX Runtime 30, the chosen writer's rhythm
networks 16, beat finder 6, arrows 4; 16-bit weights, one writer at a time); each other writer chosen later, 16 MB more.
No compression helps the networks much (about 7%). Later visits: nothing from `models/` or `vendor/`, which the browser keeps (their names change whenever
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
those three), eight tags, a note, and a Submit button (since 12-07; before, a click on a star posted at once) that posts
to `/rate`, the site's only server code (`functions/rate.js`, a Pages Function; `wrangler.toml` binds the key-value space
`RATINGS`, title "stepchart-ratings"). A chart rated in this browser shows its rating again, and "Update rating" sends
the changed one with the same id (time of its first sending + 12 random letters): key `r/<id>`, so it replaces the
earlier entry. Pages older than 12-07 send no id: a new entry each time, key `r/<time>/<8 characters>`.
Test the box against a throwaway store, never the real one: `sh src/site_test.sh` (launcher "site-test", port 8828).

- **Sent** (`ratingOf` in `web/app.js`): rating (1-5, with `scale: 5`), tags, note; title, artist, length, tempo, the levels the song carries;
  the level played and that level's part of the `.sm`; how the play went (per cent, judgements, longest combo, seconds
  heard, average ms late; nothing if no step was pressed); the player's options; which chart writer the page runs (the
  commit in `py/manifest.json`, the plain settings and the weights' hashes from `models/meta.json`); a random name for
  the browser (kept in its local storage, so one person's ratings can be told from another's); a SHA-256 of the audio
  file. **Never the audio.** The line under the buttons says so.
- **Not stored:** address, cookies, browser or device details.
- **Refused:** posts from any other site's page, bodies over 400 kB, anything that is not a rating with a chart, and
  (since 12-07) any post without a valid token from Cloudflare's bot check.
- **Bot check (12-07):** Cloudflare Turnstile. When a rating is sent, the page fetches Turnstile's script from
  challenges.cloudflare.com (not before: nothing loads for people who never rate), gets a fresh single-use token for each
  sending, and `rate.js` checks it with Cloudflare (`siteverify`) before storing; the token is not stored. Most people see
  nothing (widget mode "Managed", appearance "interaction-only": a box appears only if Cloudflare wants a click). The
  secret key is the project's secret `TURNSTILE_SECRET`; the site key is `TS_KEY` in `web/app.js` (public by design).
  Refused for good: this browser goes back to the rating last saved. Cloudflare unreachable: sent again later. On
  localhost the page and `src/site_test.sh` use Cloudflare's published always-pass test keys
  (`TS_SECRET=2x0000000000000000000000000000000AA sh src/site_test.sh` for always-fail). Before this, a script could post
  ratings by faking the page's origin, 10 a minute per address. Live since 12-08 (fake posts get 403).
- **Read them:** `sh src/ratings_pull.sh` -> `songs/ratings_web.jsonl` (not in git).
- **Try it locally:** `sh src/site_test.sh` (a throwaway store on this disk). Plain `npx wrangler pages dev web` binds the
  REAL store (`remote = true`), and since 12-07 refuses every rating there, as it has no bot-check secret.
- `wrangler.toml` now decides the project's settings instead of the dashboard. Its date is the newest the pinned
  wrangler can run locally (2026-10-30); the dashboard had 2026-11-14.
- The local app's own ratings (`songs/ratings.jsonl`, `src/app.py`) are separate and unchanged.
