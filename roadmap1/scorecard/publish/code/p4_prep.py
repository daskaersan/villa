"""PHercParis4 prep. (1) text sheets S: 2.4um level-0 tifxyz -> level-2 (9.6um) coords of volume 20260411134726 (divide by 4),
grid subsampled [::4, ::4] so the grid step is 20 level-2 voxels like the PHerc0211 S (truth.py then densifies x4 as before).
(2) gen19 fit (native level-2 coords): per winding id, cells in the winding's column bounds with windings.tif == id.
Writes windings within 60 vx of any S. usage: p4_prep.py SROOT GEN19DIR OUTROOT"""
import sys, os, json, ast, glob
import numpy as np, tifffile
from scipy.spatial import cKDTree
sroot, gdir, out = sys.argv[1:4]
def wtif(d, P, v, meta):
    os.makedirs(d, exist_ok=True)
    for k, c in enumerate('xyz'):
        a = P[..., k].astype(np.float32).copy(); a[~v] = -1; tifffile.imwrite(os.path.join(d, c + '.tif'), a)
    json.dump(meta, open(os.path.join(d, 'meta.json'), 'w'), indent=1)
Spts = []
for sd in sorted(glob.glob(os.path.join(sroot, '*'))):
    name = os.path.basename(sd)
    P = np.stack([tifffile.imread(os.path.join(sd, c + '.tif')).astype(np.float64) for c in 'xyz'], -1)
    v = (P[..., 2] > 0) & np.isfinite(P).all(-1) & (P[..., 0] != -1)
    P = P[::4, ::4] / 4.0; v = v[::4, ::4]
    wtif(os.path.join(out, 'S', name), P, v, dict(format='tifxyz', type='seg', scale=[0.0125, 0.0125], uuid=name,
         note='level-2 (9.6um) coords of PHercParis4 20260411134726 = 2.4um level-0 / 4; grid = source grid[::4, ::4]'))
    print(name, P.shape, int(v.sum()), [(float(P[v][:, i].min()), float(P[v][:, i].max())) for i in range(3)], flush=True)
    Spts.append(P[v])
tree = cKDTree(np.concatenate(Spts))
m = json.load(open(os.path.join(gdir, 'meta.json'))); wb = m['winding_bounds']; wb = ast.literal_eval(wb) if isinstance(wb, str) else wb
X = tifffile.memmap(os.path.join(gdir, 'x.tif')); Y = tifffile.memmap(os.path.join(gdir, 'y.tif'))
Z = tifffile.memmap(os.path.join(gdir, 'z.tif')); WID = tifffile.memmap(os.path.join(gdir, 'windings.tif'))
rows = []
for b in wb:
    w = b['winding']; r0, r1, c0, c1 = b['row_begin'], b['row_end'], b['column_begin'], b['column_end']
    P = np.stack([np.asarray(A[r0:r1, c0:c1], np.float64) for A in (X, Y, Z)], -1)
    v = (np.asarray(WID[r0:r1, c0:c1]) == w) & (P[..., 2] > 0) & np.isfinite(P).all(-1) & (P[..., 0] != -1)
    if v.sum() == 0: continue
    d, _ = tree.query(P[v], distance_upper_bound=60.0); n60 = int(np.isfinite(d).sum())
    rows.append(dict(winding=w, cells=int(v.sum()), near60=n60))
    if n60 >= 50:
        wtif(os.path.join(out, 'wind', 'w%03d' % w), P, v, dict(format='tifxyz', type='seg', scale=[0.05, 0.05], uuid='w%03d' % w,
             source='PHercParis4 spiral-output-generation-19 (tifxyz_normalized, level-2 coords), winding id %d, rows %d:%d cols %d:%d, windings.tif == id' % (w, r0, r1, c0, c1)))
        print('w%03d' % w, v.sum(), n60, flush=True)
json.dump(rows, open(os.path.join(out, 'winding_near_S.json'), 'w'), indent=0)
