"""synthink.exemplar: ink made by RECOMBINING real ink. A library holds face-aligned columns of real labelled ink
(a thin shell around the sheet face). inject_exemplar() lays those columns along any new stroke shape on the host's own face:
each stroke is cut into tiles (160 px) and each tile takes a contiguous piece of one donor ink region (random shift / flip,
chosen to keep the tile inside real ink),
so the ink texture is real and only the shape and the place are new. Gray values are rescaled to the host's papyrus-air contrast.
The shell is thin (default face-14 .. face+6 layers, 48 um at 2.4 um) and follows the host face pixel by pixel, so unlike a
slab paste it has no flat seam and brings almost no donor geometry with it."""
import numpy as np
from scipy.ndimage import gaussian_filter, median_filter, distance_transform_edt, binary_erosion
from .face import find_face, aligned

REL = np.arange(-14, 7)

def build_library(stacks, labels, sups=None, faces=None, erode=6):
    """stacks: list of uint8 (L,H,W); labels: list of bool (H,W) real ink; -> list of dict(cols (R,H,W) uint8, ink bool, bulk, con)"""
    lib = []
    for i, (v, lab) in enumerate(zip(stacks, labels)):
        face, st = faces[i] if faces is not None else find_face(v)
        fs = median_filter(face, 5); A = aligned(v.astype(np.float32), fs, REL)
        good = st > 25; ink = (binary_erosion(lab, iterations=erode) if erode > 0 else lab) & good
        if ink.sum() < 20000: continue
        bulk = float(np.median(A[0:5][:, good])); air = float(np.median(A[-3:][:, good]))
        lib.append(dict(cols=np.clip(np.rint(A), 0, 255).astype(np.uint8), ink=ink, bulk=bulk, con=max(20.0, bulk - air), src=i))
    return lib

def save_library(lib, fn): np.savez_compressed(fn, n=len(lib), **{f'{k}_{i}': d[k] for i, d in enumerate(lib) for k in d})
def load_library(fn):
    z = np.load(fn); return [dict(cols=z[f'cols_{i}'], ink=z[f'ink_{i}'], bulk=float(z[f'bulk_{i}']), con=float(z[f'con_{i}']), src=int(z[f'src_{i}'])) for i in range(int(z['n']))]

def _place(rng, m, ink, tries=40):
    """choose flip + shift of the donor ink map that covers stroke mask m best. returns (flipy, flipx, dy, dx, coverage)"""
    H, W = m.shape; ys, xs = np.nonzero(m); best = None
    sub = rng.choice(len(ys), min(len(ys), 4000), replace=False); ys, xs = ys[sub], xs[sub]
    for _ in range(tries):
        fy, fx = rng.random() < 0.5, rng.random() < 0.5; d = ink[::-1] if fy else ink; d = d[:, ::-1] if fx else d
        iy, ix = np.nonzero(d); j = rng.integers(len(iy)); k = rng.integers(len(ys)); dy, dx = iy[j] - ys[k], ix[j] - xs[k]   # put a donor ink pixel under a stroke pixel
        yy, xx = ys + dy, xs + dx; ok = (yy >= 0) & (yy < H) & (xx >= 0) & (xx < W); cov = float(d[yy[ok], xx[ok]].sum()) / len(ys)
        if best is None or cov > best[-1]: best = (fy, fx, int(dy), int(dx), cov)
        if cov > 0.97: break
    return best

