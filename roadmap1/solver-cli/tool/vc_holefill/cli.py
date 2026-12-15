"""vc-holefill: fill enclosed holes of a tifxyz sheet mesh with global solver A.

  vc-holefill fill   MESH.tifxyz OUT.tifxyz --scroll PHerc0139        (or --volume SRC --pred SRC)
  vc-holefill punch  MESH.tifxyz OUT.tifxyz --radius 12 --n 3 --seed 1 (test holes with known truth)
  vc-holefill score  FILLED.tifxyz TRUTH.tifxyz                        (wrong-sheet rate on the filled holes)
  vc-holefill selftest                                                 (punch, fill, score on public segments)
"""
import os, sys, json, time, argparse, multiprocessing as mp
from concurrent.futures import ProcessPoolExecutor, as_completed
import numpy as np

from . import __version__
from . import mesh as M
from .presets import PRESETS
from .solver import TESTED, auto_T, frame_unknowns

_W = {}   # per-process state (mesh, volumes): each worker process opens its own HTTP session (never shared over fork)


def _init_worker(mesh_dir, vol_args):
    import os as _os
    for k in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'): _os.environ.setdefault(k, '1')
    from .volume import Vol
    P, valid, _, _ = M.load(mesh_dir)
    holes, _ = M.find_holes(valid)
    ct, ctl, pr, prl, cache = vol_args
    _W.update(P=P, valid=valid, holes=holes, vct=Vol(ct, ctl, cache), vpred=Vol(pr, prl, cache) if pr else None)


def _run_one(job):
    from .solver import solve_hole
    hole = _W['holes'] == job['id']
    try:
        r = solve_hole(_W['P'], _W['valid'], hole, _W['vct'], _W['vpred'], job['T'], lam=job['lam'],
                       method=job['method'], seed=job['seed'], min_ct_cover=job.get('min_ct_cover', 0.5),
                       legacy_frame=job.get('legacy_frame', False))
    except Exception as e:      # report, never crash the whole run
        import traceback
        return dict(id=job['id'], status='error', reason='%s: %s' % (type(e).__name__, e), trace=traceback.format_exc())
    r['id'] = job['id']
    r['stats']['peak_rss_gb'] = _peak_rss_gb()
    return r


def _peak_rss_gb():
    """peak resident memory of this process in GB (Linux: VmHWM; elsewhere, e.g. macOS: getrusage)"""
    try:
        with open('/proc/self/status') as fh:
            for line in fh:
                if line.startswith('VmHWM:'): return int(line.split()[1]) / 2 ** 20
    except OSError:
        pass
    import resource, sys
    m = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss      # bytes on macOS, KiB on Linux/BSD
    return m / 2 ** 30 if sys.platform == 'darwin' else m / 2 ** 20


def _parse_roi(s):
    if not s: return None
    a, b = s.split(','); r0, r1 = a.split(':'); c0, c1 = b.split(':')
    return int(r0), int(r1), int(c0), int(c1)


def _jump_frac(P, v, rr, cc, sc, sr):
    """geometric QA (not validated against truth): share of grid-neighbour pairs that involve a filled cell whose 3D
    distance exceeds 2x the grid spacing. A fill that stays on one sheet keeps neighbours ~1 spacing apart."""
    if len(rr) == 0: return None
    H, W = v.shape; filled = set(zip(rr.tolist(), cc.tolist())); n = big = 0
    for r, c in filled:
        for dr, dc, sp in ((0, 1, sc), (1, 0, sr), (0, -1, sc), (-1, 0, sr)):
            r2, c2 = r + dr, c + dc
            if not (0 <= r2 < H and 0 <= c2 < W) or not v[r2, c2]: continue
            if (r2, c2) in filled and (dr < 0 or dc < 0): continue      # count filled-filled pairs once
            n += 1; big += float(np.linalg.norm(P[r, c] - P[r2, c2])) > 2 * sp
    return big / n if n else None


