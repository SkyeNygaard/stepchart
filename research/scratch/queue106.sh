# 11-19 afternoon (NOTEBOOK "Combined model j1"; rules written before running). Waits for queue105.
cd ~/Programming/ddr-chart-gen
PY=".venv/bin/python -W ignore"
busy() { pgrep -f "python -W ignore (research/scratch|src)/" > /dev/null || pgrep -f "queue10[0-5]\.sh" > /dev/null; }
while busy; do sleep 30; done
echo "starts $(date +%H:%M)"
$PY research/scratch/joint.py train j1 8000 > runs/train_j1.log 2>&1 || echo "j1 training FAILED: $(tail -3 runs/train_j1.log)"
grep -v -i "warn" runs/train_j1.log | grep "training charts\|weights\|without a single\|^step [0-9]*000 \|FINAL" | cut -c1-230
echo "finished $(date +%H:%M)"
