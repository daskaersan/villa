import json, numpy as np
def umb211():
    d = json.load(open('/tmp/ext/ag/data/umbilicus.json'))['control_points']
    z = np.array([p['z'] for p in d]); x = np.array([p['x'] for p in d]); y = np.array([p['y'] for p in d]); o = np.argsort(z)
    return lambda zz: (np.interp(zz, z[o], x[o]), np.interp(zz, z[o], y[o]))
def theta(P, umb):
    ux, uy = umb(P[..., 2]); return np.arctan2(P[..., 1] - uy, P[..., 0] - ux)
def umb_from(path):
    d = json.load(open(path)); d = d.get('control_points', d)
    z = np.array([p['z'] for p in d]); x = np.array([p['x'] for p in d]); y = np.array([p['y'] for p in d]); o = np.argsort(z)
    return lambda zz: (np.interp(zz, z[o], x[o]), np.interp(zz, z[o], y[o]))
