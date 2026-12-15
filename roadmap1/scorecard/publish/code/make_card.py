#!/usr/bin/env python3
"""Spiral-fit score card: per-winding share on papyrus (S1 off-papyrus flag, frozen thresholds) and, where a
text-bearing segment gives truth, the measured hop rates (off papyrus / wrong sheet). Same format for any fit.

usage: make_card.py CONFIG.json OUTDIR

CONFIG keys (see configs/*.json):
  fit, title, source, license, attribution, s1_status   text for the card
  thresholds        json with {"0.8": t80, "0.9": t90} (opt2 s1_thresholds_0211.json)
  s1_dir            folder of wNNN.npz from sc_s1.py (s1, maxpr, prmax3, v)          } one of the two
  overlay_dir       folder of wNNN/{wrap_class.tif, s1_score.tif} (opt2 overlay0826)  }
  prof_dir          optional folder of wNNN.npz with prmax3 for truth windings that have no S1
  truth_units       list of {unit, winding, kind: "npz" (truth_gen output: lab, sd) | "overlay" (text_sheet_truth.tif
                    1 right / 3 hop + offset_to_text_sheet.tif), path}
  windings_total    optional: number of windings in the fit (for the coverage line)
  notes             optional list of caveat lines printed under the status line
Per-cell class (PREREG.md): 1 ok (S1 <= t80), 2 check, 3 likely off papyrus (S1 > t90), 4 can't tell (no m7 within
+-40 vx along the normal; overrides), 0 no S1 value.
Truth split (PREREG.md): right = label 0; hop = label 1 = wrong sheet known (|sd| < 4, other turn)
  + wrong sheet probable (|sd| >= 8, m7 within +-3 vx) + off papyrus (|sd| >= 8, no m7 within +-3 vx).
Writes OUTDIR/{card.csv, card.json, CARD.md, share_vs_winding.png, maps/wNNN/*.tif}."""
import sys, os, json, glob, csv, numpy as np, tifffile
cfg = json.load(open(sys.argv[1])); od = sys.argv[2]; os.makedirs(od, exist_ok=True)
thr = json.load(open(cfg['thresholds'])); t80, t90 = thr['0.8'], thr['0.9']
CLASSES = ['ok (on papyrus)', 'check', 'likely off papyrus', "can't tell (no m7)"]

def classes_from_s1(s1, maxpr):
    v = np.isfinite(s1); cl = np.zeros(s1.shape, np.uint8)
    cl[v] = 1; cl[v & (s1 > t80)] = 2; cl[v & (s1 > t90)] = 3; cl[v & ~(maxpr >= 128)] = 4
    return cl

# ---------------------------------------------------------------- per-winding S1 classes
W = {}       # winding -> dict(cl, s1, prmax3)
if cfg.get('s1_dir'):
    for f in sorted(glob.glob(os.path.join(cfg['s1_dir'], 'w*.npz'))):
        z = np.load(f); w = os.path.basename(f)[:-4]
        W[w] = dict(cl=classes_from_s1(z['s1'], z['maxpr']), s1=z['s1'], prmax3=z['prmax3'])
else:
    for d in sorted(glob.glob(os.path.join(cfg['overlay_dir'], 'w*'))):
        w = os.path.basename(d); s = tifffile.imread(os.path.join(d, 's1_score.tif'))
        W[w] = dict(cl=tifffile.imread(os.path.join(d, 'wrap_class.tif')), s1=np.where(s == -1000, np.nan, s), prmax3=None)
PROF = {}
if cfg.get('prof_dir'):
    for f in glob.glob(os.path.join(cfg['prof_dir'], 'w*.npz')): PROF[os.path.basename(f)[:-4]] = np.load(f)['prmax3']

