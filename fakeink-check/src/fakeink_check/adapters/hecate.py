"""Organisers' Hecate 2.4 um (huggingface.co/scrollprize/hecate, MIT): hecate_2.4um.pth with the released standalone
hecate.py (network + loader; not shipped here: --opt hecate_py=<path> --opt ckpt=<path>).
Recipe = hecate.py predict() 2D path, re-implemented without its PNG / memmap I/O: the central 64 planes of the 109-layer
stack (z0 = 109 // 2 - 32 = 22 -> layers 22..85), 256 px patches, stride 128 (half a patch), input / 200 (no clipping),
2D attention-collapsed output, sigmoid, floored Hann blend. Empty CT columns are rare here (zero_frac ~0) and are treated
as the original does (valid mask). fp32 only (the original allows bf16 on CUDA only)."""
import importlib.util
import numpy as np
from .base import Adapter, tile_key, cached


class Hecate(Adapter):
    name = 'hecate-2.4um'; native_um = 2.4

    def load(self):
        spec = importlib.util.spec_from_file_location('hecate_release', self.opts['hecate_py']); mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod); self.model = mod.load_model(self.opts['ckpt'], 'cpu'); self.stride = int(self.opts.get('stride', 128))
        self.batch = int(self.opts.get('batch', 1))

    def predict(self, stack, ctx):
        d = self.model.patch_size[0]; z0 = stack.shape[0] // 2 - d // 2
        return self._predict_vol(stack[z0:z0 + d], ctx)

    def _predict_vol(self, vol, ctx):
        import torch
        d, p, _ = self.model.patch_size; _, h, w = vol.shape
        win = torch.hann_window(p, periodic=False); win = win[:, None] * win[None, :]
        win = (win / win.max().clamp_min(torch.finfo(torch.float32).eps)).clamp_min(.001).numpy()
        st = lambda n: list(range(0, max(0, n - p), self.stride)) + [max(0, n - p)]
        num = np.zeros((h, w), np.float32); den = np.zeros((h, w), np.float32); cache = ctx.get('tile_cache')
        origins = [(y, x) for y in st(h) for x in st(w)]
        for i in range(0, len(origins), self.batch):
            ob = origins[i:i + self.batch]; patches = np.stack([vol[:, y:y + p, x:x + p] for y, x in ob])

            def run(patches=patches):
                with torch.inference_mode():
                    raw = torch.from_numpy(patches); support = raw.any(1)
                    image = torch.from_numpy(patches.astype(np.float32) / self.model.divisor)[:, None]
                    valid = support[:, None, None].expand(-1, 1, d, -1, -1)
                    prob = self.model(image, valid).float().sigmoid()[:, 0]
                    return (prob * support).numpy()
            out = cached(cache, ('hecate', tuple(ob), tile_key(patches)), run)
            for (y, x), q in zip(ob, out): num[y:y + p, x:x + p] += q * win; den[y:y + p, x:x + p] += win
        return (num / den).astype(np.float32)


class Hecate96(Hecate):
    """hecate_9.6um.pth: the 2.4 um host is mean-pooled 4 x 4 x 4 (layers 22..85 -> 16 planes of ~9.6 um, the same
    physical depth window as the 2.4 um model), 64 px patches at stride 32 (the release default, half a patch),
    input / 255; the map is upsampled x4 back to the host grid."""
    name = 'hecate-9.6um'; native_um = 9.6

    def load(self):
        super().load(); self.stride = int(self.opts.get('stride', 32))

    def predict(self, stack, ctx):
        from .reader9um import up4, POOL
        s = stack[22:86].astype(np.float32); L, H, W = s.shape
        x = s.reshape(L // POOL, POOL, H // POOL, POOL, W // POOL, POOL).mean((1, 3, 5))
        x = np.clip(np.rint(x), 0, 255).astype(np.uint8)   # the release expects an unnormalised uint8 render
        return up4(self._predict_vol(x, ctx), H, W)
