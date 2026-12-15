"""Reproduction check (not a new test): S1 AUC, truth hop cells vs right cells, on the exact fit cells, to confirm that
the score-card S1 run reproduces opt2 (Paris 4 confirmatory 0.926/0.940/0.904; PHerc0211 dev ~0.87).
usage: repro_auc.py  (paths fixed below; prints one line per unit)"""
import numpy as np, tifffile
from scipy.stats import rankdata
R = '/home/user/r1/scorecard'
def auc(p, n):
    r = rankdata(np.r_[p, n]); return (r[:len(p)].sum() - len(p) * (len(p) + 1) / 2) / (len(p) * len(n))
P = []; N = []
for w in ['w037', 'w038', 'w039', 'w040']:
    s1 = np.load(f'{R}/runs/0211/{w}.npz')['s1']; t = tifffile.imread(f'{R}/data/ov0211/{w}/text_sheet_truth.tif'); ok = np.isfinite(s1)
    p, n = s1[(t == 3) & ok], s1[(t == 1) & ok]; P.append(p); N.append(n); print('PHerc0211', w, len(p), len(n), round(auc(p, n), 3))
print('PHerc0211 pooled', round(auc(np.concatenate(P), np.concatenate(N)), 3))
for u, w in [('5753_-3', 'w018'), ('5753_-2', 'w019'), ('5753_-1', 'w020'), ('5753_0', 'w021'), ('20230702185753_v14', 'w021'), ('20230702185753_v14', 'w022')]:
    s1 = np.load(f'{R}/runs/p4/{w}.npz')['s1']; lab = np.load(f'{R}/runs/p4truth/{u}/{w}.npz')['lab']; ok = np.isfinite(s1)
    p, n = s1[(lab == 1) & ok], s1[(lab == 0) & ok]; print('Paris4', u, w, len(p), len(n), round(auc(p, n), 3))
