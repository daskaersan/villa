"""fetch_1451_l2.py <raw segment name> <out.tifxyz>: public PHerc1451 raw trace (8.64 um 116 keV frame) -> voxel frame of
the 2.4 um 78 keV scan at level 2 (preset PHerc1451L2): project affine aff_1451_116to78_xyz.json (116 keV -> 78 keV L0,
residual 0.2-0.5 L0 voxels), then /4. meta.json scale is set to 1 / measured grid spacing (villa reads it as spacing).
Only z_dbg_gen_02702 and z_dbg_gen_04971 of the 17 public raw traces lie inside the 2.4 um scan."""
import sys, os, io, json, numpy as np, tifffile, requests
seg, out = sys.argv[1], sys.argv[2]
B = 'https://vesuvius-challenge-open-data.s3.amazonaws.com/PHerc1451/segments/raw/' + seg + '/'
os.makedirs(out, exist_ok=True)
with requests.Session() as s:
    X = {c: tifffile.imread(io.BytesIO(s.get(B + c + '.tif', timeout=300).content)).astype(np.float64) for c in 'xyz'}
    meta = s.get(B + 'meta.json', timeout=60).json()
M = np.array(json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'aff_1451_116to78_xyz.json'))))
v = X['x'] != -1
P = np.stack([X['x'], X['y'], X['z'], np.ones_like(X['x'])], -1) @ M.T / 4.0
for i, c in enumerate('xyz'):
    a = P[..., i].astype(np.float32); a[~v] = -1; tifffile.imwrite(f'{out}/{c}.tif', a)
Q = P[..., :3]
mc = v[:, 1:] & v[:, :-1]; mr = v[1:] & v[:-1]
sc = float(np.median(np.linalg.norm(Q[:, 1:] - Q[:, :-1], axis=-1)[mc])); sr = float(np.median(np.linalg.norm(Q[1:] - Q[:-1], axis=-1)[mr]))
meta['scale'] = [1.0 / sc, 1.0 / sr]
meta['bbox'] = [Q[v].min(0).tolist(), Q[v].max(0).tolist()]
meta['frame_note'] = 'PHerc1451 20260319101107 2.4um 78keV scan, level 2 voxels (affine aff_1451_116to78_xyz.json, /4)'
json.dump(meta, open(f'{out}/meta.json', 'w'), indent=1)
print(seg, X['x'].shape, int(v.sum()), 'spacing %.2f/%.2f vox' % (sc, sr))
