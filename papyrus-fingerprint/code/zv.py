# Minimal reader for uncompressed 128^3 uint8 zarr v2 levels on the public bucket, with a disk chunk cache.
import os, json, urllib.request, urllib.error, numpy as np, threading
from concurrent.futures import ThreadPoolExecutor
B = 'https://vesuvius-challenge-open-data.s3.amazonaws.com/'
CACHE = os.environ.get('LEAD_CACHE', './fpwork/cache')
class Vol:
    def __init__(self, path):  # path like PHerc1203/volumes/<name>.zarr/0
        self.p = path; self.dir = os.path.join(CACHE, path.replace('/', '_')); os.makedirs(self.dir, exist_ok=True)
        mf = os.path.join(self.dir, 'zarray.json')
        if not os.path.exists(mf):
            tmp = mf + f'.{os.getpid()}.tmp'; open(tmp, 'wb').write(urllib.request.urlopen(B + path + '/.zarray').read()); os.replace(tmp, mf)
        za = json.load(open(mf)); self.shape = za['shape']; self.C = za['chunks']; self.sep = za.get('dimension_separator', '.')
        assert za['compressor'] is None and za['dtype'] == '|u1', za
    def _chunk(self, t):
        i, j, k = t; f = os.path.join(self.dir, f'{i}_{j}_{k}.npy')
        if os.path.exists(f):
            try: return np.load(f)
            except Exception: pass
        b = None
        for a in range(8):
            try:
                b = urllib.request.urlopen(f'{B}{self.p}/{i}{self.sep}{j}{self.sep}{k}', timeout=120).read(); break
            except urllib.error.HTTPError as e:
                if e.code == 404: b = b''; break
            except Exception: b = None
        if b is None: raise IOError(f'chunk {t} of {self.p} failed')
        c = np.zeros(self.C, np.uint8) if len(b) == 0 else np.frombuffer(b, np.uint8).reshape(self.C)
        if not os.environ.get('ZV_NOCACHE'):
            tmp = f + f'.{os.getpid()}.{threading.get_ident()}.tmp.npy'; np.save(tmp, c); os.replace(tmp, f)
        return c
    def read(self, lo, hi):  # zyx inclusive-exclusive, zero padded outside
        lo = np.array(lo); hi = np.array(hi); out = np.zeros(hi - lo, np.uint8); C = self.C
        clo = np.maximum(lo, 0); chi = np.minimum(hi, self.shape)
        if (chi <= clo).any(): return out
        idx = [(i, j, k) for i in range(clo[0] // C[0], (chi[0] - 1) // C[0] + 1) for j in range(clo[1] // C[1], (chi[1] - 1) // C[1] + 1) for k in range(clo[2] // C[2], (chi[2] - 1) // C[2] + 1)]
        with ThreadPoolExecutor(16) as ex: cs = list(ex.map(self._chunk, idx))
        for t, c in zip(idx, cs):
            o = np.array(t) * C
            s = [slice(max(clo[d], o[d]) - o[d], min(chi[d], o[d] + C[d]) - o[d]) for d in range(3)]
            dd = [slice(max(clo[d], o[d]) - lo[d], min(chi[d], o[d] + C[d]) - lo[d]) for d in range(3)]
            out[tuple(dd)] = c[tuple(s)]
        return out
