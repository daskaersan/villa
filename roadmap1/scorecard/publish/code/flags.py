"""Wrap-hop flags for spiral-fit windings (option 2, 2026-12-13).
F1 'drift': fillcheck v2 drift2 (CT + m7 structure-tensor normals, sigma 1.5/4 vx, alpha 0.5, Huber 1 vx, 6 IRLS)
    integrated over the whole winding grid with no rim; read relative to a mode.
F2 'rgt' : global-trace solver A (RGT least squares, 0.5 CT + 0.5 m7, coherence^2 weights, AMG-CG; lam 1e-5 instead of 1e-3)
    in a frame = the winding smoothed by an 8-cell xyz Gaussian (columns along its normal, t in [-96,96] vx step 2,
    lateral upsampling f=2); per-cell level w read at the cell's own t; read relative to a mode.
    (Dev 2026-12-13, w062 planted +15 vx, paired response: frame on the winding 0.45 vx; xyz sigma 4 lam 1e-3 3.5;
     sigma 4 lam 1e-5 6.6; sigma 8 lam 1e-3 7.3; sigma 8 lam 1e-5 8.0 (chosen). Polar smoothing rejected: frame 34 vx off.)
Controls: same with normals randomly permuted (seeded) over cells (F1) / frame voxels (F2)."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from scipy import ndimage as ni
from vol import Arr
from dv_src import drift_field, st_normal

SG, ST, TRUNC, BLK, ALPHA, DELTA, IRLS = 1.5, 4.0, 3.0, 128, 0.5, 1.0, 6
PAIRS = [(0, 0), (0, 1), (0, 2), (1, 1), (1, 2), (2, 2)]
def _g(B, s, order): return ni.gaussian_filter(B, s, order=order, truncate=TRUNC)

_CT = _PR = None
def _init(ctk, prk):
    global _CT, _PR; _CT = Arr(ctk); _PR = Arr(prk)
def _blk(Q):
    m = int(np.ceil(TRUNC * (ST + SG))) + 2
    lo = np.floor(Q.min(0)).astype(int) - m; hi = np.ceil(Q.max(0)).astype(int) + m
    c = np.array([Q[:, 2] - lo[2], Q[:, 1] - lo[1], Q[:, 0] - lo[0]]); res = []
    val = None
    for V in (_CT, _PR):
        Bx = V.box(lo[2], hi[2], lo[1], hi[1], lo[0], hi[0]).astype(np.float32)
        if V is _CT: val = ni.map_coordinates(_g((Bx > 0).astype(np.float32), 2.0, 0), c, order=1)
        G = [_g(Bx, SG, o) for o in ((0, 0, 1), (0, 1, 0), (1, 0, 0))]
        res.append(np.stack([ni.map_coordinates(_g(G[a] * G[bb], ST, 0), c, order=1) for a, bb in PAIRS], 1))
    return res[0], res[1], val

def tensors2(ctk, prk, pts, procs=4):
    """as fillcheck_v2.tensors2 (identical maths: same per-128-block boxes, filters, sampling), parallel over blocks.
    ctk/prk = zarr keys incl. level ('.../0')."""
    from multiprocessing import Pool
    n = len(pts); Tc = np.full((n, 6), np.nan); Tp = np.full((n, 6), np.nan); val = np.full(n, np.nan)
    key = np.floor(pts / BLK).astype(int); uk, inv = np.unique(key, axis=0, return_inverse=True); inv = inv.ravel()
    sels = [np.nonzero(inv == b)[0] for b in range(len(uk))]
    with Pool(procs, initializer=_init, initargs=(ctk, prk)) as pool:
        for sel, (a, b, c) in zip(sels, pool.imap(_blk, [pts[s] for s in sels], chunksize=1)):
            Tc[sel] = a; Tp[sel] = b; val[sel] = c
    return Tc, Tp, val

def mesh_normals(P, v, smooth=1.0):
    Q = np.where(v[..., None], P, np.nan)
    # fill invalid by nearest for smoothing
    idx = ni.distance_transform_edt(~v, return_distances=False, return_indices=True); Q = P[idx[0], idx[1]]
    if smooth: Q = np.stack([ni.gaussian_filter(Q[..., k], smooth) for k in range(3)], -1)
    n = np.cross(np.gradient(Q, axis=1), np.gradient(Q, axis=0))
    return n / (np.linalg.norm(n, axis=-1, keepdims=True) + 1e-12)

def combine_normals(Tc, Tp, val, nf, shuffle_seed=None):
    nc, ac, _, _, _ = st_normal(Tc); npd, ap, _, _, _ = st_normal(Tp)
    ac = np.where(val < 0.5, np.nan, ac)
    if shuffle_seed is not None:
        r = np.random.default_rng(shuffle_seed); p = r.permutation(len(nc)); nc, ac = nc[p], ac[p]
        p = r.permutation(len(npd)); npd, ap = npd[p], ap[p]   # nf is not permuted: signs re-aligned below
    for n in (nc, npd):
        s = np.sign(np.nansum(n * nf, 1)); s[s == 0] = 1; n *= s[:, None]
    w1 = np.nan_to_num(ac); w2 = np.nan_to_num(ap)
    nn = ALPHA * w1[:, None] * np.nan_to_num(nc) + (1 - ALPHA) * w2[:, None] * np.nan_to_num(npd)
    nn /= np.linalg.norm(nn, axis=1, keepdims=True) + 1e-9
    return nn, ALPHA * w1 + (1 - ALPHA) * w2

def f1_drift(P, v, tens, shuffle_seed=None):
    """tens = (Tc, Tp, val) at P[v]; returns drift grid (nan outside v), vox"""
    nf = mesh_normals(P, v)[v]
    nn, w = combine_normals(*tens, nf, shuffle_seed)
    N = np.zeros(v.shape + (3,)); N[v] = nn; W = np.full(v.shape, np.nan); W[v] = w
    rim = np.zeros_like(v)
    return drift_field(P.astype(float), v, rim, N, W, irls=IRLS, huber=DELTA)

def kde_mode(x, bw=2.0, w=None):
    x = x[np.isfinite(x)]
    if len(x) == 0: return np.nan
    lo, hi = np.percentile(x, 0.5) - 3 * bw, np.percentile(x, 99.5) + 3 * bw
    grid = np.arange(lo, hi, bw / 8.0)
    h, e = np.histogram(x, bins=np.r_[grid, grid[-1] + bw / 8.0])
    d = ni.gaussian_filter1d(h.astype(float), 8.0)
    return float(grid[np.argmax(d)] + bw / 16.0)

# ------------------------------------------------------------------ F2: solver A on the winding frame
def polar_smooth(Q, umb, sigma):
    """smooth the winding's radius around the umbilicus (Gaussian, sigma cells), keep angle and z"""
    ux, uy = umb(Q[..., 2]); dx, dy = Q[..., 0] - ux, Q[..., 1] - uy
    r = np.hypot(dx, dy); rs = ni.gaussian_filter(r, sigma, mode='nearest'); k = rs / np.maximum(r, 1e-6)
    return np.stack([ux + dx * k, uy + dy * k, Q[..., 2]], -1)

