# 11-19 afternoon (NOTEBOOK "Rule tests (queue105)"; rules written before running).
cd ~/Programming/ddr-chart-gen
R=research/scratch; PY=".venv/bin/python -W ignore"; export SPLIT=val; clean() { grep -v -i "warn\|pkg_res"; }
busy() { pgrep -f "python -W ignore (research/scratch|src)/" > /dev/null || pgrep -f "queue10[0-4]\.sh" > /dev/null; }
while busy; do sleep 10; done
echo "starts $(date +%H:%M)"
keep=runs/endtoend_val_keep105.json; cp runs/endtoend_val.json $keep
kept() { tag=$1; mv runs/endtoend_val.json runs/endtoend_val_t2_$tag.json; rm -rf runs/eval_${tag}_val; mv songs_eval runs/eval_${tag}_val; echo "$tag done $(date +%H:%M:%S)"; }
e2e() { tag=$1; shift; $PY src/endtoend.py 62 val keep=true fill=f10d fill_refit=0.05 "$@" > runs/e2e_val_$tag.log 2>&1 && kept $tag || { echo "$tag FAILED: $(tail -1 runs/e2e_val_$tag.log | cut -c1-200)"; cp $keep runs/endtoend_val.json; }; }

echo "=== identity: today's code, nothing switched off, seed 0"
e2e id105s0 seed=0
same=0; n=0; for f in runs/eval_r5f10d102s0_val/*/*.sm; do n=$((n+1)); cmp -s "$f" "runs/eval_id105s0_val/${f#runs/eval_r5f10d102s0_val/}" && same=$((same+1)); done
echo "identity: $same of $n .sm files the same as r5f10d102s0"; [ "$same" = "$n" ] || { echo "identity FAILED: stopping"; cp $keep runs/endtoend_val.json; exit 1; }

echo "=== one rule off at a time"
for k in 0 1 2; do
  e2e rtws105s$k seed=$k fill_ends=song
  e2e rtli105s$k seed=$k ddr_intro=false
  e2e rtnv105s$k seed=$k 'rules_off=["note_values"]'
  e2e rtsh105s$k seed=$k arrow_style_q=null 'arrow_style={}'
  e2e rtmi105s$k seed=$k echo_mirror=0
  e2e rtsp105s$k seed=$k 'echo_shape=[0,0]'
  e2e rtdj105s$k seed=$k down_jump=0
  e2e rtrd105s$k seed=$k 'rules_off=["redraw"]'
  e2e rtlb105s$k seed=$k arrows_look=192
  e2e rth1105s$k seed=$k hold_model=null
  e2e rtfc105s$k seed=$k 'rules_off=["freeze_cap"]'
done
cp $keep runs/endtoend_val.json

echo "=== whole song on full songs (M2 again, and M1)"
$PY $R/slow_songs.py f10dws fill=f10d fill_refit=0.05 fill_ends=song > runs/slow_f10dws.log 2>&1 || echo "slow f10dws FAILED: $(tail -2 runs/slow_f10dws.log | cut -c1-300)"
for t in f10dr5 f10dws; do $PY $R/stamina_ends.py $t 2>&1 | clean; done

ARMS="r5f10d102 rtws105 rtli105 rtnv105 rtsh105 rtmi105 rtsp105 rtdj105 rtrd105 rtlb105 rth1105 rtfc105"
echo "=== measures the judge does not have"
$PY $R/rule_measures.py $(for a in $ARMS; do for k in 0 1 2; do echo -n "${a}s$k "; done; done) 2>&1 | clean
echo "=== scores"
$PY $R/judge_fair.py val $(for a in $ARMS; do for k in 0 1 2; do [ -f runs/endtoend_val_t2_${a}s$k.json ] && echo -n "t2_${a}s$k "; done; done) 2>&1 | clean | tail -40
for a in $ARMS; do for k in 0 1 2; do [ -d runs/eval_${a}s${k}_val ] && echo "${a}s$k, whole-chart critic: $($PY $R/pipe_critic.py keyed c_pipe2 val:runs/eval_${a}s${k}_val 2>&1 | grep 'ranks the human' | cut -c60-200)"; done; done
ARMS="$ARMS" $PY - <<'P'
import json, os, numpy as np
arms = os.environ["ARMS"].split(); G = {a: [f"{a}s{k}" for k in range(3) if os.path.exists(f"runs/endtoend_val_t2_{a}s{k}.json")] for a in arms}
G = {a: ts for a, ts in G.items() if ts}; R = {t: json.load(open(f"runs/endtoend_val_t2_{t}.json"))["charts"] for ts in G.values() for t in ts}
base = arms[0]; first = R[G[base][0]]
print("overlap (seed means): " + " | ".join(f"{a} {np.mean([np.mean([r['f20'] for r in R[t]]) for t in ts]):.3f}" for a, ts in G.items()))
K = sorted(k for k in first[0]["critic"]["gen"] if k in first[0]["critic"]["human"])
print("seed means; AWAY = further from human than the candidate by more than the candidate's seed range | human")
print(" " * 72 + " ".join(f"{a[:7]:>8s}" for a in G) + "    human")
for nm, sl in (("up to Medium", (0, 1, 2)), ("Hard up", (3, 4))):
    for k in K:
        v = {m: [np.nanmean([r["critic"]["gen"].get(k, np.nan) for r in R[t] if r["slot"] in sl]) for t in ts] for m, ts in G.items()}
        h = np.nanmean([r["critic"]["human"].get(k, np.nan) for r in first if r["slot"] in sl]); b = v[base]; lo, hi = min(b), max(b)
        flag = lambda xs, m: "*" if m != base and abs(np.mean(xs) - h) > abs(np.mean(b) - h) + (hi - lo) else " "
        print(f"  {nm:12s} {k[:56]:56s} " + " ".join(f"{np.mean(xs):7.3f}{flag(xs, m)}" for m, xs in v.items()) + f" {h:8.3f}")
P
echo "finished $(date +%H:%M)"
