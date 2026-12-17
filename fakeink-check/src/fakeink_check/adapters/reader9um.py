"""9 um 2.5D readers of the villa ink-detection family (3D stem + 2D U-Net, 17 layers, per-tile robust MAD normalisation):
reader-v3, reader-v3-DR, reader-v3-DR_SL_5050, reader-v4, scrollprize/ink_9um (hybrid_3d2d seeds 42/43, step 75000),
nestorvfx A / B / C.

The check's hosts are 2.4 um. These models were trained at ~9 um, so the adapter first makes a ~9.6 um stack the way the
organisers' ink_9um card prescribes for 2.4 um surface volumes ("XY pyramid level 2, 4x z mean-pooling"): layers 20..87
(68 layers centred on layer 54, the centre of the 2.4 um model's window) are mean-pooled 4 x 4 x 4 -> 17 x 304 x 224.
The 17 layers are the model's whole input window (no further centre crop). A 304 x 224 window is smaller than a 384 px
tile, so tiles are reflect-padded (zero padding would wreck the per-tile robust normalisation). The probability map is
bilinearly upsampled x4 back to the 1216 x 896 host grid, where the usual score runs.
Recipe otherwise = project's fold-in/code/infer_ink.py and tool-scout/readers-v6c/code/rlib.py (Hann blend, sigmoid,
max over z if the head is 3D). Network code: villa main vesuvius/src (MIT), fetched from raw.githubusercontent.com
(not shipped here); point FAKEINK_VILLA_SRC at the folder that holds vesuvius/ (or --opt villa=...)."""
import os, sys, types
import numpy as np
from .base import Adapter, tile_key, cached

Z0, Z1, POOL = 20, 88, 4


