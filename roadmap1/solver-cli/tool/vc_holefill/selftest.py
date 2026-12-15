"""vc-holefill selftest: punch r=12 disks into two public segments, fill with solver A and with the S0 baseline, score
against the unpunched mesh. Frozen expectation (PREREG.md, check S): pooled A wrong-sheet within 3 points of 1.3% (the
published small-hole value) and S0 at least 10 points worse than A."""
import os, json, subprocess, sys
import numpy as np
import requests

B = 'https://vesuvius-challenge-open-data.s3.amazonaws.com/'
SEGMENTS = [
    ('PHerc0139', 'PHerc0139/segments/20260210000000-w058_2026021020/mesh/20260210000000-on-20250728140407-9.362um-t2.tifxyz/'),
    ('PHerc0814', 'PHerc0814/segments/20250930083742-auto_grown_20250930083742882/mesh/20250930083742-on-20250804134230-9.362um.tifxyz/'),
]
EXPECT_A, TOL, S0_MARGIN = 0.013, 0.03, 0.10


def _fetch(key, out):
    os.makedirs(out, exist_ok=True)
    with requests.Session() as s:
        for f in ('x.tif', 'y.tif', 'z.tif', 'meta.json'):
            p = os.path.join(out, f)
            if os.path.exists(p): continue
            r = s.get(B + key + f, timeout=300); r.raise_for_status(); open(p, 'wb').write(r.content)


def _cli(*args):
    cmd = [sys.executable, '-m', 'vc_holefill'] + [str(x) for x in args]
    print('+', ' '.join(cmd), flush=True); subprocess.run(cmd, check=True)


def run(a):
    from .cli import score
    w = a.work; os.makedirs(w, exist_ok=True)
    segs = SEGMENTS[:1] if a.quick else SEGMENTS; n = 2 if a.quick else 3
    res = dict(segments=[], expectation=dict(A_within=[EXPECT_A - TOL, EXPECT_A + TOL], S0_minus_A_at_least=S0_MARGIN))
    tot = {}
    for sc, key in segs:
        d = os.path.join(w, sc); truth = os.path.join(d, 'truth.tifxyz'); _fetch(key, truth)
        pun = os.path.join(d, 'punched.tifxyz')
        _cli('punch', truth, pun, '--radius', 12, '--n', n, '--seed', 1, '--avoid-holes')
        mask = pun + '.punchmask.npy'; seg = dict(scroll=sc, key=key)
        for m in ('A', 'S0'):
            out = os.path.join(d, 'fill_%s.tifxyz' % m)
            _cli('fill', pun, out, '--scroll', sc, '--only-mask', mask, '--method', m, '--workers', a.workers, '--resume')
            r = score(out, truth, np.load(mask)); seg[m] = r
            c, wr = tot.get(m, (0, 0)); tot[m] = (c + r['cells'], wr + r['wrong8'] * r['cells'])
            print('%s %s: wrong-sheet %.1f%% on %d cells' % (sc, m, 100 * r['wrong8'], r['cells']), flush=True)
        res['segments'].append(seg)
    pooled = {m: wr / c for m, (c, wr) in tot.items()}; res['pooled_wrong8'] = pooled
    ok = abs(pooled['A'] - EXPECT_A) <= TOL and pooled['S0'] - pooled['A'] >= S0_MARGIN
    res['pass'] = bool(ok)
    json.dump(res, open(os.path.join(w, 'selftest.json'), 'w'), indent=1)
    print('SELFTEST %s: A %.1f%% (expected %.1f +- %.0f points), S0 %.1f%% -> %s' % (
        'PASS' if ok else 'FAIL', 100 * pooled['A'], 100 * EXPECT_A, 100 * TOL, 100 * pooled['S0'], os.path.join(w, 'selftest.json')))
    if not ok: sys.exit(1)
