import sys, time, numpy as np; sys.path.insert(0, '/home/user/r1/scorecard/code')
from tx import load; from vol import CT211, PR211; import flags as F; from tpoint import tensors_point
P, v, _ = load('/home/user/r1/scorecard/data/ag/meshes/' + sys.argv[1]); pts = P[v]
t = time.time(); a = F.tensors2(CT211 + '/0', PR211 + '/0', pts, procs=1); t1 = time.time() - t
t = time.time(); b = tensors_point(CT211 + '/0', PR211 + '/0', [pts])[0]; t2 = time.time() - t
for x, y, nm in zip(a, b, ('Tc', 'Tp', 'val')):
    print(nm, 'max rel diff', np.nanmax(np.abs(x - y)) / np.nanmax(np.abs(x)), 'nan match', (np.isnan(x) == np.isnan(y)).all())
F1a = F.f1_drift(P, v, a); F1b = F.f1_drift(P, v, b); print('F1 maxdiff vx', np.nanmax(np.abs(F1a - F1b)), 't_orig', round(t1), 't_point', round(t2))
