"""Solver A core (relative-geologic-time least squares), copied from the research library gtlib_fast.py
(global-trace + tool-speedups, 2026-12-11/12; frozen in option 5 step 3, LOCK_STEP3.json) with only the parts solver A
uses. Function bodies are unchanged except: the volume reader lives in volume.py, the opt-in parallel SpMV hook is
removed. See README.md for what was tested.

Solver A: scalar field w(u,v,t) on a block around a hole whose gradient follows structure-tensor sheet normals of
(CT + surface prediction); sparse least squares solved with AMG-preconditioned CG. Level sets of a scalar cannot
cross, so all sheets in the block are fitted at once; the filled surface is the level set that matches the hole rim.
Frame: S0 = biharmonic interpolant of the rim over the hole box, upsampled x5, columns along the smoothed S0 normal.
Neither the solver nor the frame sees anything inside the hole except CT and the prediction."""
import os, numpy as np, tifffile
from scipy import ndimage as ni


# ---------------------------------------------------------------- tifxyz
def load_tifxyz(d):
    P = np.stack([tifffile.imread(f'{d}/{c}.tif') for c in 'xyz'], -1).astype(np.float32)
    return P, P[..., 0] != -1


def cell_normals(P, v):
    Pm = np.where(v[..., None], P, np.nan)
    du = np.full_like(Pm, np.nan); dv = np.full_like(Pm, np.nan)
    du[:, 1:-1] = Pm[:, 2:] - Pm[:, :-2]; dv[1:-1] = Pm[2:] - Pm[:-2]
    n = np.cross(du, dv); n /= np.linalg.norm(n, axis=-1, keepdims=True); return n


def harmonic_fill(P, known, region, iters=4000):
    """fill P on region cells (not known) by solving Laplace with known cells as Dirichlet data. P (H,W,C)."""
    Q = P.copy().astype(np.float64); unk = region & ~known
    # init with nearest known
    idx = ni.distance_transform_edt(~known, return_distances=False, return_indices=True)
    Q[unk] = Q[idx[0][unk], idx[1][unk]]
    from scipy.sparse import lil_matrix, csr_matrix
    from scipy.sparse.linalg import spsolve
    ids = -np.ones(unk.shape, np.int64); ys, xs = np.nonzero(unk); ids[ys, xs] = np.arange(len(ys))
    n = len(ys); rows = []; cols = []; vals = []; rhs = np.zeros((n, Q.shape[-1]))
    H, W = unk.shape
    for i, (y, x) in enumerate(zip(ys, xs)):
        deg = 0
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            yy, xx = y + dy, x + dx
            if not (0 <= yy < H and 0 <= xx < W): continue
            if unk[yy, xx]: rows.append(i); cols.append(ids[yy, xx]); vals.append(-1.0); deg += 1
            elif known[yy, xx]: rhs[i] += Q[yy, xx]; deg += 1
        rows.append(i); cols.append(i); vals.append(float(max(deg, 1)))
    from scipy.sparse import coo_matrix
    A = coo_matrix((vals, (rows, cols)), shape=(n, n)).tocsr()
    sol = spsolve(A, rhs)
    Q[ys, xs] = np.asarray(sol).reshape(n, -1)
    return Q.astype(np.float32)


def biharmonic_fill(P, known, region):
    import scipy.sparse as sp
    from scipy.sparse.linalg import spsolve
    H,W=known.shape; N=H*W; idx=np.arange(N).reshape(H,W)
    rows=[];cols=[];vals=[]
    for y in range(H):
        for x in range(W):
            nb=[(y+dy,x+dx) for dy,dx in ((1,0),(-1,0),(0,1),(0,-1)) if 0<=y+dy<H and 0<=x+dx<W]
            rows.append(idx[y,x]); cols.append(idx[y,x]); vals.append(-len(nb))
            for yy,xx in nb: rows.append(idx[y,x]); cols.append(idx[yy,xx]); vals.append(1.0)
    L=sp.csr_matrix((vals,(rows,cols)),shape=(N,N)); A=(L.T@L).tocsr()
    unk=(region&~known).ravel(); kn=known.ravel()
    Q=P.reshape(N,-1).astype(np.float64).copy()
    Auu=A[unk][:,unk]; Auk=A[unk][:,kn]
    Q[unk]=spsolve(Auu.tocsc(), -(Auk@Q[kn]))
    return Q.reshape(P.shape).astype(np.float32)


