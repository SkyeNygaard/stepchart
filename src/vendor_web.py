"""Everything the web page runs besides the models, put on the site itself: a visitor's browser asks no other host for
anything, and the site keeps working whatever happens to a CDN.

  python src/vendor_web.py               after src/export_onnx.py; the site's Python files as of the last commit
  python src/vendor_web.py --working     the same with the files as they are now, uncommitted edits included (to try a
                                         change locally before committing it; src/deploy_web.sh never uses this)

Writes under web/ (all of it generated: kept out of git):
  vendor/pyodide-0.29.5/          Python for the browser (pyodide.js, pyodide.asm.js/.wasm, python_stdlib.zip, pyodide-lock.json)
                                  and the two packages taken from Pyodide's own set: numpy and six
  vendor/onnxruntime-web-1.31.1/  ONNX Runtime Web, CPU only: ort.wasm.min.js and the one WebAssembly build it loads
                                  (ort-wasm-simd-threaded.mjs/.wasm; it serves 1 thread as well as several)
  vendor/mp4box-2.5.0/            MP4Box.js: takes the sound track out of an MP4/MOV when Safari cannot decode it whole
  vendor/pypi/                    simfile (reads the .sm back for the play page) and what it needs that Pyodide lacks;
                                  tinytag (reads a chosen file's title and artist)
  py/                             the generator's Python files, and py/manifest.json: those files, the commit they come
                                  from, where the above live, and how many bytes the worker downloads in all (its loading bar)
Every download is checked against the hash its publisher lists - npm: the package's sha512; Pyodide: its lock file's
sha256; PyPI: the file's sha256 - and the script stops on a mismatch. Files already here and still correct are kept.
Every name under vendor/ carries an exact version, so a browser may cache it forever (web/_headers). Every file under
vendor/, models/ and py/ must stay under Cloudflare Pages' 25 MiB limit (export_onnx.py splits the large models).
"""
import base64, hashlib, importlib.metadata, io, json, pathlib, shutil, subprocess, sys, tarfile, urllib.request, zipfile

PYODIDE, ORT, MP4BOX = "0.29.5", "1.31.1", "2.5.0"   # Pyodide 0.29: 314+ refuses classic workers (web/worker.js is one)
PYODIDE_FILES = ["pyodide.js", "pyodide.asm.js", "pyodide.asm.wasm", "python_stdlib.zip", "pyodide-lock.json"]
PYODIDE_PACKAGES = ["numpy", "six"]
ORT_FILES = ["ort.wasm.min.js", "ort-wasm-simd-threaded.mjs", "ort-wasm-simd-threaded.wasm"]
MP4BOX_FILES = ["mp4box.all.mjs", "styp-BV5G3FS-.mjs", "rolldown-runtime-CNh9ExCG.mjs", "LICENSE"]   # the module and the two it imports
ENC = "0.7.0"                                 # wasm-media-encoders: libvorbis in WebAssembly, for the download's Ogg (the page loads it then)
ENC_FILES = ["dist/umd/WasmMediaEncoder.min.js", "wasm/ogg.wasm", "LICENSE"]
PYPI = {"simfile": "2.1.1", "msdparser": "2.0.0", "fs": "2.4.16", "appdirs": "1.4.4",   # fs's own setuptools is not needed (webgen)
        "tinytag": "2.3.2"}   # a song's title and artist from its tags (MIT; mutagen would do too, but is GPL)
PY_FILES = ["prep.py", "beats.py", "chart.py", "place.py", "place3.py", "packs.py", "arrows.py", "generate.py", "nets.py",
            "preview.py", "webgen.py", "torch_stub.py", "cuts.py", "bars.py", "holdlen.py", "writer.py"]
# licence texts of what the site redistributes that come neither in a wheel nor in this Python environment
NOTICES = {f"Pyodide {PYODIDE} (Mozilla Public License 2.0; source: https://github.com/pyodide/pyodide)": f"https://raw.githubusercontent.com/pyodide/pyodide/{PYODIDE}/LICENSE",
           # (github.com/microsoft/onnxruntime answers 404 since 11-19 and the npm package carries no licence: these two are
           # kept in src/notices/, copied from the site's LICENSES.txt as built 11-18 from that repository's v1.31.1 tag)
           f"ONNX Runtime Web {ORT}": f"notices/onnxruntime-{ORT}-LICENSE.txt",
           f"ONNX Runtime {ORT}: third-party notices": f"notices/onnxruntime-{ORT}-ThirdPartyNotices.txt",
           "libvorbis (inside wasm-media-encoders' ogg.wasm; source: https://github.com/xiph/vorbis)": "https://raw.githubusercontent.com/xiph/vorbis/v1.3.7/COPYING",
           "libogg (inside wasm-media-encoders' ogg.wasm; source: https://github.com/xiph/ogg)": "https://raw.githubusercontent.com/xiph/ogg/v1.3.5/COPYING"}
