"""S1 wrap-hop score (round 2, frozen in PREREG_v2.md).
pr_contrast(cell) = max of the m7 surface prediction within +-3 vx of the cell along the smoothed winding normal
                    minus its mean over +-40 vx (profile from f3.profiles).
S1(cell) = - mean of pr_contrast over cells within 25 grid cells whose F1 drift level is within 4 vx of the cell's
           (features.bilateral_mean, step 2). High S1 = the stretch this cell belongs to sits poorly on papyrus."""
import sys, os, numpy as np; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from features import bilateral_mean
def pr_contrast(Pp):
    T = (Pp.shape[-1] - 1) // 2
    return np.nanmax(Pp[..., T - 3:T + 4], -1) - np.nanmean(Pp, -1)
def s1(v, F1, Pp):
    pc = pr_contrast(Pp); m, _ = bilateral_mean(pc, F1, v, r=25, tol=4.0, step=2)
    out = -m; out[~v | ~np.isfinite(F1)] = np.nan; return out
