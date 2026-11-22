#!/bin/sh
# Back up what git leaves out and cannot simply be fetched again: every trained model and its log (runs/), and the small
# or costly parts of data/ - the song index with its splits and quality weights, the pack list, the hand-picked song
# lists, Skye's ratings, parsed charts, both beat finders' output, the made non-music sounds' features, and the level,
# loudness and beat numbers of the writer's training data. To a private Hugging Face dataset repo; re-running uploads
# only what changed. About 5.8 GB, 94,000 files (11-22). No audio of any kind: song copies beside generated charts
# (runs/videos*, Skye's videos) and example clips are left out by extension.
#   sh src/backup.sh
# Left out on purpose: data/raw and data/zips (the packs, with commercial audio; fetch again with src/fetch.py and the
# pack list in data/catalog), data/feat and data/hear (rebuilt from the packs by src/prep.py and src/hear.py), the bar
# stores data/bars*/ (rebuilt by research/scratch/prep_*.py; data/bars48w by prep_whole.py), data/critic (src/critic.py),
# Music/, songs/, DDRVideos/ and songs_eval/. Restore onto a fresh clone:
#   .venv/bin/hf download skyenyg/stepchart-backup --repo-type dataset --local-dir .
set -e
cd "$(dirname "$0")/.."
.venv/bin/hf upload skyenyg/stepchart-backup . . --repo-type dataset --private \
  --include "runs/*" --include "data/index.pkl" --include "data/*.tsv" --include "data/benchmark_test_ids.json" --include "data/cut_*.json" \
  --include "data/catalog/*" --include "data/ratings/*" --include "data/charts/*" --include "data/beats/*" --include "data/beats_small0/*" \
  --include "data/nonmusic/*" --include "data/bars48w/level.pkl" --include "data/bars48w/beat.pkl" --include "data/bars48w/loud.npy" --include "data/bars48w/stock.npz" \
  --exclude "*.ogg" --exclude "*.mp3" --exclude "*.wav" --exclude "*.m4a" --exclude "*.mp4" --exclude "*.webm" \
  --commit-message "backup $(date +%Y-%m-%d)"