def _rim_jump_frac(P, v, hm, sc, sr):
    """same measure on the INPUT mesh in a 2-cell ring around the hole: high values mean the original trace is already
    torn or folded around the hole (then the fill cannot be continuous with both sides)"""
    from scipy import ndimage as ni
    ys, xs = np.nonzero(hm); y0, y1, x0, x1 = max(ys.min() - 3, 0), ys.max() + 4, max(xs.min() - 3, 0), xs.max() + 4
    h = hm[y0:y1, x0:x1]; vv = v[y0:y1, x0:x1]; Q = P[y0:y1, x0:x1]
    ring = ni.binary_dilation(h, iterations=2) & vv & ~h; n = big = 0
    for ax, sp in ((1, sc), (0, sr)):
        a = [slice(None)] * 2; b = [slice(None)] * 2; a[ax] = slice(0, -1); b[ax] = slice(1, None); a = tuple(a); b = tuple(b)
        pr = ring[a] & ring[b]; n += int(pr.sum()); big += int((pr & (np.linalg.norm(Q[a] - Q[b], axis=-1) > 2 * sp)).sum())
    return big / n if n else None


def cmd_fill(a):
    t0 = time.time()
    if a.scroll:
        p = PRESETS[a.scroll]
        ct, ctl, pr, prl = p['ct'], p['ct_level'], p['pred'], p['pred_level']
        if not p['tested']: print('WARNING: %s is not among the scrolls where solver A was established; see README.' % a.scroll, file=sys.stderr)
    else:
        ct, ctl, pr, prl = None, 0, None, 0
    if a.volume: ct, ctl = a.volume, (a.volume_level if a.volume_level is not None else 0)
    if a.pred: pr, prl = a.pred, (a.pred_level if a.pred_level is not None else 0)
    if not ct: sys.exit('need --scroll or --volume')
    if not pr and a.method != 'S0':
        print('WARNING: no surface prediction given; solver A will use CT only (never tested).', file=sys.stderr)
    P, valid, dt, meta = M.load(a.mesh)
    sc, sr = M.spacing(P, valid)
    holes, info = M.find_holes(valid)
    roi = _parse_roi(a.roi); only = set(int(i) for i in a.holes.split(',')) if a.holes else None
    if a.only_mask:              # test mode: only the holes that lie inside a punch mask
        pm = np.load(a.only_mask).astype(bool)
        ids = set(np.unique(holes[pm]).tolist()) - {0}
        only = ids if only is None else (only & ids)
    jobs = []
    for h in info:
        y0, y1, x0, x1 = h['bbox']; h['T'] = auto_T(y1 - y0, x1 - x0) if a.T == 'auto' else float(a.T)
        h['unknowns'] = frame_unknowns(h['bbox'], valid.shape, h['T'])
        h['status'] = 'pending'; h['reason'] = ''
        if only is not None and h['id'] not in only: h['status'], h['reason'] = 'not_selected', 'not in --holes'
        elif roi and not (roi[0] <= h['centre'][0] < roi[1] and roi[2] <= h['centre'][1] < roi[3]):
            h['status'], h['reason'] = 'not_selected', 'centre outside --roi'
        elif h['cells'] < a.min_cells: h['status'], h['reason'] = 'skipped', 'smaller than --min-cells %d' % a.min_cells
        elif h['cells'] > a.max_cells:
            h['status'], h['reason'] = 'skipped', '%d cells > --max-cells %d (largest tested hole: %d cells)' % (h['cells'], a.max_cells, TESTED['max_cells'])
        elif h['unknowns'] > a.max_unknowns:
            h['status'], h['reason'] = 'skipped', 'frame %.1fM unknowns > --max-unknowns %.1fM (hole bbox too large or elongated; largest tested 8.2M)' % (h['unknowns'] / 1e6, a.max_unknowns / 1e6)
        else:
            jobs.append(dict(id=h['id'], T=h['T'], lam=a.lam, method=a.method, seed=a.seed, unknowns=h['unknowns'],
                             min_ct_cover=a.min_ct_cover, legacy_frame=a.legacy_frame))
    if a.max_holes is not None and len(jobs) > a.max_holes:     # keep the smallest holes
        keep = set(j['id'] for j in sorted(jobs, key=lambda j: (j['unknowns'], j['id']))[:a.max_holes])
        for h in info:
            if h['status'] == 'pending' and h['id'] not in keep: h['status'], h['reason'] = 'not_selected', 'beyond --max-holes (smallest first)'
        jobs = [j for j in jobs if j['id'] in keep]
    print('mesh %s: %dx%d cells, spacing %.2f/%.2f vox (cols/rows), %d enclosed holes, %d to fill' % (
        a.mesh, *valid.shape, sc, sr, len(info), len(jobs)), flush=True)
    if a.dry_run:
        print(json.dumps(info, indent=1)); return
    part = os.path.join(a.out.rstrip('/') + '.parts'); os.makedirs(part, exist_ok=True)
    tag = '%s_%s_%s_%s%s' % (a.method, a.lam, a.seed, a.T, '_legacy' if a.legacy_frame else '')
    results = {}
    todo = []
    for j in jobs:
        f = os.path.join(part, 'hole%05d_%s.npz' % (j['id'], tag))
        if a.resume and os.path.exists(f):
            z = np.load(f, allow_pickle=True); results[j['id']] = z['r'].item()
        else: todo.append(j)
    small = [j for j in todo if j['unknowns'] <= a.big_unknowns]; big = [j for j in todo if j['unknowns'] > a.big_unknowns]
    vol_args = (ct, ctl, pr, prl, a.cache)
    ctx = mp.get_context('spawn')
    for group, nw, per in ((small, a.workers, 10), (big, a.big_workers, 1)):
        if not group: continue
        with ProcessPoolExecutor(max_workers=nw, mp_context=ctx, initializer=_init_worker, initargs=(a.mesh, vol_args),
                                 max_tasks_per_child=per) as ex:
            futs = {ex.submit(_run_one, j): j for j in sorted(group, key=lambda j: j['id'])}
            for fu in as_completed(futs):
                r = fu.result(); results[r['id']] = r
                try:            # checkpoint for --resume; a failed write (e.g. disk full) must not stop the run
                    np.savez(os.path.join(part, 'hole%05d_%s.npz' % (r['id'], tag)), r=np.array(r, dtype=object))
                except OSError as e:
                    print('warning: could not save checkpoint for hole %d: %s' % (r['id'], e), file=sys.stderr, flush=True)
                    try: os.remove(os.path.join(part, 'hole%05d_%s.npz' % (r['id'], tag)))
                    except OSError: pass
                s = r.get('stats', {})
                print('hole %d: %s %s %.0fs' % (r['id'], r['status'], r.get('reason', ''), s.get('sec', 0)), flush=True)
    layer = np.zeros(valid.shape, np.uint8); Pout = P.copy(); vout = valid.copy()
    for h in info:
        hm = holes == h['id']
        if h['status'] in ('skipped',): layer[hm] = 3
        r = results.get(h['id'])
        if r is None: continue
        h['status'] = r['status']; h['reason'] = r.get('reason', ''); h['stats'] = r.get('stats', {})
        if r['status'] != 'filled': layer[hm] = 3; continue
        rr, cc = r['cells']; X = r['X']; ok = np.isfinite(X).all(1)
        Pout[rr[ok], cc[ok]] = X[ok]; vout[rr[ok], cc[ok]] = True; layer[rr[ok], cc[ok]] = 1; layer[rr[~ok], cc[~ok]] = 2
        h['filled_cells'] = int(ok.sum()); h['empty_cells'] = int((~ok).sum())
        h['qa_jump_frac'] = _jump_frac(Pout, vout, rr[ok], cc[ok], sc, sr)
        h['qa_discontinuous'] = bool(h['qa_jump_frac'] is not None and h['qa_jump_frac'] > a.qa_jump)
        h['qa_rim_jump_frac'] = _rim_jump_frac(P, valid, holes == h['id'], sc, sr)
        if h['qa_discontinuous']: layer[rr[ok], cc[ok]] = 4
    extra = dict(version=__version__, solver='A (RGT least squares, harmonic rim level)', method=a.method, lam=a.lam,
                 seed=a.seed, T=a.T, legacy_frame=a.legacy_frame, ct=ct, ct_level=ctl, pred=pr, pred_level=prl, fill_layer=M.FILL_LAYER,
                 fill_codes=M.CODES, input_scale=meta.get('scale'), measured_spacing_vox=[sc, sr])
    sc2, sr2 = M.write(a.mesh, a.out, Pout, vout, dt, meta, layer, extra, compress=a.compress)
    summ = dict(mesh=os.path.abspath(a.mesh), out=os.path.abspath(a.out), version=__version__, grid=list(valid.shape),
                spacing_vox=[sc, sr], meta_scale_in=meta.get('scale'), meta_scale_out=[1 / sc2, 1 / sr2],
                holes_found=len(info), holes_filled=sum(1 for h in info if h['status'] == 'filled'),
                holes_skipped=sum(1 for h in info if h['status'] == 'skipped'),
                holes_not_selected=sum(1 for h in info if h['status'] == 'not_selected'),
                holes_error=sum(1 for h in info if h['status'] == 'error'),
                cells_filled=int(((layer == 1) | (layer == 4)).sum()), cells_filled_flagged=int((layer == 4).sum()), cells_left_empty=int((layer == 2).sum()),
                cells_in_skipped_holes=int((layer == 3).sum()),
                holes_qa_discontinuous=sum(1 for h in info if h.get('qa_discontinuous')), wall_sec=time.time() - t0, settings=extra, holes=info)
    json.dump(summ, open(os.path.join(a.out, 'holes.json'), 'w'), indent=1, default=lambda o: o.tolist() if hasattr(o, 'tolist') else str(o))
    print('done: %d/%d holes filled (%d flagged discontinuous), %d cells filled, %d skipped holes, %.0f s -> %s' % (
        summ['holes_filled'], len(info), summ['holes_qa_discontinuous'], summ['cells_filled'], summ['holes_skipped'], summ['wall_sec'], a.out), flush=True)


