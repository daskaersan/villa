"""synthink.strokes: 2D stroke, glyph and text-line generator with exact ground truth.

Everything is defined in physical units (micrometres) and rasterised at any pixel size, so the same scene can be
rendered for a 2.4 um or a 9.4 um scan. A scene is a list of strokes; each stroke is a centre-line polyline with a
pen half-width and an ink load that vary along it. Three ways to make strokes:
  * free strokes   : length, angle, curvature, width drawn from ranges        (Scene.add_strokes)
  * glyphs         : 24 Greek book-hand capitals built from strokes            (Scene.add_glyph / add_text)
  * recombinations : "null glyphs" = strokes of real glyphs reshuffled into non-letters with the same
                     stroke statistics (controls and letter-prior-free training) (Scene.add_null_glyph / add_text(null=True))
Scene.render() returns cover (0..1 anti-aliased ink coverage), load (ink amount, 0..~1.3), stroke_id, glyph_id, meta.
No scroll data is used here. Nothing in this file knows Greek beyond the letter shapes: the "text" is random letters.
"""
import numpy as np
from scipy.ndimage import distance_transform_edt, gaussian_filter1d

# ---------------------------------------------------------------- glyph definitions (unit box: x right, y down, height 1)
# primitives: ('L', (x0,y0), (x1,y1)) line; ('A', (cx,cy), rx, ry, a0, a1) elliptic arc, degrees, point = c + (rx cos a, ry sin a)
def _L(a, b): return ('L', a, b)
def _A(c, rx, ry, a0, a1): return ('A', c, rx, ry, a0, a1)
GLYPHS = {
    'Α': (0.80, [_L((0, 1), (0.4, 0)), _L((0.4, 0), (0.8, 1)), _L((0.16, 0.62), (0.64, 0.62))]),
    'Β': (0.55, [_L((0, 0), (0, 1)), _A((0, 0.25), 0.42, 0.25, -90, 90), _A((0, 0.74), 0.52, 0.26, -90, 90)]),
    'Γ': (0.55, [_L((0, 0), (0, 1)), _L((0, 0), (0.55, 0))]),
    'Δ': (0.85, [_L((0, 1), (0.42, 0)), _L((0.42, 0), (0.85, 1)), _L((0, 1), (0.85, 1))]),
    'Ε': (0.65, [_A((0.45, 0.5), 0.45, 0.5, 55, 305), _L((0.03, 0.5), (0.6, 0.5))]),          # lunate epsilon
    'Ζ': (0.70, [_L((0, 0), (0.7, 0)), _L((0.7, 0), (0, 1)), _L((0, 1), (0.7, 1))]),
    'Η': (0.70, [_L((0, 0), (0, 1)), _L((0.7, 0), (0.7, 1)), _L((0, 0.5), (0.7, 0.5))]),
    'Θ': (0.85, [_A((0.42, 0.5), 0.42, 0.5, 0, 360), _L((0.18, 0.5), (0.66, 0.5))]),
    'Ι': (0.10, [_L((0.05, 0), (0.05, 1))]),
    'Κ': (0.65, [_L((0, 0), (0, 1)), _L((0, 0.56), (0.6, 0)), _L((0.14, 0.44), (0.65, 1))]),
    'Λ': (0.80, [_L((0, 1), (0.4, 0)), _L((0.4, 0), (0.8, 1))]),
    'Μ': (1.00, [_L((0, 1), (0.1, 0)), _L((0.1, 0), (0.5, 0.7)), _L((0.5, 0.7), (0.9, 0)), _L((0.9, 0), (1, 1))]),
    'Ν': (0.70, [_L((0, 1), (0, 0)), _L((0, 0), (0.7, 1)), _L((0.7, 1), (0.7, 0))]),
    'Ξ': (0.65, [_L((0, 0), (0.65, 0)), _L((0.1, 0.5), (0.55, 0.5)), _L((0, 1), (0.65, 1))]),
    'Ο': (0.80, [_A((0.4, 0.5), 0.4, 0.5, 0, 360)]),
    'Π': (0.72, [_L((0.02, 0), (0.02, 1)), _L((0.7, 0), (0.7, 1)), _L((-0.05, 0), (0.77, 0))]),
    'Ρ': (0.50, [_L((0, 0), (0, 1.2)), _A((0, 0.27), 0.46, 0.27, -90, 90)]),
    'Σ': (0.65, [_A((0.45, 0.5), 0.45, 0.5, 50, 310)]),                                        # lunate sigma
    'Τ': (0.80, [_L((0, 0), (0.8, 0)), _L((0.4, 0), (0.4, 1))]),
    'Υ': (0.80, [_L((0, 0), (0.4, 0.5)), _L((0.8, 0), (0.4, 0.5)), _L((0.4, 0.5), (0.4, 1))]),
    'Φ': (0.80, [_L((0.4, -0.25), (0.4, 1.25)), _A((0.4, 0.5), 0.4, 0.3, 0, 360)]),
    'Χ': (0.75, [_L((0, 0), (0.75, 1)), _L((0.75, 0), (0, 1))]),
    'Ψ': (0.80, [_L((0.4, 0), (0.4, 1)), _A((0.4, 0.1), 0.4, 0.5, 0, 180)]),
    'Ω': (1.00, [_A((0.26, 0.45), 0.25, 0.52, -20, 180), _A((0.74, 0.45), 0.25, 0.52, 0, 200)]),
}
ALPHABET = ''.join(GLYPHS)
# rough classical Greek letter frequencies (per cent), only used to make text lines look plausible; never used to read
FREQ = dict(zip('ΑΒΓΔΕΖΗΘΙΚΛΜΝΞΟΠΡΣΤΥΦΧΨΩ', [11.5, 0.6, 1.7, 2.8, 12.9, 0.3, 2.9, 1.3, 8.5, 4.2, 3.3, 3.2, 8.2, 0.4, 10.3, 3.6, 4.0, 7.2, 8.7, 3.6, 0.8, 0.9, 0.1, 1.6]))

