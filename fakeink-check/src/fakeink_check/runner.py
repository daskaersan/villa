"""prepare (fetch + libraries + paired stacks), run a model adapter on every stack, score, controls."""
import json, os, time
import numpy as np
from . import core, fetch

HERE = os.path.dirname(os.path.abspath(__file__))
SHIFTS = ((0.5, 0.0), (0.0, 0.5), (0.5, 0.5))   # shifted-label control: rolls of the scored mask by half its height / width (480 / 320 px on the 960 x 640 scored area)


def log_to(fn):
    def log(*a):
        s = time.strftime('%H:%M:%S ') + ' '.join(str(x) for x in a); print(s, flush=True)
        if fn:
            with open(fn, 'a') as f: f.write(s + '\n')
    return log


def expected_pairs():
    fn = os.path.join(HERE, 'data', 'pairs_sha256.json')
    return json.load(open(fn)) if os.path.exists(fn) else {}


def _make_worker(args):
    cache, ks = args
    lib = core.load_lib(f'{cache}/lib.npz'); out = []
    for k in ks:
        info = core.make_host(lib, f'{cache}/windows/host_{k:02d}.npy', k, f'{cache}/pairs')
        json.dump(info, open(f'{cache}/pairs/h{k:02d}.json', 'w'), indent=1); out.append(info)
    return out


def prepare(cache, jobs=2, hosts=range(16), log=print, verify=True):
    """idempotent: fetch windows (sha256-checked), build the libraries once, make the paired stacks once (sha256-checked)."""
    t0 = time.time(); os.makedirs(f'{cache}/pairs', exist_ok=True)
    files = fetch.fetch_all(cache, log=log, verify=verify)
    if not os.path.exists(f'{cache}/lib.npz'):
        log('building ink / sham residual libraries from 14 labelled PHerc0009B windows (~6 min)')
        core.build_libs([files[f'donor_{i:02d}'] for i in range(14)], f'{cache}/lib.npz', log=log)
    todo = [k for k in hosts if not all(os.path.exists(f'{cache}/pairs/h{k:02d}_{a}.npy') for a in ('mask', 'unpasted', 'ink', 'sham'))
            or not os.path.exists(f'{cache}/pairs/h{k:02d}.json')]
    if todo:
        log(f'making paired stacks for {len(todo)} hosts ({jobs} processes, ~45 s per host per process, ~3 GB RAM each)')
        groups = [todo[i::jobs] for i in range(jobs)]
        if jobs > 1:
            import multiprocessing as mp
            with mp.get_context('spawn').Pool(jobs) as p: p.map(_make_worker, [(cache, g) for g in groups if g])
        else: _make_worker((cache, todo))
    exp = expected_pairs(); bad = []
    if verify and exp:
        for k in hosts:
            info = json.load(open(f'{cache}/pairs/h{k:02d}.json'))
            for a, s in info['sha256'].items():
                if exp.get(f'h{k:02d}_{a}') not in (None, s): bad.append(f'h{k:02d}_{a}')
        if bad: raise RuntimeError(f'paired stacks differ from the reference build: {bad} (library or synthink changed?)')
        log(f'paired stacks match the reference sha256 ({len(hosts) * 4} arrays)')
    log(f'prepare done in {time.time() - t0:.0f} s'); return files


# --------------------------------------------------------------------------------------------------------- inference
_A = None


def _init(spec, opts, threads):
    global _A
    try:
        import torch; torch.set_num_threads(threads)
    except ImportError: pass
    from .adapters import get_adapter
    _A = get_adapter(spec, opts); _A.load()


def _host_job(args):
    cache, mapdir, k, variants = args; P = f'{cache}/pairs'; cache_t = {}; done = []
    stacks = {a: np.load(f'{P}/h{k:02d}_{a}.npy') for a in core.ARMS}
    for arm, rev in variants:
        fn = f'{mapdir}/h{k:02d}_{arm}{"_rev" if rev else ""}.map.npy'
        if os.path.exists(fn): continue
        t = time.time(); st = stacks[arm][::-1] if rev else stacks[arm]
        ctx = dict(host=k, arm=arm, reversed=rev, tile_cache=cache_t, unpasted=stacks['unpasted'])
        m = np.asarray(_A.predict(np.ascontiguousarray(st), ctx), np.float32)
        assert m.shape == st.shape[1:], (m.shape, st.shape)
        np.save(fn + '.tmp.npy', m.astype(np.float16)); os.replace(fn + '.tmp.npy', fn)
        done.append(dict(host=k, arm=arm, rev=rev, sec=round(time.time() - t, 1), tiles_run=ctx.get('tiles_run'), tiles_total=ctx.get('tiles_total')))
    return done


