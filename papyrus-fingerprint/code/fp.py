# Papyrus fingerprint, mesh-free: cut a cube from a fine scan, find the local sheet direction, flatten the sheets,
# and measure strand (fibre bundle) direction / spacing per depth, plus sheet thickness.
# Frame: t = across the sheets (normal), v = along the scroll axis (volume z), u = around the scroll (circumferential).
import os, sys, json, numpy as np
from scipy import ndimage as ndi
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('LEAD_CACHE', './fpwork/cache')
import zv
V = json.load(open(os.environ.get('FP_VOLS', './fpwork/fine_vols.json')))

def vol(scroll, level, i=0): return zv.Vol(f"{V[scroll][i]['path']}/{level}")
def window(scroll, i=0): return V[scroll][i]['win']

def to_f32(u8, win):
    """uint8 -> attenuation-like f32 using the catalogue window; 0 stays masked (nan)"""
    a = win[0] + u8.astype(np.float32) / 255 * (win[1] - win[0]); a[u8 == 0] = np.nan; return a

def st_normal(a, s1=1.5, s2=6.0):
    """structure tensor -> per-voxel unit normal (axis order of a) and coherence"""
    g = [ndi.gaussian_filter(a, s1, order=[int(i == d) for i in range(3)]) for d in range(3)]
    J = np.empty(a.shape + (3, 3), np.float32)
    for i in range(3):
        for j in range(i, 3):
            J[..., i, j] = J[..., j, i] = ndi.gaussian_filter(g[i] * g[j], s2)
    return J

