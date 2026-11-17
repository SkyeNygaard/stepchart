"""Old test-run folders each hold their own copy of the same test songs' audio (10.6 GB in runs/, 9.6 of it repeats).
Store each distinct file once: files with identical content (same size and SHA-256) become hard links to one copy.
Nothing is lost - every path still opens the same bytes. Skips anything written in the last two hours (running jobs).
  python research/scratch/dedup_runs.py [go]      (without "go": only reports)"""
import os, sys, time, hashlib, collections

def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while b := f.read(1 << 20): h.update(b)
    return h.hexdigest()

go = "go" in sys.argv; groups = collections.defaultdict(list); now = time.time()
for d, _, fs in os.walk("runs"):
    for f in fs:
        p = os.path.join(d, f); st = os.lstat(p)
        if f.lower().endswith((".ogg", ".mp3", ".wav")) and not os.path.islink(p) and now - st.st_mtime > 7200: groups[st.st_size].append(p)
freed = n = 0
for size, ps in groups.items():
    if len(ps) < 2: continue
    by = collections.defaultdict(list)
    for p in ps: by[sha(p)].append(p)
    for same in by.values():
        keep = same[0]
        for p in same[1:]:
            if os.path.samefile(keep, p): continue
            if go:
                tmp = p + ".lnk"; os.link(keep, tmp); os.replace(tmp, p)
                assert os.path.samefile(keep, p) and os.path.getsize(p) == size
            freed += size; n += 1
print(f"{'merged' if go else 'would merge'} {n} files, {freed / 1e9:.2f} GB")