def winding_frame(P, v, f=2, T=64.0, step=2.0, sigma=4.0, umb=None, mode='xyz'):
    """frame = winding grid smoothed with a Gaussian of `sigma` cells (so hops of the winding show up as t offsets),
    columns along the smoothed normal; also returns each cell's own t (vx) in that frame."""
    idx = ni.distance_transform_edt(~v, return_distances=False, return_indices=True); Q = P[idx[0], idx[1]]
    Qs = polar_smooth(Q, umb, sigma) if mode == 'polar' else np.stack([ni.gaussian_filter(Q[..., k], sigma, mode='nearest') for k in range(3)], -1)
    h, w = v.shape
    uu = np.arange((h - 1) * f + 1) / f; vv = np.arange((w - 1) * f + 1) / f
    U, V = np.meshgrid(uu, vv, indexing='ij')
    S0 = np.stack([ni.map_coordinates(Qs[..., c], [U, V], order=1) for c in range(3)], -1)
    n0 = mesh_normals(Qs, np.ones_like(v), smooth=1.0)
    bad = ~v | (np.abs(n0).sum(-1) < 1e-6)            # filled cells: take the nearest valid cell's normal
    j = ni.distance_transform_edt(bad, return_distances=False, return_indices=True); n0 = n0[j[0], j[1]]
    tcell = ((Q - Qs) * n0).sum(-1)                     # winding cell offset along the frame normal (vx)
    n0 = np.stack([ni.map_coordinates(n0[..., c], [U, V], order=1) for c in range(3)], -1)
    n0 /= np.linalg.norm(n0, axis=-1, keepdims=True)
    m_ = v[:, 1:] & v[:, :-1]; sp_u = float(np.median(np.linalg.norm(P[:, 1:] - P[:, :-1], axis=-1)[m_]))
    m_ = v[1:] & v[:-1]; sp_v = float(np.median(np.linalg.norm(P[1:] - P[:-1], axis=-1)[m_]))
    tt = np.arange(-T, T + 1e-6, step)
    return dict(S0=S0, n0=n0, t=tt, f=f, step=step, T=T, h=(sp_v / f, sp_u / f, step), tcell=tcell)

