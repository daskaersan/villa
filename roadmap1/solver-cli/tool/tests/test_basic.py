"""Offline tests (no network): hole detection, meta scale, local zarr reader, and a synthetic end-to-end fill.
Run: pytest -q tests/   (the public-data self-test is `vc-holefill selftest`)."""
import json, os
import numpy as np
import tifffile
from vc_holefill import mesh as M
from vc_holefill.cli import main, score


def _write_zarr(d, vol, chunks=(64, 64, 64)):
    lv = os.path.join(d, '0'); os.makedirs(lv)
    json.dump(dict(zarr_format=2, shape=list(vol.shape), chunks=list(chunks), dtype='|u1', compressor=None, fill_value=0,
                   order='C', filters=None, dimension_separator='/'), open(os.path.join(lv, '.zarray'), 'w'))
    for z in range(0, vol.shape[0], chunks[0]):
        for y in range(0, vol.shape[1], chunks[1]):
            for x in range(0, vol.shape[2], chunks[2]):
                blk = np.zeros(chunks, np.uint8); s = vol[z:z + chunks[0], y:y + chunks[1], x:x + chunks[2]]
                blk[:s.shape[0], :s.shape[1], :s.shape[2]] = s
                p = os.path.join(lv, str(z // chunks[0]), str(y // chunks[1])); os.makedirs(p, exist_ok=True)
                open(os.path.join(p, str(x // chunks[2])), 'wb').write(blk.tobytes())


def _sheets(shape=(256, 128, 128), period=12.0):
    """stack of wavy sheets z = k*period + 3 sin(x/20): bright Gaussian bands, z,y,x order"""
    z, y, x = np.meshgrid(*[np.arange(n, dtype=np.float32) for n in shape], indexing='ij')
    ph = (z - 3 * np.sin(x / 20.0)) / period
    v = 40 + 200 * np.exp(-0.5 * ((ph - np.round(ph)) * period / 1.5) ** 2)
    return v.astype(np.uint8)


def _mesh(d, H=26, W=26, sp=4.0, z0=132.0):
    r, c = np.mgrid[0:H, 0:W].astype(np.float32)
    x = 10 + c * sp; y = 10 + r * sp; z = z0 + 3 * np.sin(x / 20.0)
    os.makedirs(d, exist_ok=True)
    for n, a in zip('xyz', (x, y, z)): tifffile.imwrite(os.path.join(d, n + '.tif'), a.astype(np.float32))
    json.dump(dict(format='tifxyz', type='seg', scale=[0.05, 0.05]), open(os.path.join(d, 'meta.json'), 'w'))


def test_find_holes():
    v = np.ones((10, 10), bool); v[0, :3] = False; v[4:6, 4:6] = False; v[8, 8] = False
    holes, info = M.find_holes(v)
    assert [h['cells'] for h in info] == [4, 1]          # border-touching region is not a hole
    assert holes[4, 4] == 1 and holes[8, 8] == 2 and holes[0, 0] == 0


def test_end_to_end_synthetic(tmp_path):
    vol = str(tmp_path / 'vol.zarr'); _write_zarr(vol, _sheets())
    truth = str(tmp_path / 'truth.tifxyz'); _mesh(truth)
    pun = str(tmp_path / 'p.tifxyz')
    main(['punch', truth, pun, '--radius', '5', '--n', '1', '--seed', '0'])
    out = str(tmp_path / 'f.tifxyz')
    main(['fill', pun, out, '--volume', vol, '--pred', vol, '--T', '24', '--cache', str(tmp_path / 'c')])
    meta = json.load(open(os.path.join(out, 'meta.json')))
    assert abs(meta['scale'][0] - 0.25) < 1e-3          # scale = 1 / measured spacing (4 vox), not the input 0.05
    lay = tifffile.imread(os.path.join(out, M.FILL_LAYER))
    assert (lay == 1).sum() == np.load(pun + '.punchmask.npy').sum()
    r = score(out, truth, np.load(pun + '.punchmask.npy'))
    assert r['wrong8'] == 0.0 and r['on3'] > 0.9, r
    out0 = str(tmp_path / 's0.tifxyz')
    main(['fill', pun, out0, '--volume', vol, '--method', 'S0', '--T', '24', '--cache', str(tmp_path / 'c')])
    assert score(out0, truth, np.load(pun + '.punchmask.npy'))['cells'] == r['cells']
