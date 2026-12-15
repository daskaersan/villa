import numpy as np, tifffile, json, os
def load(d):
    P = np.stack([tifffile.imread(os.path.join(d, c + '.tif')).astype(np.float64) for c in 'xyz'], -1)
    v = (P[..., 2] > 0) & np.isfinite(P).all(-1) & (P[..., 0] != -1)
    meta = json.load(open(os.path.join(d, 'meta.json')))
    return P, v, meta