def sample_frame(fr, arr, colchunk=40):
    S0, n0, tt = fr['S0'], fr['n0'], fr['t']; nu, nv = S0.shape[:2]
    out = np.zeros((nu, nv, len(tt)), np.float32)
    for c0 in range(0, nv, colchunk):
        pts = S0[:, c0:c0 + colchunk, None, :] + tt[None, None, :, None] * n0[:, c0:c0 + colchunk, None, :]
        zyx = pts[..., ::-1].reshape(-1, 3); lo = np.floor(zyx.min(0)).astype(int) - 1; hi = np.ceil(zyx.max(0)).astype(int) + 2
        blk = arr.box(lo[0], hi[0], lo[1], hi[1], lo[2], hi[2])
        out[:, c0:c0 + colchunk] = ni.map_coordinates(blk, (zyx - lo).T, order=1, mode='nearest', output=np.float32).reshape(pts.shape[:3])
    return out

def f2_rgt(P, v, ctA, prA, umb, shuffle_seed=None, lam=1e-5, fr=None, ct=None, pr=None, sigma=8.0, T=96.0):
    import gtlib_src as g
    if fr is None: fr = winding_frame(P, v, umb=umb, sigma=sigma, T=T)
    if ct is None: ct = sample_frame(fr, ctA)
    if pr is None: pr = sample_frame(fr, prA)
    valid = ct > 0
    gi = 0.5 * g.znorm(ct, valid) + 0.5 * g.znorm(pr)
    n, coh = g.structure_normals(gi, h=fr['h'])
    if shuffle_seed is not None:
        r = np.random.default_rng(shuffle_seed); flat = n.reshape(-1, 3); n = flat[r.permutation(len(flat))].reshape(n.shape)
    c = (coh ** 2).astype(np.float32)
    w, st = g.rgt_sparse_lean(n, c, h=fr['h'], lam=lam)
    f = fr['f']; wc = w[::f, ::f]                         # columns at the winding's cells
    ti = (fr['tcell'] + fr['T']) / fr['step']              # cell's t index
    ok = v & (ti >= 0) & (ti <= wc.shape[2] - 1)
    i0 = np.clip(np.floor(ti).astype(int), 0, wc.shape[2] - 2); a = np.clip(ti - i0, 0, 1)
    r, c = np.indices(v.shape)
    w0 = ((1 - a) * wc[r, c, i0] + a * wc[r, c, i0 + 1]) * fr['step']   # level at the winding cell, vox
    out = np.full(v.shape, np.nan); out[ok] = w0[ok]
    st['outside_frame'] = float((v & ~ok).sum() / max(v.sum(), 1))
    st['mono'] = float((np.diff(w, axis=2) > 0).mean())
    return out, st, (fr, ct, pr)
