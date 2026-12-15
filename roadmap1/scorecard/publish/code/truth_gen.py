"""Generalised truth.py: same rules (ON/OFF/LAT/MAXD, footprint, ambiguity, 30% on, k*), imported unchanged from
/home/user/r1/scorecard/code/truth.py. Only paths and umbilicus are arguments.
usage: truth_gen.py OUT SDIR UMB_JSON WDIR [WDIR ...]"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from tx import load
from umb import umb_from
from truth import S_points, truth_for, labels, ON
out, sdir, umbp = sys.argv[1:4]; wdirs = sys.argv[4:]
os.makedirs(out, exist_ok=True)
umb = umb_from(umbp); S, SN, ST, SI = S_points(sdir, umb)
print('S points', len(S), 'interior', int(SI.sum()), flush=True)
sp = os.path.join(out, 'truth_summary.json'); summ = json.load(open(sp)) if os.path.exists(sp) else {}
for d in wdirs:
    name = os.path.basename(d.rstrip('/')); W, wv, _ = load(d)
    sd, kk, foot, amb, tw = truth_for(W, wv, S, SN, ST, SI, umb)
    if foot.sum() < 50:
        print(name, 'foot', int(foot.sum()), flush=True); summ[name] = dict(foot=int(foot.sum()), in_truth=False); continue
    lab, kstar = labels(sd, kk, foot, amb)
    on = foot & ~amb & (np.abs(sd) < ON)
    row = dict(foot=int(foot.sum()), amb=int(amb.sum()), on=int(on.sum()), in_truth=lab is not None)
    if lab is not None:
        row.update(kstar=int(kstar), neg=int((lab == 0).sum()), pos=int((lab == 1).sum()),
                   pos_turn=int(((lab == 1) & (np.abs(sd) < ON)).sum()))
    else:
        ks, c = np.unique(kk[on], return_counts=True); row['k_on'] = {int(a): int(b) for a, b in zip(ks, c)}
    summ[name] = row; print(name, row, flush=True)
    np.savez_compressed(os.path.join(out, name + '.npz'), sd=sd, kk=kk, foot=foot, amb=amb, tw=tw,
                        lab=lab if lab is not None else np.full(sd.shape, -1, np.int8))
json.dump(summ, open(sp, 'w'), indent=1)
