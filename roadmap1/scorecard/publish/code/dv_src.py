"""Drift variants computed offline from extract.py files."""
import sys, os, glob
sys.path.insert(0, '/home/user/hf/var/code'); sys.path.insert(1, '/home/user/hf/data/tools')
import numpy as np, scipy.sparse as sp, scipy.sparse.linalg as spl
from scipy import ndimage as ni

EXT = '/home/user/hf/var/ext/'
COLS = 'seg hole size e_tr e_net e_pol sup d_tn d_pt d_pn rimdist s_pol s_tr margin cos aniso drift ridge hole_cos drift_pol y x'.split()
C = {n: i for i, n in enumerate(COLS)}

def comps_to_mat(a):
    M = np.zeros(a.shape[:-1] + (3, 3)); idx = [(0, 0), (0, 1), (0, 2), (1, 1), (1, 2), (2, 2)]
    for j, (p, q) in enumerate(idx): M[..., p, q] = a[..., j]; M[..., q, p] = a[..., j]
    return M

def st_normal(a):
    """structure tensor comps -> (normal = top eigvec, anisotropy 1-l2/l3, coherence ((l3-l2)/(l3+l2))^2, planarity (l3-l2)/l3 ... )"""
    ok = np.isfinite(a).all(-1); n = np.full(a.shape[:-1] + (3,), np.nan); an = np.full(a.shape[:-1], np.nan); co = an.copy(); l3 = an.copy(); lin = an.copy()
    if ok.any():
        w, e = np.linalg.eigh(comps_to_mat(a[ok]))
        n[ok] = e[:, :, 2]; an[ok] = 1 - w[:, 1] / (w[:, 2] + 1e-9); co[ok] = ((w[:, 2] - w[:, 1]) / (w[:, 2] + w[:, 1] + 1e-9)) ** 2
        l3[ok] = w[:, 2]; lin[ok] = (w[:, 1] - w[:, 0]) / (w[:, 2] + 1e-9)
    return n, an, co, l3, lin

def hess_normal(a):
    """Hessian of the prediction: normal = eigvec of the most negative eigenvalue (bright sheet = ridge); strength = -l_min - |l_mid|"""
    ok = np.isfinite(a).all(-1); n = np.full(a.shape[:-1] + (3,), np.nan); s = np.full(a.shape[:-1], np.nan)
    if ok.any():
        w, e = np.linalg.eigh(comps_to_mat(a[ok]))
        n[ok] = e[:, :, 0]; s[ok] = np.clip(-w[:, 0] - np.abs(w[:, 1]), 0, None)
    return n, s

def drift_field(T, cells, rim, N, w, irls=0, huber=None, l1=False, return_res=False, diag=True):
    """as fillcheck.drift_field (least squares), optional IRLS robust (Huber delta or L1)."""
    H, W = cells.shape; idx = -np.ones((H, W), int); idx[cells] = np.arange(cells.sum()); n = int(cells.sum())
    use = cells | rim; rows, cols, vals, gs, wws, A_ia, A_ib = [], [], [], [], [], [], []; r = 0
    dirs = ((0, 1), (1, 0), (1, 1), (1, -1)) if diag else ((0, 1), (1, 0))
    for dy, dx in dirs:
        ya, yb = (slice(0, H - dy), slice(dy, H)); xa, xb = ((slice(0, W - dx), slice(dx, W)) if dx >= 0 else (slice(-dx, W), slice(0, W + dx)))
        ua, ub = use[ya, xa], use[yb, xb]; e = ua & ub & (cells[ya, xa] | cells[yb, xb])
        Pa, Pb = T[ya, xa][e], T[yb, xb][e]; Na, Nb = N[ya, xa][e], N[yb, xb][e]; Nm = Na + Nb
        Nm = Nm / (np.linalg.norm(Nm, axis=1, keepdims=True) + 1e-9)
        g = ((Pb - Pa) * Nm).sum(1); ww = np.sqrt(np.nan_to_num(w[ya, xa][e]) * np.nan_to_num(w[yb, xb][e])) + 1e-3
        ia, ib = idx[ya, xa][e], idx[yb, xb][e]
        ok = np.isfinite(g); gs.append(g[ok]); wws.append(ww[ok]); A_ia.append(ia[ok]); A_ib.append(ib[ok])
    g = np.concatenate(gs); ww0 = np.concatenate(wws); ia = np.concatenate(A_ia); ib = np.concatenate(A_ib); m = len(g)
    rr = np.arange(m)
    def solve(ww):
        sb = ib >= 0; sa = ia >= 0
        A = sp.csr_matrix((np.r_[ww[sb], -ww[sa]], (np.r_[rr[sb], rr[sa]], np.r_[ib[sb], ia[sa]])), shape=(m, n))
        AtA = (A.T @ A).tocsc() + 1e-6 * sp.eye(n, format='csc')
        return spl.spsolve(AtA, A.T @ (ww * g))
    h = solve(ww0)
    for it in range(irls):
        hb = np.where(ib >= 0, h[np.maximum(ib, 0)], 0.0); ha = np.where(ia >= 0, h[np.maximum(ia, 0)], 0.0)
        res = np.abs(hb - ha - g)
        if l1: rw = 1.0 / np.sqrt(np.maximum(res, 0.25))
        else: rw = np.where(res <= huber, 1.0, np.sqrt(huber / np.maximum(res, 1e-9)))
        h = solve(ww0 * rw)
    out = np.full((H, W), np.nan); out[cells] = h
    if return_res:
        hb = np.where(ib >= 0, h[np.maximum(ib, 0)], 0.0); ha = np.where(ia >= 0, h[np.maximum(ia, 0)], 0.0); res = (hb - ha - g)
        # per cell mean |residual| of its edges
        acc = np.zeros(n); cnt = np.zeros(n)
        for ii in (ia, ib):
            s = ii >= 0; np.add.at(acc, ii[s], np.abs(res[s])); np.add.at(cnt, ii[s], 1)
        R = np.full((H, W), np.nan); R[cells] = acc / np.maximum(cnt, 1); return out, R
    return out

def load_hole(path):
    d = np.load(path); return {k: d[k] for k in d.files}

def grid_from_use(d, key):
    """scatter per-use-cell array (N,...) to roi grid"""
    use = d['mm'] | d['rim']; a = d[key]; G = np.full(use.shape + a.shape[1:], np.nan, np.float64); G[use] = a; return G

def real_rows(seg):
    return np.load('/home/user/hf/data/bench/fc/real_%s.npy' % seg)
