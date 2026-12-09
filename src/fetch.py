"""Download packs and keep only the chart files and the audio. Usage: python src/fetch.py [pack ids...]
Zips are untrusted: nothing is executed, only files with known chart/audio extensions are written,
and every path is flattened to data/raw/<pack id>/<song folder>/<file name>."""
import pathlib, re, shutil, subprocess, sys, zipfile
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from packs import STYLE_OF

KEEP = {".sm", ".ssc", ".ogg", ".mp3", ".wav", ".oga", ".m4a", ".flac", ".opus"}
ROOT = pathlib.Path("data")
clean = lambda s: re.sub(r"[^\w .,'()\[\]&!+~-]", "_", s).strip(". ") or "_"

for pid in (int(a) for a in sys.argv[1:]) if len(sys.argv) > 1 else STYLE_OF:
    out = ROOT / "raw" / str(pid)
    if (out / ".done").exists():
        continue
    if shutil.disk_usage(".").free < 32e9:      # 30 GB must stay free on this disk
        sys.exit("under 32 GB free: stopping before pack %d" % pid)
    z = ROOT / "zips" / f"{pid}.zip"
    z.parent.mkdir(parents=True, exist_ok=True)
    lock = ROOT / "zips" / f"{pid}.lock"
    try:
        lock.mkdir()   # another worker has this pack (removed when the pack ends, finished or failed)
    except FileExistsError:
        continue
    if not z.exists():
        r = subprocess.run(["curl", "-sL", "--retry", "3", "-m", "3600", "-o", str(z) + ".part",
                            f"https://stepmaniaonline.net/download/pack/{pid}/"])
        if r.returncode:
            print(pid, "DOWNLOAD FAILED", r.returncode, flush=True)
            lock.rmdir()
            continue
        pathlib.Path(str(z) + ".part").rename(z)
    n = skipped = 0
    try:
        with zipfile.ZipFile(z) as zf:
            for info in zf.infolist():
                p = pathlib.PurePosixPath(info.filename.replace("\\", "/"))
                if info.is_dir() or p.suffix.lower() not in KEEP or len(p.parts) < 2:
                    continue
                if info.file_size > 60e6:      # marathon-length audio; not worth the disk
                    skipped += 1
                    continue
                dest = out / clean(p.parts[-2]) / clean(p.name)
                dest.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(info) as src, open(dest, "wb") as dst:
                    while chunk := src.read(1 << 20):
                        dst.write(chunk)
                n += 1
    except zipfile.BadZipFile:
        print(pid, "BAD ZIP", flush=True)
        z.unlink()
        lock.rmdir()
        continue
    (out / ".done").write_text(STYLE_OF.get(pid, "unknown"))
    z.unlink()
    lock.rmdir()
    print(pid, STYLE_OF.get(pid), "files kept:", n, "skipped big:", skipped, flush=True)
