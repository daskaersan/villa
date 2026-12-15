"""Spiral-fit score card, step 1: frozen S1 (opt2 round 2, code/s1.py unchanged) for many windings of one fit.
usage: sc_s1.py MESHDIR CTKEY PRKEY OUTDIR w037,w038,... | wA-wB
CTKEY/PRKEY = zarr array keys on the open-data bucket incl. level (e.g. .../0). MESHDIR has one tifxyz per winding.
Writes OUTDIR/wNNN.npz: s1 (float32, nan = no value), f1 (drift level, vx), maxpr (max m7 within +-40 vx along the
normal), prmax3 (max m7 within +-3 vx), v (valid cells). Tensors use tpoint.tensors_point (= flags.tensors2 maths,
block-shared). Everything else is the opt2 code unchanged."""
import sys, os, glob, time, json, numpy as np; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tx import load; from vol import Arr, CACHE; import flags as F, f3 as F3, s1 as S1
from tpoint import tensors_point
meshdir, ctk, prk, od, wl = sys.argv[1:6]; os.makedirs(od, exist_ok=True)
if '-' in wl and ',' not in wl:
    a, b = [int(x[1:]) for x in wl.split('-')]; wins = ['w%03d' % i for i in range(a, b + 1)]
else: wins = wl.split(',')
wins = [w for w in wins if os.path.isdir(os.path.join(meshdir, w)) and not os.path.exists(f'{od}/{w}.npz')]
log = open(f'{od}/run.log', 'a'); print(time.ctime(), 'windings', len(wins), wins[:3], '...', file=log, flush=True)
M = {w: load(os.path.join(meshdir, w))[:2] for w in wins}
wins = [w for w in wins if M[w][1].sum() >= 200]
ctdir = os.path.join(CACHE, ctk.rstrip('/').replace('/', '_'))
def purge(zyx_block):           # CT chunks (128^3 = block) are not needed again once the z sweep has passed them
    zb = int(zyx_block[0])
    for f in os.listdir(ctdir):
        try:
            if int(f.split('.')[0]) < zb - 1: os.remove(os.path.join(ctdir, f))
        except ValueError: pass
t0 = time.time()
tens = tensors_point(ctk, prk, [M[w][0][M[w][1]] for w in wins], log=log, cache_purge=purge, ckpt=f'{od}/tensors_ckpt.npz')
print(time.ctime(), 'tensors done', round(time.time() - t0), 's', file=log, flush=True)
prA = Arr(prk)
for w, tn in zip(wins, tens):
    P, v = M[w]; t1 = time.time()
    F1 = F.f1_drift(P, v, tn); Pp = F3.profiles(P, v, prA); s = S1.s1(v, F1, Pp)
    T = (Pp.shape[-1] - 1) // 2
    np.savez_compressed(f'{od}/{w}.npz', s1=s.astype(np.float32), f1=F1.astype(np.float32), v=v,
                        maxpr=np.nanmax(Pp, -1).astype(np.float32), prmax3=np.nanmax(Pp[..., T - 3:T + 4], -1).astype(np.float32))
    print(time.ctime(), w, int(v.sum()), 'cells', round(time.time() - t1), 's', file=log, flush=True)
print(time.ctime(), 'ALLDONE', round(time.time() - t0), 's', file=log, flush=True)
