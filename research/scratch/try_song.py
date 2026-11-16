"""Generate one song with settings changed: python try_song.py <audio> <out dir> [rhythm=steps] [key=value ...]"""
import sys, json
sys.path.insert(0, "src")
from generate import make
meta = json.load(open("runs/meta.json")); kw = {}
for kv in sys.argv[3:]:
    k, v = kv.split("=", 1)
    try: v = json.loads(v)
    except ValueError: pass
    if k == "rhythm": kw["rhythm"] = v
    elif v is None: meta.pop(k, None)
    else: meta[k] = v
i = make(sys.argv[1], out=sys.argv[2], meta=meta, **kw); print(i["folder"], "| levels", [c["level"] for c in i["charts"]], "| carried lines", i.get("vocal_led_lines"))
