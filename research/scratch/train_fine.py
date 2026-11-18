"""The merged rhythm network (NOTEBOOK 11-17): b11s's recipe and charts, but the network HEARS THE SONG - per half bar the
spectrogram on the chart's own grid, read by convolution layers (fine_lib.Front on data/bars24hf, prep_fine.py) - in
place of the timing network's opinion, the loudness rise and the sound-start mark. No timing network anywhere.
  <second job> = 0     trained to choose the human's half bar, as b11s is
               > 0     and, from the listening layers and the level alone, to say on which of the 24 positions the human
                       chart steps (weight x the summed loss of the 24 positions) - what the timing network is trained to do
The "train" figure bars.train prints includes the second job; the validation figures and the best round never do.
Afterwards, with a second job: the hearing check (fine_lib.hearing) on the validation charts.
  python research/scratch/train_fine.py <name> <second job's weight> [steps]        (BATCH=8 DEV=cpu: a trial on the processor)"""
import sys, os
aux = float(sys.argv.pop(2))
os.environ["DATA"] = "data/bars24hf"; sys.argv[2:2] = ["none", "sound"]         # what train_aim reads: name, aim, flags
sys.path[:0] = ["src", "research/scratch"]
import argparse, numpy as np, torch, bars, train_aim as TA, fine_lib
dev = os.environ.get("DEV", "mps"); fine_lib.use(("val", "train")); KEEP = {}

def more(tr, va, P):
    TA.more(tr, va, P); KEEP.update(tr=tr, va=va)

job = fine_lib.second_job(aux, lambda: KEEP["tr"]) if aux else None
torch.manual_seed(0)
bars.train(argparse.Namespace(name=TA.name, grid=24, styles_from="b1", link=True, steps=TA.steps, batch=int(os.environ.get("BATCH", 64)), lr=5e-4, device=dev, train_on="train", no_dd=True, channels=None, more=more))
stock = dict(np.load(f"runs/{TA.name}/stock.npz")); np.savez(f"runs/{TA.name}/stock.npz", **stock, pointer="sound")
model, ck = bars.load_model(TA.name, torch.device(dev))
print(f"FINAL {TA.name} (second job x{aux:g}; best round {ck['step']}), {len(KEEP['va'])} validation charts, shown the human's chart so far: choices per half bar {np.exp(ck['val'][0]):.3f}, exact rhythm {100 * ck['val'][1]:.2f}%")
if aux:
    mine, theirs, n = fine_lib.hearing(model, KEEP["va"], torch.device(dev))
    print(f"HEARING on {n} validation half bars - a position with a step ranked above one without (0.5 = chance): this network's listening layers {mine:.4f} | the timing network's opinion {theirs:.4f}", flush=True)
