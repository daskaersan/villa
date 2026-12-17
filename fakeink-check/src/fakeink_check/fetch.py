"""Fetch the fixed public windows (14 labelled PHerc0009B donor windows for the ink / sham libraries, 16 blank hosts on
PHerc0500P2, PHerc0139 w044 and PHerc1667 w018) from the public Vesuvius Challenge open-data bucket, and check each
against the sha256 in data/windows.json. Same reads as next-steps/fakeink-check/rerun-2026-12-13/code/fetch_all.py
(which used read1451/code/p24.fetch_atlas)."""
import hashlib, json, os, time
from concurrent.futures import ThreadPoolExecutor
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
CHUNK = 128


def manifest():
    return json.load(open(os.path.join(HERE, 'data', 'windows.json')))


def _get(sess, url, n):
    for t in range(6):
        try:
            r = sess.get(url, timeout=120)
            if r.status_code in (403, 404): return None
            r.raise_for_status()
            if len(r.content) != n: raise IOError('short read')
            return r.content
        except Exception:
            if t == 5: raise
            time.sleep(2 * (t + 1))


def fetch_window(base, vol, nlay, y0, y1, x0, x1):
    """nlay x (y1-y0) x (x1-x0) uint8 from a surface volume stored as raw nlay x 128 x 128 chunks (missing chunk = 0)."""
    import requests
    out = np.zeros((nlay, y1 - y0, x1 - x0), np.uint8); sess = requests.Session()
    jobs = [(cy, cx) for cy in range(y0 // CHUNK, (y1 - 1) // CHUNK + 1) for cx in range(x0 // CHUNK, (x1 - 1) // CHUNK + 1)]

    def one(j):
        b = _get(sess, base + vol + f'0/{j[0]}/{j[1]}', nlay * CHUNK * CHUNK)
        return None if b is None else np.frombuffer(b, np.uint8).reshape(nlay, CHUNK, CHUNK)
    with ThreadPoolExecutor(8) as ex: res = list(ex.map(one, jobs))
    for (cy, cx), a in zip(jobs, res):
        if a is None: continue
        ys0, ys1 = max(cy * CHUNK, y0), min(cy * CHUNK + CHUNK, y1); xs0, xs1 = max(cx * CHUNK, x0), min(cx * CHUNK + CHUNK, x1)
        out[:, ys0 - y0:ys1 - y0, xs0 - x0:xs1 - x0] = a[:, ys0 - cy * CHUNK:ys1 - cy * CHUNK, xs0 - cx * CHUNK:xs1 - cx * CHUNK]
    return out


def sha_array(a):
    h = hashlib.sha256(); h.update(str(a.dtype).encode() + str(a.shape).encode()); h.update(np.ascontiguousarray(a).tobytes()); return h.hexdigest()


def fetch_all(cache, roles=('donor', 'host'), names=None, verify=True, log=print):
    """Download every window once into cache/windows/<name>.npy (skips files that exist and match). Returns {name: path}."""
    m = manifest(); RH, RW = m['rect_hw']; M = m['margin']; os.makedirs(f'{cache}/windows', exist_ok=True); out = {}
    for w in m['windows']:
        if w['role'] not in roles or (names and w['name'] not in names): continue
        fn = f"{cache}/windows/{w['name']}.npy"; y, x = w['yx']
        if not os.path.exists(fn):
            t = time.time(); st = fetch_window(m['s3'], w['vol'], w['nlay'], y - M, y + RH + M, x - M, x + RW + M)
            st = np.ascontiguousarray(st[w['layers'][0]:w['layers'][1]]); np.save(fn + '.tmp.npy', st); os.replace(fn + '.tmp.npy', fn)
            log(f"fetched {w['name']} {w['scroll']} {st.shape} {time.time() - t:.0f} s")
        if verify and w.get('sha256'):
            s = sha_array(np.load(fn, mmap_mode='r'))
            if s != w['sha256']:
                raise RuntimeError(f"checksum mismatch for {w['name']}: {s} != {w['sha256']} (delete {fn} to re-fetch; if it persists the public data changed)")
        out[w['name']] = fn
    return out