def cmd_punch(a):
    """disks of radius r cells in fully valid windows (margin 2), >= 6 cells apart; for testing only"""
    P, valid, dt, meta = M.load(a.mesh)
    H, W = valid.shape; rng = np.random.default_rng(a.seed); r = a.radius
    yy, xx = np.mgrid[-r:r + 1, -r:r + 1]; disk = yy ** 2 + xx ** 2 <= r * r
    avoid = np.zeros_like(valid)
    if a.avoid_holes:            # keep test holes away from existing holes (>= 6 cells)
        holes, _ = M.find_holes(valid); from scipy import ndimage as ni
        avoid = ni.binary_dilation(holes > 0, iterations=6)
    mask = np.zeros_like(valid); cents = []; tries = 0
    while len(cents) < a.n and tries < 200000:
        tries += 1
        cy, cx = int(rng.integers(r + 2, H - r - 2)), int(rng.integers(r + 2, W - r - 2))
        win = (slice(cy - r - 2, cy + r + 3), slice(cx - r - 2, cx + r + 3))
        if not valid[win].all() or avoid[win].any(): continue
        if any((cy - p) ** 2 + (cx - q) ** 2 < (2 * r + 6) ** 2 for p, q in cents): continue
        cents.append((cy, cx)); mask[cy - r:cy + r + 1, cx - r:cx + r + 1] |= disk
    v2 = valid & ~mask
    os.makedirs(a.out, exist_ok=True)
    for i, c in enumerate('xyz'):
        arr = P[..., i].astype(dt); arr[~v2] = -1
        import tifffile; tifffile.imwrite(os.path.join(a.out, c + '.tif'), arr)
    json.dump(meta, open(os.path.join(a.out, 'meta.json'), 'w'), indent=1)
    np.save(a.out.rstrip('/') + '.punchmask.npy', mask)
    json.dump(dict(src=os.path.abspath(a.mesh), seed=a.seed, radius=r, centres=cents), open(a.out.rstrip('/') + '.punch.json', 'w'))
    print('punched %d holes of radius %d: %s' % (len(cents), r, cents))


