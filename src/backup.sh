#!/bin/sh
# Back up what git leaves out and cannot simply be fetched again: every trained model (runs/) and the small or costly
# parts of data/ - the song index with its splits and quality weights, the pack list, the level table, the hand-picked
# song lists, beat-tracker output, parsed charts, bar data, logs. To a private Hugging Face dataset repo; re-running
# uploads only what changed. About 1.4 GB.
#   sh src/backup.sh
# Left out on purpose: data/raw and data/zips (the packs, with commercial audio; fetch again with src/fetch.py and the
# pack list in data/catalog), data/feat and data/hear (rebuilt from the packs by src/prep.py and src/hear.py), Music/,
# songs/ and songs_eval/ (generated). Restore onto a fresh clone:
#   .venv/bin/hf download skyenyg/stepchart-backup --repo-type dataset --local-dir .
set -e
cd "$(dirname "$0")/.."
.venv/bin/hf upload skyenyg/stepchart-backup . . --repo-type dataset --private \
  --include "runs/*" --include "data/*.pkl" --include "data/*.json" --include "data/*.tsv" --include "data/*.log" \
  --include "data/catalog/*" --include "data/ratings/*" --include "data/bars/*" --include "data/beats/*" --include "data/charts/*" \
  --commit-message "backup $(date +%Y-%m-%d)"
