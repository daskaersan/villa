"""tifxyz mesh I/O, grid spacing, hole detection."""
import os, json, shutil
import numpy as np
import tifffile
from scipy import ndimage as ni

FILL_LAYER = 'holefill.tif'     # uint8 per cell, codes below
CODES = {0: 'original cell (valid or invalid, untouched)', 1: 'filled by solver A',
         2: 'hole cell: solver ran but found no surface crossing (left invalid)',
         3: 'hole cell: hole skipped (see holes.json for the reason; left invalid)',
         4: 'filled by solver A, but the hole failed the geometric QA (neighbouring cells > 2 grid spacings apart: the fill jumps, or the input mesh around the hole is already torn; see qa_rim_jump_frac)'}


def load(d):
    """-> P (H,W,3) float32, valid (H,W) bool, dtype of x.tif, meta dict"""
    xs = [tifffile.imread(os.path.join(d, c + '.tif')) for c in 'xyz']
    dt = xs[0].dtype
    P = np.stack(xs, -1).astype(np.float32)
    valid = (P[..., 0] != -1) & np.isfinite(P).all(-1)
    meta = json.load(open(os.path.join(d, 'meta.json'))) if os.path.exists(os.path.join(d, 'meta.json')) else {}
    return P, valid, dt, meta


def spacing(P, valid):
    """median 3D distance between valid neighbour cells: (along columns = x/u, along rows = y/v), in voxels"""
    mc = valid[:, 1:] & valid[:, :-1]; mr = valid[1:] & valid[:-1]
    sc = float(np.median(np.linalg.norm(P[:, 1:] - P[:, :-1], axis=-1)[mc])) if mc.any() else float('nan')
    sr = float(np.median(np.linalg.norm(P[1:] - P[:-1], axis=-1)[mr])) if mr.any() else float('nan')
    return sc, sr


def find_holes(valid):
    """holes = 4-connected components of invalid cells that do not touch the grid border (fully enclosed by valid
    cells). Returns label image and a list of dicts (id, cells, bbox (y0,y1,x0,x1) half-open, centre)."""
    lab, n = ni.label(~valid)
    border = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]])).tolist())
    objs = ni.find_objects(lab)
    out = []
    for i, s in enumerate(objs, 1):
        if s is None or i in border: continue
        m = lab[s] == i; cells = int(m.sum())
        ys, xs = np.nonzero(m)
        out.append(dict(id=len(out) + 1, label=i, cells=cells, bbox=[s[0].start, s[0].stop, s[1].start, s[1].stop],
                        centre=[int(s[0].start + ys.mean()), int(s[1].start + xs.mean())]))
    holes = np.zeros_like(lab)
    for h in out: holes[lab == h['label']] = h['id']
    for h in out: del h['label']
    return holes, out


def write(src_dir, out_dir, P, valid, dt, meta, layer, extra_meta, compress=False):
    """write x,y,z (input dtype, -1 invalid), copy every other per-cell layer / file of the input unchanged, add the
    fill layer, and meta.json with scale = 1 / measured grid spacing and a recomputed bbox."""
    os.makedirs(out_dir, exist_ok=True)
    for f in os.listdir(src_dir):
        if f in ('x.tif', 'y.tif', 'z.tif', 'meta.json', FILL_LAYER): continue
        p = os.path.join(src_dir, f)
        if os.path.isfile(p): shutil.copy2(p, os.path.join(out_dir, f))
    for i, c in enumerate('xyz'):
        a = P[..., i].astype(dt); a[~valid] = -1
        tifffile.imwrite(os.path.join(out_dir, c + '.tif'), a, compression='zlib' if compress else None)
    tifffile.imwrite(os.path.join(out_dir, FILL_LAYER), layer.astype(np.uint8), compression='zlib' if compress else None)
    sc, sr = spacing(P, valid)
    m = dict(meta)
    m['scale'] = [1.0 / sc, 1.0 / sr]       # villa reads scale as 1 / grid spacing (x = columns, y = rows)
    if valid.any():
        Q = P[valid]; m['bbox'] = [Q.min(0).tolist(), Q.max(0).tolist()]
    m['vc_holefill'] = extra_meta
    json.dump(m, open(os.path.join(out_dir, 'meta.json'), 'w'), indent=1)
    return sc, sr