# ---------------------------------------------------------------- frame
def build_frame(P, known, hole, pad=4, f=5, step=2.0, T=48.0, legacy=False):
    """S0 = harmonic interpolant of the rim over the hole box; upsample cells by f (cell spacing 20 vox -> 2 vox);
    columns along the S0 normal, t in [-T, T] at `step` vox. Returns dict with frame points (Nu,Nv,Nt,3) xyz."""
    ys, xs = np.nonzero(hole); H, W = hole.shape
    m_ = known[:, 1:] & known[:, :-1]; spacing = float(np.median(np.linalg.norm(P[:, 1:] - P[:, :-1], axis=-1)[m_]))
    sl = (slice(max(ys.min() - pad, 0), min(ys.max() + pad + 1, H)), slice(max(xs.min() - pad, 0), min(xs.max() + pad + 1, W)))
    kn = known[sl]; ho = hole[sl]; region = kn | ho
    # vc-holefill fix (2026-12-14): other invalid cells inside the box (neighbouring holes, segment exterior) are free
    # unknowns of the biharmonic fill. The research code passed region = known | hole, which drops those cells from the
    # system, i.e. pins them at coordinate 0 and bends S0 badly near them. Never happened on punched test holes whose
    # box was fully valid (then this is the same call); it happens on real holes.
    S = biharmonic_fill(np.where(kn[..., None], P[sl], 0), kn, region if legacy else np.ones_like(kn))   # Amendment 1: biharmonic (keeps curvature)
    # cells outside known and hole (segment border) -> nearest region value
    if not region.all():
        idx = ni.distance_transform_edt(~region, return_distances=False, return_indices=True)
        S = S[idx[0], idx[1]]
    h, w = S.shape[:2]
    uu = np.arange((h - 1) * f + 1) / f; vv = np.arange((w - 1) * f + 1) / f
    U, V = np.meshgrid(uu, vv, indexing='ij')
    S0 = np.stack([ni.map_coordinates(S[..., c], [U, V], order=1) for c in range(3)], -1)
    # normal of S0 (smoothed)
    Su = np.gradient(S0, axis=0); Sv = np.gradient(S0, axis=1)
    n0 = np.cross(Su, Sv); n0 = ni.gaussian_filter(n0, (f / 2, f / 2, 0)); n0 /= np.linalg.norm(n0, axis=-1, keepdims=True)
    # make normal sign agree with the trace normal convention
    tn = cell_normals(P, known)[sl]; ok = np.isfinite(tn).all(-1) & kn
    if ok.any():
        s = np.sign(np.nansum(tn[ok] * n0[::f, ::f][ok], -1).sum())
        if s < 0: n0 = -n0
    tt = np.arange(-T, T + 1e-6, step)
    pts = S0[:, :, None, :] + tt[None, None, :, None] * n0[:, :, None, :]
    return dict(sl=sl, S=S, S0=S0, n0=n0, t=tt, pts=pts.astype(np.float32), f=f, step=step, kn=kn, ho=ho, hstep=spacing / f, spacing=spacing)


