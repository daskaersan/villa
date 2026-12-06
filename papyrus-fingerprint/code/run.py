# usage: run.py SCROLL NPTS [nproc] [level]   -> ./fpwork/res/SCROLL.jsonl (one line per patch)
import sys, os, json, time, numpy as np, multiprocessing as mp
import fp, pts, meas
OUT = os.environ.get('FP_OUT', './fpwork/res'); VI = int(os.environ.get('FP_VI', '0')); LEVEL = int(sys.argv[4]) if len(sys.argv) > 4 else 1; FINE0 = LEVEL == 0 and not os.environ.get('FP_COARSE')
def one(a):
    scroll, i, p = a; t0 = time.time()
    try:
        r = fp.patch(scroll, p['c'], level=LEVEL, N=512, nuv=440, nt=200 if FINE0 else 140, vi=VI)
        if r is None: return dict(scroll=scroll, i=i, fail='masked', **p)
        tr = fp.track(r['Qf'], half=30 if FINE0 else 16, win=5 if FINE0 else 3)
        if tr is None: return dict(scroll=scroll, i=i, fail='track', **p)
        os.makedirs(f'{OUT}/qs', exist_ok=True); np.savez_compressed(f'{OUT}/qs/{scroll}_L{LEVEL}_{i:03d}.npz', Qs=tr['Qs'].astype(np.float16), valid=tr['valid'], tau=tr['tau'], vox=r['vox'], air=tr['air'], pap=tr['pap'], s=tr['s'].astype(np.float16))
        m = meas.measure2(tr['Qs'], tr['valid'], tr['tau'], r['vox'], tr['air'], tr['pap'])
        if m is None: return dict(scroll=scroll, i=i, fail='valid', valid=float(tr['valid'].mean()), **p)
        try:
            from PIL import Image
            h = len(tr['tau']) // 2; im = np.nanmean(tr['Qs'][:, :, h - 2:h + 3], 2); lo_, hi_ = np.nanpercentile(im, [2, 98]); os.makedirs(f'{OUT}/img', exist_ok=True)
            Image.fromarray(np.nan_to_num(np.clip((im - lo_) / (hi_ - lo_ + 1e-9), 0, 1) * 255).astype(np.uint8)).save(f'{OUT}/img/{scroll}_L{LEVEL}_{i:03d}.jpg', quality=80)
        except Exception: pass
        ry, rx = p['c'][1] - p['centre'][0], p['c'][2] - p['centre'][1]; out_sign = float(np.sign(r['t'][1] * ry + r['t'][2] * rx))   # +1: tau grows outward
        rough = float(np.nanstd(tr['s'][tr['valid']])) * r['vox']
        return dict(scroll=scroll, i=i, vox=r['vox'], coh=r['coh'], t=[float(x) for x in r['t']], v=[float(x) for x in r['v']], out_sign=out_sign, valid=float(tr['valid'].mean()),
                    air=tr['air'], pap=tr['pap'], rough_um=rough, secs=time.time() - t0, **p, **m)
    except Exception as e: return dict(scroll=scroll, i=i, fail=repr(e)[:200], **p)
if __name__ == '__main__':
    scroll = sys.argv[1]; n = int(sys.argv[2]); os.makedirs(OUT, exist_ok=True); f = f'{OUT}/{scroll}_L{LEVEL}.jsonl'
    done = {json.loads(l)['i'] for l in open(f)} if os.path.exists(f) else set()
    P = pts.points(scroll, n, vi=VI); todo = [(scroll, i, p) for i, p in enumerate(P) if i not in done]
    with mp.Pool(int(sys.argv[3]) if len(sys.argv) > 3 else 2, maxtasksperchild=4) as pool, open(f, 'a') as fh:
        it = pool.imap_unordered(one, todo)
        for _ in todo:
            try: r = it.next(timeout=900)
            except Exception as e: print(scroll, 'pool timeout/stop', repr(e)[:80], flush=True); pool.terminate(); break
            fh.write(json.dumps(r) + '\n'); fh.flush(); print(scroll, r['i'], r.get('fail') or (round(r['thickness']['fwhm_um'], 1), round(r['valid'], 2), round(r['secs'])), flush=True)