def _prim_points(prim, n=48):
    if prim[0] == 'L':
        t = np.linspace(0, 1, n)[:, None]; return (1 - t) * np.asarray(prim[1], float) + t * np.asarray(prim[2], float)
    _, c, rx, ry, a0, a1 = prim; a = np.deg2rad(np.linspace(a0, a1, n))
    return np.stack([c[0] + rx * np.cos(a), c[1] + ry * np.sin(a)], 1)

def _resample(P, step):
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    if d[-1] <= 0: return P[:1].copy(), np.zeros(1)
    s = np.linspace(0, d[-1], max(2, int(np.ceil(d[-1] / step)) + 1))
    return np.stack([np.interp(s, d, P[:, 0]), np.interp(s, d, P[:, 1])], 1), s / d[-1]


class Stroke:
    """centre line P (N,2) in um (x,y), half-width hw (N,) um, load (N,) ink amount."""
    def __init__(self, P, hw, load, glyph=-1, tag=''):
        self.P, self.hw, self.load, self.glyph, self.tag = np.asarray(P, float), np.asarray(hw, float), np.asarray(load, float), glyph, tag
    @property
    def length(self): return float(np.hypot(*np.diff(self.P, axis=0).T).sum())
    @property
    def angle(self):  # end-to-end direction, degrees in [0,180)
        d = self.P[-1] - self.P[0]; return float(np.degrees(np.arctan2(d[1], d[0])) % 180)


