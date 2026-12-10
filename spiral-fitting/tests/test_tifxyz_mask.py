"""mask.tif validity in load_tifxyz (#2482)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tifxyz import load_tifxyz  # noqa: E402


@pytest.mark.parametrize('dtype', [np.uint8, np.uint16, np.float32])
def test_mask_keeps_only_255_and_above(tmp_path, dtype):
    # lasagna/tifxyz_format.md: mask values >= 255 keep a vertex, values < 255 invalidate it.
    (tmp_path / 'meta.json').write_text(json.dumps({'format': 'tifxyz', 'scale': [1.0, 1.0]}))
    for coordinate in 'zyx':
        Image.fromarray(np.ones((6, 6), np.float32)).save(tmp_path / f'{coordinate}.tif')
    mask = np.full((6, 6), 255, dtype)
    for i, value in enumerate([0, 1, 128, 254]):
        mask[i, i] = value
    mask[5, 5] = 1000 if dtype != np.uint8 else 255
    Image.fromarray(mask).save(tmp_path / 'mask.tif')

    patch = load_tifxyz(tmp_path)

    valid = patch.valid_vertex_mask.numpy()
    assert not valid[[0, 1, 2, 3], [0, 1, 2, 3]].any()
    assert valid.sum() == 6 * 6 - 4 and valid[5, 5]
    assert (patch.zyxs.numpy()[~valid] == -1).all()