def score(filled_dir, truth_dir, mask=None, thr=8.0):
    """wrong-sheet rate on hole cells: |(X - truth) . truth normal| > thr vox, or no fill = wrong (as the research scorer)"""
    from .core import cell_normals
    from scipy import ndimage as ni
    U, vu, _, _ = M.load(truth_dir); F, vf, _, _ = M.load(filled_dir)
    if mask is None:          # every cell that was a hole in the input (filled, left empty or skipped)
        import tifffile
        mask = tifffile.imread(os.path.join(filled_dir, M.FILL_LAYER)) > 0
    nU = cell_normals(U, vu)
    ok = mask & vu & np.isfinite(nU).all(-1)
    e = np.abs(((F - U) * nU).sum(-1)); e[~vf] = np.inf; e[~np.isfinite(e)] = np.inf
    lab, n = ni.label(mask)
    per = []
    for i in range(1, n + 1):
        m = (lab == i) & ok
        if m.any(): per.append(dict(hole=i, cells=int(m.sum()), wrong8=float((e[m] > thr).mean()), on3=float((e[m] <= 3).mean()),
                                   median_err=float(np.median(e[m]))))
    return dict(cells=int(ok.sum()), wrong8=float((e[ok] > thr).mean()) if ok.any() else None,
                on3=float((e[ok] <= 3).mean()) if ok.any() else None, holes=per)


