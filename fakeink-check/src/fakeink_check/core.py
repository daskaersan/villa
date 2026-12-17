"""Core of fakeink-check: residual libraries, the paired unpasted / ink / sham stacks, and the frozen Amendment E score.

Exactly the 2026-12-07 / 2026-12-13 recipe (next-steps/fakeink-check/fakeink_check.py + rerun-2026-12-13/code/build.py):
- libraries: synthink.exemplar.build_residual_library on PHerc0009B donor windows 0-13 (ink and sham), faces from find_face;
- host k: Scene((1216, 896), 2.215, seed=800+k).add_strokes(8); mask = cover > 0.5; inject_residual(..., seed=800+k);
- score: rank AUC of the map on the stroke mask (2x decimated, 128 px margin), nulls = other masks (4 flips) + 300 far rolls,
  rng seed 9300; bars E1 / E2 below.
"""
import glob, hashlib, json, os
import numpy as np
from .synthink.strokes import Scene
from .synthink.face import find_face
from .synthink.exemplar import build_residual_library, inject_residual

E1_MEAN, E1_FRAC, E1_EXTRA, E2_FRAC = 0.03, 12 / 16, 2, 13 / 16
HERE = os.path.dirname(os.path.abspath(__file__))
SCENE_PX_UM, N_STROKES, SEED0 = 2.215, 8, 800
ARMS = ('unpasted', 'sham', 'ink')


# ------------------------------------------------------------------------------------------------------------ libraries
def save_lib(fn, lib):
    """compact: each entry keeps its residual columns only at its source pixels (the only columns inject_residual reads,
    via the nearest-source-pixel lookup), so loading gives back exactly the same values there."""
    d = {}
    for tag in ('ink', 'sham'):
        d[f'n_{tag}'] = len(lib[tag])
        for i, e in enumerate(lib[tag]):
            m = e['ink']; d[f'{tag}_shape_{i}'] = np.array(m.shape); d[f'{tag}_ink_{i}'] = np.packbits(m)
            d[f'{tag}_cols_{i}'] = e['cols'][:, m]; d[f'{tag}_con_{i}'] = e['con']; d[f'{tag}_src_{i}'] = e['src']
    np.savez(fn + '.tmp.npz', **d); os.replace(fn + '.tmp.npz', fn)


def load_lib(fn):
    z = np.load(fn); out = {}
    for tag in ('ink', 'sham'):
        out[tag] = []
        for i in range(int(z[f'n_{tag}'])):
            sh = tuple(int(s) for s in z[f'{tag}_shape_{i}']); m = np.unpackbits(z[f'{tag}_ink_{i}'])[:sh[0] * sh[1]].reshape(sh).astype(bool)
            c = z[f'{tag}_cols_{i}']; cols = np.zeros((c.shape[0],) + sh, c.dtype); cols[:, m] = c
            out[tag].append(dict(cols=cols, ink=m, bulk=0.0, con=float(z[f'{tag}_con_{i}']), src=int(z[f'{tag}_src_{i}'])))
    return out


def donor_masks():
    z = np.load(os.path.join(HERE, 'data', 'donor9_masks.npz'))
    lab = np.unpackbits(z['lab'], axis=2)[:, :, :896].astype(bool); sup = np.unpackbits(z['sup'], axis=2)[:, :, :896].astype(bool)
    return lab, sup


def build_libs(donor_files, out_fn, log=print):
    """donor_files: 14 PHerc0009B windows in donor order 0..13 -> compact library file (ink + sham)."""
    lab, sup = donor_masks(); st = [np.load(f) for f in donor_files]; fa = [find_face(v) for v in st]; ids = range(len(st))
    LI = build_residual_library(st, [lab[i] for i in ids], [sup[i] for i in ids], faces=fa)
    LS = build_residual_library(st, [lab[i] for i in ids], [sup[i] for i in ids], faces=fa, sham=True)
    log(f'library: {len(LI)} ink entries, {len(LS)} sham entries'); save_lib(out_fn, dict(ink=LI, sham=LS)); return out_fn


# ------------------------------------------------------------------------------------------------------------ pairs
def sha_array(a):
    h = hashlib.sha256(); h.update(str(a.dtype).encode() + str(a.shape).encode()); h.update(np.ascontiguousarray(a).tobytes()); return h.hexdigest()