class Style:
    """Hand parameters. All lengths in um. Ranges are (lo, hi), drawn uniformly per stroke unless noted."""
    def __init__(self, **kw):
        self.letter_h = 3000.           # letter height (Herculaneum book hands are about 2.5-4 mm)
        self.width = (260., 420.)       # full stroke width
        self.width_wobble = 0.12        # slow relative variation of width along a stroke
        self.taper = (0.0, 0.5)         # fraction of the width lost at stroke ends (0 = blunt)
        self.load = (0.7, 1.1)          # ink load at stroke start
        self.deplete = (0.0, 0.35)      # relative loss of load along a stroke (pen running dry)
        self.load_wobble = 0.15         # slow relative variation of load
        self.jitter = 0.035             # endpoint / shape jitter as a fraction of letter height
        self.bend = 0.03                # random bow of a stroke, fraction of its length
        self.slant = (-4., 4.)          # letter slant, degrees
        self.rot = (-3., 3.)            # letter rotation, degrees
        self.scale = (0.9, 1.1)         # letter size jitter
        self.gap = (0.12, 0.3)          # gap between letters, fraction of letter height
        self.line_pitch = 2.0           # line spacing in letter heights
        self.baseline_wobble = 0.04     # baseline drift, fraction of letter height
        for k, v in kw.items():
            if not hasattr(self, k): raise KeyError(k)
            setattr(self, k, v)


def _smooth_noise(rng, n, corr, amp):
    if n < 2 or amp == 0: return np.zeros(n)
    x = gaussian_filter1d(rng.standard_normal(n + 8 * int(corr) + 8), max(1.0, corr), mode='reflect')[4 * int(corr) + 4:][:n]
    return amp * x / (x.std() + 1e-9)