def cmd_score(a):
    mask = np.load(a.mask) if a.mask else None
    r = score(a.filled, a.truth, mask)
    print(json.dumps(r, indent=1))
    if a.json: json.dump(r, open(a.json, 'w'), indent=1)


def cmd_render(a):
    from .volume import Vol
    from .render import render
    p = PRESETS[a.scroll] if a.scroll else None
    ct = a.volume or p['ct']; lvl = a.volume_level if a.volume_level is not None else (p['ct_level'] if p else 0)
    ids = render(a.filled, a.png, Vol(ct, lvl, a.cache), holes=[int(i) for i in a.holes.split(',')] if a.holes else None, n=a.n)
    print('rendered holes', ids, '->', a.png)


def main(argv=None):
    ap = argparse.ArgumentParser(prog='vc-holefill', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--version', action='version', version=__version__)
    sp = ap.add_subparsers(dest='cmd', required=True)
    f = sp.add_parser('fill', help='detect and fill enclosed holes')
    f.add_argument('mesh'); f.add_argument('out')
    f.add_argument('--scroll', choices=sorted(PRESETS), help='volume + prediction preset (public bucket)')
    f.add_argument('--volume', help='CT OME-Zarr v2 (uint8): https URL, s3:// URL, public-bucket key or local path')
    f.add_argument('--volume-level', type=int, default=None)
    f.add_argument('--pred', help='surface prediction OME-Zarr v2 (uint8, same voxel frame as the CT level)')
    f.add_argument('--pred-level', type=int, default=None)
    f.add_argument('--max-cells', type=int, default=TESTED['max_cells'], help='skip holes with more cells (default: largest tested, 1961)')
    f.add_argument('--min-cells', type=int, default=1)
    f.add_argument('--max-unknowns', type=float, default=TESTED['max_unknowns'], help='skip holes whose solver frame is larger (memory; 8.3e6 ~ 4.5 GB)')
    f.add_argument('--roi', help='only holes whose centre is in rows r0:r1, cols c0:c1, e.g. 0:200,100:500')
    f.add_argument('--holes', help='comma-separated hole ids (from --dry-run)')
    f.add_argument('--only-mask', help='testing: fill only holes that overlap this punch mask (.npy from punch)')
    f.add_argument('--max-holes', type=int, default=None, help='fill at most N holes (smallest frames first)')
    f.add_argument('--T', default='auto', help="frame half-height in voxels: 'auto' (64 for holes <= 25 cells across, else 96) or a number")
    f.add_argument('--lam', type=float, default=1e-6)
    f.add_argument('--method', default='A', choices=['A', 'S0', 'Ashuf'], help='A (default). S0 = smooth rim interpolation (baseline), Ashuf = shuffled-normal control')
    f.add_argument('--seed', type=int, default=0)
    f.add_argument('--legacy-frame', action='store_true',
                   help='reproduce the research code exactly: other invalid cells inside a hole box are pinned at 0 (bug; bends the frame)')
    f.add_argument('--min-ct-cover', type=float, default=0.5,
                   help='skip a hole if less than this share of its solver block has CT > 0 (outside the scan, or mostly masked air at the outer wrap; untested there)')
    f.add_argument('--workers', type=int, default=1, help='parallel processes for holes with frames <= --big-unknowns')
    f.add_argument('--big-unknowns', type=float, default=3e6, help='frames above this run --big-workers at a time (memory)')
    f.add_argument('--big-workers', type=int, default=1)
    f.add_argument('--cache', default=None, help='chunk cache dir (default ~/.cache/vc-holefill or $VC_HOLEFILL_CACHE)')
    f.add_argument('--resume', action='store_true', help='reuse per-hole results in OUT.parts/')
    f.add_argument('--compress', action='store_true', help='zlib-compress output tifs (default: uncompressed like public meshes)')
    f.add_argument('--qa-jump', type=float, default=0.05, help='flag a filled hole as discontinuous in holes.json if more than this share of its neighbour pairs are > 2 spacings apart')
    f.add_argument('--dry-run', action='store_true', help='list holes and decisions, solve nothing')
    f.set_defaults(func=cmd_fill)
    p = sp.add_parser('punch', help='punch test holes (disks) into a valid area of a mesh')
    p.add_argument('mesh'); p.add_argument('out'); p.add_argument('--radius', type=int, default=12); p.add_argument('--n', type=int, default=3)
    p.add_argument('--seed', type=int, default=1); p.add_argument('--avoid-holes', action='store_true')
    p.set_defaults(func=cmd_punch)
    s = sp.add_parser('score', help='wrong-sheet rate of a filled mesh against an unpunched truth mesh')
    s.add_argument('filled'); s.add_argument('truth'); s.add_argument('--mask', help='punchmask .npy (default: cells marked in holefill.tif)')
    s.add_argument('--json'); s.set_defaults(func=cmd_score)
    r = sp.add_parser('render', help='before/after PNG of filled holes from the CT (needs pillow)')
    r.add_argument('filled'); r.add_argument('png'); r.add_argument('--scroll', choices=sorted(PRESETS)); r.add_argument('--volume')
    r.add_argument('--volume-level', type=int, default=None); r.add_argument('--holes'); r.add_argument('--n', type=int, default=4)
    r.add_argument('--cache', default=None); r.set_defaults(func=cmd_render)
    t = sp.add_parser('selftest', help='punch holes in public segments, fill, score (downloads ~1 GB, ~10 min on 2 cores)')
    t.add_argument('--work', default='vc-holefill-selftest'); t.add_argument('--workers', type=int, default=2)
    t.add_argument('--quick', action='store_true', help='one segment, 2 holes')
    t.set_defaults(func=lambda a: __import__('vc_holefill.selftest', fromlist=['run']).run(a))
    a = ap.parse_args(argv)
    a.func(a)


if __name__ == '__main__':
    main()
