"""Download more kinds of music (Skye, 11-16: "broad coverage ... Kpop packs ... more variation than just edm"): runs
src/fetch.py one pack at a time (charts and audio only; zips are never executed), in order of priority, and stops when
less than 9 GB of disk stays free. The packs' styles are set here in memory; src/packs.py gets them once nothing that
is running imports it (NOTEBOOK 11-16, 8:45 pm).
  python research/scratch/fetch_more.py [reverse | more | big] [retry]"""
import sys, runpy, shutil
sys.path.insert(0, "src")
import packs

HIPHOP = [4999, 7679, 2748, 2091, 9145, 10371, 7919, 10245, 10607]
KPOP = [8130, 9251, 7051, 7053, 7054, 7055, 7056, 7057, 7058, 7059, 7060, 5597, 5556, 5557, 777, 10254, 8936, 10581, 4514, 2703, 8952, 5251]
ROCK = [8828, 6859, 7999, 6860, 3211, 3030, 4559, 8287, 2442, 1833, 2610, 2694, 3614, 8110]
OTHER = [940, 941, 8312, 3217, 523, 6800, 6802, 3896, 6926, 3174, 504, 2490, 6165, 6267, 938, 418, 7309, 76, 637, 6270]
OFFICIAL = [9751, 9765, 9757]                    # console DDR: Disney Channel Edition, Winx Club, Hottest Party 3
LATER = [7061, 1708, 1710, 5552, 8829, 6358]     # the big K-pop pack, Fort Rapids V / VI (9-11s), Andrei's 7th Pop-Pack, ROCK OUT non-judged, DDR pop
# Found by artist (research/scratch/artist_packs.py: the catalogue's own artist search, 100 rap artists): packs where rap is a
# large share - Death Grips, Sexuality / Parole Violation, Posty, Popular Pack, Summer Vibes 1-4, Sklitter's, Bag of Peas,
# AlienSix Selections, Top Picks For You, mumei.sm
RAP2 = [1253, 3452, 3037, 7877, 4555, 3720, 8115, 4418, 3454, 9962, 3719, 3721, 3455, 9120, 8373, 8900]
BROAD = [417, 8616, 8600, 8639]                  # Ben Speirs' SPEIRMIX GALAXY (268 songs: pop, rap, R&B, country), pizzazz, ZIv 90's Mix, rod37
VARIETY = HIPHOP + KPOP + ROCK + OTHER + LATER + RAP2 + BROAD
# Skye, 9:15 pm: "I freed up some space, so I want to have this data to train on" (60 GB free) - the packs left out for their
# size, in order of what they add: rap / R&B-heavy collections (Violent Violet, Harajuku_Guy, Dingles Finale), K-pop (KPOP
# Pack 1-4, Korean Air 1, K-Pop Covers), pop (Andrei's 10th, Dance Pack 1 and 4, SPEIRMIX 2016), metal (Mozee Reforged,
# Squirrel 2), Fort Rapids VII, DWI Extreme Greatest Hits 1-5; then three very large mixed collections if the clock allows.
BIG = [8498, 6839, 5213, 6989, 6990, 6991, 6992, 1960, 5549, 1169, 1163, 376, 6533, 3613, 1711, 9819, 1384, 1047, 1048, 1049, 1050,
       6185, 7215, 5360]
ALL = VARIETY + BIG                              # every fan pack fetched for variety (kinds.py, patch_variety.py)

def resume(pid):
    """The server cuts a download off after about 1 GB (curl error 92; four packs, each at 1.08 GB). It answers range
    requests, so carry on from the kept .part file until the size the server states is reached; src/fetch.py then finds
    the zip in place and only unpacks it."""
    import subprocess, pathlib, re
    from artist_packs import UA
    url = f"https://stepmaniaonline.net/download/pack/{pid}/"; z = pathlib.Path(f"data/zips/{pid}.zip"); part = pathlib.Path(str(z) + ".part")
    if z.exists(): return True
    head = subprocess.run(["curl", "-sL", "-m", "60", "-A", UA, "-r", "0-0", "-D", "-", "-o", "/dev/null", url], capture_output=True, text=True).stdout
    m = re.findall(r"content-range: bytes 0-0/(\d+)", head, re.I)
    if not m: return False
    total = int(m[-1])
    for _ in range(40):
        have = part.stat().st_size if part.exists() else 0
        if have >= total: break
        subprocess.run(["curl", "-sL", "-m", "3600", "-A", UA, "-C", str(have), "-o", str(part), url])
        if (part.stat().st_size if part.exists() else 0) == have: break          # no progress: give up
    if part.exists() and part.stat().st_size == total:
        part.rename(z); return True
    return False


if __name__ == "__main__":
    packs.STYLE_OF.update({p: "community" for p in ALL}); packs.STYLE_OF.update({p: "ddr_cs" for p in OFFICIAL})
    import datetime
    stop = (datetime.datetime.now() + datetime.timedelta(hours=12)).replace(hour=0, minute=45) if "big" in sys.argv else None   # no new big pack after 0:45 am
    todo = BIG if "big" in sys.argv else RAP2 + BROAD if "more" in sys.argv else HIPHOP + KPOP + ROCK + OTHER + OFFICIAL + LATER
    if "retry" in sys.argv:                      # packs whose download failed keep their lock: clear it and try once more
        import pathlib
        todo = [p for p in (BIG if "big" in sys.argv else VARIETY + OFFICIAL) if not pathlib.Path(f"data/raw/{p}/.done").exists() and (stop is None or pathlib.Path(f"data/zips/{p}.lock").exists())]
        for p in todo:
            if pathlib.Path(f"data/zips/{p}.lock").exists(): pathlib.Path(f"data/zips/{p}.lock").rmdir()
        print("retrying", todo, flush=True); stop = None
        for p in todo: print(p, "zip complete" if resume(p) else "zip still incomplete", flush=True)
    for pid in (todo[::-1] if "reverse" in sys.argv else todo):      # a second worker from the other end (fetch.py locks a pack while it is fetched)
        if stop and datetime.datetime.now() > stop:
            print("stopping: past 0:45 am, at pack", pid, flush=True); break
        if shutil.disk_usage(".").free < 9e9:
            print("stopping: under 9 GB free, at pack", pid, flush=True); break
        sys.argv = ["fetch.py", str(pid)]; runpy.run_path("src/fetch.py", run_name="__main__")
    print("fetch_more done", flush=True)