def bin2(a):
    n = [d // 2 * 2 for d in a.shape]; return a[:n[0], :n[1], :n[2]].reshape(n[0] // 2, 2, n[1] // 2, 2, n[2] // 2, 2).mean((1, 3, 5))

def main_normal(J, sl):
    w, v = np.linalg.eigh(J[sl].reshape(-1, 3, 3).mean(0)); return v[:, -1], float((w[-1] - w[-2]) / (w[-1] + 1e-12))

def frame(n_zyx, rot=0.0):
    """u, v, t unit vectors (zyx). v = scroll axis (z) projected into the sheet, u = t x v."""
    t = n_zyx / np.linalg.norm(n_zyx); z = np.array([1.0, 0, 0]); v = z - (z @ t) * t
    if np.linalg.norm(v) < 0.2: v = np.array([0, 1.0, 0]) - t[1] * t
    v /= np.linalg.norm(v); u = np.cross(t, v)
    if rot:
        a = np.radians(rot); u, v = np.cos(a) * u + np.sin(a) * v, -np.sin(a) * u + np.cos(a) * v   # in-plane rotation (control)
    return u, v, t

def resample(a, c, u, v, t, nu, nv, nt, order=1):
    """Q[iu, iv, it] = a at c + (iu-nu/2) u + (iv-nv/2) v + (it-nt/2) t   (all zyx voxel units)"""
    iu, iv, it = np.meshgrid(np.arange(nu) - nu / 2, np.arange(nv) - nv / 2, np.arange(nt) - nt / 2, indexing='ij')
    p = c[:, None, None, None] + u[:, None, None, None] * iu + v[:, None, None, None] * iv + t[:, None, None, None] * it
    return ndi.map_coordinates(a, p, order=order, mode='constant', cval=np.nan).astype(np.float32)

def integrate(sx, sy, w):
    """least-squares height field from slopes (weighted smoothing first), zero mean"""
    nu, nv = sx.shape; fx = np.fft.fftfreq(nu)[:, None] * 2 * np.pi; fy = np.fft.fftfreq(nv)[None, :] * 2 * np.pi
    # mirror-extend to avoid periodic wrap
    def ext(a, sgn0, sgn1):
        b = np.concatenate([a, sgn0 * a[::-1]], 0); return np.concatenate([b, sgn1 * b[:, ::-1]], 1)
    SX = ext(sx, -1, 1); SY = ext(sy, 1, -1); n0, n1 = SX.shape
    kx = np.fft.fftfreq(n0)[:, None] * 2 * np.pi; ky = np.fft.fftfreq(n1)[None, :] * 2 * np.pi
    den = kx ** 2 + ky ** 2; den[0, 0] = 1
    H = (-1j * kx * np.fft.fft2(SX) - 1j * ky * np.fft.fft2(SY)) / den; H[0, 0] = 0
    return np.real(np.fft.ifft2(H))[:nu, :nv]

def flatten(Q, iters=3, s2=8.0):
    """Q[u,v,t] with sheets roughly perpendicular to t. Returns flattened Qf and the height field h(u,v) (same for all sheets)."""
    nu, nv, nt = Q.shape; h = np.zeros((nu, nv), np.float32); Qf = Q; tt = np.arange(nt, dtype=np.float32)
    uu, vv = np.meshgrid(np.arange(nu, dtype=np.float32), np.arange(nv, dtype=np.float32), indexing='ij')
    for _ in range(iters):
        a = bin2(np.nan_to_num(Qf, nan=float(np.nanmedian(Qf))))            # tensor on a 2x coarser grid (slopes are scale-free)
        J = st_normal(a, 1.0, s2 / 2); m = slice(a.shape[2] // 4, 3 * a.shape[2] // 4)
        # normal = top eigenvector; slope of sheets dh/du = -n_u/n_t. Use robust tensor averages over t: for a layered medium J_ut/J_tt = n_u/n_t
        Jtt = J[..., 2, 2][:, :, m].mean(2) + 1e-12; su = J[..., 0, 2][:, :, m].mean(2) / Jtt; sv = J[..., 1, 2][:, :, m].mean(2) / Jtt
        dh = 2 * integrate(-su, -sv, None); dh = ndi.zoom(dh, (nu / dh.shape[0], nv / dh.shape[1]), order=1); dh -= dh[nu // 2, nv // 2]; h = h + dh.astype(np.float32)
        Qf = ndi.map_coordinates(np.nan_to_num(Q, nan=-1), [np.repeat(uu[..., None], nt, 2), np.repeat(vv[..., None], nt, 2), tt[None, None, :] + h[..., None]], order=1, mode='constant', cval=-1)
        Qf[Qf < 0] = np.nan
    return Qf, h

def refine(Qf, blk=24, rng=4, sm=1.5):
    """residual per-block shift along t by cross-correlation with the mean profile; returns refined volume and shift map"""
    nu, nv, nt = Qf.shape; a = np.nan_to_num(Qf, nan=float(np.nanmedian(Qf))); ref = a.mean((0, 1)); ref = ref - ref.mean()
    gu = np.arange(blk // 2, nu, blk // 2); gv = np.arange(blk // 2, nv, blk // 2); S = np.zeros((len(gu), len(gv)), np.float32)
    for i, cu in enumerate(gu):
        for j, cv in enumerate(gv):
            p = a[max(cu - blk, 0):cu + blk, max(cv - blk, 0):cv + blk].mean((0, 1)); p = p - p.mean()
            cc = [np.sum(p[rng + s:nt - rng + s] * ref[rng:nt - rng]) for s in range(-rng, rng + 1)]; k = int(np.argmax(cc))
            if 0 < k < 2 * rng:
                d = cc[k - 1] - 2 * cc[k] + cc[k + 1]; S[i, j] = k - rng + (0.5 * (cc[k - 1] - cc[k + 1]) / d if d < 0 else 0)
            else: S[i, j] = k - rng
    S = ndi.gaussian_filter(ndi.median_filter(S, 3), sm)
    uu, vv = np.meshgrid(np.arange(nu, dtype=np.float32), np.arange(nv, dtype=np.float32), indexing='ij')
    s = ndi.map_coordinates(S, [(uu - blk / 2) / (blk / 2), (vv - blk / 2) / (blk / 2)], order=1, mode='nearest')
    tt = np.arange(nt, dtype=np.float32)
    out = ndi.map_coordinates(np.nan_to_num(Qf, nan=-1), [np.repeat(uu[..., None], nt, 2), np.repeat(vv[..., None], nt, 2), tt[None, None, :] + s[..., None]], order=1, mode='constant', cval=-1)
    out[out < 0] = np.nan
    return out, s

def patch(scroll, c0_zyx, level=2, N=360, nuv=300, nt=96, vi=0, rot=0.0):
    """c0 in level-0 voxels. Returns dict with flattened volume Qf[u,v,t] (f32 attenuation), frame, height, quality."""
    s = 2 ** level; c = np.array(c0_zyx) / s; lo = np.round(c - N / 2).astype(int); vl = vol(scroll, level, vi)
    raw = vl.read(lo, lo + N); a = to_f32(raw, window(scroll, vi)); fill = float(np.nanmedian(a)) if np.isfinite(a).any() else 0.0
    if (raw > 0).mean() < 0.7: return None
    af = bin2(np.nan_to_num(a, nan=fill)); J = st_normal(af, 1.0, 3.0); q = slice(N // 8, 3 * N // 8); n, coh = main_normal(J, (q, q, q)); del J, af
    u, v, t = frame(n, rot); cc = np.array([N / 2] * 3)
    Q = resample(a, cc, u, v, t, nuv, nuv, nt); Qf, h = flatten(Q); Qr, s1 = refine(Qf); Qr, s2 = refine(Qr, blk=16, rng=3)
    return dict(Q=Q, Qf=Qr, h=h + s1 + s2, u=u, v=v, t=t, coh=coh, lo=lo, level=level, vox=V[scroll][vi]['px'] * s)

def track(Qf, ds=4, win=3, half=14, air=None):
    """Follow the single sheet nearest the patch centre. Returns Qs[u,v,tau] (tau = -half..half around the sheet ridge),
    ridge height s(u,v) and a validity mask. Region-growing on a ds-times coarser grid."""
    import heapq
    nu, nv, nt = Qf.shape; fill = float(np.nanpercentile(Qf, 5)); a = np.nan_to_num(Qf, nan=fill)
    cu, cv = nu // ds, nv // ds; A = a[:cu * ds, :cv * ds].reshape(cu, ds, cv, ds, nt).mean((1, 3)); A = ndi.gaussian_filter(A, (1, 1, 1.2))
    lo, hi = np.percentile(A, 10), np.percentile(A, 90); thr = lo + 0.45 * (hi - lo)
    S = np.full((cu, cv), np.nan, np.float32); i0, j0 = cu // 2, cv // 2
    col = A[i0 - 1:i0 + 2, j0 - 1:j0 + 2].mean((0, 1)); pk = [k for k in range(2, nt - 2) if col[k] >= col[k - 1] and col[k] >= col[k + 1] and col[k] > thr]
    if not pk: return None
    k0 = min(pk, key=lambda k: abs(k - nt / 2)); S[i0, j0] = k0; heap = [(-A[i0, j0, k0], i0, j0)]; seen = np.zeros((cu, cv), bool); seen[i0, j0] = True
    while heap:
        _, i, j = heapq.heappop(heap)
        for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ii, jj = i + di, j + dj
            if not (0 <= ii < cu and 0 <= jj < cv) or seen[ii, jj]: continue
            seen[ii, jj] = True
            nb = S[max(ii - 1, 0):ii + 2, max(jj - 1, 0):jj + 2]; pred = np.nanmedian(nb); k = int(round(pred))
            a0, a1 = max(k - win, 1), min(k + win + 1, nt - 1)
            if a1 - a0 < 3: continue
            c = A[ii, jj, a0:a1]; m = int(np.argmax(c)) + a0
            if A[ii, jj, m] < thr or m in (a0, a1 - 1) and abs(m - k) == win and False: continue
            if A[ii, jj, m] < thr: continue
            S[ii, jj] = m; heapq.heappush(heap, (-A[ii, jj, m], ii, jj))
    ok = np.isfinite(S)
    if ok.mean() < 0.15: return None
    # fill + smooth, sub-voxel refine by centroid
    idx = ndi.distance_transform_edt(~ok, return_distances=False, return_indices=True); Sf = S[tuple(idx)]
    Sf = ndi.gaussian_filter(ndi.median_filter(Sf, 3), 1.0)
    uu, vv = np.meshgrid(np.arange(nu, dtype=np.float32), np.arange(nv, dtype=np.float32), indexing='ij'); g = [(uu - (ds - 1) / 2) / ds, (vv - (ds - 1) / 2) / ds]
    s = ndi.map_coordinates(Sf, g, order=1, mode='nearest'); valid = ndi.map_coordinates(ok.astype(np.float32), g, order=1, mode='nearest') > 0.99
    tau = np.arange(-half, half + 1, dtype=np.float32)
    Qs = ndi.map_coordinates(np.nan_to_num(Qf, nan=-1), [np.repeat(uu[..., None], len(tau), 2), np.repeat(vv[..., None], len(tau), 2), s[..., None] + tau[None, None, :]], order=1, mode='constant', cval=-1)
    Qs[Qs < 0] = np.nan; Qs[~valid] = np.nan
    return dict(Qs=Qs, s=s, valid=valid, tau=tau, air=float(lo), pap=float(hi))