def run_maps(spec, opts, cache, mapdir, hosts=range(16), reversed_control=False, jobs=4, threads=1, log=print):
    os.makedirs(mapdir, exist_ok=True)
    variants = [(a, False) for a in core.ARMS] + ([('ink', True), ('sham', True)] if reversed_control else [])
    work = [(cache, mapdir, k, variants) for k in hosts
            if not all(os.path.exists(f'{mapdir}/h{k:02d}_{a}{"_rev" if r else ""}.map.npy') for a, r in variants)]
    log(f'{spec}: {len(work)} hosts to run x {len(variants)} stacks, {jobs} worker(s) x {threads} thread(s)')
    t0 = time.time(); stats = []
    if jobs > 1 and len(work) > 1:
        import multiprocessing as mp
        with mp.get_context('spawn').Pool(jobs, initializer=_init, initargs=(spec, opts, threads)) as p:
            for d in p.imap_unordered(_host_job, work):
                stats += d
                for r in d: log(f"  host {r['host']:02d} {r['arm']}{' reversed' if r['rev'] else ''}: {r['sec']} s"
                                + (f", tiles run {r['tiles_run']}/{r['tiles_total']}" if r['tiles_total'] else ''))
    else:
        _init(spec, opts, threads)
        for w in work:
            d = _host_job(w); stats += d
            for r in d: log(f"  host {r['host']:02d} {r['arm']}{' reversed' if r['rev'] else ''}: {r['sec']} s")
    wall = time.time() - t0; log(f'inference wall time {wall:.0f} s'); return dict(wall_s=wall, maps=stats)


# --------------------------------------------------------------------------------------------------------- controls
def shifted_label(mapdir, maskdir, margin=128):
    """AUC of the ink and sham maps against the host's own stroke mask rolled by half a window (3 fixed shifts, averaged).
    The mask no longer sits on the pasted strokes, so a model that reads the strokes should be at chance here: ink should
    no longer beat sham."""
    names = sorted({os.path.basename(f)[:3] for f in __import__('glob').glob(f'{maskdir}/h??_mask.npy')})
    c = (slice(margin, -margin), slice(margin, -margin)); A = {'ink': [], 'sham': [], 'unpasted': []}
    for h in names:
        m = np.load(f'{maskdir}/{h}_mask.npy')[c][::2, ::2]
        for arm in A:
            p = np.load(f'{mapdir}/{h}_{arm}.map.npy')[c].astype(np.float32)[::2, ::2]
            A[arm].append(float(np.mean([core.auc(p, np.roll(m, (int(fy * m.shape[0]), int(fx * m.shape[1])), (0, 1))) for fy, fx in SHIFTS])))
    A = {a: np.array(v) for a, v in A.items()}
    return dict(n=len(names), mean={a: float(v.mean()) for a, v in A.items()}, ink_gt_sham=int((A['ink'] > A['sham']).sum()),
                gap=float((A['ink'] - A['sham']).mean()), per_host={a: [round(float(x), 4) for x in v] for a, v in A.items()})


def reversed_stack(mapdir, maskdir, margin=128):
    """ink vs sham on the layer-flipped stacks (same masks, same AUC, no permutation test)."""
    names = sorted({os.path.basename(f)[:3] for f in __import__('glob').glob(f'{maskdir}/h??_mask.npy')})
    c = (slice(margin, -margin), slice(margin, -margin)); A = {'ink': [], 'sham': []}
    for h in names:
        m = np.load(f'{maskdir}/{h}_mask.npy')[c][::2, ::2]
        for arm in A: A[arm].append(core.auc(np.load(f'{mapdir}/{h}_{arm}_rev.map.npy')[c].astype(np.float32)[::2, ::2], m))
    A = {a: np.array(v) for a, v in A.items()}
    return dict(n=len(names), mean={a: float(v.mean()) for a, v in A.items()}, ink_gt_sham=int((A['ink'] > A['sham']).sum()),
                gap=float((A['ink'] - A['sham']).mean()), per_host={a: [round(float(x), 4) for x in v] for a, v in A.items()})
