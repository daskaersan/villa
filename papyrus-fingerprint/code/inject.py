# Fake-strand check: add synthetic strands at an unnatural angle (natural pair + 30 deg) into the un-flattened patch, rerun
# flattening, tracking and measurement, and see whether angle, line density and spacing come back.
# usage: inject.py SCROLL NPATCH  -> res/inject_SCROLL.json
import sys, os, json, numpy as np, warnings; warnings.simplefilter('ignore')
import fp, pts, meas
def run_from_Q(Q, vox):
    Qf, h = fp.flatten(Q); Qr, s1 = fp.refine(Qf); Qr, s2 = fp.refine(Qr, blk=16, rng=3); tr = fp.track(Qr, half=16)
    if tr is None: return None
    return dict(tr=tr, H=h + s1 + s2 + tr['s'])
def fake(shape, H, vox, theta, spacing_um, amp, rng, width_um=12.0, depth=1.0, dsig=1.5):
    nu, nv, nt = shape; uu, vv = np.meshgrid(np.arange(nu) - nu / 2, np.arange(nv) - nv / 2, indexing='ij'); th = np.radians(theta)
    p = (uu * np.cos(th) + vv * np.sin(th)) * vox; L = np.abs(p).max(); pos = []; x = -L
    while x < L: x += spacing_um * rng.uniform(0.6, 1.4); pos.append(x)
    pat = np.zeros((nu, nv), np.float32)
    for x in pos: pat += np.exp(-0.5 * ((p - x) / width_um) ** 2)
    tau = np.arange(nt)[None, None, :] - H[..., None]
    return amp * pat[..., None] * np.exp(-0.5 * ((tau - depth) / dsig) ** 2), len(pos) / (2 * L / 1000)
def at_angle(tr, vox, theta, sig):
    ins = slice(len(tr['tau']) // 2 - 3, len(tr['tau']) // 2 + 4); img = np.nanmean(tr['Qs'][:, :, ins], 2); O = []
    for i in range(ins.start, ins.stop):
        P = meas.spectrum(tr['Qs'][:, :, i], tr['valid'], vox); pc = np.sqrt(meas.PER[:-1] * meas.PER[1:]); O.append(P[:, (pc >= 60) & (pc <= 500)].mean(1))
    O = np.mean(O, 0); On = O / np.median(O); k = int(round((theta % 180) / 5)) % len(meas.TH)
    return dict(strength=float(On[[(k - 1) % 36, k, (k + 1) % 36]].mean()), **(meas.strands(img, tr['valid'], vox, theta, sig=sig) or {}))
if __name__ == '__main__':
    scroll = sys.argv[1]; n = int(sys.argv[2]); P = pts.points(scroll, 40); rng = np.random.default_rng(1); out = []
    for i in rng.permutation(len(P))[:n]:
        r = fp.patch(scroll, P[i]['c'], level=1, N=512, nuv=440, nt=140)
        if r is None: continue
        base = run_from_Q(r['Q'], r['vox'])
        if base is None: continue
        tr = base['tr']; m = meas.measure2(tr['Qs'], tr['valid'], tr['tau'], r['vox'], tr['air'], tr['pap'])
        if m is None: continue
        thf = m['theta0'] + 30; row = dict(i=int(i), theta0=m['theta0'], theta_fake=thf, noise=m['noise'], before=at_angle(tr, r['vox'], thf, m['noise']), levels={})
        for amp_frac in (0.4, 0.8):
            for sp in (150, 300):
                add, true_per_mm = fake(r['Q'].shape, base['H'], r['vox'], thf, sp, amp_frac * (tr['pap'] - tr['air']), rng)
                Q2 = r['Q'] + np.where(np.isfinite(r['Q']), add, 0); b2 = run_from_Q(Q2, r['vox'])
                if b2 is None: continue
                m2 = meas.measure2(b2['tr']['Qs'], b2['tr']['valid'], b2['tr']['tau'], r['vox'], b2['tr']['air'], b2['tr']['pap'])
                row['levels'][f'{amp_frac}_{sp}'] = dict(true_per_mm=true_per_mm, got=at_angle(b2['tr'], r['vox'], thf, m['noise']), theta0_after=m2 and m2['theta0'])
        out.append(row); print(json.dumps(row), flush=True)
    json.dump(out, open(f'./fpwork/res/inject_{scroll}.json', 'w'), indent=1)
