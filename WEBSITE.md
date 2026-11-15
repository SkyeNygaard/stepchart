# The website

A static site that makes dance charts from the visitor's own audio or video file, entirely in their browser: Python
(Pyodide) runs the generator and ONNX Runtime Web runs its networks on the CPU in WebAssembly. Nothing is uploaded; the
site only serves its own files. Cloudflare Pages hosts it (free plan, static files only).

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
