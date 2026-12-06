# remeas.py RESDIR LEVEL : apply measure3 to every saved sheet -> RESDIR/m3_L{LEVEL}.jsonl
import sys, os, glob, json, numpy as np, multiprocessing as mp, warnings; warnings.simplefilter('ignore')
import meas3
D, LV = sys.argv[1], sys.argv[2]
def one(f):
    b = os.path.basename(f)[:-4]; scroll, _, i = b.rsplit('_', 2); d = np.load(f)
    try: r = meas3.measure3(d['Qs'], d['valid'], d['tau'], float(d['vox']), float(d['air']), float(d['pap']))
    except Exception as e: r = None
    s = d['s'].astype(np.float32); v = d['valid']
    return dict(scroll=scroll, i=int(i), ok=r is not None, vox=float(d['vox']), air=float(d['air']), pap=float(d['pap']), **(r or {}))
if __name__ == '__main__':
    fs = sorted(glob.glob(f'{D}/qs/*_L{LV}_*.npz'))
    with mp.Pool(4) as p, open(f'{D}/m3_L{LV}.jsonl', 'w') as fh:
        for r in p.imap_unordered(one, fs, chunksize=4): fh.write(json.dumps(r) + '\n')
    print('done', len(fs))
