"""Truth for wrap hops on PHerc0211 spiral-fit windings from the published text segment S (crop1711-lines123-v9).
Per winding cell p (inside S footprint): nearest S point q (S densified x4, interior only, lateral offset < 3 vox),
signed normal offset sd (vox) and turn index k = round((theta_S(q) - theta_w(p)) / 360 deg).
on = |sd| < ON; off = |sd| >= OFF; ambiguous otherwise or if another S turn is also within OFF of p."""
import sys, os, glob, json; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from scipy.ndimage import zoom, binary_erosion
from scipy.spatial import cKDTree
from tx import load; from umb import umb211, theta
ON, OFF, LAT, MAXD = 4.0, 8.0, 3.0, 60.0
def unwrap2d(th, v):
    t = np.full(th.shape, np.nan)
    for r in range(th.shape[0]):
        ok = np.nonzero(v[r])[0]
        if len(ok): t[r, ok] = np.unwrap(th[r, ok])
    # align rows to their neighbours via the median difference
    for r in range(1, th.shape[0]):
        d = t[r] - t[r - 1]; m = np.isfinite(d)
        if m.any(): t[r] -= 2 * np.pi * np.round(np.median(d[m]) / (2 * np.pi))
    return t
def gridnormals(P, v):
    Q = P.copy(); Q[~v] = np.nan; n = np.cross(np.gradient(Q, axis=1), np.gradient(Q, axis=0))
    return n / np.linalg.norm(n, axis=-1, keepdims=True)
def S_points(sdir, umb, f=4):
    P, v, _ = load(sdir); th = unwrap2d(theta(P, umb), v); N = gridnormals(P, v)
    D = np.stack([zoom(np.where(v, P[..., k], np.nan), f, order=1) for k in range(3)], -1)
    DN = np.stack([zoom(np.where(v, N[..., k], np.nan), f, order=1) for k in range(3)], -1)
    DT = zoom(np.where(v, th, np.nan), f, order=1)
    ok = np.isfinite(D).all(-1) & np.isfinite(DN).all(-1) & np.isfinite(DT)
    inner = binary_erosion(ok, iterations=2 * f)
    SN = DN[ok]; SN /= np.linalg.norm(SN, axis=1, keepdims=True)
    return D[ok], SN, DT[ok], inner[ok]
def truth_for(W, wv, S, SN, ST, SI, umb):
    tw = unwrap2d(theta(W, umb), wv)
    tree = cKDTree(S); X = W[wv]
    d, i = tree.query(X, k=8)
    sd = np.full(X.shape[0], np.nan); kk = np.full(X.shape[0], np.nan); amb = np.zeros(X.shape[0], bool); foot = np.zeros(X.shape[0], bool)
    vec = X - S[i[:, 0]]; s0 = (vec * SN[i[:, 0]]).sum(1); lat = np.sqrt(np.maximum(d[:, 0] ** 2 - s0 ** 2, 0))
    foot = SI[i[:, 0]] & (lat < LAT) & (np.abs(s0) < MAXD)
    k0 = np.round((ST[i[:, 0]] - tw[wv]) / (2 * np.pi))
    # second turn nearby? query points of a different turn within OFF
    far = tree.query_ball_point(X, OFF)
    for j in np.nonzero(foot)[0]:
        ks = np.round((ST[far[j]] - tw[wv][j]) / (2 * np.pi)) if len(far[j]) else np.array([])
        if np.any(ks != k0[j]): amb[j] = True
    sd[foot] = s0[foot]; kk[foot] = k0[foot]
    G = lambda a, fill: (lambda o: (o.__setitem__(wv, a), o)[1])(np.full(wv.shape, fill, a.dtype))
    return G(sd, np.nan), G(kk, np.nan), G(foot, False), G(amb, False), tw
def labels(sd, kk, foot, amb, min_on=0.30):
    on = foot & ~amb & (np.abs(sd) < ON); off = foot & ~amb & (np.abs(sd) >= OFF)
    nf = foot.sum()
    if nf == 0 or on.sum() < min_on * nf: return None, None
    ks, cnt = np.unique(kk[on], return_counts=True); kstar = ks[np.argmax(cnt)]
    lab = np.full(sd.shape, -1, np.int8)
    lab[on & (kk == kstar)] = 0; lab[on & (kk != kstar)] = 1; lab[off] = 1
    return lab, kstar
if __name__ == '__main__':
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    umb = umb211(); S, SN, ST, SI = S_points('/tmp/w/seg211', umb)
    summ = {}
    for d in sorted(glob.glob('/tmp/ext/ag/meshes/w0[2-6]?')):
        name = os.path.basename(d); W, wv, _ = load(d)
        sd, kk, foot, amb, tw = truth_for(W, wv, S, SN, ST, SI, umb)
        if foot.sum() < 50: continue
        lab, kstar = labels(sd, kk, foot, amb)
        row = dict(foot=int(foot.sum()), amb=int(amb.sum()), on=int((foot & ~amb & (np.abs(sd) < ON)).sum()),
                   in_truth=lab is not None)
        if lab is not None:
            row.update(kstar=int(kstar), neg=int((lab == 0).sum()), pos=int((lab == 1).sum()),
                       pos_turn=int(((lab == 1) & (np.abs(sd) < ON)).sum()))
        summ[name] = row; print(name, row, flush=True)
        np.savez_compressed(os.path.join(out, name + '.npz'), sd=sd, kk=kk, foot=foot, amb=amb, tw=tw,
                            lab=lab if lab is not None else np.full(sd.shape, -1, np.int8))
    json.dump(summ, open(os.path.join(out, 'truth_summary.json'), 'w'), indent=1)