def sample_frame(fr, vol, release=True):
    pts = fr['pts']; out = np.zeros(pts.shape[:3], np.float32)
    # chunk over u to keep the dense block small
    nu = pts.shape[0]; b = max(1, nu // 4)
    for i in range(0, nu, b):
        out[i:i + b] = vol.sample(pts[i:i + b])
    if release:      # fast path: drop the in-RAM chunk cache (up to 400 x 2 MB per volume in the reference, held for
        if hasattr(vol, 'release'):   # the whole run); chunks stay in the on-disk cache. Sampled values are unchanged.
            vol.release()
        else:
            with vol.lock:
                vol.mem.clear()
        _trim()
    return out


def _trim():
    """return freed heap pages to the OS (glibc keeps freed 2 MB chunk buffers in the heap otherwise)"""
    try:
        import ctypes; ctypes.CDLL('libc.so.6').malloc_trim(0)
    except Exception:
        pass


# ---------------------------------------------------------------- normals (structure tensor in frame index space)
def structure_normals(g, sg=1.0, st=3.0, h=(1.0, 1.0, 1.0), chunk=1 << 18):
    """g (Nu,Nv,Nt) float on a grid with physical spacing h (vox). sg, st in physical vox / h[2] units of t samples
    (sigma per axis scaled so smoothing is isotropic in physical space). Returns unit normal (physical) and coherence.
    Fast path: same filters/eigh, temporaries released early and eigh done in chunks (per-matrix LAPACK call, so the
    values are identical) -> lower peak memory."""
    hs = np.array(h, float) / h[2]
    gs = ni.gaussian_filter(g, sg / hs)
    G = np.gradient(gs, *hs); del gs
    J = np.empty(g.shape + (3, 3), np.float32)
    for a in range(3):
        for b in range(a, 3):
            t = ni.gaussian_filter(G[a] * G[b], st / hs); J[..., a, b] = t; J[..., b, a] = t; del t
    del G
    Jf = J.reshape(-1, 3, 3); N = Jf.shape[0]
    n = np.empty((N, 3), np.float32); coh = np.empty(N, np.float32)
    for i in range(0, N, chunk):
        w, e = np.linalg.eigh(Jf[i:i + chunk])
        n[i:i + chunk] = e[..., :, 2].astype(np.float32)
        coh[i:i + chunk] = ((w[..., 2] - w[..., 1]) / (w[..., 2] + w[..., 1] + 1e-9)).astype(np.float32)
        del w, e
    del J, Jf
    return n.reshape(g.shape + (3,)), np.clip(coh.reshape(g.shape), 0, 1)


def znorm(a, valid=None):
    m = a if valid is None else a[valid]
    lo, hi = np.percentile(m, 1), np.percentile(m, 99)
    return np.clip((a - lo) / (hi - lo + 1e-6), 0, 1).astype(np.float32)


def level_crossing(w, target, t_index0):
    """per column: index position t where w(t)=target nearest to t_index0 (linear interp). NaN if none.
    w (Nu,Nv,Nt), target (Nu,Nv) or scalar."""
    target = np.broadcast_to(np.asarray(target, np.float32), w.shape[:2])
    d = w - target[..., None]
    s = np.sign(d); cross = (s[..., :-1] * s[..., 1:] <= 0) & (s[..., :-1] != s[..., 1:]) | (d[..., :-1] == 0)
    k = np.arange(w.shape[2] - 1)
    a = d[..., :-1]; b = d[..., 1:]
    frac = np.where(np.abs(a - b) > 1e-9, a / (a - b + 1e-12), 0.0)
    pos = k[None, None, :] + frac
    dist = np.where(cross, np.abs(pos - t_index0), np.inf)
    j = dist.argmin(-1)
    best = np.take_along_axis(pos, j[..., None], -1)[..., 0]
    best[~np.isfinite(dist.min(-1))] = np.nan
    return best


def _offsets(sh):
    e = np.array([sh[1] * sh[2], sh[2], 1], np.int64); E = np.eye(3, dtype=np.int64)
    offs = {(0, 0, 0)}
    for a in range(3):
        for b in range(3):
            offs.add(tuple(E[b])); offs.add(tuple(-E[a])); offs.add(tuple(E[b] - E[a]))
    return sorted(offs, key=lambda o: int(np.dot(o, e))), e


def assemble_exact(n, c, h=(1.0, 1.0, 1.0), lam=1e-3, lean=False, chunk=1 << 20):
    """Matrix A (CSR) and rhs b of solver A, BIT-IDENTICAL to the ones built inside the reference rgt_sparse
    (lean=False: products of sparse difference operators) or rgt_sparse_lean (lean=True: pair-by-pair COO).
    Works on the 13-point stencil directly: each stencil coefficient is accumulated per (a,b) pair in the same
    floating-point order as scipy's SpGEMM / csc_matvec / csr add (resp. np.add.at) in the reference, then one
    compaction to CSR (exact zeros dropped, columns sorted). No large sparse temporaries."""
    sh = tuple(int(s) for s in n.shape[:3]); N = int(np.prod(sh))
    offs, e = _offsets(sh); kidx = {o: k for k, o in enumerate(offs)}; K = len(offs)
    nn = n.reshape(N, 3).astype(np.float64); cc = c.ravel().astype(np.float64)
    acc = np.zeros(sh + (K,), np.float64)
    k0 = kidx[(0, 0, 0)]; acc[..., k0] = lam * 1.0
    bvec = np.zeros(N); b3 = bvec.reshape(sh)
    E = np.eye(3, dtype=np.int64)
    for a_ in range(3):
        for b_ in range(3):
            m = cc * ((1.0 if a_ == b_ else 0.0) - nn[:, a_] * nn[:, b_])
            M3 = m.reshape(sh)
            X = [slice(None)] * 3; X[a_] = slice(0, sh[a_] - 1); X[b_] = slice(0, sh[b_] - 1); X = tuple(X)
            Xa = list(X); Xa[a_] = slice(1, sh[a_]); Xa = tuple(Xa)          # rows x + e_a
            Mx = M3[X]
            if not lean:      # reference: (D_a^T diag(m)) D_b ; entry = D_b * (m * D_a)
                s = 1.0 / h[a_]; sneg = -1.0 / h[a_]; t = 1.0 / h[b_]; tneg = -1.0 / h[b_]
                Lneg = Mx * sneg; Lpos = Mx * s
                T1 = tneg * Lneg; T2 = t * Lneg; T3 = tneg * Lpos; T4 = t * Lpos
                del Lneg, Lpos
            else:             # reference lean: +-m/(h_a h_b)
                T1 = Mx / (h[a_] * h[b_]); T4 = T1; T2 = -T1; T3 = T2
            if a_ == b_:      # diagonal gets two terms inside this pair (commutative 2-term sum), then one add
                Pd = np.zeros(sh); Pd[X] = T1; Pd[Xa] += T4
                acc[..., k0] += Pd; del Pd
            else:
                acc[X + (k0,)] += T1
                acc[Xa + (kidx[tuple(E[b_] - E[a_])],)] += T4
            acc[X + (kidx[tuple(E[b_])],)] += T2
            acc[Xa + (kidx[tuple(-E[a_])],)] += T3
            del T1, T2, T3, T4, Mx
            if b_ == 2:       # rhs
                Xv = [slice(None)] * 3; Xv[a_] = slice(0, sh[a_] - 1); Xv = tuple(Xv)
                Xs = [slice(None)] * 3; Xs[a_] = slice(1, sh[a_]); Xs = tuple(Xs)
                if not lean:  # bvec -= D_a^T m  (csc_matvec: y[i] = s m[i-e_a] + (-s) m[i])
                    y = np.zeros(sh); y[Xv] = (-1.0 / h[a_]) * M3[Xv]; y[Xs] += (1.0 / h[a_]) * M3[Xv]
                    bvec -= y.ravel(); del y
                else:         # np.add.at(b, x+e_a, -m/h); np.add.at(b, x, m/h)
                    v_ = M3[Xv] / h[a_]; b3[Xs] += -v_; b3[Xv] += v_; del v_
            del m, M3
    # compaction to CSR (columns sorted by offset == sorted column index), dropping exact zeros like scipy does
    lin = np.array([int(np.dot(o, e)) for o in offs], np.int64)
    acc = acc.reshape(N, K)
    cnt = np.count_nonzero(acc, axis=1)
    nnz = int(cnt.sum())
    idt = np.int32 if max(nnz, N) < 2 ** 31 - 1 else np.int64
    indptr = np.zeros(N + 1, idt); np.cumsum(cnt, out=indptr[1:]); del cnt
    flat = acc.reshape(-1)              # in-place compaction (write pointer never passes read pointer)
    indices = np.empty(nnz, idt); w = 0
    for r0 in range(0, N, chunk):
        r1 = min(r0 + chunk, N); blk = acc[r0:r1]; nz = blk != 0
        vals = blk[nz]; cols = (np.arange(r0, r1, dtype=np.int64)[:, None] + lin[None, :])[nz]
        k = len(vals); flat[w:w + k] = vals; indices[w:w + k] = cols; w += k
        del blk, nz, vals, cols
    data = flat[:nnz]
    import scipy.sparse as sp
    A = sp.csr_matrix((data, indices, indptr), shape=(N, N))
    A.has_sorted_indices = True
    return A, bvec


def amg_cg_exact(ml, b, tol, maxiter, residuals=None, x0=None):
    """Same iterates as ml.solve(b, tol=tol, maxiter=maxiter, accel='cg', residuals=residuals) (pyamg 5.x), minus
    the two wasted fine-level residual products + norms that MultilevelSolver.solve(maxiter=1) spends inside every
    preconditioner application (their values are never used). The V-cycle itself is pyamg's own __solve."""
    from pyamg import krylov
    from scipy.sparse.linalg import LinearOperator
    A0 = ml.levels[0].A
    vcycle = ml._MultilevelSolver__solve
    nlev = len(ml.levels)
    def mv(r):
        r = np.ravel(np.asarray(r, dtype=np.result_type(r.dtype, A0.dtype)))
        if nlev == 1:
            return ml.coarse_solver(A0, r)
        x = np.zeros_like(r)
        vcycle(0, x, r, 'V', 1)
        return x
    M = LinearOperator(A0.shape, matvec=mv, dtype=A0.dtype)
    x, info = krylov.cg(A0, b, x0=x0, tol=tol, maxiter=maxiter, M=M, callback=None, residuals=residuals)
    return x


def _amg_solve(A, bvec, sh, h, tol, maxiter, extra=None, sa_kwargs=None, solve_kwargs=None, ml=None, x0=None,
               precond='exact', sa='lean'):
    import pyamg
    if ml is None:
        if sa == 'lean' and not sa_kwargs:     # exact, memory-lean fine level (same hierarchy bit for bit)
            ml = sa_setup_lean(A)
        else:
            ml = pyamg.smoothed_aggregation_solver(A, symmetry='symmetric', max_coarse=500, **(sa_kwargs or {}))
    resid = []
    if precond == 'exact' and not solve_kwargs:
        phi = amg_cg_exact(ml, bvec, tol, maxiter, residuals=resid, x0=x0)
    else:                                   # reference call (pyamg's own solve), optionally with changed settings
        kw = dict(tol=tol, maxiter=maxiter, accel='cg', residuals=resid); kw.update(solve_kwargs or {})
        if x0 is not None: kw['x0'] = x0
        phi = ml.solve(bvec, **kw)
    w = (np.arange(sh[2]) * h[2])[None, None, :] + phi.reshape(sh)
    st = dict(amg_iters=len(resid), amg_res=float(resid[-1] / resid[0]) if resid else None, levels=len(ml.levels))
    if extra: st.update(extra)
    return (w / h[2]).astype(np.float32), st, ml


def rgt_sparse(n, c, h=(1.0, 1.0, 1.0), lam=1e-3, tol=1e-6, maxiter=200, return_ml=False, **opt):
    """Same energy, matrix (bit-identical), solver and tolerance as the reference rgt_sparse; fast stencil assembly."""
    sh = n.shape[:3]
    A, bvec = assemble_exact(n, c, h=h, lam=lam, lean=False)
    w, st, ml = _amg_solve(A, bvec, sh, h, tol, maxiter, **opt)
    return (w, st, ml) if return_ml else (w, st)


def rgt_sparse_lean(n, c, h=(1.0, 1.0, 1.0), lam=1e-3, tol=1e-6, maxiter=200, return_ml=False, **opt):
    """Same matrix (bit-identical) and solver as the reference rgt_sparse_lean (deviation 8 arithmetic)."""
    sh = n.shape[:3]
    A, bvec = assemble_exact(n, c, h=h, lam=lam, lean=True)
    w, st, ml = _amg_solve(A, bvec, sh, h, tol, maxiter, extra=dict(lean=True), **opt)
    return (w, st, ml) if return_ml else (w, st)


# ---------------------------------------------------------------- exact, memory-lean pyamg SA setup (phase 2)
# pyamg.smoothed_aggregation_solver(A, symmetry='symmetric', max_coarse=500) with default options builds, on the
# fine level, the strength matrix C (a full copy of A, plus an abs() temporary and a scaled copy), D^-1 A (another
# full copy, plus a scaled copy), and estimates rho(D^-1 A) with 15-step Arnoldi that keeps 16 N-vectors, the previous
# restart's 16 vectors and a 15-column hstack copy alive at once. For a 9.6 mm hole (N = 8.2M, nnz = 107M) that is
# > 5 GB on top of A. sa_setup_lean() runs pyamg's own smoothed_aggregation_solver, with the fine-level
# _extend_hierarchy step replaced by the same arithmetic in less memory:
#   * strength 'symmetric' with theta = 0 keeps every entry of a finite A (amg_core: |a_ij|^2 >= 0 * |a_ii a_jj|), and
#     standard_aggregation reads only C's sparsity pattern -> aggregate on A's pattern, no C (checked: finite A, theta 0)
#   * D^-1 A = scale_rows(A, D_inv) values in a new data array that shares A's index arrays (no index copies)
#   * rho(D^-1 A) with pyamg's own _approximate_eigenvalues; the previous restart's Krylov basis is freed before the
#     next restart and the Ritz-vector product np.dot(hstack(V), e) is done in row blocks (no 15-column copy)
#   * the omega/rho scaling in place (same products as (omega/rho) * D_inv_S)
# Coarse levels (small, BSR) use pyamg's own _extend_hierarchy. Same global np.random draws in the same order.
def _hstack_dot_blocked(V, e, block=1 << 16):
    """np.dot(np.hstack(V), e) computed in row blocks (same BLAS gemv per row; checked bit-identical)"""
    N = V[0].shape[0]
    out = np.empty((N, e.shape[1]), np.result_type(V[0].dtype, e.dtype))
    for i in range(0, N, block):
        out[i:i + block] = np.dot(np.hstack([v[i:i + block] for v in V]), e)
    return out


def _spectral_radius_lean(Aop, tol=0.01, maxiter=15, restart=5, blocked=True):
    """pyamg.util.linalg.approximate_spectral_radius (pyamg 5.4, initial_guess=None, return_vector=False), same draws and
    arithmetic; the previous restart's Krylov basis is released before the next restart"""
    from pyamg.util.linalg import _approximate_eigenvalues
    from warnings import warn
    symmetric = False
    v0 = np.random.rand(Aop.shape[1], 1)
    if Aop.dtype == complex:
        v0 = v0 + 1.0j * np.random.rand(Aop.shape[1], 1)
    for j in range(restart + 1):
        evect, ev, H, V, breakdown_flag = _approximate_eigenvalues(Aop, maxiter, symmetric, initial_guess=v0)
        nvecs = ev.shape[0]
        max_index = np.abs(ev).argmax()
        error = H[nvecs, nvecs - 1] * evect[-1, max_index]
        e = evect[:, max_index].reshape(-1, 1)
        v0 = _hstack_dot_blocked(V[:-1], e) if blocked else np.dot(np.hstack(V[:-1]), e)
        del V
        if np.abs(error) / np.abs(ev[max_index]) < tol:
            break
        if breakdown_flag:
            warn(f'Breakdown occurred in step {j}')
            break
    return np.abs(ev[max_index])


def _extend_hierarchy_lean(levels, strength, aggregate, smooth, improve_candidates, diagonal_dominance=False, keep=True):
    import pyamg.aggregation.aggregation as AG
    from scipy.sparse import csr_array
    from scipy.sparse._sparsetools import csr_scale_rows
    from pyamg.util.utils import get_diagonal
    def unpack_arg(v):
        return (v[0], v[1]) if isinstance(v, tuple) else (v, {})
    A = levels[-1].A; B = levels[-1].B
    sfn, skw = unpack_arg(strength[len(levels) - 1]); afn, akw = unpack_arg(aggregate[len(levels) - 1])
    mfn, mkw = unpack_arg(smooth[len(levels) - 1])
    ok = (len(levels) == 1 and A.format == 'csr' and getattr(A, 'symmetry', None) == 'symmetric' and not keep
          and not diagonal_dominance and sfn == 'symmetric' and set(skw) <= {'theta'} and skw.get('theta', 0) == 0
          and afn == 'standard' and not akw and mfn == 'jacobi' and set(mkw) <= {'omega'}
          and A.dtype == np.float64 and bool(np.isfinite(A.data).all()))
    if not ok:
        return _SA_ORIG_EXTEND(levels, strength, aggregate, smooth, improve_candidates, diagonal_dominance, keep)
    ck = _SA_CHECKPOINT or (lambda name: None)
    # strength + aggregation: C has exactly A's pattern (theta 0, finite A); standard_aggregation reads only the pattern
    AggOp, Cnodes = AG.standard_aggregation(csr_array((A.data, A.indices, A.indptr), shape=A.shape)); ck('aggregation')
    fn, kwargs = unpack_arg(improve_candidates[len(levels) - 1])
    if fn is not None:
        b = np.zeros((A.shape[0], 1), dtype=A.dtype)
        B = AG.relaxation_as_linear_operator((fn, kwargs), A, b) @ B
        levels[-1].B = B
        del b
    T, B = AG.fit_candidates(AggOp, B)
    del AggOp; ck('improve+fit')
    # jacobi_prolongation_smoother(A, T, C, B, omega) with weighting 'diagonal', degree 1, no filter
    omega = mkw.get('omega', 4.0 / 3.0)
    D_inv = get_diagonal(A, inv=True)
    data = A.data.copy()          # = scale_rows(A, D_inv, copy=True), sharing A's index arrays
    csr_scale_rows(A.shape[0], A.shape[1], A.indptr, A.indices, data, np.asarray(D_inv, dtype=A.dtype))
    D_inv_S = csr_array((data, A.indices, A.indptr), shape=A.shape); ck('D_inv_S')
    rho = _spectral_radius_lean(D_inv_S); ck('rho')
    D_inv_S.data *= (omega / rho)  # = (omega/rho) * D_inv_S (same products, no copy)
    P = T - (D_inv_S @ T); ck('P')
    del D_inv_S, data, T
    R = P.T
    levels[-1].P = P
    levels[-1].R = R
    levels.append(AG.MultilevelSolver.Level())
    A = R @ A @ P; ck('galerkin')
    A.symmetry = 'symmetric'
    levels[-1].A = A
    levels[-1].B = B


def _env_checkpoint(name):
    import sys
    v = {l.split(':')[0]: int(l.split()[1]) / 2 ** 20 for l in open('/proc/self/status') if l.startswith(('VmHWM:', 'VmRSS:'))}
    print('[sa_setup_lean] %-12s RSS %.3f GB (process peak so far %.3f GB)' % (name, v['VmRSS'], v['VmHWM']), file=sys.stderr, flush=True)
_SA_CHECKPOINT = _env_checkpoint if os.environ.get('GT_SA_DEBUG') else None   # optional callable(name): memory profile
_SA_ORIG_EXTEND = None
def sa_setup_lean(A, **kw):
    """pyamg.smoothed_aggregation_solver(A, symmetry='symmetric', max_coarse=500, **kw) with the lean fine level"""
    global _SA_ORIG_EXTEND
    import pyamg, pyamg.aggregation.aggregation as AG
    if _SA_ORIG_EXTEND is None: _SA_ORIG_EXTEND = AG._extend_hierarchy
    AG._extend_hierarchy = _extend_hierarchy_lean
    try:
        return pyamg.smoothed_aggregation_solver(A, symmetry='symmetric', max_coarse=500, **kw)
    finally:
        AG._extend_hierarchy = _SA_ORIG_EXTEND

