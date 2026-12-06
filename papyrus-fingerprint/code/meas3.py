# v3 measurements on a saved flattened sheet Qs[u,v,tau]: strand scale per direction from oriented 1-D spectra (diagonal directions as the
# no-strand reference), gap fraction, texture contrast, thickness with side minima.
import numpy as np, meas
from scipy import ndimage as ndi
F = np.geomspace(1 / 1500.0, 1 / 30.0, 40)        # spatial-frequency bin edges, 1/um
FC = np.sqrt(F[:-1] * F[1:])

def rot(img, m, theta, vox, L=None):
    n = img.shape[0]; c = (n - 1) / 2; L = L or int(n * 0.7); p, q = np.meshgrid(np.arange(L) - L / 2, np.arange(L) - L / 2, indexing='ij'); th = np.radians(theta)
    cu = c + p * np.cos(th) - q * np.sin(th); cv = c + p * np.sin(th) + q * np.cos(th)
    return ndi.map_coordinates(img, [cu, cv], order=1, mode='nearest'), ndi.map_coordinates(m.astype(np.float32), [cu, cv], order=1, mode='constant') > 0.99

def line_spec(img, m, theta, vox, along_um=100.0):
    """mean 1-D power spectrum of profiles ACROSS strands with wave-vector angle theta (profiles averaged ALONG the strands first)."""
    R, M = rot(img, m, theta, vox); R = np.where(M, R, np.nan); k = max(1, int(along_um / vox)); L = R.shape[0]; out = []; nb = L // k
    for b in range(nb):
        blk = R[:, b * k:(b + 1) * k]; ok = np.isfinite(blk).mean(1) > 0.8
        if ok.mean() < 0.9: continue
        y = np.nanmean(blk, 1); y = np.where(np.isfinite(y), y, np.nanmean(y)); y = y - np.polyval(np.polyfit(np.arange(L), y, 1), np.arange(L)); y = y * np.hanning(L)
        P = np.abs(np.fft.rfft(y)) ** 2 / (np.hanning(L) ** 2).sum(); f = np.fft.rfftfreq(L, vox); i = np.digitize(f, F) - 1; g = (i >= 0) & (i < len(FC))
        s = np.zeros(len(FC)); c = np.zeros(len(FC)); np.add.at(s, i[g], P[g]); np.add.at(c, i[g], 1); out.append(np.where(c > 0, s / np.maximum(c, 1), np.nan))
    return np.nanmean(out, 0) if len(out) >= 3 else None

def scale(Pd, Pref):
    """strand scale from the excess of the directional spectrum over the diagonal reference: centroid period (um), and total excess (variance ratio)"""
    ok = np.isfinite(Pd) & np.isfinite(Pref); df = np.diff(F); E = np.where(ok, np.clip(Pd - Pref, 0, None), 0) * df; T = np.where(ok, Pref, 0) * df
    b = (FC > 1 / 1000) & (FC < 1 / 40)
    if E[b].sum() <= 0: return dict(period=None, excess=0.0)
    return dict(period=float(np.exp(-(E[b] * np.log(FC[b])).sum() / E[b].sum())), excess=float(E[b].sum() / (T[b].sum() + 1e-30)), peak=float(1 / FC[b][np.argmax((np.where(ok, Pd / (Pref + 1e-30), 0))[b])]))

def measure3(Qs, valid, tau, vox, air, pap):
    Qs = Qs.astype(np.float32); c = len(tau) // 2; p = np.nanmedian(Qs, (0, 1)); k = int(np.nanargmax(p[c - 3:c + 4])) + c - 3
    # thickness: half level between the peak and the mean of the two side minima within +-(len/2)
    lmin = float(np.nanmin(p[:k])) if k > 0 else np.nan; rmin = float(np.nanmin(p[k + 1:])) if k < len(p) - 1 else np.nan
    def cross(rng, half):
        prev = k
        for j in rng:
            if p[j] < half: return prev + (p[prev] - half) / (p[prev] - p[j] + 1e-9) * (j - prev)
            prev = j
        return np.nan
    a = cross(range(k - 1, -1, -1), (p[k] + lmin) / 2); b = cross(range(k + 1, len(p)), (p[k] + rmin) / 2)
    th = dict(fwhm_um=float((b - a) * vox), peak=float(p[k]), lmin=lmin, rmin=rmin, depth_contrast=float((p[k] - (lmin + rmin) / 2) / p[k]))
    half = (p[k] + air) / 2; ins = np.zeros(len(tau), bool); ins[max(k - 2, 0):k + 3] = True
    img = np.nanmean(Qs[:, :, ins], 2); m = valid & np.isfinite(img)
    if m.mean() < 0.5: return None
    med = float(np.nanmedian(img[m])); frac = np.where(m, img / med - 1, 0)
    # orientation pair from the 2-D spectra of the 5 ridge layers
    O = []
    for i in np.nonzero(ins)[0]:
        P = meas.spectrum(Qs[:, :, i], valid, vox)
        if P is None: return None
        pc = np.sqrt(meas.PER[:-1] * meas.PER[1:]); O.append(P[:, (pc >= 60) & (pc <= 900)].mean(1))
    O = np.mean(O, 0); On = O / (np.median(O) + 1e-30); nth = len(meas.TH); h = nth // 2
    pair = ndi.uniform_filter1d((On[:h] + On[h:]) / 2, 3, mode='wrap'); kk = int(np.argmax(pair)); th0 = float(meas.TH[kk])
    Pa = line_spec(frac, m, th0, vox); Pb = line_spec(frac, m, th0 + 90, vox); P1 = line_spec(frac, m, th0 + 45, vox); P2 = line_spec(frac, m, th0 + 135, vox)
    if any(x is None for x in (Pa, Pb, P1, P2)): return None
    Pref = (P1 + P2) / 2
    # texture: band-limited rms of fractional contrast (isotropic), gaps
    def band(lo_um, hi_um):
        x = ndi.gaussian_filter(frac, lo_um / vox / 2.355) - ndi.gaussian_filter(frac, hi_um / vox / 2.355); return float(x[ndi.binary_erosion(m, iterations=10)].std())
    gap = float(((img < air + 0.5 * (med - air)) & m).sum() / m.sum())
    return dict(thickness=th, theta0=th0, pair_strength=float(pair[kk]), set_a=dict(theta=th0, strength=float(On[kk]), **scale(Pa, Pref)), set_b=dict(theta=th0 + 90, strength=float(On[(kk + h) % nth]), **scale(Pb, Pref)),
                rms_fine=band(12, 50), rms_mid=band(50, 200), rms_coarse=band(200, 800), gap_frac=gap, level=med, valid=float(m.mean()),
                spec_a=np.nan_to_num(Pa).tolist(), spec_b=np.nan_to_num(Pb).tolist(), spec_ref=np.nan_to_num(Pref).tolist())
