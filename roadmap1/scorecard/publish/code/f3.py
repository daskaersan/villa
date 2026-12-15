"""F3 'profile drift': relative cross-sheet displacement between neighbouring cells measured by aligning CT (+ m7
prediction) profiles sampled along the smoothed winding normal (no structure-tensor normals, so no tilt bias),
then integrated over the winding with Huber IRLS."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, scipy.sparse as sp, scipy.sparse.linalg as spl
from scipy import ndimage as ni
from flags import mesh_normals

def _sample(arr, zyx, maxvox=1.5e8):
    """linear sampling of arr at zyx; boxes too big for memory (a column chunk spanning a whole Paris 4 winding) are
    split by cells (each profile row of T samples stays in one piece). Same values as one box (scorecard change)."""
    lo = np.floor(zyx.min(0)).astype(int) - 1; hi = np.ceil(zyx.max(0)).astype(int) + 2; lo = np.maximum(lo, 0)
    if np.prod((hi - lo).astype(float)) > maxvox and len(zyx) > 1:
        ax = int(np.argmax(hi - lo)); o = np.argsort(zyx[:, ax], kind='stable'); h = len(o) // 2
        out = np.empty(len(zyx), np.float32); out[o[:h]] = _sample(arr, zyx[o[:h]], maxvox); out[o[h:]] = _sample(arr, zyx[o[h:]], maxvox); return out
    blk = arr.box(lo[0], hi[0], lo[1], hi[1], lo[2], hi[2])
    return ni.map_coordinates(blk, (zyx - lo).T, order=1, mode='nearest', output=np.float32)

def profiles(P, v, arr, T=40, colchunk=24, smooth=1.0):
    """sample arr along the smoothed mesh normal at every valid cell: (H,W,2T+1) float32, nan outside"""
    n = mesh_normals(P, v, smooth=smooth); tt = np.arange(-T, T + 1, dtype=np.float64)
    H, W = v.shape; out = np.full((H, W, len(tt)), np.nan, np.float32)
    for c0 in range(0, W, colchunk):
        sl = slice(c0, c0 + colchunk); vv = v[:, sl]
        if not vv.any(): continue
        pts = P[:, sl][vv][:, None, :] + tt[None, :, None] * n[:, sl][vv][:, None, :]
        zyx = pts[..., ::-1].reshape(-1, 3)
        smp = _sample(arr, zyx).reshape(pts.shape[:2])
        o = out[:, sl]; o[vv] = smp; out[:, sl] = o
    return out

def _znorm(p):
    m = np.nanmean(p, -1, keepdims=True); s = np.nanstd(p, -1, keepdims=True) + 1e-6
    return np.nan_to_num((p - m) / s)

def edge_shifts(Pc, Pp, S=20, W0=20):
    """for every grid edge, shift d (vx) with profile_b(t) ~ profile_a(t + d); compare the central window
    t in [-W0, W0] of a against shifted b. Pc/Pp: CT/pred profiles. Returns list of (ia, ib, d, w) per direction."""
    T = (Pc.shape[-1] - 1) // 2
    A = np.concatenate([_znorm(Pc), _znorm(Pp)], -1) if Pp is not None else _znorm(Pc)
    nch = 2 if Pp is not None else 1; L = Pc.shape[-1]
    H, W = Pc.shape[:2]; res = []
    for dy, dx in ((0, 1), (1, 0), (1, 1), (1, -1)):
        ya, yb = (slice(0, H - dy), slice(dy, H)); xa, xb = ((slice(0, W - dx), slice(dx, W)) if dx >= 0 else (slice(-dx, W), slice(0, W + dx)))
        a = A[ya, xa]; b = A[yb, xb]
        ok = np.isfinite(Pc[ya, xa]).all(-1) & np.isfinite(Pc[yb, xb]).all(-1)
        a = a[ok]; b = b[ok]
        cc = np.empty((len(a), 2 * S + 1), np.float32)
        for j, d in enumerate(range(-S, S + 1)):
            s = 0.0
            for c in range(nch):
                aa = a[:, c * L + T - W0: c * L + T + W0 + 1]; bb = b[:, c * L + T - W0 + d: c * L + T + W0 + 1 + d]
                s = s + (aa * bb).mean(1)
            cc[:, j] = s / nch
        k = cc.argmax(1); best = cc[np.arange(len(cc)), k]
        km = np.clip(k, 1, 2 * S - 1); y0, y1, y2 = cc[np.arange(len(cc)), km - 1], best, cc[np.arange(len(cc)), km + 1]
        den = y0 - 2 * y1 + y2; frac = np.where((k > 0) & (k < 2 * S) & (den < 0), 0.5 * (y0 - y2) / np.where(den == 0, -1, den), 0)
        d = (k - S + frac).astype(np.float64)
        # weight: peak strength over the mean of the correlation curve
        w = np.clip(best - cc.mean(1), 0, None) + 1e-3
        rr, cc_ = np.nonzero(ok); ia = rr * W + cc_ + (0 if True else 0)
        ia = (np.arange(H)[ya][rr]) * W + np.arange(W)[xa][cc_]; ib = (np.arange(H)[yb][rr]) * W + np.arange(W)[xb][cc_]
        res.append((ia, ib, d, w))
    return res

def integrate(v, edges, irls=6, huber=1.0):
    H, W = v.shape; idx = -np.ones(H * W, int); idx[v.ravel()] = np.arange(v.sum()); n = int(v.sum())
    ia = np.concatenate([e[0] for e in edges]); ib = np.concatenate([e[1] for e in edges]); g = np.concatenate([e[2] for e in edges]); w0 = np.concatenate([e[3] for e in edges])
    ia, ib = idx[ia], idx[ib]; ok = (ia >= 0) & (ib >= 0); ia, ib, g, w0 = ia[ok], ib[ok], g[ok], w0[ok]
    m = len(g); rr = np.arange(m)
    def solve(ww):
        A = sp.csr_matrix((np.r_[ww, -ww], (np.r_[rr, rr], np.r_[ib, ia])), shape=(m, n))
        return spl.spsolve((A.T @ A).tocsc() + 1e-6 * sp.eye(n, format='csc'), A.T @ (ww * g))
    h = solve(w0)
    for _ in range(irls):
        r = np.abs(h[ib] - h[ia] - g); h = solve(w0 * np.where(r <= huber, 1.0, np.sqrt(huber / np.maximum(r, 1e-9))))
    out = np.full(H * W, np.nan); out[v.ravel()] = h; return out.reshape(H, W)

def f3(P, v, ctA, prA, T=40, S=20, W0=20, shuffle_seed=None):
    Pc = profiles(P, v, ctA, T); Pp = profiles(P, v, prA, T) if prA is not None else None
    if shuffle_seed is not None:      # control: profiles permuted over cells
        r = np.random.default_rng(shuffle_seed); vi = np.nonzero(v.ravel())[0]; p = r.permutation(len(vi))
        for X in (Pc, Pp):
            if X is None: continue
            f = X.reshape(-1, X.shape[-1]); f[vi] = f[vi[p]]
    return integrate(v, edge_shifts(Pc, Pp, S, W0)), Pc, Pp
