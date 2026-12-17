"""fakeink-check: does an ink model respond to realistic thin ink, and NOT to the act of pasting?

  fakeink-check run --model ink_canonical_2um --opt ckpt=r152_3ddec_v2_l5_epoch13.ckpt
  fakeink-check run --model my_adapter.py:MyModel --jobs 4
  fakeink-check selftest
  fakeink-check prepare            (fetch public windows + build libraries + paired stacks, no model)
  fakeink-check score --maps DIR   (re-score saved maps)
  fakeink-check list-models

Cache (windows, libraries, paired stacks; ~6.5 GB): --cache or $FAKEINK_CACHE or ~/.cache/fakeink-check.
"""
import argparse, json, os, platform, sys, time
from . import core, runner
from .controls import CONTROL_BARS, judge_controls

VERSION = '0.1.0'


def _opts(kv):
    out = {}
    for s in kv or []:
        k, v = s.split('=', 1); out[k] = v
    return out


def _report(res, ctl, timing, a, out):
    s = res['summary']; L = []
    L.append(f"fakeink-check {VERSION}  model {a.model}  hosts {s['n']}")
    L.append(f"VERDICT: {s['verdict']}")
    L.append(f"  E2 ink beats its sham in {s['ink_gt_sham']}/{s['n']} hosts (bar {s['E2_bar']}); mean gap {s['gap']:+.3f}")
    L.append(f"  E1 sham vs untouched: mean AUC sham {s['mean']['sham']:.3f} vs unpasted {s['mean']['unpasted']:.3f} (|diff| <= 0.03: {s['E1_mean_ok']}); "
             f"sham > unpasted {s['sham_gt_unpasted']}/{s['n']} (<= 75%: {s['E1_frac_ok']}); shape-test passes sham {s['passes']['sham']} vs unpasted {s['passes']['unpasted']} (<= +2: {s['E1_passes_ok']})")
    L.append(f"  mean AUC unpasted {s['mean']['unpasted']:.3f}  sham {s['mean']['sham']:.3f}  ink {s['mean']['ink']:.3f}")
    for k, v in ctl.items():
        L.append(f"  control {k}: {v.get('result')}  ({v.get('summary')})")
    L.append(f"  time: prepare {timing.get('prepare_s', 0):.0f} s, inference {timing.get('inference_s', 0):.0f} s, scoring {timing.get('score_s', 0):.0f} s, total {timing.get('total_s', 0):.0f} s")
    L.append('This tests the model\'s response to realistic thin ink pasted into blank papyrus. It says nothing about real ink on any scroll.')
    txt = '\n'.join(L); open(f'{out}/RESULT.txt', 'w').write(txt + '\n'); print(txt)


def cmd_run(a):
    t0 = time.time(); cache = a.cache; out = a.out or os.path.join('fakeink-runs', a.model.replace('/', '_').replace(':', '_'))
    os.makedirs(out, exist_ok=True); log = runner.log_to(f'{out}/log.txt'); timing = {}
    hosts = list(range(16))
    runner.prepare(cache, jobs=a.prep_jobs, hosts=hosts, log=log, verify=not a.no_verify); timing['prepare_s'] = time.time() - t0
    mapdir = f'{out}/maps'; opts = _opts(a.opt)
    st = runner.run_maps(a.model, opts, cache, mapdir, hosts=hosts, jobs=a.jobs, threads=a.threads, log=log)
    timing['inference_s'] = st['wall_s']; t1 = time.time()
    res = core.score(mapdir, f'{cache}/pairs'); timing['score_s'] = time.time() - t1
    ctl = {'shifted_label': runner.shifted_label(mapdir, f'{cache}/pairs')}
    want_rev = a.reversed == 'always' or (a.reversed == 'auto' and res['summary']['E1'] and res['summary']['E2'])
    if want_rev:
        st2 = runner.run_maps(a.model, opts, cache, mapdir, hosts=hosts, reversed_control=True, jobs=a.jobs, threads=a.threads, log=log)
        timing['reversed_inference_s'] = st2['wall_s']; ctl['reversed_stack'] = runner.reversed_stack(mapdir, f'{cache}/pairs')
    ctl = judge_controls(res['summary'], ctl)
    timing['total_s'] = time.time() - t0
    meta = dict(version=VERSION, model=a.model, opts={k: (os.path.basename(v) if os.path.exists(str(v)) else v) for k, v in opts.items()},
                machine=dict(platform=platform.platform(), cpus=os.cpu_count(), python=sys.version.split()[0]), jobs=a.jobs, threads=a.threads,
                timing=timing, bars=dict(E1='|mean AUC sham - unpasted| <= 0.03; sham > unpasted in <= 75% hosts; sham passes <= unpasted + 2',
                                         E2='ink > sham in >= 81.25% of hosts (13/16)', controls=CONTROL_BARS))
    json.dump(dict(meta=meta, score=res, controls=ctl, maps=st['maps']), open(f'{out}/RESULT.json', 'w'), indent=1)
    _report(res, ctl, timing, a, out)


