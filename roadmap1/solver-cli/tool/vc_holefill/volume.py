"""Lazy, chunk-cached reader for uint8 OME-Zarr v2 volumes (one pyramid level), remote (https:// or s3://) or local.

Same sampling as the research reader (gtlib Vol): trilinear map_coordinates(order=1, mode='nearest') on the dense block
of chunks that covers the points; missing chunks (HTTP 403/404 or absent file) read as zeros. Remote chunks are cached
on disk as the raw bytes served (one file per chunk; empty file = missing chunk). The cache only grows: delete it
when done (about 2 MB per CT chunk; a 1 cm hole touches ~50-100 chunks). One requests.Session per process (do not fork a process that holds one).
Data are treated as untrusted bytes: they are only ever decoded as uint8 arrays."""
import os, json, threading, tempfile
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from scipy import ndimage as ni

PUBLIC = 'https://vesuvius-challenge-open-data.s3.us-east-1.amazonaws.com/'


def resolve(src):
    """'s3://bucket/key' -> https URL; bare key 'PHerc0139/volumes/...zarr' -> public bucket URL; else as is."""
    if src.startswith('s3://'):
        b, _, k = src[5:].partition('/')
        return 'https://%s.s3.amazonaws.com/%s' % (b, k)
    if src.startswith(('http://', 'https://')) or os.path.isdir(src):
        return src
    return PUBLIC + src.lstrip('/')


class Vol:
    def __init__(s, src, level=0, cache=None, mem_bytes=1 << 30):
        s.src = resolve(src).rstrip('/')
        s.local = os.path.isdir(s.src)
        s.base = s.src + '/%d' % level
        if s.local:
            za = json.load(open(os.path.join(s.base, '.zarray')))
        else:
            import requests
            s.sess = requests.Session()
            r = s.sess.get(s.base + '/.zarray', timeout=60); r.raise_for_status(); za = r.json()
        assert za['dtype'] in ('|u1', 'uint8', 'u1'), 'only uint8 volumes are supported, got %s' % za['dtype']
        assert za.get('order', 'C') == 'C' and not za.get('filters')
        s.c = tuple(int(v) for v in za['chunks']); s.shape = tuple(int(v) for v in za['shape'])
        s.sep = za.get('dimension_separator', '.')
        comp = za.get('compressor')
        s.codec = None
        if comp is not None:
            import numcodecs
            s.codec = numcodecs.get_codec(comp)
        s.cdir = None
        if not s.local:
            root = cache or os.environ.get('VC_HOLEFILL_CACHE', os.path.expanduser('~/.cache/vc-holefill'))
            tag = s.src.split('://', 1)[-1].replace('/', '_') + '_L%d' % level
            s.cdir = os.path.join(root, tag); os.makedirs(s.cdir, exist_ok=True)
        s.mem = {}; s.lock = threading.Lock()
        s.max_mem = max(4, int(mem_bytes // int(np.prod(s.c))))

    def _decode(s, buf):
        if s.codec is not None:
            buf = s.codec.decode(buf)
        return np.frombuffer(buf, np.uint8).reshape(s.c).copy()

    def chunk(s, k):
        if k in s.mem: return s.mem[k]
        key = s.sep.join(str(i) for i in k)
        if s.local:
            f = os.path.join(s.base, *key.split('/'))
            a = s._decode(open(f, 'rb').read()) if os.path.exists(f) else np.zeros(s.c, np.uint8)
        else:
            f = os.path.join(s.cdir, '%d_%d_%d.raw' % k)          # raw (still compressed) bytes as served
            if os.path.exists(f):
                buf = open(f, 'rb').read(); a = s._decode(buf) if buf else np.zeros(s.c, np.uint8)
            else:
                r = None; err = None
                for _ in range(5):
                    try: r = s.sess.get(s.base + '/' + key, timeout=90); break
                    except Exception as e: err = e
                if r is None: raise err
                if r.status_code in (403, 404): buf = b''; a = np.zeros(s.c, np.uint8)
                else:
                    r.raise_for_status(); buf = r.content; a = s._decode(buf)
                fd, tmp = tempfile.mkstemp(dir=s.cdir, suffix='.tmp')     # atomic: safe with parallel workers
                with os.fdopen(fd, 'wb') as fh: fh.write(buf)
                os.replace(tmp, f)
        with s.lock:
            s.mem[k] = a
            while len(s.mem) > s.max_mem: s.mem.pop(next(iter(s.mem)))
        return a

    def block(s, lo, hi):
        c = s.c; k0 = [max(int(a) // c[i], 0) for i, a in enumerate(lo)]; k1 = [max(int(b - 1) // c[i], 0) for i, b in enumerate(hi)]
        ks = [(z, y, x) for z in range(k0[0], k1[0] + 1) for y in range(k0[1], k1[1] + 1) for x in range(k0[2], k1[2] + 1)]
        need = [k for k in ks if k not in s.mem]
        if need:
            with ThreadPoolExecutor(16) as ex: list(ex.map(s.chunk, need))
        out = np.zeros([(k1[i] - k0[i] + 1) * c[i] for i in range(3)], np.uint8)
        for k in ks:
            o = [(k[i] - k0[i]) * c[i] for i in range(3)]
            out[o[0]:o[0] + c[0], o[1]:o[1] + c[1], o[2]:o[2] + c[2]] = s.chunk(k)
        return out, np.array(k0) * np.array(c)

    def sample(s, pts_xyz, order=1):
        """trilinear sample at (...,3) xyz voxel points -> float32 (0 outside)"""
        pts = np.asarray(pts_xyz, np.float64); sh = pts.shape[:-1]; pts = pts.reshape(-1, 3)
        ok = np.isfinite(pts).all(1) & (pts >= 0).all(1); out = np.zeros(len(pts), np.float32)
        if not ok.any(): return out.reshape(sh)
        out[ok] = s._sample_zyx(pts[ok][:, ::-1], order)
        return out.reshape(sh)

    def _sample_zyx(s, zyx, order, max_block=64e6):
        """map_coordinates on the dense block covering the points; point sets whose block would exceed max_block voxels
        are split at the median of their longest axis (same values: every block holds each point's full stencil)."""
        lo = np.floor(zyx.min(0)).astype(int); hi = np.ceil(zyx.max(0)).astype(int) + 2
        size = np.prod((hi - lo).astype(float))
        if size > max_block and len(zyx) > 1:
            ax = int(np.argmax(hi - lo)); o = np.argsort(zyx[:, ax], kind='stable'); m = len(o) // 2
            res = np.empty(len(zyx), np.float32)
            res[o[:m]] = s._sample_zyx(zyx[o[:m]], order, max_block); res[o[m:]] = s._sample_zyx(zyx[o[m:]], order, max_block)
            return res
        if size > 2.5e9: raise ValueError('sample block too large %s' % (hi - lo))
        blk, org = s.block(lo, hi)
        return ni.map_coordinates(blk, (zyx - org).T, order=order, mode='nearest', output=np.float32)

    def release(s):
        with s.lock: s.mem.clear()
