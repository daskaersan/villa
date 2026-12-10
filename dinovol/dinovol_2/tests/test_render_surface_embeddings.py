import json
from pathlib import Path
import tempfile
import unittest

import numpy as np
import tifffile

from dinovol_2.eval.render_surface_embeddings import load_tifxyz


class LoadTifxyzTests(unittest.TestCase):
    def test_mask_keeps_only_255_and_above(self):
        # lasagna/tifxyz_format.md: mask values >= 255 keep a vertex, values < 255 invalidate it (#2482).
        for dtype in (np.uint8, np.uint16, np.float32):
            with self.subTest(dtype=dtype.__name__), tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp)
                (path / "meta.json").write_text(json.dumps({"scale": [1.0, 1.0]}))
                for axis in "xyz":
                    tifffile.imwrite(path / f"{axis}.tif", np.ones((6, 6), np.float32))
                mask = np.full((6, 6), 255, dtype)
                for i, value in enumerate([0, 1, 128, 254]):
                    mask[i, i] = value
                mask[5, 5] = 1000 if dtype != np.uint8 else 255
                tifffile.imwrite(path / "mask.tif", mask)

                _, valid, _ = load_tifxyz(path)

                self.assertFalse(valid[[0, 1, 2, 3], [0, 1, 2, 3]].any())
                self.assertEqual(int(valid.sum()), 6 * 6 - 4)
                self.assertTrue(valid[5, 5])


if __name__ == "__main__":
    unittest.main()
