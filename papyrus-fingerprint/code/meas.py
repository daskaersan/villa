# Measurements on a tracked, flattened sheet Qs[u,v,tau]: strand orientation / spacing per depth, sheet thickness.
import numpy as np
from scipy import ndimage as ndi
TH = np.arange(0, 180, 5)                       # wave-vector angle bins, deg from +u (circumferential) towards +v (axis)
PER = np.geomspace(60, 900, 28)                 # period bin edges, um

def spectrum(img, valid, vox, hp_um=300.0):
    """orientation x period power of fractional contrast. Returns P[len(TH), len(PER)-1] (power per bin mean), or None."""
    if valid.mean() < 0.5: return None
    m = valid & np.isfinite(img); a = np.where(m, img, 0).astype(np.float32); s = hp_um / vox
    w = ndi.gaussian_filter(m.astype(np.float32), s) + 1e-6; bg = ndi.gaussian_filter(a, s) / w
    c = np.where(m, (a - bg) / np.maximum(bg, 1e-6), 0); n0, n1 = c.shape
    c = c * np.hanning(n0)[:, None] * np.hanning(n1)[None, :]; c -= c.mean()
    F = np.abs(np.fft.fft2(c)) ** 2 / (m.sum() + 1); fu = np.fft.fftfreq(n0, vox)[:, None]; fv = np.fft.fftfreq(n1, vox)[None, :]
    f = np.hypot(fu, fv); th = np.degrees(np.arctan2(fv + 0 * fu, fu + 0 * fv)) % 180
    with np.errstate(divide='ignore'): per = np.where(f > 0, 1 / f, np.inf)
    ti = (np.round(th / 5).astype(int)) % len(TH); pi = np.digitize(per, PER) - 1; ok = (pi >= 0) & (pi < len(PER) - 1)
    P = np.zeros((len(TH), len(PER) - 1)); C = np.zeros_like(P); np.add.at(P, (ti[ok], pi[ok]), F[ok]); np.add.at(C, (ti[ok], pi[ok]), 1)
    return P / np.maximum(C, 1)

def orient(P, pband=(90, 500)):
    """orientation profile in the strand band, its peak angle (wave-vector), anisotropy = peak/median, and strand period at the peak"""
    pc = np.sqrt(PER[:-1] * PER[1:]); b = (pc >= pband[0]) & (pc <= pband[1]); o = P[:, b].mean(1); os_ = ndi.uniform_filter1d(o, 3, mode='wrap')
    k = int(np.argmax(os_)); med = np.median(os_) + 1e-30
    idx = [(k - 1) % len(TH), k, (k + 1) % len(TH)]; iso = np.median(P, 0) + 1e-30; ratio = P[idx].mean(0) / iso   # stripe power vs isotropic background per period
    r = np.where(b, ratio, 0); kp = int(np.argmax(r))
    return dict(o=o, theta=float(TH[k]), aniso=float(os_[k] / med), period=float(pc[kp]), period_ratio=float(r[kp]), ratio=ratio)