def cmd_score(a):
    res = core.score(a.maps, f'{a.cache}/pairs'); ctl = {'shifted_label': runner.shifted_label(a.maps, f'{a.cache}/pairs')}
    if all(os.path.exists(f'{a.maps}/h{k:02d}_ink_rev.map.npy') for k in range(16)): ctl['reversed_stack'] = runner.reversed_stack(a.maps, f'{a.cache}/pairs')
    ctl = judge_controls(res['summary'], ctl); print(json.dumps(dict(summary=res['summary'], controls=ctl), indent=1))


def cmd_selftest(a):
    from .selftest import selftest
    ok = selftest(a.work, log=print); sys.exit(0 if ok else 1)


def main(argv=None):
    ap = argparse.ArgumentParser(prog='fakeink-check', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--cache', default=os.environ.get('FAKEINK_CACHE', os.path.expanduser('~/.cache/fakeink-check')))
    sp = ap.add_subparsers(dest='cmd', required=True)
    r = sp.add_parser('run', help='run a model on the 48 paired stacks and score it')
    r.add_argument('--model', required=True, help='built-in name (see list-models) or path/to/file.py:ClassName')
    r.add_argument('--opt', action='append', help='adapter option key=value (e.g. ckpt=path)')
    r.add_argument('--out', help='output folder (default fakeink-runs/<model>)')
    r.add_argument('--jobs', type=int, default=min(4, os.cpu_count() or 1), help='worker processes (one host each)')
    r.add_argument('--threads', type=int, default=1, help='torch threads per worker')
    r.add_argument('--prep-jobs', type=int, default=2, help='processes for making the paired stacks (~3 GB RAM each)')
    r.add_argument('--reversed', choices=('auto', 'always', 'never'), default='auto', help='reversed-layer control: auto = only if E1 and E2 pass')
    r.add_argument('--no-verify', action='store_true', help='skip sha256 checks of windows and stacks')
    p = sp.add_parser('prepare'); p.add_argument('--prep-jobs', type=int, default=2)
    s = sp.add_parser('score'); s.add_argument('--maps', required=True)
    t = sp.add_parser('selftest'); t.add_argument('--work', default=os.path.join(os.environ.get('TMPDIR', '/tmp'), 'fakeink_selftest'))
    sp.add_parser('list-models')
    a = ap.parse_args(argv)
    if a.cmd == 'run': cmd_run(a)
    elif a.cmd == 'prepare': runner.prepare(a.cache, jobs=a.prep_jobs)
    elif a.cmd == 'score': cmd_score(a)
    elif a.cmd == 'selftest': cmd_selftest(a)
    else:
        from .adapters import BUILTIN
        for k in BUILTIN: print(k)


if __name__ == '__main__':
    main()
