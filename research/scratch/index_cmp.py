"""After rebuilding data/index.pkl: is every record of the earlier index still there, with every field identical?
(NOTEBOOK 11-16, 6:02 pm: a rebuild once lost three fields and nobody compared them.) Arrays are compared value by value.
  python research/scratch/index_cmp.py <earlier index.pkl> [new index.pkl]      exit code 1 if anything differs"""
import sys, pickle, collections, numpy as np

def same(a, b):
    if isinstance(a, np.ndarray) or isinstance(b, np.ndarray): return np.array_equal(np.asarray(a), np.asarray(b))
    if isinstance(a, dict): return isinstance(b, dict) and a.keys() == b.keys() and all(same(a[k], b[k]) for k in a)
    if isinstance(a, (list, tuple)): return isinstance(b, (list, tuple)) and len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    return a == b or (isinstance(a, float) and isinstance(b, float) and np.isnan(a) and np.isnan(b))

if __name__ == "__main__":
    assert same({"a": np.arange(3), "b": [1.0, {"c": "x"}]}, {"a": np.arange(3), "b": [1.0, {"c": "x"}]}) and not same({"a": np.arange(3)}, {"a": np.arange(3) + 1}) and not same({"a": 1}, {"a": 1, "q": 2})
    old = pickle.load(open(sys.argv[1], "rb")); new = {s["id"]: s for s in pickle.load(open(sys.argv[2] if len(sys.argv) > 2 else "data/index.pkl", "rb"))}
    gone = [s["id"] for s in old if s["id"] not in new]; diff = collections.Counter()
    for s in old:
        t = new.get(s["id"])
        if t is None: continue
        for k in set(s) | set(t):
            if k not in s or k not in t or not same(s[k], t[k]): diff[k] += 1
    print(f"{len(old)} earlier songs: {len(gone)} missing from the new index, fields that differ: {dict(diff) or 'none'}; the new index has {len(new)} songs ({len(new) - len(old) + len(gone)} added)")
    sys.exit(1 if gone or diff else 0)
