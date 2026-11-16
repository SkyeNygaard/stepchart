import sys, json, time, numpy as np
sys.path.insert(0, "src")
from prep import decode, logmel
from chart import tempo_map, onset_strength, on_sixteenths, GRID_SHIFT
cache = json.load(open("/tmp/claude/2f28590c-0a60-4f62-ba3d-18ae8b4ea9a3/scratchpad/beats_cache.json"))
for path, c in cache.items():
    on = onset_strength(logmel(decode(path))); z = (on - on.mean()) / (on.std() + 1e-6); t0 = time.time()
    old, io = tempo_map(np.array(c["beats"]) - GRID_SHIFT, np.array(c["downs"]), onset=on, margin=9)      # margin 9 = never take the steady grid
    new, i = tempo_map(np.array(c["beats"]) - GRID_SHIFT, np.array(c["downs"]), onset=on)
    print(f"{path.split('/')[-1][:34]:34s} old: wanders {io['bpm']:.3f}, sounds on a 16th line {on_sixteenths(z, old):.0%} | new: {'steady' if i['steady'] else 'wanders'} {i['bpm']:.3f}, {on_sixteenths(z, new):.0%} | {time.time() - t0:.1f} s")