rows = []
for w, d in W.items():
    cl = d['cl']; n = int((cl > 0).sum())
    r = dict(winding=w, s1_cells=n)
    for k, nm in zip(range(1, 5), ('share_on_papyrus', 'share_check', 'share_likely_off', 'share_cant_tell')):
        r[nm] = round(float((cl == k).sum()) / max(n, 1), 4)
    rows.append(r)
byw = {r['winding']: r for r in rows}

# ---------------------------------------------------------------- truth units
def load_truth(u):
    if u['kind'] == 'npz':
        z = np.load(u['path']); return z['lab'].astype(int), z['sd']
    t = tifffile.imread(os.path.join(u['path'], 'text_sheet_truth.tif')); sd = tifffile.imread(os.path.join(u['path'], 'offset_to_text_sheet.tif'))
    lab = np.full(t.shape, -1); lab[t == 1] = 0; lab[t == 3] = 1; return lab, sd

units = []; truth_maps = {}
for u in cfg.get('truth_units', []):
    w = u['winding']; lab, sd = load_truth(u)
    pm = W[w]['prmax3'] if w in W and W[w]['prmax3'] is not None else PROF.get(w)
    L = lab >= 0; nL = int(L.sum()); asd = np.abs(sd)
    right = lab == 0; hop = lab == 1
    ws_known = hop & (asd < 4); off_text = hop & (asd >= 8)
    rec = dict(unit=u['unit'], winding=w, labelled=nL, right=round(right.sum() / nL, 4), hop=round(hop.sum() / nL, 4),
               wrong_sheet_known=round(ws_known.sum() / nL, 4))
    tc = np.zeros(lab.shape, np.uint8); tc[right] = 1; tc[ws_known] = 2
    if pm is not None:
        onp = np.nan_to_num(pm, nan=0) >= 128
        ws_prob = off_text & onp; offp = off_text & ~onp
        rec.update(wrong_sheet_probable=round(ws_prob.sum() / nL, 4), off_papyrus=round(offp.sum() / nL, 4),
                   wrong_sheet_total=round((ws_known | ws_prob).sum() / nL, 4))
        tc[ws_prob] = 3; tc[offp] = 4
        if w in W:
            fl = np.isin(W[w]['cl'], (2, 3)); has = W[w]['cl'] > 0
            def share(m): return round(float((fl & m & has).sum()) / max(int((m & has).sum()), 1), 4) if (m & has).any() else None
            rec.update(s1_flags_offpapyrus=share(offp), s1_flags_right=share(right), s1_flags_wrongsheet=share(ws_known | ws_prob))
    else:
        rec.update(wrong_sheet_probable=None, off_papyrus=None, wrong_sheet_total=None, off_text_sheet=round(off_text.sum() / nL, 4))
    units.append(rec); truth_maps.setdefault(w, []).append((u['unit'], tc))

# ---------------------------------------------------------------- CSV / JSON
TC = ['unit', 'labelled', 'right', 'hop', 'off_papyrus', 'wrong_sheet_total', 'wrong_sheet_known', 'wrong_sheet_probable',
      's1_flags_offpapyrus', 's1_flags_right', 's1_flags_wrongsheet']
SC = ['s1_cells', 'share_on_papyrus', 'share_check', 'share_likely_off', 'share_cant_tell']
allw = sorted(set(byw) | {u['winding'] for u in units})
with open(os.path.join(od, 'card.csv'), 'w', newline='') as fh:
    cw = csv.writer(fh); cw.writerow(['fit', 'winding'] + SC + ['truth_' + c for c in TC])
    for w in allw:
        s = [byw[w].get(c) if w in byw else '' for c in SC]; us = [u for u in units if u['winding'] == w] or [None]
        for u in us: cw.writerow([cfg['fit'], w] + s + ([u.get(c, '') if u.get(c) is not None else '' for c in TC] if u else [''] * len(TC)))
