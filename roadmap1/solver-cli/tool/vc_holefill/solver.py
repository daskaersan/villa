"""Fill one hole of a tifxyz mesh with solver A (same arithmetic as the research driver run_hole6.py, variant A_harm)."""
import time
import numpy as np
from scipy import ndimage as ni
from . import core as g

TESTED = dict(max_cells=1961, max_unknowns=8.3e6)     # largest tested hole: disk r=25 cells (1961 cells, frame 291x291x97)


def auto_T(bbox_h, bbox_w):
    """frame half-height (vox) as in the tests: 64 for holes up to 25 cells across (r12 disks), else 96 (r25 disks)"""
    return 64.0 if max(bbox_h, bbox_w) <= 25 else 96.0


def frame_unknowns(hole_bbox, shape, T, pad=4, f=5, step=2.0):
    (y0, y1, x0, x1) = hole_bbox            # inclusive-exclusive cell bbox of the hole
    h = min(y1 + pad, shape[0]) - max(y0 - pad, 0); w = min(x1 + pad, shape[1]) - max(x0 - pad, 0)
    nt = int(round(2 * T / step)) + 1
    return ((h - 1) * f + 1) * ((w - 1) * f + 1) * nt


def solve_hole(P, known, hole, vct, vpred, T, lam=1e-6, method='A', lean=None, seed=0, min_ct_cover=0.5, legacy_frame=False):
    """P (H,W,3) float32 mesh, known (H,W) valid cells (hole cells excluded), hole (H,W) this hole's cells.
    Returns dict(status, cells (r, c) arrays, X (n,3) fill points (NaN where no surface), stats)."""
    t0 = time.time(); st = dict(T=T, method=method)
    fr = g.build_frame(P, known, hole, T=T, legacy=legacy_frame)
    sl = fr['sl']; f = fr['f']; step = fr['step']; tc = T / step
    S0c = fr['S0'][::f, ::f]; n0c = fr['n0'][::f, ::f]; ho = fr['ho']; kn = fr['kn']
    rr, cc = np.nonzero(ho); rr = rr + sl[0].start; cc = cc + sl[1].start
    st['frame'] = list(fr['pts'].shape[:3]); st['spacing'] = fr['spacing']

    def at_cells(tidx):
        tcell = tidx[::f, ::f]
        return S0c + ((tcell * step - T)[..., None]) * n0c

    if method == 'S0':
        X = S0c
    else:
        ct = g.sample_frame(fr, vct)
        valid = ct > 0; st['ct_cover'] = float(valid.mean())
        if st['ct_cover'] < min_ct_cover:
            return dict(status='skipped', reason='frame outside the CT volume (%.0f%% covered)' % (100 * st['ct_cover']),
                        cells=(rr, cc), X=None, stats=st)
        pred = g.sample_frame(fr, vpred) if vpred is not None else None
        fr['pts'] = None
        st['t_load'] = time.time() - t0
        gi = g.znorm(ct, valid) if pred is None else 0.5 * g.znorm(ct, valid) + 0.5 * g.znorm(pred)
        del ct, pred
        n, coh = g.structure_normals(gi, h=(fr['hstep'], fr['hstep'], step)); del gi
        if method == 'Ashuf':                    # control only: normals randomly permuted over the block
            rng = np.random.default_rng(seed)
            flat = n.reshape(-1, 3); n = flat[rng.permutation(len(flat))].reshape(n.shape)
        c = (coh ** 2).astype(np.float32); st['coh_med'] = float(np.median(coh)); del coh
        if lean is None: lean = n.shape[0] * n.shape[1] * n.shape[2] > 3e6
        np.random.seed(seed)                     # pyamg's setup draws from the global RNG
        w, s2 = (g.rgt_sparse_lean if lean else g.rgt_sparse)(n, c, h=(fr['hstep'], fr['hstep'], step), lam=lam)
        del n, c
        st.update({k: v for k, v in s2.items()}); st['lean'] = bool(lean)
        wr = w[::f, ::f, int(round(tc))]
        tgt = g.harmonic_fill(np.where(kn, wr, 0)[..., None], kn, kn | ho)[..., 0]
        tgt_full = ni.zoom(tgt, f, order=1)[:w.shape[0], :w.shape[1]]
        tgt_full = np.pad(tgt_full, [(0, w.shape[0] - tgt_full.shape[0]), (0, w.shape[1] - tgt_full.shape[1])], mode='edge')
        tid = g.level_crossing(w, tgt_full, tc)
        dw = np.diff(w, axis=2); st['mono'] = float((dw > 0).mean()); st['rim_level_sd'] = float(np.std(wr[kn])); del dw
        X = at_cells(tid)
        del w
    Xh = X[ho].astype(np.float64)
    st['sec'] = time.time() - t0
    return dict(status='filled', reason='', cells=(rr, cc), X=Xh, stats=st)
