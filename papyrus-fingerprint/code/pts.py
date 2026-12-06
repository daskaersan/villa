# choose sample points per scroll from level 5: papyrus voxels (inside mask, locally dense), spread over height and radius
import sys, os, json, numpy as np, fp
PL = int(os.environ.get('FP_PTS_LEVEL', '5')); SC = 2 ** PL
from scipy import ndimage as ndi
def points(scroll, n=40, seed=0, vi=0):
    vl = fp.vol(scroll, PL, vi); Z, Y, X = vl.shape; rng = np.random.default_rng(seed); out = []
    zs = np.linspace(0.12, 0.88, 10) * Z
    for z in zs.astype(int):
        sl = vl.read((z, 0, 0), (z + 4, Y, X)).astype(np.float32); m = (sl > 0).all(0); 
        if m.mean() < 0.02: continue
        a = sl.mean(0); cy, cx = ndi.center_of_mass(m); inner = ndi.binary_erosion(m, iterations=6)   # 6*77um = 0.46 mm from the mask edge
        dens = ndi.uniform_filter(a, 9); ok = inner & (dens > np.percentile(a[m], 35))
        ys, xs = np.nonzero(ok)
        if len(ys) < 50: continue
        r = np.hypot(ys - cy, xs - cx); rmax = np.percentile(np.hypot(*(np.array(np.nonzero(m)) - [[cy], [cx]])), 99)
        for k in range(max(1, n // 10 + 1)):
            tr = rng.uniform(0.15, 0.95) * rmax; j = rng.choice(np.nonzero(np.abs(r - tr) < 0.05 * rmax)[0]) if (np.abs(r - tr) < 0.05 * rmax).any() else rng.integers(len(ys))
            out.append(dict(c=[int(z * SC + 2 * SC), int(ys[j] * SC + SC // 2), int(xs[j] * SC + SC // 2)], rfrac=float(r[j] / rmax), zfrac=float(z / Z), centre=[float(cy * SC), float(cx * SC)]))
    return out[:n] if len(out) > n else out
if __name__ == '__main__':
    p = points(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 40); print(len(p), p[:3])