def make_host(lib, host_file, k, outdir, scene_px_um=SCENE_PX_UM, n_strokes=N_STROKES, seed0=SEED0):
    """-> outdir/hKK_{mask,unpasted,ink,sham}.npy for host index k (seed seed0+k). Returns info dict with sha256 of each array."""
    v = np.load(host_file); L, H, W = v.shape; seed = seed0 + k
    s = Scene((H, W), scene_px_um, seed); s.add_strokes(n_strokes); sc = s.render(); f = find_face(v); m = sc['cover'] > 0.5
    info = dict(host=os.path.basename(host_file), k=k, seed=seed, cover_scored=float(m[128:-128, 128:-128].mean()), face_mean=float(f[0].mean()))
    arrs = dict(mask=m, unpasted=v)
    for arm in ('ink', 'sham'):
        out, inf = inject_residual(v, sc, lib[arm], seed=seed, face=f); arrs[arm] = out; info['contrast_host'] = inf['contrast_host']
    info['sha256'] = {}
    for a, x in arrs.items():
        fn = f'{outdir}/h{k:02d}_{a}.npy'; np.save(fn + '.tmp.npy', x); os.replace(fn + '.tmp.npy', fn); info['sha256'][a] = sha_array(x)
    return info


# ------------------------------------------------------------------------------------------------------------ scoring
def auc(p, m):
    """rank AUC of map p for mask m (ties averaged)"""
    a, b = p[m], p[~m]
    if len(a) == 0 or len(b) == 0: return 0.5
    allv = np.concatenate([a, b]); s = np.sort(allv); u, first, cnt = np.unique(s, return_index=True, return_counts=True)
    avg = first + (cnt + 1) / 2.0; r = avg[np.searchsorted(u, allv)]
    return float((r[:len(a)].sum() - len(a) * (len(a) + 1) / 2) / (len(a) * len(b)))


def patch_test(p, own, others, rng, nroll=300, minshift=160):
    """2x decimation; nulls = other hosts' masks (4 flips each) + 300 far rolls of the own mask; pass = p < 0.05"""
    p = p.astype(np.float32)[::2, ::2]; own = own[::2, ::2]; obs = auc(p, own); nulls = []
    for o in others:
        o = o[::2, ::2]
        for f in (o, o[::-1], o[:, ::-1], o[::-1, ::-1]): nulls.append(auc(p, f))
    H, W = own.shape; k = 0; minshift = min(minshift, max(H, W) // 3)
    while k < nroll:
        dy, dx = int(rng.integers(H)), int(rng.integers(W))
        if max(min(dy, H - dy), min(dx, W - dx)) < minshift: continue
        nulls.append(auc(p, np.roll(own, (dy, dx), (0, 1)))); k += 1
    nulls = np.array(nulls); pv = (1 + int((nulls >= obs).sum())) / (1 + len(nulls))
    return {'auc': obs, 'p': pv, 'pass': bool(pv < 0.05)}


def bars(A, P, n):
    s = dict(n=n, passes=P, mean={a: float(A[a].mean()) for a in A}, sham_gt_unpasted=int((A['sham'] > A['unpasted']).sum()),
             ink_gt_sham=int((A['ink'] > A['sham']).sum()), gap=float((A['ink'] - A['sham']).mean()))
    s['E1_mean_ok'] = bool(abs(s['mean']['sham'] - s['mean']['unpasted']) <= E1_MEAN)
    s['E1_frac_ok'] = bool(s['sham_gt_unpasted'] <= E1_FRAC * n)
    s['E1_passes_ok'] = bool(P['sham'] <= P['unpasted'] + E1_EXTRA)
    s['E1'] = s['E1_mean_ok'] and s['E1_frac_ok'] and s['E1_passes_ok']
    s['E2_bar'] = int(np.ceil(E2_FRAC * n - 1e-9)); s['E2'] = bool(s['ink_gt_sham'] >= s['E2_bar'])
    s['verdict'] = ('PASS: responds to thin ink, not to pasting' if s['E1'] and s['E2'] else
                    'FAIL E1: model reacts to the paste itself' if not s['E1'] else 'FAIL E2: no reliable response to realistic thin ink')
    return s


def score(mapdir, maskdir=None, margin=128, seed=9300, suffix=''):
    """maps: mapdir/hKK_<arm><suffix>.map.npy; masks: maskdir/hKK_mask.npy. Writes nothing; returns dict."""
    maskdir = maskdir or mapdir
    names = sorted({os.path.basename(f)[:3] for f in glob.glob(f'{maskdir}/h??_mask.npy')}); n = len(names)
    c = (slice(margin, -margin), slice(margin, -margin)) if margin else (slice(None), slice(None))
    masks = {h: np.load(f'{maskdir}/{h}_mask.npy')[c] for h in names}; rng = np.random.default_rng(seed); res = {}
    for arm in ARMS:
        res[arm] = []
        for h in names:
            p = np.load(f'{mapdir}/{h}_{arm}{suffix}.map.npy')[c]
            r = patch_test(p, masks[h], [masks[j] for j in names if j != h], rng); r['host'] = h; res[arm].append(r)
    A = {a: np.array([r['auc'] for r in res[a]]) for a in res}; P = {a: int(sum(r['pass'] for r in res[a])) for a in res}
    res['summary'] = bars(A, P, n); return res