def thickness(Qs, tau, vox, air, pap):
    """FWHM of the median profile across the sheet, um, and the peak attenuation; half level between local air and the peak"""
    p = np.nanmedian(Qs, (0, 1)); k = int(np.nanargmax(p[len(p) // 2 - 3:len(p) // 2 + 4])) + len(p) // 2 - 3; half = (p[k] + air) / 2
    def cross(rng):
        prev = k
        for j in rng:
            if p[j] < half: return prev + (p[prev] - half) / (p[prev] - p[j] + 1e-9) * (j - prev)
            prev = j
        return np.nan
    a = cross(range(k - 1, -1, -1)); b = cross(range(k + 1, len(p))); return dict(fwhm_um=float((b - a) * vox), peak=float(p[k]), k=k, profile=p.tolist())

def measure(Qs, valid, tau, vox, air, pap):
    th = thickness(Qs, tau, vox, air, pap); layers = []
    for i, t in enumerate(tau):
        P = spectrum(Qs[:, :, i], valid, vox)
        if P is None: return None
        o = orient(P); layers.append(dict(tau=float(t), theta=o['theta'], aniso=o['aniso'], period=o['period'], period_ratio=o['period_ratio'], o=o['o'].tolist(), ratio=o['ratio'].tolist(), level=float(np.nanmean(Qs[:, :, i]))))
    return dict(thickness=th, layers=layers)

# ---- v2: perpendicular strand pair, depth of each set, strand counting ----
from scipy.signal import find_peaks
def strands(img, valid, vox, theta, along_um=200.0, prom=3.0, sig=None):
    """Count ridge lines whose wave-vector angle is theta (deg). Returns per-mm line density, median spacing, median width (um), contrast."""
    n = img.shape[0]; c = (n - 1) / 2; L = int(n * 0.7); p, q = np.meshgrid(np.arange(L) - L / 2, np.arange(L) - L / 2, indexing='ij'); th = np.radians(theta)
    cu = c + p * np.cos(th) - q * np.sin(th); cv = c + p * np.sin(th) + q * np.cos(th)
    m = valid & np.isfinite(img); a = np.where(m, img, np.nan); med = np.nanmedian(a); a = np.nan_to_num(a, nan=med)
    R = ndi.map_coordinates(a, [cu, cv], order=1, mode='nearest'); M = ndi.map_coordinates(m.astype(np.float32), [cu, cv], order=1, mode='constant') > 0.99
    if M.mean() < 0.5: return None
    R = R / med - 1; R = R - ndi.gaussian_filter(R, 150.0 / vox)                 # fractional contrast, remove scales > ~150 um
    S = ndi.gaussian_filter(R, (1.0, along_um / vox))                            # smooth along the strands
    mad = float(1.4826 * np.median(np.abs(S[M] - np.median(S[M]))))
    if sig is None: return dict(mad=mad)
    sp = []; wd = []; cnt = 0; length = 0.0; amp = []
    for j in range(L // 8, L - L // 8, max(1, int(along_um / vox))):
        y = S[:, j]; ok = M[:, j]
        if ok.mean() < 0.8: continue
        pk, pr = find_peaks(y, prominence=prom * sig, width=1)
        cnt += len(pk); length += L * vox / 1000; amp += list(pr['prominences'])
        if len(pk) > 1: sp += list(np.diff(pk) * vox)
        wd += list(pr['widths'] * vox)
    if length == 0: return None
    return dict(per_mm=cnt / length, spacing_um=float(np.median(sp)) if sp else None, width_um=float(np.median(wd)) if wd else None, contrast=float(np.median(amp)) if amp else None, rms=float(S[M].std()), mad=mad)

def measure2(Qs, valid, tau, vox, air, pap):
    th = thickness(Qs, tau, vox, air, pap); p = np.array(th['profile']); half = (th['peak'] + air) / 2; ins = p > half
    O = []
    for i in range(len(tau)):
        P = spectrum(Qs[:, :, i], valid, vox)
        if P is None: return None
        pc = np.sqrt(PER[:-1] * PER[1:]); O.append(P[:, (pc >= 60) & (pc <= 500)].mean(1))
    O = np.array(O); On = O / (np.median(O, 1, keepdims=True) + 1e-30)                 # [tau, theta], 1 = isotropic
    nth = len(TH); h = nth // 2; pair = (On[ins][:, :h] + On[ins][:, h:]).mean(0) / 2; pair = ndi.uniform_filter1d(pair, 3, mode='wrap'); k = int(np.argmax(pair)); th0 = float(TH[k])
    def prof(kk): return On[:, [(kk - 1) % nth, kk, (kk + 1) % nth]].mean(1)
    a, b = prof(k), prof(k + h)                                                         # wave-vector th0 and th0+90
    def centroid(x):
        w = np.clip(x - 1, 0, None) * ins; return float((w * tau).sum() / w.sum()) if w.sum() > 0 else None
    img = np.nanmean(Qs[:, :, ins], 2)
    n1 = strands(img, valid, vox, th0 + 45); n2 = strands(img, valid, vox, th0 + 135)
    if n1 is None or n2 is None: return None
    sig = (n1['mad'] + n2['mad']) / 2                                                   # noise level from the two diagonal directions (no strands expected)
    res = dict(thickness=th, theta0=th0, pair_strength=float(pair[k]), pair_null=float(np.median(pair)), set_a=dict(theta=th0, depth=centroid(a), strength=float(a[ins].mean()), prof=a.tolist(), **(strands(img, valid, vox, th0, sig=sig) or {})),
               set_b=dict(theta=th0 + 90, depth=centroid(b), strength=float(b[ins].mean()), prof=b.tolist(), **(strands(img, valid, vox, th0 + 90, sig=sig) or {})),
               null45=strands(img, valid, vox, th0 + 45, sig=sig), null135=strands(img, valid, vox, th0 + 135, sig=sig), noise=sig, On_in=On[ins].mean(0).tolist(), n_in=int(ins.sum()))
    return res