WEB = pathlib.Path(__file__).resolve().parent.parent / "web"
SRC = pathlib.Path(__file__).resolve().parent


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "vendor_web.py"}), timeout=120) as r:
        return r.read()


def check(data, algo, want, what):
    """want: hex digest, or npm's "sha512-<base64>"."""
    h = hashlib.new(algo, data)
    if want not in (h.hexdigest(), f"{algo}-{base64.b64encode(h.digest()).decode()}"):
        sys.exit(f"vendor_web.py: {what} does not match its published {algo} - not written")
    return data


def npm(package, version, files, dest):
    """files from the package's published tarball, which must match the registry's sha512. Files already here came from
    such a tarball (nothing else writes them); delete web/vendor to fetch and check everything again."""
    if all((dest / f).exists() for f in files):
        return
    dist = json.loads(get(f"https://registry.npmjs.org/{package}/{version}"))["dist"]
    tar = tarfile.open(fileobj=io.BytesIO(check(get(dist["tarball"]), "sha512", dist["integrity"], dist["tarball"])))
    dest.mkdir(parents=True, exist_ok=True)
    for f in files:
        m = next(m for m in tar.getmembers() if m.name.split("/", 1)[1] in (f, f"dist/{f}"))
        (dest / f).parent.mkdir(parents=True, exist_ok=True)
        (dest / f).write_bytes(tar.extractfile(m).read())


def fetch(url, dest, sha256):
    if dest.exists() and hashlib.sha256(dest.read_bytes()).hexdigest() == sha256:
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(check(get(url), "sha256", sha256, url))


