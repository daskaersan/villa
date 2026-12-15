"""m7-only profiles (prmax3, maxpr) for truth windings that get no S1 (cheap: no CT, no tensors).
usage: sc_prof.py MESHDIR PRKEY OUTDIR wNNN [...]   (same profile code as S1: f3.profiles along the smoothed normal)"""
import sys, os, time, numpy as np; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tx import load; from vol import Arr; import f3 as F3
meshdir, prk, od = sys.argv[1:4]; os.makedirs(od, exist_ok=True); prA = Arr(prk)
for w in sys.argv[4:]:
    t = time.time(); P, v, _ = load(os.path.join(meshdir, w)); Pp = F3.profiles(P, v, prA); T = (Pp.shape[-1] - 1) // 2
    np.savez_compressed(f'{od}/{w}.npz', prmax3=np.nanmax(Pp[..., T - 3:T + 4], -1).astype(np.float32), maxpr=np.nanmax(Pp, -1).astype(np.float32), v=v)
    print(w, int(v.sum()), round(time.time() - t), 's', flush=True)