def pool9(stack):
    """(109,H,W) uint8 2.4 um -> (17, H/4, W/4) float32 ~9.6 um (mean of 4x4x4 blocks, layers 20..87)"""
    s = stack[Z0:Z1].astype(np.float32); L, H, W = s.shape
    s = s[:, :H // POOL * POOL, :W // POOL * POOL]
    return s.reshape(L // POOL, POOL, H // POOL, POOL, W // POOL, POOL).mean((1, 3, 5))


def robust(p):
    v = p.astype(np.float64).ravel(); lo, hi = np.percentile(v, [1, 99]); v = np.clip(v, lo, hi)
    c = np.median(v); s = 1.4826 * np.median(np.abs(v - c))
    if not np.isfinite(s) or s < 1e-6: s = v.std() or 1
    return ((np.clip(p, lo, hi) - c) / s).astype(np.float32)


def villa_shim(src):
    if 'vesuvius' not in sys.modules:
        m = types.ModuleType('vesuvius'); m.__path__ = [os.path.join(src, 'vesuvius')]; sys.modules['vesuvius'] = m


def load_villa_model(ckpt, src, cfg_from=None):
    import torch
    villa_shim(src)
    from vesuvius.ink_detection.config import InkConfig
    from vesuvius.ink_detection.models.model import make_model
    ck = torch.load(ckpt, map_location='cpu', weights_only=True)
    cfgmap = ck['config'] if cfg_from is None else torch.load(cfg_from, map_location='cpu', weights_only=True)['config']
    cfg = InkConfig.from_mapping(cfgmap) if hasattr(InkConfig, 'from_mapping') else InkConfig(cfgmap)
    m = make_model(cfg); st = ck.get('ema_model') or ck['model']
    st = {k[7:] if k.startswith('module.') else k: v for k, v in st.items()}
    m.load_state_dict(st, strict=True); return m.eval()


def tiled(model, x, tile, stride, cache, tag, bs=4):
    """x (17,h,w) float32 -> prob (h,w). Reflect-pad to >= tile, robust-normalise each tile, Hann blend."""
    import torch
    D, h, w = x.shape; ph, pw = max(0, tile - h), max(0, tile - w)
    pad = np.pad(x, ((0, 0), (0, ph), (0, pw)), mode='reflect') if (ph or pw) else x
    Hp, Wp = pad.shape[1:]; w1 = np.hanning(tile + 2)[1:-1]; wt = np.outer(w1, w1) + 1e-3
    acc = np.zeros((Hp, Wp)); ws = np.zeros((Hp, Wp))
    ys = list(range(0, Hp - tile + 1, stride)); xs = list(range(0, Wp - tile + 1, stride))
    if ys[-1] != Hp - tile: ys.append(Hp - tile)
    if xs[-1] != Wp - tile: xs.append(Wp - tile)
    pts = [(y, xx) for y in ys for xx in xs]
    for i in range(0, len(pts), bs):
        P = pts[i:i + bs]; tiles = np.stack([robust(pad[:, y:y + tile, xx:xx + tile]) for y, xx in P])

        def run(tiles=tiles):
            with torch.inference_mode():
                o = model(torch.from_numpy(tiles)[:, None])
                if isinstance(o, dict): o = o.get('ink', next(iter(o.values())))
                if isinstance(o, (list, tuple)): o = o[0]
                o = torch.sigmoid(o.float())
                if o.ndim == 5: o = o.amax(2) if o.shape[2] > 1 else o[:, :, 0]
                if o.shape[-2:] != (tile, tile): o = torch.nn.functional.interpolate(o, (tile, tile), mode='bilinear')
                return o[:, 0].numpy()
        out = cached(cache, (tag, tile, stride, tuple(P), tile_key(tiles)), run)
        for (y, xx), q in zip(P, out): acc[y:y + tile, xx:xx + tile] += q * wt; ws[y:y + tile, xx:xx + tile] += wt
    return (acc / np.maximum(ws, 1e-9))[:h, :w].astype(np.float32)


def view(model, x, v, tile, stride, cache, tag):
    if v == 'base': return tiled(model, x, tile, stride, cache, tag + v)
    if v == 'rot180': return tiled(model, np.ascontiguousarray(x[:, ::-1, ::-1]), tile, stride, cache, tag + v)[::-1, ::-1]
    if v == 'flipy': return tiled(model, np.ascontiguousarray(x[:, ::-1]), tile, stride, cache, tag + v)[::-1]
    if v == 'flipx': return tiled(model, np.ascontiguousarray(x[:, :, ::-1]), tile, stride, cache, tag + v)[:, ::-1]
    raise ValueError(v)


def up4(p, H, W):
    import torch
    t = torch.nn.functional.interpolate(torch.from_numpy(np.ascontiguousarray(p))[None, None], scale_factor=POOL, mode='bilinear', align_corners=False)[0, 0].numpy()
    out = np.zeros((H, W), np.float32); out[:t.shape[0], :t.shape[1]] = t
    if t.shape[0] < H: out[t.shape[0]:] = out[t.shape[0] - 1]
    if t.shape[1] < W: out[:, t.shape[1]:] = out[:, t.shape[1] - 1:t.shape[1]]
    return out


class Reader9um(Adapter):
    native_um = 9.0
    ckpt_name = None; tile = None; stride = None; views = ('base',); cfg_from = None   # tile None = the checkpoint's crop size, stride = half of it

    def load(self):
        src = self.opts.get('villa') or os.environ.get('FAKEINK_VILLA_SRC')
        if not src: raise SystemExit(f'{self.name}: needs villa source (--opt villa=<dir holding vesuvius/>)')
        ck = self.opts.get('ckpt'); cf = self.opts.get('cfg_from')
        if not ck: raise SystemExit(f'{self.name}: pass --opt ckpt=<path to {self.ckpt_name}>')
        self.model = load_villa_model(ck, src, cf)
        if self.tile is None:
            import torch
            crop = torch.load(cf or ck, map_location='cpu', weights_only=True)['config']['crop_size']
            self.tile = int(crop[-1]); self.stride = self.tile // 2

    def predict(self, stack, ctx):
        x = pool9(stack); cache = ctx.get('tile_cache')
        p = np.mean([view(self.model, x, v, self.tile, self.stride, cache, self.name) for v in self.views], 0)
        return up4(p, *stack.shape[1:])


class ReaderV3(Reader9um):
    tile = 384; stride = 192   # = fold-in/code/infer_ink.py and readers-v6c
    name = 'reader-v3'; ckpt_name = 'domenicor046/reader-v3 reader-v3.pth'


class ReaderV3DR(Reader9um):
    name = 'reader-v3-DR'; ckpt_name = 'broekzak/reader-v3-DR reader-v3-DR.pth'


class ReaderV3DR5050(Reader9um):
    name = 'reader-v3-DR_SL_5050'; ckpt_name = 'broekzak/reader-v3-DR_SL_5050 reader-v3-DR_SL_5050.pth'


class ReaderV4(Reader9um):
    """reader-v4's embedded config names a training loss villa main lacks; the network is built from reader-v3's config
    (identical network settings and weight keys, loaded strictly), as in tool-scout/readers-v6c. --opt cfg_from=<reader-v3.pth>"""
    name = 'reader-v4'; ckpt_name = 'domenicor046/reader-v4 reader-v4.pth'


class Ink9umS42(Reader9um):
    name = 'ink_9um-seed42'; ckpt_name = 'scrollprize/ink_9um hybrid_3d2d-seed42/step-075000.pth'


class Ink9umS43(Reader9um):
    name = 'ink_9um-seed43'; ckpt_name = 'scrollprize/ink_9um hybrid_3d2d-seed43/step-075000.pth'


class ReaderV2(Reader9um):
    name = 'reader-v2'; ckpt_name = 'domenicor046/reader-v2 reader-v2-step040000.pth'


class ReaderPU(Reader9um):
    name = 'reader-pu-deconly-soup50'; ckpt_name = 'domenicor046/scribble-pu reader-pu-deconly-soup50.pth'


class Dense9um(Reader9um):
    name = 'ink9um-dense'; ckpt_name = 'domenicor046/ink9um-dense dense9um-w016excluded-step075000.pth'


class NestorA(Reader9um):
    name = 'nestorvfx-A'; ckpt_name = 'nestorvfx A_ckpt_035000.pth'; tile = 256; stride = 128; views = ('base', 'rot180')


class NestorB(Reader9um):
    name = 'nestorvfx-B'; ckpt_name = 'nestorvfx B ckpt_035000.pth'; tile = 128; stride = 64; views = ('base', 'rot180')


class NestorC(Reader9um):
    name = 'nestorvfx-C'; ckpt_name = 'nestorvfx C_pt1_avg_20k-30k.pth'; tile = 256; stride = 128; views = ('rot180', 'flipy')
