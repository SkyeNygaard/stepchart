#!/bin/sh
# Publish the website in one command: rebuild its generated files from this Mac's models and code, then upload web/ to
# Cloudflare Pages (project "stepchart", https://stepchart.pages.dev). Cloudflare cannot build the site itself: the models
# come from checkpoints that exist only here. Only files whose contents changed are uploaded again.
# What it publishes matches a commit: the Python comes from the last commit (vendor_web.py, which writes that commit into
# py/manifest.json), and it stops if any file of the page itself is uncommitted - including web/models/meta.json, the
# generator's settings as exported from runs/meta.json (which git does not hold), so a change of settings is committed too.
#   sh src/deploy_web.sh
set -e
cd "$(dirname "$0")/.."
# Two sessions work in this folder. One that has the generator or the worker half-changed leaves DEPLOY_HOLD.txt here,
# saying why; nothing is published while it exists (delete the file to lift it).
if [ -f DEPLOY_HOLD.txt ]; then echo "not deploying - DEPLOY_HOLD.txt says:"; cat DEPLOY_HOLD.txt; exit 1; fi
grep -q "'TS_KEY_HERE'" web/app.js && { echo "not deploying: web/app.js still has no Turnstile site key (TS_KEY)"; exit 1; }
.venv/bin/python -W ignore src/export_onnx.py --half   # 16-bit weights since 11-18 (queue98); the networks -> web/models (checks they match PyTorch;
                                                     # stops if not)
.venv/bin/python -B -W ignore src/vendor_web.py      # runtime, wheels, Python copies, LICENSES.txt -> web/
P="web functions wrangler.toml limit"                # the page, its one server function (/rate), the project's settings, the rate limit
if ! git diff --quiet HEAD -- $P || [ -n "$(git ls-files --others --exclude-standard $P)" ]; then
  git status --short -- $P; echo "commit these first (or delete them): all of this is published"; exit 1; fi
npx --yes wrangler@4.156.0 deploy --config limit/wrangler.toml   # the ratings' rate limit, a Worker of its own (limit/)
npx --yes wrangler@4.156.0 pages deploy web --project-name stepchart --branch main --commit-dirty=true
