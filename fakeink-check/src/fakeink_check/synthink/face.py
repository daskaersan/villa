"""synthink.face: find the papyrus->air face of the sheet in a surface volume (layers, H, W), per pixel.
Layer axis convention: papyrus at low layer index, air beyond the face at high index (flip the stack first otherwise)."""
import numpy as np
from scipy.ndimage import gaussian_filter, gaussian_filter1d

def find_face(v, lo=40, hi=90, coarse=(2.0, 12, 12), fine=(0.8, 2, 2), win=8):
    """-> face (H,W) float layer position of the steepest papyrus->air drop, strength (H,W) gray drop across the face.
    Two passes: a heavily smoothed volume picks which transition, a lightly smoothed one localises it (parabolic sub-layer fit)."""
    v = v.astype(np.float32)
    gc = np.diff(gaussian_filter(v[lo:hi + 1], coarse), axis=0); fc = gc.argmin(0)              # index k: drop between lo+k and lo+k+1
    gf = np.diff(gaussian_filter(v[lo:hi + 1], fine), axis=0); K = gf.shape[0]
    kk = np.arange(K)[:, None, None]; gm = np.where(np.abs(kk - fc[None]) <= win, gf, np.inf); k = gm.argmin(0)
    H, W = k.shape; iy, ix = np.mgrid[:H, :W]; g0 = gf[k, iy, ix]; gl = gf[(k - 1).clip(0), iy, ix]; gr = gf[(k + 1).clip(max=K - 1), iy, ix]
    den = gl - 2 * g0 + gr; sub = np.where(np.abs(den) > 1e-6, 0.5 * (gl - gr) / den, 0).clip(-0.5, 0.5)
    face = lo + k + 0.5 + sub
    vs = gaussian_filter1d(v, 1.0, axis=0); L = v.shape[0]; fi = np.round(face).astype(int)
    strength = vs[(fi - 6).clip(0, L - 1), iy, ix] - vs[(fi + 6).clip(0, L - 1), iy, ix]
    return face.astype(np.float32), strength.astype(np.float32)

def aligned(v, face, rel):
    """sample v at face + rel (linear interpolation along layers) -> (len(rel), H, W) float32"""
    L, H, W = v.shape; iy, ix = np.mgrid[:H, :W]; out = np.empty((len(rel), H, W), np.float32)
    for j, r in enumerate(rel):
        z = (face + r).clip(0, L - 1.001); z0 = np.floor(z).astype(int); f = z - z0
        out[j] = (1 - f) * v[z0, iy, ix] + f * v[z0 + 1, iy, ix]
    return out