class Scene:
    def __init__(self, shape_px, px_um, seed=0, style=None):
        self.H, self.W = shape_px; self.px = float(px_um); self.rng = np.random.default_rng(seed); self.style = style or Style()
        self.strokes = []; self.glyphs = []       # glyphs: dict(char, box_um, kind)

    # ------------------------------------------------------------ building strokes
    def _finish(self, P, glyph, tag):
        """centre line in um -> Stroke with width/load profiles and a little bow."""
        st, r = self.style, self.rng
        P, t = _resample(P, self.px)                # one sample per pixel
        n = len(P)
        if n > 2 and st.bend > 0:                   # bow: sinusoidal offset along the normal
            d = P[-1] - P[0]; L = np.hypot(*d) + 1e-9; nrm = np.array([-d[1], d[0]]) / L
            P = P + np.outer(np.sin(np.pi * t) * r.normal(0, st.bend) * L, nrm)
        w = r.uniform(*st.width) / 2; tp = r.uniform(*st.taper, size=2)
        Lum = max(self.px, np.hypot(*np.diff(P, axis=0).T).sum()); e = np.minimum(1.5 * w / Lum, 0.5)   # taper zone ~1.5 half-widths
        prof = np.ones(n); prof *= 1 - tp[0] * np.clip(1 - t / e, 0, 1) ** 2; prof *= 1 - tp[1] * np.clip(1 - (1 - t) / e, 0, 1) ** 2
        hw = w * prof * (1 + _smooth_noise(r, n, 150 / self.px, st.width_wobble))
        ld = r.uniform(*st.load) * (1 - r.uniform(*st.deplete) * t) * (1 + _smooth_noise(r, n, 200 / self.px, st.load_wobble))
        s = Stroke(P, hw.clip(self.px * 0.5), ld.clip(0.05), glyph, tag); self.strokes.append(s); return s

    def add_stroke(self, x_um, y_um, length_um, angle_deg, curvature=0.0, tag='free', glyph=-1):
        """free stroke starting at (x,y); curvature = total turning angle in degrees over the stroke (arc)."""
        n = 64; s = np.linspace(0, length_um, n); a0 = np.deg2rad(angle_deg); k = np.deg2rad(curvature) / max(length_um, 1e-9)
        th = a0 + k * s; ds = s[1] - s[0]
        P = np.stack([x_um + np.r_[0, np.cumsum(np.cos(th[:-1]) * ds)], y_um + np.r_[0, np.cumsum(np.sin(th[:-1]) * ds)]], 1)
        return self._finish(P, glyph, tag)

    def add_strokes(self, n, length=(400., 3000.), angle=(0., 180.), curvature=(-60., 60.), margin_um=200.):
        """n free strokes with length / angle / curvature drawn from the given ranges, placed uniformly."""
        r = self.rng; out = []
        for _ in range(n):
            out.append(self.add_stroke(r.uniform(margin_um, self.W * self.px - margin_um), r.uniform(margin_um, self.H * self.px - margin_um),
                                       r.uniform(*length), r.uniform(*angle), r.uniform(*curvature)))
        return out

    def _glyph_strokes(self, ch):
        """unit-box polylines of one glyph with per-letter shape jitter."""
        st, r = self.style, self.rng; w, prims = GLYPHS[ch]; out = []
        for p in prims:
            P = _prim_points(p)
            P = P + r.normal(0, st.jitter, 2)                                   # whole-stroke displacement
            P = P + np.outer(np.linspace(-1, 1, len(P)), r.normal(0, st.jitter, 2))  # small rotation / stretch of the stroke
            out.append(P)
        return w, out

    def _place(self, polys, x_um, y_um, h_um, glyph, tag):
        st, r = self.style, self.rng; sl = np.tan(np.deg2rad(r.uniform(*st.slant))); ro = np.deg2rad(r.uniform(*st.rot)); c, s = np.cos(ro), np.sin(ro)
        res = []
        for P in polys:
            Q = P.copy(); Q[:, 0] = Q[:, 0] - sl * (Q[:, 1] - 0.5)              # slant about mid-height
            Q = (Q - [0, 0.5]) @ np.array([[c, s], [-s, c]]) + [0, 0.5]         # rotation
            res.append(self._finish(Q * h_um + [x_um, y_um], glyph, tag))
        return res

    def add_glyph(self, ch, x_um, y_um, h_um=None):
        """letter with its top-left at (x,y). returns advance width in um."""
        st = self.style; h = (h_um or st.letter_h) * self.rng.uniform(*st.scale); w, polys = self._glyph_strokes(ch)
        gid = len(self.glyphs); self.glyphs.append(dict(char=ch, kind='glyph', box_um=[x_um, y_um, w * h, h]))
        self._place(polys, x_um, y_um, h, gid, ch); return w * h

    def add_null_glyph(self, x_um, y_um, h_um=None, n_strokes=None):
        """Recombination control: strokes taken from random letters, each mirrored / rotated by a multiple of 90 degrees and
        re-placed inside the letter box. Same stroke lengths, widths and curvature as real letters, but not a letter."""
        st, r = self.style, self.rng; h = (h_um or st.letter_h) * r.uniform(*st.scale)
        k = n_strokes or int(r.choice([1, 2, 2, 3, 3, 3, 4])); polys = []
        for _ in range(k):
            ch = ALPHABET[r.integers(len(ALPHABET))]; _, ps = self._glyph_strokes(ch); P = ps[r.integers(len(ps))].copy()
            P = P - P.mean(0)
            if r.random() < 0.5: P[:, 0] *= -1
            q = r.integers(4); cq, sq = np.cos(q * np.pi / 2), np.sin(q * np.pi / 2); P = P @ np.array([[cq, sq], [-sq, cq]])
            ext = np.abs(P).max(0); c0 = np.array([r.uniform(ext[0], max(ext[0], 0.8 - ext[0]) + 1e-6), r.uniform(min(ext[1], 0.5), max(min(ext[1], 0.5), 1 - ext[1]) + 1e-6)])
            polys.append(P + c0)
        w = float(max(0.3, max(P[:, 0].max() for P in polys)))
        gid = len(self.glyphs); self.glyphs.append(dict(char='?', kind='null', box_um=[x_um, y_um, w * h, h]))
        self._place(polys, x_um, y_um, h, gid, 'null'); return w * h

    def add_text(self, x_um=None, y_um=None, lines=None, null=False, text=None):
        """Fill the canvas (or `lines` lines) with random letters in scriptio continua. A random offset lets letters cross the border.
        null=True writes recombined null glyphs instead of letters."""
        st, r = self.style, self.rng; h = st.letter_h; Wum, Hum = self.W * self.px, self.H * self.px
        y = r.uniform(-st.line_pitch * h, 0) if y_um is None else y_um; x0 = r.uniform(-h, 0) if x_um is None else x_um
        p = np.array([FREQ[c] for c in ALPHABET]); p /= p.sum(); nl = 0; it = iter(text) if text else None
        while y < Hum and (lines is None or nl < lines):
            x = x0 + r.uniform(-0.2, 0.2) * h; drift = _smooth_noise(r, 64, 8, st.baseline_wobble * h); j = 0
            while x < Wum:
                yy = y + drift[j % 64]; j += 1
                if null: adv = self.add_null_glyph(x, yy)
                else:
                    ch = next(it, None) if it else ALPHABET[r.choice(len(ALPHABET), p=p)]
                    if ch is None: break
                    if ch == ' ': x += 0.5 * h; continue
                    adv = self.add_glyph(ch, x, yy)
                x += adv + r.uniform(*st.gap) * h
            y += st.line_pitch * h; nl += 1
        return self

    # ------------------------------------------------------------ rasterising
    def render(self, aa_px=1.0):
        """-> dict(cover float32 HxW in 0..1, load float32 (ink amount where covered; overlaps keep the larger load),
                   stroke_id int16 (-1 none), glyph_id int16 (-1 none), meta list of per-stroke dicts)."""
        H, W, px = self.H, self.W, self.px
        cover = np.zeros((H, W), np.float32); load = np.zeros((H, W), np.float32); sid = np.full((H, W), -1, np.int16); gid = np.full((H, W), -1, np.int16); meta = []
        for k, s in enumerate(self.strokes):
            P = s.P / px; hw = s.hw / px; pad = int(np.ceil(hw.max() + 2 * aa_px + 2))
            x0, y0 = np.floor(P.min(0)).astype(int) - pad; x1, y1 = np.ceil(P.max(0)).astype(int) + pad + 1
            X0, Y0, X1, Y1 = max(x0, 0), max(y0, 0), min(x1, W), min(y1, H)
            m = dict(id=k, glyph=int(s.glyph), tag=s.tag, length_um=s.length, angle_deg=s.angle, width_um=float(2 * s.hw.mean()), load=float(s.load.mean()), visible=bool(X1 > X0 and Y1 > Y0))
            meta.append(m)
            if not m['visible']: continue
            sk = np.ones((y1 - y0, x1 - x0), bool); ii = np.full(sk.shape, 0, np.int32)
            px_i = np.clip(np.round(P[:, 0]).astype(int) - x0, 0, sk.shape[1] - 1); py_i = np.clip(np.round(P[:, 1]).astype(int) - y0, 0, sk.shape[0] - 1)
            sk[py_i, px_i] = False; ii[py_i, px_i] = np.arange(len(P))
            d, (iy, ix) = distance_transform_edt(sk, return_indices=True); near = ii[iy, ix]
            # sub-pixel distance to the true (unrounded) nearest centre-line sample
            yy, xx = np.mgrid[y0:y1, x0:x1]; d = np.hypot(xx - P[near, 0], yy - P[near, 1])
            c = np.clip((hw[near] - d) / aa_px + 0.5, 0, 1).astype(np.float32)
            sl_s = (slice(Y0 - y0, Y1 - y0), slice(X0 - x0, X1 - x0)); sl_d = (slice(Y0, Y1), slice(X0, X1)); c = c[sl_s]; l = (s.load[near][sl_s] * c).astype(np.float32)
            win = l > load[sl_d]
            cover[sl_d] = np.maximum(cover[sl_d], c); load[sl_d] = np.where(win, l, load[sl_d])
            sid[sl_d] = np.where(win & (c > 0.5), k, sid[sl_d]); gid[sl_d] = np.where(win & (c > 0.5), s.glyph, gid[sl_d])
        return dict(cover=cover, load=load, stroke_id=sid, glyph_id=gid, meta=meta, glyphs=self.glyphs, px_um=px)


def text_scene(shape_px, px_um, seed=0, null=False, **style):
    return Scene(shape_px, px_um, seed, Style(**style)).add_text(null=null).render()

def stroke_scene(shape_px, px_um, seed=0, n=6, **kw):
    s = Scene(shape_px, px_um, seed); s.add_strokes(n, **kw); return s.render()
