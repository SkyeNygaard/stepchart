#!/bin/sh
# Back up what git leaves out, to the private Hugging Face dataset repo skyenyg/stepchart-backup; re-running sends only
# what changed. Everything except song audio (12-04: about 37 GB, of 100 GB a free account may keep private):
# every trained model and its log (runs/), the song index with its splits and quality weights, the pack list, the
# hand-picked song lists, Skye's ratings from the local tool and the charts it made (songs/, no audio), every
# data/ log, the list of audio files kept only on this disk (data/audio_files.tsv), parsed charts, both beat finders' output, the made non-music sounds' features,
# the writers' training data (the bar stores data/bars48w, bars48hf, bars48), the critic's data, the packs' own chart
# files, and every song's spectrogram (data/feat).
#   sh src/backup.sh
# Left out: all audio - the packs' songs in data/raw (commercial music; fetch again with src/fetch.py and the pack list
# in data/catalog), copies of song sound beside generated charts (runs/videos*, runs/vid1203, songs/), DDRVideos/
# (Skye's videos), data/demo_audio. data/audio_files.tsv names every one of them, with its size. Since 11-22 the training songs' audio is gone from this disk, so data/feat is the only copy of their
# sound features short of fetching the packs again.
# Hugging Face takes at most 10,000 files in one folder, so folders of many small files go up as archives,
# data/packed/<name>.tar, and data/feat (11,699 files, 23 GB; too big to archive with this disk ~30 GB from full) as ten
# folders data/feat/0..9 by the song number's last digit. Restore onto a fresh clone:
#   .venv/bin/hf download skyenyg/stepchart-backup --repo-type dataset --local-dir .
#   for t in data/packed/*.tar; do tar -xf $t; done
#   for d in data/feat/?/; do mv $d*.npy data/feat/ && rmdir $d; done
set -e
export COPYFILE_DISABLE=1   # no macOS "._" companion files inside the archives (other systems would unpack them as files)
cd "$(dirname "$0")/.."
R=skyenyg/stepchart-backup
[ "$(df -g . | awk 'NR==2 {print $4}')" -ge 32 ] || { echo "under 32 GB free: the archives below need ~1.5 GB, and 30 GB must stay free"; exit 1; }
mkdir -p data/packed
find data runs songs DDRVideos -type f \( -iname '*.ogg' -o -iname '*.mp3' -o -iname '*.wav' -o -iname '*.m4a' -o -iname '*.mp4' -o -iname '*.webm' \) \
  -exec stat -f "%z%t%N" {} + | sort -k2 > data/audio_files.tsv   # bytes, path: what a restore would have to fetch again
for d in data/charts data/beats data/beats_small0 ; do tar -cf "data/packed/$(echo $d | tr / _).tar" "$d"; done
find data/raw \( -iname '*.sm' -o -iname '*.ssc' \) | sort | tar -cf data/packed/data_raw_charts.tar -T -
.venv/bin/hf upload $R . . --repo-type dataset --private \
  --include "runs/*" --include "data/index.pkl" --include "data/*.tsv" --include "data/benchmark_test_ids.json" --include "data/cut_*" \
  --include "data/*.log" --include "data/*.txt" --include "songs/*" \
  --include "data/catalog/*" --include "data/ratings/*" --include "data/packed/*" --include "data/nonmusic/*" \
  --include "data/bars48w/*" --include "data/bars48hf/*" --include "data/bars48/*" --include "data/critic/*" --include "data/beats_final0/*" \
  --exclude "*.ogg" --exclude "*.mp3" --exclude "*.wav" --exclude "*.m4a" --exclude "*.mp4" --exclude "*.webm" \
  --commit-message "backup $(date +%Y-%m-%d)"
rm data/packed/*.tar
for d in 0 1 2 3 4 5 6 7 8 9; do   # the spectrograms as they are, no archive: data/feat/<last digit of the song number>/
  .venv/bin/hf upload $R data/feat data/feat/$d --repo-type dataset --include "*${d}_*.npy" --commit-message "backup $(date +%Y-%m-%d) spectrograms $d"
done
rmdir data/packed
echo "backup done"
