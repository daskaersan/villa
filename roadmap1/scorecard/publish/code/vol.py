"""Minimal reader for public uncompressed/blosc zarr v2 on the open-data bucket, with disk cache."""
import numpy as np, requests, json, os, threading
from concurrent.futures import ThreadPoolExecutor
import numcodecs
B = 'https://vesuvius-challenge-open-data.s3.us-east-1.amazonaws.com'
CACHE = os.environ.get('SC_CACHE', '/home/user/r1/scorecard/cache')
_s = threading.local(); _LOCK = threading.Lock(); _LL = threading.Lock()
def sess():
    if getattr(_s, 'pid', None) != os.getpid(): _s.s = requests.Session(); _s.pid = os.getpid()
    return _s.s
def getj(url):
    fp = os.path.join(CACHE, 'meta_' + url.replace(B, '').replace('/', '_'))
    if os.path.exists(fp): return json.load(open(fp))
    for t in range(6):
        try:
            m = sess().get(url, timeout=60).json(); break
        except Exception:
            if t == 5: raise
            import time; time.sleep(2 * (t + 1)); _s.pid = None
    os.makedirs(CACHE, exist_ok=True); json.dump(m, open(fp, 'w')); return m
from collections import OrderedDict
_LRU = OrderedDict(); _LRU_BYTES = [0]; _LRU_MAX = int(os.environ.get('SC_LRU_MB', '700')) * 2**20
class Arr:
    def __init__(self, key):
        self.key = key.rstrip('/'); m = getj(f'{B}/{self.key}/.zarray')
        self.shape = m['shape']; self.ch = m['chunks']; self.dt = np.dtype(m['dtype']); self.fill = m['fill_value'] or 0
        self.sep = m.get('dimension_separator', '.'); self.comp = numcodecs.get_codec(m['compressor']) if m['compressor'] else None
        self.cdir = os.path.join(CACHE, self.key.replace('/', '_')); os.makedirs(self.cdir, exist_ok=True)
    def chunk(self, idx):
        k = (self.key, tuple(idx))
        with _LL:
            if k in _LRU: _LRU.move_to_end(k); return _LRU[k]
        a = self._chunk(idx); nb = 0 if a is None else a.nbytes
        with _LL:
            if k not in _LRU: _LRU[k] = a; _LRU_BYTES[0] += nb
            while _LRU_BYTES[0] > _LRU_MAX and len(_LRU) > 1:
                _, o = _LRU.popitem(last=False); _LRU_BYTES[0] -= 0 if o is None else o.nbytes
        return a
    def _chunk(self, idx):
        name = self.sep.join(map(str, idx)); fp = os.path.join(self.cdir, name.replace('/', '.'))
        if os.path.exists(fp): raw = open(fp, 'rb').read()
        else:
            for t in range(8):
                try:
                    r = sess().get(f'{B}/{self.key}/{name}', timeout=120)
                    if r.status_code in (200, 403, 404): break
                except Exception:
                    if t == 7: raise
                import time; time.sleep(2 * (t + 1)); _s.pid = None
            if r.status_code != 200: raw = b''
            else: raw = r.content
            tmp = '%s.%d.%d.tmp' % (fp, os.getpid(), threading.get_ident())
            try: open(tmp, 'wb').write(raw); os.replace(tmp, fp)
            except OSError:              # disk full on the shared box: keep going without caching this chunk
                try: os.remove(tmp)
                except OSError: pass
        if not raw: return None
        if self.comp: raw = self.comp.decode(raw)
        return np.frombuffer(raw, self.dt).reshape(self.ch)
    def box(self, z0, z1, y0, y1, x0, x1):
        lo = [z0, y0, x0]; hi = [z1, y1, x1]
        out = np.full([h - l for l, h in zip(lo, hi)], self.fill, self.dt)
        rng = [range(max(l, 0) // c, (min(h, s) - 1) // c + 1) for l, h, c, s in zip(lo, hi, self.ch, self.shape)]
        jobs = [(a, b, c) for a in rng[0] for b in rng[1] for c in rng[2]]
        def job(idx):
            C = self.chunk(idx)
            if C is None: return
            cs = [i * c for i, c in zip(idx, self.ch)]
            s_src = tuple(slice(max(l, c0) - c0, min(h, c0 + c) - c0) for l, h, c0, c in zip(lo, hi, cs, self.ch))
            s_dst = tuple(slice(max(l, c0) - l, min(h, c0 + c) - l) for l, h, c0, c in zip(lo, hi, cs, self.ch))
            out[s_dst] = C[s_src]
        with _LOCK:
            with ThreadPoolExecutor(16) as ex: list(ex.map(job, jobs))
        return out
CT211 = 'PHerc0211/volumes/20250821151803-9.362um-1.2m-113keV-masked.zarr'
PR211 = 'PHerc0211/representations/predictions/surfaces/20250821151803-surface-20260413222639-surface-m7-L0-th0.2.zarr'
