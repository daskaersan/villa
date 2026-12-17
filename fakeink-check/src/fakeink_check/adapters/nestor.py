"""nestorvfx D and D1 (3D ResNet-50 encoder + decoder, 17 x 256 x 256 windows at ~9.6 um), outside the authors' Linux +
NVIDIA pipeline, as in tool-scout/readers-v6c/code/nlib.py. Network code: ink9um_r3d.py from
github.com/nestorvfx/MultiApproach-Scroll-Ink-Detection (code/ink_detection_iteration/src/ink_iter/), not shipped here:
--opt r3d=<path to ink9um_r3d.py>. Weights (CC BY-NC 4.0): huggingface.co/nestorvfx/Five-Ink-Detection-Models-plus-Extras.
Views: D as delivered (base, rs1.25_0.8, rot180). D1: REDUCED to D's three views (its delivered reading is the mean of
20 views). Resampling to ~9.6 um: see reader9um.py (4x4x4 mean pooling)."""
import importlib.util
import numpy as np
from .base import Adapter
from .reader9um import pool9, tiled, view, up4, POOL


def pool_wide(stack):
    """layers 2..105 -> 26 pooled layers; host layer 54 sits at pooled index 13"""
    s = stack[2:106].astype(np.float32); L, H, W = s.shape; s = s[:, :H // POOL * POOL, :W // POOL * POOL]
    return s.reshape(L // POOL, POOL, H // POOL, POOL, W // POOL, POOL).mean((1, 3, 5))


class NestorD(Adapter):
    name = 'nestorvfx-D'; native_um = 9.6; views = ('base', 'rs1.25_0.8', 'rot180')

    def load(self):
        import torch
        spec = importlib.util.spec_from_file_location('ink9um_r3d', self.opts['r3d']); mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
        m = mod.R3DInk(); ck = torch.load(self.opts['ckpt'], map_location='cpu', weights_only=True)
        m.load_state_dict(ck['model'] if 'model' in ck else ck, strict=True); self.model = m.eval()

    def _rs(self, stack, fz, fy, cache):
        import torch, torch.nn.functional as F
        xw = pool_wide(stack); N, h, w = xw.shape; K = 13
        shp = (int(round(N * fz)), int(round(h * fy)), int(round(w * fy)))
        v2 = F.interpolate(torch.from_numpy(np.ascontiguousarray(xw))[None, None], size=shp, mode='trilinear', align_corners=False)[0, 0].numpy()
        K2 = int(round((K + 0.5) * shp[0] / N - 0.5)); x = np.ascontiguousarray(v2[K2 - 8:K2 + 9])
        p = tiled(self.model, x, 256, 128, cache, self.name + 'rs')
        return F.interpolate(torch.from_numpy(p)[None, None], size=(h, w), mode='bilinear', align_corners=False)[0, 0].numpy()

    def predict(self, stack, ctx):
        x = pool9(stack); cache = ctx.get('tile_cache'); out = []
        for v in self.views:
            if v.startswith('rs'):
                fz, fy = (float(a) for a in v[2:].split('_')); p = self._rs(stack, fz, fy, cache)
                out.append(p[:x.shape[1], :x.shape[2]])
            else: out.append(view(self.model, x, v, 256, 128, cache, self.name))
        return up4(np.mean(out, 0), *stack.shape[1:])


class NestorD1(NestorD):
    name = 'nestorvfx-D1'
