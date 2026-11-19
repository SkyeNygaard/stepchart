# 11-19 (NOTEBOOK "Plan D: does the writer work out louder than this song's average"; rules written before running). After queue102.
cd ~/Programming/ddr-chart-gen
busy() { pgrep -f "python -W ignore (research/scratch|src)/" > /dev/null || pgrep -f "queue10[0-2]\.sh" > /dev/null; }
while busy; do sleep 10; done
echo "starts $(date +%H:%M)"
.venv/bin/python -W ignore research/scratch/loud_probe.py fill=f10d 2>&1 | grep -v -i "warn\|pkg_res"
echo "finished $(date +%H:%M)"