def inject_exemplar(stack, scene, lib, px_um=2.4, seed=0, face=None, strength=1.0, edge_px=3.0, tile_px=160, shell=None, rescale=True, fade=4.0):
    """scene: dict from Scene.render() (needs cover, stroke_id). strength scales the donor's deviation from the host column
    (1 = real ink as measured). Returns (uint8 stack, info). Pixels of a stroke that fall outside the donor's ink take the
    column of the nearest donor ink pixel."""
    rng = np.random.default_rng(seed); v = stack.astype(np.float32); L, H, W = v.shape
    face, fst = face if face is not None else find_face(v); fs = median_filter(face, 5)
    good = fst > 25; Ah = aligned(v, fs, REL); bulk_h = float(np.median(Ah[0:5][:, good])) if good.any() else float(np.median(Ah[0:5])); air_h = float(np.median(Ah[-3:][:, good])) if good.any() else float(np.median(Ah[-3:]))
    con_h = max(20.0, bulk_h - air_h); new = Ah.copy(); wsum = np.zeros((H, W), np.float32); info = dict(model='exemplar', seed=seed, strength=strength, strokes=[])
    sid = scene['stroke_id']; cover = scene['cover']
    # quilting units: each stroke is cut on a tile grid (random origin) and every piece gets its own piece of real ink
    oy, ox = rng.integers(tile_px, size=2); gy, gx = np.mgrid[:H, :W]; cell = ((gy + oy) // tile_px) * 1000 + (gx + ox) // tile_px
    unit = np.where(sid >= 0, sid.astype(np.int64) * 1000000 + cell, -1)
    for k in np.unique(unit[unit >= 0]):
        m = unit == k
        if m.sum() < 50: continue
        d = lib[rng.integers(len(lib))]; fy, fx, dy, dx, cov = _place(rng, m, d['ink'])
        cols = d['cols'][:, ::-1] if fy else d['cols']; cols = cols[:, :, ::-1] if fx else cols; ink = d['ink'][::-1] if fy else d['ink']; ink = ink[:, ::-1] if fx else ink
        # nearest donor-ink pixel for every donor position, then read through the shift
        _, (ny, nx) = distance_transform_edt(~ink, return_indices=True)
        ys, xs = np.nonzero(m); yy = np.clip(ys + dy, 0, H - 1); xx = np.clip(xs + dx, 0, W - 1); sy, sx = ny[yy, xx], nx[yy, xx]
        don = cols[:, sy, sx].astype(np.float32)                                    # (R, n)
        if rescale: don = bulk_h + (don - d['bulk']) * (con_h / d['con'])           # gray calibration to the host
        new[:, ys, xs] = Ah[:, ys, xs] + strength * (don - Ah[:, ys, xs]); wsum[ys, xs] = 1
        info['strokes'].append(dict(id=int(k // 1000000), donor=int(d['src']), cover_in_donor_ink=cov))
    a = gaussian_filter(np.minimum(cover, 1) * wsum, edge_px / 2) if edge_px > 0 else cover * wsum      # soft stroke edge
    a = np.clip(a, 0, 1)
    R = len(REL); lo, hi = shell if shell is not None else (REL[0], REL[-1])                            # shell = (first, last) layer relative to the face
    taper = np.clip(np.minimum(REL - lo + 1, hi - REL + 1) / fade, 0, 1).astype(np.float32)[:, None, None]  # fade in over `fade` layers at both ends
    blend = Ah + a[None] * taper * (new - Ah)
    # write the shell back into the stack at face + REL (per-pixel fractional layer): resample with linear interpolation
    z = np.arange(L, dtype=np.float32)[:, None, None]; r = z - fs[None]                                  # position relative to the face
    r0, r1 = REL[0], REL[-1]; inside = (r >= r0) & (r <= r1); ri = np.clip(r - r0, 0, R - 1.001); i0 = np.floor(ri).astype(int); f = ri - i0
    iy, ix = np.mgrid[:H, :W]; iy = np.broadcast_to(iy, i0.shape); ix = np.broadcast_to(ix, i0.shape)
    D = blend - Ah; delta = (1 - f) * D[i0, iy, ix] + f * D[np.minimum(i0 + 1, R - 1), iy, ix]
    out = v + np.where(inside, delta, 0)
    info['contrast_host'] = con_h; info['mean_cover_in_donor_ink'] = float(np.mean([s['cover_in_donor_ink'] for s in info['strokes']])) if info['strokes'] else 0.0
    return np.clip(np.rint(out), 0, 255).astype(np.uint8), info


# ---------------------------------------------------------------- residual model (v3): add only what ink adds
def build_residual_library(stacks, labels, sups, faces=None, erode=6, sigma_bg=60.0, smooth=3.0, rel=(-10, 4), sham=False):
    """Like build_library, but stores the RESIDUAL of each ink column against the local non-ink surface of the same window:
    res(rel, y, x) = column - (gaussian-weighted mean of non-ink columns within ~sigma_bg px), smoothed `smooth` px in plane,
    divided by the window's papyrus-air contrast. Adding a residual leaves the host's own surface in place.
    sham=True stores residuals of NON-ink surface (more than 40 px from any label) against the same reference: a paired control."""
    from scipy.ndimage import binary_dilation
    lib = []; i0, i1 = rel[0] - REL[0], rel[1] - REL[0] + 1
    for i, (v, lab, sup) in enumerate(zip(stacks, labels, sups)):
        face, st = faces[i] if faces is not None else find_face(v)
        fs = median_filter(face, 5); A = aligned(v.astype(np.float32), fs, REL)[i0:i1]; good = st > 25
        far = sup & ~binary_dilation(lab, iterations=12) & good                     # reference: non-ink surface
        w = gaussian_filter(far.astype(np.float32), sigma_bg)
        B = np.stack([gaussian_filter(a * far, sigma_bg) / np.maximum(w, 1e-3) for a in A])
        src = (sup & ~binary_dilation(lab, iterations=40) & good) if sham else (binary_erosion(lab, iterations=erode) & good)
        src &= w > 0.05
        if src.sum() < 20000: continue
        Af = aligned(v.astype(np.float32), fs, REL); con = max(20.0, float(np.median(Af[0:5][:, good]) - np.median(Af[-3:][:, good])))
        res = np.stack([gaussian_filter(r, smooth) for r in (A - B)]) / con
        lib.append(dict(cols=res.astype(np.float16), ink=src, bulk=0.0, con=con, src=i))
    return lib

def inject_residual(stack, scene, lib, seed=0, face=None, strength=1.0, edge_px=3.0, tile_px=160, rel=(-10, 4), fade=2.0):
    """host + strength * (real ink residual) along the strokes of `scene`; same tiling / placement as inject_exemplar."""
    rng = np.random.default_rng(seed); v = stack.astype(np.float32); L, H, W = v.shape
    face, fst = face if face is not None else find_face(v); fs = median_filter(face, 5); good = fst > 25
    relv = np.arange(rel[0], rel[1] + 1); R = len(relv); Ah = aligned(v, fs, REL)
    con_h = max(20.0, float(np.median(Ah[0:5][:, good]) - np.median(Ah[-3:][:, good]))); del Ah
    D = np.zeros((R, H, W), np.float32); sid = scene['stroke_id']; cover = scene['cover']; info = dict(model='residual', seed=seed, strength=strength, strokes=[])
    oy, ox = rng.integers(tile_px, size=2); gy, gx = np.mgrid[:H, :W]; cell = ((gy + oy) // tile_px) * 1000 + (gx + ox) // tile_px
    unit = np.where(sid >= 0, sid.astype(np.int64) * 1000000 + cell, -1)
    for k in np.unique(unit[unit >= 0]):
        m = unit == k
        if m.sum() < 50: continue
        d = lib[rng.integers(len(lib))]; fy, fx, dy, dx, cov = _place(rng, m, d['ink'])
        cols = d['cols'][:, ::-1] if fy else d['cols']; cols = cols[:, :, ::-1] if fx else cols; ink = d['ink'][::-1] if fy else d['ink']; ink = ink[:, ::-1] if fx else ink
        _, (ny, nx) = distance_transform_edt(~ink, return_indices=True)
        ys, xs = np.nonzero(m); yy = np.clip(ys + dy, 0, H - 1); xx = np.clip(xs + dx, 0, W - 1)
        D[:, ys, xs] = cols[:, ny[yy, xx], nx[yy, xx]].astype(np.float32) * con_h
        info['strokes'].append(dict(id=int(k // 1000000), donor=int(d['src']), cover_in_donor_ink=cov))
    a = np.clip(gaussian_filter(np.minimum(cover, 1) * (unit >= 0), edge_px / 2), 0, 1)
    taper = np.clip(np.minimum(np.arange(R) + 1, R - np.arange(R)) / fade, 0, 1).astype(np.float32)[:, None, None]
    D *= strength * a[None] * taper
    z = np.arange(L, dtype=np.float32)[:, None, None]; r = z - fs[None]; inside = (r >= rel[0]) & (r <= rel[1])
    ri = np.clip(r - rel[0], 0, R - 1.001); j0 = np.floor(ri).astype(np.int32); f = ri - j0
    iy, ix = np.mgrid[:H, :W]; iy = np.broadcast_to(iy, j0.shape); ix = np.broadcast_to(ix, j0.shape)
    delta = (1 - f) * D[j0, iy, ix] + f * D[np.minimum(j0 + 1, R - 1), iy, ix]
    out = v + np.where(inside, delta, 0); info['contrast_host'] = con_h
    return np.clip(np.rint(out), 0, 255).astype(np.uint8), info
