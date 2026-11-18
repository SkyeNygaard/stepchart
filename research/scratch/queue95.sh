# 11-17 9:20 pm: where a song's time goes with f6, slow writer against fast_write.py, on an idle machine
# (NOTEBOOK "Plan: where a song's time goes with f6"). Processor only; waits for every project job (queue94: f7).
cd ~/Programming/ddr-chart-gen/.worktrees/cleanup
PY=".venv/bin/python -W ignore"; clean() { grep -v -i "warn\|pkg_res"; }
busy() { pgrep -f "python -W ignore (research/scratch|src)/" > /dev/null || pgrep -f "queue(8[0-9]|9[0-4])\.sh" > /dev/null; }
while busy; do sleep 10; done
echo "starts $(date +%H:%M)"
for F in "" 1; do
  echo "--- FAST=$F"
  env FILL=f6 CODE=level WAY=write GUIDE=1 DEV=cpu FAST=$F $PY research/scratch/e2e_fill.py research/scratch/time_song.py runs/speedtest/dance.ogg "songs/King Kunta/King Kunta.ogg" 2>&1 | clean
done
echo "finished $(date +%H:%M)"
