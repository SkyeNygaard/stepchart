# The website

A static site that makes dance charts from the visitor's own audio or video file, entirely in their browser: Python
(Pyodide) runs the generator and ONNX Runtime Web runs its networks on the CPU in WebAssembly. Nothing is uploaded; the
site only serves its own files. Cloudflare Pages hosts it (free plan, static files only).

## Build

```
python src/export_onnx.py      # the networks -> web/models/ (names carry a content hash; big ones split in parts)
python src/vendor_web.py       # Pyodide, ONNX Runtime Web, simfile's wheels -> web/vendor/; the Python files -> web/py/
```

Both write generated files only; `vendor_web.py` must run again after any edit to a Python file the browser runs.
Delete any scratch folders under `web/` (names starting `zz-`) before deploying: everything under `web/` is published.

## Run it locally, with the same headers as Cloudflare

```
npx wrangler@4.156.0 pages dev web --port 8824 --ip 127.0.0.1      # then open http://localhost:8824/
```

(`.claude/launch.json` config "site".) Wrangler applies `web/_headers` the way Cloudflare does. A plain file server
(`python -m http.server`, config "web") also works but sends no headers, so the networks run on one thread.

## Deploy

```
npx wrangler@4.156.0 login                                                    # once, in a browser
npx wrangler@4.156.0 pages project create <name> --production-branch main     # once
npx wrangler@4.156.0 pages deploy web --project-name <name> --branch main     # then at https://<name>.pages.dev
```

Cloudflare Pages free plan, from Cloudflare's docs (checked 2026-11-13): at most 25 MiB per file (`vendor_web.py` and
`export_onnx.py` keep every file under it), 20,000 files per deployment (the site has about 60), 100 header rules; requests
for static files are free and unlimited. `_headers` itself is not published; this README is (harmless). `404.html`
must stay: without it Cloudflare answers a missing file with the main page and status 200, which the worker would then
try to read as a network.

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