tot = sum(r['s1_cells'] for r in rows)
pooled = {nm: round(sum(r[nm] * r['s1_cells'] for r in rows) / max(tot, 1), 4) for nm in SC[1:]}
J = dict(fit=cfg['fit'], title=cfg['title'], source=cfg['source'], license=cfg['license'], attribution=cfg['attribution'],
         s1_status=cfg['s1_status'], notes=cfg.get('notes', []), thresholds=dict(check=t80, likely_off=t90, origin='PHerc0211 dev right-wrap cells, 80th/90th pct (opt2)'),
         windings_with_s1=len(rows), windings_total=cfg.get('windings_total'), cells_with_s1=tot, pooled=pooled,
         windings=rows, truth_units=units, definitions='PREREG.md (sha256 e7ca9880...) in roadmaps/r1/scorecard/')
json.dump(J, open(os.path.join(od, 'card.json'), 'w'), indent=1)

# ---------------------------------------------------------------- maps (same grid as the fit's tifxyz)
for w, d in W.items():
    md = os.path.join(od, 'maps', w); os.makedirs(md, exist_ok=True)
    tifffile.imwrite(os.path.join(md, 'wrap_class.tif'), d['cl'], compression='zlib')
    tifffile.imwrite(os.path.join(md, 's1_score.tif'), np.where(np.isfinite(d['s1']), d['s1'], -1000).astype(np.float32), compression='zlib')
    tifffile.imwrite(os.path.join(md, 'mask_ok.tif'), ((d['cl'] == 1) * 255).astype(np.uint8), compression='zlib')
for w, lst in truth_maps.items():
    md = os.path.join(od, 'maps', w); os.makedirs(md, exist_ok=True)
    for unit, tc in lst: tifffile.imwrite(os.path.join(md, f'truth_class_{unit}.tif'), tc, compression='zlib')

# ---------------------------------------------------------------- figure
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
COL = ['#257de0', '#f2a600', '#ec4647', '#b8b8b8']   # validated (dataviz validator, light): blue / yellow / red + neutral gray
xs = sorted(set(int(w[1:]) for w in allw)); fig, ax = plt.subplots(figsize=(max(6, min(14, 0.09 * (xs[-1] - xs[0] + 1) + 3)), 3.6), dpi=130)
wn = sorted(byw, key=lambda w: int(w[1:])); x = np.array([int(w[1:]) for w in wn]); bottom = np.zeros(len(wn))
for k, nm in enumerate(('share_on_papyrus', 'share_check', 'share_likely_off', 'share_cant_tell')):
    h = np.array([byw[w][nm] for w in wn]); ax.bar(x, h, bottom=bottom, width=0.86, color=COL[k], label=CLASSES[k], linewidth=0); bottom += h
if units:
    ux = np.array([int(u['winding'][1:]) for u in units]); ax.scatter(ux, [u['right'] for u in units], marker='D', s=36, color='#191919',
                                                                     edgecolor='white', linewidth=1.2, zorder=5, label='text-segment truth: share on the right sheet')
    offs = [(int(u['winding'][1:]), u['off_papyrus']) for u in units if u.get('off_papyrus') is not None]
    if offs: ax.scatter(*zip(*offs), marker='o', s=30, facecolor='white', edgecolor='#191919', linewidth=1.4, zorder=5, label='text-segment truth: share off papyrus')
ax.set_xlim(xs[0] - 1, xs[-1] + 1); ax.set_ylim(0, 1.0); ax.set_xlabel('winding (fit numbering)'); ax.set_ylabel('share of cells')
ax.set_title(cfg['title'], fontsize=10, loc='left', color='#191919')
for s in ('top', 'right'): ax.spines[s].set_visible(False)
ax.spines['left'].set_color('#999999'); ax.spines['bottom'].set_color('#999999'); ax.tick_params(colors='#666666', labelsize=8)
ax.yaxis.grid(True, color='#eeeeee', linewidth=0.8); ax.set_axisbelow(True)
ax.legend(fontsize=7, frameon=False, ncol=3, loc='upper center', bbox_to_anchor=(0.5, -0.22))
fig.tight_layout(); fig.savefig(os.path.join(od, 'share_vs_winding.png')); plt.close(fig)

