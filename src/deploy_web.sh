#!/bin/sh
# Publish the website in one command: rebuild its generated files from this Mac's models and code, then upload web/ to
# Cloudflare Pages (project "stepchart", https://stepchart.pages.dev). Cloudflare cannot build the site itself: the models
# come from checkpoints that exist only here. Only files whose contents changed are uploaded again.
#   sh src/deploy_web.sh
set -e
cd "$(dirname "$0")/.."
if ls -d web/zz-* >/dev/null 2>&1; then echo "remove the scratch folders web/zz-* first: everything in web/ is published"; exit 1; fi
.venv/bin/python -W ignore src/export_onnx.py --without-bars   # the networks -> web/models (checks they match PyTorch;
                                                     # stops if not). Without the bar-rhythm network: 5x faster here
.venv/bin/python -B -W ignore src/vendor_web.py      # runtime, wheels, Python copies, LICENSES.txt -> web/
npx --yes wrangler@4.156.0 pages deploy web --project-name stepchart --branch main --commit-dirty=true
