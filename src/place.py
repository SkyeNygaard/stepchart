"""Shared helpers for the song index and step timing: which songs to use, the chart family codes, frame numbers of a
chart's steps, and how two sets of step times are matched (F1 within 20 ms).

(The step-timing network that lived here - "when do the feet move", models v1-v4, v3e last - and its training went on
11-19: the rhythm writer, src/writer.py, replaced it. NOTEBOOK 11-19, "Old pipeline deleted"; git history has it.)
"""
import os, pathlib, pickle
os.environ.setdefault("PYTORCH_MPS_HIGH_WATERMARK_RATIO", "0.7")      # (training scripts that import this before their
os.environ.setdefault("PYTORCH_MPS_LOW_WATERMARK_RATIO", "0.0")       # first GPU allocation rely on these)
os.environ.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", "1")
import numpy as np

ROOT = pathlib.Path("data")
FPS = 100
STYLES = {"ddr_ac": 0, "ddr_cs": 1, "itg": 2, "community": 3}
MEL_MEAN, MEL_STD = 2.1, 2.0            # measured over 300 songs
_index = None


def index():
    global _index
    if _index is None:
        _index = pickle.load(open(ROOT / "index.pkl", "rb"))
    return _index


def usable(s):
    """Songs whose charts line up with their audio (see index.py: the sync check)."""
    return s["lag_z"] >= 2.5 and abs(s["lag"]) <= 7


def onset_frames(s, c, shift=True):
    """Frame numbers of the chart's steps, moved by the song's measured sync shift so labels sit on the sound."""
    f = np.round(c["t"][c["is_step"]] * FPS).astype(int) + (s["lag"] if shift else 0)
    return f[(f >= 0) & (f < s["frames"])]


def peaks(prob, thr=None, count=None):
    """Local maxima of the probability curve. Either all above thr, or the `count` strongest."""
    sm = np.convolve(prob, np.hamming(5) / np.hamming(5).sum(), "same")
    idx = np.flatnonzero((sm[1:-1] > sm[:-2]) & (sm[1:-1] >= sm[2:])) + 1
    if count is not None:
        idx = np.sort(idx[np.argsort(-sm[idx])[:count]])
        return idx, sm[idx]
    idx = idx[sm[idx] >= thr]
    return idx, sm[idx]


def prf(ref_frames, est_frames, tol=2):
    """Precision / recall / F1 with one-to-one matching inside +-tol frames (2 frames = 20 ms)."""
    import mir_eval
    if len(est_frames) == 0 or len(ref_frames) == 0:
        return 0.0, 0.0, 0.0
    f, p, r = mir_eval.onset.f_measure(np.asarray(ref_frames) / FPS, np.asarray(est_frames) / FPS, window=tol / FPS + 1e-4)
    return p, r, f