# ---------------------------------------------------------------- Markdown card
def pct(v): return '' if v is None or v == '' else f'{100 * v:.0f}%'
L = [f"# Score card: {cfg['title']}", '', f"Fit: {cfg['source']}  ", f"License: {cfg['license']}. {cfg['attribution']}", '',
     f"**What the share on papyrus means here:** {cfg['s1_status']}", ''] + \
    ([f"- {n}" for n in cfg.get('notes', [])] + [''] if cfg.get('notes') else []) + [
     f"Windings with an S1 value: {len(rows)}" + (f" of {cfg['windings_total']}" if cfg.get('windings_total') else '') +
     f", {tot:,} cells. Pooled: on papyrus {pct(pooled['share_on_papyrus'])}, check {pct(pooled['share_check'])}, "
     f"likely off papyrus {pct(pooled['share_likely_off'])}, can't tell {pct(pooled['share_cant_tell'])}.", '',
     '![share on papyrus vs winding](share_vs_winding.png)', '']
if units:
    L += ['## Measured against text-bearing segments (truth)', '',
          '| text segment : winding | labelled cells | right sheet | hop | off papyrus | wrong sheet (known + probable) | S1 flags off-papyrus hops | S1 flags right cells | S1 flags wrong-sheet hops |',
          '|---|---|---|---|---|---|---|---|---|']
    for u in units:
        ws = f"{pct(u['wrong_sheet_total'])} ({pct(u['wrong_sheet_known'])} + {pct(u['wrong_sheet_probable'])})" if u.get('wrong_sheet_total') is not None else f"{pct(u['wrong_sheet_known'])} known; off text sheet {pct(u.get('off_text_sheet'))} not split"
        L.append(f"| {u['unit']} : {u['winding']} | {u['labelled']:,} | {pct(u['right'])} | {pct(u['hop'])} | {pct(u.get('off_papyrus'))} | {ws} | "
                 f"{pct(u.get('s1_flags_offpapyrus'))} | {pct(u.get('s1_flags_right'))} | {pct(u.get('s1_flags_wrongsheet'))} |")
    L += ['', 'Wrong sheet known = on the text sheet but one turn off; probable = off the text sheet but sitting on some other papyrus '
          '(m7 surface within 3 vx), a per-cell test: m7 also marks sheet edges and mush, so "probable" can include cells next to a gap, '
          'and S1 (a stretch average over ~25 cells) does flag a part of them. Empty S1 columns = S1 not computed for that winding.', '']
else:
    L += ['## Measured against text-bearing segments', '', 'No text-bearing segment overlaps this fit, so hop rates and the wrong-sheet share are **unknown** here.', '']
L += ['## Per winding', '', '| winding | cells | on papyrus | check | likely off | can\'t tell |', '|---|---|---|---|---|---|']
for r in sorted(rows, key=lambda r: int(r['winding'][1:])):
    L.append(f"| {r['winding']} | {r['s1_cells']:,} | {pct(r['share_on_papyrus'])} | {pct(r['share_check'])} | {pct(r['share_likely_off'])} | {pct(r['share_cant_tell'])} |")
L += ['', 'Maps: maps/wNNN/ (wrap_class.tif 0 none / 1 ok / 2 check / 3 likely off / 4 can\'t tell; s1_score.tif, -1000 = none; '
      'mask_ok.tif; truth_class_<segment>.tif 0 none / 1 right / 2 wrong sheet known / 3 wrong sheet probable / 4 off papyrus). '
      'Same grid as the fit\'s own tifxyz; see ../README.md to make them VC3D-loadable.', '']
open(os.path.join(od, 'CARD.md'), 'w').write('\n'.join(L))
print(json.dumps(dict(fit=cfg['fit'], windings=len(rows), cells=tot, pooled=pooled, units=units), indent=0))
