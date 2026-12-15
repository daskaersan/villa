"""Per-cell features for the wrap-hop classifier (no truth used)."""
import sys, os, numpy as np; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scipy import ndimage as ni
from flags import kde_mode
NAMES = []
def _rel(x, v):
    m = kde_mode(x[v & np.isfinite(x)]); return x - m
def _medf(x, v, r):
    y = np.where(v & np.isfinite(x), x, np.nan)
    from scipy.ndimage import generic_filter
    # fast approximate local median: nan-aware mean of a median-of-blocks
    k = 2 * r + 1; f = np.nan_to_num(y); c = (np.isfinite(y)).astype(float)
    return ni.uniform_filter(f, k) / np.maximum(ni.uniform_filter(c, k), 1e-6)
def build(v, F1, F2, Pc, Pp):
    feats = {}
    for nm, X in (('f1', F1), ('f2', F2)):
        if X is None: continue
        r = _rel(X, v); feats[nm + '_abs'] = np.abs(r); feats[nm + '_sgn'] = r
        for rad in (3, 10, 30):
            feats[f'{nm}_dev{rad}'] = np.abs(X - _medf(X, v, rad))
        gy, gx = np.gradient(np.where(np.isfinite(X), X, np.nan)); feats[nm + '_grad'] = np.hypot(np.nan_to_num(gy), np.nan_to_num(gx))
        feats[nm + '_gradmax5'] = ni.maximum_filter(feats[nm + '_grad'], 11)
    T = (Pc.shape[-1] - 1) // 2
    feats['ct0'] = Pc[..., T]; feats['pr0'] = Pp[..., T]
    feats['pr_max3'] = np.nanmax(Pp[..., T - 3:T + 4], -1); feats['ct_mean3'] = np.nanmean(Pc[..., T - 3:T + 4], -1)
    win = Pp[..., T - 8:T + 9]; feats['ridge_off'] = np.abs(np.nanargmax(np.nan_to_num(win, nan=-1), -1) - 8).astype(float)
    feats['pr_contrast'] = feats['pr_max3'] - np.nanmean(Pp, -1)
    for k in ('pr0', 'pr_max3', 'ct0'):
        feats[k + '_sm'] = _medf(feats[k], v, 5)
    return feats

def bilateral_mean(val, lev, v, r=10, tol=4.0, step=2):
    """mean of val over cells within r (grid) whose level lev is within tol (same stretch proxy)"""
    H, W = v.shape; num = np.zeros((H, W)); den = np.zeros((H, W)); ok = v & np.isfinite(val) & np.isfinite(lev)
    vv = np.where(ok, val, 0.0); ll = np.where(ok, lev, np.nan)
    for dy in range(-r, r + 1, step):
        for dx in range(-r, r + 1, step):
            sv = np.roll(np.roll(vv, dy, 0), dx, 1); sl = np.roll(np.roll(ll, dy, 0), dx, 1); so = np.roll(np.roll(ok, dy, 0), dx, 1)
            m = so & (np.abs(sl - ll) < tol)
            num += np.where(m, sv, 0); den += m
    return num / np.maximum(den, 1), den
def nb_gap(P, v, Pn_list):
    from scipy.spatial import cKDTree
    out = np.full(v.shape, np.nan); X = P[v]; best = np.full(len(X), np.inf)
    for Q, qv in Pn_list:
        if Q is None: continue
        d, _ = cKDTree(Q[qv]).query(X); best = np.minimum(best, d)
    out[v] = best; return out
def build2(P, v, F1, F2, Pc, Pp, nbs):
    f = build(v, F1, F2, Pc, Pp)
    pc = f['pr_contrast']
    for nm, X in (('f1', F1), ('f2', F2)):
        if X is None: continue
        for r in (10, 25, 50):
            m, n = bilateral_mean(pc, X, v, r=r, step=2 if r < 50 else 4); f[f'{nm}_stretch_pc{r}'] = m; f[f'{nm}_stretch_n{r}'] = n
            m2, _ = bilateral_mean(f['ridge_off'], X, v, r=r, step=2 if r < 50 else 4); f[f'{nm}_stretch_ro{r}'] = m2
        m3, _ = bilateral_mean(pc, X, v, r=25, tol=8.0); f[f'{nm}_stretch_pc25t8'] = m3
    f['pc_sm10'] = bilateral_mean(pc, np.zeros_like(pc), v, r=10, tol=1)[0]
    f['nb_gap'] = nb_gap(P, v, nbs)
    return f