def main(working=False):
    vendor = WEB / "vendor"
    pyo, ort, mp4, enc = vendor / f"pyodide-{PYODIDE}", vendor / f"onnxruntime-web-{ORT}", vendor / f"mp4box-{MP4BOX}", vendor / f"wasm-media-encoders-{ENC}"
    for old in vendor.glob("*") if vendor.exists() else []:            # other versions: no longer referenced
        if old.is_dir() and old not in (pyo, ort, mp4, enc, vendor / "pypi"):
            shutil.rmtree(old)
    npm("pyodide", PYODIDE, PYODIDE_FILES, pyo)
    npm("onnxruntime-web", ORT, ORT_FILES, ort)
    npm("mp4box", MP4BOX, MP4BOX_FILES, mp4)
    npm("wasm-media-encoders", ENC, ENC_FILES, enc)
    lock = json.loads((pyo / "pyodide-lock.json").read_text())["packages"]
    wheels = []
    for p in PYODIDE_PACKAGES:
        assert not lock[p]["depends"], f"{p} now depends on {lock[p]['depends']}: vendor those too"
        fetch(f"https://cdn.jsdelivr.net/pyodide/v{PYODIDE}/full/{lock[p]['file_name']}", pyo / lock[p]["file_name"], lock[p]["sha256"])
        wheels.append(pyo / lock[p]["file_name"])
    for name, version in PYPI.items():
        f = next(u for u in json.loads(get(f"https://pypi.org/pypi/{name}/{version}/json"))["urls"]
                 if u["packagetype"] == "bdist_wheel" and u["filename"].endswith("-none-any.whl"))
        fetch(f["url"], vendor / "pypi" / f["filename"], f["digests"]["sha256"])
        wheels.append(vendor / "pypi" / f["filename"])
    for old in (vendor / "pypi").glob("*.whl"):
        if old not in wheels:
            old.unlink()

    py = WEB / "py"
    shutil.rmtree(py, ignore_errors=True); py.mkdir()
    git = lambda *a: subprocess.run(["git", *a], cwd=SRC, capture_output=True, check=True).stdout
    commit = git("rev-parse", "HEAD").decode().strip()
    for f in PY_FILES:
        text = (SRC / f).read_bytes() if working else git("show", f"HEAD:src/{f}")
        if text != (SRC / f).read_bytes():
            print(f"  py/{f}: as last committed (the working copy differs)")
        (py / f).write_bytes(text)
    # the copies must import on their own (a module added to the generator but not to PY_FILES would fail here, not in a
    # browser); -B: no __pycache__ left in web/py, which would be published
    subprocess.run([sys.executable, "-I", "-B", "-W", "ignore", "-c", f"import sys; sys.path[:0] = [{str(py)!r}]; import torch_stub, webgen, bars, writer"], check=True)
    rel = lambda p: p.relative_to(WEB).as_posix()
    models = json.loads((WEB / "models" / "meta.json").read_text())
    # bytes the worker fetches (what its loading bar counts): the models, Pyodide's files and wheels, ONNX Runtime's wasm,
    # the Python files. Scripts it loads with importScripts / import() are not fetches and are left out.
    fetched = ([WEB / "models" / "meta.json"] + [WEB / u for u in models.get("data", {}).values()] + [WEB / "models" / p for f in models["files"].values() for p in f["parts"]]
               + [pyo / f for f in ("pyodide.asm.wasm", "python_stdlib.zip", "pyodide-lock.json")] + wheels + [ort / "ort-wasm-simd-threaded.wasm"]
               + [py / f for f in PY_FILES])
    manifest = dict(python=PY_FILES, commit=commit + ("+working" if working else ""), pyodide=rel(pyo) + "/", ort=rel(ort) + "/", packages=PYODIDE_PACKAGES,
                    wheels=[rel(w) for w in wheels if w.parent != pyo], bytes=sum(f.stat().st_size for f in fetched),
                    enc=rel(enc) + "/")   # the page's Ogg encoder, loaded when a song is downloaded (not by the worker, not in bytes)
    (py / "manifest.json").write_text(json.dumps(manifest, indent=1))
    for d in (pyo, ort, vendor / "pypi", py, WEB / "models"):
        print(f"  {rel(d):32s} {sum(f.stat().st_size for f in d.iterdir()) / 1e6:7.2f} MB")
    licences(wheels)
    big = max((f for d in ("vendor", "models", "py") for f in (WEB / d).rglob("*") if f.is_file()), key=lambda f: f.stat().st_size)
    print(f"  the worker downloads {manifest['bytes'] / 1e6:.1f} MB; largest file {rel(big)}, {big.stat().st_size / 2**20:.1f} MiB")
    assert big.stat().st_size <= 25 << 20, "Cloudflare Pages refuses files over 25 MiB"



def licences(wheels):
    """web/LICENSES.txt: the licence of everything the site redistributes, in each project's own words - the beat tracker's
    weights (inside models/beats.*), Pyodide, ONNX Runtime Web and every wheel. Not under vendor/: that is cached for a
    year, and this file changes with the versions."""
    beat = importlib.metadata.distribution("beat_this")
    parts = [(f"Beat This! {beat.version} - the beat-tracker weights in models/beats.* (source: https://github.com/CPJKU/beat_this)",
              next(f for f in beat.files if "LICENSE" in f.name.upper()).locate().read_text())]
    parts += [(name, get(url).decode() if url.startswith("https:") else (SRC / url).read_text()) for name, url in NOTICES.items()]
    parts.append((f"MP4Box.js {MP4BOX} (vendor/mp4box-{MP4BOX}; source: https://github.com/gpac/mp4box.js)", (WEB / "vendor" / f"mp4box-{MP4BOX}" / "LICENSE").read_text()))
    parts.append((f"wasm-media-encoders {ENC} (vendor/wasm-media-encoders-{ENC}; source: https://github.com/arseneyr/wasm-media-encoders)",
                  (WEB / "vendor" / f"wasm-media-encoders-{ENC}" / "LICENSE").read_text()))
    for w in wheels:
        z = zipfile.ZipFile(w)
        parts += [(f"{w.name}: {n.split('/')[-1]}", z.read(n).decode()) for n in z.namelist()
                  if ".dist-info/" in n and any(k in n.split("/")[-1].upper() for k in ("LICENSE", "COPYING"))]
    (WEB / "LICENSES.txt").write_text("Third-party software and models this site serves, with their licences.\n\n"
                                     + "\n\n".join(f"{'=' * 78}\n{name}\n{'=' * 78}\n\n{text.strip()}" for name, text in parts) + "\n")


if __name__ == "__main__":
    main(working="--working" in sys.argv)
