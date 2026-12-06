# control: rotate the in-plane frame by 30 deg; a real strand pair must follow (theta0 shifts by 30), a grid artefact stays.
import sys, json, numpy as np, warnings; warnings.simplefilter('ignore')
import fp, pts, meas
scroll = sys.argv[1]; P = pts.points(scroll, 40); rows = [json.loads(l) for l in open(f'./fpwork/res/{scroll}_L1.jsonl')]; base = {r['i']: r for r in rows if 'fail' not in r}
out = []
for i in list(base)[:int(sys.argv[2])]:
    r = fp.patch(scroll, P[i]['c'], level=1, N=512, nuv=440, nt=140, rot=30.0)
    tr = r and fp.track(r['Qf'], half=16); m = tr and meas.measure2(tr['Qs'], tr['valid'], tr['tau'], r['vox'], tr['air'], tr['pap'])
    if not m: continue
    out.append(dict(i=i, theta0=base[i]['theta0'], theta0_rot=m['theta0'], pair=base[i]['pair_strength'], pair_rot=m['pair_strength'])); print(out[-1], flush=True)
json.dump(out, open(f'./fpwork/res/rotctl_{scroll}.json', 'w'))
