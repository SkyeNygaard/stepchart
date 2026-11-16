#!/bin/sh
# The ratings sent from the website's player (functions/rate.js) -> songs/ratings_web.jsonl, one rating per line, oldest
# first. Reads the key-value space RATINGS on Cloudflare (wrangler.toml) with wrangler; `npx wrangler login` once.
#   sh src/ratings_pull.sh
# ponytail: fetches every rating again, one call each (about 2 s); use the bulk API when there are hundreds.
set -e
cd "$(dirname "$0")/.."
W="npx --yes wrangler@4.156.0"
$W kv key list --binding RATINGS --remote | .venv/bin/python -c "import json, sys; print('\n'.join(sorted(k['name'] for k in json.load(sys.stdin))))" |
  while read -r k; do [ -n "$k" ] && { $W kv key get "$k" --binding RATINGS --remote; echo; }; done > songs/ratings_web.jsonl
echo "$(wc -l < songs/ratings_web.jsonl | tr -d ' ') ratings in songs/ratings_web.jsonl"
