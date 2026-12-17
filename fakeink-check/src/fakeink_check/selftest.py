"""Self-test on synthetic data only (no download, no network model): checks that the harness gives the expected verdicts.
  toy-density  (sees a thin dense crust 1-3 layers inside the face)  -> PASS, shifted-label control OK
  toy-noise    (random map)                                          -> FAIL E2
  toy-any-edit (fires on any edit of the papyrus, ink or sham)       -> FAIL E1
Same synthetic data as next-steps/fakeink-check/fakeink_check.py selftest (2026-12-13): 3 labelled synthetic stacks with a
crust under random strokes build the libraries; 8 fresh synthetic hosts (109 x 512 x 512, 8 um strokes) get the pastes."""
import json, os, time
import numpy as np
from scipy.ndimage import gaussian_filter
from . import core, runner
from .controls import judge_controls
from .synthink.strokes import Scene
from .synthink.exemplar import build_residual_library

EXPECT = {'toy-density': 'PASS', 'toy-noise': 'FAIL E2', 'toy-any-edit': 'FAIL E1'}


def _synthetic_stack(rng, L=109, H=512, W=512, face=62.0):
    yy, xx = np.mgrid[:H, :W]; fz = face + 3 * np.sin(xx / 90.0) + 2 * np.cos(yy / 70.0)
    tex = gaussian_filter(rng.normal(0, 1, (H, W)), (1, 12)); tex = 12 * tex / tex.std()
    z = np.arange(L)[:, None, None]; edge = 1 / (1 + np.exp((z - fz[None]) / 0.8))
    v = 40 + (110 + tex[None]) * edge + rng.normal(0, 4, (L, H, W))
    return np.clip(v, 0, 255).astype(np.uint8), fz


def _add_crust(v, fz, mask, amp=18.0):
    z = np.arange(v.shape[0])[:, None, None]; prof = np.exp(-0.5 * ((z - (fz[None] - 2)) / 1.2) ** 2)
    m = gaussian_filter(mask.astype(np.float32), 1.5)
    return np.clip(v + amp * prof * m[None], 0, 255).astype(np.uint8)


def selftest(work, log=print):
    t0 = time.time(); rng = np.random.default_rng(1); os.makedirs(f'{work}/pairs', exist_ok=True)
    stacks, labs, sups = [], [], []
    for i in range(3):
        v, fz = _synthetic_stack(rng); s = Scene((512, 512), 8.0, 100 + i); s.add_strokes(10, length=(800., 3000.)); lab = s.render()['cover'] > 0.5
        stacks.append(_add_crust(v, fz, lab)); labs.append(lab); sups.append(np.ones_like(lab))
    lib = dict(ink=build_residual_library(stacks, labs, sups, erode=2), sham=build_residual_library(stacks, labs, sups, erode=2, sham=True))
    assert lib['ink'] and lib['sham'], 'library empty'
    core.save_lib(f'{work}/lib.npz', lib); lib = core.load_lib(f'{work}/lib.npz')
    for k in range(8):
        v, _ = _synthetic_stack(rng); fn = f'{work}/host{k:02d}.npy'; np.save(fn, v)
        core.make_host(lib, fn, k, f'{work}/pairs', scene_px_um=8.0, n_strokes=8)
    log(f'synthetic libraries and 8 paired hosts made in {time.time() - t0:.0f} s')
    ok = True; out = {}
    for name, exp in EXPECT.items():
        md = f'{work}/maps_{name}'
        runner.run_maps(name, {}, work, md, hosts=range(8), reversed_control=(name == 'toy-density'), jobs=1, log=lambda *a: None)
        res = core.score(md, f'{work}/pairs', margin=32); s = res['summary']
        ctl = judge_controls(s, {'shifted_label': runner.shifted_label(md, f'{work}/pairs', margin=32),
                                 **({'reversed_stack': runner.reversed_stack(md, f'{work}/pairs', margin=32)} if name == 'toy-density' else {})})
        got = 'PASS' if s['verdict'].startswith('PASS') else s['verdict'][:7]; good = got == exp
        if name == 'toy-density': good = good and ctl['shifted_label']['result'] == 'OK'
        ok &= good; out[name] = dict(summary=s, controls=ctl, expected=exp, got=got, ok=good)
        log(f"{name:13s} expected {exp:8s} got {s['verdict']:45s} ink>sham {s['ink_gt_sham']}/{s['n']}  means "
            + ' '.join(f"{a} {v:.3f}" for a, v in s['mean'].items()) + ('  [ok]' if good else '  [WRONG]'))
        for c, v in ctl.items(): log(f"{'':13s} control {c}: {v['result']} ({v['summary']})")
    out['ok'] = ok; out['seconds'] = time.time() - t0; json.dump(out, open(f'{work}/SELFTEST.json', 'w'), indent=1)
    log(f"SELFTEST {'PASSED' if ok else 'FAILED'} in {out['seconds']:.0f} s"); return ok
