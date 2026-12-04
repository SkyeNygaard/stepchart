#!/bin/sh
# Back up what git leaves out, to the private Hugging Face dataset repo skyenyg/stepchart-backup; re-running sends only
# what changed. Everything except song audio (12-04: about 37 GB, of 100 GB a free account may keep private):
# every trained model and its log (runs/), the song index with its splits and quality weights, the pack list, the
# hand-picked song lists, Skye's ratings, parsed charts, both beat finders' output, the made non-music sounds' features,
# the writers' training data (the bar stores data/bars48w, bars48hf, bars48), the critic's data, the packs' own chart
# files, and every song's spectrogram (data/feat).
#   sh src/backup.sh
# Left out: all audio - the packs' songs in data/raw (commercial music; fetch again with src/fetch.py and the pack list
# in data/catalog), copies of song sound beside generated charts (runs/videos*), Music/, songs/, DDRVideos/,
# data/demo_audio. Since 11-22 the training songs' audio is gone from this disk, so data/feat is the only copy of their
# sound features short of fetching the packs again.
# Hugging Face takes at most 10,000 files in one folder, so folders of many small files go up as archives,
# data/packed/<name>.tar; data/feat (11,699 files, 23 GB) as 24 archives grouped by song number, made and sent one at a
# time so the disk never holds more than ~2 GB of them. Restore onto a fresh clone:
#   .venv/bin/hf download skyenyg/stepchart-backup --repo-type dataset --local-dir .
#   for t in data/packed/*.tar; do tar -xf $t; done
set -e
cd "$(dirname "$0")/.."
R=skyenyg/stepchart-backup
mkdir -p data/packed
for d in data/charts data/beats data/beats_small0 ; do tar -cf "data/packed/$(echo $d | tr / _).tar" "$d"; done
find data/raw \( -iname '*.sm' -o -iname '*.ssc' \) | sort | tar -cf data/packed/data_raw_charts.tar -T -
.venv/bin/hf upload $R . . --repo-type dataset --private \
  --include "runs/*" --include "data/index.pkl" --include "data/*.tsv" --include "data/benchmark_test_ids.json" --include "data/cut_*" \
  --include "data/catalog/*" --include "data/ratings/*" --include "data/packed/*" --include "data/nonmusic/*" \
  --include "data/bars48w/*" --include "data/bars48hf/*" --include "data/bars48/*" --include "data/critic/*" --include "data/beats_final0/*" \
  --exclude "*.ogg" --exclude "*.mp3" --exclude "*.wav" --exclude "*.m4a" --exclude "*.mp4" --exclude "*.webm" \
  --commit-message "backup $(date +%Y-%m-%d)"
rm data/packed/*.tar
for k in $(seq 0 23); do
  [ "$(df -g . | awk 'NR==2 {print $4}')" -ge 32 ] || { echo "under 32 GB free, stopped before archive $k"; exit 1; }
  t=data/packed/data_feat_$k.tar
  ls data/feat | awk -F_ -v k=$k '$1 % 24 == k {print "data/feat/" $0}' | tar -cf $t -T -
  .venv/bin/hf upload $R $t $t --repo-type dataset --commit-message "backup $(date +%Y-%m-%d) spectrograms $k of 23"
  rm $t
done
rmdir data/packed
echo "backup done"
