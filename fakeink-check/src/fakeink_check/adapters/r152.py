"""Organisers' 2.4 um model scrollprize/ink_canonical_2um (r152_3ddec_v2_l5_epoch13.ckpt), run exactly as in
read1451/code/p24.infer (the recipe of the 2026-12-07 and 2026-12-13 runs): layers 23..84 (62), 256 px tiles, stride 192,
batch 2, input min(g, 200) / 200, sigmoid, bilinear up to 256, 2D Hann blend.
Network code: villa (MIT), copied in adapters/vendor/villa_r152 (unchanged).
Exact reuse: a batch of two tiles whose input bytes equal an earlier batch of the same host (unpasted / ink / sham share
every tile the paste does not touch) is not run again; the output is bit-for-bit the stored one.
Opt-in bf16 (--opt bf16=1): autocast bf16 on CPU (AMX on recent Intel CPUs); NOT exact; use it only after checking the
verdict against fp32 (see RESULT.md: checked on this model)."""
import os
import numpy as np
from .base import Adapter, tile_key, cached

URL = 'https://huggingface.co/scrollprize/ink_canonical_2um/resolve/main/r152_3ddec_v2_l5_epoch13.ckpt'
SHA256 = '36dd0de84b7b7aa6590184192c7415466cd8a1ba7c1e59f42c6373846373c3e0'


class R152(Adapter):
    name = 'ink_canonical_2um'
    native_um = 2.4
    description = 'scrollprize/ink_canonical_2um r152 3D-decoder, p24.infer recipe (62 layers 23..84, 256 px, stride 192)'

    def load(self):
        import torch
        from .vendor.villa_r152.model_resnet3d_3d_decoder import RegressionModel, _extract_state_dict, _strip_known_prefixes
        ck = self.opts.get('ckpt') or os.environ.get('FAKEINK_R152_CKPT')
        if not ck: raise SystemExit(f'ink_canonical_2um: pass --opt ckpt=<path> (download {URL}, sha256 {SHA256})')
        sd = _strip_known_prefixes(_extract_state_dict(torch.load(ck, map_location='cpu', weights_only=True)))
        m = RegressionModel(with_norm=any(k.startswith('normalization.') for k in sd))
        miss, _ = m.load_state_dict(sd, strict=False); miss = [k for k in miss if 'num_batches' not in k]
        assert not miss, miss[:5]
        self.model = m.eval(); self.stride = int(self.opts.get('stride', 192)); self.batch = int(self.opts.get('batch', 2))
        self.bf16 = str(self.opts.get('bf16', '0')) == '1'

    def _run(self, tiles):
        import torch, torch.nn.functional as F
        T = tiles.shape[-1]
        with torch.inference_mode():
            xt = torch.from_numpy(np.minimum(tiles, 200).astype(np.float32) / 200.0)
            if self.bf16:
                with torch.autocast('cpu', dtype=torch.bfloat16): y = self.model(xt)
            else: y = self.model(xt)
            return F.interpolate(torch.sigmoid(y).float(), size=(T, T), mode='bilinear', align_corners=False)[:, 0].numpy()

    def predict(self, stack, ctx):
        T = 256; st = stack[23:85]; L, H, W = st.shape; cache = ctx.get('tile_cache')
        w = np.outer(np.hanning(T), np.hanning(T)).astype(np.float32); w /= w.sum()
        acc = np.zeros((H, W), np.float32); cnt = np.zeros((H, W), np.float32)
        g = lambda n: sorted(set(list(range(0, n - T + 1, self.stride)) + [n - T]))
        pos = [(y, x) for y in g(H) for x in g(W)]; ctx['tiles_run'] = ctx.get('tiles_run', 0); ctx['tiles_total'] = len(pos)
        for i in range(0, len(pos), self.batch):
            pb = pos[i:i + self.batch]; tiles = np.stack([st[:, y:y + T, x:x + T] for y, x in pb])
            key = ('r152', self.bf16, tuple(pb), tile_key(tiles))

            def run(tiles=tiles):
                ctx['tiles_run'] += len(pb); return self._run(tiles)
            out = cached(cache, key, run)
            for (y, x), o in zip(pb, out): acc[y:y + T, x:x + T] += o * w; cnt[y:y + T, x:x + T] += w
        return np.where(cnt > 0, acc / np.maximum(cnt, 1e-12), 0).astype(np.float32)
