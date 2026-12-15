"""Before/after pictures of filled holes, rendered from the CT (needs pillow).
Per hole, one row of three panels:
  1. before: CT sampled on the input mesh around the hole (hole = black)
  2. after:  CT sampled on the filled mesh (filled cells outlined in red at the rim)
  3. slice:  CT plane z = z0 through the hole centre row, with that mesh row drawn on it
             (green = original cells, red = filled cells). A fill on the right sheet runs along the same bright
             papyrus band as the green rim cells on both sides; a wrong-sheet fill jumps to a neighbouring band."""
import json, os
import numpy as np
from scipy import ndimage as ni
from . import mesh as M


def _upsample(P, valid, s):
    """bilinear upsample of the cell grid by s; invalid where any of the 4 corner cells is invalid"""
    H, W = valid.shape
    yy = np.arange((H - 1) * s + 1) / s; xx = np.arange((W - 1) * s + 1) / s
    Y, X = np.meshgrid(yy, xx, indexing='ij')
    Q = np.stack([ni.map_coordinates(P[..., c], [Y, X], order=1) for c in range(3)], -1)
    v = ni.map_coordinates(valid.astype(np.float32), [Y, X], order=1) > 0.999
    return Q, v


def _norm(img, m):
    if not m.any(): return np.zeros(img.shape, np.uint8)
    lo, hi = np.percentile(img[m], 1), np.percentile(img[m], 99.5)
    out = np.clip((img - lo) / (hi - lo + 1e-6) * 255, 0, 255).astype(np.uint8); out[~m] = 0
    return out


def render(filled_dir, out_png, vct, holes=None, n=4, margin=8, s=4, half=60, input_dir=None):
    from PIL import Image, ImageDraw
    import tifffile
    P, valid, _, _ = M.load(filled_dir)
    layer = tifffile.imread(os.path.join(filled_dir, M.FILL_LAYER))
    info = json.load(open(os.path.join(filled_dir, 'holes.json')))['holes']
    hl = [h for h in info if h['status'] == 'filled']
    if holes: hl = [h for h in hl if h['id'] in set(holes)]
    else:   # spread over sizes: largest, and evenly spaced by size
        hl = sorted(hl, key=lambda h: -h['cells'])
        if len(hl) > n: hl = [hl[int(round(i * (len(hl) - 1) / (n - 1)))] for i in range(n)] if n > 1 else hl[:1]
    rows = []
    for h in hl:
        y0, y1, x0, x1 = h['bbox']; m = max(margin, (y1 - y0) // 2)
        sl = (slice(max(y0 - m, 0), min(y1 + m, P.shape[0])), slice(max(x0 - m, 0), min(x1 + m, P.shape[1])))
        Pc, vc, lc = P[sl], valid[sl], layer[sl]
        before = vc & (lc != 1) & (lc != 4)
        Q, vq = _upsample(Pc, vc, s); _, vb = _upsample(Pc, before, s)
        tex = vct.sample(np.where(vq[..., None], Q, -1)); vct.release()
        a = _norm(tex, vq); b = a.copy(); b[~vb] = 0
        hole_up = ni.zoom(((lc == 1) | (lc == 4)).astype(np.uint8), s, order=0)[:a.shape[0], :a.shape[1]].astype(bool)
        edge = hole_up & ~ni.binary_erosion(hole_up)
        A = np.stack([a] * 3, -1); A[edge] = [255, 40, 40]
        Bimg = np.stack([b] * 3, -1)
        # slice through the hole centre row
        r = h['centre'][0]; cols = np.arange(sl[1].start, sl[1].stop)
        pts = P[r, cols]; ok = valid[r, cols]
        z0 = float(np.median(pts[ok, 2])); xy = pts[ok, :2]
        lo = np.floor(xy.min(0)) - half; hi = np.ceil(xy.max(0)) + half
        gx, gy = np.meshgrid(np.arange(lo[0], hi[0]), np.arange(lo[1], hi[1]))
        sli = vct.sample(np.stack([gx, gy, np.full_like(gx, z0)], -1)); vct.release()
        S = np.stack([_norm(sli, sli > 0)] * 3, -1)
        Hh = 220; k = Hh / S.shape[0]
        Simg = Image.fromarray(S).resize((max(1, int(S.shape[1] * k)), Hh)); d = ImageDraw.Draw(Simg)
        seq = [((p[0] - lo[0]) * k, (p[1] - lo[1]) * k, layer[r, c] in (1, 4)) for c, p, o in zip(cols, pts, ok) if o]
        for (xa, ya, fa), (xb, yb, fb) in zip(seq[:-1], seq[1:]):
            d.line([xa, ya, xb, yb], fill=(255, 40, 40) if (fa or fb) else (40, 220, 40), width=2)
        tiles = [Image.fromarray(Bimg), Image.fromarray(A), Simg]
        tiles = [t.resize((max(1, int(t.width * Hh / t.height)), Hh)) for t in tiles]
        W = sum(t.width for t in tiles) + 20
        row = Image.new('RGB', (W, Hh + 14), (255, 255, 255)); x = 0
        for t in tiles: row.paste(t, (x, 14)); x += t.width + 10
        ImageDraw.Draw(row).text((2, 1), 'hole %d: %d cells%s, row %d (before | after | slice z=%.0f, green rim, red fill)' % (
            h['id'], h['cells'], ', QA FLAG: discontinuous' if h.get('qa_discontinuous') else '', r, z0), fill=(0, 0, 0))
        rows.append(row)
    if not rows: return None
    W = max(r.width for r in rows); Ht = sum(r.height for r in rows) + 6 * len(rows)
    img = Image.new('RGB', (W, Ht), (255, 255, 255)); y = 0
    for r_ in rows: img.paste(r_, (0, y)); y += r_.height + 6
    if img.width > 1400: img = img.resize((1400, int(img.height * 1400 / img.width)))
    img.save(out_png, optimize=True)
    return [h['id'] for h in hl]
