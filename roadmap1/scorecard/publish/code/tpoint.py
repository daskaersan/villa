"""Fast, numerically equivalent version of flags.tensors2 for many windings at once.
Per 128^3 block (all windings' points in it pooled): the sigma-1.5 Gaussian derivatives are filtered on the box
(points' bounding box + 18 vx margin, as in flags._blk); the sigma-4 smoothing of the six gradient products is then
evaluated only at the 8 voxels around each sample point (separable 25-tap kernel identical to scipy's, truncate 3)
and linearly interpolated as map_coordinates(order=1) does. Same maths, only the summation order differs (float
rounding, checked in check_equiv2.py). Blocks whose CT/m7 boxes are all zero give zero tensors without filtering."""
import sys, os, time, numpy as np; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scipy import ndimage as ni
from scipy.ndimage._filters import _gaussian_kernel1d
from vol import Arr
import flags as F
BLK = F.BLK; R = int(F.TRUNC * F.ST + 0.5)                       # 12
K = _gaussian_kernel1d(F.ST, 0, R)[::-1].astype(np.float64)     # correlate weights (symmetric anyway)
WK = np.zeros((2 * R + 2, 2)); WK[:2 * R + 1, 0] = K; WK[1:, 1] = K
def _smooth_at(G, ci, frac):
    """G: (3,Z,Y,X) float32 derivative fields; ci: (n,3) int corner voxel (z,y,x) inside box; frac (n,3).
    returns (n,6) smoothed products G_a*G_b interpolated at the points."""
    n = len(ci); out = np.empty((n, 6)); off = np.arange(-R, R + 2)
    for s in range(0, n, 48):
        c = ci[s:s + 48]; m = len(c)
        zz = c[:, 0, None] + off; yy = c[:, 1, None] + off; xx = c[:, 2, None] + off
        cube = G[:, zz[:, :, None, None], yy[:, None, :, None], xx[:, None, None, :]].astype(np.float64)  # (3,m,26,26,26)
        P = np.stack([cube[a] * cube[b] for a, b in F.PAIRS])                                            # (6,m,26,26,26)
        P = np.einsum('cmzyx,xb->cmzyb', P, WK, optimize=True)
        P = np.einsum('cmzyb,ya->cmzab', P, WK, optimize=True)
        P = np.einsum('cmzab,zd->cmdab', P, WK, optimize=True)                                           # (6,m,2,2,2) [dz,dy,dx]
        fz, fy, fx = frac[s:s + 48, 0], frac[s:s + 48, 1], frac[s:s + 48, 2]
        wz = np.stack([1 - fz, fz], 1); wy = np.stack([1 - fy, fy], 1); wx = np.stack([1 - fx, fx], 1)
        out[s:s + m] = np.einsum('cmdab,md,ma,mb->mc', P, wz, wy, wx, optimize=True)
    return out
def tensors_point(ctk, prk, pts_list, log=None, cache_purge=None, ckpt=None):
    CT, PR = Arr(ctk), Arr(prk); mg = int(np.ceil(F.TRUNC * (F.ST + F.SG))) + 2
    allp = np.concatenate(pts_list); owner = np.concatenate([np.full(len(p), i) for i, p in enumerate(pts_list)])
    key = np.floor(allp / BLK).astype(int); uk, inv = np.unique(key[:, ::-1], axis=0, return_inverse=True); inv = inv.ravel()  # z-major order
    Tc = np.full((len(allp), 6), np.nan); Tp = Tc.copy(); val = np.full(len(allp), np.nan)
    order = np.argsort(inv, kind='stable'); bounds = np.searchsorted(inv[order], np.arange(len(uk) + 1)); t0 = time.time(); nz = 0
    b0 = 0
    if ckpt and os.path.exists(ckpt):
        z = np.load(ckpt)
        if len(z['Tc']) == len(allp): Tc, Tp, val, b0 = z['Tc'], z['Tp'], z['val'], int(z['b'])
        if log is not None: print('resumed at block', b0, file=log, flush=True)
    for b in range(b0, len(uk)):
        if ckpt and b > b0 and b % 300 == 0:
            np.savez(ckpt + '.tmp.npz', Tc=Tc, Tp=Tp, val=val, b=b); os.replace(ckpt + '.tmp.npz', ckpt)
        sel = order[bounds[b]:bounds[b + 1]]; Q = allp[sel]
        lo = np.floor(Q.min(0)).astype(int) - mg; hi = np.ceil(Q.max(0)).astype(int) + mg     # xyz, as flags._blk
        zyx = Q[:, ::-1] - lo[::-1]; ci = np.floor(zyx).astype(int); fr = zyx - ci
        res = []
        for V in (CT, PR):
            Bx = V.box(lo[2], hi[2], lo[1], hi[1], lo[0], hi[0])
            if V is CT:
                val[sel] = ni.map_coordinates(F._g((Bx > 0).astype(np.float32), 2.0, 0), zyx.T, order=1) if Bx.any() else 0.0
            if not Bx.any(): res.append(np.zeros((len(sel), 6))); continue
            nz += 1; Bx = Bx.astype(np.float32)
            G = np.stack([F._g(Bx, F.SG, o) for o in ((0, 0, 1), (0, 1, 0), (1, 0, 0))])
            res.append(_smooth_at(G, ci, fr))
        Tc[sel] = res[0]; Tp[sel] = res[1]
        if log is not None and b % 100 == 0: print(f'block {b}/{len(uk)} nonzero-vols {nz} {time.time() - t0:.0f}s', file=log, flush=True)
        if cache_purge is not None and b % 50 == 0: cache_purge(uk[b])
    return [(Tc[owner == i], Tp[owner == i], val[owner == i]) for i in range(len(pts_list))]
