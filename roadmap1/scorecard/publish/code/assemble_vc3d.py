#!/usr/bin/env python3
"""Make the score-card maps VC3D-loadable: put the fit's own x/y/z.tif + meta.json next to the layers of each winding.
The layers (wrap_class.tif, s1_score.tif, mask_ok.tif, truth_class_*.tif) are on the same grid as the fit's tifxyz.

usage:
  assemble_vc3d.py MAPS_DIR --tifxyz-root DIR    # DIR/wNNN/{x,y,z.tif,meta.json}: PHerc0211 (git clone
                                                 #   armando-gaona/pherc0211-first-letters-free-compute, meshes/) or
                                                 #   PHerc0826 (HF rodriguescarson/eligible-scroll-spiral-fits,
                                                 #   2026-09-15_PHerc0826_slice-8928-9728_0-patch/meshes/fitted)
  assemble_vc3d.py MAPS_DIR --gen19 DIR          # Paris 4: DIR has x/y/z.tif + meta.json from
                                                 #   PHercParis4/segments/20260926044226-spiral-output-generation-19/mesh/intermediate/tifxyz_normalized/
                                                 #   and windings.tif from .../mesh/spiral-fit/ ; each winding is cropped to its
                                                 #   winding_bounds and cells of other windings set to -1 (as opt2 p4_prep.py)
Afterwards: optional `cp mask_ok.tif mask.tif` in a winding folder makes VC3D show only the "ok" cells.
meta.json "scale" is kept as 1/grid spacing (0.05 = 20 vx per cell for all three fits)."""
import sys, os, glob, json, ast, shutil, numpy as np, tifffile
maps, mode, src = sys.argv[1], sys.argv[2], sys.argv[3]
wins = sorted(os.path.basename(d) for d in glob.glob(os.path.join(maps, 'w*')))
if mode == '--tifxyz-root':
    for w in wins:
        for f in ('x.tif', 'y.tif', 'z.tif', 'meta.json'): shutil.copy(os.path.join(src, w, f), os.path.join(maps, w, f))
elif mode == '--gen19':
    m = json.load(open(os.path.join(src, 'meta.json'))); wb = m['winding_bounds']; wb = ast.literal_eval(wb) if isinstance(wb, str) else wb
    B = {'w%03d' % b['winding']: b for b in wb}; A = [tifffile.memmap(os.path.join(src, c)) for c in ('x.tif', 'y.tif', 'z.tif', 'windings.tif')]
    for w in wins:
        b = B[w]; sl = (slice(b['row_begin'], b['row_end']), slice(b['column_begin'], b['column_end']))
        P = np.stack([np.asarray(a[sl], np.float32) for a in A[:3]], -1); v = (np.asarray(A[3][sl]) == b['winding']) & (P[..., 2] > 0) & np.isfinite(P).all(-1) & (P[..., 0] != -1)
        for k, c in enumerate('xyz'):
            a = P[..., k].copy(); a[~v] = -1; tifffile.imwrite(os.path.join(maps, w, c + '.tif'), a)
        json.dump(dict(format='tifxyz', type='seg', scale=[0.05, 0.05], uuid=w, source='PHercParis4 spiral-output-generation-19 '
                       '(tifxyz_normalized, level-2 coords of volume 20260411134726), winding %s, rows %d:%d cols %d:%d' %
                       (w, b['row_begin'], b['row_end'], b['column_begin'], b['column_end'])), open(os.path.join(maps, w, 'meta.json'), 'w'), indent=1)
else: sys.exit(__doc__)
bad = []
for w in wins:
    sh = tifffile.imread(os.path.join(maps, w, 'x.tif')).shape
    for f in glob.glob(os.path.join(maps, w, '*.tif')):
        if tifffile.imread(f).shape != sh: bad.append(f)
print(len(wins), 'windings assembled;', 'shape mismatches: %s' % bad if bad else 'all layers match the mesh grid')
