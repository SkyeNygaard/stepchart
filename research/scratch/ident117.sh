#!/bin/bash
# 12-07: the writer with "fill_fine" absent must write what it wrote before (2 of the 62 test songs, f16, draw 0, against
# runs/eval_f16s0_val); with it, some charts should differ. Keeps runs/endtoend_val.json.
cd ~/Programming/ddr-chart-gen
PY=".venv/bin/python -W ignore"; export SPLIT=val PYTORCH_MPS_HIGH_WATERMARK_RATIO=0.7 PYTORCH_MPS_LOW_WATERMARK_RATIO=0.0
over() { .venv/bin/python -c "import json,sys; m=json.load(open(sys.argv[1])); print(' '.join(k + '=' + json.dumps(m[k]).replace(' ', '') for k in ('fill','fill_ends','fill_quiet','level_peak') + (('fill_fine',) if 'fill_fine' in m else ())) + ' fill_refit=null')" $1; }
keep=runs/endtoend_val_keep117.json; cp runs/endtoend_val.json $keep
for m in f16 f16t; do
  rm -rf songs_eval; $PY src/endtoend.py 2 val keep=true seed=0 $(over runs/meta_$m.json) > runs/ident117_$m.log 2>&1 || { echo "$m FAILED"; tail -3 runs/ident117_$m.log; }
  for d in songs_eval/*/; do s=$(basename $d); a=$(ls $d*.sm); b=$(ls runs/eval_f16s0_val/$s/*.sm); cmp -s "$a" "$b" && echo "$m $s: identical to f16 draw 0" || echo "$m $s: differs ($(diff "$a" "$b" | grep -c '^<') lines)"; done
done
rm -rf songs_eval; cp $keep runs/endtoend_val.json
