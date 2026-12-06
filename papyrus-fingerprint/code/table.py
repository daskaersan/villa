# per-scroll fingerprint table from a result dir: strand counter (run jsonl) + v3 texture/thickness (m3 jsonl). table.py DIR LEVEL
import sys, os, json, glob, numpy as np, collections
KEYS = ['pair', 'skew', 'ax_per_mm', 'ci_per_mm', 'ax_width', 'ci_width', 'rms_fine', 'rms_mid', 'rms_coarse', 'gap', 'level', 'fwhm', 'depth_contrast', 'rough', 'ax_out']
def patches(D, LV):
    m3 = {}
    if os.path.exists(f'{D}/m3_L{LV}.jsonl'):
        for l in open(f'{D}/m3_L{LV}.jsonl'):
            r = json.loads(l)
            if r['ok']: m3[(r['scroll'], r['i'])] = r
    by = collections.defaultdict(list)
    for f in sorted(glob.glob(f'{D}/PHerc*_L{LV}.jsonl')):
        for l in open(f):
            r = json.loads(l)
            if 'fail' in r or r['valid'] < 0.6: continue
            a, b = r['set_a'], r['set_b']; da = min(a['theta'] % 180, 180 - a['theta'] % 180); ax, ci = (a, b) if da < 45 else (b, a); m = m3.get((r['scroll'], r['i']))
            dd = (ax['depth'] - ci['depth']) * r['out_sign'] * r['vox'] if ax['depth'] is not None and ci['depth'] is not None else None
            by[r['scroll']].append(dict(i=r['i'], rfrac=r['rfrac'], zfrac=r['zfrac'], pair=r['pair_strength'], skew=min(r['theta0'] % 90, 90 - r['theta0'] % 90), ax_per_mm=ax.get('per_mm'), ci_per_mm=ci.get('per_mm'),
                ax_width=ax.get('width_um'), ci_width=ci.get('width_um'), rough=r['rough_um'], ax_out=dd,
                rms_fine=m and m['rms_fine'], rms_mid=m and m['rms_mid'], rms_coarse=m and m['rms_coarse'], gap=m and m['gap_frac'], level=m and m['level'], fwhm=m and m['thickness']['fwhm_um'], depth_contrast=m and m['thickness']['depth_contrast']))
    return by
def med(x):
    x = [v for v in x if v is not None and np.isfinite(v)]; return float(np.median(x)) if x else float('nan')
def table(D, LV):
    by = patches(D, LV); return {s: dict(n=len(P), **{k: med([p[k] for p in P]) for k in KEYS}) for s, P in by.items()}
if __name__ == '__main__':
    T = table(sys.argv[1], sys.argv[2]); print('scroll'.ljust(12), ' n', ' '.join(k[:9].rjust(9) for k in KEYS))
    for s in sorted(T): print(s.ljust(12), str(T[s]['n']).rjust(2), ' '.join(f'{T[s][k]:9.3f}' for k in KEYS))
    json.dump(T, open(f'{sys.argv[1]}/table_L{sys.argv[2]}.json', 'w'), indent=1)
